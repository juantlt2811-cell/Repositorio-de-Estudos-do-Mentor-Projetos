from mentor.application.portas import ProvedorDeIA, RequisicaoIA
from mentor.infrastructure.provedor_falso import ProvedorFalso


def requisicao(etapa="gerador", usuario="um dois três"):
    return RequisicaoIA(
        etapa=etapa,
        prompt_sistema="Você é um mentor.",
        prompt_usuario=usuario,
        prompt_versao="teste-v1",
    )


def test_implementa_a_porta():
    assert isinstance(ProvedorFalso(), ProvedorDeIA)


def test_registra_cada_requisicao_recebida():
    falso = ProvedorFalso()
    a, b = requisicao(usuario="primeira"), requisicao(usuario="segunda")
    falso.gerar(a)
    falso.gerar(b)
    assert falso.requisicoes == [a, b]


def test_responde_com_o_texto_padrao():
    resposta = ProvedorFalso(texto_padrao="resposta fixa").gerar(requisicao())
    assert resposta.texto == "resposta fixa"
    assert resposta.modelo == "falso-1"


def test_responde_por_etapa_quando_configurado():
    falso = ProvedorFalso(
        texto_padrao="padrão",
        respostas_por_etapa={"avaliador": "feedback pronto"},
    )
    assert falso.gerar(requisicao(etapa="avaliador")).texto == "feedback pronto"


def test_etapa_sem_resposta_configurada_usa_o_texto_padrao():
    falso = ProvedorFalso(texto_padrao="padrão", respostas_por_etapa={"avaliador": "x"})
    assert falso.gerar(requisicao(etapa="gerador")).texto == "padrão"


def test_conta_tokens_de_forma_aproximada():
    resposta = ProvedorFalso(texto_padrao="uma duas").gerar(requisicao())
    assert resposta.tokens_entrada > 0
    assert resposta.tokens_saida == 2
