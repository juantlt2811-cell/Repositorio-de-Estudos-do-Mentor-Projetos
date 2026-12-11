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
O castigo só define a ORDEM: os modelos livres vêm primeiro e os de castigo entram
depois, como último recurso, em vez de a chamada falhar com um reserva sem testar.

Como a sobrecarga do provedor (503/504) costuma durar poucos segundos, a lista toda é
percorrida em mais de uma rodada, com uma pausa curta entre elas.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Sequence

from mentor.application.portas import ErroDoProvedor, ProvedorDeIA, RequisicaoIA, RespostaIA

SEGUNDOS_DE_ESPERA_PADRAO = 60.0
TAMANHO_MAXIMO_DA_MENSAGEM_POR_MODELO = 150
RODADAS_PADRAO = 2
PAUSA_ENTRE_RODADAS_PADRAO_S = 2.0


class ProvedorComAlternativas:
    def __init__(
        self,
        provedores: Sequence[ProvedorDeIA],
        segundos_de_espera: float = SEGUNDOS_DE_ESPERA_PADRAO,
        relogio: Callable[[], float] = time.monotonic,
        rodadas: int = RODADAS_PADRAO,
        pausa_entre_rodadas_s: float = PAUSA_ENTRE_RODADAS_PADRAO_S,
        esperar: Callable[[float], None] = time.sleep,
    ) -> None:
        if not provedores:
            raise ValueError("É preciso ao menos um modelo na lista.")
        if segundos_de_espera < 0:
            raise ValueError("A espera não pode ser negativa.")
        if rodadas < 1:
            raise ValueError("É preciso ao menos uma rodada.")
        if pausa_entre_rodadas_s < 0:
            raise ValueError("A pausa entre rodadas não pode ser negativa.")
        self._provedores = list(provedores)
        self._espera = segundos_de_espera
        self._relogio = relogio
        self._rodadas = rodadas
        self._pausa = pausa_entre_rodadas_s
        self._esperar = esperar
        self._de_castigo_ate: dict[int, float] = {}
        self._trava = threading.Lock()

    def gerar(self, requisicao: RequisicaoIA) -> RespostaIA:
        ultimas_falhas: dict[int, str] = {}
        for rodada in range(self._rodadas):
            if rodada > 0:
                self._esperar(self._pausa)
            for indice in self._ordem_de_tentativa():
                try:
                    resposta = self._provedores[indice].gerar(requisicao)
                except ErroDoProvedor as erro:
                    self._castigar(indice)
                    ultimas_falhas[indice] = str(erro)[:TAMANHO_MAXIMO_DA_MENSAGEM_POR_MODELO]
                    continue
                self._liberar(indice)
                return resposta
        resumo = f"Nenhum dos {len(self._provedores)} modelos configurados respondeu."
        detalhes = [f"Modelo {i + 1}: {ultimas_falhas[i]}" for i in sorted(ultimas_falhas)]
        raise ErroDoProvedor(" ".join([resumo, *detalhes])) from None

    def _ordem_de_tentativa(self) -> list[int]:
        """Livres primeiro; os de castigo vêm depois, como último recurso."""
        with self._trava:
            agora = self._relogio()
            todos = list(range(len(self._provedores)))
            livres = [i for i in todos if agora >= self._de_castigo_ate.get(i, 0.0)]
            de_castigo = [i for i in todos if i not in livres]
            return livres + de_castigo

    def _castigar(self, indice: int) -> None:
        with self._trava:
            self._de_castigo_ate[indice] = self._relogio() + self._espera

    def _liberar(self, indice: int) -> None:
        with self._trava:
            self._de_castigo_ate.pop(indice, None)
