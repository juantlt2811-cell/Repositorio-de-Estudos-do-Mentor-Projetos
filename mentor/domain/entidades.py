"""Entidades do domínio. Só Python puro: nenhuma dependência de fora."""

from __future__ import annotations

import re
from dataclasses import dataclass

# Referência pseudônima do aluno: nada de nome, e-mail ou espaços.
_REFERENCIA_PSEUDONIMA = re.compile(r"^[A-Za-z0-9_-]{4,64}$")

MAXIMO_DE_SUGESTOES = 5


class ErroDeDominio(ValueError):
    """Uma regra do domínio foi violada."""


def _exigir_texto(valor: str, nome: str) -> None:
    if not isinstance(valor, str) or not valor.strip():
        raise ErroDeDominio(f"{nome} não pode ficar em branco.")


@dataclass(frozen=True)
class PerfilAcademico:
    aluno_ref: str
    curso: str
    semestre: int
    materia: str

    def __post_init__(self) -> None:
        if not isinstance(self.aluno_ref, str) or not _REFERENCIA_PSEUDONIMA.match(self.aluno_ref):
            raise ErroDeDominio(
                "aluno_ref deve ser um identificador pseudônimo "
                "(4 a 64 caracteres: letras, números, '_' ou '-')."
            )
        _exigir_texto(self.curso, "curso")
        _exigir_texto(self.materia, "materia")
        if type(self.semestre) is not int or not 1 <= self.semestre <= 12:
            raise ErroDeDominio("semestre deve ser um número inteiro entre 1 e 12.")


@dataclass(frozen=True)
class MapaDeTopicos:
    materia: str
    topicos: tuple[str, ...]

    def __post_init__(self) -> None:
        _exigir_texto(self.materia, "materia")
        if not self.topicos:
            raise ErroDeDominio("O mapa precisa ter ao menos um tópico.")
        for topico in self.topicos:
            _exigir_texto(topico, "topico")


@dataclass(frozen=True)
class Desafio:
    titulo: str
    enunciado: str
    requisitos_obrigatorios: tuple[str, ...]
    criterios_de_aceite: tuple[str, ...]
    desafios_extras: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _exigir_texto(self.titulo, "titulo")
        _exigir_texto(self.enunciado, "enunciado")
        if not self.requisitos_obrigatorios:
            raise ErroDeDominio("O desafio precisa de ao menos um requisito obrigatório.")
        if not self.criterios_de_aceite:
            raise ErroDeDominio("O desafio precisa de ao menos um critério de aceite.")


@dataclass(frozen=True)
class Feedback:
    sugestoes: tuple[str, ...]
    pontos_fortes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.sugestoes and not self.pontos_fortes:
            raise ErroDeDominio("O feedback precisa ter ao menos uma sugestão ou um ponto forte.")
        if len(self.sugestoes) > MAXIMO_DE_SUGESTOES:
            raise ErroDeDominio(
                f"No máximo {MAXIMO_DE_SUGESTOES} sugestões por feedback, para manter o foco."
            )
