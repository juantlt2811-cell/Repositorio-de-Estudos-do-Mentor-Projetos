"""Orquestrador: encadeia as três etapas (mapa, desafio, avaliação) em uma sessão.

Não tem regra de negócio nova. Ele guarda o estado da sessão (o mapa e o
desafio já produzidos), exige a ordem certa das etapas e usa um mesmo run_id
em todas elas, para os logs de uma sessão ficarem ligados entre si.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from mentor.application.avaliar_readme import AvaliarReadme
from mentor.application.chamada_registrada import novo_id
from mentor.application.gerar_desafio import GerarDesafio
from mentor.application.gerar_mapa import GerarMapaDeTopicos
from mentor.application.montar_material import MontarMaterial
from mentor.application.portas import Documento
from mentor.domain.entidades import Desafio, Feedback, MapaDeTopicos, PerfilAcademico


class ErroDeFluxo(Exception):
    """Etapa chamada fora de ordem."""


class SessaoDoMentor:
    def __init__(
        self,
        perfil: PerfilAcademico,
        run_id: str,
        montar_material: MontarMaterial,
        gerar_mapa: GerarMapaDeTopicos,
        gerar_desafio: GerarDesafio,
        avaliar_readme: AvaliarReadme,
    ) -> None:
        self._perfil = perfil
        self._run_id = run_id
        self._montar_material = montar_material
        self._gerar_mapa = gerar_mapa
        self._gerar_desafio = gerar_desafio
        self._avaliar_readme = avaliar_readme
        self._mapa: MapaDeTopicos | None = None
        self._desafio: Desafio | None = None

    @property
    def perfil(self) -> PerfilAcademico:
        return self._perfil

    @property
    def run_id(self) -> str:
        return self._run_id

    @property
    def mapa(self) -> MapaDeTopicos | None:
        return self._mapa

    @property
    def desafio(self) -> Desafio | None:
        return self._desafio

    def preparar_materia(self, material: str = "", documentos: Sequence[Documento] = ()) -> MapaDeTopicos:
        """O material pode vir digitado, de documentos enviados, ou dos dois."""
        texto = self._montar_material.executar(material, documentos)
        # O mapa é da matéria, não do aluno: o log usa a referência do sistema.
        mapa = self._gerar_mapa.executar(self._perfil.materia, texto, run_id=self._run_id)
        self._mapa = mapa
        self._desafio = None  # um mapa novo invalida o desafio anterior
        return mapa

    def propor_desafio(self, integrantes: int = 1) -> Desafio:
        if self._mapa is None:
            raise ErroDeFluxo("Prepare a matéria antes de propor o desafio.")
        self._desafio = self._gerar_desafio.executar(
            self._perfil, self._mapa, integrantes, run_id=self._run_id
        )
        return self._desafio

    def avaliar_entrega(self, readme: str) -> Feedback:
        """Pode ser chamada várias vezes: o estudante melhora o README e reenvia."""
        if self._desafio is None:
            raise ErroDeFluxo("Proponha o desafio antes de avaliar a entrega.")
        return self._avaliar_readme.executar(
            self._perfil, self._desafio, readme, run_id=self._run_id
        )


class Mentor:
    def __init__(
        self,
        montar_material: MontarMaterial,
        gerar_mapa: GerarMapaDeTopicos,
        gerar_desafio: GerarDesafio,
        avaliar_readme: AvaliarReadme,
        gerar_id: Callable[[], str] = novo_id,
    ) -> None:
        self._montar_material = montar_material
        self._gerar_mapa = gerar_mapa
        self._gerar_desafio = gerar_desafio
        self._avaliar_readme = avaliar_readme
        self._gerar_id = gerar_id

    def iniciar_sessao(self, perfil: PerfilAcademico) -> SessaoDoMentor:
        return SessaoDoMentor(
            perfil,
            self._gerar_id(),
            self._montar_material,
            self._gerar_mapa,
            self._gerar_desafio,
            self._avaliar_readme,
        )
