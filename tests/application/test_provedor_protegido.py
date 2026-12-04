import pytest

from mentor.application.portas import ProvedorDeIA, RequisicaoIA
from mentor.application.provedor_protegido import DadoPessoalDetectado, ProvedorProtegido
from mentor.infrastructure.provedor_falso import ProvedorFalso
from mentor.infrastructure.sanitizador_regex import SanitizadorRegex

NOME = "Zeferina Canário"

# Marcadores falsos plantados nos dados de entrada. Nenhum pode chegar ao provedor.
PEDACOS_PROIBIDOS = [
    "canario.aluno@exemplo.com",
    "123.456.789-09",
    "98765-4321",
    "canario-aluno",
    "Zeferina",
    "Canário",
]

README_COM_DADOS_PESSOAIS = f"""# Meu projeto
Autora: {NOME}
Contato: canario.aluno@exemplo.com
CPF: 123.456.789-09
Tel: (11) 98765-4321
LinkedIn: https://www.linkedin.com/in/canario-aluno
Repo: https://github.com/canario-aluno/meu-projeto
Demo: https://canario-aluno.github.io/meu-projeto/
## O que aprendi
Aprendi Flexbox."""


class SanitizadorQueNaoLimpa:
    """Dublê defeituoso: finge sanitizar, mas devolve o texto como veio."""

    def sanitizar(self, texto):
        return texto

    def detectar(self, texto):
        return SanitizadorRegex().detectar(texto)


def requisicao(usuario, sistema="Você é um mentor.", etapa="avaliador"):
    return RequisicaoIA(
        etapa=etapa,
        prompt_sistema=sistema,
        prompt_usuario=usuario,
        prompt_versao="avaliador-teste-v1",
    )


@pytest.fixture
def falso():
    return ProvedorFalso(texto_padrao="Feedback simulado")


@pytest.fixture
def protegido(falso):
    return ProvedorProtegido(falso, SanitizadorRegex(nomes_conhecidos=[NOME]))


def test_implementa_a_porta(protegido):
    assert isinstance(protegido, ProvedorDeIA)


def test_nenhum_marcador_falso_chega_ao_provedor(protegido, falso):
    protegido.gerar(requisicao(README_COM_DADOS_PESSOAIS))

    enviada = falso.requisicoes[0]
    texto_enviado = enviada.prompt_sistema + enviada.prompt_usuario
    for pedaco in PEDACOS_PROIBIDOS:
        assert pedaco not in texto_enviado
    assert "Aprendi Flexbox." in enviada.prompt_usuario


def test_prompt_de_sistema_tambem_e_limpo(protegido, falso):
    protegido.gerar(requisicao("texto neutro", sistema="Avalie o trabalho de canario.aluno@exemplo.com"))

    assert "canario.aluno@exemplo.com" not in falso.requisicoes[0].prompt_sistema


def test_preserva_etapa_e_versao_do_prompt(protegido, falso):
    protegido.gerar(requisicao("texto neutro"))

    enviada = falso.requisicoes[0]
    assert enviada.etapa == "avaliador"
    assert enviada.prompt_versao == "avaliador-teste-v1"


def test_devolve_a_resposta_do_provedor(protegido):
    assert protegido.gerar(requisicao("texto neutro")).texto == "Feedback simulado"


def test_texto_sem_dado_pessoal_passa_intacto(protegido, falso):
    protegido.gerar(requisicao("Meu projeto usa HTML e CSS."))

    assert falso.requisicoes[0].prompt_usuario == "Meu projeto usa HTML e CSS."


def test_falha_fechada_quando_a_limpeza_falha(falso):
    protegido = ProvedorProtegido(falso, SanitizadorQueNaoLimpa())

    with pytest.raises(DadoPessoalDetectado) as erro:
        protegido.gerar(requisicao("Contato: canario.aluno@exemplo.com"))

    assert falso.requisicoes == []
    assert "EMAIL" in erro.value.tipos
    assert "canario.aluno@exemplo.com" not in str(erro.value)


def test_isolamento_entre_alunos(protegido, falso):
    protegido.gerar(requisicao(README_COM_DADOS_PESSOAIS + "\nMARCADOR-UNICO-DO-ALUNO-A"))
    protegido.gerar(requisicao("Projeto do aluno B, só HTML."))

    requisicao_b = falso.requisicoes[1]
    texto_b = requisicao_b.prompt_sistema + requisicao_b.prompt_usuario
    assert "MARCADOR-UNICO-DO-ALUNO-A" not in texto_b
    for pedaco in PEDACOS_PROIBIDOS:
        assert pedaco not in texto_b
