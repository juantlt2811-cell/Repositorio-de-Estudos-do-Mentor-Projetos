"""Portas: contratos que a aplicação exige do mundo externo.

Os casos de uso dependem destas interfaces, nunca das implementações.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class RequisicaoIA:
    etapa: str
    prompt_sistema: str
    prompt_usuario: str
    prompt_versao: str


@dataclass(frozen=True)
class RespostaIA:
    texto: str
    modelo: str
    tokens_entrada: int = 0
    tokens_saida: int = 0


@dataclass(frozen=True)
class Achado:
    """Um dado pessoal encontrado. Guarda só tipo e posição, nunca o trecho,
    para o achado não virar um novo vazamento em logs e mensagens de erro."""

    tipo: str
    inicio: int
    fim: int


@runtime_checkable
class ProvedorDeIA(Protocol):
    def gerar(self, requisicao: RequisicaoIA) -> RespostaIA: ...


@runtime_checkable
class Sanitizador(Protocol):
    def sanitizar(self, texto: str) -> str: ...

    def detectar(self, texto: str) -> list[Achado]: ...
