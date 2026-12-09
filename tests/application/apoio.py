"""Dublês e ajudantes compartilhados pelos testes da camada de aplicação."""

from datetime import datetime, timedelta, timezone

T0 = datetime(2026, 12, 8, 15, 0, tzinfo=timezone.utc)


class LogsEmMemoria:
    def __init__(self):
        self.eventos = []
        self.conteudos = []

    def registrar(self, evento, conteudo=None):
        self.eventos.append(evento)
        if conteudo is not None:
            self.conteudos.append(conteudo)


class ProvedorQueFalha:
    def __init__(self, erro):
        self._erro = erro

    def gerar(self, requisicao):
        raise self._erro


def relogio_que_avanca(segundos_por_leitura=1.5):
    """Cada leitura do relógio avança no tempo: T0, T0+1,5s, T0+3s..."""
    leituras = []

    def relogio():
        momento = T0 + timedelta(seconds=segundos_por_leitura * len(leituras))
        leituras.append(momento)
        return momento

    return relogio


def contador_de_ids():
    numeros = iter(range(1, 100))
    return lambda: f"id-{next(numeros)}"