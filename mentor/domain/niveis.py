"""Régua de dificuldade dos desafios: o nível depende do ano do curso.

Regra pura do domínio, sem depender de IA nem de infraestrutura. Se a
universidade quiser outras faixas, só este arquivo muda.
"""

from __future__ import annotations

from enum import Enum

from mentor.domain.entidades import ErroDeDominio


class NivelDoDesafio(Enum):
    GUIADO = "guiado"
    INTERMEDIARIO = "intermediario"
    AVANCADO = "avancado"
    AUTONOMO = "autonomo"


_NIVEL_POR_ANO = {
    1: NivelDoDesafio.GUIADO,
    2: NivelDoDesafio.INTERMEDIARIO,
    3: NivelDoDesafio.AVANCADO,
    4: NivelDoDesafio.AUTONOMO,
}


def nivel_do_desafio(semestre: int) -> NivelDoDesafio:
    if type(semestre) is not int or not 1 <= semestre <= 12:
        raise ErroDeDominio("semestre deve ser um número inteiro entre 1 e 12.")
    ano = (semestre + 1) // 2
    return _NIVEL_POR_ANO[min(ano, 4)]