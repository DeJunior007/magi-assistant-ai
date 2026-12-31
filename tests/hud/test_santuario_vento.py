"""O vento no quarto de sempre (``santuario_vento``): a máscara das peças, o deslocamento e o estado por
degrau, sem placa. O passe ``vento`` de verdade foi conferido à mão na GPU (vento zero = o quadro sem vento,
px por px)."""

from __future__ import annotations

import math

import numpy as np
import pytest
from wired import santuario, vivo_tecnica
from wired import santuario_gpu as gpu
from wired import santuario_gpu_luz as gl
from wired import santuario_gpu_shaders as glsl
from wired import santuario_vento as sv

pytestmark = pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")


@pytest.fixture(scope="module")
def _app():
    from PySide6.QtGui import QGuiApplication

    return QGuiApplication.instance() or QGuiApplication([])


@pytest.fixture(scope="module")
def dono():
    m = sv.ler_mascara(santuario.SANTUARIO_DIR / sv.MAPA)
    assert m is not None, "rode hud/tools/santuario_vento_mascara.py"
    return m


def test_a_mascara_e_a_da_arte_de_hoje(dono):
    """O PNG é o que a ferramenta faz da arte de hoje (mudou a arte ou as caixas: rode a ferramenta)."""
    pytest.importorskip("scipy")
    import sys

    sys.path.insert(0, str(santuario.SANTUARIO_DIR.parents[1] / "tools"))
    import santuario_vento_mascara as ferramenta

    assert (ferramenta.mascara(ferramenta.ambiente()) == dono).all()
    canto = sv.ler_mascara(santuario.SANTUARIO_DIR / sv.MAPA_CANTO, sv.CANTO[2:])
    assert (ferramenta.mascara_canto(ferramenta.ambiente(sv.CANTO)) == canto).all()


def test_sem_a_mascara_o_vento_so_nao_liga(tmp_path):
    assert sv.ler_mascara(tmp_path / sv.MAPA) is None


def test_o_recorte_e_o_da_gpu():
    assert sv.TEX == gpu.TEX
    assert len(sv.objetos()) <= sv.N_MAX
    assert f"vbox[{sv.N_MAX}]" in glsl.VENTO and '"vento": VENTO' not in glsl.CENA
    assert "vento" in glsl.PASSES


def test_cada_peca_tem_os_seus_px_e_so_dentro_da_caixa(dono):
    for k, o in enumerate(sv.objetos()):
        x, y, w, h = o.caixa
        x, y = x - sv.TEX[0], y - sv.TEX[1]
        dela = dono == k + 1
        assert dela.sum() > 400, o.nome
        assert dela[y:y + h, x:x + w].sum() == dela.sum(), o.nome


def test_a_boca_do_vaso_e_o_gancho_nao_andam(dono):
    for k, o in enumerate(sv.objetos()):
        px, py = o.pivo
        mov = (o.amp, o.amp, 1.0, 0.0)
        assert sv.deslocamento(o, mov, px, py) == 0, o.nome
        if o.tipo == "planta":
            x, y, w, h = o.caixa
            assert not (dono[y + h - 3 - sv.TEX[1]:y + h - sv.TEX[1]] == k + 1).any(), o.nome


def test_a_lanterna_anda_inteira_do_chapeu_para_baixo():
    for o in sv.objetos():
        if o.tipo != "pendulo":
            continue
        mov = (1.5, 2.2, 1.2, 0.0)
        x, y, w, h = o.caixa
        corpo = {sv.deslocamento(o, mov, x + w // 2, yy) for yy in range(int(o.pivo[1] + o.comp), y + h)}
        assert len(corpo) == 1 and corpo != {0}, o.nome


def test_o_pano_balanca_mais_na_ponta():
    pano = next(o for o in sv.objetos() if o.tipo == "pano")
    mov = (pano.amp * sv.INCLINA, pano.amp, 3.0 + math.pi / 2, 0.0)  # a crista da onda na ponta
    x, y, w, h = pano.caixa
    perto, ponta = (sv.deslocamento(pano, mov, x + w // 2, yy) for yy in (y + 5, y + h - 1))
    assert perto == 0 and ponta >= 4


def test_em_calma_balanca_de_leve_e_a_rajada_deita_para_a_direita():
    objs = sv.objetos()
    calma = sv.estado(objs, None, 100.0)
    assert all(m[0] == 0 and 0 < m[1] <= o.amp * sv.CALMA + 1e-9 for o, m in zip(objs, calma, strict=True))

    class Rajada:
        def forca(self, _t):
            return 2.0

    forte = sv.estado(objs, Rajada(), 100.0)
    assert all(m[0] > 0 and m[1] > c[1] for m, c in zip(forte, calma, strict=True))
    # a chuva sopra mais
    assert sv.estado(objs, vivo_tecnica.Vento(), 5.0, forca_chuva=1.0) is not None


def test_o_estado_so_muda_de_degrau_em_degrau():
    objs = sv.objetos()
    v = vivo_tecnica.Vento()
    t = 50.0
    assert sv.estado(objs, v, t) == sv.estado(objs, v, t + 0.5 / sv.PASSOS_S)
    assert sv.estado(objs, v, t) != sv.estado(objs, v, t + 1.0)


def test_o_vento_desliga_pelo_config(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text('[hud]\nluz = "gpu"\n', encoding="utf-8")
    assert gl.ler_config(f).vento is True
    f.write_text('[hud]\nluz = "gpu"\nluz_vento = false\n', encoding="utf-8")
    assert gl.ler_config(f).vento is False


def test_mascara_sem_px_de_outra_peca(dono):
    ids = np.unique(dono)
    assert set(ids.tolist()) == set(range(len(sv.objetos()) + 1))


# ---------------------------------------------------------------- o canto (CPU) e a sakura


class _Rajada:
    def forca(self, _t):
        return 2.0


def test_a_sakura_balanca_na_ponta_e_nao_no_pivo():
    sak = next(o for o in sv.objetos() if o.tipo == "galho")
    mov = (sak.amp, 0.0, 0.0, 0.0)  # só deitada pela rajada
    assert sv.deslocamento(sak, mov, *sak.pivo) == 0
    x, y, w, h = sak.caixa
    assert sv.deslocamento(sak, mov, x + w - 1, y + h - 1) != 0


def test_o_canto_so_repinta_quando_um_px_muda_e_cola_as_flores_deslocadas(_app):
    from wired import santuario_vento_canto as svc

    c = svc.Canto(_Rajada())
    assert c.ativo and c.dono is not None
    mudou, prazo = c.tick(100.0, None)
    assert mudou and prazo == pytest.approx(100.0 + 1 / svc.PASSOS_S)
    assert c.tick(100.01, None)[0] is False  # o mesmo degrau
    q = c.quadro()
    assert q is not None and (q != c.arte).any()
    perto = c.dono > 0
    for k in range(1, sv.FOLGA + 2):  # a até FOLGA + 1 px de uma peça, dos dois lados
        perto[:, k:] |= c.dono[:, :-k] > 0
        perto[:, :-k] |= c.dono[:, k:] > 0
    longe = ~perto
    assert (q[longe] == c.arte[longe]).all()  # a parede não anda


def test_o_canto_parado_em_calma_sem_vento(_app):
    from wired import santuario_vento_canto as svc

    c = svc.Canto(None)
    for t in np.arange(0, 3, 0.125):
        c.tick(float(t), None)
    assert c.ativo


def test_os_fios_da_viga_balancam_na_ponta_e_ficam_presos_na_viga(dono):
    """(W2) Os 3 fios que pendem da viga do piso de cima: cada um tem px na máscara, cabem nos vetores do
    shader e, com o vento cheio, a ponta anda e a linha da viga não."""
    assert len(sv.objetos()) <= sv.N_MAX
    fios = [(k, o) for k, o in enumerate(sv.objetos()) if o.nome.startswith("fio-")]
    assert len(fios) == 3
    for k, o in fios:
        assert (dono == k + 1).sum() > 300, o.nome
        x, y, w, h = o.caixa
        mov = (o.amp * sv.INCLINA, o.amp, math.pi / 2, 0.0)
        assert sv.deslocamento(o, mov, o.pivo[0], o.pivo[1]) == 0
        assert abs(sv.deslocamento(o, mov, o.pivo[0], y + h - 1)) >= 1


def test_o_musgo_balanca_por_cima_das_molduras_so_o_tufo_que_mudou(_app):
    """(W2) O musgo das molduras: numa rajada os fiapos andam e só os tufos que mudaram pedem repintura; a
    linha de cima (presa) e a moldura longe do tufo não andam; com o tufo no lugar, nada é colado."""
    from wired import santuario_vento_musgo as svm

    m = svm.Musgo(_Rajada())
    assert m.ativo and len(m.tufos) == len(sv.musgo())
    mudou, _ = m.tick(100.0, None)
    assert mudou and 0 < len(m.rects()) <= len(m.tufos)
    assert m.tick(100.01, None)[0] is False and m.rects() == []  # o mesmo degrau
    tf = next(tf for tf in m.tufos if tf.visto is not None)
    assert tf.visto[0] == 0  # presa na linha de cima
    q = m.quadro(tf)
    assert q is not None and (q != tf.arte).any()
    perto = tf.dono > 0
    for k in range(1, sv.FOLGA + 2):
        perto[:, k:] |= tf.dono[:, :-k] > 0
        perto[:, :-k] |= tf.dono[:, k:] > 0
    assert (q[~perto] == tf.arte[~perto]).all()


def test_o_musgo_fica_fora_da_gpu_e_em_moldura_opaca():
    """Os tufos ficam fora do quarto da GPU (lá os sujos do palco viram o quadro da luz) e com a moldura
    opaca em volta (o buraco do fiapo é tapado com ela)."""
    from PIL import Image

    mold = np.asarray(Image.open(santuario.SANTUARIO_DIR / "molduras.webp").convert("RGBA"))
    rx, ry, rw, rh = gpu.REC
    for o in sv.musgo():
        x, y, w, h = o.caixa
        assert x + w + sv.FOLGA <= rx or x - sv.FOLGA >= rx + rw or y + h <= ry or y >= ry + rh, o.nome
        assert (mold[y: y + h, max(0, x - 2): x + w + 2, 3] > 250).mean() > 0.97, o.nome


def test_o_canto_do_cache_e_igual_ao_refeito(_app):
    """Os blocos guardados por peça dão o mesmo quadro que refazer o deslocamento do zero."""
    import random

    from wired import santuario_vento_canto as svc

    c = svc.Canto(vivo_tecnica.Vento(random.Random(5), primeira=(1.0, 1.0)))
    vistos = 0
    for i in range(160):
        if not c.tick(i / svc.PASSOS_S, None)[0] or c._visto is None:
            continue
        q = c.quadro()
        cache, c._cache = c._cache, {}
        assert (c.quadro() == q).all()
        c._cache = cache
        vistos += 1
    assert vistos > 20 and len(c._cache) <= svc.CACHE * len(c.objs)


@pytest.mark.parametrize(
    "modulo, classe", [("santuario_vento_canto", "Canto"), ("santuario_vento_musgo", "Musgo")]
)
def test_dentro_do_degrau_o_vento_faz_a_conta_uma_vez_so(_app, monkeypatch, modulo, classe):
    """O palco chama o ``tick`` umas 4 vezes por degrau (as pétalas e ela têm o ritmo delas): só o primeiro
    faz a conta por linha, e o resultado é o de quem olha uma vez por degrau."""
    import importlib
    import random

    m = importlib.import_module(f"wired.{modulo}")
    um, muitos = (
        getattr(m, classe)(vivo_tecnica.Vento(random.Random(5), primeira=(1.0, 1.0))) for _ in range(2)
    )
    contas, linhas = [], muitos.linhas
    monkeypatch.setattr(muitos, "linhas", lambda mono: contas.append(mono) or linhas(mono))
    for i in range(80):
        t0 = i / m.PASSOS_S
        mudou, prazo = um.tick(t0, None)
        vezes = [muitos.tick(t0 + j / m.PASSOS_S / 4, None) for j in range(4)]
        assert [v[0] for v in vezes] == [mudou, False, False, False] and {v[1] for v in vezes} == {prazo}
        visto = (lambda e: e._visto) if classe == "Canto" else (lambda e: [tf.visto for tf in e.tufos])
        assert visto(um) == visto(muitos)
    assert len(contas) == 80
