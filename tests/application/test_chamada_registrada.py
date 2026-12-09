import pytest

from mentor.application.chamada_registrada import ChamadaRegistrada
from mentor.application.portas import ErroDoProvedor, RequisicaoIA
from mentor.application.resposta_json import ErroDeFormatoDaResposta
from mentor.infrastructure.provedor_falso import ProvedorFalso
from tests.application.apoio import (
    LogsEmMemoria,
    ProvedorQueFalha,
    T0,
    contador_de_ids,
    relogio_que_avanca,
)


def requisicao():
    return RequisicaoIA(etapa="teste", prompt_sistema="sis", prompt_usuario="usu", prompt_versao="t-v1")


def montar(provedor):
    logs = LogsEmMemoria()
    chamada = ChamadaRegistrada(provedor, logs, relogio=relogio_que_avanca(), gerar_id=contador_de_ids())
    return chamada, logs


def test_devolve_o_que_a_interpretacao_devolve_e_registra_o_sucesso():
    chamada, logs = montar(ProvedorFalso("resposta qualquer"))

    resultado = chamada.executar(requisicao(), lambda texto: texto.upper(), aluno_ref="aluno_0001")

    assert resultado == "RESPOSTA QUALQUER"
    (evento,) = logs.eventos
    assert (evento.etapa, evento.aluno_ref, evento.prompt_versao) == ("teste", "aluno_0001", "t-v1")
    assert evento.criado_em == T0 and evento.latencia_ms == 1500 and evento.flags == ()
    assert logs.conteudos[0].resposta == "resposta qualquer"


def test_interpretacao_que_falha_registra_resposta_invalida_e_propaga():
    chamada, logs = montar(ProvedorFalso("x"))

    def interpretar(texto):
        raise ErroDeFormatoDaResposta("formato ruim")

    with pytest.raises(ErroDeFormatoDaResposta):
        chamada.executar(requisicao(), interpretar)

    assert logs.eventos[0].flags == ("RESPOSTA_INVALIDA",)
    assert logs.conteudos[0].resposta == "x"


def test_falha_do_provedor_registra_erro_sem_conteudo_e_propaga():
    chamada, logs = montar(ProvedorQueFalha(ErroDoProvedor("falhou")))

    with pytest.raises(ErroDoProvedor):
        chamada.executar(requisicao(), lambda texto: texto)

    assert logs.eventos[0].flags == ("ERRO_PROVEDOR",)
    assert logs.conteudos == []


def test_usa_o_run_id_recebido_ou_gera_um():
    chamada, logs = montar(ProvedorFalso("x"))

    chamada.executar(requisicao(), lambda texto: texto, run_id="run-1")
    chamada.executar(requisicao(), lambda texto: texto)

    assert [e.run_id for e in logs.eventos] == ["run-1", "id-3"]