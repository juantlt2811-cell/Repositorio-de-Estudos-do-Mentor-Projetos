"""Uma chamada ao modelo, do começo ao fim, sempre com registro em log.

Os casos de uso (mapa, desafio, feedback) montam a requisição e dizem como ler
a resposta; este módulo cuida do resto: chamar o provedor, medir o tempo,
registrar o evento em todos os caminhos (sucesso ou falha) e propagar o erro.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import TypeVar

from mentor.application.portas import (
    ConteudoDeLog,
    ErroDoProvedor,
    EventoDeLog,
    ProvedorDeIA,
    RepositorioDeLogs,
    RequisicaoIA,
    RespostaIA,
)
from mentor.application.provedor_protegido import DadoPessoalDetectado
from mentor.application.resposta_json import ErroDeFormatoDaResposta

ALUNO_REF_DO_SISTEMA = "sistema"
RETENCAO_DO_CONTEUDO = timedelta(days=30)

T = TypeVar("T")


def agora_utc() -> datetime:
    return datetime.now(timezone.utc)


def novo_id() -> str:
    return uuid.uuid4().hex


class ChamadaRegistrada:
    def __init__(
        self,
        provedor: ProvedorDeIA,
        logs: RepositorioDeLogs,
        relogio: Callable[[], datetime] = agora_utc,
        gerar_id: Callable[[], str] = novo_id,
    ) -> None:
        self._provedor = provedor
        self._logs = logs
        self._relogio = relogio
        self._gerar_id = gerar_id

    def executar(
        self,
        requisicao: RequisicaoIA,
        interpretar: Callable[[str], T],
        aluno_ref: str = ALUNO_REF_DO_SISTEMA,
        run_id: str | None = None,
    ) -> T:
        evento_id = self._gerar_id()
        run_id = run_id or self._gerar_id()

        def registrar(inicio, resposta, flags):
            self._registrar(evento_id, run_id, aluno_ref, requisicao, inicio, resposta, flags)

        inicio = self._relogio()
        try:
            resposta = self._provedor.gerar(requisicao)
        except DadoPessoalDetectado:
            registrar(inicio, None, ("DADO_PESSOAL_BLOQUEADO",))
            raise
        except ErroDoProvedor:
            registrar(inicio, None, ("ERRO_PROVEDOR",))
            raise

        try:
            resultado = interpretar(resposta.texto)
        except ErroDeFormatoDaResposta:
            registrar(inicio, resposta, ("RESPOSTA_INVALIDA",))
            raise

        registrar(inicio, resposta, ())
        return resultado

    def _registrar(
        self,
        evento_id: str,
        run_id: str,
        aluno_ref: str,
        requisicao: RequisicaoIA,
        inicio: datetime,
        resposta: RespostaIA | None,
        flags: tuple[str, ...],
    ) -> None:
        fim = self._relogio()
        evento = EventoDeLog(
            evento_id=evento_id,
            run_id=run_id,
            etapa=requisicao.etapa,
            aluno_ref=aluno_ref,
            modelo=resposta.modelo if resposta else "desconhecido",
            prompt_versao=requisicao.prompt_versao,
            criado_em=inicio,
            tokens_entrada=resposta.tokens_entrada if resposta else 0,
            tokens_saida=resposta.tokens_saida if resposta else 0,
            latencia_ms=int((fim - inicio).total_seconds() * 1000),
            flags=flags,
        )
        # Só guarda o texto quando houve resposta; em falha não há o que guardar,
        # e o prompt pode ser justamente o que foi barrado.
        conteudo = (
            ConteudoDeLog(
                evento_id=evento_id,
                prompt=requisicao.prompt_usuario,
                resposta=resposta.texto,
                expira_em=inicio + RETENCAO_DO_CONTEUDO,
            )
            if resposta
            else None
        )
        self._logs.registrar(evento, conteudo)