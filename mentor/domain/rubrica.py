"""Rubrica objetiva para avaliar o README de um projeto.

Três camadas, nesta ordem:
1. critérios fixos de README, iguais para todos (comparáveis entre alunos);
2. critérios extras conforme o nível do desafio;
3. critérios de aceite do próprio desafio, que mudam com a matéria e o mês.

Regra pura do domínio: não depende de IA nem de infraestrutura.
"""

from __future__ import annotations

from dataclasses import dataclass

from mentor.domain.entidades import Desafio
from mentor.domain.niveis import NivelDoDesafio


@dataclass(frozen=True)
class Criterio:
    id: str
    descricao: str


CRITERIOS_BASE = (
    Criterio("titulo_e_descricao", "Tem um título e uma descrição curta do que o projeto faz"),
    Criterio("como_instalar_e_rodar", "Explica como instalar e rodar o projeto"),
    Criterio("exemplo_de_uso", "Mostra um exemplo de uso (texto, imagem ou captura de tela)"),
    Criterio("estrutura_do_projeto", "Descreve a estrutura de pastas e arquivos"),
    Criterio("creditos_e_equipe", "Informa quem fez o projeto e o papel de cada pessoa"),
    Criterio("uso_de_ia", "Declara se e como ferramentas de IA foram usadas"),
)

_DECISOES_E_TESTES = (
    Criterio("decisoes_de_design", "Justifica as principais decisões de design"),
    Criterio("como_rodar_os_testes", "Explica como rodar os testes"),
)

CRITERIOS_EXTRAS_POR_NIVEL = {
    NivelDoDesafio.GUIADO: (),
    NivelDoDesafio.INTERMEDIARIO: (),
    NivelDoDesafio.AVANCADO: _DECISOES_E_TESTES,
    NivelDoDesafio.AUTONOMO: _DECISOES_E_TESTES
    + (Criterio("limitacoes_e_proximos_passos", "Registra as limitações conhecidas e os próximos passos"),),
}


def montar_rubrica(desafio: Desafio, nivel: NivelDoDesafio) -> tuple[Criterio, ...]:
    do_desafio = tuple(
        Criterio(f"desafio_{numero}", texto)
        for numero, texto in enumerate(desafio.criterios_de_aceite, start=1)
    )
    return CRITERIOS_BASE + CRITERIOS_EXTRAS_POR_NIVEL[nivel] + do_desafio