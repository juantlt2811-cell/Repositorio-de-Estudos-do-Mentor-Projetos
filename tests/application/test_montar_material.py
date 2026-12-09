import pytest

from mentor.application.gerar_mapa import TAMANHO_MAXIMO_DO_MATERIAL
from mentor.application.montar_material import MAXIMO_DE_DOCUMENTOS, MontarMaterial
from mentor.application.portas import Documento, ErroDeLeituraDoDocumento


class LeitorFalso:
    def __init__(self, textos=None, falha_em=None):
        self.textos = textos or {}
        self.falha_em = falha_em
        self.lidos = []

    def ler(self, nome, conteudo):
        self.lidos.append(nome)
        if nome == self.falha_em:
            raise ErroDeLeituraDoDocumento("O PDF tem senha.")
        return self.textos.get(nome, conteudo.decode("utf-8"))


def doc(nome, texto=""):
    return Documento(nome, texto.encode("utf-8"))


def montar(**kwargs):
    return MontarMaterial(LeitorFalso(**kwargs))


def test_so_texto_digitado_volta_aparado():
    assert montar().executar("  - HTML\n- CSS  \n") == "- HTML\n- CSS"


def test_so_documentos_sao_juntos_na_ordem_separados_por_linha_em_branco():
    material = montar().executar("", [doc("a.txt", "Aula 1"), doc("b.txt", "Aula 2")])

    assert material == "Aula 1\n\nAula 2"


def test_texto_digitado_vem_antes_dos_documentos():
    material = montar().executar("Observação do aluno", [doc("a.txt", "Aula 1")])

    assert material == "Observação do aluno\n\nAula 1"


def test_o_nome_do_arquivo_nunca_entra_no_material_enviado_ao_modelo():
    material = montar().executar("", [doc("plano_prof_joao_silva.txt", "Aula 1")])

    assert "joao" not in material.lower() and "plano" not in material.lower()


def test_documento_que_so_tem_espacos_e_ignorado():
    material = montar(textos={"vazio.txt": "  \n "}).executar("", [doc("vazio.txt"), doc("b.txt", "Aula 2")])

    assert material == "Aula 2"


@pytest.mark.parametrize("texto, documentos", [("", []), ("   ", []), ("", [doc("v.txt", "  ")])])
def test_sem_nenhum_conteudo_e_recusado(texto, documentos):
    with pytest.raises(ValueError) as erro:
        montar(textos={"v.txt": "  "}).executar(texto, documentos)
    assert "em branco" in str(erro.value)


def test_limita_a_quantidade_de_documentos_e_nao_le_nenhum():
    leitor = LeitorFalso()
    documentos = [doc(f"{n}.txt", "x") for n in range(MAXIMO_DE_DOCUMENTOS + 1)]

    with pytest.raises(ValueError) as erro:
        MontarMaterial(leitor).executar("", documentos)

    assert str(MAXIMO_DE_DOCUMENTOS) in str(erro.value) and leitor.lidos == []


def test_o_limite_de_documentos_e_aceito():
    documentos = [doc(f"{n}.txt", "x") for n in range(MAXIMO_DE_DOCUMENTOS)]

    assert montar().executar("", documentos).count("x") == MAXIMO_DE_DOCUMENTOS


def test_material_total_acima_do_limite_e_recusado_com_o_numero_no_aviso():
    grande = "x" * (TAMANHO_MAXIMO_DO_MATERIAL // 2 + 1)

    with pytest.raises(ValueError) as erro:
        montar().executar("", [doc("a.txt", grande), doc("b.txt", grande)])

    assert str(TAMANHO_MAXIMO_DO_MATERIAL) in str(erro.value)


def test_material_exatamente_no_limite_e_aceito():
    assert len(montar().executar("x" * TAMANHO_MAXIMO_DO_MATERIAL)) == TAMANHO_MAXIMO_DO_MATERIAL


def test_erro_de_leitura_cita_o_arquivo_e_para_na_hora():
    leitor = LeitorFalso(falha_em="b.pdf")

    with pytest.raises(ErroDeLeituraDoDocumento) as erro:
        MontarMaterial(leitor).executar("", [doc("a.txt", "ok"), doc("b.pdf", "x"), doc("c.txt", "ok")])

    assert str(erro.value) == "b.pdf: O PDF tem senha."
    assert leitor.lidos == ["a.txt", "b.pdf"]


def test_o_conteudo_do_documento_nao_aparece_na_representacao_dele():
    assert "segredo" not in repr(Documento("a.txt", b"segredo do documento"))
