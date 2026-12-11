from pathlib import Path

import pytest

from mentor.application.portas import Documento
from mentor.composicao import Configuracao, montar_mentor
from mentor.domain.entidades import PerfilAcademico
from mentor.infrastructure.sanitizador_regex import SanitizadorRegex

PASTA = Path(__file__).resolve().parent.parent / "docs" / "demo"
ARQUIVOS = ["plano_de_ensino_fundamentos_web.txt", "readme_fraco.md", "readme_mediano.md", "readme_bom.md"]


def ler(nome):
    return (PASTA / nome).read_text(encoding="utf-8")


def sessao_offline():
    perfil = PerfilAcademico("aluno_demo", "ADS", 2, "Fundamentos Web")
    mentor = montar_mentor(Configuracao(caminho_dos_logs=":memory:"))
    return mentor.iniciar_sessao(perfil)


@pytest.mark.parametrize("nome", ARQUIVOS)
def test_o_material_da_demo_nao_tem_dado_pessoal(nome):
    achados = SanitizadorRegex().detectar(ler(nome))

    # O link do GitHub Pages do README bom é fictício e vira marcador de propósito.
    assert {a.tipo for a in achados} <= ({"LINK_PERFIL"} if nome == "readme_bom.md" else set())


def test_o_plano_da_demo_vira_um_mapa_de_topicos_no_modo_offline():
    sessao = sessao_offline()

    mapa = sessao.preparar_materia(documentos=[Documento("plano.txt", ler(ARQUIVOS[0]).encode("utf-8"))])

    assert len(mapa.topicos) == 6 and mapa.topicos[0].startswith("HTML semântico")
    assert any("Git" in t for t in mapa.topicos)


def test_no_modo_offline_o_readme_fraco_recebe_mais_sugestoes_que_o_bom():
    sessao = sessao_offline()
    sessao.preparar_materia(ler(ARQUIVOS[0]))
    sessao.propor_desafio()

    fraco = sessao.avaliar_entrega(ler("readme_fraco.md"))
    mediano = sessao.avaliar_entrega(ler("readme_mediano.md"))
    bom = sessao.avaliar_entrega(ler("readme_bom.md"))

    assert len(bom.sugestoes) <= 1
    assert len(bom.sugestoes) < len(mediano.sugestoes) <= len(fraco.sugestoes)
    assert len(fraco.sugestoes) >= 4


def test_o_roteiro_da_demo_cita_arquivos_e_comandos_que_existem():
    roteiro = (PASTA.parent / "roteiro-da-demo.md").read_text(encoding="utf-8")

    for nome in ARQUIVOS:
        assert nome in roteiro
    assert "python -m streamlit run mentor/interface/app.py" in roteiro
    assert "python -m calibracao.executar" in roteiro


def test_o_roteiro_da_demo_nao_traz_chave_nem_segredo():
    roteiro = (PASTA.parent / "roteiro-da-demo.md").read_text(encoding="utf-8")

    assert "AIza" not in roteiro  # prefixo das chaves do Google
    assert '$env:GEMINI_API_KEY = "..."' in roteiro


def test_o_readme_bom_mostra_a_imagem_com_a_sintaxe_de_imagem_do_markdown():
    # Achado da calibração: citar só o caminho da imagem faz o avaliador (com razão) pedir melhoria.
    assert "![" in ler("readme_bom.md") and "](docs/captura.png)" in ler("readme_bom.md")
