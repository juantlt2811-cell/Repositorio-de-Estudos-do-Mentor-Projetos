import json

import pytest

from mentor.application.avaliar_readme import AvaliarReadme
from mentor.application.gerar_desafio import GerarDesafio
from mentor.application.gerar_mapa import GerarMapaDeTopicos
from mentor.application.portas import ProvedorDeIA, RequisicaoIA
from mentor.domain.entidades import Desafio, MapaDeTopicos, PerfilAcademico
from mentor.infrastructure.provedor_demonstracao import ProvedorDeDemonstracao
from tests.application.apoio import LogsEmMemoria


def requisicao(etapa, prompt_usuario):
    return RequisicaoIA(etapa=etapa, prompt_sistema="sistema", prompt_usuario=prompt_usuario, prompt_versao="v1")


def resposta(etapa, prompt_usuario):
    return json.loads(ProvedorDeDemonstracao().gerar(requisicao(etapa, prompt_usuario)).texto)


def prompt_de_avaliacao(readme, ids=("titulo_e_descricao", "exemplo_de_uso", "uso_de_ia", "desafio_1")):
    criterios = "\n".join(f"- [{id_}] descrição" for id_ in ids)
    return f"Desafio: x\nNível: guiado\n\nCritérios:\n{criterios}\n\n<readme>\n{readme}\n</readme>"


def situacoes(resultado):
    return {i["id"]: i["situacao"] for i in resultado["criterios"]}


def test_implementa_a_porta_e_informa_modelo_e_tokens():
    provedor = ProvedorDeDemonstracao()
    assert isinstance(provedor, ProvedorDeIA)

    r = provedor.gerar(requisicao("ingestao", "<material>\nHTML\n</material>"))

    assert r.modelo == "demonstracao-1"
    assert r.tokens_entrada > 0 and r.tokens_saida > 0


def test_etapa_desconhecida_e_recusada():
    with pytest.raises(ValueError):
        ProvedorDeDemonstracao().gerar(requisicao("outra", "x"))


def test_mapa_usa_as_linhas_do_material_sem_marcadores_nem_repeticao():
    material = "- HTML básico\n2) CSS básico\n\n* HTML básico\n3. Git e GitHub\n"

    r = resposta("ingestao", f"Disciplina: Web\n\n<material>\n{material}\n</material>")

    assert r == {"topicos": ["HTML básico", "CSS básico", "Git e GitHub"]}


def test_mapa_limita_a_seis_topicos_e_corta_linhas_longas():
    material = "\n".join(f"Tópico {n}" for n in range(1, 10)) + "\n" + "x" * 200

    topicos = resposta("ingestao", f"<material>\n{material}\n</material>")["topicos"]

    assert len(topicos) == 6 and topicos[-1] == "Tópico 6"
    assert all(len(t) <= 80 for t in topicos)


def test_mapa_sem_conteudo_aproveitavel_usa_um_topico_padrao():
    assert resposta("ingestao", "<material>\n- \n</material>") == {"topicos": ["Conteúdo da disciplina"]}


def test_desafio_usa_os_topicos_e_o_nivel_do_prompt():
    prompt = "Nível: avancado\n\n<topicos>\n- HTML básico\n- CSS básico\n</topicos>"

    r = resposta("gerador", prompt)

    assert r["titulo"] == "Projeto do mês: HTML básico"
    assert "HTML básico, CSS básico" in r["enunciado"] and "avancado" in r["enunciado"]
    assert any("LinkedIn" in req for req in r["requisitos_obrigatorios"])
    assert r["criterios_de_aceite"] and r["desafios_extras"]


def test_avaliacao_readme_completo_marca_tudo_como_presente():
    readme = "# Meu projeto\n\nVeja o exemplo em captura.png. Usei IA (Claude) só para tirar dúvidas.\n" + "texto " * 50

    r = resposta("avaliador", prompt_de_avaliacao(readme))

    assert set(situacoes(r).values()) == {"presente"}
    assert all(i["sugestao"] == "" for i in r["criterios"])


def test_avaliacao_readme_minimo_aponta_o_que_falta_com_sugestoes():
    r = resposta("avaliador", prompt_de_avaliacao("# Só um título"))

    assert situacoes(r) == {
        "titulo_e_descricao": "presente",
        "exemplo_de_uso": "ausente",
        "uso_de_ia": "ausente",
        "desafio_1": "fraco",
    }
    com_sugestao = {i["id"]: i["sugestao"] for i in r["criterios"]}
    assert "captura de tela" in com_sugestao["exemplo_de_uso"]
    assert "IA" in com_sugestao["uso_de_ia"]
    assert com_sugestao["desafio_1"] == "Mostre no README como este critério do desafio foi atendido."
    assert com_sugestao["titulo_e_descricao"] == ""


def test_avaliacao_devolve_exatamente_os_criterios_do_prompt_na_mesma_ordem():
    ids = ("uso_de_ia", "desafio_2", "titulo_e_descricao", "criterio_novo")

    r = resposta("avaliador", prompt_de_avaliacao("# t", ids=ids))

    assert [i["id"] for i in r["criterios"]] == list(ids)
    assert r["criterios"][3]["sugestao"] == "Mostre no README como este critério do desafio foi atendido."


# --- Integração com os casos de uso reais: o formato dos prompts bate ------


def test_integracao_funciona_com_os_tres_casos_de_uso_reais():
    provedor, logs = ProvedorDeDemonstracao(), LogsEmMemoria()
    perfil = PerfilAcademico(aluno_ref="aluno_0001", curso="ADS", semestre=5, materia="Engenharia de Software")

    mapa = GerarMapaDeTopicos(provedor, logs).executar(perfil.materia, "- Requisitos\n- Testes\n- Git")
    desafio = GerarDesafio(provedor, logs).executar(perfil, mapa, integrantes=3)
    feedback = AvaliarReadme(provedor, logs).executar(perfil, desafio, "# Projeto\n\nVeja a estrutura de pastas.")

    assert mapa == MapaDeTopicos("Engenharia de Software", ("Requisitos", "Testes", "Git"))
    assert isinstance(desafio, Desafio) and "avancado" in desafio.enunciado
    assert 1 <= len(feedback.sugestoes) <= 5
    assert all(e.flags == () for e in logs.eventos) and len(logs.eventos) == 3
