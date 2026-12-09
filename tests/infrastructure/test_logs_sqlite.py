import threading
from datetime import datetime, timedelta, timezone

import pytest

from mentor.application.portas import ConteudoDeLog, EventoDeLog, RepositorioDeLogs
from mentor.infrastructure.logs_sqlite import RepositorioDeLogsSqlite
from mentor.infrastructure.sanitizador_regex import SanitizadorRegex

AGORA = datetime(2026, 12, 8, 15, 0, tzinfo=timezone.utc)


def evento(evento_id="ev-1", aluno_ref="aluno_0001", **sobrescrever):
    dados = dict(
        evento_id=evento_id,
        run_id="run-1",
        etapa="avaliador",
        aluno_ref=aluno_ref,
        modelo="falso-1",
        prompt_versao="avaliador-v1",
        criado_em=AGORA,
        tokens_entrada=120,
        tokens_saida=40,
        latencia_ms=850,
        flags=("TESTE",),
    )
    dados.update(sobrescrever)
    return EventoDeLog(**dados)


def conteudo(evento_id="ev-1", prompt="prompt limpo", resposta="resposta", expira_em=None):
    return ConteudoDeLog(
        evento_id=evento_id,
        prompt=prompt,
        resposta=resposta,
        expira_em=expira_em or AGORA + timedelta(days=30),
    )


@pytest.fixture
def repo():
    return RepositorioDeLogsSqlite(":memory:", SanitizadorRegex())


def test_implementa_a_porta(repo):
    assert isinstance(repo, RepositorioDeLogs)


def test_registra_e_lista_so_os_eventos_do_aluno(repo):
    repo.registrar(evento("ev-1"))
    repo.registrar(evento("ev-2", criado_em=AGORA + timedelta(minutes=1)))
    repo.registrar(evento("ev-3", aluno_ref="aluno_0002"))

    achados = repo.listar_por_aluno("aluno_0001")

    assert [e.evento_id for e in achados] == ["ev-1", "ev-2"]
    assert achados[0] == evento("ev-1")  # ida e volta sem perder nada: datas e flags incluídas


def test_lista_em_ordem_cronologica(repo):
    repo.registrar(evento("ev-tarde", criado_em=AGORA + timedelta(hours=1)))
    repo.registrar(evento("ev-cedo", criado_em=AGORA))
    repo.registrar(evento("ev-meio", criado_em=AGORA + timedelta(minutes=30)))

    achados = repo.listar_por_aluno("aluno_0001")

    assert [e.evento_id for e in achados] == ["ev-cedo", "ev-meio", "ev-tarde"]


def test_aluno_sem_eventos_devolve_lista_vazia(repo):
    assert repo.listar_por_aluno("aluno_9999") == []


def test_rejeita_evento_duplicado(repo):
    repo.registrar(evento("ev-1"))
    with pytest.raises(ValueError):
        repo.registrar(evento("ev-1"))


def test_rejeita_conteudo_de_outro_evento(repo):
    with pytest.raises(ValueError):
        repo.registrar(evento("ev-1"), conteudo("ev-2"))
    assert repo.listar_por_aluno("aluno_0001") == []


def test_guarda_e_devolve_o_conteudo(repo):
    repo.registrar(evento("ev-1"), conteudo("ev-1", prompt="meu prompt", resposta="minha resposta"))

    achado = repo.buscar_conteudo("ev-1")

    assert (achado.prompt, achado.resposta) == ("meu prompt", "minha resposta")
    assert achado.expira_em == AGORA + timedelta(days=30)


def test_conteudo_inexistente_devolve_none(repo):
    repo.registrar(evento("ev-1"))
    assert repo.buscar_conteudo("ev-1") is None
    assert repo.buscar_conteudo("nao-existe") is None


def test_conteudo_e_sanitizado_antes_de_gravar(tmp_path):
    caminho = tmp_path / "logs.sqlite3"
    repo = RepositorioDeLogsSqlite(str(caminho), SanitizadorRegex())

    repo.registrar(
        evento("ev-1"),
        conteudo(
            "ev-1",
            prompt="Contato canario.aluno@exemplo.com, CPF 123.456.789-09",
            resposta="Olá, canario.aluno@exemplo.com",
        ),
    )

    achado = repo.buscar_conteudo("ev-1")
    assert "[EMAIL]" in achado.prompt and "[CPF]" in achado.prompt
    assert "[EMAIL]" in achado.resposta
    arquivo = caminho.read_bytes()
    assert b"canario.aluno@exemplo.com" not in arquivo
    assert b"123.456.789-09" not in arquivo


def test_apagar_aluno_remove_eventos_e_conteudo_so_dele(repo):
    repo.registrar(evento("ev-1"), conteudo("ev-1"))
    repo.registrar(evento("ev-2"), conteudo("ev-2"))
    repo.registrar(evento("ev-3", aluno_ref="aluno_0002"), conteudo("ev-3"))

    assert repo.apagar_aluno("aluno_0001") == 2

    assert repo.listar_por_aluno("aluno_0001") == []
    assert repo.buscar_conteudo("ev-1") is None
    assert repo.buscar_conteudo("ev-2") is None
    assert len(repo.listar_por_aluno("aluno_0002")) == 1
    assert repo.buscar_conteudo("ev-3") is not None


def test_apagar_aluno_sem_dados_devolve_zero(repo):
    assert repo.apagar_aluno("aluno_9999") == 0


def test_apagar_conteudo_expirado_mantem_os_metadados(repo):
    repo.registrar(evento("ev-velho"), conteudo("ev-velho", expira_em=AGORA - timedelta(days=1)))
    repo.registrar(evento("ev-novo"), conteudo("ev-novo", expira_em=AGORA + timedelta(days=1)))

    assert repo.apagar_conteudo_expirado(AGORA) == 1

    assert repo.buscar_conteudo("ev-velho") is None
    assert repo.buscar_conteudo("ev-novo") is not None
    assert {e.evento_id for e in repo.listar_por_aluno("aluno_0001")} == {"ev-velho", "ev-novo"}


def test_apagar_de_verdade_nao_deixa_rastro_no_arquivo(tmp_path):
    caminho = tmp_path / "logs.sqlite3"
    repo = RepositorioDeLogsSqlite(str(caminho), SanitizadorRegex())
    marcador = b"MARCADOR-UNICO-DO-CONTEUDO-12345"
    repo.registrar(evento("ev-1"), conteudo("ev-1", prompt=marcador.decode()))
    assert marcador in caminho.read_bytes()  # conferência: o texto realmente foi gravado

    repo.apagar_aluno("aluno_0001")

    assert marcador not in caminho.read_bytes()


def test_pode_ser_usado_por_outra_thread_como_no_streamlit(repo):
    # O Streamlit roda cada interação em uma thread; o SQLite puro recusaria.
    repo.registrar(evento("ev-1"))
    erros = []

    def usar():
        try:
            repo.registrar(evento("ev-2"))
            repo.listar_por_aluno("aluno_0001")
        except Exception as erro:  # noqa: BLE001 - queremos ver qualquer falha
            erros.append(erro)

    thread = threading.Thread(target=usar)
    thread.start()
    thread.join()

    assert erros == []
    assert [e.evento_id for e in repo.listar_por_aluno("aluno_0001")] == ["ev-1", "ev-2"]


def test_gravacoes_simultaneas_de_varias_threads_nao_se_perdem(repo):
    def gravar(inicio):
        for n in range(20):
            repo.registrar(evento(f"ev-{inicio}-{n}"))

    threads = [threading.Thread(target=gravar, args=(t,)) for t in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(repo.listar_por_aluno("aluno_0001")) == 80