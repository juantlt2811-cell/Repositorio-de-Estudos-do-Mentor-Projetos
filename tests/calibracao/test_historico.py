from datetime import datetime
from types import SimpleNamespace

import pytest

from calibracao.historico import (
    LinhaDoHistorico,
    commit_atual,
    gravar_execucao,
    versoes_dos_prompts,
)

AGORA = datetime(2026, 12, 10, 16, 50, 12)


def linha(**sobrescrever):
    dados = dict(
        quando=AGORA,
        modo="gemini",
        modelos_configurados=("modelo-a", "modelo-b"),
        modelos_que_responderam=("modelo-b",),
        prompts={"mapa": "mapa-v1", "desafio": "desafio-v1", "readme": "readme-v2"},
        commit="abc1234",
        ok=8,
        atencao=1,
        falha=1,
        chamadas=10,
        duracao_s=42.4,
    )
    dados.update(sobrescrever)
    return LinhaDoHistorico(**dados)


# --- Gravação -----------------------------------------------------------------


def test_cada_execucao_grava_o_proprio_relatorio_com_data_e_hora_no_nome(tmp_path):
    caminho = gravar_execucao(tmp_path / "calibracao", "# Relatório A", linha())

    assert caminho.name == "2026-12-10_165012.md"
    assert caminho.read_text(encoding="utf-8") == "# Relatório A"


def test_a_pasta_e_criada_quando_nao_existe(tmp_path):
    gravar_execucao(tmp_path / "a" / "b" / "calibracao", "x", linha())

    assert (tmp_path / "a" / "b" / "calibracao" / "historico.md").exists()


def test_duas_execucoes_no_mesmo_segundo_nao_se_sobrescrevem(tmp_path):
    primeiro = gravar_execucao(tmp_path, "primeiro", linha())
    segundo = gravar_execucao(tmp_path, "segundo", linha())

    assert primeiro != segundo
    assert primeiro.read_text(encoding="utf-8") == "primeiro"
    assert segundo.read_text(encoding="utf-8") == "segundo"
    assert segundo.name == "2026-12-10_165012_2.md"


def test_relatorios_antigos_ficam_guardados_quando_chega_uma_nova_rodada(tmp_path):
    gravar_execucao(tmp_path, "antigo", linha(quando=datetime(2026, 12, 10, 16, 15, 0)))
    gravar_execucao(tmp_path, "novo", linha())

    nomes = sorted(p.name for p in tmp_path.glob("2026-*.md"))
    assert nomes == ["2026-12-10_161500.md", "2026-12-10_165012.md"]


# --- Histórico ----------------------------------------------------------------


def test_o_historico_nasce_com_cabecalho_e_a_primeira_linha(tmp_path):
    gravar_execucao(tmp_path, "x", linha())

    linhas = (tmp_path / "historico.md").read_text(encoding="utf-8").splitlines()

    assert linhas[0] == "# Histórico das calibrações"
    assert linhas[2].startswith("| Data | Modo |") and linhas[3].startswith("|---")
    assert len(linhas) == 5


def test_a_linha_traz_tudo_o_que_ajuda_a_acompanhar_a_evolucao(tmp_path):
    gravar_execucao(tmp_path, "x", linha())

    ultima = (tmp_path / "historico.md").read_text(encoding="utf-8").splitlines()[-1]

    for trecho in (
        "10/12/2026 16:50",
        "gemini",
        "modelo-a, modelo-b",
        "mapa-v1, desafio-v1, readme-v2",
        "abc1234",
        "42 s",
        "[2026-12-10_165012.md](2026-12-10_165012.md)",
    ):
        assert trecho in ultima, trecho
    celulas = [c.strip() for c in ultima.strip("|").split("|")]
    assert celulas[3] == "modelo-b" and celulas[6:10] == ["8", "1", "1", "10"]


def test_as_proximas_execucoes_acrescentam_linhas_sem_apagar_as_anteriores(tmp_path):
    gravar_execucao(tmp_path, "a", linha(commit="aaaaaaa"))
    gravar_execucao(tmp_path, "b", linha(commit="bbbbbbb", quando=datetime(2026, 12, 10, 17, 0, 0)))

    texto = (tmp_path / "historico.md").read_text(encoding="utf-8")

    assert texto.count("# Histórico das calibrações") == 1  # cabeçalho só uma vez
    assert texto.index("aaaaaaa") < texto.index("bbbbbbb")
    assert len(texto.splitlines()) == 6


def test_execucao_sem_resposta_de_modelo_aparece_como_nenhum(tmp_path):
    gravar_execucao(tmp_path, "x", linha(modelos_que_responderam=()))

    assert "| nenhum |" in (tmp_path / "historico.md").read_text(encoding="utf-8")


def test_barras_verticais_no_texto_nao_quebram_a_tabela(tmp_path):
    gravar_execucao(tmp_path, "x", linha(modelos_configurados=("a|b",)))

    ultima = (tmp_path / "historico.md").read_text(encoding="utf-8").splitlines()[-1]

    assert "a\\|b" in ultima
    assert len(ultima.replace("\\|", "").split("|")) == 14  # 12 colunas mais as duas bordas vazias


# --- Versões dos prompts e commit ---------------------------------------------


def test_as_versoes_dos_prompts_vem_do_proprio_codigo():
    assert versoes_dos_prompts() == {"mapa": "mapa-v1", "desafio": "desafio-v1", "readme": "readme-v3"}


def git_falso(saida_do_hash="abc1234\n", saida_do_status=""):
    def executar(argumentos):
        if argumentos[0] == "rev-parse":
            return SimpleNamespace(returncode=0, stdout=saida_do_hash)
        return SimpleNamespace(returncode=0, stdout=saida_do_status)

    return executar


def test_commit_atual_devolve_o_hash_curto():
    assert commit_atual(git_falso()) == "abc1234"


def test_commit_atual_marca_alteracoes_ainda_nao_commitadas_com_mais():
    assert commit_atual(git_falso(saida_do_status=" M mentor/composicao.py\n")) == "abc1234+"


@pytest.mark.parametrize("erro", [FileNotFoundError(), OSError("x"), TimeoutError()])
def test_sem_git_ou_com_falha_o_commit_e_desconhecido_e_nada_quebra(erro):
    def quebrado(argumentos):
        raise erro

    assert commit_atual(quebrado) == "desconhecido"


def test_git_que_responde_erro_tambem_vira_desconhecido():
    def fora_de_repositorio(argumentos):
        return SimpleNamespace(returncode=128, stdout="")

    assert commit_atual(fora_de_repositorio) == "desconhecido"
