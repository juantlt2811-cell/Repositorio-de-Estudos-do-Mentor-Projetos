from pathlib import Path

RAIZ_DO_PROJETO = Path(__file__).resolve().parent.parent


def linhas(nome):
    texto = (RAIZ_DO_PROJETO / nome).read_text(encoding="utf-8")
    return [linha.strip() for linha in texto.splitlines() if linha.strip()]


def test_requisitos_de_execucao_listam_o_streamlit_e_o_sdk_do_gemini():
    nomes = [linha.split(">=")[0] for linha in linhas("requirements.txt")]

    assert sorted(nomes) == ["google-genai", "pypdf", "streamlit"]


def test_requisitos_de_execucao_nao_trazem_ferramentas_de_desenvolvimento():
    assert not any("pytest" in linha for linha in linhas("requirements.txt"))


def test_requisitos_de_desenvolvimento_incluem_os_de_execucao_e_o_pytest():
    dev = linhas("requirements-dev.txt")

    assert "-r requirements.txt" in dev
    assert any(linha.startswith("pytest") for linha in dev)


def test_config_do_streamlit_desliga_a_telemetria_e_limita_o_upload_a_5_mb():
    linhas_da_config = linhas(".streamlit/config.toml")

    assert "gatherUsageStats = false" in linhas_da_config
    assert "maxUploadSize = 5" in linhas_da_config
