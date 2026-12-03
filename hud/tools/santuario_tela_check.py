"""T3 do santuário: a tela real (``tela_santuario.TelaSantuario``) montada fora da tela, com dados de exemplo.

    QT_QPA_PLATFORM=offscreen .venv/bin/python hud/tools/santuario_tela_check.py [PASTA]

PASTA padrão: ``scratch/santuario-t3/`` (ignorada pelo git). Grava, em 2560×1440 e 1920×1080:

- ``tela_<L>.png``: a tela inteira, a Condessa em casa (a gata ao lado), parada, sem fala;
- ``fala_<L>.png``: a mesma, falando (o balão acima da cabeça dela, a legenda digitada);
- ``varanda_<L>.png``: ela na varanda de cima, falando (o balão vai para o lado);
- ``hit_<L>.png``: os alvos de clique (face, player, LED, LEARNING, unidades) em rosa por cima.

E mede o custo parado (como o ``condessa_check.py``): ``scene_tick`` por 20 s de relógio falso, as
repinturas por segundo (as do ator + o relógio a cada 1 s) e o tempo médio de cada ``paint`` da região.
Sai com 1 se algum texto sai da caixa (``santuario_textos``) ou se a tela não pinta.
"""

from __future__ import annotations

import os
import sys
import time
from datetime import timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("MAGI_PIKACHU_DIR", "/nonexistent/magi-pikachu")  # prévia sem arte de terceiros
RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "hud"))

from PySide6.QtCore import QRect, QSize  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen  # noqa: E402

SAIDA = RAIZ / "scratch" / "santuario-t3"
TAMANHOS = {"qhd": QSize(2560, 1440), "1080": QSize(1920, 1080)}


def montar():
    from wired import condessa_ator as ca
    from wired import geometria as g
    from wired import tela_santuario as ts

    tela = ts.TelaSantuario()
    ator = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=g.SANTUARIO)
    tela.palco.ator = ator
    return tela, ator


def por(tela, ator, ponto: str) -> None:
    from wired import condessa_pontos as cp

    geo = ator.geo
    ator._x, ator._piso = geo.pontos[ponto]
    ator.player.tocar("idle", 0.0, loop=True)
    ator.player.avancar(0.0)
    gata = next((e for e in tela.palco.elementos if isinstance(e, cp.Gata)), None)
    if gata is not None:
        gata.x, gata.piso = geo.gata_pontos[ponto]
        gata.player.tocar("gato:sentado", 0.0, loop=True)
        gata.player.avancar(0.0)
    tela.balao._alvo = None  # o balão vai direto para o lugar novo


def snap(fala: str | None = None):
    from wired import santuario_textos as st

    d = st.dados_exemplo()
    agora = d.pop("agora")
    s = st.snapshot(d)
    s.news = [("16:41", "Kernel 7.3 sai com escalonador novo para jogos"), ("15:02", "Chuva forte à noite")]
    if fala is not None:
        s.caption, s.chip, s.magui_state = fala, "speaking", "speaking"
    return s, agora


def pintar(tela, tam: QSize, sn, agora, region: QRect | None = None, img: QImage | None = None) -> QImage:
    img = img or QImage(tam, QImage.Format.Format_RGB32)
    tela._larg = tam.width()
    tela._balao_tick(sn)
    tela.balao.pronto()  # um quadro só: o balão já aberto
    p = QPainter(img)
    tela.paint(p, tam, sn, agora, mono=0.0, region=region)
    p.end()
    return img


def hits(tela, tam: QSize, img: QImage) -> None:
    s = tam.width() / 1920
    p = QPainter(img)
    p.setPen(QPen(QColor("#ff40c0"), 2))
    for r in [tela.MASCOT_RECT, *tela.hit_rects().values()]:
        p.drawRect(round(r.x() * s), round(r.y() * s), round(r.width() * s), round(r.height() * s))
    p.end()


def custo(tela, tam: QSize, sn, agora) -> tuple[float, float, int]:
    """(repinturas/s, ms por paint, pinturas) parada em casa, 20 s de relógio falso."""
    tela.palco.ator.diretor = None
    img = pintar(tela, tam, sn, agora)
    mono, fim, n, gasto = 0.0, 20.0, 0, 0.0
    seg = -1
    while mono < fim:
        rects, nxt = tela.scene_tick(mono, tam)
        now = agora + timedelta(seconds=mono)
        if int(mono) != seg:
            seg = int(mono)
            rects += tela.dirty_regions(sn, now, tam)
        for r in rects:
            t0 = time.perf_counter()
            pintar(tela, tam, sn, now, r, img)
            gasto += time.perf_counter() - t0
            n += 1
        mono = max(mono + 0.001, min(nxt, mono + 1.0))
    return n / fim, 1000 * gasto / max(1, n), n


def main() -> int:
    from wired import santuario_textos as st

    out = Path(sys.argv[1]) if len(sys.argv) > 1 else SAIDA
    out.mkdir(parents=True, exist_ok=True)
    QGuiApplication.instance() or QGuiApplication([])
    erros: list[str] = []
    for rot, tam in TAMANHOS.items():
        tela, ator = montar()
        por(tela, ator, "casa")
        sn, agora = snap()
        img = pintar(tela, tam, sn, agora)
        img.save(str(out / f"tela_{rot}.png"))
        conf = QImage(tam, QImage.Format.Format_RGB32)
        cp = QPainter(conf)
        ok = st.desenhar(cp, tam.width() / 1920, st.dados_extremos())
        cp.end()
        fora = [r for r in ok if r.tipo == "texto" and not QRect(*_caixa(r.caixa, tam)).contains(r.rect)]
        erros += [f"{rot}: texto fora da caixa {r.caixa}: {r.texto!r}" for r in fora]
        fala = "Oi, Pedro! O kernel novo saiu hoje e dizem que melhora o escalonador para os jogos."
        sn2, _ = snap(fala)
        tela.tw.feed(fala, 0.0)
        tela.tw.feed(fala, 1e6)
        pintar(tela, tam, sn2, agora).save(str(out / f"fala_{rot}.png"))
        por(tela, ator, "varanda")
        pintar(tela, tam, sn2, agora).save(str(out / f"varanda_{rot}.png"))
        por(tela, ator, "casa")
        img = pintar(tela, tam, sn, agora)
        hits(tela, tam, img)
        img.save(str(out / f"hit_{rot}.png"))
        tela2, ator2 = montar()
        por(tela2, ator2, "casa")
        rps, ms_, n = custo(tela2, tam, sn, agora)
        print(f"{rot}: parada {rps:.1f} repinturas/s, {ms_:.2f} ms por paint ({n} em 20 s)")
    for e in erros:
        print("ERRO", e)
    print(f"prévias em {out}")
    return 1 if erros else 0


def _caixa(nome: str, tam: QSize) -> tuple[int, int, int, int]:
    from wired import santuario_layout as L

    x0, y0, x1, y1 = L.caixa_tela(L.CAIXAS[nome], tam.width(), tam.height())
    return x0, y0, x1 - x0, y1 - y0


if __name__ == "__main__":
    sys.exit(main())
