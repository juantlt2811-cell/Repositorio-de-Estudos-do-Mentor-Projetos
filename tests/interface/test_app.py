from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from mentor.application.portas import ErroDoProvedor
from mentor.application.provedor_protegido import DadoPessoalDetectado
from mentor.composicao import montar_mentor as montar_mentor_real
from tests.application.apoio import ProvedorQueFalha
from tests.infrastructure.apoio_pdf import pdf_com_paginas, pdf_com_senha

APP = str(Path(__file__).resolve().parent.parent.parent / "mentor" / "interface" / "app.py")
MATERIAL = "- HTML básico\n- CSS básico\n- Git e GitHub"
README_COMPLETO = (
    "# Minha página\n\nPara rodar, abra o index.html. Exemplo em captura.png, estrutura de pastas, "
    "feito por mim. Uso de IA: só para tirar dúvidas.\n" + "texto " * 50
)


@pytest.fixture(autouse=True)
def ambiente_limpo(monkeypatch):
    for nome in ("MENTOR_MODO", "GEMINI_API_KEY", "GEMINI_MODEL"):
        monkeypatch.delenv(nome, raising=False)
    monkeypatch.setenv("MENTOR_LOGS", ":memory:")


def abrir():
    app = AppTest.from_file(APP, default_timeout=15)
    app.run()
    return app


def clicar(app, chave):
    app.button(key=chave).click()
    app.run()


def mapa_pronto(app, material=MATERIAL):
    app.text_area(key="material").set_value(material)
    clicar(app, "gerar_mapa")


def desafio_pronto(app):
    mapa_pronto(app)
    clicar(app, "propor_desafio")


def textos(app):
    return " ".join(m.value for m in app.markdown)


def erros(app):
    return [e.value for e in app.error]


def test_abre_sem_erro_e_avisa_que_e_demonstracao_offline():
    app = abrir()

    assert not app.exception and erros(app) == []
    assert "offline" in app.warning[0].value.lower()
    assert [s.value for s in app.subheader] == [
        "1. Material da disciplina",
        "2. Desafio do mês",
        "3. Avaliação do README",
    ]


def test_o_fluxo_completo_funciona_na_tela():
    app = abrir()

    mapa_pronto(app)
    assert "- HTML básico" in textos(app)

    clicar(app, "propor_desafio")
    assert "Projeto do mês: HTML básico" in textos(app)
    assert "Critérios de aceite" in textos(app)

    app.text_area(key="readme").set_value("# Só um título")
    clicar(app, "avaliar")
    assert "O que melhorar" in textos(app)
    assert not app.exception and erros(app) == []


def test_readme_completo_mostra_sucesso_sem_sugestoes():
    app = abrir()
    desafio_pronto(app)

    app.text_area(key="readme").set_value(README_COMPLETO)
    clicar(app, "avaliar")

    assert "Nenhuma sugestão" in app.success[0].value
    assert "O que melhorar" not in textos(app)


def test_o_estudante_pode_reenviar_o_readme():
    app = abrir()
    desafio_pronto(app)

    app.text_area(key="readme").set_value("# Só um título")
    clicar(app, "avaliar")
    app.text_area(key="readme").set_value(README_COMPLETO)
    clicar(app, "avaliar")

    assert "Nenhuma sugestão" in app.success[0].value


def test_propor_desafio_antes_do_mapa_mostra_o_aviso_de_ordem():
    app = abrir()

    clicar(app, "propor_desafio")

    assert erros(app) == ["Prepare a matéria antes de propor o desafio."]


def test_avaliar_antes_do_desafio_mostra_o_aviso_de_ordem():
    app = abrir()
    mapa_pronto(app)

    app.text_area(key="readme").set_value("# t")
    clicar(app, "avaliar")

    assert erros(app) == ["Proponha o desafio antes de avaliar a entrega."]


def test_material_em_branco_mostra_erro_amigavel_em_vez_de_quebrar():
    app = abrir()

    mapa_pronto(app, material="   ")

    assert erros(app) == ["O material não pode ficar em branco. Cole o texto ou envie um documento."]
    assert not app.exception


def test_readme_em_branco_mostra_erro_amigavel():
    app = abrir()
    desafio_pronto(app)

    clicar(app, "avaliar")

    assert erros(app) == ["O README não pode ficar em branco."]


def test_perfil_invalido_mostra_o_erro_na_barra_lateral_e_nao_quebra():
    app = abrir()

    app.sidebar.text_input(key="aluno_ref").set_value("Maria Silva")
    app.run()

    assert not app.exception
    assert any("aluno_ref" in e.value for e in app.sidebar.error)
    assert len(app.text_area) == 0  # o corpo da página não é desenhado


def test_mudar_o_semestre_comeca_uma_sessao_nova_e_some_o_desafio():
    app = abrir()
    desafio_pronto(app)
    assert "Projeto do mês" in textos(app)

    app.sidebar.number_input(key="semestre").set_value(5)
    app.run()

    assert "Projeto do mês" not in textos(app)
    assert app.text_area(key="material").value == MATERIAL  # o texto digitado continua na tela


def test_o_nivel_mostrado_acompanha_o_semestre():
    app = abrir()
    assert "guiado" in " ".join(c.value for c in app.sidebar.caption)

    app.sidebar.number_input(key="semestre").set_value(6)
    app.run()

    assert "avancado" in " ".join(c.value for c in app.sidebar.caption)


def test_configuracao_invalida_mostra_erro_que_cita_so_a_variavel(monkeypatch):
    monkeypatch.setenv("MENTOR_MODO", "producao")

    app = abrir()

    assert not app.exception
    assert len(app.error) == 1 and "MENTOR_MODO" in app.error[0].value
    assert len(app.text_area) == 0  # a tela não segue adiante


def test_modo_gemini_mostra_aviso_de_dados_ficticios(monkeypatch):
    monkeypatch.setenv("MENTOR_MODO", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "chave-de-teste")
    monkeypatch.setenv("GEMINI_MODEL", "modelo-x")
    monkeypatch.setattr(
        "mentor.composicao.criar_cliente_gemini", lambda chave: object()
    )

    app = abrir()

    assert not app.exception and app.warning == []
    assert "fictícios" in app.info[0].value
    assert "chave-de-teste" not in textos(app)


@pytest.mark.parametrize(
    "falha, esperado, vazamento",
    [
        (ErroDoProvedor("segredo-do-modelo"), "O provedor de IA não respondeu. Tente de novo em instantes.", "segredo-do-modelo"),
        (DadoPessoalDetectado("segredo-do-aluno"), "Encontramos dados pessoais", "segredo-do-aluno"),
    ],
)
def test_falhas_do_provedor_viram_mensagem_fixa_sem_repetir_o_texto_original(monkeypatch, falha, esperado, vazamento):
    def com_falha(configuracao, provedor_base=None):
        return montar_mentor_real(configuracao, provedor_base=ProvedorQueFalha(falha))

    monkeypatch.setattr("mentor.composicao.montar_mentor", com_falha)
    app = abrir()

    mapa_pronto(app)

    assert len(app.error) == 1 and esperado in app.error[0].value
    assert vazamento not in app.error[0].value and not app.exception


def test_resposta_fora_do_formato_vira_mensagem_fixa(monkeypatch):
    from mentor.application.portas import RespostaIA

    class ProvedorQueFalaBobagem:
        def gerar(self, requisicao):
            return RespostaIA(texto="isto não é json: segredo-do-modelo", modelo="x")

    def com_bobagem(configuracao, provedor_base=None):
        return montar_mentor_real(configuracao, provedor_base=ProvedorQueFalaBobagem())

    monkeypatch.setattr("mentor.composicao.montar_mentor", com_bobagem)
    app = abrir()

    mapa_pronto(app)

    assert app.error[0].value == "A IA devolveu uma resposta fora do formato esperado. Tente de novo."
    assert "segredo-do-modelo" not in app.error[0].value


# --- Documentos da disciplina -----------------------------------------------


def enviar(app, *arquivos):
    app.file_uploader(key="documentos").set_value(list(arquivos))
    clicar(app, "gerar_mapa")


def test_o_mapa_pode_sair_de_um_documento_de_texto_enviado():
    app = abrir()

    enviar(app, ("plano.txt", "- HTML básico\n- Git e GitHub".encode("utf-8"), "text/plain"))

    assert "- HTML básico" in textos(app) and "- Git e GitHub" in textos(app)
    assert erros(app) == [] and not app.exception


def test_o_mapa_pode_sair_de_um_pdf_enviado():
    pdf = pdf_com_paginas(["Banco de Dados\nModelagem relacional"])
    app = abrir()

    enviar(app, ("plano.pdf", pdf, "application/pdf"))

    assert "- Banco de Dados" in textos(app) and "- Modelagem relacional" in textos(app)


def test_texto_e_documento_juntos_valem_os_dois():
    app = abrir()
    app.text_area(key="material").set_value("- Tópico digitado")

    enviar(app, ("plano.txt", "- Tópico do arquivo".encode("utf-8"), "text/plain"))

    assert "- Tópico digitado" in textos(app) and "- Tópico do arquivo" in textos(app)


def test_documento_ilegivel_mostra_o_nome_e_o_motivo_sem_quebrar():
    app = abrir()

    enviar(app, ("trancado.pdf", pdf_com_senha(), "application/pdf"))

    assert erros(app) == ["trancado.pdf: O PDF tem senha. Envie uma versão sem senha."]
    assert not app.exception and "secreto" not in textos(app)


def test_a_tela_aceita_so_pdf_txt_e_md_e_varios_arquivos():
    app = abrir()

    campo = app.file_uploader(key="documentos")

    assert sorted(campo.allowed_type) == [".md", ".pdf", ".txt"]
    assert campo.accept_multiple_files is True


def test_o_proprio_campo_de_upload_barra_outros_formatos():
    app = abrir()

    app.file_uploader(key="documentos").set_value([("slides.docx", b"x", "application/octet-stream")])
    app.run()

    assert "Invalid file extension" in app.exception[0].message
