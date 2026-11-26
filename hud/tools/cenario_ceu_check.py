"""Confere o céu vivo do palco (``wired/cenario_ceu.py``): horas do dia, custo e um GIF.

Uso (fora da tela, sem mexer no HUD que está rodando):

    .venv/bin/python hud/tools/cenario_ceu_check.py PASTA_DE_SAIDA

Grava em PASTA_DE_SAIDA:

- ``hora_<nome>.png`` (madrugada 5h30, amanhecer 6h15, dia 13h, pôr do sol 18h15, noite 22h): o
  ``MainScreen`` inteiro em 2560×1440 com o céu vivo (e os outros ``cenario_*`` que existirem);
  ``horas_palco.png``: os recortes do palco lado a lado; ``zoom_<nome>.png``: lua e cidade 2×;
- ``ceu_noite.gif`` / ``ceu_dia.gif``: lua, nuvem e janelas ao longo de alguns minutos simulados
  (um quadro por mudança), recortado e ampliado 2× (vizinho mais próximo).

E mede, só com os elementos do céu (``criar()``), simulando o laço do HUD (``scene_tick`` →
``paint(region=...)``) por ``SEGUNDOS`` em 2560×1440, de noite e de dia: repinturas/s, área
repintada, ``paint`` (mediana/p95) e ``tick``; o tempo de ``graduar`` por hora; e confere que o palco
com as janelas no estado inicial sai igual ao cache (pixels diferentes), de noite e de dia.
"""

from __future__ import annotations

import os
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtCore import QRect, QSize  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage, QPainter  # noqa: E402

HORAS = (("madrugada", 5, 30), ("amanhecer", 6, 15), ("dia", 13, 0), ("por_do_sol", 18, 15), ("noite", 22, 0))
SEGUNDOS = 600.0
SIZE = QSize(2560, 1440)


def _agora(h: int, m: int) -> datetime:
    return datetime(2026, 11, 10, h, m, 0)


def _tela(now: datetime, mono: float, so_ceu: bool = False, elementos=None):
    from nova_ui_pixel_check import snapshot_do_mockup
    from wired import cenario_ceu
    from wired.main_screen import MainScreen

    sc = MainScreen()
    if so_ceu or elementos is not None:
        sc.palco.elementos = cenario_ceu.criar() if elementos is None else elementos
    snap = snapshot_do_mockup()
    sc.set_time(now)
    sc.scene_tick(mono, SIZE)
    img = QImage(SIZE, QImage.Format.Format_RGB32)
    p = QPainter(img)
    sc.paint(p, SIZE, snap, now, mono=mono)
    p.end()
    return sc, snap, img


def _np(img: QImage):
    import numpy as np

    img = img.convertToFormat(QImage.Format.Format_RGB32)
    return np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(
        img.height(), img.bytesPerLine() // 4, 4)[:, :img.width(), 2::-1].copy()  # BGRA → RGB


def medir(now: datetime, segundos: float = SEGUNDOS) -> dict:
    """O laço do HUD só com o céu: ``scene_tick`` diz quando e onde, ``paint(region=r)`` repinta."""
    sc, snap, img = _tela(now, 0.0, so_ceu=True)
    tick_ms, paint_ms, area, quadros, ticks = [], [], 0, 0, 0
    agora = 0.0
    while agora < segundos:
        t0 = time.perf_counter()
        rects, prazo = sc.scene_tick(agora, SIZE)
        tick_ms.append((time.perf_counter() - t0) * 1000)
        ticks += 1
        if rects:
            t0 = time.perf_counter()
            p = QPainter(img)
            for r in rects:
                sc.paint(p, SIZE, snap, now, mono=agora, region=r)
                area += r.width() * r.height()
            p.end()
            paint_ms.append((time.perf_counter() - t0) * 1000)
            quadros += 1
        agora = max(agora + 0.001, prazo)
    gasto = (sum(tick_ms) + sum(paint_ms)) / 1000
    return {"repinturas_s": quadros / segundos, "ticks_s": ticks / segundos,
            "paint_med_ms": statistics.median(paint_ms) if paint_ms else 0.0,
            "paint_p95_ms": sorted(paint_ms)[int(len(paint_ms) * 0.95)] if paint_ms else 0.0,
            "tick_med_ms": statistics.median(tick_ms), "px_por_repintura": area / max(1, quadros),
            "px_s": area / segundos, "cpu_pct": 100 * gasto / segundos}


def gif(now: datetime, saida: Path, segundos: float = 360.0, quadros_max: int = 90) -> int:
    """Lua + nuvem (em cima) e janelas (embaixo), um quadro por mudança, 2×."""
    from PIL import Image
    from wired import cenario_ceu

    sc, snap, img = _tela(now, 0.0, so_ceu=True)
    lua = cenario_ceu.ativos().meta["lua"]
    s = SIZE.width() / 1920
    cx = round(cenario_ceu.cel_x(lua["cx"]) * s)
    cy = round(cenario_ceu.cel_y(lua["cy"]) * s)
    a_lua = QRect(cx - 300, cy - 90, 600, 150)
    a_jan = QRect(760, 420, 600, 300)
    frames, durs = [], []
    agora, ultimo = 0.0, 0.0

    def quadro():
        a = Image.fromarray(_np(img.copy(a_lua)))
        b = Image.fromarray(_np(img.copy(a_jan)))
        f = Image.new("RGB", (600, 450))
        f.paste(a, (0, 0))
        f.paste(b, (0, 150))
        return f.resize((1200, 900), Image.NEAREST)

    frames.append(quadro())
    while agora < segundos and len(frames) < quadros_max:
        rects, prazo = sc.scene_tick(agora, SIZE)
        if rects:
            p = QPainter(img)
            for r in rects:
                sc.paint(p, SIZE, snap, now, mono=agora, region=r)
            p.end()
            durs.append(max(80, min(600, int((agora - ultimo) * 1000 / 6))))
            ultimo = agora
            frames.append(quadro())
        agora = max(agora + 0.001, prazo)
    durs.append(600)
    frames[0].save(saida, save_all=True, append_images=frames[1:], duration=durs, loop=0)
    return len(frames)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    out = Path(argv[1])
    out.mkdir(parents=True, exist_ok=True)
    _app = QGuiApplication.instance() or QGuiApplication([])
    from PIL import Image
    from wired import cenario_ceu, palco, sky

    # graduar: tempo por hora (fundo + frente)
    for nome, h, m in HORAS:
        sk = sky.sky_at(_agora(h, m))
        fundo, frente = palco._camada(str(palco.FUNDO_PATH)), palco._com_veu(str(palco.FRENTE_PATH))
        t0 = time.perf_counter()
        cenario_ceu.graduar("fundo", fundo, sk)
        t1 = time.perf_counter()
        cenario_ceu.graduar("frente", frente, sk)
        t2 = time.perf_counter()
        pesos = ", ".join(f"{k} {v:.2f}" for k, v in cenario_ceu.pesos(sk).items())
        print(f"{nome:11s} pesos: {pesos:40s} graduar fundo {1000 * (t1 - t0):5.0f} ms, "
              f"frente {1000 * (t2 - t1):4.0f} ms")

    # as horas (palco inteiro)
    recortes = []
    for nome, h, m in HORAS:
        _, _, img = _tela(_agora(h, m), 30.0)
        img.save(str(out / f"hora_{nome}.png"))
        recortes.append(Image.fromarray(_np(img.copy(QRect(700, 160, 1400, 700)))))
        Image.fromarray(_np(img.copy(QRect(940, 170, 700, 380)))).resize((1400, 760), Image.NEAREST).save(
            out / f"zoom_{nome}.png")
    lado = Image.new("RGB", (1400, 350 * 3))
    for k, im in enumerate(recortes):
        lado.paste(im.resize((700, 350), Image.NEAREST), ((k % 2) * 700, (k // 2) * 350))
    lado.save(out / "horas_palco.png")

    # as janelas no estado inicial saem iguais ao cache (a mesma arte pelo mesmo caminho), de noite e de dia
    import numpy as np

    for nome, h, m in (("noite", 22, 0), ("dia", 13, 0)):
        jan = [e for e in cenario_ceu.criar() if isinstance(e, cenario_ceu.Janelas)]
        _, _, com = _tela(_agora(h, m), 0.0, elementos=jan)
        _, _, sem = _tela(_agora(h, m), 0.0, elementos=[])
        d = np.abs(_np(com).astype(int) - _np(sem).astype(int)).max(-1)
        print(f"janelas ({nome}), estado inicial x cache: {(d > 0).sum()} px diferentes (máx {d.max()})")

    for nome, h, m in (("noite", 22, 0), ("dia", 13, 0)):
        r = medir(_agora(h, m))
        print(f"custo {nome} ({SEGUNDOS:.0f} s simulados, 2560×1440): " + ", ".join(
            f"{k}={v:.3f}" for k, v in r.items()))
        n = gif(_agora(h, m), out / f"ceu_{nome}.gif")
        print(f"  ceu_{nome}.gif: {n} quadros")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
