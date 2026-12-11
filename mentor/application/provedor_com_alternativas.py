"""Tenta o próximo modelo da lista quando um deixa de responder.

Decorador sobre ProvedorDeIA, igual ao ProvedorProtegido. Serve para quando um
modelo é aposentado, está sobrecarregado ou estourou a cota do plano gratuito.

Fica ABAIXO da proteção de dados: cada modelo da lista só recebe texto já
sanitizado. Use apenas modelos do mesmo provedor: outro fornecedor teria outros
termos de uso dos dados.

Quando todos falham, a mensagem final diz o que cada modelo tentado respondeu. Isso é
seguro porque ErroDoProvedor carrega só texto fixo (tipo e código do erro), nunca o
prompt nem a resposta; as causas originais continuam cortadas (`from None`).

Um modelo que falhou fica de castigo por um tempo, para não gastar tempo e cota
tentando de novo a cada chamada. Passada a espera, o preferido volta a ser tentado.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Sequence

from mentor.application.portas import ErroDoProvedor, ProvedorDeIA, RequisicaoIA, RespostaIA

SEGUNDOS_DE_ESPERA_PADRAO = 60.0
TAMANHO_MAXIMO_DA_MENSAGEM_POR_MODELO = 150


class ProvedorComAlternativas:
    def __init__(
        self,
        provedores: Sequence[ProvedorDeIA],
        segundos_de_espera: float = SEGUNDOS_DE_ESPERA_PADRAO,
        relogio: Callable[[], float] = time.monotonic,
    ) -> None:
        if not provedores:
            raise ValueError("É preciso ao menos um modelo na lista.")
        if segundos_de_espera < 0:
            raise ValueError("A espera não pode ser negativa.")
        self._provedores = list(provedores)
        self._espera = segundos_de_espera
        self._relogio = relogio
        self._de_castigo_ate: dict[int, float] = {}
        self._trava = threading.Lock()

    def gerar(self, requisicao: RequisicaoIA) -> RespostaIA:
        falhas: list[str] = []
        for indice in self._ordem_de_tentativa():
            try:
                resposta = self._provedores[indice].gerar(requisicao)
            except ErroDoProvedor as erro:
                self._castigar(indice)
                falhas.append(f"Modelo {indice + 1}: {str(erro)[:TAMANHO_MAXIMO_DA_MENSAGEM_POR_MODELO]}")
                continue
            self._liberar(indice)
            return resposta
        resumo = f"Nenhum dos {len(self._provedores)} modelos configurados respondeu."
        raise ErroDoProvedor(" ".join([resumo, *falhas])) from None

    def _ordem_de_tentativa(self) -> list[int]:
        with self._trava:
            agora = self._relogio()
            todos = list(range(len(self._provedores)))
            disponiveis = [i for i in todos if agora >= self._de_castigo_ate.get(i, 0.0)]
            return disponiveis or todos  # se todos estão de castigo, tenta todos mesmo assim

    def _castigar(self, indice: int) -> None:
        with self._trava:
            self._de_castigo_ate[indice] = self._relogio() + self._espera

    def _liberar(self, indice: int) -> None:
        with self._trava:
            self._de_castigo_ate.pop(indice, None)
