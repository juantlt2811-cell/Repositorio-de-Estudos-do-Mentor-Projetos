import pytest

from mentor.application.portas import Sanitizador
from mentor.infrastructure.sanitizador_regex import SanitizadorRegex

TEXTO_COM_TUDO = (
    "Autora: Zeferina Canário. Email ana.souza@exemplo.com. CPF 123.456.789-09. "
    "Zap (11) 98765-4321. LinkedIn https://www.linkedin.com/in/ana-souza-123. "
    "Repo https://github.com/anasouza/meu-site. Demo https://anasouza.github.io/meu-site/."
)


def test_implementa_a_porta():
    assert isinstance(SanitizadorRegex(), Sanitizador)


@pytest.mark.parametrize(
    "texto, marcador, original",
    [
        ("Contato: ana.souza@exemplo.com", "[EMAIL]", "ana.souza@exemplo.com"),
        ("CPF 123.456.789-09 ok", "[CPF]", "123.456.789-09"),
        ("CPF 12345678909 ok", "[CPF]", "12345678909"),
        ("Zap (11) 98765-4321 ok", "[TELEFONE]", "98765-4321"),
        ("Zap +55 11 98765-4321 ok", "[TELEFONE]", "98765-4321"),
        ("Perfil https://www.linkedin.com/in/ana-souza-123", "[LINK_PERFIL]", "ana-souza-123"),
        ("Repo https://github.com/anasouza/meu-site", "[LINK_PERFIL]", "anasouza"),
        ("Site https://anasouza.github.io/meu-site/", "[LINK_PERFIL]", "anasouza"),
    ],
)
def test_substitui_dado_pessoal(texto, marcador, original):
    limpo = SanitizadorRegex().sanitizar(texto)
    assert marcador in limpo
    assert original not in limpo


def test_substitui_nomes_conhecidos_inteiros_e_em_partes():
    san = SanitizadorRegex(nomes_conhecidos=["Zeferina Canário"])
    limpo = san.sanitizar("Projeto de Zeferina Canário. Feito por canário e ZEFERINA.").lower()
    assert "zeferina" not in limpo
    assert "canário" not in limpo
    assert "[nome]" in limpo


def test_nao_remove_palavras_de_ligacao_do_nome():
    san = SanitizadorRegex(nomes_conhecidos=["Ana dos Santos"])
    limpo = san.sanitizar("Os dos projetos de Ana dos Santos")
    assert "dos projetos" in limpo
    assert "Ana" not in limpo
    assert "Santos" not in limpo


def test_ignora_nomes_vazios():
    san = SanitizadorRegex(nomes_conhecidos=["", "   "])
    assert san.sanitizar("Texto normal") == "Texto normal"


def test_texto_sem_dado_pessoal_nao_muda():
    texto = "Meu projeto usa HTML, CSS e 3 imagens. Versão 2."
    assert SanitizadorRegex().sanitizar(texto) == texto


def test_e_idempotente():
    san = SanitizadorRegex(nomes_conhecidos=["Zeferina Canário"])
    uma_vez = san.sanitizar(TEXTO_COM_TUDO)
    assert san.sanitizar(uma_vez) == uma_vez


def test_detectar_informa_tipo_e_posicao_sem_expor_o_trecho():
    texto = "Email ana.souza@exemplo.com aqui"
    achados = SanitizadorRegex().detectar(texto)
    assert [a.tipo for a in achados] == ["EMAIL"]
    achado = achados[0]
    assert texto[achado.inicio : achado.fim] == "ana.souza@exemplo.com"
    assert not hasattr(achado, "trecho")


def test_detectar_nao_encontra_nada_depois_de_sanitizar():
    san = SanitizadorRegex(nomes_conhecidos=["Zeferina Canário"])
    assert san.detectar(TEXTO_COM_TUDO) != []
    assert san.detectar(san.sanitizar(TEXTO_COM_TUDO)) == []
