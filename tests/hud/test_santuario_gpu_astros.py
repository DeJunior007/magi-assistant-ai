"""O sol e a lua na luz da GPU (``LuzGpu``): a chave, as opções, a receita e a sombra. Sem OpenGL (o motor é
o falso do ``test_santuario_gpu``)."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pytest
from wired import santuario
from wired import santuario_astros as astros
from wired import santuario_clima as clima
from wired import santuario_gpu_horas as horas
from wired import santuario_gpu_luz as gl
from wired import tela_santuario as ts

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_santuario_gpu import _ate, _tela  # noqa: E402

pytestmark = pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")


@pytest.fixture(autouse=True)
def _marca(tmp_path, monkeypatch):
    """A marca do disjuntor numa pasta do teste: nunca a do HUD."""
    monkeypatch.setenv("MAGI_HUD_LUZ_MARCA", str(tmp_path / "luz.marca"))


# ---------------------------------------------------------------- T4: a chave


def test_a_chave_nasce_desligada_e_o_resto_e_o_aprovado(tmp_path):
    cfg = tmp_path / "c.toml"
    cfg.write_text('[hud]\nluz = "gpu"\n', encoding="utf-8")
    c = gl.ler_config(cfg)
    assert c.astros is False and gl.opcoes_astros(c, -20.0) is None
    aprovado = ("janela", "noite", "suave", True, "intensidade")
    assert (c.arco, c.lua, c.sombra, c.sombra_ela, c.chuva_sol) == aprovado
    cfg.write_text('[hud]\nluz_astros = true\nluz_sombra = "dura"\nluz_arco = "torto"\n', encoding="utf-8")
    c = gl.ler_config(cfg)
    op = gl.opcoes_astros(c, -20.0)
    # o arco errado fica o padrão
    assert op == astros.Opcoes(hemisferio="sul", penumbra=astros.PENUMBRA["dura"])
    assert gl.opcoes_astros(c, 40.0).hemisferio == "norte" and gl.opcoes_astros(c, None).hemisferio == "sul"
    cfg.write_text('[hud]\nluz_astros = "sim"\n', encoding="utf-8")
    assert gl.ler_config(cfg).astros is False


def test_ligar_luz_le_a_latitude_do_clima_sem_gravar(tmp_path, monkeypatch):
    monkeypatch.delenv(gl.ENV, raising=False)
    cfg = tmp_path / "c.toml"
    texto = '[hud]\nluz = "gpu"\nluz_astros = true\nclima = { lat = -10.0, lon = 10.0 }\n'
    cfg.write_text(texto, encoding="utf-8")
    t = ts.TelaSantuario()
    t.ligar_luz(cfg)
    try:
        assert t.luz.astros_op is not None and t.luz.astros_op.hemisferio == "sul"
        assert t.clima.latitude == -10.0
    finally:
        t.fechar_luz()
    assert cfg.read_text(encoding="utf-8") == texto
    cfg.write_text('[hud]\nluz = "gpu"\n', encoding="utf-8")
    t = ts.TelaSantuario()
    t.ligar_luz(cfg)
    try:
        assert t.luz.astros_op is None  # desligada: nada muda
    finally:
        t.fechar_luz()
    assert clima.Clima().latitude is None


# ---------------------------------------------------------------- T2 e T3: a receita


def _com_astros(hora: datetime, op: astros.Opcoes | None = None, **kw):
    t = _tela(**kw)
    t.luz.disjuntor.marca = t.luz.disjuntor.marca.with_name(f"luz-{id(t)}.marca")  # uma por tela
    t.luz.astros_op = op or astros.Opcoes()
    t.luz.relogio = lambda: hora
    _ate(t, 0.0, 1.0)
    return t, t.falso.desenhos[-1][0]


def test_desligada_a_receita_e_a_de_antes():
    t = _tela()
    _ate(t, 0.0, 1.0)
    r = t.falso.desenhos[-1][0]
    assert not {"lua_em", "sombra_sol", "sol_disco", "k_lamp"} & set(r)


def test_ligada_a_receita_leva_o_sol_a_lua_e_a_sombra():
    t, r = _com_astros(datetime(2026, 12, 6, 23))
    a = astros.em(datetime(2026, 12, 6, 23))
    assert r["lua_em"] == a.lua and r["lua_k"] == 1 and r["sol_k"] == 0
    assert r["sol_em"] == a.luz and r["fase"] == a.fase and r["hemi"] == -1
    assert r["sombra_sol"][:2] == (a.inclina, a.achata) and r["sol_ela"] == 1.0
    assert r["sombra_sol"][3] == astros.PENUMBRA["suave"]
    for ator, _pes in t.falso.desenhos[-1][3]:  # a inclinação de cada um é só a das lanternas
        assert abs(ator[3]) <= 2.0


def test_a_chuva_vela_o_disco_e_enfraquece_a_sombra_pela_forca():
    meio = datetime(2026, 12, 6, 12)
    seco = _com_astros(meio)[1]
    vistos = []
    for forca in (0.3, 1.0):
        t = _tela()
        t.luz.disjuntor.marca = t.luz.disjuntor.marca.with_name(f"luz-{forca}.marca")
        t.luz.astros_op = astros.Opcoes()
        t.luz.relogio = lambda: meio
        t.luz.tempo = horas.cheio(forca)
        _ate(t, 0.0, 1.0)
        vistos.append(t.falso.desenhos[-1][0])
    assert seco["sol_k"] > vistos[0]["sol_k"] > vistos[1]["sol_k"]
    assert seco["sombra_sol"][2] > vistos[0]["sombra_sol"][2] > vistos[1]["sombra_sol"][2]
    assert vistos[1]["sombra_sol"][3] > seco["sombra_sol"][3]  # e amolece


def test_sem_sombra_nela_quando_a_chave_diz():
    _, r = _com_astros(datetime(2026, 12, 6, 9), astros.Opcoes(sombra_ela=False))
    assert r["sol_ela"] == 0.0


# ---------------------------------------------------------------- T6: por tema


def _no_tema(hora: datetime, fundo) -> dict:
    t = _tela()
    t.luz.astros_op = astros.Opcoes()
    t.luz.relogio = lambda: hora
    r = {"lanternas": (2.1,) * 6, "raios": 1.0, "pesos": (0.0, 0.0, 1.0), "sol_k": 0.0}
    return t.luz._com_astros(r, horas.SEM_CHUVA, fundo)


def test_o_tema_so_de_noite_tem_so_a_lua_e_de_dia_nao_faz_a_sombra_do_sol():
    from wired import santuario_pecas as pc

    nc = pc.Fundo(lua=True)  # o Night City: um céu só, de noite
    dia, noite = _no_tema(datetime(2026, 12, 6, 12), nc), _no_tema(datetime(2026, 12, 6, 23), nc)
    assert dia["tem_sol"] == 0 and dia["raios"] == 0 and dia["sombra_sol"][2] == 0
    assert noite["tem_lua"] == 1 and noite["tem_sol"] == 0 and noite["sombra_sol"][2] > 0
    sem = _no_tema(datetime(2026, 12, 6, 23), pc.Fundo())  # sem a chave, nem a lua
    assert sem["tem_lua"] == 0 and sem["sombra_sol"][2] == 0


def test_o_tema_de_tres_ceus_tem_os_dois():
    from wired import santuario_pecas as pc

    lumiose = pc.Fundo(sol=True, lua=True)
    dia, noite = _no_tema(datetime(2026, 12, 6, 12), lumiose), _no_tema(datetime(2026, 12, 6, 23), lumiose)
    assert dia["tem_sol"] == 1 and dia["tem_lua"] == 0 and dia["sombra_sol"][2] == 1
    assert noite["tem_lua"] == 1 and noite["tem_sol"] == 0 and 0 < noite["sombra_sol"][2] < 1


def test_a_torre_pintada_no_ceu_do_tema_tapa_o_disco_e_as_estrelas_nao():
    import numpy as np
    from PySide6.QtGui import QImage
    from wired import santuario_gpu as gpu

    h, w = 300, 400
    a = np.zeros((h, w, 4), np.uint8)
    a[..., 2] = np.linspace(60, 160, h, dtype=np.uint8)[:, None]  # o degradê do céu, por linha
    a[..., 3] = 0  # tudo bem longe
    a[200:, :, 3] = 120  # embaixo, a cidade (um plano)
    a[60:200, 180:220, :3] = (150, 150, 200)  # a torre
    a[20:60, 198:201, :3] = (150, 150, 200)  # a ponta fina dela
    for y, x in ((30, 40), (90, 330), (150, 80)):  # estrelas de 3 px
        a[y : y + 3, x : x + 3, :3] = 255
    a[185:190, :, :3] = (200, 120, 140)  # o clarão do horizonte: a linha toda
    img = QImage(np.ascontiguousarray(a).data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
    out = gpu._rgba(gpu.torres_no_ceu({"noite": img}, 0.10)["noite"])[..., 3]
    longe = round(0.10 / 0.28 * 255)
    assert (out[70:180, 185:215] == longe).all() and (out[25:55, 199] == longe).all()
    for y, x in ((30, 40), (90, 330), (150, 80)):
        assert out[y + 1, x + 1] == 0
    assert out[187, 20] == 0 and out[187, 380] == 0
    assert (out[200:] == 120).all()  # o plano fica o dele
    assert gpu.torres_no_ceu({"noite": img}, 0.10)["noite"] is not img
    liso = a.copy()
    liso[..., :3] = 80
    img = QImage(np.ascontiguousarray(liso).data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
    ceus = {"noite": img}
    assert gpu.torres_no_ceu(ceus, 0.10) is ceus  # nada no céu: o mesmo
