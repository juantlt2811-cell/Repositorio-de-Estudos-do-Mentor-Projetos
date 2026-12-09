import pytest

from mentor.application.portas import ErroDeLeituraDoDocumento, LeitorDeDocumento
from mentor.infrastructure.leitor_de_documentos import (
    MAXIMO_DE_PAGINAS,
    TAMANHO_MAXIMO_DO_ARQUIVO,
    LeitorDeDocumentos,
)
from tests.infrastructure.apoio_pdf import pdf_com_paginas, pdf_com_senha

leitor = LeitorDeDocumentos()


def test_implementa_a_porta():
    assert isinstance(leitor, LeitorDeDocumento)


# --- texto -------------------------------------------------------------------


@pytest.mark.parametrize("nome", ["plano.txt", "plano.md", "PLANO.TXT", "Aula.Md"])
def test_le_texto_puro_e_markdown_ignorando_maiusculas_na_extensao(nome):
    assert leitor.ler(nome, "# Aula 1\nHTML básico".encode("utf-8")) == "# Aula 1\nHTML básico"


def test_texto_utf8_com_bom_nao_deixa_o_marcador_no_inicio():
    assert leitor.ler("a.txt", "﻿Olá".encode("utf-8")) == "Olá"


def test_texto_salvo_pelo_bloco_de_notas_antigo_em_cp1252_ainda_e_lido():
    assert leitor.ler("a.txt", "Programação é ação".encode("cp1252")) == "Programação é ação"


def test_arquivo_binario_disfarcado_de_txt_e_recusado():
    with pytest.raises(ErroDeLeituraDoDocumento) as erro:
        leitor.ler("a.txt", b"\x00\x01\x02binario")
    assert "texto" in str(erro.value)


# --- pdf ---------------------------------------------------------------------


def test_le_o_texto_de_um_pdf_com_acentos():
    pdf = pdf_com_paginas(["Fundamentos de Programação\nAula 1: variáveis"])

    texto = leitor.ler("plano.pdf", pdf)

    assert "Fundamentos de Programação" in texto and "Aula 1: variáveis" in texto


def test_junta_as_paginas_na_ordem():
    pdf = pdf_com_paginas(["Primeira página", "Segunda página", "Terceira página"])

    texto = leitor.ler("plano.pdf", pdf)

    assert texto.index("Primeira") < texto.index("Segunda") < texto.index("Terceira")


def test_pdf_com_parenteses_e_barras_no_texto_nao_quebra():
    assert "f(x) = a\\b" in leitor.ler("a.pdf", pdf_com_paginas(["f(x) = a\\b"]))


def test_pdf_corrompido_e_recusado_com_mensagem_fixa():
    with pytest.raises(ErroDeLeituraDoDocumento) as erro:
        leitor.ler("a.pdf", b"%PDF-1.4 isto nao e um pdf de verdade")
    assert "PDF" in str(erro.value)


def test_pdf_com_senha_e_recusado_sem_tentar_abrir():
    with pytest.raises(ErroDeLeituraDoDocumento) as erro:
        leitor.ler("a.pdf", pdf_com_senha())
    assert "senha" in str(erro.value) and "secreto" not in str(erro.value)


def test_pdf_sem_texto_avisa_que_pode_ser_imagem_escaneada():
    with pytest.raises(ErroDeLeituraDoDocumento) as erro:
        leitor.ler("a.pdf", pdf_com_paginas(["", ""]))
    assert "escaneado" in str(erro.value)


def test_pdf_com_paginas_demais_e_recusado():
    pdf = pdf_com_paginas(["x"] * (MAXIMO_DE_PAGINAS + 1))

    with pytest.raises(ErroDeLeituraDoDocumento) as erro:
        leitor.ler("a.pdf", pdf)

    assert str(MAXIMO_DE_PAGINAS) in str(erro.value)


def test_pdf_no_limite_de_paginas_e_aceito():
    assert leitor.ler("a.pdf", pdf_com_paginas(["x"] * MAXIMO_DE_PAGINAS))


# --- regras gerais -----------------------------------------------------------


@pytest.mark.parametrize("nome", ["plano.docx", "programa.exe", "sem_extensao", "foto.png", ".pdf.txt.bak"])
def test_formato_nao_suportado_e_recusado_e_lista_os_aceitos(nome):
    with pytest.raises(ErroDeLeituraDoDocumento) as erro:
        leitor.ler(nome, b"qualquer coisa")
    assert "PDF, TXT ou MD" in str(erro.value)


def test_arquivo_vazio_e_recusado():
    with pytest.raises(ErroDeLeituraDoDocumento) as erro:
        leitor.ler("a.txt", b"")
    assert "vazio" in str(erro.value)


def test_arquivo_so_com_espacos_e_tratado_como_sem_texto():
    with pytest.raises(ErroDeLeituraDoDocumento):
        leitor.ler("a.md", b"  \n \t ")


def test_arquivo_grande_demais_e_recusado_antes_de_ser_lido():
    with pytest.raises(ErroDeLeituraDoDocumento) as erro:
        leitor.ler("a.txt", b"x" * (TAMANHO_MAXIMO_DO_ARQUIVO + 1))
    assert "5 MB" in str(erro.value)


def test_o_tamanho_maximo_e_aceito():
    assert leitor.ler("a.txt", b"x" * TAMANHO_MAXIMO_DO_ARQUIVO)
