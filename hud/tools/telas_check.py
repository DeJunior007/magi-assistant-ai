"""Confere o Modo Discreto (``wired/tela_discreta.py``) e o cartão do overlay (``wired/tela_cartao.py``,
``CartaoVivo``) e mede o custo.

Uso (fora da tela, sem mexer no HUD que está rodando):

    .venv/bin/python hud/tools/telas_check.py PASTA_DE_SAIDA [SEGUNDOS]

Para cada cena — o Modo Discreto em 2560×1440 (o monitor 2) à tarde, no anoitecer, à meia-noite e de
madrugada, e o cartão do overlay (493×132) à tarde acordada e à meia-noite dormindo:

- simula ``SEGUNDOS`` (padrão 120) do laço como o ``face_tick`` do gamerhud (no overlay, o ``quadro``
  da janela): ``tick`` no prazo pedido → pintura de cada retângulo sujo, mais o 1 Hz (relógio/hora),
  com uma rajada de vento logo no começo; imprime repinturas/s, área média por repintura, mediana/p95
  de ``scene_tick`` e de ``paint`` e o tempo de CPU estimado (soma do trabalho ÷ tempo simulado, em %
  de um núcleo; não conta o custo fixo de acordar o timer do Qt nem a cópia para a tela do compositor);
- confere que a camada estática remendada pelos retângulos sujos é idêntica, pixel a pixel, à camada
  refeita inteira no mesmo estado, e que nenhum pixel mudou fora dos retângulos devolvidos;
- grava ``<cena>.png`` (a tela inteira no fim) e ``<cena>.gif`` (12 s a 10 q/s do pedaço vivo, em
  meia escala por vizinho mais próximo).
"""

from __future__ import annotations

import os
import random
import statistics
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hud"))

from PySide6.QtCore import QRect, QSize  # noqa: E402
from PySide6.QtGui import QImage, QPainter, QRegion  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

SIZE = QSize(2560, 1440)
VIVA = QRect(1200, 300, 1360, 900)
CENAS = {
    "discreto-tarde": (datetime(2026, 11, 9, 15, 3, 4), "sleeping", VIVA),
    "discreto-anoitecer": (datetime(2026, 11, 9, 19, 0, 0), "sleeping", VIVA),
    "discreto-meianoite": (datetime(2026, 11, 10, 0, 5, 0), "sleeping", VIVA),
    "discreto-madrugada": (datetime(2026, 11, 10, 5, 30, 0), "sleeping", VIVA),
}
OVERLAY = {
    "overlay-tarde-acordada": (datetime(2026, 11, 9, 15, 3, 4), "listening"),
    "overlay-meianoite-dormindo": (datetime(2026, 11, 10, 0, 5, 0), "sleeping"),
}


def _rajada_cedo(tela, mono: float) -> None:
    """Uma rajada 2 s depois do começo (para o GIF e a medida verem o vento)."""
    from wired.tela_base import Rajada
    cena = getattr(tela, "cena", None) or tela.c
    v = getattr(cena, "vento", None)
    if v is not None:
        v.rajadas = [Rajada(mono + 2.0, 0.95, 1.2, 2.5, 2.2)]
        v.garantir(mono)


def simular(nome: str, segundos: float, saida: Path) -> dict:
    from wired import tela_discreta
    from wired.main_screen import Snapshot

    quando, estado, viva = CENAS[nome]
    clk = [1000.0]
    tela = tela_discreta.criar(rng=random.Random(7), relogio=lambda: clk[0])
    snap = Snapshot(magui_state=estado)
    tela_img = QImage(SIZE, QImage.Format.Format_RGB32)
    tela_img.fill(0)
    p = QPainter(tela_img)
    tela.paint(p, SIZE, snap, quando, mono=clk[0])
    p.end()
    _rajada_cedo(tela, clk[0])
    t_fim = clk[0] + segundos
    prox_seg = clk[0] + 1.0
    tick_ms, paint_ms, areas = [], [], []
    repinturas = 0
    fora = 0
    frames = []
    prox_frame = clk[0]
    prazo = clk[0]
    while clk[0] < t_fim:
        clk[0] = min(prazo, prox_seg, prox_frame)
        agora = quando + timedelta(seconds=int(clk[0] - 1000.0))  # o relógio anda
        if clk[0] >= prox_seg:  # wired_beat: 1 Hz
            prox_seg += 1.0
            rs = tela.dirty_regions(snap, agora, SIZE)
            for r in rs:
                t0 = time.perf_counter()
                p = QPainter(tela_img)
                tela.paint(p, SIZE, snap, agora, mono=clk[0], region=r)
                p.end()
                paint_ms.append((time.perf_counter() - t0) * 1000)
                areas.append(r.width() * r.height())
                repinturas += 1
        if clk[0] >= prazo:
            antes = tela.imagem().copy()
            t0 = time.perf_counter()
            rects, prazo = tela.scene_tick(clk[0], SIZE)
            tick_ms.append((time.perf_counter() - t0) * 1000)
            # nada mudou fora dos retângulos devolvidos
            depois = tela.imagem()
            if rects or antes != depois:
                reg = QRegion()
                for r in rects:
                    reg = reg.united(QRegion(r))
                a = antes.copy()
                pa = QPainter(a)
                pa.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
                for r in reg:
                    pa.drawImage(r, depois, r)
                pa.end()
                if a != depois:
                    fora += 1
            for r in rects:
                t0 = time.perf_counter()
                p = QPainter(tela_img)
                tela.paint(p, SIZE, snap, agora, mono=clk[0], region=r)
                p.end()
                paint_ms.append((time.perf_counter() - t0) * 1000)
                areas.append(r.width() * r.height())
                repinturas += 1
        if clk[0] >= prox_frame:
            prox_frame += 0.1
            if clk[0] - 1000.0 <= 12.0:
                frames.append(tela_img.copy(viva).scaled(viva.width() // 2, viva.height() // 2))
    # remendada == refeita inteira
    remendada = tela.imagem().copy()
    tela._compor([remendada.rect()], SIZE)
    identica = remendada == tela.imagem()
    saida.mkdir(parents=True, exist_ok=True)
    tela_img.save(str(saida / f"{nome}.png"))
    _gif(frames, saida / f"{nome}.gif")
    total = sum(tick_ms) + sum(paint_ms)
    return {
        "cena": nome, "modo": "discreto", "repinturas_s": repinturas / segundos,
        "area_media_px": statistics.mean(areas) if areas else 0,
        "tick_ms_mediana": statistics.median(tick_ms) if tick_ms else 0,
        "tick_ms_p95": statistics.quantiles(tick_ms, n=20)[18] if len(tick_ms) > 20 else max(tick_ms or [0]),
        "paint_ms_mediana": statistics.median(paint_ms) if paint_ms else 0,
        "paint_ms_p95": (statistics.quantiles(paint_ms, n=20)[18] if len(paint_ms) > 20
                         else max(paint_ms or [0])),
        "acordadas_s": len(tick_ms) / segundos,
        "cpu_pct": total / (segundos * 1000) * 100,
        "identica": identica, "fora_dos_rects": fora,
    }


def simular_overlay(nome: str, segundos: float, saida: Path) -> dict:
    """O cartão do overlay: ``tick`` no prazo → cópia dos retângulos sujos para a "janela"."""
    from wired import tela_cartao

    quando, estado = OVERLAY[nome]
    clk = [1000.0]
    v = tela_cartao.criar_vivo(random.Random(7), relogio=lambda: clk[0])
    v.magui = estado
    v.atualizar(quando, clk[0])
    janela = QImage(v.imagem().size(), QImage.Format.Format_ARGB32_Premultiplied)
    janela.fill(0)
    _rajada_cedo(v, clk[0])
    t_fim, prazo, prox_seg, prox_frame = clk[0] + segundos, clk[0], clk[0] + 1.0, clk[0]
    tick_ms, paint_ms, areas, frames, fora = [], [], [], [], 0

    def pintar(r):
        t0 = time.perf_counter()
        p = QPainter(janela)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.drawImage(r, v.imagem(), r)
        p.end()
        paint_ms.append((time.perf_counter() - t0) * 1000)
        areas.append(r.width() * r.height())

    pintar(janela.rect())
    while clk[0] < t_fim:
        clk[0] = min(prazo, prox_seg, prox_frame)
        if clk[0] >= prox_seg:  # passo de 1 Hz da janela: a hora
            prox_seg += 1.0
            t0 = time.perf_counter()
            rs = v.atualizar(quando + timedelta(seconds=int(clk[0] - 1000.0)), clk[0])
            tick_ms.append((time.perf_counter() - t0) * 1000)
            for r in rs:
                pintar(r)
        if clk[0] >= prazo:
            antes = v.imagem().copy()
            t0 = time.perf_counter()
            rects, prazo = v.tick(clk[0])
            tick_ms.append((time.perf_counter() - t0) * 1000)
            a = antes.copy()
            pa = QPainter(a)
            pa.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
            for r in rects:
                pa.drawImage(r, v.imagem(), r)
            pa.end()
            fora += a != v.imagem()
            for r in rects:
                pintar(r)
        if clk[0] >= prox_frame:
            prox_frame += 0.1
            if clk[0] - 1000.0 <= 12.0:
                fundo = QImage(janela.size(), QImage.Format.Format_RGB32)
                fundo.fill(0x1B1E25)
                p = QPainter(fundo)
                p.drawImage(0, 0, janela)
                p.end()
                frames.append(fundo.scaled(fundo.width() * 2, fundo.height() * 2))
    remendada = v.imagem().copy()
    v._compor([remendada.rect()])
    identica = remendada == v.imagem() and janela == v.imagem()
    saida.mkdir(parents=True, exist_ok=True)
    janela.save(str(saida / f"{nome}.png"))
    _gif(frames, saida / f"{nome}.gif")
    total = sum(tick_ms) + sum(paint_ms)
    return _resumo(nome, "cartao", tick_ms, paint_ms, areas, segundos, total, identica, fora)


def _resumo(nome, modo, tick_ms, paint_ms, areas, segundos, total, identica, fora) -> dict:
    def p95(xs):
        return statistics.quantiles(xs, n=20)[18] if len(xs) > 20 else max(xs or [0])

    return {
        "cena": nome, "modo": modo, "repinturas_s": len(paint_ms) / segundos,
        "area_media_px": statistics.mean(areas) if areas else 0,
        "tick_ms_mediana": statistics.median(tick_ms) if tick_ms else 0, "tick_ms_p95": p95(tick_ms),
        "paint_ms_mediana": statistics.median(paint_ms) if paint_ms else 0, "paint_ms_p95": p95(paint_ms),
        "acordadas_s": len(tick_ms) / segundos, "cpu_pct": total / (segundos * 1000) * 100,
        "identica": identica, "fora_dos_rects": fora,
    }


def _gif(frames: list[QImage], path: Path) -> None:
    try:
        from PIL import Image
    except ImportError:
        return
    ims = []
    for f in frames:
        f = f.convertToFormat(QImage.Format.Format_RGB888)
        b = bytes(f.constBits())[: f.sizeInBytes()]
        im = Image.frombuffer("RGB", (f.width(), f.height()), b, "raw", "RGB", f.bytesPerLine(), 1)
        ims.append(im.convert("P", palette=Image.ADAPTIVE, colors=255))
    if ims:
        ims[0].save(path, save_all=True, append_images=ims[1:], duration=100, loop=0, optimize=False)


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    saida = Path(sys.argv[1])
    segundos = float(sys.argv[2]) if len(sys.argv) > 2 else 120.0
    _app = QApplication.instance() or QApplication([])
    ok = True
    for nome in list(CENAS) + list(OVERLAY):
        r = simular(nome, segundos, saida) if nome in CENAS else simular_overlay(nome, segundos, saida)
        ok = ok and r["identica"] and r["fora_dos_rects"] == 0
        print(f"{r['cena']:27s} {r['modo']:6s}  {r['repinturas_s']:5.2f} repint/s  "
              f"{r['acordadas_s']:5.2f} ticks/s  área {r['area_media_px'] / 1000:6.1f} kpx  "
              f"tick {r['tick_ms_mediana']:.2f}/{r['tick_ms_p95']:.2f} ms  "
              f"paint {r['paint_ms_mediana']:.2f}/{r['paint_ms_p95']:.2f} ms  "
              f"CPU ≈ {r['cpu_pct']:.2f} %  idêntica={r['identica']}  fora={r['fora_dos_rects']}")
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
