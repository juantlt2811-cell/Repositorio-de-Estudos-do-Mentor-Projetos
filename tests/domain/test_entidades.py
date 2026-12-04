import dataclasses

import pytest

from mentor.domain.entidades import (
    Desafio,
    ErroDeDominio,
    Feedback,
    MapaDeTopicos,
    PerfilAcademico,
)


def perfil(**sobrescrever):
    dados = dict(aluno_ref="aluno_0001", curso="ADS", semestre=2, materia="Fundamentos Web")
    dados.update(sobrescrever)
    return PerfilAcademico(**dados)


class TestPerfilAcademico:
    def test_aceita_dados_validos(self):
        p = perfil()
        assert p.aluno_ref == "aluno_0001"
        assert p.semestre == 2

    @pytest.mark.parametrize("ref", ["maria@exemplo.com", "Maria da Silva", "abc", "", "a" * 65])
    def test_rejeita_referencia_que_nao_e_pseudonima(self, ref):
        with pytest.raises(ErroDeDominio):
            perfil(aluno_ref=ref)

    @pytest.mark.parametrize("semestre", [0, 13, -1, True, "2", 2.5])
    def test_rejeita_semestre_invalido(self, semestre):
        with pytest.raises(ErroDeDominio):
            perfil(semestre=semestre)

    @pytest.mark.parametrize("campo", ["curso", "materia"])
    def test_rejeita_campos_vazios(self, campo):
        with pytest.raises(ErroDeDominio):
            perfil(**{campo: "   "})

    def test_e_imutavel(self):
        with pytest.raises(dataclasses.FrozenInstanceError):
            perfil().semestre = 3


class TestMapaDeTopicos:
    def test_aceita_topicos_validos(self):
        mapa = MapaDeTopicos(materia="Fundamentos Web", topicos=("HTML", "CSS"))
        assert mapa.topicos == ("HTML", "CSS")

    def test_rejeita_lista_vazia(self):
        with pytest.raises(ErroDeDominio):
            MapaDeTopicos(materia="Fundamentos Web", topicos=())

    def test_rejeita_topico_em_branco(self):
        with pytest.raises(ErroDeDominio):
            MapaDeTopicos(materia="Fundamentos Web", topicos=("HTML", "  "))

    def test_rejeita_materia_em_branco(self):
        with pytest.raises(ErroDeDominio):
            MapaDeTopicos(materia=" ", topicos=("HTML",))


class TestDesafio:
    def _dados(self, **sobrescrever):
        dados = dict(
            titulo="Uma página sobre algo que você ama",
            enunciado="Crie uma página de tema livre.",
            requisitos_obrigatorios=("HTML semântico", "CSS externo"),
            criterios_de_aceite=("Página abre sem erros",),
        )
        dados.update(sobrescrever)
        return dados

    def test_aceita_dados_validos(self):
        d = Desafio(**self._dados())
        assert d.desafios_extras == ()

    def test_exige_ao_menos_um_requisito_obrigatorio(self):
        with pytest.raises(ErroDeDominio):
            Desafio(**self._dados(requisitos_obrigatorios=()))

    def test_exige_titulo(self):
        with pytest.raises(ErroDeDominio):
            Desafio(**self._dados(titulo=" "))

    def test_exige_criterios_de_aceite(self):
        with pytest.raises(ErroDeDominio):
            Desafio(**self._dados(criterios_de_aceite=()))


class TestFeedback:
    def test_aceita_ate_cinco_sugestoes(self):
        f = Feedback(sugestoes=tuple(f"sugestão {i}" for i in range(5)))
        assert len(f.sugestoes) == 5

    def test_rejeita_mais_de_cinco_sugestoes(self):
        with pytest.raises(ErroDeDominio):
            Feedback(sugestoes=tuple(f"sugestão {i}" for i in range(6)))

    def test_aceita_apenas_pontos_fortes(self):
        f = Feedback(sugestoes=(), pontos_fortes=("README claro",))
        assert f.pontos_fortes == ("README claro",)

    def test_rejeita_feedback_totalmente_vazio(self):
        with pytest.raises(ErroDeDominio):
            Feedback(sugestoes=(), pontos_fortes=())
