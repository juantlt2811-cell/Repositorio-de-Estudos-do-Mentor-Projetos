"""Leitura segura da resposta do modelo.

Modelos costumam embrulhar o JSON em texto ou em cercas de código (```json).
Este módulo extrai o JSON e, se não der, falha com uma mensagem fixa: o texto
da resposta nunca entra na mensagem de erro, para não vazar para logs.
"""

from __future__ import annotations

import json


class ErroDeFormatoDaResposta(Exception):
    """A resposta do modelo não veio no formato combinado."""


def extrair_json(texto: str) -> dict:
    inicio = texto.find("{")
    fim = texto.rfind("}")
    if inicio == -1 or fim <= inicio:
        raise ErroDeFormatoDaResposta("A resposta do modelo não contém JSON.")
    try:
        return json.loads(texto[inicio : fim + 1])
    except json.JSONDecodeError:
        raise ErroDeFormatoDaResposta("A resposta do modelo não é um JSON válido.") from None