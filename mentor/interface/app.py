"""Interface Streamlit do Mentor Projetos.

Rodar na raiz do projeto, com o .venv ativo:
    python -m streamlit run mentor/interface/app.py

A interface só conversa com a sessão do Mentor. Nenhuma regra de negócio mora
aqui, e nenhuma mensagem de erro repete texto vindo do modelo ou do aluno.
"""

from __future__ import annotations

import streamlit as st

from mentor.application.gerar_desafio import MAXIMO_DE_INTEGRANTES
from mentor.application.orquestrador import ErroDeFluxo
from mentor.application.montar_material import MAXIMO_DE_DOCUMENTOS
from mentor.application.portas import Documento, ErroDeLeituraDoDocumento, ErroDoProvedor
from mentor.application.provedor_protegido import DadoPessoalDetectado
from mentor.application.resposta_json import ErroDeFormatoDaResposta
from mentor.composicao import (
    MODO_OFFLINE,
    ErroDeConfiguracao,
    configuracao_do_ambiente,
    montar_mentor,
)
from mentor.domain.entidades import PerfilAcademico
from mentor.domain.niveis import nivel_do_desafio

MENSAGEM_DADO_PESSOAL = (
    "Encontramos dados pessoais que não puderam ser removidos do texto. "
    "Retire-os e tente de novo."
)
MENSAGEM_PROVEDOR = "O provedor de IA não respondeu. Tente de novo em instantes."
MENSAGEM_FORMATO = "A IA devolveu uma resposta fora do formato esperado. Tente de novo."
AVISO_OFFLINE = (
    "Modo demonstração offline: as respostas são simuladas por regras simples, "
    "não é uma avaliação de verdade."
)
AVISO_GEMINI = "Modo Gemini (plano gratuito): use apenas dados fictícios."


def executar(acao):
    """Roda uma ação e devolve (resultado, mensagem_de_erro). Uma das duas é None."""
    try:
        return acao(), None
    except DadoPessoalDetectado:
        return None, MENSAGEM_DADO_PESSOAL
    except ErroDoProvedor:
        return None, MENSAGEM_PROVEDOR
    except ErroDeFormatoDaResposta:
        return None, MENSAGEM_FORMATO
    except (ErroDeFluxo, ErroDeLeituraDoDocumento, ValueError) as erro:  # mensagens fixas do nosso código
        return None, str(erro)


def _obter_mentor():
    if "mentor" not in st.session_state:
        try:
            configuracao = configuracao_do_ambiente()
            st.session_state["modo"] = configuracao.modo
            st.session_state["mentor"] = montar_mentor(configuracao)
        except ErroDeConfiguracao as erro:
            st.error(f"Configuração inválida: {erro}")
            st.stop()
    return st.session_state["mentor"]


def _barra_lateral() -> PerfilAcademico:
    st.sidebar.header("Perfil")
    st.sidebar.caption("Use apenas dados fictícios. Nada de nome real, e-mail ou CPF.")
    aluno_ref = st.sidebar.text_input("Identificador do aluno", value="aluno_demo", key="aluno_ref")
    curso = st.sidebar.text_input("Curso", value="ADS", key="curso")
    semestre = st.sidebar.number_input("Semestre", min_value=1, max_value=12, value=2, step=1, key="semestre")
    materia = st.sidebar.text_input("Disciplina", value="Fundamentos Web", key="materia")
    try:
        perfil = PerfilAcademico(aluno_ref, curso, int(semestre), materia)
    except ValueError as erro:
        st.sidebar.error(str(erro))
        st.stop()
    st.sidebar.caption(f"Nível do desafio: {nivel_do_desafio(perfil.semestre).value}")
    return perfil


def _sessao_do_perfil(mentor, perfil: PerfilAcademico):
    """Mudou o perfil, começa uma sessão nova: o mapa e o desafio são de uma disciplina só."""
    if st.session_state.get("perfil_da_sessao") != perfil:
        st.session_state["sessao"] = mentor.iniciar_sessao(perfil)
        st.session_state["perfil_da_sessao"] = perfil
        st.session_state.pop("feedback", None)
    return st.session_state["sessao"]


def _passo_material(sessao) -> None:
    st.subheader("1. Material da disciplina")
    material = st.text_area(
        "Cole o conteúdo ou os tópicos da disciplina", height=160, key="material"
    )
    arquivos = st.file_uploader(
        "Ou envie documentos da disciplina (PDF, TXT ou MD)",
        type=["pdf", "txt", "md"],
        accept_multiple_files=True,
        key="documentos",
        help=f"Até {MAXIMO_DE_DOCUMENTOS} arquivos de 5 MB. PDF escaneado (só imagem) não é lido.",
    )
    st.caption(
        "Dados pessoais são removidos antes do envio à IA, mas confira se os documentos "
        "não trazem dados de pessoas."
    )
    if st.button("Gerar mapa de tópicos", key="gerar_mapa"):
        documentos = [Documento(arquivo.name, arquivo.getvalue()) for arquivo in arquivos]
        with st.spinner("Lendo o material..."):
            _, erro = executar(lambda: sessao.preparar_materia(material, documentos))
        if erro:
            st.error(erro)
        else:
            st.session_state.pop("feedback", None)
    if sessao.mapa is not None:
        st.write("Tópicos encontrados:")
        for topico in sessao.mapa.topicos:
            st.markdown(f"- {topico}")


def _passo_desafio(sessao) -> None:
    st.subheader("2. Desafio do mês")
    integrantes = st.number_input(
        "Integrantes da equipe (1 = individual)",
        min_value=1,
        max_value=MAXIMO_DE_INTEGRANTES,
        value=1,
        step=1,
        key="integrantes",
    )
    if st.button("Propor desafio", key="propor_desafio"):
        with st.spinner("Pensando no desafio..."):
            _, erro = executar(lambda: sessao.propor_desafio(int(integrantes)))
        if erro:
            st.error(erro)
        else:
            st.session_state.pop("feedback", None)
    desafio = sessao.desafio
    if desafio is None:
        return
    st.markdown(f"### {desafio.titulo}")
    st.write(desafio.enunciado)
    st.markdown("**Requisitos obrigatórios**")
    for item in desafio.requisitos_obrigatorios:
        st.markdown(f"- {item}")
    st.markdown("**Critérios de aceite**")
    for item in desafio.criterios_de_aceite:
        st.markdown(f"- {item}")
    if desafio.desafios_extras:
        st.markdown("**Desafios extras (opcionais)**")
        for item in desafio.desafios_extras:
            st.markdown(f"- {item}")


def _passo_avaliacao(sessao) -> None:
    st.subheader("3. Avaliação do README")
    st.caption("O agente aponta o que melhorar. Não dá nota e não escreve o README por você.")
    readme = st.text_area("Cole o README do seu projeto", height=240, key="readme")
    if st.button("Avaliar README", key="avaliar"):
        with st.spinner("Lendo o README..."):
            feedback, erro = executar(lambda: sessao.avaliar_entrega(readme))
        if erro:
            st.error(erro)
        else:
            st.session_state["feedback"] = feedback
    feedback = st.session_state.get("feedback")
    if feedback is None:
        return
    if feedback.sugestoes:
        st.markdown("**O que melhorar**")
        for sugestao in feedback.sugestoes:
            st.markdown(f"- {sugestao}")
    else:
        st.success("Nenhuma sugestão: o README atende a todos os critérios.")
    if feedback.pontos_fortes:
        with st.expander("O que já está bom"):
            for ponto in feedback.pontos_fortes:
                st.markdown(f"- {ponto}")


def main() -> None:
    st.set_page_config(page_title="Mentor Projetos", page_icon="🎓")
    st.title("Mentor Projetos")
    st.caption("Desafios mensais por disciplina e feedback no README. O projeto é seu; o agente só orienta.")

    mentor = _obter_mentor()
    if st.session_state["modo"] == MODO_OFFLINE:
        st.warning(AVISO_OFFLINE)
    else:
        st.info(AVISO_GEMINI)

    perfil = _barra_lateral()
    sessao = _sessao_do_perfil(mentor, perfil)
    _passo_material(sessao)
    _passo_desafio(sessao)
    _passo_avaliacao(sessao)


main()
