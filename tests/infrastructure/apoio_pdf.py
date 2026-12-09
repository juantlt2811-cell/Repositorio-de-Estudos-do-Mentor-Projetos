"""Gera PDFs mínimos para os testes, sem depender de nenhuma biblioteca de criação."""

from __future__ import annotations


def _escapar(texto: str) -> bytes:
    return texto.encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def pdf_com_paginas(paginas: list[str]) -> bytes:
    """Cada item é o texto de uma página; um texto vazio gera página em branco."""
    objetos: list[bytes] = []
    quantidade = len(paginas)
    id_da_fonte = 3 + 2 * quantidade
    filhos = " ".join(f"{3 + 2 * n} 0 R" for n in range(quantidade))
    objetos.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objetos.append(f"<< /Type /Pages /Kids [{filhos}] /Count {quantidade} >>".encode())
    for n, texto in enumerate(paginas):
        id_da_pagina, id_do_conteudo = 3 + 2 * n, 4 + 2 * n
        objetos.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                f"/Contents {id_do_conteudo} 0 R /Resources << /Font << /F1 {id_da_fonte} 0 R >> >> >>"
            ).encode()
        )
        if texto:
            linhas = b"".join(
                b"(" + _escapar(linha) + b") Tj 0 -18 Td\n" for linha in texto.split("\n")
            )
            fluxo = b"BT /F1 12 Tf 50 780 Td\n" + linhas + b"ET"
        else:
            fluxo = b""
        objetos.append(b"<< /Length %d >>\nstream\n" % len(fluxo) + fluxo + b"\nendstream")
    objetos.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")

    saida = bytearray(b"%PDF-1.4\n")
    posicoes = []
    for numero, corpo in enumerate(objetos, start=1):
        posicoes.append(len(saida))
        saida += b"%d 0 obj\n" % numero + corpo + b"\nendobj\n"
    inicio_da_tabela = len(saida)
    saida += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objetos) + 1)
    for posicao in posicoes:
        saida += b"%010d 00000 n \n" % posicao
    saida += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objetos) + 1, inicio_da_tabela)
    return bytes(saida)


def pdf_com_senha(texto: str = "Conteúdo secreto") -> bytes:
    import io

    from pypdf import PdfReader, PdfWriter

    escritor = PdfWriter(clone_from=PdfReader(io.BytesIO(pdf_com_paginas([texto]))))
    escritor.encrypt("senha", algorithm="RC4-128")
    saida = io.BytesIO()
    escritor.write(saida)
    return saida.getvalue()
