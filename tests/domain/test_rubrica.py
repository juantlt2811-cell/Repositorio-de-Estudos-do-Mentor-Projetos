import pytest

from mentor.domain.entidades import Desafio
from mentor.domain.niveis import NivelDoDesafio
from mentor.domain.rubrica import CRITERIOS_BASE, montar_rubrica


def desafio(criterios=("A página abre sem erros", "Tem ao menos uma imagem")):
    return Desafio(
        titulo="Minha página",
        enunciado="Crie uma página.",
        requisitos_obrigatorios=("Usar HTML",),
        criterios_de_aceite=tuple(criterios),
    )


def ids(rubrica):
    return [c.id for c in rubrica]


def test_comeca_pelos_criterios_fixos_de_readme_em_todos_os_niveis():
    for nivel in NivelDoDesafio:
        assert montar_rubrica(desafio(), nivel)[: len(CRITERIOS_BASE)] == CRITERIOS_BASE


def test_a_base_inclui_a_declaracao_de_uso_de_ia():
    assert "uso_de_ia" in ids(CRITERIOS_BASE)


def test_os_criterios_de_aceite_do_desafio_entram_no_fim_com_ids_numerados():
    rubrica = montar_rubrica(desafio(), NivelDoDesafio.GUIADO)

    assert ids(rubrica)[-2:] == ["desafio_1", "desafio_2"]
    assert [c.descricao for c in rubrica[-2:]] == ["A página abre sem erros", "Tem ao menos uma imagem"]


@pytest.mark.parametrize(
    "nivel, extras",
    [
        (NivelDoDesafio.GUIADO, []),
        (NivelDoDesafio.INTERMEDIARIO, []),
        (NivelDoDesafio.AVANCADO, ["decisoes_de_design", "como_rodar_os_testes"]),
        (
            NivelDoDesafio.AUTONOMO,
            ["decisoes_de_design", "como_rodar_os_testes", "limitacoes_e_proximos_passos"],
        ),
    ],
)
def test_niveis_mais_avancados_ganham_criterios_extras(nivel, extras):
    rubrica = montar_rubrica(desafio(criterios=("Um critério",)), nivel)

    esperado = ids(CRITERIOS_BASE) + extras + ["desafio_1"]
    assert ids(rubrica) == esperado


def test_os_ids_nunca_se_repetem():
    for nivel in NivelDoDesafio:
        rubrica = montar_rubrica(desafio(criterios=("a", "b", "c")), nivel)
        assert len(set(ids(rubrica))) == len(rubrica)