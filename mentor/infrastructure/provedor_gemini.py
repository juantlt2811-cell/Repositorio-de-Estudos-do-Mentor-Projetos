"""Adaptador do Gemini: o único arquivo do projeto que conhece o SDK do Google.

O cliente é recebido pronto (injeção de dependência), então os testes usam um
cliente falso e nunca chamam a rede. Este adaptador deve ser usado sempre
embrulhado por ProvedorProtegido, que barra dados pessoais antes do envio.
"""

from __future__ import annotations

from mentor.application.portas import ErroDoProvedor, RequisicaoIA, RespostaIA


# O padrão do SDK é sem limite de tempo e 5 tentativas com espera crescente: um modelo lento
# ou sobrecarregado travaria a tela por minutos. Aqui a falha vem rápido, e a troca para o
# próximo modelo da lista (ProvedorComAlternativas) faz o papel de nova tentativa.
TEMPO_LIMITE_EM_SEGUNDOS = 30.0
TENTATIVAS_DO_SDK = 1


def criar_cliente_gemini(
    api_key: str,
    tempo_limite_s: float = TEMPO_LIMITE_EM_SEGUNDOS,
    tentativas: int = TENTATIVAS_DO_SDK,
):
    """Cria o cliente real. O import fica aqui dentro para os testes não exigirem o SDK."""
    if not api_key or not api_key.strip():
        raise ValueError("A chave da API do Gemini não pode ser vazia.")
    if tempo_limite_s <= 0:
        raise ValueError("O tempo limite precisa ser positivo.")
    if tentativas < 1:
        raise ValueError("É preciso ao menos uma tentativa.")
    from google import genai
    from google.genai import types

    opcoes = types.HttpOptions(
        timeout=int(tempo_limite_s * 1000),  # o SDK conta em milissegundos
        retry_options=types.HttpRetryOptions(attempts=tentativas),
    )
    return genai.Client(api_key=api_key, http_options=opcoes)


def _inteiro_ou_zero(valor: object) -> int:
    return valor if isinstance(valor, int) else 0


def _descrever(erro: Exception) -> str:
    """Descreve a falha sem usar a mensagem original, que pode conter o prompt."""
    codigo = getattr(erro, "code", None)
    sufixo = f", código {codigo}" if isinstance(codigo, int) else ""
    return f"Falha ao chamar o provedor de IA ({type(erro).__name__}{sufixo})."


class ProvedorGemini:
    def __init__(self, cliente, modelo: str) -> None:
        if not modelo or not modelo.strip():
            raise ValueError("O nome do modelo não pode ser vazio.")
        self._cliente = cliente
        self._modelo = modelo

    def gerar(self, requisicao: RequisicaoIA) -> RespostaIA:
        configuracao = {"system_instruction": requisicao.prompt_sistema}
        if requisicao.resposta_em_json:
            # O modelo passa a só emitir JSON válido (sem escapes de acento quebrados).
            configuracao["response_mime_type"] = "application/json"
        try:
            resposta = self._cliente.models.generate_content(
                model=self._modelo,
                contents=requisicao.prompt_usuario,
                config=configuracao,
            )
        except Exception as erro:
            # `from None` corta o encadeamento: a causa original não vai parar em logs.
            raise ErroDoProvedor(_descrever(erro)) from None

        texto = getattr(resposta, "text", None)
        if not texto:
            raise ErroDoProvedor("O provedor devolveu uma resposta sem texto.")

        uso = getattr(resposta, "usage_metadata", None)
        return RespostaIA(
            texto=texto,
            modelo=self._modelo,
            tokens_entrada=_inteiro_ou_zero(getattr(uso, "prompt_token_count", None)),
            tokens_saida=_inteiro_ou_zero(getattr(uso, "candidates_token_count", None)),
        )
