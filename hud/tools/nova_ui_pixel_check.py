"""Confere a tela principal contra o mockup "pixel edition" (docs/design/nova-ui/PIXEL.md).

Uso (fora da tela, sem mexer no HUD que está rodando):

    .venv/bin/python hud/tools/nova_ui_pixel_check.py MOCKUP.png PASTA_DE_SAIDA

Renderiza o ``MainScreen`` com um ``Snapshot`` preenchido com os valores do mockup (7 %, 53 °C,
3.9 GHz, 15:03:04…) em 1672×941 (a grade do mockup: 1 px do render = 1 px do mockup) e em 2560×1440
(o monitor 2), e grava: ``render_1672.png``, ``render_2560x1440.png``, ``lado_a_lado.png`` (mockup à
esquerda), ``sobreposicao.png`` (50 %/50 %) e ``diferenca.png`` (|mockup − render| × 1,5). Imprime a
diferença média por pixel. Diferenças de texto/fonte são esperadas (o mockup é gerado por IA, com
valores congelados e alguns textos errados); geometria e cor devem coincidir.
"""

from __future__ import annotations

import math
import os
import sys
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from PySide6.QtCore import QSize  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage, QPainter  # noqa: E402

NOW = datetime(2026, 11, 9, 15, 3, 4)


def _serie(base: float, amp: float, n: int = 120, ph: float = 0.0) -> list[float]:
    return [max(0.0, min(100.0, base + amp * math.sin(i / 9 + ph) + amp * 0.5 * math.sin(i / 3.7 + ph)))
            for i in range(n)]


def snapshot_do_mockup():
    from wired.data import SelfView
    from wired.main_screen import Pilot, Snapshot

    return Snapshot(
        cpu=7.0, cpu_temp=53.0, cpu_mhz=3900.0, gpu=9.0, gpu_temp=55.0, vram=16.0, vram_txt="2.6/16G",
        ram=30.0, ram_txt="9.6/32G", swap_used_gb=0.0, swap_total_gb=16.0, disk_pct=59.0,
        fps=60.0, fps_series=[0, 0] + [55 + (i % 7) for i in range(40)] + [10, 5],
        net_down=3.3 * 1000, net_up=22.3 * 1000, net_series=[0] * 40 + [0, 90, 10, 30, 5, 0, 0, 0, 0, 0],
        net_ip="192.168.0.212", net_gateway="192.168.0.1", net_dns="100.100.100.100",
        self_usage=SelfView(cpu=40.0, cpu_total=7.0, ram_mb=1843.0, gpu=1.0, vram_mb=80.0),
        history={"cpu": _serie(27, 3), "gpu": _serie(28, 8, ph=1), "ram": _serie(47, 5, ph=2)},
        history_axis=[(0.0, "14:03"), (0.25, "14:18"), (0.5, "14:33"), (0.75, "14:47"), (1.0, "15:02")],
        specs=[("CPU", "Intel Core i5-11400F · 6C/12T"), ("GPU", "AMD Radeon RX 9060 XT · 16 GB"),
               ("M/B", "Gigabyte Z490 Aorus Pro AX"), ("RAM", "32 GB"), ("OS", "Nobara Linux 44 · 7.2.9"),
               ("MESA", "26.2.6")],
        pilots=[Pilot("DualSense", 95, "BT")], magui_state="sleeping",
    )


def render(size: QSize) -> QImage:
    from wired.main_screen import MainScreen

    img = QImage(size, QImage.Format.Format_RGB32)
    p = QPainter(img)
    MainScreen().paint(p, size, snapshot_do_mockup(), NOW, mono=0.0)
    p.end()
    return img


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    mock, out = Path(argv[1]), Path(argv[2])
    out.mkdir(parents=True, exist_ok=True)
    _app = QGuiApplication.instance() or QGuiApplication([])
    render(QSize(1672, 941)).save(str(out / "render_1672.png"))
    render(QSize(2560, 1440)).save(str(out / "render_2560x1440.png"))
    a = np.asarray(Image.open(mock).convert("RGB")).astype(int)
    b = np.asarray(Image.open(out / "render_1672.png").convert("RGB")).astype(int)
    Image.fromarray(np.concatenate([a, b], axis=1).astype(np.uint8)).save(out / "lado_a_lado.png")
    Image.fromarray(((a + b) / 2).astype(np.uint8)).save(out / "sobreposicao.png")
    d = np.abs(a - b).sum(-1)
    Image.fromarray(np.clip(d * 1.5, 0, 255).astype(np.uint8)).save(out / "diferenca.png")
    print(f"diferença média por pixel (soma RGB): {d.mean():.1f} → {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
