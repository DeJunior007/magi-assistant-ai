"""X1 do santuário em peças: a conferência (``hud/tools/santuario_pecas_check.py``).

As peças base ainda não existem (R1): aqui a base de cada peça é o recorte do ``ambiente.webp`` na caixa
dela, e as candidatas são a base adulterada (deslocada, retexturizada, com a silhueta mexida).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from wired import santuario_pecas as pc
from wired import santuario_pecas_medidas as md

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_pecas_check as ck  # noqa: E402


@pytest.fixture(scope="module")
def amb() -> np.ndarray:
    return np.asarray(Image.open(pc.PASTA_IMAGENS / "ambiente.webp").convert("RGBA"))


def _recorte(amb: np.ndarray, nome: str) -> np.ndarray:
    x, y, w, h = pc.POR_NOME[nome].caixa
    return amb[y : y + h, x : x + w].copy()


def _desloca(img: np.ndarray, dx: int, dy: int) -> np.ndarray:
    out = np.zeros_like(img)
    h, w = img.shape[:2]
    src = img[max(0, -dy) : h - max(0, dy), max(0, -dx) : w - max(0, dx)]
    out[max(0, dy) : max(0, dy) + src.shape[0], max(0, dx) : max(0, dx) + src.shape[1]] = src
    return out


def _textura(img: np.ndarray) -> np.ndarray:
    """Outro material, mesma forma: a luminância da base num metal ciano, com frisos verticais leves."""
    o = img.astype(np.float64)
    lum = o[..., 0] * 0.299 + o[..., 1] * 0.587 + o[..., 2] * 0.114
    o[..., 0], o[..., 1], o[..., 2] = lum * 0.5, lum * 0.95, np.clip(lum * 1.25, 0, 255)
    o[:, ::4, :3] = np.clip(o[:, ::4, :3] + 3, 0, 255)
    return o.astype(np.uint8)  # o alfa fica o da base


def _conf(amb, nome: str, cand: np.ndarray) -> ck.Resultado:
    return ck.conferir_peca(pc.POR_NOME[nome], cand, _recorte(amb, nome))


def _ancoras_ruins(r: ck.Resultado) -> set[str]:
    return {m.split(":")[0].removeprefix("âncora ") for m in r.motivos if m.startswith("âncora ")}


# ---------------------------------------------------------------- medidas


@pytest.mark.parametrize("nome", [p.nome for p in pc.PECAS if p.nome not in ("paredes", "trepadeiras")])
def test_peca_igual_passa(amb, nome):
    r = _conf(amb, nome, _recorte(amb, nome))
    assert r.resultado == "ok", r.motivos
    assert r.iou == 1.0


def test_tamanho_errado_falha(amb):
    r = _conf(amb, "escada", _recorte(amb, "escada")[:-1])
    assert r.resultado == "falha" and "tamanho" in r.motivos[0]


def test_livre_deslocada_3px_falha_na_ancora(amb):
    r = _conf(amb, "lanterna-poste-esq", _desloca(_recorte(amb, "lanterna-poste-esq"), 0, 3))
    assert r.resultado == "falha"
    assert r.iou >= pc.LIVRE["iou"]  # a silhueta ainda passaria: quem pega é a âncora
    assert not [m for m in r.motivos if m.startswith("silhueta")]
    assert {"gancho", "vidro", "chama"} <= _ancoras_ruins(r)
    assert r.ancoras["gancho"] == 3


@pytest.mark.parametrize("dx, dy", [(3, 0), (-3, 0), (0, 3)])
def test_travada_deslocada_3px_falha_na_ancora(amb, dx, dy):
    for nome, ancora in (("escada", "trilho-esq"), ("quiosque", "tela"), ("viga-cima", "faixa")):
        r = _conf(amb, nome, _desloca(_recorte(amb, nome), dx, dy))
        assert r.resultado == "falha", (nome, dx, dy)
        assert ancora in _ancoras_ruins(r), (nome, dx, dy, r.motivos)


@pytest.mark.parametrize(
    "nome", ["escada", "piso-baixo", "viga-cima", "escada-lateral", "braseiro", "quiosque"]
)
def test_textura_trocada_mesma_silhueta_passa_na_travada(amb, nome):
    r = _conf(amb, nome, _textura(_recorte(amb, nome)))
    assert r.resultado in pc.APROVADO, r.motivos
    assert not _ancoras_ruins(r)


def _corta_direita(img: np.ndarray, px: int) -> np.ndarray:
    out = img.copy()
    out[:, -px:, 3] = 0
    return out


def test_silhueta_diferente_falha_na_travada_e_passa_na_livre(amb):
    trav = _conf(amb, "escada", _corta_direita(_recorte(amb, "escada"), 8))
    assert trav.resultado == "falha"
    assert any(m.startswith("silhueta") and "travada" in m for m in trav.motivos)

    livre = _conf(amb, "lanterna-poste-esq", _corta_direita(_recorte(amb, "lanterna-poste-esq"), 8))
    assert pc.LIVRE["iou"] <= livre.iou < 1
    assert livre.resultado == "ok", livre.motivos

    gc = _conf(amb, "guarda-corpo-baixo", _corta_direita(_recorte(amb, "guarda-corpo-baixo"), 50))
    assert pc.LIVRE["iou"] <= gc.iou < 1 and gc.resultado == "ok", gc.motivos

    longe = _conf(amb, "lanterna-poste-esq", _corta_direita(_recorte(amb, "lanterna-poste-esq"), 20))
    assert longe.resultado == "falha" and any("IoU" in m for m in longe.motivos)


# ---------------------------------------------------------------- as adulterações da tasks.md (X1)


def test_degrau_5px_abaixo_falha_no_degrau(amb):
    p = pc.POR_NOME["escada"]
    img = _recorte(amb, "escada")
    base = img.copy()
    d, xs = md.ESCADA_DEGRAUS[3] - p.caixa[1], slice(18, 107)  # entre os trilhos
    img[d - 1 : d + 9, xs] = base[d - 6 : d + 4, xs]  # a faixa clara do degrau desce 5 px
    img[d - 6 : d - 1, xs] = base[d - 10 : d - 9, xs]  # e o vão de cima fica com o fundo
    r = ck.conferir_peca(p, img, base)
    assert r.resultado == "falha"
    assert _ancoras_ruins(r) == {"degrau-3"}
    assert r.ancoras["degrau-3"] == 5


def test_tela_4px_a_direita_falha_na_tela(amb):
    p = pc.POR_NOME["quiosque"]
    img = _recorte(amb, "quiosque")
    base = img.copy()
    tx, ty = pc.POR_NOME["quiosque"].ancoras[0].valor[0] - p.caixa[0], 769 - p.caixa[1]
    img[ty : ty + 53, tx + 4 : tx + 75] = base[ty : ty + 53, tx : tx + 71]
    r = ck.conferir_peca(p, img, base)
    assert r.resultado == "falha"
    assert _ancoras_ruins(r) == {"tela"}
    assert r.ancoras["tela"] == 4


def test_furo_na_viga_falha(amb):
    img = _recorte(amb, "viga-cima")
    img[8:30, 400:430] = 0
    r = _conf(amb, "viga-cima", img)
    assert r.resultado == "falha"
    assert any(m.startswith("silhueta") for m in r.motivos)
    assert any(m.startswith("âncora faixa: cobertura") for m in r.motivos)


def test_guarda_corpo_vazado_falha_na_cobertura(amb):
    p = pc.POR_NOME["guarda-corpo-cima"]
    img = _recorte(amb, "guarda-corpo-cima")
    img[:, 1200 - p.caixa[0] : 1330 - p.caixa[0], 3] = 0
    r = _conf(amb, "guarda-corpo-cima", img)
    assert r.iou >= pc.LIVRE["iou"]  # a silhueta livre passaria: a oclusão é que denuncia
    assert r.resultado == "falha"
    assert any(m.startswith("cobertura x") for m in r.motivos)


def test_luz_fora_e_aviso(amb):
    img = _recorte(amb, "lanterna-poste-esq")
    img[..., :3] //= 3
    r = _conf(amb, "lanterna-poste-esq", img)
    assert r.resultado == "aviso" and r.motivos[-1].startswith("luz")


# ---------------------------------------------------------------- conferencia.json e o HUD


def _png(caminho: Path, img: np.ndarray) -> None:
    Image.fromarray(img).save(caminho)


@pytest.fixture
def pastas(tmp_path, amb):
    base = tmp_path / "pecas"
    base.mkdir()
    for nome in ("escada", "quiosque", "lanterna-poste-esq", "viga-cima"):
        _png(base / f"{nome}.png", _recorte(amb, nome))
    raiz = tmp_path / "temas"
    tema = raiz / "teste"
    tema.mkdir(parents=True)
    (tema / "tema.toml").write_text('nome = "teste"\n', encoding="utf-8")
    _png(tema / "escada.png", _textura(_recorte(amb, "escada")))
    _png(tema / "lanterna-poste-esq.png", _recorte(amb, "lanterna-poste-esq"))
    _png(tema / "quiosque.png", _desloca(_recorte(amb, "quiosque"), 3, 0))
    (tema / "nao-e-peca.png").write_bytes(b"x")
    return base, raiz, tema


def test_json_lido_pelo_ler_conferencia_e_aceito_pelo_escolher(pastas):
    base, raiz, tema = pastas
    feito = ck.conferir_pasta(tema, base)
    assert set(feito) == {"escada", "lanterna-poste-esq", "quiosque"}
    conf = pc.ler_conferencia(tema)
    assert conf is not None and set(conf) == set(feito)
    assert conf["escada"]["resultado"] in pc.APROVADO
    assert conf["quiosque"]["resultado"] == "falha" and conf["quiosque"]["motivos"]
    assert conf["escada"]["caixa"] == list(pc.POR_NOME["escada"].caixa)

    cfg = pc.ConfigPecas("teste")
    assert pc.escolher("escada", cfg, [raiz]).tema == "teste"
    assert pc.escolher("lanterna-poste-esq", cfg, [raiz]).tema == "teste"
    assert pc.escolher("quiosque", cfg, [raiz]).tema == pc.BASE  # falhou: cai na base
    assert pc.escolher("viga-cima", cfg, [raiz]).tema == pc.BASE  # o tema não tem

    (tema / "escada.png").write_bytes((tema / "escada.png").read_bytes() + b"\0")  # mexeu depois
    assert pc.escolher("escada", cfg, [raiz]).tema == pc.BASE


def test_uma_peca_so_atualiza_a_entrada_dela(pastas, amb):
    base, raiz, tema = pastas
    ck.conferir_pasta(tema, base)
    _png(tema / "quiosque.png", _recorte(amb, "quiosque"))
    ck.conferir_pasta(tema, base, ["quiosque"])
    conf = pc.ler_conferencia(tema)
    assert set(conf) == {"escada", "lanterna-poste-esq", "quiosque"}
    assert conf["quiosque"]["resultado"] == "ok"
    assert pc.escolher("quiosque", pc.ConfigPecas("teste"), [raiz]).tema == "teste"


def test_sem_base_falha(pastas, tmp_path, amb):
    _, _, tema = pastas
    vazia = tmp_path / "vazia"
    vazia.mkdir()
    feito = ck.conferir_pasta(tema, vazia, ["escada"], gravar=False)
    assert feito["escada"]["resultado"] == "falha" and "sem a peça base" in feito["escada"]["motivos"][0]


def test_base_recortada_a_bbox_com_canto(tmp_path, amb):
    base = tmp_path / "pecas"
    base.mkdir()
    x, y, _, _ = pc.POR_NOME["escada"].caixa
    inteira = _recorte(amb, "escada")
    _png(base / "escada.png", inteira[4:, 2:])
    (base / "pecas.json").write_text(json.dumps({"escada": {"canto": [x + 2, y + 4]}}), encoding="utf-8")
    volta = ck.base_da_peca("escada", base)
    assert volta.shape == inteira.shape
    assert (volta[4:, 2:] == inteira[4:, 2:]).all() and (volta[:4, :, 3] == 0).all()


def test_cli(pastas, tmp_path, capsys):
    base, _, tema = pastas
    prev = tmp_path / "previa"
    assert (
        ck.main(["--pasta", str(tema), "--base", str(base), "--previa", str(prev)]) == 1
    )  # o quiosque falha
    assert "FALHA  quiosque" in capsys.readouterr().out
    assert (prev / "escada.png").is_file()
    assert ck.main(["--pasta", str(tema), "--base", str(base), "--peca", "escada"]) == 0
    assert ck.main(["--pasta", str(tema), "--peca", "nada"]) == 2
