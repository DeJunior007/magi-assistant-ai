"""Confere as pétalas e os vagalumes do palco (``wired/cenario_particulas.py``).

Uso (fora da tela, sem mexer no HUD que está rodando):

    .venv/bin/python hud/tools/cenario_particulas_check.py PASTA_DE_SAIDA [SEGUNDOS] [--com-outros]

Sem ``--com-outros`` os outros módulos do cenário (céu, vento, luzes) ficam desligados: mede só as
partículas (com eles, o custo de repintar o que fica embaixo delas entra junto).

Simula o laço do HUD (o ``face_tick`` do gamerhud: ``scene_tick`` → ``paint(region=...)`` só nos
retângulos devolvidos) no ``MainScreen`` 2560×1440 com a Condessa parada no idle e grava:

- ``noite.gif`` / ``dia.gif``: o palco (recorte do miolo, 1:1) a 10 quadros/s;
- ``noite_zoom.gif`` / ``dia_zoom.gif``: a copa da cerejeira até a ponte, ampliada 3× (vizinho mais
  próximo: dá para ver se algum pixel borrou);
- ``noite_<s>s.png`` / ``dia_<s>s.png``: o painel inteiro num quadro;
- ``desenhos.png``: os 4 desenhos de pétala (grande e pequena, nos 4 tons) e os 3 degraus do
  vagalume, 12× (1 célula = 48 px).

E confere/mede:

- **rastro**: depois de N s de repinturas parciais, a tela tem de sair igual a uma pintura inteira
  do mesmo instante (um retângulo sujo faltando deixaria rastro);
- **grade**: toda célula pintada cai na grade da arte (4 px da base) com bordas no pixel do
  dispositivo e uma cor só (nada borrado);
- **custo**: mediana/p95 de ``paint`` por quadro, repinturas/s, área repintada, quantas vezes a
  Condessa, o balão e os cards foram redesenhados por causa das partículas, e a fração de CPU
  (tempo de ``tick`` + ``paint`` / tempo simulado), com e sem as partículas.
"""

from __future__ import annotations

import os
import random
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtCore import QRect, QSize, Qt  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QRegion  # noqa: E402

SIZE = QSize(2560, 1440)
HORAS = {"noite": datetime(2026, 11, 9, 23, 0, 0), "dia": datetime(2026, 11, 9, 13, 0, 0)}
RECORTE = QRect(712, 160, 1360, 880)  # miolo do palco (dispositivo): copa, balão, Condessa, ponte
ZOOM = QRect(730, 160, 470, 700)  # da copa até o balcão da lanterna e a ponte, 3×


def _tela(hora: datetime, particulas: bool = True, seed: int = 7, ator: bool = True):
    from wired import cenario_particulas as cp
    from wired import condessa_ator
    from wired.main_screen import MainScreen

    sc = MainScreen()
    outros = [e for e in sc.palco.elementos if not isinstance(e, cp.Vaga)]
    sc.palco.elementos = outros + (cp.criar(random.Random(seed)) if particulas else [])
    if ator:
        sc.palco.ator = condessa_ator.CondessaAtor(diretor=False, relogio=lambda: 0.0)
    sc.set_time(hora)
    return sc


class Contador:
    """Conta os redesenhos dos grupos da tela e do sprite (o custo do que fica embaixo)."""

    def __init__(self, sc) -> None:
        self.grupos: dict[str, int] = {}
        self.ator = 0
        orig = sc.draw_group

        def draw_group(name, *a, **kw):
            self.grupos[name] = self.grupos.get(name, 0) + 1
            return orig(name, *a, **kw)

        sc.draw_group = draw_group
        if sc.palco.ator is not None:
            a = sc.palco.ator
            pa = a.paint

            def paint(p, mono):
                self.ator += 1
                return pa(p, mono)

            a.paint = paint


def simular(sc, snap, hora, segundos: float, t0: float = 1000.0, quadros: list | None = None,
            img: QImage | None = None) -> dict:
    """O laço do HUD: tick no prazo, repinta só os retângulos sujos. ``quadros``: recebe uma cópia
    da tela a cada passo de 0,1 s (para o GIF)."""
    img = img or QImage(SIZE, QImage.Format.Format_RGB32)
    p = QPainter(img)
    sc.paint(p, SIZE, snap, hora, mono=t0)
    p.end()
    cont = Contador(sc)
    tick_ms, paint_ms, area, reps, nret = [], [], 0, 0, 0
    agora, prox_quadro = t0, t0
    while agora < t0 + segundos:
        a = time.perf_counter()
        rects, prazo = sc.scene_tick(agora, SIZE)
        tick_ms.append((time.perf_counter() - a) * 1000)
        if rects:
            a = time.perf_counter()
            reg = QRegion()  # como o widget: os ``update(r)`` viram um QRegion, pintado por retângulo
            for r in rects:
                reg += r
            p = QPainter(img)
            for r in reg:
                sc.paint(p, SIZE, snap, hora, mono=agora, region=r)
                area += r.width() * r.height()
                nret += 1
            p.end()
            paint_ms.append((time.perf_counter() - a) * 1000)
            reps += 1
        if quadros is not None and agora >= prox_quadro - 1e-9:
            quadros.append(img.copy())
            prox_quadro += 0.1
        agora = max(agora + 0.001, min(prazo, prox_quadro) if quadros is not None else prazo)
    tot = sum(tick_ms) + sum(paint_ms)
    return {
        "repinturas_s": reps / segundos,
        "paint_med_ms": statistics.median(paint_ms) if paint_ms else 0.0,
        "paint_p95_ms": sorted(paint_ms)[int(len(paint_ms) * 0.95)] if paint_ms else 0.0,
        "ticks_s": len(tick_ms) / segundos,
        "tick_med_ms": statistics.median(tick_ms),
        "rets_s": nret / segundos,
        "px_por_repintura": area / max(1, reps),
        "px_por_s": area / segundos,
        "cpu_pct": tot / (segundos * 1000) * 100,
        "ator_paint_s": cont.ator / segundos,
        "grupos": dict(sorted(cont.grupos.items())),
        "img": img,
    }


def conferir_rastro(sc, snap, hora, img: QImage, mono: float) -> int:
    """Pixels diferentes entre a tela feita aos pedaços e uma pintura inteira do mesmo instante."""
    cheia = QImage(SIZE, QImage.Format.Format_RGB32)
    p = QPainter(cheia)
    sc.paint(p, SIZE, snap, hora, mono=mono)
    p.end()
    import numpy as np

    def arr(im):
        b = im.constBits()
        return np.frombuffer(b, np.uint8, im.sizeInBytes()).reshape(im.height(), im.bytesPerLine())

    a, b = arr(img), arr(cheia)
    return int((a != b).reshape(SIZE.height(), SIZE.width(), 4)[..., :3].any(axis=2).sum())


def conferir_grade(sis, img: QImage, s: float) -> tuple[int, int]:
    """(células conferidas, pixels errados): cada célula opaca (pétala inteira, núcleo do vagalume)
    tem de sair na tela como um bloco de 5 ou 6 px (monitor 2) na grade da arte, todo na cor dela."""
    from wired import cenario_particulas as cp

    n = ruins = 0
    for k, vs in sis.vistos.items():
        if not vs.cels:
            continue
        for gx, gy, ch in vs.cels:
            if k[0] == "p":
                if vs.chave[5] != 3:
                    continue
                c = cp.cor_petala(ch, vs.chave[6], 3)
            elif ch == "N":
                c = cp.cor_vagalume(ch, vs.chave[2])
            else:
                continue
            x0, x1 = round(gx * cp.CEL * s), round((gx + 1) * cp.CEL * s)
            y0, y1 = round(gy * cp.CEL * s), round((gy + 1) * cp.CEL * s)
            n += 1
            if s == 4 / 3 and (x1 - x0 not in (5, 6) or y1 - y0 not in (5, 6)):
                ruins += 1
            for y in range(y0, y1):
                for x in range(x0, x1):
                    if (img.pixel(x, y) & 0xFFFFFF) != (c.rgb() & 0xFFFFFF):
                        ruins += 1
    return n, ruins


def desenhos(out: Path) -> None:
    """Os desenhos ampliados 12×: por linha um tom (dia … noite), pétala grande e pequena nos 4
    desenhos; embaixo o vagalume nos 3 degraus, sobre o roxo do céu (o halo soma luz)."""
    from wired import cenario_particulas as cp

    z = 12
    img = QImage(48 * z, 28 * z, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(QColor("#2a2150"))
    p = QPainter(img)
    for t in range(4):
        for j, peq in enumerate((False, True)):
            for d in range(4):
                ox, oy = (d + 4 * j) * 6 + 3, t * 5 + 3
                for dx, dy, ch in cp._FORMAS[(peq, d, False)]:
                    p.fillRect((ox + dx) * z, (oy + dy) * z, z, z, cp.cor_petala(ch, t, 3))
    for n in (1, 2, 3):
        ox, oy = 6 + (n - 1) * 8, 24
        for dx, dy, ch in cp._FORMA_VAGALUME:
            c = cp.cor_vagalume(ch, n)
            if c is None:
                continue
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver if ch == "N"
                                 else QPainter.CompositionMode.CompositionMode_Plus)
            p.fillRect((ox + dx) * z, (oy + dy) * z, z, z, c)
    p.end()
    img.save(str(out / "desenhos.png"))


def gif(quadros: list[QImage], area: QRect, f: int, caminho: Path) -> None:
    from PIL import Image

    fr = []
    for q in quadros:
        c = q.copy(area)
        if f != 1:
            c = c.scaled(area.width() * f, area.height() * f, Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.FastTransformation)
        c = c.convertToFormat(QImage.Format.Format_RGB888)
        im = Image.frombuffer("RGB", (c.width(), c.height()), bytes(c.constBits()), "raw", "RGB",
                              c.bytesPerLine(), 1).copy()
        fr.append(im.quantize(colors=255, method=Image.Quantize.MEDIANCUT))
    fr[0].save(str(caminho), save_all=True, append_images=fr[1:], duration=100, loop=0, optimize=False)


def main(argv: list[str]) -> int:
    outros = "--com-outros" in argv
    argv = [a for a in argv if a != "--com-outros"]
    if len(argv) not in (2, 3):
        print(__doc__)
        return 2
    if not outros:
        from wired import palco

        for nome in palco.CENARIO:
            if nome != "cenario_particulas":
                palco._MODS[nome] = None
    out = Path(argv[1])
    out.mkdir(parents=True, exist_ok=True)
    seg = float(argv[2]) if len(argv) == 3 else 60.0
    _app = QGuiApplication.instance() or QGuiApplication([])
    from nova_ui_pixel_check import snapshot_do_mockup
    from wired import cenario_particulas as cp

    snap = snapshot_do_mockup()
    desenhos(out)
    s = SIZE.width() / 1920
    for nome, hora in HORAS.items():
        # GIF: 12 s de quadros (com uma rajada forçada no meio)
        sc = _tela(hora)
        sis = next(e for e in sc.palco.elementos if isinstance(e, cp.Vaga)).sis
        quadros: list[QImage] = []
        sc.scene_tick(1000.0, SIZE)
        sis.prox_rajada = sis.t + 4.0
        m = simular(sc, snap, hora, 12.0, quadros=quadros)
        gif(quadros, RECORTE, 1, out / f"{nome}.gif")
        gif(quadros, ZOOM, 3, out / f"{nome}_zoom.gif")
        quadros[60].save(str(out / f"{nome}_6s.png"))
        ruins = conferir_rastro(sc, snap, hora, m["img"], 1012.0)
        vivas = sum(1 for vs in sis.vistos.values() if vs.cels and vs.chave and len(vs.chave) == 7)
        vag = sum(1 for k, vs in sis.vistos.items() if k[0] == "v" and vs.cels)
        print(f"{nome}: pétalas visíveis={vivas} vagalumes acesos={vag} rastro (px diferentes)={ruins} "
              f"grade (células, px errados)={conferir_grade(sis, m['img'], s)}")
    def linha(rot, m):
        m.pop("img")
        print(f"  {rot:30s} " + ", ".join(
            f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}" for k, v in m.items()))

    for cache in (False,):  # Folha.tamanho já é memorizado em sprites.py (cached_property)
        if cache:  # o que muda se o ator memorizar ``Folha.tamanho`` (hoje recalculado a cada rects())
            from wired import sprites

            orig = sprites.Folha.tamanho.fget
            memo: dict[int, tuple[int, int]] = {}

            def tamanho(self, memo=memo, orig=orig):
                if id(self) not in memo:
                    memo[id(self)] = orig(self)
                return memo[id(self)]

            sprites.Folha.tamanho = property(tamanho)
            print("\ncusto com Folha.tamanho em cache (hipótese, sprites.py não foi mexido):")
        else:
            print(f"\ncusto ({seg:.0f} s simulados, 2560×1440, Condessa no idle):")
        for nome, hora in HORAS.items():
            for part in (False, True):
                linha(f"{nome} {'com partículas' if part else 'só a Condessa'}",
                      simular(_tela(hora, particulas=part), snap, hora, seg))
        if cache:
            sprites.Folha.tamanho = property(orig)
    print("\nsó as partículas (sem a Condessa):")
    for nome, hora in HORAS.items():
        linha(nome, simular(_tela(hora, ator=False), snap, hora, seg))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
