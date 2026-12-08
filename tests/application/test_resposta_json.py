import pytest

from mentor.application.resposta_json import ErroDeFormatoDaResposta, extrair_json


def test_le_json_puro():
    assert extrair_json('{"topicos": ["HTML", "CSS"]}') == {"topicos": ["HTML", "CSS"]}


@pytest.mark.parametrize(
    "texto",
    [
        '```json\n{"a": 1}\n```',
        '```\n{"a": 1}\n```',
        'Claro! Aqui está o resultado:\n{"a": 1}\nEspero ter ajudado.',
    ],
)
def test_le_json_embrulhado_em_cerca_ou_texto(texto):
    assert extrair_json(texto) == {"a": 1}


@pytest.mark.parametrize("texto", ["", "sem json aqui", "só uma chave {", "} invertido {"])
def test_texto_sem_json_vira_erro_de_formato(texto):
    with pytest.raises(ErroDeFormatoDaResposta):
        extrair_json(texto)


def test_json_quebrado_vira_erro_de_formato():
    with pytest.raises(ErroDeFormatoDaResposta):
        extrair_json('{"topicos": ["HTML",}')


def test_mensagem_de_erro_nao_vaza_o_texto_da_resposta():
    canario = "canario-da-resposta-24680"
    with pytest.raises(ErroDeFormatoDaResposta) as capturado:
        extrair_json(f'{{"topicos": [{canario},}}')

    assert canario not in str(capturado.value)