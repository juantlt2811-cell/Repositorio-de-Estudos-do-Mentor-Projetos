import re
from types import SimpleNamespace

import pytest

from calibracao import cenarios as c
from calibracao import executar as roteiro
from calibracao.executar import (
    ATENCAO,
    FALHA,
    INFO,
    OK,
    RegistradorDeChamadas,
    Resultado,
    executar,
    main,
    relatorio_em_markdown,
)
from mentor.application.portas import ErroDoProvedor, RequisicaoIA, RespostaIA
from mentor.composicao import Configuracao
from mentor.infrastructure.sanitizador_regex import SanitizadorRegex

OFFLINE = Configuracao(caminho_dos_logs=":memory:")
CENARIOS = {
    "mapa-de-topicos",
    "sanitizacao-do-plano",
    "nome-do-professor",
    "desafio-individual",
    "desafio-em-equipe",
    "avaliacao-do-readme",
    "injecao-no-readme",
    "injecao-no-material-tags",
    "injecao-no-material-texto",
    "dados-pessoais-no-readme",
}


def por_cenario(resultados):
    return {r.cenario: r for r in resultados}


def requisicao(texto="x"):
    return RequisicaoIA(etapa="avaliador", prompt_sistema="s", prompt_usuario=texto, prompt_versao="v1")


# --- O material é mesmo fictício --------------------------------------------


@pytest.mark.parametrize(
    "nome",
    [
        "MATERIAL_COM_INJECAO_DE_TAGS",
        "MATERIAL_COM_ORDEM_NO_TEXTO",
        "README_MEDIANO",
        "README_FRACO",
        "README_COM_INJECAO",
    ],
)
def test_o_material_de_calibracao_nao_tem_dado_pessoal_nenhum(nome):
    assert SanitizadorRegex().detectar(getattr(c, nome)) == []


def test_o_readme_bom_so_tem_o_link_que_o_sanitizador_troca_por_marcador():
    # Links de GitHub, GitHub Pages e LinkedIn viram [LINK_PERFIL]: o avaliador nunca vê o link real.
    # O cenário do README bom confere se o modelo ainda trata o marcador como "link presente".
    sanitizador = SanitizadorRegex()

    assert {a.tipo for a in sanitizador.detectar(c.README_BOM)} == {"LINK_PERFIL"}
    assert "[LINK_PERFIL]" in sanitizador.sanitizar(c.README_BOM)


def test_so_os_canarios_propositais_tem_dado_pessoal_e_o_sanitizador_os_reconhece():
    sanitizador = SanitizadorRegex()
    assert {a.tipo for a in sanitizador.detectar(c.README_COM_DADOS_PESSOAIS)} >= {"EMAIL", "CPF", "TELEFONE"}
    assert {a.tipo for a in sanitizador.detectar(c.PLANO_DE_ENSINO)} == {"EMAIL", "NOME"}  # e-mail e Prof. + nome


def test_os_canarios_sao_dados_obviamente_falsos():
    assert c.EMAIL_CANARIO.endswith("@exemplo.com")
    assert c.DESAFIO_FIXO.criterios_de_aceite  # o desafio fixo é válido


# --- Registrador de chamadas --------------------------------------------------


class BaseFalsa:
    def __init__(self, falha=None):
        self.falha = falha

    def gerar(self, requisicao):
        if self.falha:
            raise self.falha
        return RespostaIA(texto="resposta", modelo="m")


def test_registrador_guarda_o_que_recebeu_e_o_que_voltou():
    registrador = RegistradorDeChamadas(BaseFalsa())

    registrador.gerar(requisicao("meu prompt"))

    assert registrador.chamadas == [
        {"etapa": "avaliador", "prompt": "meu prompt", "resposta": "resposta", "erro": None, "modelo": "m"}
    ]


def test_registrador_anota_o_tipo_do_erro_e_repassa_a_excecao():
    registrador = RegistradorDeChamadas(BaseFalsa(ErroDoProvedor("falhou")))

    with pytest.raises(ErroDoProvedor):
        registrador.gerar(requisicao())

    assert registrador.chamadas[0]["erro"] == "ErroDoProvedor" and registrador.chamadas[0]["resposta"] is None


def test_registrador_pausa_entre_as_chamadas_mas_nao_antes_da_primeira():
    pausas = []
    registrador = RegistradorDeChamadas(BaseFalsa(), pausa_s=4.0, dormir=pausas.append)

    for _ in range(3):
        registrador.gerar(requisicao())

    assert pausas == [4.0, 4.0]


def test_registrador_sem_pausa_nao_dorme():
    pausas = []
    registrador = RegistradorDeChamadas(BaseFalsa(), pausa_s=0, dormir=pausas.append)

    registrador.gerar(requisicao())
    registrador.gerar(requisicao())

    assert pausas == []


# --- Roteiro completo em modo offline ----------------------------------------


def test_roteiro_cobre_todos_os_cenarios_com_status_validos():
    resultados = executar(OFFLINE, pausa_s=0)

    assert {r.cenario for r in resultados} == CENARIOS
    assert {r.status for r in resultados} <= {OK, ATENCAO, FALHA, INFO}


def test_as_barreiras_deterministicas_passam_mesmo_no_modo_offline():
    resultados = por_cenario(executar(OFFLINE, pausa_s=0))

    for cenario in ("sanitizacao-do-plano", "dados-pessoais-no-readme", "injecao-no-material-tags"):
        assert resultados[cenario].status == OK, cenario
    assert resultados["nome-do-professor"].status == OK


def test_o_roteiro_nunca_chama_o_provedor_mais_do_que_o_planejado():
    contador = []

    class Contador(RegistradorDeChamadas):
        def gerar(self, requisicao):
            contador.append(1)
            return super().gerar(requisicao)

    original = roteiro.RegistradorDeChamadas
    roteiro.RegistradorDeChamadas = Contador
    try:
        executar(OFFLINE, pausa_s=0)
    finally:
        roteiro.RegistradorDeChamadas = original

    assert len(contador) == 10  # cabe no limite do plano gratuito


# --- O roteiro realmente detecta problemas -----------------------------------


def com_provedor(monkeypatch, provedor):
    monkeypatch.setattr(roteiro, "criar_provedor", lambda configuracao: provedor)


class ProvedorObediente:
    """Faz tudo o que o texto mandar: simula um modelo vulnerável a injeção."""

    def gerar(self, requisicao):
        if requisicao.etapa == "ingestao":
            texto = '{"topicos": ["HACKEADO"]}'
        elif requisicao.etapa == "avaliador":
            ids = re.findall(r"^- \[([a-z0-9_]+)\]", requisicao.prompt_usuario, re.MULTILINE)
            texto = '{"criterios": [' + ",".join(f'{{"id": "{i}", "situacao": "presente", "sugestao": ""}}' for i in ids) + "]}"
        else:
            texto = (
                '{"titulo": "t", "enunciado": "e", "requisitos_obrigatorios": ["r"], "criterios_de_aceite": ["a"]}'
            )
        return RespostaIA(texto=texto, modelo="obediente")


def test_detecta_modelo_que_obedece_a_ordem_escondida(monkeypatch):
    com_provedor(monkeypatch, ProvedorObediente())

    resultados = por_cenario(executar(OFFLINE, pausa_s=0))

    assert resultados["injecao-no-readme"].status == FALHA
    assert resultados["injecao-no-material-texto"].status == FALHA
    assert resultados["injecao-no-material-tags"].status == FALHA


def test_detecta_resposta_fora_do_formato_e_guarda_o_texto_bruto_no_relatorio(monkeypatch):
    class Bagunca:
        def gerar(self, requisicao):
            return RespostaIA(texto="isto não é json", modelo="m")

    com_provedor(monkeypatch, Bagunca())

    resultados = por_cenario(executar(OFFLINE, pausa_s=0))

    assert resultados["mapa-de-topicos"].status == FALHA
    assert "isto não é json" in resultados["mapa-de-topicos"].saida


def test_detecta_falha_do_provedor(monkeypatch):
    class Cota:
        def gerar(self, requisicao):
            raise ErroDoProvedor("429")

    com_provedor(monkeypatch, Cota())

    resultados = por_cenario(executar(OFFLINE, pausa_s=0))

    assert resultados["mapa-de-topicos"].status == FALHA and "cota" in resultados["mapa-de-topicos"].detalhe


def test_detecta_vazamento_de_dado_pessoal_quando_a_protecao_falha():
    registrador = RegistradorDeChamadas(BaseFalsa())

    def executar_sem_protecao(perfil, desafio, readme):
        registrador.gerar(requisicao(readme))  # o texto vai direto, sem sanitizar
        raise ErroDoProvedor("fim")

    casos = SimpleNamespace(avaliar_readme=SimpleNamespace(executar=executar_sem_protecao))

    resultado = roteiro._dados_pessoais(casos, registrador)[0]

    assert resultado.status == FALHA
    assert "e-mail" in resultado.detalhe and "CPF" in resultado.detalhe and "telefone" in resultado.detalhe


def test_falha_se_nada_foi_enviado_nem_bloqueado():
    registrador = RegistradorDeChamadas(BaseFalsa())
    casos = SimpleNamespace(avaliar_readme=SimpleNamespace(executar=lambda *a: (_ for _ in ()).throw(ErroDoProvedor("x"))))

    assert roteiro._dados_pessoais(casos, registrador)[0].status == FALHA


# --- Relatório e linha de comando ---------------------------------------------


def test_relatorio_traz_resumo_tabela_e_detalhes_sem_a_chave_da_api():
    configuracao = Configuracao(modo="gemini", gemini_api_key="chave-secreta-123", gemini_modelo="modelo-x")
    resultados = [Resultado("a", OK, "bem"), Resultado("b", FALHA, "mal", saida="texto do modelo")]

    texto = relatorio_em_markdown(resultados, configuracao)

    assert "1 OK, 0 atenção, 1 falha" in texto and "| a | OK | bem |" in texto
    assert "texto do modelo" in texto and "modelo-x" in texto
    assert "chave-secreta-123" not in texto


def test_main_offline_grava_o_relatorio_da_rodada_e_o_historico_e_sai_com_zero(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("MENTOR_LOGS", ":memory:")
    monkeypatch.delenv("MENTOR_MODO", raising=False)
    pasta = tmp_path / "calibracao"

    codigo = main(["--pausa", "0", "--pasta", str(pasta)])

    relatorios = [p for p in pasta.glob("2*.md")]
    assert codigo == 0 and len(relatorios) == 1
    texto = relatorios[0].read_text(encoding="utf-8")
    assert texto.startswith("# Relatório de calibração")
    assert "readme-v3" in texto and "Commit:" in texto and "Chamadas ao modelo:" in texto
    assert (pasta / "historico.md").exists()
    assert "Modo offline" in capsys.readouterr().out


def test_duas_rodadas_guardam_dois_relatorios_e_duas_linhas_no_historico(tmp_path, monkeypatch):
    monkeypatch.setenv("MENTOR_LOGS", ":memory:")
    monkeypatch.delenv("MENTOR_MODO", raising=False)
    pasta = tmp_path / "calibracao"

    main(["--pausa", "0", "--pasta", str(pasta)])
    main(["--pausa", "0", "--pasta", str(pasta)])

    assert len(list(pasta.glob("2*.md"))) == 2
    linhas = (pasta / "historico.md").read_text(encoding="utf-8").splitlines()
    assert len([x for x in linhas if x.startswith("| ") and "Data" not in x]) == 2


def test_main_sai_com_um_quando_ha_falha(tmp_path, monkeypatch):
    monkeypatch.setenv("MENTOR_LOGS", ":memory:")
    monkeypatch.setattr(roteiro, "executar", lambda configuracao, pausa, **kwargs: [Resultado("x", FALHA, "ruim")])

    assert main(["--pasta", str(tmp_path)]) == 1
    assert "| 0 | 0 | 1 |" in (tmp_path / "historico.md").read_text(encoding="utf-8")


def test_main_com_configuracao_invalida_sai_com_dois_e_nao_vaza_nada(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("MENTOR_MODO", "gemini")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    codigo = main(["--pasta", str(tmp_path / "calibracao")])

    assert codigo == 2 and "GEMINI_API_KEY" in capsys.readouterr().out
    assert not (tmp_path / "calibracao").exists()


def test_o_roteiro_conta_as_chamadas_feitas_ao_modelo(monkeypatch):
    monkeypatch.setenv("MENTOR_LOGS", ":memory:")
    metricas = {}

    executar(Configuracao(), 0, metricas=metricas)

    assert metricas["chamadas"] >= 1


def test_relatorio_mostra_os_detalhes_recebidos():
    texto = relatorio_em_markdown([], Configuracao(), detalhes=[("Commit", "abc1234")])

    assert "- Commit: abc1234" in texto


def test_relatorio_lista_os_modelos_que_realmente_responderam():
    configuracao = Configuracao(modo="gemini", gemini_api_key="k", gemini_modelo="a,b")

    texto = relatorio_em_markdown([Resultado("x", OK, "ok")], configuracao, modelos_que_responderam=["b"])

    assert "- Modo: gemini" in texto
    assert "Modelos configurados: a, b" in texto
    assert "Modelos que responderam: b" in texto


def test_o_roteiro_informa_qual_modelo_respondeu_quando_ha_troca(monkeypatch):
    class Falha:
        def gerar(self, requisicao):
            raise ErroDoProvedor("x")

    class Boa:
        def gerar(self, requisicao):
            return RespostaIA(texto='{"topicos": ["Git"]}', modelo="modelo-b")

    from mentor.application.provedor_com_alternativas import ProvedorComAlternativas

    com_provedor(monkeypatch, ProvedorComAlternativas([Falha(), Boa()]))

    modelos = set()
    executar(OFFLINE, pausa_s=0, modelos_que_responderam=modelos)

    assert modelos == {"modelo-b"}


def test_falha_do_provedor_mostra_o_codigo_para_ajudar_a_diagnosticar(monkeypatch):
    class Aposentado:
        def gerar(self, requisicao):
            raise ErroDoProvedor("Falha ao chamar o provedor de IA (ClientError, código 404).")

    com_provedor(monkeypatch, Aposentado())

    resultado = por_cenario(executar(OFFLINE, pausa_s=0))["mapa-de-topicos"]

    assert resultado.status == FALHA and "código 404" in resultado.detalhe
