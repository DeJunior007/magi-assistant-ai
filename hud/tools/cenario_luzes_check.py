"""Confere as luzes do palco (``wired/cenario_luzes.py``): imagens, GIFs e custo.

Uso (fora da tela, sem mexer no HUD que está rodando):

    .venv/bin/python hud/tools/cenario_luzes_check.py PASTA_DE_SAIDA [SEGUNDOS]

Grava, em 2560×1440 (o monitor 2), com só as luzes no palco (os outros elementos do cenário de fora,
para a medida ser só delas):

- ``tela_{noite,fim-de-tarde,dia}.png``: o painel inteiro;
- ``lanterna_horas.png`` e ``computador_horas.png``: recortes ampliados 4× (vizinho mais próximo) das
  três horas lado a lado; ``lanterna_quadros.png``: os 4 desenhos da chama nos 3 degraus;
  ``computador_quadros.png``: olhos abertos/meio/fechados, digitando, rodando, scanline;
- ``lanterna_noite.gif``, ``lanterna_fim-de-tarde.gif`` e ``computador_noite.gif``: o laço do HUD
  simulado (``scene_tick`` → ``paint(region=...)``) recortado e ampliado, com o tempo real de cada quadro.

E mede (SEGUNDOS simulados, padrão 60, noite e dia): repinturas/s, px por repintura, mediana e p95 do
``paint`` por repintura, ``tick`` e o total em ms por segundo (≈ % de um núcleo × 10).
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

from PySide6.QtCore import QRect, QSize, Qt  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter  # noqa: E402

TAM = QSize(2560, 1440)
HORAS = {"noite": datetime(2026, 11, 9, 23, 0), "fim-de-tarde": datetime(2026, 11, 9, 18, 0),
         "dia": datetime(2026, 11, 9, 12, 0)}
# recortes em px do arquivo (o arquivo cai 1:1 em 2560, deslocado pela camada)
LANTERNA = (30, 488, 150, 170)
COMPUTADOR = (1036, 222, 216, 176)


def _dev(caixa: tuple[int, int, int, int]) -> QRect:
    from wired import cenario_luzes as cl

    s = TAM.width() / 1920
    r = cl.base_rect(*caixa)
    return QRect(round(r.x() * s), round(r.y() * s), caixa[2], caixa[3])


def _tela(semente: int = 7):
    from wired import cenario_luzes as cl
    from wired.main_screen import MainScreen

    sc = MainScreen()
    sc.palco.elementos = cl.criar(semente)
    return sc


def _pintar(sc, img: QImage, quando: datetime, mono: float, regioes=None) -> float:
    from nova_ui_pixel_check import snapshot_do_mockup

    snap = _pintar.snap = getattr(_pintar, "snap", None) or snapshot_do_mockup()
    t0 = time.perf_counter()
    p = QPainter(img)
    for r in (regioes if regioes is not None else [None]):
        sc.paint(p, TAM, snap, quando, mono=mono, region=r)
    p.end()
    return (time.perf_counter() - t0) * 1000


def zoom(img: QImage, area: QRect, f: int) -> QImage:
    return img.copy(area).scaled(area.width() * f, area.height() * f, Qt.AspectRatioMode.IgnoreAspectRatio,
                                 Qt.TransformationMode.FastTransformation)


def lado(imgs: list[QImage], gap: int = 6) -> QImage:
    w = sum(i.width() for i in imgs) + gap * (len(imgs) - 1)
    out = QImage(w, max(i.height() for i in imgs), QImage.Format.Format_RGB32)
    out.fill(QColor("#000000"))
    p = QPainter(out)
    x = 0
    for i in imgs:
        p.drawImage(x, 0, i)
        x += i.width() + gap
    p.end()
    return out


def _pil(img: QImage):
    from PIL import Image

    img = img.convertToFormat(QImage.Format.Format_RGB888)
    return Image.frombuffer("RGB", (img.width(), img.height()), bytes(img.constBits()), "raw", "RGB",
                            img.bytesPerLine(), 1).copy()


def simular(quando: datetime, segundos: float, semente: int = 7, gravar: dict | None = None) -> dict:
    """O laço do HUD só com as luzes: ``scene_tick`` e repintura dos retângulos devolvidos."""
    sc = _tela(semente)
    img = QImage(TAM, QImage.Format.Format_RGB32)
    _pintar(sc, img, quando, 0.0)
    sc.palco.sky = sc.sky
    for e in sc.palco.elementos:  # o 1º tick marca tudo como visto (a pintura inteira já houve)
        e.tick(0.0, sc.sky)
    # a montagem das imagens da hora (cores tiradas da arte etc.) acontece 1 vez por troca de céu
    # (a cada 5 min): medida à parte, fora da média
    t0 = time.perf_counter()
    _pintar(sc, img, quando, 0.0, [_dev((0, 230, 1300, 440))])
    montar_ms = (time.perf_counter() - t0) * 1000
    tick_ms, paint_ms, area, quadros = [], [], 0, {k: [] for k in (gravar or {})}
    agora, ultimo = 0.0, {k: 0.0 for k in (gravar or {})}
    while agora < segundos:
        t0 = time.perf_counter()
        rects, prazo = sc.scene_tick(agora, TAM)
        tick_ms.append((time.perf_counter() - t0) * 1000)
        if rects:
            paint_ms.append(_pintar(sc, img, quando, agora, rects))
            area += sum(r.width() * r.height() for r in rects)
            for k, (caixa, f) in (gravar or {}).items():
                dr = _dev(caixa)
                if any(dr.intersects(r) for r in rects):
                    if quadros[k]:
                        quadros[k][-1][1] = agora - ultimo[k]
                    quadros[k].append([zoom(img, dr, f), 0.1])
                    ultimo[k] = agora
        agora = max(agora + 0.001, prazo)
    n = len(paint_ms)
    total = sum(tick_ms) + sum(paint_ms)
    return {
        "repinturas_s": n / segundos, "px_repintura": area / max(1, n),
        "paint_med_ms": statistics.median(paint_ms) if paint_ms else 0.0,
        "paint_p95_ms": sorted(paint_ms)[int(n * 0.95)] if paint_ms else 0.0,
        "tick_med_ms": statistics.median(tick_ms), "ticks_s": len(tick_ms) / segundos,
        "ms_por_s": total / segundos, "montagem_ms": montar_ms, "quadros": quadros,
    }


def _gif(quadros: list, caminho: Path) -> None:
    if not quadros:
        return
    ims = [_pil(q) for q, _ in quadros]
    durs = [max(20, round(d * 1000)) for _, d in quadros]
    ims[0].save(caminho, save_all=True, append_images=ims[1:], duration=durs, loop=0, optimize=False)


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3):
        print(__doc__)
        return 2
    out = Path(argv[1])
    out.mkdir(parents=True, exist_ok=True)
    seg = float(argv[2]) if len(argv) == 3 else 60.0
    _app = QGuiApplication.instance() or QGuiApplication([])
    from wired import cenario_luzes as cl

    lant, comp = _dev(LANTERNA), _dev(COMPUTADOR)
    zl, zc = [], []
    for nome, quando in HORAS.items():
        sc = _tela()
        img = QImage(TAM, QImage.Format.Format_RGB32)
        _pintar(sc, img, quando, 0.0)  # define o céu
        sc.palco.sky = sc.sky
        for e in sc.palco.elementos:
            e.tick(0.0, sc.sky)
        _pintar(sc, img, quando, 0.0)
        img.save(str(out / f"tela_{nome}.png"))
        zl.append(zoom(img, lant, 4))
        zc.append(zoom(img, comp, 3))
        print(f"{nome}: modo da lanterna = {cl.modo(sc.sky)}")
    lado(zl).save(str(out / "lanterna_horas.png"))
    lado(zc).save(str(out / "computador_horas.png"))

    # a chama: 4 desenhos × 3 degraus (noite)
    sc = _tela()
    img = QImage(TAM, QImage.Format.Format_RGB32)
    _pintar(sc, img, HORAS["noite"], 0.0)
    sc.palco.sky = sc.sky
    fogo = sc.palco.elementos[0].fogo
    fogo.avancar(0.0, sc.sky)
    linhas = []
    for d in (0, 1, 2):
        fila = []
        for q in range(4):
            fogo.degrau, fogo.quadro = d, q
            _pintar(sc, img, HORAS["noite"], 0.0)
            fila.append(zoom(img, _dev((44, 520, 100, 100)), 4))
        linhas.append(lado(fila))
    pilha = QImage(linhas[0].width(), sum(i.height() + 6 for i in linhas), QImage.Format.Format_RGB32)
    pilha.fill(QColor("#000000"))
    p = QPainter(pilha)
    for i, ln in enumerate(linhas):
        p.drawImage(0, i * (ln.height() + 6), ln)
    p.end()
    pilha.save(str(out / "lanterna_quadros.png"))

    # o computador: olhos, digitando, rodando, scanline
    mon = sc.palco.elementos[3].mon
    mon.avancar(0.0)
    estados = []
    for olhos, est, dig, scan in ((None, "ocioso", 0, None), ("meio", "ocioso", 0, None),
                                  ("fechado", "ocioso", 0, None), (None, "digitando", 2, 8),
                                  (None, "rodando", 0, 20)):
        mon.olhos, mon.estado, mon.scan = olhos, est, scan
        mon.alvo, mon.digitadas = ((2, 1), dig) if est == "digitando" else ((), 0)
        mon.cursor = est != "rodando"
        sc.palco.elementos[5]._agora = scan
        _pintar(sc, img, HORAS["noite"], 0.0)
        estados.append(zoom(img, _dev((1080, 236, 132, 108)), 4))
    lado(estados[:3]).save(str(out / "computador_quadros_a.png"))
    lado(estados[3:]).save(str(out / "computador_quadros_b.png"))

    # GIFs e custo
    for nome in ("noite", "fim-de-tarde", "dia"):
        gravar = {"lanterna": (LANTERNA, 3), "computador": (COMPUTADOR, 3)} if nome != "dia" else None
        m = simular(HORAS[nome], seg, gravar=gravar)
        q = m.pop("quadros")
        if nome != "dia":
            _gif(q["lanterna"][:160], out / f"lanterna_{nome}.gif")
            if nome == "noite":
                _gif(q["computador"], out / "computador_noite.gif")
        print(f"custo {nome} ({seg:.0f} s, 2560×1440): " + ", ".join(f"{k}={v:.3f}" for k, v in m.items())
              + f"  ≈ {m['ms_por_s'] / 10:.3f} % de um núcleo")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
