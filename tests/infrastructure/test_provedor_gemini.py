from types import SimpleNamespace

import pytest

from mentor.application.portas import ErroDoProvedor, ProvedorDeIA, RequisicaoIA
from mentor.infrastructure.provedor_gemini import ProvedorGemini, criar_cliente_gemini

CANARIO = "canario-do-prompt-98765"


def requisicao(prompt_usuario="Avalie meu README.", prompt_sistema="Você é um mentor.", **extras):
    return RequisicaoIA(
        etapa="avaliador",
        prompt_sistema=prompt_sistema,
        prompt_usuario=prompt_usuario,
        prompt_versao="avaliador-v1",
        **extras,
    )


def cliente_falso(texto="Resposta do modelo.", uso=(10, 5), erro=None):
    """Imita só o pedaço do cliente do Gemini que o adaptador usa."""
    chamadas = []

    def generate_content(**kwargs):
        chamadas.append(kwargs)
        if erro is not None:
            raise erro
        metadados = None if uso is None else SimpleNamespace(
            prompt_token_count=uso[0], candidates_token_count=uso[1]
        )
        return SimpleNamespace(text=texto, usage_metadata=metadados)

    cliente = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    return cliente, chamadas


def test_implementa_a_porta():
    cliente, _ = cliente_falso()
    assert isinstance(ProvedorGemini(cliente, "modelo-x"), ProvedorDeIA)


def test_envia_modelo_prompt_e_instrucao_de_sistema():
    cliente, chamadas = cliente_falso()

    ProvedorGemini(cliente, "modelo-x").gerar(requisicao("meu prompt", "minha instrução"))

    assert chamadas == [
        {
            "model": "modelo-x",
            "contents": "meu prompt",
            "config": {"system_instruction": "minha instrução"},
        }
    ]


def test_devolve_texto_modelo_e_tokens():
    cliente, _ = cliente_falso(texto="Ótimo README!", uso=(120, 40))

    resposta = ProvedorGemini(cliente, "modelo-x").gerar(requisicao())

    assert resposta.texto == "Ótimo README!"
    assert resposta.modelo == "modelo-x"
    assert (resposta.tokens_entrada, resposta.tokens_saida) == (120, 40)


@pytest.mark.parametrize("uso", [None, (None, None)])
def test_tokens_ausentes_viram_zero(uso):
    cliente, _ = cliente_falso(uso=uso)

    resposta = ProvedorGemini(cliente, "modelo-x").gerar(requisicao())

    assert (resposta.tokens_entrada, resposta.tokens_saida) == (0, 0)


@pytest.mark.parametrize("texto", [None, ""])
def test_resposta_sem_texto_vira_erro_do_provedor(texto):
    cliente, _ = cliente_falso(texto=texto)

    with pytest.raises(ErroDoProvedor):
        ProvedorGemini(cliente, "modelo-x").gerar(requisicao())


def test_falha_do_cliente_vira_erro_do_provedor_sem_vazar_o_prompt():
    erro_original = RuntimeError(f"falhou ao processar: {CANARIO}")
    cliente, _ = cliente_falso(erro=erro_original)

    with pytest.raises(ErroDoProvedor) as capturado:
        ProvedorGemini(cliente, "modelo-x").gerar(requisicao(prompt_usuario=CANARIO))

    assert CANARIO not in str(capturado.value)
    assert "RuntimeError" in str(capturado.value)


def test_erro_informa_o_codigo_http_quando_existe():
    erro_original = RuntimeError("limite")
    erro_original.code = 429
    cliente, _ = cliente_falso(erro=erro_original)

    with pytest.raises(ErroDoProvedor) as capturado:
        ProvedorGemini(cliente, "modelo-x").gerar(requisicao())

    assert "429" in str(capturado.value)


@pytest.mark.parametrize("modelo", ["", "   "])
def test_rejeita_modelo_vazio(modelo):
    cliente, _ = cliente_falso()
    with pytest.raises(ValueError):
        ProvedorGemini(cliente, modelo)


@pytest.mark.parametrize("chave", ["", "   "])
def test_nao_cria_cliente_sem_chave(chave):
    with pytest.raises(ValueError):
        criar_cliente_gemini(chave)


def test_pede_resposta_em_json_ao_modelo_quando_a_requisicao_exige():
    # Sem isso o modelo pode devolver JSON quebrado (escape de acento inválido, por exemplo).
    cliente, chamadas = cliente_falso()

    ProvedorGemini(cliente, "modelo-x").gerar(requisicao("p", "s", resposta_em_json=True))

    assert chamadas[0]["config"] == {"system_instruction": "s", "response_mime_type": "application/json"}


def test_nao_forca_json_quando_a_requisicao_nao_pede():
    cliente, chamadas = cliente_falso()

    ProvedorGemini(cliente, "modelo-x").gerar(requisicao("p", "s"))

    assert "response_mime_type" not in chamadas[0]["config"]
