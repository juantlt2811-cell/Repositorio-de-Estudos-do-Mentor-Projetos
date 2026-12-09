"""Junta o texto digitado e os documentos enviados em um único material de disciplina.

Aqui ficam os limites: quantos documentos e quanto texto no total. O texto vai
inteiro para o modelo, então um arquivo enorme custaria caro e estouraria o
plano gratuito.

O nome do arquivo nunca entra no material: nomes como "plano_prof_fulano.pdf"
podem carregar dados pessoais.
"""

from __future__ import annotations

from collections.abc import Sequence

from mentor.application.gerar_mapa import TAMANHO_MAXIMO_DO_MATERIAL
from mentor.application.portas import Documento, ErroDeLeituraDoDocumento, LeitorDeDocumento

MAXIMO_DE_DOCUMENTOS = 5
SEPARADOR = "\n\n"


class MontarMaterial:
    def __init__(self, leitor: LeitorDeDocumento) -> None:
        self._leitor = leitor

    def executar(self, texto: str = "", documentos: Sequence[Documento] = ()) -> str:
        if len(documentos) > MAXIMO_DE_DOCUMENTOS:
            raise ValueError(f"Envie no máximo {MAXIMO_DE_DOCUMENTOS} documentos por vez.")

        partes = [texto.strip()] if texto and texto.strip() else []
        for documento in documentos:
            try:
                lido = self._leitor.ler(documento.nome, documento.conteudo)
            except ErroDeLeituraDoDocumento as erro:
                # Só o nome do arquivo ajuda o usuário a achar qual deu problema.
                raise ErroDeLeituraDoDocumento(f"{documento.nome}: {erro}") from None
            if lido and lido.strip():
                partes.append(lido.strip())

        if not partes:
            raise ValueError("O material não pode ficar em branco. Cole o texto ou envie um documento.")
        material = SEPARADOR.join(partes)
        if len(material) > TAMANHO_MAXIMO_DO_MATERIAL:
            raise ValueError(
                f"O material passa de {TAMANHO_MAXIMO_DO_MATERIAL} caracteres. "
                "Envie só as partes da disciplina que importam para o projeto."
            )
        return material
