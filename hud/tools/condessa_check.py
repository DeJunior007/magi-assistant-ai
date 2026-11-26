"""Confere a Condessa animada no palco do HUD (``wired/condessa_ator.py``).

Uso (fora da tela, sem mexer no HUD que está rodando):

    .venv/bin/python hud/tools/condessa_check.py PASTA_DE_SAIDA [MOCKUP.png]

Grava, para 2560×1440 (o monitor 2) e 1920×1080:

- ``tela_<WxH>_<pose>.png``: o painel inteiro com ela numa pose (idle, happy, thinking, falando
  com a boca 3 na camada, virada falando, dormindo, acenando, pulinho);
- ``zoom_<WxH>.png``: as poses lado a lado, recortadas em volta dela e do balão, ampliadas 3× (vizinho
  mais próximo: dá para ver se algum pixel borrou);
- ``mockup_vs_render.png`` (se o mockup for passado): o recorte do mockup e o do render 1672×941.

E confere/mede:

- pixel exato: cada pixel opaco do quadro tem de sair igual, como bloco k×k, na tela;
- custo: simula 60 s de HUD (o ``face_tick`` do gamerhud: ``scene_tick`` → ``paint(region=...)``)
  com um roteiro de pedidos (piscadas, expressões, fala de 7 s com a boca a ~20/s, sono) e imprime
  repinturas/s e o tempo de ``tick`` e de ``paint`` por quadro.
"""

from __future__ import annotations

import math
import os
import random
import statistics
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtCore import QRect, QSize, Qt  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter  # noqa: E402

POSES = [  # (nome, tag, posição na tag, nível da boca)
    ("idle", "idle", 7, None),
    ("happy", "happy", 12, None),
    ("thinking", "thinking", 14, None),
    ("falando", "idle", 12, 3),
    ("virada-falando", "idle-virada", 3, 4),
    ("dormindo", "dormindo", 20, None),
    ("acenar", "acenar", 18, None),
    ("pulinho", "pulinho", 9, None),
]


def _ator():
    from wired import condessa_ator

    return condessa_ator.CondessaAtor(diretor=False, relogio=lambda: 0.0)


def _tela(ator, size: QSize, snap) -> QImage:
    from nova_ui_pixel_check import NOW
    from wired.main_screen import MainScreen

    sc = MainScreen()
    sc.palco.ator = ator
    img = QImage(size, QImage.Format.Format_RGB32)
    p = QPainter(img)
    sc.paint(p, size, snap, NOW, mono=0.0)
    p.end()
    return img


def _pose(ator, tag: str, pos: int, boca: int | None = None) -> None:
    ator.player.tocar(tag, 0.0, loop=True, pos=pos)
    ator.aplicar([("boca", boca)] if boca else [("boca_fim",)])


def conferir_pixels(ator, img: QImage, s: float) -> int:
    """Pixels opacos do quadro atual que não saíram exatamente iguais (bloco k×k) na tela."""
    r = ator.rect_dispositivo(s)
    k = ator.escala_inteira(s)
    q = ator.quadros.imagem(ator.player.indice).copy()
    b = ator.boca_visivel()
    if b is not None:  # a boca da camada por cima, como no paint
        pb = QPainter(q)
        pb.drawImage(b[1], b[2], b[0])
        pb.end()
    ruins = 0
    for y in range(q.height()):
        for x in range(q.width()):
            c = q.pixel(x, y)
            if c >> 24 != 0xFF:
                continue
            for dy in range(k):
                for dx in range(k):
                    px, py = r.x() + x * k + dx, r.y() + y * k + dy
                    if not img.rect().contains(px, py):
                        continue
                    if (img.pixel(px, py) & 0xFFFFFF) != (c & 0xFFFFFF):
                        ruins += 1
    return ruins


def zoom(imgs: list[QImage], area: QRect, f: int = 3) -> QImage:
    w = area.width() * f * len(imgs) + 8 * (len(imgs) - 1)
    out = QImage(w, area.height() * f, QImage.Format.Format_RGB32)
    out.fill(QColor("#000000"))
    p = QPainter(out)
    for i, im in enumerate(imgs):
        part = im.copy(area).scaled(area.width() * f, area.height() * f, Qt.AspectRatioMode.IgnoreAspectRatio,
                                    Qt.TransformationMode.FastTransformation)
        p.drawImage(i * (area.width() * f + 8), 0, part)
    p.end()
    return out


def medir(segundos: float = 60.0, size: QSize | None = None) -> dict:
    """Simula o laço do HUD (``face_tick``): só repinta os retângulos que o ``scene_tick`` devolve."""
    from nova_ui_pixel_check import NOW, snapshot_do_mockup
    from wired.main_screen import MainScreen

    size = size or QSize(2560, 1440)
    rel = [0.0]
    from wired import condessa_ator
    from wired.diretor import nivel_boca

    class Roteiro:  # pedidos como o diretor mandaria
        def __init__(self):
            self.rng, self.prox_piscada = random.Random(3), 2.0

        def tick(self, agora, ocupado=False, cabeca="frente"):
            out = []
            if 5.2 <= agora < 12.0:
                v = 0.5 + 0.45 * math.sin(agora * 17) * self.rng.random()
                out.append(("boca", nivel_boca(v)))
            elif 12.0 <= agora < 12.1:
                out.append(("boca_fim",))
            for t, ped in ((2.0, ("tocar", "listening")), (4.0, ("tocar", "thinking")),
                           (14.0, ("tocar", "happy")), (40.0, ("loop", "dormindo"))):
                if t <= agora < t + 0.05:
                    out.append(ped)
            if agora >= self.prox_piscada and agora < 40:
                self.prox_piscada = agora + self.rng.uniform(3, 6)
                out.append(("tocar", "piscada"))
            return out

    ator = condessa_ator.CondessaAtor(diretor=Roteiro(), relogio=lambda: rel[0])
    sc = MainScreen()
    sc.palco.ator = ator
    snap = snapshot_do_mockup()
    img = QImage(size, QImage.Format.Format_RGB32)
    p = QPainter(img)
    sc.paint(p, size, snap, NOW, mono=0.0)
    p.end()
    tick_ms, paint_ms, quadros, area = [], [], 0, 0
    agora = 0.0
    while agora < segundos:
        rel[0] = agora
        t0 = time.perf_counter()
        rects, prazo = sc.scene_tick(agora, size)
        tick_ms.append((time.perf_counter() - t0) * 1000)
        if rects:
            t0 = time.perf_counter()
            p = QPainter(img)
            for r in rects:
                sc.paint(p, size, snap, NOW, mono=agora, region=r)
                area += r.width() * r.height()
            p.end()
            paint_ms.append((time.perf_counter() - t0) * 1000)
            quadros += 1
        agora = max(agora + 0.001, prazo)
    return {
        "segundos": segundos, "repinturas": quadros, "por_s": quadros / segundos,
        "paint_med_ms": statistics.median(paint_ms),
        "paint_p95_ms": sorted(paint_ms)[int(len(paint_ms) * 0.95)],
        "tick_med_ms": statistics.median(tick_ms), "tick_max_ms": max(tick_ms), "ticks": len(tick_ms),
        "px_por_repintura": area / max(1, quadros),
    }


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3):
        print(__doc__)
        return 2
    out = Path(argv[1])
    out.mkdir(parents=True, exist_ok=True)
    _app = QGuiApplication.instance() or QGuiApplication([])
    from nova_ui_pixel_check import snapshot_do_mockup
    from wired import main_screen as ms

    snap = snapshot_do_mockup()
    ator = _ator()
    for size in (QSize(2560, 1440), QSize(1920, 1080)):
        s = size.width() / ms.W
        imgs = []
        for nome, tag, pos, boca in POSES:
            _pose(ator, tag, pos, boca)
            img = _tela(ator, size, snap)
            ruins = conferir_pixels(ator, img, s)
            print(f"{size.width()}×{size.height()} {nome:15s} k={ator.escala_inteira(s)} "
                  f"quadro={ator.rect_dispositivo(s).getRect()} pixels diferentes={ruins}")
            img.save(str(out / f"tela_{size.width()}x{size.height()}_{nome}.png"))
            imgs.append(img)
        r = ator.rect_dispositivo(s)
        balao = ms.dev_rect(ms.BALAO, s)
        area = r.united(balao).adjusted(-20, -20, 20, 20)
        zoom(imgs[:4], area, 2).save(str(out / f"zoom_{size.width()}x{size.height()}_a.png"))
        zoom(imgs[4:], area, 2).save(str(out / f"zoom_{size.width()}x{size.height()}_b.png"))
    if len(argv) == 3:  # mockup (1672×941) ao lado do render na mesma grade
        _pose(ator, "idle", 7)
        img = _tela(ator, QSize(1672, 941), snap)
        mock = QImage(argv[2])
        area = QRect(560, 170, 520, 420)
        lado = zoom([mock.convertToFormat(QImage.Format.Format_RGB32), img], area, 2)
        lado.save(str(out / "mockup_vs_render.png"))
    m = medir()
    print("custo (60 s simulados, 2560×1440): " + ", ".join(
        f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}" for k, v in m.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
