"""Leitor de documentos: PDF, TXT e MD viram texto.

Não faz OCR: PDF escaneado (só imagem) não tem texto para ler, e o aviso diz isso.
Só este arquivo conhece o pypdf. As mensagens de erro são fixas e nunca trazem
trechos do documento.
"""

from __future__ import annotations

import io
from collections.abc import Callable
from pathlib import PurePath

from pypdf import PdfReader

from mentor.application.portas import ErroDeLeituraDoDocumento

TAMANHO_MAXIMO_DO_ARQUIVO = 5 * 1024 * 1024  # 5 MB
MAXIMO_DE_PAGINAS = 100
FORMATOS_ACEITOS = "PDF, TXT ou MD"


def _ler_texto(conteudo: bytes) -> str:
    try:
        texto = conteudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Arquivos salvos no Windows antigo costumam estar em cp1252.
        texto = conteudo.decode("cp1252", errors="replace")
    if "\x00" in texto:
        raise ErroDeLeituraDoDocumento("O arquivo não parece ser um texto.")
    return texto


def _ler_pdf(conteudo: bytes) -> str:
    try:
        leitor = PdfReader(io.BytesIO(conteudo))
        if leitor.is_encrypted:
            raise ErroDeLeituraDoDocumento("O PDF tem senha. Envie uma versão sem senha.")
        if len(leitor.pages) > MAXIMO_DE_PAGINAS:
            raise ErroDeLeituraDoDocumento(f"O PDF passa de {MAXIMO_DE_PAGINAS} páginas.")
        paginas = [pagina.extract_text() or "" for pagina in leitor.pages]
    except ErroDeLeituraDoDocumento:
        raise
    except Exception:  # noqa: BLE001 - o pypdf levanta vários tipos; todos viram a mesma mensagem
        raise ErroDeLeituraDoDocumento("Não foi possível ler o PDF. Ele pode estar corrompido.") from None
    texto = "\n".join(paginas)
    if not texto.strip():
        raise ErroDeLeituraDoDocumento(
            "O PDF não tem texto para ler. Se for um documento escaneado (imagem), "
            "cole o conteúdo no campo de texto."
        )
    return texto


class LeitorDeDocumentos:
    def __init__(self) -> None:
        self._leitores: dict[str, Callable[[bytes], str]] = {
            ".txt": _ler_texto,
            ".md": _ler_texto,
            ".pdf": _ler_pdf,
        }

    def ler(self, nome: str, conteudo: bytes) -> str:
        leitor = self._leitores.get(PurePath(nome).suffix.lower())
        if leitor is None:
            raise ErroDeLeituraDoDocumento(f"Formato não suportado. Use {FORMATOS_ACEITOS}.")
        if not conteudo:
            raise ErroDeLeituraDoDocumento("O arquivo está vazio.")
        if len(conteudo) > TAMANHO_MAXIMO_DO_ARQUIVO:
            raise ErroDeLeituraDoDocumento("O arquivo passa de 5 MB.")
        texto = leitor(conteudo)
        if not texto.strip():
            raise ErroDeLeituraDoDocumento("O arquivo não tem texto.")
        return texto
