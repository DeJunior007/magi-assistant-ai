"""Testes estáticos dos scripts Blender da Condessa pet (sem Blender: só compilação e assinaturas)."""

from __future__ import annotations

import ast
import py_compile
from pathlib import Path

import pytest

PASTA = Path(__file__).resolve().parents[2] / "tools" / "condessa_pet" / "blender"

FUNCOES = {
    "preparar_peca.py": {
        "preparar": ["obj", "alvo_verts"],
        "alisar": ["obj", "repeticoes", "lambda_"],
        "remover_mascara_rosto": ["obj_cabelo"],
        "rotular_partes": ["obj", "esq"],
        "separar_por_cor": ["obj", "esq", "prefixo", "colecao", "estender", "recuo"],
    },
    "vestir_peca.py": {
        "vestir": ["peca", "corpo", "esqueleto", "angulo_bracos_graus", "folga"],
        "vestir_cabelo": ["cabelo", "corpo", "esqueleto"],
        "criar_cadeias": ["esq", "cadeias", "pai"],
        "cadeias_saia": ["saia", "esq", "ossos", "pai", "prefixo", "inicio_mistura"],
        "cadeia_ao_longo": ["peca", "esq", "prefixo", "pai", "ossos"],
        "seguir_coxas": ["esq", "prefixo", "influencia", "influencia_tras"],
    },
    "toon.py": {
        "aplicar_toon": ["obj", "paleta"],
        "chapar_por_face": ["obj", "amostras", "iteracoes", "ilha_minima"],
    },
}


@pytest.mark.parametrize("nome", sorted(p.name for p in PASTA.glob("*.py")))
def test_compila(nome: str) -> None:
    py_compile.compile(str(PASTA / nome), doraise=True)


@pytest.mark.parametrize("arquivo", sorted(FUNCOES))
def test_assinaturas(arquivo: str) -> None:
    arvore = ast.parse((PASTA / arquivo).read_text(encoding="utf-8"))
    defs = {n.name: n for n in arvore.body if isinstance(n, ast.FunctionDef)}
    for func, params in FUNCOES[arquivo].items():
        assert func in defs, f"{arquivo}: falta {func}"
        args = [a.arg for a in defs[func].args.args]
        assert args[: len(params)] == params, f"{func}: {args}"


def _default(arquivo: str, func: str, param: str):
    arvore = ast.parse((PASTA / arquivo).read_text(encoding="utf-8"))
    f = next(n for n in arvore.body if isinstance(n, ast.FunctionDef) and n.name == func)
    args = f.args.args
    nomes = [a.arg for a in args[len(args) - len(f.args.defaults):]]
    defaults = dict(zip(nomes, f.args.defaults, strict=True))
    return ast.literal_eval(defaults[param])


def test_padroes() -> None:
    assert _default("preparar_peca.py", "preparar", "alvo_verts") == 35000
    assert _default("preparar_peca.py", "preparar", "dist_duplicados") == 0.0008
    assert _default("preparar_peca.py", "preparar", "lados_buraco") == 12
    assert _default("vestir_peca.py", "vestir", "angulo_bracos_graus") == 55.0
    assert _default("vestir_peca.py", "vestir", "folga") == 0.007
    assert _default("vestir_peca.py", "vestir", "alisar_depois") == 4
    assert _default("preparar_peca.py", "alisar", "normais_ponderadas") is False


def test_corpo_avaliado_ignora_mascara() -> None:
    texto = (PASTA / "vestir_peca.py").read_text(encoding="utf-8")
    assert 'm.type in ("MASK", "SOLIDIFY")' in texto


def test_vestir_por_cima_e_rotulos_prontos() -> None:
    vestir = (PASTA / "vestir_peca.py").read_text(encoding="utf-8")
    assert "def superficie_de_colisao(" in vestir
    assert "por_cima: tuple = ()" in vestir and "posicionada: bool = False" in vestir
    preparar = (PASTA / "preparar_peca.py").read_text(encoding="utf-8")
    assert "rotulos: tuple | None = None" in preparar


def test_paleta_condessa() -> None:
    arvore = ast.parse((PASTA / "toon.py").read_text(encoding="utf-8"))
    alvo = next(
        n for n in arvore.body if isinstance(n, ast.Assign) and n.targets[0].id == "PALETA_CONDESSA"
    )
    paleta = ast.literal_eval(alvo.value)
    esperadas = ("#3B2A24", "#5A4036", "#4A7BD0", "#1E2A4A", "#F2F2F5", "#C98A2E", "#7A4A12")
    for cor in (*esperadas, "#F2DDD3", "#1A1A1F"):
        assert cor in paleta


def test_vestir_nao_salva_por_cima() -> None:
    texto = (PASTA / "vestir_peca.py").read_text(encoding="utf-8")
    assert "não pode ser o arquivo de entrada" in texto
    assert "copy=True" in texto


def _constante(arquivo: str, nome: str):
    arvore = ast.parse((PASTA / arquivo).read_text(encoding="utf-8"))
    alvo = next(n for n in arvore.body if isinstance(n, ast.Assign) and n.targets[0].id == nome)
    return ast.literal_eval(alvo.value)


def test_separar_por_cor() -> None:
    assert _default("preparar_peca.py", "separar_por_cor", "recuo") == 0.002
    assert _default("preparar_peca.py", "rotular_partes", "ilha_minima") == 30
    estender = _constante("preparar_peca.py", "ESTENDER")
    assert estender["saia"]["cinto"] >= 99 and estender["saia"]["pingente"] >= 99  # sem buraco atrás
    texto = (PASTA / "preparar_peca.py").read_text(encoding="utf-8")
    for parte in ("tronco", "saia", "cinto", "pingente", "meia", "botas"):
        assert f'"{parte}"' in texto
    assert "from toon import _sem_ilhas" in texto
    assert "hide_render = True" in texto  # a peça inteira fica oculta, não é apagada
    assert "objects.remove" not in texto


def test_cadeias_saia() -> None:
    direcoes = _constante("vestir_peca.py", "DIRECOES")
    assert set(direcoes) == {"f", "t", "l", "r", "fl", "fr", "tl", "tr"}
    assert _default("vestir_peca.py", "cadeias_saia", "ossos") == 3
    assert "inicio_mistura: float = 1 / 3" in (PASTA / "vestir_peca.py").read_text(encoding="utf-8")
    assert _default("vestir_peca.py", "cadeias_saia", "max_ossos") == 4
    assert 0.3 <= _default("vestir_peca.py", "seguir_coxas", "influencia") <= 0.5
    texto = (PASTA / "vestir_peca.py").read_text(encoding="utf-8")
    assert "LOCAL_OWNER_ORIENT" in texto and "spring bones" in texto
    assert "keyframe_insert" not in texto  # ossos novos sem keyframes
