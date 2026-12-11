import threading

import pytest

from mentor.application.portas import ErroDoProvedor, ProvedorDeIA, RequisicaoIA, RespostaIA
from mentor.application.provedor_com_alternativas import (
    SEGUNDOS_DE_ESPERA_PADRAO,
    ProvedorComAlternativas,
)


class ModeloFalso:
    def __init__(self, nome, falha=None):
        self.nome = nome
        self.falha = falha
        self.chamadas = []

    def gerar(self, requisicao):
        self.chamadas.append(requisicao)
        if self.falha is not None:
            raise self.falha
        return RespostaIA(texto=f"resposta de {self.nome}", modelo=self.nome)


class Relogio:
    def __init__(self):
        self.agora = 1000.0

    def __call__(self):
        return self.agora


def requisicao():
    return RequisicaoIA(etapa="avaliador", prompt_sistema="s", prompt_usuario="u", prompt_versao="v1")


def montar(*modelos, espera=60.0):
    relogio = Relogio()
    return ProvedorComAlternativas(list(modelos), segundos_de_espera=espera, relogio=relogio), relogio


def indisponivel():
    return ErroDoProvedor("Falha ao chamar o provedor de IA (ClientError, código 404).")


def test_implementa_a_porta_do_provedor():
    provedor, _ = montar(ModeloFalso("a"))
    assert isinstance(provedor, ProvedorDeIA)


def test_usa_o_primeiro_modelo_e_nao_toca_nos_outros_quando_ele_funciona():
    a, b = ModeloFalso("a"), ModeloFalso("b")
    provedor, _ = montar(a, b)

    resposta = provedor.gerar(requisicao())

    assert resposta.modelo == "a" and b.chamadas == []


def test_passa_para_o_proximo_quando_o_primeiro_falha():
    a, b = ModeloFalso("a", indisponivel()), ModeloFalso("b")
    provedor, _ = montar(a, b)

    resposta = provedor.gerar(requisicao())

    assert resposta.modelo == "b" and len(a.chamadas) == 1


def test_percorre_a_lista_inteira_ate_achar_um_que_responda():
    a, b, c = ModeloFalso("a", indisponivel()), ModeloFalso("b", indisponivel()), ModeloFalso("c")
    provedor, _ = montar(a, b, c)

    assert provedor.gerar(requisicao()).modelo == "c"


def test_cada_modelo_recebe_a_mesma_requisicao_intacta():
    a, b = ModeloFalso("a", indisponivel()), ModeloFalso("b")
    provedor, _ = montar(a, b)
    pedido = requisicao()

    provedor.gerar(pedido)

    assert a.chamadas == [pedido] and b.chamadas == [pedido]


def test_quando_todos_falham_o_erro_nao_encadeia_as_causas_originais():
    # As mensagens de ErroDoProvedor são seguras por contrato (tipo e código); as causas originais não passam.
    provedor, _ = montar(ModeloFalso("a", ErroDoProvedor("erro-do-primeiro")), ModeloFalso("b", ErroDoProvedor("erro-do-segundo")))

    with pytest.raises(ErroDoProvedor) as erro:
        provedor.gerar(requisicao())

    assert "2" in str(erro.value)  # diz quantos modelos foram tentados
    assert erro.value.__cause__ is None and erro.value.__suppress_context__


def test_um_modelo_que_falhou_fica_de_castigo_e_nao_e_tentado_de_novo_logo():
    a, b = ModeloFalso("a", indisponivel()), ModeloFalso("b")
    provedor, relogio = montar(a, b)

    provedor.gerar(requisicao())
    relogio.agora += 30
    provedor.gerar(requisicao())

    assert len(a.chamadas) == 1 and len(b.chamadas) == 2


def test_depois_da_espera_o_modelo_preferido_e_tentado_de_novo():
    a, b = ModeloFalso("a", indisponivel()), ModeloFalso("b")
    provedor, relogio = montar(a, b)
    provedor.gerar(requisicao())

    relogio.agora += SEGUNDOS_DE_ESPERA_PADRAO + 1
    a.falha = None
    resposta = provedor.gerar(requisicao())

    assert resposta.modelo == "a" and len(a.chamadas) == 2


def test_a_espera_vale_exatamente_ate_o_limite():
    a, b = ModeloFalso("a", indisponivel()), ModeloFalso("b")
    provedor, relogio = montar(a, b, espera=60.0)
    provedor.gerar(requisicao())

    relogio.agora += 59.9
    provedor.gerar(requisicao())
    assert len(a.chamadas) == 1

    relogio.agora += 0.2
    provedor.gerar(requisicao())
    assert len(a.chamadas) == 2


def test_se_todos_estao_de_castigo_tenta_todos_mesmo_assim_na_ordem():
    a, b = ModeloFalso("a", indisponivel()), ModeloFalso("b", indisponivel())
    provedor, _ = montar(a, b)
    with pytest.raises(ErroDoProvedor):
        provedor.gerar(requisicao())

    b.falha = None
    resposta = provedor.gerar(requisicao())

    assert resposta.modelo == "b" and len(a.chamadas) == 2  # tentou o a de novo antes de chegar ao b


def test_modelo_que_volta_a_funcionar_perde_o_castigo():
    a, b = ModeloFalso("a", indisponivel()), ModeloFalso("b", indisponivel())
    provedor, relogio = montar(a, b)
    with pytest.raises(ErroDoProvedor):
        provedor.gerar(requisicao())

    a.falha = None
    provedor.gerar(requisicao())  # todos de castigo: tenta todos, o a responde e é liberado
    relogio.agora += 1
    resposta = provedor.gerar(requisicao())

    assert resposta.modelo == "a"
    assert len(b.chamadas) == 1


def test_erro_que_nao_e_do_provedor_nao_aciona_a_troca():
    a, b = ModeloFalso("a", ValueError("bug nosso")), ModeloFalso("b")
    provedor, _ = montar(a, b)

    with pytest.raises(ValueError):
        provedor.gerar(requisicao())

    assert b.chamadas == []


def test_lista_vazia_e_recusada():
    with pytest.raises(ValueError):
        ProvedorComAlternativas([])


def test_espera_negativa_e_recusada():
    with pytest.raises(ValueError):
        ProvedorComAlternativas([ModeloFalso("a")], segundos_de_espera=-1)


def test_varias_threads_ao_mesmo_tempo_nao_quebram_o_controle_de_castigo():
    a, b = ModeloFalso("a", indisponivel()), ModeloFalso("b")
    provedor, _ = montar(a, b)
    erros = []

    def usar():
        try:
            for _ in range(20):
                provedor.gerar(requisicao())
        except Exception as erro:  # noqa: BLE001
            erros.append(erro)

    threads = [threading.Thread(target=usar) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert erros == [] and len(b.chamadas) == 80


def test_a_falha_geral_diz_o_que_cada_modelo_respondeu_sem_texto_do_usuario():
    a = ModeloFalso("a", ErroDoProvedor("Falha ao chamar o provedor de IA (ServerError, código 503)."))
    b = ModeloFalso("b", ErroDoProvedor("Falha ao chamar o provedor de IA (ServerError, código 504)."))
    provedor, _ = montar(a, b)

    with pytest.raises(ErroDoProvedor) as erro:
        provedor.gerar(requisicao())

    mensagem = str(erro.value)
    assert mensagem.startswith("Nenhum dos 2 modelos configurados respondeu.")
    assert "Modelo 1: Falha ao chamar o provedor de IA (ServerError, código 503)." in mensagem
    assert "Modelo 2: Falha ao chamar o provedor de IA (ServerError, código 504)." in mensagem
    assert mensagem.index("Modelo 1") < mensagem.index("Modelo 2")


def test_a_falha_geral_so_lista_os_modelos_que_foram_tentados():
    a = ModeloFalso("a", ErroDoProvedor("erro-a"))
    b = ModeloFalso("b", ErroDoProvedor("erro-b"))
    provedor, relogio = montar(a, b)
    with pytest.raises(ErroDoProvedor):
        provedor.gerar(requisicao())
    b.falha = None  # só o segundo volta, mas o primeiro ainda está de castigo e o segundo responde

    assert provedor.gerar(requisicao()).modelo == "b"

    a.falha = ErroDoProvedor("erro-a2")
    b.falha = ErroDoProvedor("erro-b2")
    relogio.agora += 1000  # castigos vencidos: os dois são tentados de novo
    with pytest.raises(ErroDoProvedor) as erro:
        provedor.gerar(requisicao())
    assert "erro-a2" in str(erro.value) and "erro-b2" in str(erro.value)
    assert "erro-a." not in str(erro.value)


def test_mensagens_muito_longas_de_modelos_sao_cortadas():
    a = ModeloFalso("a", ErroDoProvedor("x" * 5000))
    provedor, _ = montar(a, ModeloFalso("b", ErroDoProvedor("y")))

    with pytest.raises(ErroDoProvedor) as erro:
        provedor.gerar(requisicao())

    assert len(str(erro.value)) < 600
