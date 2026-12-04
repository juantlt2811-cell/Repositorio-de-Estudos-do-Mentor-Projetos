"""Fronteira de saída: tudo que vai para o provedor de IA passa por aqui.

Decorador sobre qualquer ProvedorDeIA. Limpa os prompts e, se ainda restar
dado pessoal depois da limpeza, bloqueia o envio (falha fechada). Os casos de
uso recebem este objeto, então não existe caminho para o provedor sem limpeza.
"""

from __future__ import annotations

from dataclasses import replace

from mentor.application.portas import ProvedorDeIA, RequisicaoIA, RespostaIA, Sanitizador


class DadoPessoalDetectado(Exception):
    """Ainda havia dado pessoal depois da limpeza; o envio foi bloqueado.

    A mensagem informa só os tipos encontrados, nunca o conteúdo.
    """

    def __init__(self, tipos: list[str]) -> None:
        self.tipos = tuple(sorted(set(tipos)))
        super().__init__(f"Dado pessoal detectado após a limpeza: {list(self.tipos)}. Envio bloqueado.")


class ProvedorProtegido:
    def __init__(self, provedor: ProvedorDeIA, sanitizador: Sanitizador) -> None:
        self._provedor = provedor
        self._sanitizador = sanitizador

    def gerar(self, requisicao: RequisicaoIA) -> RespostaIA:
        limpa = replace(
            requisicao,
            prompt_sistema=self._sanitizador.sanitizar(requisicao.prompt_sistema),
            prompt_usuario=self._sanitizador.sanitizar(requisicao.prompt_usuario),
        )
        achados = self._sanitizador.detectar(limpa.prompt_sistema) + self._sanitizador.detectar(
            limpa.prompt_usuario
        )
        if achados:
            raise DadoPessoalDetectado([a.tipo for a in achados])
        return self._provedor.gerar(limpa)
