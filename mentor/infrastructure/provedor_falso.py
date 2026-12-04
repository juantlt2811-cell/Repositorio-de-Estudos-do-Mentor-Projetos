"""Provedor de IA falso: grava o que recebe e devolve respostas combinadas.

Serve para os testes automatizados e também como modo offline da demonstração
(plano B quando a internet ou a API falham).
"""

from __future__ import annotations

from collections.abc import Mapping

from mentor.application.portas import RequisicaoIA, RespostaIA


class ProvedorFalso:
    def __init__(
        self,
        texto_padrao: str = "Resposta simulada.",
        respostas_por_etapa: Mapping[str, str] | None = None,
        modelo: str = "falso-1",
    ) -> None:
        self._texto_padrao = texto_padrao
        self._respostas_por_etapa = dict(respostas_por_etapa or {})
        self._modelo = modelo
        self.requisicoes: list[RequisicaoIA] = []

    def gerar(self, requisicao: RequisicaoIA) -> RespostaIA:
        self.requisicoes.append(requisicao)
        texto = self._respostas_por_etapa.get(requisicao.etapa, self._texto_padrao)
        return RespostaIA(
            texto=texto,
            modelo=self._modelo,
            tokens_entrada=len(requisicao.prompt_sistema.split()) + len(requisicao.prompt_usuario.split()),
            tokens_saida=len(texto.split()),
        )
