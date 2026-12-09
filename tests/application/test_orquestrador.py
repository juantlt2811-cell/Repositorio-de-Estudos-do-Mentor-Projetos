import json

import pytest

from mentor.application.avaliar_readme import AvaliarReadme
from mentor.application.gerar_desafio import GerarDesafio
from mentor.application.gerar_mapa import GerarMapaDeTopicos
from mentor.application.montar_material import MontarMaterial
from mentor.application.orquestrador import ErroDeFluxo, Mentor
from mentor.application.portas import Documento, ErroDeLeituraDoDocumento, ErroDoProvedor
from mentor.domain.entidades import Desafio, MapaDeTopicos, PerfilAcademico
from mentor.domain.niveis import nivel_do_desafio
from mentor.domain.rubrica import montar_rubrica
from mentor.infrastructure.provedor_falso import ProvedorFalso
from tests.application.apoio import LogsEmMemoria, ProvedorQueFalha, contador_de_ids, relogio_que_avanca

MAPA_JSON = '{"topicos": ["HTML básico", "CSS básico"]}'
DESAFIO_JSON = json.dumps(
    {
        "titulo": "Minha primeira página",
        "enunciado": "Crie uma página sobre um tema livre.",
        "requisitos_obrigatorios": ["Usar HTML e CSS"],
        "criterios_de_aceite": ["A página abre sem erros"],
    },
    ensure_ascii=False,
)
README = "# Minha página\n\nUma página sobre gatos.\n"


class LeitorDeTextoFalso:
    def ler(self, nome, conteudo):
        return conteudo.decode("utf-8")


def perfil(aluno_ref="aluno_0001"):
    return PerfilAcademico(aluno_ref=aluno_ref, curso="ADS", semestre=2, materia="Fundamentos Web")


def avaliacao_json(situacoes=None):
    desafio = Desafio("t", "e", ("r",), ("A página abre sem erros",))
    rubrica = montar_rubrica(desafio, nivel_do_desafio(2))
    situacoes = situacoes or {}
    itens = [
        {"id": c.id, "situacao": situacoes.get(c.id, ("presente", ""))[0], "sugestao": situacoes.get(c.id, ("", ""))[1]}
        for c in rubrica
    ]
    return json.dumps({"criterios": itens}, ensure_ascii=False)


def montar_mentor(provedor=None, logs=None, id_da_sessao=lambda: "sessao-1", leitor=None):
    provedor = provedor or ProvedorFalso(
        respostas_por_etapa={"ingestao": MAPA_JSON, "gerador": DESAFIO_JSON, "avaliador": avaliacao_json()}
    )
    logs = logs if logs is not None else LogsEmMemoria()
    relogio, ids = relogio_que_avanca(), contador_de_ids()
    mentor = Mentor(
        MontarMaterial(leitor or LeitorDeTextoFalso()),
        GerarMapaDeTopicos(provedor, logs, relogio=relogio, gerar_id=ids),
        GerarDesafio(provedor, logs, relogio=relogio, gerar_id=ids),
        AvaliarReadme(provedor, logs, relogio=relogio, gerar_id=ids),
        gerar_id=id_da_sessao,
    )
    return mentor, provedor, logs


def test_o_fluxo_completo_encadeia_mapa_desafio_e_feedback():
    mentor, provedor, _ = montar_mentor()
    sessao = mentor.iniciar_sessao(perfil())

    mapa = sessao.preparar_materia("Aula 1: HTML. Aula 2: CSS.")
    desafio = sessao.propor_desafio()
    feedback = sessao.avaliar_entrega(README)

    assert mapa == MapaDeTopicos("Fundamentos Web", ("HTML básico", "CSS básico"))
    assert desafio.titulo == "Minha primeira página"
    assert feedback.sugestoes == () and len(feedback.pontos_fortes) == 7
    assert [r.etapa for r in provedor.requisicoes] == ["ingestao", "gerador", "avaliador"]


def test_cada_etapa_usa_o_resultado_da_anterior():
    mentor, provedor, _ = montar_mentor()
    sessao = mentor.iniciar_sessao(perfil())

    sessao.preparar_materia("Aula 1.")
    sessao.propor_desafio()
    sessao.avaliar_entrega(README)

    _, requisicao_do_desafio, requisicao_da_avaliacao = provedor.requisicoes
    assert "- HTML básico\n- CSS básico" in requisicao_do_desafio.prompt_usuario
    assert "[desafio_1] A página abre sem erros" in requisicao_da_avaliacao.prompt_usuario
    assert "Desafio: Minha primeira página" in requisicao_da_avaliacao.prompt_usuario


def test_a_sessao_expoe_o_estado_conforme_avanca():
    mentor, _, _ = montar_mentor()
    sessao = mentor.iniciar_sessao(perfil())
    assert (sessao.mapa, sessao.desafio) == (None, None)

    sessao.preparar_materia("Aula 1.")
    assert sessao.mapa is not None and sessao.desafio is None

    sessao.propor_desafio()
    assert sessao.desafio is not None


def test_todas_as_etapas_de_uma_sessao_compartilham_o_run_id():
    mentor, _, logs = montar_mentor()
    sessao = mentor.iniciar_sessao(perfil())

    sessao.preparar_materia("Aula 1.")
    sessao.propor_desafio()
    sessao.avaliar_entrega(README)

    assert sessao.run_id == "sessao-1"
    assert [e.run_id for e in logs.eventos] == ["sessao-1"] * 3
    assert [e.etapa for e in logs.eventos] == ["ingestao", "gerador", "avaliador"]


def test_o_mapa_e_logado_pelo_sistema_e_o_resto_pelo_aluno():
    mentor, _, logs = montar_mentor()
    sessao = mentor.iniciar_sessao(perfil(aluno_ref="aluno_0042"))

    sessao.preparar_materia("Aula 1.")
    sessao.propor_desafio()
    sessao.avaliar_entrega(README)

    assert [e.aluno_ref for e in logs.eventos] == ["sistema", "aluno_0042", "aluno_0042"]


def test_nao_da_para_propor_o_desafio_antes_de_preparar_a_materia():
    mentor, provedor, _ = montar_mentor()
    sessao = mentor.iniciar_sessao(perfil())

    with pytest.raises(ErroDeFluxo):
        sessao.propor_desafio()

    assert provedor.requisicoes == []


def test_nao_da_para_avaliar_antes_de_propor_o_desafio():
    mentor, provedor, _ = montar_mentor()
    sessao = mentor.iniciar_sessao(perfil())
    sessao.preparar_materia("Aula 1.")

    with pytest.raises(ErroDeFluxo):
        sessao.avaliar_entrega(README)

    assert len(provedor.requisicoes) == 1  # só a etapa do mapa


def test_o_estudante_pode_reenviar_o_readme_varias_vezes():
    mentor, provedor, logs = montar_mentor()
    sessao = mentor.iniciar_sessao(perfil())
    sessao.preparar_materia("Aula 1.")
    sessao.propor_desafio()

    sessao.avaliar_entrega(README)
    sessao.avaliar_entrega(README + "\nMais uma seção.\n")

    assert [e.etapa for e in logs.eventos].count("avaliador") == 2
    assert len({e.run_id for e in logs.eventos}) == 1


def test_preparar_a_materia_de_novo_invalida_o_desafio_anterior():
    mentor, _, _ = montar_mentor()
    sessao = mentor.iniciar_sessao(perfil())
    sessao.preparar_materia("Aula 1.")
    sessao.propor_desafio()

    sessao.preparar_materia("Aula 2.")

    assert sessao.desafio is None
    with pytest.raises(ErroDeFluxo):
        sessao.avaliar_entrega(README)


def test_etapa_que_falha_nao_apaga_o_que_ja_estava_pronto():
    mentor, _, _ = montar_mentor()
    sessao = mentor.iniciar_sessao(perfil())
    mapa = sessao.preparar_materia("Aula 1.")

    with pytest.raises(ValueError):
        sessao.preparar_materia("   ")

    assert sessao.mapa == mapa


def test_falha_do_provedor_numa_etapa_e_propagada_e_a_sessao_continua_valida():
    mentor, _, _ = montar_mentor(provedor=ProvedorQueFalha(ErroDoProvedor("falhou")))
    sessao = mentor.iniciar_sessao(perfil())

    with pytest.raises(ErroDoProvedor):
        sessao.preparar_materia("Aula 1.")

    assert sessao.mapa is None
    with pytest.raises(ErroDeFluxo):
        sessao.propor_desafio()


def test_cada_sessao_tem_o_seu_run_id():
    numeros = iter(range(1, 10))
    mentor, _, _ = montar_mentor(id_da_sessao=lambda: f"sessao-{next(numeros)}")

    assert mentor.iniciar_sessao(perfil()).run_id == "sessao-1"
    assert mentor.iniciar_sessao(perfil()).run_id == "sessao-2"


def test_o_material_pode_vir_de_documentos_enviados():
    mentor, provedor, _ = montar_mentor()
    sessao = mentor.iniciar_sessao(perfil())

    sessao.preparar_materia(documentos=[Documento("plano.txt", "Aula 1: HTML".encode("utf-8"))])

    assert "Aula 1: HTML" in provedor.requisicoes[0].prompt_usuario


def test_texto_digitado_e_documentos_viram_um_material_so():
    mentor, provedor, _ = montar_mentor()
    sessao = mentor.iniciar_sessao(perfil())

    sessao.preparar_materia("Foco em CSS", [Documento("plano.txt", "Aula 1: HTML".encode("utf-8"))])

    prompt = provedor.requisicoes[0].prompt_usuario
    assert prompt.index("Foco em CSS") < prompt.index("Aula 1: HTML")


def test_documento_ilegivel_nao_chama_o_modelo_nem_muda_a_sessao():
    class LeitorQueFalha:
        def ler(self, nome, conteudo):
            raise ErroDeLeituraDoDocumento("O PDF tem senha.")

    provedor = ProvedorFalso(respostas_por_etapa={"ingestao": MAPA_JSON})
    mentor, _, _ = montar_mentor(provedor=provedor, leitor=LeitorQueFalha())
    sessao = mentor.iniciar_sessao(perfil())

    with pytest.raises(ErroDeLeituraDoDocumento):
        sessao.preparar_materia(documentos=[Documento("a.pdf", b"x")])

    assert provedor.requisicoes == [] and sessao.mapa is None
