"""Repositório de logs em SQLite.

Guarda duas coisas separadas:
- eventos: metadados (longa retenção, sem texto do aluno);
- conteudos: prompt e resposta já sanitizados (curta retenção, com validade).
"""

from __future__ import annotations

import functools
import json
import sqlite3
import threading
from collections.abc import Callable
from datetime import datetime, timezone

from mentor.application.portas import ConteudoDeLog, EventoDeLog, Sanitizador


def _para_texto(momento: datetime) -> str:
    """Datas viram texto ISO em UTC; nesse formato, ordem de texto = ordem de tempo."""
    return momento.astimezone(timezone.utc).isoformat(timespec="microseconds")


def _com_trava(metodo: Callable) -> Callable:
    """Uma operação por vez: a conexão é compartilhada entre threads."""

    @functools.wraps(metodo)
    def protegido(self, *args, **kwargs):
        with self._trava:
            return metodo(self, *args, **kwargs)

    return protegido


class RepositorioDeLogsSqlite:
    def __init__(self, caminho: str, sanitizador: Sanitizador) -> None:
        self._sanitizador = sanitizador
        self._trava = threading.RLock()
        # O Streamlit executa cada interação em uma thread; a trava acima serializa o acesso.
        self._conexao = sqlite3.connect(caminho, check_same_thread=False)
        # Sem isto, DELETE só marca o espaço como livre e o texto continua no arquivo.
        self._conexao.execute("PRAGMA secure_delete = ON")
        self._criar_tabelas()

    def _criar_tabelas(self) -> None:
        with self._conexao:
            self._conexao.execute(
                """
                CREATE TABLE IF NOT EXISTS eventos (
                    evento_id      TEXT PRIMARY KEY,
                    run_id         TEXT NOT NULL,
                    etapa          TEXT NOT NULL,
                    aluno_ref      TEXT NOT NULL,
                    modelo         TEXT NOT NULL,
                    prompt_versao  TEXT NOT NULL,
                    criado_em      TEXT NOT NULL,
                    tokens_entrada INTEGER NOT NULL,
                    tokens_saida   INTEGER NOT NULL,
                    latencia_ms    INTEGER NOT NULL,
                    flags          TEXT NOT NULL
                )
                """
            )
            self._conexao.execute(
                """
                CREATE TABLE IF NOT EXISTS conteudos (
                    evento_id TEXT PRIMARY KEY REFERENCES eventos(evento_id),
                    prompt    TEXT NOT NULL,
                    resposta  TEXT NOT NULL,
                    expira_em TEXT NOT NULL
                )
                """
            )

    @_com_trava
    def registrar(self, evento: EventoDeLog, conteudo: ConteudoDeLog | None = None) -> None:
        if conteudo is not None and conteudo.evento_id != evento.evento_id:
            raise ValueError("O conteúdo pertence a outro evento.")
        try:
            with self._conexao:  # transação: ou grava os dois, ou nenhum
                self._conexao.execute(
                    "INSERT INTO eventos VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        evento.evento_id,
                        evento.run_id,
                        evento.etapa,
                        evento.aluno_ref,
                        evento.modelo,
                        evento.prompt_versao,
                        _para_texto(evento.criado_em),
                        evento.tokens_entrada,
                        evento.tokens_saida,
                        evento.latencia_ms,
                        json.dumps(list(evento.flags)),
                    ),
                )
                if conteudo is not None:
                    self._conexao.execute(
                        "INSERT INTO conteudos VALUES (?, ?, ?, ?)",
                        (
                            conteudo.evento_id,
                            self._sanitizador.sanitizar(conteudo.prompt),
                            self._sanitizador.sanitizar(conteudo.resposta),
                            _para_texto(conteudo.expira_em),
                        ),
                    )
        except sqlite3.IntegrityError as erro:
            # A camada de cima não precisa conhecer o SQLite.
            raise ValueError(f"Evento de log duplicado ou inválido: {evento.evento_id}") from erro

    @_com_trava
    def listar_por_aluno(self, aluno_ref: str) -> list[EventoDeLog]:
        linhas = self._conexao.execute(
            """
            SELECT evento_id, run_id, etapa, aluno_ref, modelo, prompt_versao, criado_em,
                   tokens_entrada, tokens_saida, latencia_ms, flags
            FROM eventos
            WHERE aluno_ref = ?
            ORDER BY criado_em, rowid
            """,
            (aluno_ref,),
        ).fetchall()
        return [
            EventoDeLog(
                evento_id=linha[0],
                run_id=linha[1],
                etapa=linha[2],
                aluno_ref=linha[3],
                modelo=linha[4],
                prompt_versao=linha[5],
                criado_em=datetime.fromisoformat(linha[6]),
                tokens_entrada=linha[7],
                tokens_saida=linha[8],
                latencia_ms=linha[9],
                flags=tuple(json.loads(linha[10])),
            )
            for linha in linhas
        ]

    @_com_trava
    def buscar_conteudo(self, evento_id: str) -> ConteudoDeLog | None:
        linha = self._conexao.execute(
            "SELECT evento_id, prompt, resposta, expira_em FROM conteudos WHERE evento_id = ?",
            (evento_id,),
        ).fetchone()
        if linha is None:
            return None
        return ConteudoDeLog(
            evento_id=linha[0],
            prompt=linha[1],
            resposta=linha[2],
            expira_em=datetime.fromisoformat(linha[3]),
        )

    @_com_trava
    def apagar_aluno(self, aluno_ref: str) -> int:
        with self._conexao:
            # Primeiro o conteúdo (filho), depois o evento (pai).
            self._conexao.execute(
                """
                DELETE FROM conteudos
                WHERE evento_id IN (SELECT evento_id FROM eventos WHERE aluno_ref = ?)
                """,
                (aluno_ref,),
            )
            cursor = self._conexao.execute("DELETE FROM eventos WHERE aluno_ref = ?", (aluno_ref,))
            return cursor.rowcount

    @_com_trava
    def apagar_conteudo_expirado(self, agora: datetime) -> int:
        with self._conexao:
            cursor = self._conexao.execute(
                "DELETE FROM conteudos WHERE expira_em < ?", (_para_texto(agora),)
            )
            return cursor.rowcount