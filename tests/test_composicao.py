from pathlib import Path
from types import SimpleNamespace

import pytest

from mentor.application.orquestrador import SessaoDoMentor
from mentor.composicao import (
    CAMINHO_PADRAO_DOS_LOGS,
    VARIAVEIS_DE_AMBIENTE,
    Configuracao,
    ErroDeConfiguracao,
    configuracao_do_ambiente,
    criar_provedor,
    montar_casos_de_uso,
    montar_mentor,
)
from mentor.application.portas import Documento
from mentor.application.provedor_com_alternativas import ProvedorComAlternativas
from mentor.domain.entidades import Desafio, PerfilAcademico
from mentor.infrastructure.logs_sqlite import RepositorioDeLogsSqlite
from mentor.infrastructure.provedor_demonstracao import ProvedorDeDemonstracao
from mentor.infrastructure.provedor_gemini import ProvedorGemini
from mentor.infrastructure.sanitizador_regex import SanitizadorRegex
from tests.infrastructure.apoio_pdf import pdf_com_paginas

RAIZ_DO_PROJETO = Path(__file__).resolve().parent.parent
README_COMPLETO = "# Meu projeto\n\nPara rodar, abra o index.html. Exemplo em captura.png, estrutura de pastas, feito por mim. Uso de IA: só para tirar dúvidas.\n" + "texto " * 50


def perfil(aluno_ref="aluno_0001"):
    return PerfilAcademico(aluno_ref=aluno_ref, curso="ADS", semestre=2, materia="Fundamentos Web")


class ProvedorEspiao:
    """Embrulha o provedor de demonstração e guarda o que realmente chegou nele."""

    def __init__(self):
        self.requisicoes = []
        self._real = ProvedorDeDemonstracao()

    def gerar(self, requisicao):
        self.requisicoes.append(requisicao)
        return self._real.gerar(requisicao)


# --- Configuração -----------------------------------------------------------


def test_configuracao_padrao_e_offline_com_logs_em_data():
    configuracao = Configuracao()

    assert configuracao.modo == "offline"
    assert configuracao.caminho_dos_logs == CAMINHO_PADRAO_DOS_LOGS == "data/logs.sqlite3"


def test_ambiente_vazio_resulta_na_configuracao_padrao():
    assert configuracao_do_ambiente({}) == Configuracao()


def test_ambiente_le_as_variaveis_aparando_espacos_e_ignorando_caixa_do_modo():
    ambiente = {
        "MENTOR_MODO": "  GEMINI ",
        "MENTOR_LOGS": " saida/meus_logs.sqlite3 ",
        "GEMINI_API_KEY": " chave-de-teste ",
        "GEMINI_MODEL": " modelo-x ",
    }

    configuracao = configuracao_do_ambiente(ambiente)

    assert configuracao.modo == "gemini"
    assert configuracao.caminho_dos_logs == "saida/meus_logs.sqlite3"
    assert configuracao.gemini_api_key == "chave-de-teste"
    assert configuracao.gemini_modelo == "modelo-x"


def test_variavel_em_branco_usa_o_padrao():
    assert configuracao_do_ambiente({"MENTOR_MODO": "  ", "MENTOR_LOGS": ""}) == Configuracao()


def test_modo_desconhecido_e_recusado():
    with pytest.raises(ErroDeConfiguracao) as capturado:
        configuracao_do_ambiente({"MENTOR_MODO": "producao"})

    assert "MENTOR_MODO" in str(capturado.value)


@pytest.mark.parametrize(
    "ambiente, variavel",
    [
        ({"MENTOR_MODO": "gemini", "GEMINI_MODEL": "m"}, "GEMINI_API_KEY"),
        ({"MENTOR_MODO": "gemini", "GEMINI_API_KEY": "  ", "GEMINI_MODEL": "m"}, "GEMINI_API_KEY"),
        ({"MENTOR_MODO": "gemini", "GEMINI_API_KEY": "k"}, "GEMINI_MODEL"),
    ],
)
def test_modo_gemini_exige_chave_e_modelo_e_o_erro_cita_so_o_nome_da_variavel(ambiente, variavel):
    with pytest.raises(ErroDeConfiguracao) as capturado:
        configuracao_do_ambiente(ambiente)

    assert variavel in str(capturado.value)


def test_a_chave_da_api_nao_aparece_na_representacao_da_configuracao():
    configuracao = Configuracao(modo="gemini", gemini_api_key="chave-super-secreta", gemini_modelo="m")

    assert "chave-super-secreta" not in repr(configuracao)
    assert "chave-super-secreta" not in str(configuracao)


# --- .env.example e .gitignore ---------------------------------------------


def test_env_example_lista_todas_as_variaveis_sem_nenhum_valor():
    linhas = (RAIZ_DO_PROJETO / ".env.example").read_text(encoding="utf-8").splitlines()
    atribuicoes = [linha for linha in linhas if linha.strip() and not linha.lstrip().startswith("#")]

    nomes = [linha.split("=", 1)[0] for linha in atribuicoes]
    valores = [linha.split("=", 1)[1] for linha in atribuicoes]
    assert sorted(nomes) == sorted(VARIAVEIS_DE_AMBIENTE)
    assert all(valor == "" for valor in valores)  # nenhum segredo no exemplo


def test_gitignore_protege_o_env_mas_deixa_o_exemplo_versionado():
    linhas = (RAIZ_DO_PROJETO / ".gitignore").read_text(encoding="utf-8").splitlines()

    assert ".env" in linhas and ".env.*" in linhas
    assert "!.env.example" in linhas
    assert linhas.index("!.env.example") > linhas.index(".env.*")  # a exceção vem depois da regra


# --- Montagem do Mentor -----------------------------------------------------


def test_modo_offline_roda_o_fluxo_completo_de_ponta_a_ponta():
    mentor = montar_mentor(Configuracao(caminho_dos_logs=":memory:"))
    sessao = mentor.iniciar_sessao(perfil())
    assert isinstance(sessao, SessaoDoMentor)

    mapa = sessao.preparar_materia("- HTML básico\n- CSS básico\n- Git e GitHub")
    desafio = sessao.propor_desafio(integrantes=2)
    feedback = sessao.avaliar_entrega(README_COMPLETO)

    assert mapa.topicos == ("HTML básico", "CSS básico", "Git e GitHub")
    assert "HTML básico" in desafio.enunciado
    assert feedback.sugestoes == () and feedback.pontos_fortes


def test_modo_offline_com_readme_fraco_devolve_sugestoes():
    sessao = montar_mentor(Configuracao(caminho_dos_logs=":memory:")).iniciar_sessao(perfil())
    sessao.preparar_materia("- HTML básico")
    sessao.propor_desafio()

    feedback = sessao.avaliar_entrega("# Só um título")

    assert 1 <= len(feedback.sugestoes) <= 5


def test_o_provedor_sempre_sai_protegido_dado_pessoal_nao_chega_nele():
    espiao = ProvedorEspiao()
    sessao = montar_mentor(Configuracao(caminho_dos_logs=":memory:"), provedor_base=espiao).iniciar_sessao(perfil())

    sessao.preparar_materia("- HTML básico\n- Dúvidas: canario.aluno@exemplo.com")
    sessao.propor_desafio()
    sessao.avaliar_entrega("# Projeto\n\nFeito por canario.aluno@exemplo.com, CPF 123.456.789-09.")

    enviado = " ".join(r.prompt_usuario + r.prompt_sistema for r in espiao.requisicoes)
    assert len(espiao.requisicoes) == 3
    assert "canario.aluno@exemplo.com" not in enviado and "123.456.789-09" not in enviado
    assert "[EMAIL]" in enviado and "[CPF]" in enviado


def test_nomes_conhecidos_da_configuracao_chegam_ao_sanitizador():
    espiao = ProvedorEspiao()
    configuracao = Configuracao(caminho_dos_logs=":memory:", nomes_conhecidos=("Zeferina Canário",))
    sessao = montar_mentor(configuracao, provedor_base=espiao).iniciar_sessao(perfil())

    sessao.preparar_materia("- HTML básico\n- Monitora: Zeferina Canário")

    assert "Zeferina" not in espiao.requisicoes[0].prompt_usuario
    assert "[NOME]" in espiao.requisicoes[0].prompt_usuario


def test_modo_gemini_usa_chave_e_modelo_da_configuracao_e_tambem_sai_protegido(monkeypatch):
    recebido = {}
    chamadas = []

    def generate_content(**kwargs):
        chamadas.append(kwargs)
        return SimpleNamespace(text='{"topicos": ["HTML básico"]}', usage_metadata=None)

    cliente = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))

    def cliente_falso(chave):
        recebido["chave"] = chave
        return cliente

    monkeypatch.setattr("mentor.composicao.criar_cliente_gemini", cliente_falso)
    configuracao = Configuracao(
        modo="gemini", caminho_dos_logs=":memory:", gemini_api_key="chave-de-teste", gemini_modelo="modelo-x"
    )
    sessao = montar_mentor(configuracao).iniciar_sessao(perfil())

    mapa = sessao.preparar_materia("- HTML básico\n- Contato: canario.aluno@exemplo.com")

    assert recebido["chave"] == "chave-de-teste"
    assert chamadas[0]["model"] == "modelo-x"
    assert "canario.aluno@exemplo.com" not in chamadas[0]["contents"]
    assert "[EMAIL]" in chamadas[0]["contents"]
    assert mapa.topicos == ("HTML básico",)


def test_os_logs_vao_para_o_arquivo_configurado_e_a_pasta_e_criada(tmp_path):
    caminho = tmp_path / "pasta_nova" / "logs.sqlite3"
    sessao = montar_mentor(Configuracao(caminho_dos_logs=str(caminho))).iniciar_sessao(perfil("aluno_0007"))

    sessao.preparar_materia("- HTML básico\n- Contato: canario.aluno@exemplo.com")
    sessao.propor_desafio()

    leitor = RepositorioDeLogsSqlite(str(caminho), SanitizadorRegex())
    assert [e.etapa for e in leitor.listar_por_aluno("aluno_0007")] == ["gerador"]
    assert [e.etapa for e in leitor.listar_por_aluno("sistema")] == ["ingestao"]
    assert b"canario.aluno@exemplo.com" not in caminho.read_bytes()


def test_modo_offline_le_um_pdf_de_verdade_de_ponta_a_ponta():
    pdf = pdf_com_paginas(["Banco de Dados\nModelagem relacional\nConsultas SQL"])
    sessao = montar_mentor(Configuracao(caminho_dos_logs=":memory:")).iniciar_sessao(perfil())

    mapa = sessao.preparar_materia(documentos=[Documento("plano.pdf", pdf)])
    desafio = sessao.propor_desafio()

    assert mapa.topicos == ("Banco de Dados", "Modelagem relacional", "Consultas SQL")
    assert "Banco de Dados" in desafio.titulo


def test_dado_pessoal_dentro_de_um_pdf_tambem_e_removido_antes_do_provedor():
    espiao = ProvedorEspiao()
    pdf = pdf_com_paginas(["Banco de Dados\nDuvidas: canario.aluno@exemplo.com"])
    sessao = montar_mentor(Configuracao(caminho_dos_logs=":memory:"), provedor_base=espiao).iniciar_sessao(perfil())

    sessao.preparar_materia(documentos=[Documento("plano_prof_canario.pdf", pdf)])

    enviado = espiao.requisicoes[0].prompt_usuario
    assert "canario.aluno@exemplo.com" not in enviado and "[EMAIL]" in enviado
    assert "plano_prof_canario" not in enviado  # o nome do arquivo nunca vai


def test_gitignore_protege_os_segredos_do_streamlit_mas_nao_a_config():
    linhas = (RAIZ_DO_PROJETO / ".gitignore").read_text(encoding="utf-8").splitlines()

    assert ".streamlit/secrets.toml" in linhas
    assert ".streamlit" not in linhas and ".streamlit/" not in linhas  # a config precisa ser versionada


def test_casos_de_uso_expostos_usam_a_mesma_ligacao_protegida_do_mentor():
    espiao = ProvedorEspiao()
    casos = montar_casos_de_uso(Configuracao(caminho_dos_logs=":memory:"), provedor_base=espiao)
    desafio = Desafio("t", "e", ("r",), ("A página abre sem erros",))

    casos.avaliar_readme.executar(perfil(), desafio, "# Projeto\n\nFeito por canario.aluno@exemplo.com.")

    enviado = espiao.requisicoes[0].prompt_usuario
    assert "canario.aluno@exemplo.com" not in enviado and "[EMAIL]" in enviado


def test_o_mentor_e_montado_a_partir_dos_mesmos_casos_de_uso():
    casos = montar_casos_de_uso(Configuracao(caminho_dos_logs=":memory:"))

    sessao = casos.criar_mentor().iniciar_sessao(perfil())

    assert sessao.preparar_materia("- HTML básico").topicos == ("HTML básico",)


def test_criar_provedor_devolve_o_de_demonstracao_no_modo_offline():
    assert isinstance(criar_provedor(Configuracao()), ProvedorDeDemonstracao)


# --- Lista de modelos ---------------------------------------------------------


def test_gemini_model_aceita_uma_lista_separada_por_virgula_em_ordem_sem_repeticao():
    configuracao = Configuracao(modo="gemini", gemini_api_key="k", gemini_modelo=" modelo-a , modelo-b ,modelo-a,, ")

    assert configuracao.gemini_modelos == ("modelo-a", "modelo-b")


def test_um_modelo_so_continua_funcionando():
    configuracao = Configuracao(modo="gemini", gemini_api_key="k", gemini_modelo="modelo-x")

    assert configuracao.gemini_modelos == ("modelo-x",)


def test_lista_de_modelos_so_com_virgulas_e_recusada_no_modo_gemini():
    with pytest.raises(ErroDeConfiguracao) as capturado:
        Configuracao(modo="gemini", gemini_api_key="k", gemini_modelo=" , ,")

    assert "GEMINI_MODEL" in str(capturado.value)


def test_criar_provedor_com_varios_modelos_monta_as_alternativas(monkeypatch):
    monkeypatch.setattr("mentor.composicao.criar_cliente_gemini", lambda chave: object())
    configuracao = Configuracao(modo="gemini", gemini_api_key="k", gemini_modelo="a,b")

    assert isinstance(criar_provedor(configuracao), ProvedorComAlternativas)


def test_criar_provedor_com_um_modelo_nao_embrulha_nada(monkeypatch):
    monkeypatch.setattr("mentor.composicao.criar_cliente_gemini", lambda chave: object())
    configuracao = Configuracao(modo="gemini", gemini_api_key="k", gemini_modelo="a")

    assert isinstance(criar_provedor(configuracao), ProvedorGemini)


def test_modelo_aposentado_faz_o_app_usar_o_proximo_e_os_dois_so_recebem_texto_limpo(monkeypatch):
    chamadas = []

    def generate_content(**kwargs):
        chamadas.append(kwargs)
        if kwargs["model"] == "modelo-aposentado":
            raise RuntimeError("404 modelo não existe: segredo-do-erro")
        return SimpleNamespace(text='{"topicos": ["HTML básico"]}', usage_metadata=None)

    cliente = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    monkeypatch.setattr("mentor.composicao.criar_cliente_gemini", lambda chave: cliente)
    configuracao = Configuracao(
        modo="gemini", caminho_dos_logs=":memory:", gemini_api_key="k", gemini_modelo="modelo-aposentado,modelo-novo"
    )
    sessao = montar_mentor(configuracao).iniciar_sessao(perfil())

    mapa = sessao.preparar_materia("- HTML básico\n- Contato: canario.aluno@exemplo.com")

    assert mapa.topicos == ("HTML básico",)
    assert [c["model"] for c in chamadas] == ["modelo-aposentado", "modelo-novo"]
    assert all("canario.aluno@exemplo.com" not in c["contents"] and "[EMAIL]" in c["contents"] for c in chamadas)


def test_o_log_registra_o_modelo_que_realmente_respondeu_quando_houve_troca(monkeypatch, tmp_path):
    def generate_content(**kwargs):
        if kwargs["model"] == "modelo-aposentado":
            raise RuntimeError("404")
        return SimpleNamespace(text='{"topicos": ["HTML básico"]}', usage_metadata=None)

    cliente = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    monkeypatch.setattr("mentor.composicao.criar_cliente_gemini", lambda chave: cliente)
    caminho = tmp_path / "logs.sqlite3"
    configuracao = Configuracao(
        modo="gemini", caminho_dos_logs=str(caminho), gemini_api_key="k", gemini_modelo="modelo-aposentado,modelo-novo"
    )

    montar_mentor(configuracao).iniciar_sessao(perfil()).preparar_materia("- HTML básico")

    eventos = RepositorioDeLogsSqlite(str(caminho), SanitizadorRegex()).listar_por_aluno("sistema")
    assert [e.modelo for e in eventos] == ["modelo-novo"]
