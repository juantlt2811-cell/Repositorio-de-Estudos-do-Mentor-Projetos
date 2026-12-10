"""Portas: contratos que a aplicação exige do mundo externo.

Os casos de uso dependem destas interfaces, nunca das implementações.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class RequisicaoIA:
    etapa: str
    prompt_sistema: str
    prompt_usuario: str
    prompt_versao: str
    resposta_em_json: bool = False  # pede ao provedor que garanta JSON válido, se ele souber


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


class ErroDoProvedor(Exception):
    """Falha ao falar com o provedor de IA. A mensagem nunca carrega o texto enviado."""


class ErroDeLeituraDoDocumento(Exception):
    """Não foi possível ler um documento. A mensagem é fixa e nunca traz o conteúdo dele."""


@dataclass(frozen=True)
class Documento:
    """Um arquivo enviado pelo usuário. O conteúdo fica fora do repr para não ir parar em logs."""

    nome: str
    conteudo: bytes = field(repr=False)


@runtime_checkable
class LeitorDeDocumento(Protocol):
    def ler(self, nome: str, conteudo: bytes) -> str:
        """Devolve o texto do documento ou levanta ErroDeLeituraDoDocumento."""
        ...


@runtime_checkable
class ProvedorDeIA(Protocol):
    def gerar(self, requisicao: RequisicaoIA) -> RespostaIA: ...


@runtime_checkable
class Sanitizador(Protocol):
    def sanitizar(self, texto: str) -> str: ...

    def detectar(self, texto: str) -> list[Achado]: ...


@dataclass(frozen=True)
class EventoDeLog:
    """Metadados de uma chamada ao modelo. Nunca contém o texto do aluno."""

    evento_id: str
    run_id: str
    etapa: str
    aluno_ref: str
    modelo: str
    prompt_versao: str
    criado_em: datetime
    tokens_entrada: int = 0
    tokens_saida: int = 0
    latencia_ms: int = 0
    flags: tuple[str, ...] = ()


@dataclass(frozen=True)
class ConteudoDeLog:
    """Texto enviado e recebido. Fica guardado por pouco tempo (expira_em)."""

    evento_id: str
    prompt: str
    resposta: str
    expira_em: datetime


@runtime_checkable
class RepositorioDeLogs(Protocol):
    def registrar(self, evento: EventoDeLog, conteudo: ConteudoDeLog | None = None) -> None: ...

    def listar_por_aluno(self, aluno_ref: str) -> list[EventoDeLog]: ...

    def buscar_conteudo(self, evento_id: str) -> ConteudoDeLog | None: ...

    def apagar_aluno(self, aluno_ref: str) -> int: ...

    def apagar_conteudo_expirado(self, agora: datetime) -> int: ...
