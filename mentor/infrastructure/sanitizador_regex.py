"""Sanitizador baseado em expressões regulares e em nomes conhecidos.

Limite honesto: regex não acha todo nome em texto livre. Só reconhecemos nomes depois de
títulos como Prof., Profa., Dr. e Dra.; os demais dependem da lista. Por isso os nomes
que o sistema já conhece (vindos do cadastro) entram como lista, e o
ProvedorProtegido bloqueia o envio se algo ainda for detectado depois da limpeza.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from mentor.application.portas import Achado

_PALAVRAS_DE_LIGACAO = {"da", "de", "do", "das", "dos", "e"}

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_LINK_PERFIL = re.compile(
    r"https?://(?:"
    r"(?:www\.)?(?:linkedin\.com/in|github\.com)/[\w\-./%]+"
    r"|[\w-]+\.github\.io(?:/[\w\-./%]*)?"
    r")"
)
_PALAVRA_DE_NOME = r"[A-ZÀ-Ý][a-zà-ÿ]+"
# Título acadêmico + nome próprio (até 4 palavras, aceitando "da", "de", "dos"...).
# Diferencia maiúsculas de minúsculas de propósito: "o professor de Redes" não é nome.
_NOME_COM_TITULO = re.compile(
    r"(?<!\w)(?:Professora|Professor|Profa|Prof|Doutora|Doutor|Dra|Dr)\.?\s+"
    rf"{_PALAVRA_DE_NOME}(?:\s+(?:(?:da|de|do|das|dos|e)\s+)?{_PALAVRA_DE_NOME}){{0,3}}(?!\w)"
)
_CPF = re.compile(r"(?<!\d)\d{3}\.?\d{3}\.?\d{3}-?\d{2}(?!\d)")
_TELEFONE = re.compile(r"(?<!\d)(?:\+55\s?)?(?:\(\d{2}\)|\d{2})\s?9?\d{4}[-\s]?\d{4}(?!\d)")


def _padrao_de_nomes(nomes: Iterable[str]) -> re.Pattern[str] | None:
    termos: set[str] = set()
    for nome in nomes:
        nome = nome.strip()
        if not nome:
            continue
        termos.add(nome)
        for parte in nome.split():
            if len(parte) >= 3 and parte.lower() not in _PALAVRAS_DE_LIGACAO:
                termos.add(parte)
    if not termos:
        return None
    ordenados = sorted(termos, key=len, reverse=True)
    alternativas = "|".join(re.escape(t) for t in ordenados)
    return re.compile(rf"(?<!\w)(?:{alternativas})(?!\w)", re.IGNORECASE)


class SanitizadorRegex:
    def __init__(self, nomes_conhecidos: Iterable[str] = ()) -> None:
        # A ordem importa: links antes de CPF e telefone, para não cortar usuários com números.
        self._regras: list[tuple[str, re.Pattern[str], str]] = [
            ("EMAIL", _EMAIL, "[EMAIL]"),
            ("LINK_PERFIL", _LINK_PERFIL, "[LINK_PERFIL]"),
            ("CPF", _CPF, "[CPF]"),
            ("TELEFONE", _TELEFONE, "[TELEFONE]"),
            ("NOME", _NOME_COM_TITULO, "[NOME]"),
        ]
        nomes = _padrao_de_nomes(nomes_conhecidos)
        if nomes is not None:
            self._regras.append(("NOME", nomes, "[NOME]"))

    def sanitizar(self, texto: str) -> str:
        for _tipo, padrao, marcador in self._regras:
            texto = padrao.sub(marcador, texto)
        return texto

    def detectar(self, texto: str) -> list[Achado]:
        achados: list[Achado] = []
        for tipo, padrao, _marcador in self._regras:
            achados.extend(Achado(tipo, m.start(), m.end()) for m in padrao.finditer(texto))
        return achados
