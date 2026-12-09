import pytest

from mentor.domain.entidades import ErroDeDominio
from mentor.domain.niveis import NivelDoDesafio, nivel_do_desafio


@pytest.mark.parametrize(
    "semestre, esperado",
    [
        (1, NivelDoDesafio.GUIADO),
        (2, NivelDoDesafio.GUIADO),
        (3, NivelDoDesafio.INTERMEDIARIO),
        (4, NivelDoDesafio.INTERMEDIARIO),
        (5, NivelDoDesafio.AVANCADO),
        (6, NivelDoDesafio.AVANCADO),
        (7, NivelDoDesafio.AUTONOMO),
        (8, NivelDoDesafio.AUTONOMO),
        (12, NivelDoDesafio.AUTONOMO),
    ],
)
def test_nivel_depende_do_ano_do_curso(semestre, esperado):
    assert nivel_do_desafio(semestre) == esperado


@pytest.mark.parametrize("semestre", [0, 13, -1, "3", 2.0, True, None])
def test_semestre_invalido_e_recusado(semestre):
    with pytest.raises(ErroDeDominio):
        nivel_do_desafio(semestre)