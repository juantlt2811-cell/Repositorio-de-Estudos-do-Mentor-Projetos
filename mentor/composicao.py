"""Composição: o único lugar que conhece todas as peças e liga uma na outra.

As camadas internas só conhecem portas. Aqui se escolhe o provedor (demonstração
offline ou Gemini), o sanitizador e o banco de logs, e se monta o Mentor.

Regra de segurança: o provedor, seja qual for, sempre sai embrulhado pelo
ProvedorProtegido. Não existe caminho até o modelo sem sanitização.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

from mentor.application.avaliar_readme import AvaliarReadme
from mentor.application.gerar_desafio import GerarDesafio
from mentor.application.gerar_mapa import GerarMapaDeTopicos
from mentor.application.montar_material import MontarMaterial
from mentor.application.orquestrador import Mentor
from mentor.application.portas import ProvedorDeIA
from mentor.application.provedor_com_alternativas import ProvedorComAlternativas
from mentor.application.provedor_protegido import ProvedorProtegido
from mentor.infrastructure.leitor_de_documentos import LeitorDeDocumentos
from mentor.infrastructure.logs_sqlite import RepositorioDeLogsSqlite
from mentor.infrastructure.provedor_demonstracao import ProvedorDeDemonstracao
from mentor.infrastructure.provedor_gemini import ProvedorGemini, criar_cliente_gemini
from mentor.infrastructure.sanitizador_regex import SanitizadorRegex

MODO_OFFLINE = "offline"
MODO_GEMINI = "gemini"
CAMINHO_PADRAO_DOS_LOGS = "data/logs.sqlite3"

VAR_MODO = "MENTOR_MODO"
VAR_LOGS = "MENTOR_LOGS"
VAR_CHAVE = "GEMINI_API_KEY"
VAR_MODELO = "GEMINI_MODEL"
VARIAVEIS_DE_AMBIENTE = (VAR_MODO, VAR_LOGS, VAR_CHAVE, VAR_MODELO)


class ErroDeConfiguracao(Exception):
    """Configuração inválida. A mensagem cita o nome da variável, nunca o valor."""


@dataclass(frozen=True)
class Configuracao:
    modo: str = MODO_OFFLINE
    caminho_dos_logs: str = CAMINHO_PADRAO_DOS_LOGS
    gemini_api_key: str = field(default="", repr=False)  # repr=False: a chave não vai para logs
    gemini_modelo: str = ""
    nomes_conhecidos: tuple[str, ...] = ()

    @property
    def gemini_modelos(self) -> tuple[str, ...]:
        """GEMINI_MODEL aceita vários modelos separados por vírgula, em ordem de preferência."""
        modelos: list[str] = []
        for nome in self.gemini_modelo.split(","):
            nome = nome.strip()
            if nome and nome not in modelos:
                modelos.append(nome)
        return tuple(modelos)

    def __post_init__(self) -> None:
        if self.modo not in (MODO_OFFLINE, MODO_GEMINI):
            raise ErroDeConfiguracao(f"{VAR_MODO} deve ser '{MODO_OFFLINE}' ou '{MODO_GEMINI}'.")
        if self.modo == MODO_GEMINI:
            if not self.gemini_api_key.strip():
                raise ErroDeConfiguracao(f"{VAR_CHAVE} é obrigatória no modo {MODO_GEMINI}.")
            if not self.gemini_modelos:
                raise ErroDeConfiguracao(f"{VAR_MODELO} é obrigatório no modo {MODO_GEMINI}.")


def _ler(ambiente: Mapping[str, str], nome: str, padrao: str = "") -> str:
    return (ambiente.get(nome) or "").strip() or padrao


def configuracao_do_ambiente(ambiente: Mapping[str, str] | None = None) -> Configuracao:
    ambiente = os.environ if ambiente is None else ambiente
    return Configuracao(
        modo=_ler(ambiente, VAR_MODO, MODO_OFFLINE).lower(),
        caminho_dos_logs=_ler(ambiente, VAR_LOGS, CAMINHO_PADRAO_DOS_LOGS),
        gemini_api_key=_ler(ambiente, VAR_CHAVE),
        gemini_modelo=_ler(ambiente, VAR_MODELO),
    )


def _preparar_caminho(caminho: str) -> str:
    pasta = os.path.dirname(caminho)
    if caminho != ":memory:" and pasta:
        os.makedirs(pasta, exist_ok=True)
    return caminho


def criar_provedor(configuracao: Configuracao) -> ProvedorDeIA:
    """O provedor "cru" da configuração, ainda sem a proteção de dados pessoais."""
    if configuracao.modo == MODO_GEMINI:
        cliente = criar_cliente_gemini(configuracao.gemini_api_key)
        provedores = [ProvedorGemini(cliente, modelo) for modelo in configuracao.gemini_modelos]
        return provedores[0] if len(provedores) == 1 else ProvedorComAlternativas(provedores)
    return ProvedorDeDemonstracao()


@dataclass(frozen=True)
class CasosDeUso:
    """Tudo já ligado: provedor protegido, sanitizador e logs."""

    montar_material: MontarMaterial
    gerar_mapa: GerarMapaDeTopicos
    gerar_desafio: GerarDesafio
    avaliar_readme: AvaliarReadme

    def criar_mentor(self) -> Mentor:
        return Mentor(self.montar_material, self.gerar_mapa, self.gerar_desafio, self.avaliar_readme)


def montar_casos_de_uso(configuracao: Configuracao, provedor_base: ProvedorDeIA | None = None) -> CasosDeUso:
    """`provedor_base` existe para testes e para o roteiro de calibração; em uso normal vem da configuração."""
    sanitizador = SanitizadorRegex(configuracao.nomes_conhecidos)
    logs = RepositorioDeLogsSqlite(_preparar_caminho(configuracao.caminho_dos_logs), sanitizador)
    provedor = ProvedorProtegido(provedor_base or criar_provedor(configuracao), sanitizador)
    return CasosDeUso(
        MontarMaterial(LeitorDeDocumentos()),
        GerarMapaDeTopicos(provedor, logs),
        GerarDesafio(provedor, logs),
        AvaliarReadme(provedor, logs),
    )


def montar_mentor(configuracao: Configuracao, provedor_base: ProvedorDeIA | None = None) -> Mentor:
    return montar_casos_de_uso(configuracao, provedor_base).criar_mentor()
