"""Guarda cada rodada de calibração, para acompanharmos a evolução ao longo do tempo.

Cada execução grava o próprio relatório (AAAA-MM-DD_HHMMSS.md) e acrescenta uma
linha em historico.md, com o que mudou entre uma rodada e outra: modelos,
versões dos prompts e commit do código.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from mentor.application import avaliar_readme, gerar_desafio, gerar_mapa

ARQUIVO_DO_HISTORICO = "historico.md"
COMMIT_DESCONHECIDO = "desconhecido"
CABECALHO = (
    "# Histórico das calibrações\n"
    "\n"
    "| Data | Modo | Modelos configurados | Modelos que responderam | Prompts | Commit "
    "| OK | Atenção | Falha | Chamadas | Duração | Relatório |\n"
    "|---|---|---|---|---|---|---|---|---|---|---|---|\n"
)


@dataclass(frozen=True)
class LinhaDoHistorico:
    quando: datetime
    modo: str
    modelos_configurados: tuple[str, ...]
    modelos_que_responderam: tuple[str, ...]
    prompts: dict[str, str]
    commit: str
    ok: int
    atencao: int
    falha: int
    chamadas: int
    duracao_s: float


def versoes_dos_prompts() -> dict[str, str]:
    """As versões vêm do próprio código, então o histórico nunca fica desatualizado."""
    return {
        "mapa": gerar_mapa.PROMPT_VERSAO,
        "desafio": gerar_desafio.PROMPT_VERSAO,
        "readme": avaliar_readme.PROMPT_VERSAO,
    }


def _git(argumentos: list[str]):
    return subprocess.run(["git", *argumentos], capture_output=True, text=True, timeout=5, check=False)


def commit_atual(executar_git: Callable[[list[str]], object] = _git) -> str:
    """Hash curto do commit; um '+' no fim avisa que há alterações ainda não commitadas."""
    try:
        hash_curto = executar_git(["rev-parse", "--short", "HEAD"])
        if hash_curto.returncode != 0 or not hash_curto.stdout.strip():
            return COMMIT_DESCONHECIDO
        alteracoes = executar_git(["status", "--porcelain"])
    except (OSError, subprocess.SubprocessError, TimeoutError):
        return COMMIT_DESCONHECIDO
    sufixo = "+" if alteracoes.returncode == 0 and alteracoes.stdout.strip() else ""
    return hash_curto.stdout.strip() + sufixo


def _celula(texto: str) -> str:
    return texto.replace("|", "\\|")


def _caminho_livre(pasta: Path, quando: datetime) -> Path:
    base = f"{quando:%Y-%m-%d_%H%M%S}"
    caminho = pasta / f"{base}.md"
    numero = 2
    while caminho.exists():
        caminho = pasta / f"{base}_{numero}.md"
        numero += 1
    return caminho


def gravar_execucao(pasta: Path | str, relatorio: str, linha: LinhaDoHistorico) -> Path:
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = _caminho_livre(pasta, linha.quando)
    caminho.write_text(relatorio, encoding="utf-8")

    historico = pasta / ARQUIVO_DO_HISTORICO
    if not historico.exists():
        historico.write_text(CABECALHO, encoding="utf-8")
    celulas = [
        f"{linha.quando:%d/%m/%Y %H:%M}",
        linha.modo,
        ", ".join(linha.modelos_configurados) or "demonstração offline",
        ", ".join(linha.modelos_que_responderam) or "nenhum",
        ", ".join(linha.prompts.values()),
        linha.commit,
        str(linha.ok),
        str(linha.atencao),
        str(linha.falha),
        str(linha.chamadas),
        f"{linha.duracao_s:.0f} s",
        f"[{caminho.name}]({caminho.name})",
    ]
    with historico.open("a", encoding="utf-8") as arquivo:
        arquivo.write("| " + " | ".join(_celula(c) if i != 11 else c for i, c in enumerate(celulas)) + " |\n")
    return caminho
