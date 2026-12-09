"""Testes de arquitetura: garantem a regra de dependência entre as camadas.

domain         -> não conhece nenhuma outra camada nem bibliotecas externas
application    -> conhece só o domain (fala com o mundo por meio das portas)
infrastructure -> implementa as portas; não conhece a interface
"""

import ast
from pathlib import Path

RAIZ_DO_PACOTE = Path(__file__).resolve().parent.parent / "mentor"

EXTERNOS = ["google", "pypdf", "requests", "httpx", "sqlite3", "streamlit"]

REGRAS = {
    "domain": ["mentor.application", "mentor.infrastructure", "mentor.interface", *EXTERNOS],
    "application": ["mentor.infrastructure", "mentor.interface", *EXTERNOS],
    "infrastructure": ["mentor.interface", "streamlit"],
}


def _importacoes(arquivo: Path):
    arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            for alias in no.names:
                yield alias.name, 0
        elif isinstance(no, ast.ImportFrom):
            yield (no.module or ""), no.level


def encontrar_violacoes(raiz: Path, regras: dict[str, list[str]]) -> list[str]:
    violacoes = []
    for camada, proibidos in regras.items():
        pasta = raiz / camada
        if not pasta.exists():
            continue
        for arquivo in sorted(pasta.rglob("*.py")):
            for modulo, nivel in _importacoes(arquivo):
                local = arquivo.relative_to(raiz).as_posix()
                if nivel > 0:
                    violacoes.append(f"{local}: import relativo não permitido")
                    continue
                for p in proibidos:
                    if modulo == p or modulo.startswith(p + "."):
                        violacoes.append(f"{local}: importa '{modulo}' (proibido em {camada})")
    return violacoes


def arquivos_que_importam(raiz: Path, biblioteca: str) -> list[str]:
    achados = []
    for arquivo in sorted(raiz.rglob("*.py")):
        for modulo, _ in _importacoes(arquivo):
            if modulo == biblioteca or modulo.startswith(biblioteca + "."):
                achados.append(arquivo.relative_to(raiz).as_posix())
                break
    return achados


def test_projeto_respeita_a_regra_de_dependencia():
    assert encontrar_violacoes(RAIZ_DO_PACOTE, REGRAS) == []


def test_so_o_adaptador_do_gemini_importa_o_sdk_do_google():
    assert arquivos_que_importam(RAIZ_DO_PACOTE, "google") == ["infrastructure/provedor_gemini.py"]


def test_so_o_leitor_de_documentos_importa_o_pypdf():
    assert arquivos_que_importam(RAIZ_DO_PACOTE, "pypdf") == ["infrastructure/leitor_de_documentos.py"]


def test_detecta_quem_importa_uma_biblioteca(tmp_path):
    (tmp_path / "a.py").write_text("from google import genai\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("def f():\n    import google.genai\n", encoding="utf-8")
    (tmp_path / "c.py").write_text("import googlemaps\n", encoding="utf-8")
    assert arquivos_que_importam(tmp_path, "google") == ["a.py", "b.py"]


def test_detecta_importacao_proibida(tmp_path):
    (tmp_path / "domain").mkdir()
    (tmp_path / "domain" / "ruim.py").write_text(
        "import requests\nfrom mentor.infrastructure import algo\n", encoding="utf-8"
    )
    violacoes = encontrar_violacoes(tmp_path, REGRAS)
    assert len(violacoes) == 2


def test_detecta_import_relativo(tmp_path):
    (tmp_path / "application").mkdir()
    (tmp_path / "application" / "ruim.py").write_text("from . import algo\n", encoding="utf-8")
    assert encontrar_violacoes(tmp_path, REGRAS) == [
        "application/ruim.py: import relativo não permitido"
    ]


def test_aceita_codigo_limpo(tmp_path):
    (tmp_path / "domain").mkdir()
    (tmp_path / "domain" / "bom.py").write_text("import re\nfrom dataclasses import dataclass\n", encoding="utf-8")
    assert encontrar_violacoes(tmp_path, REGRAS) == []
