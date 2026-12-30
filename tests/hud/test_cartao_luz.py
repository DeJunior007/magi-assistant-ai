"""A luz e a vida do cartão do overlay (``cartao_luz``, ``cartao_atores``): a hora tinge o quarto e ela, a
lanterna só existe acesa, a sombra anda com a chama, a boca segue a fala, e o remendo é o cartão refeito."""

from __future__ import annotations

import json
import random
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtGui import QImage, QPainter
from wired import cartao_atores as ca
from wired import cartao_luz as cl
from wired import tela_base as tb
from wired import tela_cartao

HUD = Path(tela_cartao.__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not tb.ok("cartao"), reason="sem a arte das telas")


class _Relogio(datetime):
    hora = datetime(2026, 11, 10, 0, 5)

    @classmethod
    def now(cls, tz=None):
        return cls.hora


@pytest.fixture(autouse=True)
def _relogio(monkeypatch):
    monkeypatch.setattr(tb, "datetime", _Relogio)


def criar(clk, hora, estado="listening", largura=576, semente=3):
    _Relogio.hora = datetime(2026, 11, 10, hora, 20)
    v = tela_cartao.criar_vivo(random.Random(semente), relogio=lambda: clk[0], largura=largura)
    v.magui = estado
    v.atualizar(_Relogio.hora, clk[0])
    return v


def px(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format.Format_RGBA8888)
    return np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.width(), 4).astype(int)


def cor(img: QImage) -> np.ndarray:
    a = px(img)
    return a[a[..., 3] > 0][:, :3].mean(axis=0)


def test_a_hora_tinge_o_quarto_ela_e_a_gata():
    vs = {h: criar([1000.0], h).c for h in (3, 8, 15, 18, 22)}
    for nome in ("quarto", "condessa", "gata"):
        medias = [cor(c.dev["quarto"][0] if nome == "quarto" else getattr(c, nome).op().img)
                  for c in vs.values()]
        for i, a in enumerate(medias):
            for b in medias[i + 1:]:
                assert np.abs(a - b).max() > 1.5, nome  # cinco luzes diferentes
        assert medias[2].sum() > medias[4].sum() > medias[0].sum()  # tarde > noite > madrugada


def test_lanterna_apagada_de_dia_nao_ilumina():
    c = criar([1000.0], 15).c
    assert c.nivel_luz() == 0
    c.ops()
    assert not any(k.startswith("quarto_luz") for k in c.dev)
    a = c.condessa.folha.pixels(c.condessa.q)
    assert (cl.ator(a, c.tom, 0, 1.0) == cl.ator(a, c.tom, 0, 0.0)).all()
    noite = criar([1000.0], 22).c
    lado = [cl.ator(a, noite.tom, n, 1.0).astype(int) for n in (0, 3)]
    ganho = (lado[1] - lado[0])[..., 0]
    xs = np.nonzero(a[..., 3].any(axis=0))[0]
    meio = (xs[0] + xs[-1]) // 2
    assert ganho[:, :meio].sum() > 1.5 * ganho[:, meio:].sum()  # o lado da chama pega mais


def test_luz_em_degraus():
    f = cl.campo_lanterna(288, 115, (38, 68))
    assert len(np.unique(f)) <= cl.DEGRAUS + 1 and f[68, 40] > f[68, 120] > f[40, 280]


def test_sombra_acompanha_a_chama_e_a_pose():
    c = criar([1000.0], 22).c
    m = cl.silhueta(c.condessa.folha.pixels(c.condessa.q)[..., 3], c._canto("condessa", c.condessa), 288, 115)
    xs = [np.nonzero(cl.mascara_sombra(m, (38, 68), b, 0.13))[1].mean() for b in (-1, 0, 1)]
    assert len(set(xs)) == 3 and min(xs) > np.nonzero(m)[1].mean()  # para longe da lanterna
    ops = []
    for b in (-1, 0, 1):
        c.balanco = b
        ops.append(px(c._sombra("condessa").img))
    assert not (ops[0].shape == ops[2].shape and (ops[0] == ops[2]).all())
    d = criar([1000.0], 22, "sleeping").c
    assert d._sombra("condessa").rect() != c._sombra("condessa").rect()


@pytest.mark.parametrize("largura", [288, 576, 1152])
@pytest.mark.parametrize("hora", [15, 22])
def test_remendo_igual_ao_cartao_inteiro(largura, hora):
    clk = [1000.0]
    v = criar(clk, hora, "listening", largura)
    v.c.vento.rajadas = [tb.Rajada(1002.0, 1.0, 1.2, 3.0, 2.2)]
    v.c.vida_gata.TROCA = (2.0, 5.0)
    roteiro = {4: "thinking", 8: "speaking", 14: "sleeping", 20: "listening", 26: "sleeping"}
    tela = v.imagem().copy()
    feito, passos = set(), 0
    while clk[0] < 1032.0:
        s = int(clk[0] - 1000)
        rs = []
        if s in roteiro and s not in feito:
            feito.add(s)
            rs += v.estado(roteiro[s], clk[0])
        if 8 <= s < 14:
            rs += v.boca(random.Random(passos).random())
        r2, prazo = v.tick(clk[0])
        p = QPainter(tela)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        for r in rs + r2:
            p.drawImage(r, v.imagem(), r)
        p.end()
        assert tela == v.imagem()  # nada mudou fora do que foi devolvido
        passos += 1
        if passos % 10 == 0:
            v._compor([v.imagem().rect()])
            assert v.imagem() == tela  # e o remendo é o cartão refeito
        clk[0] = max(prazo, clk[0] + 0.04)
    assert len(feito) == 5


def test_nada_muda_seco():
    """De um repouso a outro ela passa por quadros de passagem; ``tag`` já é o destino."""
    clk = [1000.0]
    v = criar(clk, 22, "listening")
    for estado, tag in (("thinking", "pensar"), ("speaking", "sentada"), ("sleeping", "dormindo-deitada")):
        v.estado(estado, clk[0])
        assert v.c.condessa.tag == tag
        clk[0] += 6
        v.tick(clk[0])
    v.c.fonte_estado = None
    a = v.c.condessa
    for de in ("sentada", "cochilar", "pensar", "dormindo-deitada"):
        for para in ("sentada", "cochilar", "pensar", "dormindo-deitada"):
            a.tag, a.gesto_atual = de, None
            a.assentar(clk[0])
            a.definir(para, a.kx, a.apoio, clk[0])
            iguais = a.folha.chave(a.folha.quadros[de][0][0]) == a.folha.chave(a.folha.quadros[para][0][0])
            assert a.fila or iguais, (de, para)


def test_boca_segue_a_fala_e_fecha():
    clk = [1000.0]
    v = criar(clk, 22, "speaking")
    fechada = v.imagem().copy()
    rs = v.boca(0.9)
    assert v.c.condessa.boca == 4 and rs and v.imagem() != fechada
    assert v.boca(0.95) == []  # mesmo degrau
    v.boca(0.0)
    assert v.imagem() == fechada
    v.boca(0.9)
    v.estado("listening", clk[0])
    assert v.c.condessa.boca == 0 and v.boca(0.9) == []


def test_cabelo_solto_no_recorte_do_cartao():
    """Todo mapa, no recorte que o cartão usa, dá o mesmo que no quadro inteiro da folha."""
    f = ca.folha_dela()
    d = json.loads((ca.DIR / "fogueira" / "fogueira-sheet.json").read_text(encoding="utf-8"))
    folha = tb.ler_png(ca.DIR / "fogueira" / d["meta"]["image"])
    x0, y0 = f.corte
    assert f._cabelos
    for i, cab in f._cabelos.items():
        if i not in f._igual:
            continue
        r = d["frames"][i]["frame"]
        cheio = folha[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]]
        for n in {*cab}:
            quer = f.mapas.aplicar(cheio, n)[y0:y0 + f.h, x0:x0 + f.w]
            assert np.array_equal(f.pixels(i, cabelo=n), quer), (i, n)


def test_cabelo_nunca_para_nem_na_pose_segurada():
    f = ca.folha_dela()
    for tag in ("sentada", "olhar-longo", "pernas", "pensar"):
        i, ms = max(f.quadros[tag], key=lambda q: q[1])
        assert ms >= 2000
        vistos, t, parado = [], 0.0, 0.0
        while t < ms:
            n, falta = f.cabelo_em(i, t, ms)
            assert falta > 0
            parado = falta if vistos and vistos[-1] == n else 0.0
            assert parado <= 400, (tag, t)
            vistos.append(n)
            t += falta
        assert len(set(vistos)) > 1, tag


def test_dissolve_parte_do_cabelo_que_estava_na_tela():
    a = ca.AtorVivo(ca.folha_dela())
    a.definir("sentada", 1.0, tb.QPoint(400, 242), 0.0)
    a.tick(1.0)
    antes = a.cabelo
    assert antes >= 0
    a.gesto("pensar", 1.0)
    for t in (1.0, 1.08, 1.15):
        a.tick(t)
        assert isinstance(a.q, tuple) and a.cabelo == antes


def test_gata_tem_vida_propria():
    a, vida, vistos = ca.AtorVivo(ca.folha_gata()), ca.VidaGata(random.Random(2)), set()
    ap = tb.QPoint(476, 242)
    for k in range(3600):
        pose, _ = vida.tick(a, "gato-sentado", float(k))
        a.definir(pose, 1.0, ap, float(k))
        a.tick(float(k))
        vistos |= {pose, a.gesto_atual}
    assert {"gato-sentado", "gato-deitado", "gato-dormindo"} <= vistos and vistos & {"volta", "estica"}


def test_sem_scipy():
    code = ("import sys; sys.modules['scipy'] = None; "
            "from wired import tela_cartao; assert 'wired.cartao_luz' in sys.modules")
    subprocess.run([sys.executable, "-c", code], cwd=HUD, check=True, timeout=60)


def test_gata_andando_da_magia_entra_na_luz():
    """A gata da magia vem da folha, sem luz: no cartão ela entra na do quarto; a sombra da parada some."""
    from wired import overlay_gata as og
    from wired import overlay_magia as om
    v = criar([1000.0], 22)
    img, off = og.folha().quadro(og.folha().tags["gato-andar"][0])
    op = tb.Op(img, v.c.gata.apoio + off)
    v.c.atores_ops = lambda: [op, v.c.condessa.op()]
    imgs = [o.img for o in v.c.ops()]
    sombra = v.c._sombra("gata")
    v.c.__dict__.pop("atores_ops")
    assert not any(i is op.img or i is sombra.img for i in imgs)
    assert np.abs(cor(v.c._gata_de_fora(op).img) - cor(op.img)).max() > 10
    assert om.compor_cartao(v, v.c.gata.op()) == v.imagem()
