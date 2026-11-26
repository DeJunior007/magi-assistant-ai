"""Confere o vento do palco (``wired/cenario_vento.py``): estandarte e plantas.

Uso (fora da tela, sem mexer no HUD que está rodando):

    .venv/bin/python hud/tools/cenario_vento_check.py PASTA_DE_SAIDA [SEGUNDOS]

Renderiza o ``MainScreen`` em 2560×1440 (o monitor 2) só com os elementos do vento no palco e:

- simula ``SEGUNDOS`` (padrão 120) do laço do HUD (``scene_tick`` → ``paint(region=...)``, como o
  ``face_tick`` do gamerhud), com uma rajada logo no começo, e imprime: repinturas/s, área por
  repintura, mediana/p95 de ``paint`` e de ``tick``, tempo de CPU estimado (% de um núcleo),
  menor tempo parado de cada peça num nível (não pode tremer) e o maior salto entre peças vizinhas;
- grava ``<objeto>.gif`` (recorte ampliado 4×, vizinho mais próximo, 12 s com a rajada) e
  ``<objeto>_explodida.png`` (e ``_dia``, com a gradação do dia): repouso | plate (o que fica atrás) |
  cada peça sozinha | todas a 1 célula | a ponta a 2 células;
- (``VENTO_SEM_CEU=1``: sem a gradação da hora do dia do ``cenario_ceu``)
- confere em todos os níveis possíveis: em repouso nada é desenhado e a tela é idêntica à sem o
  vento; nenhum pixel da peça fica para trás onde ela saiu (buraco/borda dupla); o que não é peça
  nem plate não muda.
"""

from __future__ import annotations

import itertools
import os
import random
import statistics
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from PySide6.QtCore import QRect, QSize  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage, QPainter  # noqa: E402

SIZE = QSize(2560, 1440)
ZOOM = 4


def _np(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format.Format_RGB32)
    w, h, bpl = img.width(), img.height(), img.bytesPerLine()
    a = np.frombuffer(img.constBits(), np.uint8, count=bpl * h).reshape(h, bpl)
    return a[:, :w * 4].reshape(h, w, 4)[..., [2, 1, 0]].copy()


def _tela(els):
    from nova_ui_pixel_check import NOW, snapshot_do_mockup
    from wired.main_screen import MainScreen

    sc = MainScreen()
    sc.palco.elementos = list(els)
    snap = snapshot_do_mockup()
    img = QImage(SIZE, QImage.Format.Format_RGB32)
    p = QPainter(img)
    sc.paint(p, SIZE, snap, NOW, mono=0.0)
    p.end()
    return sc, snap, img, NOW


def _elementos(seed: int = 5, rajada_em: float = 3.0):
    from wired import cenario_vento as cv

    vento = cv.Vento(random.Random(seed), primeira=(rajada_em, rajada_em))
    return [cv.Balanco(o, vento) for o in cv.OBJETOS]


def simular(segundos: float, saida: Path | None) -> dict:
    """O laço do HUD; grava os quadros recortados de cada objeto nos primeiros 12 s."""
    els = _elementos()
    sc, snap, img, now = _tela(els)
    s = SIZE.width() / 1920
    caixas = {}
    for e in els:
        r = e.rects()[0]
        caixas[e.obj.nome] = QRect(int(r.left() * s) - 10, int(r.top() * s) - 10, int(r.width() * s) + 20,
                                   int(r.height() * s) + 20)
    quadros: dict[str, list] = {e.obj.nome: [] for e in els}
    tick_ms, paint_ms, area, reps = [], [], 0, 0
    parado: dict[tuple, float] = {}
    ultimo: dict[tuple, tuple[float, int]] = {}
    salto = 0
    t = 0.0
    while t < segundos:
        t0 = time.perf_counter()
        rects, prazo = sc.scene_tick(t, SIZE)
        tick_ms.append((time.perf_counter() - t0) * 1000)
        if rects:
            t0 = time.perf_counter()
            p = QPainter(img)
            for r in rects:
                sc.paint(p, SIZE, snap, now, mono=t, region=r)
                area += r.width() * r.height()
            p.end()
            paint_ms.append((time.perf_counter() - t0) * 1000)
            reps += 1
            if t <= 12.0 and saida is not None:
                for e in els:
                    quadros[e.obj.nome].append((t, img.copy(caixas[e.obj.nome])))
        for e in els:
            ant = 0
            for pc, n in zip(e.obj.pecas, e.niveis, strict=True):
                k = (e.obj.nome, pc.nome)
                salto = max(salto, abs(n - ant))
                ant = n
                if k in ultimo and ultimo[k][1] != n and t > 1.0:  # (a partida não conta)
                    dur = t - ultimo[k][0]
                    parado[k] = min(parado.get(k, 99.0), dur)
                if k not in ultimo or ultimo[k][1] != n:
                    ultimo[k] = (t, n)
        t = max(t + 0.001, prazo)
    if saida is not None:
        for nome, qs in quadros.items():
            gif(qs, saida / f"{nome}.gif")
    total_ms = sum(tick_ms) + sum(paint_ms)
    return {
        "segundos": segundos, "repinturas": reps, "por_s": reps / segundos, "ticks": len(tick_ms),
        "px_por_repintura": area / max(1, reps),
        "paint_med_ms": statistics.median(paint_ms) if paint_ms else 0.0,
        "paint_p95_ms": sorted(paint_ms)[int(len(paint_ms) * 0.95)] if paint_ms else 0.0,
        "tick_med_ms": statistics.median(tick_ms), "tick_p95_ms": sorted(tick_ms)[int(len(tick_ms) * 0.95)],
        "cpu_pct": total_ms / (segundos * 1000) * 100,
        "menor_parado_s": min(parado.values()) if parado else None,
        "maior_salto_vizinhas": salto,
    }


def gif(quadros: list, destino: Path) -> None:
    """Quadros (t, QImage) → GIF ampliado (vizinho mais próximo), cada um com a sua duração."""
    if not quadros:
        return
    ims, durs = [], []
    for i, (t, q) in enumerate(quadros):
        a = _np(q)
        im = Image.fromarray(a).resize((a.shape[1] * ZOOM, a.shape[0] * ZOOM), Image.NEAREST)
        fim = quadros[i + 1][0] if i + 1 < len(quadros) else 12.0
        ims.append(im)
        durs.append(max(20, round((fim - t) * 1000)))
    ims[0].save(destino, save_all=True, append_images=ims[1:], duration=durs, loop=0, optimize=False)


def conferir() -> list[str]:
    """Todas as combinações de níveis: nada sobra da peça onde ela saiu; o resto não muda."""
    from wired import cenario_vento as cv

    erros = []
    s = SIZE.width() / 1920
    # repouso: tela com o vento parado == tela sem o vento
    els = _elementos()
    _, _, com, _ = _tela(els)
    _, _, sem, _ = _tela([])
    if not np.array_equal(_np(com), _np(sem)):
        erros.append("repouso: a tela com o vento parado difere da sem o vento")
    from wired import sky as ceu

    for o, hora in itertools.product(cv.OBJETOS, (None, ceu.NIGHT, ceu.DAY, ceu.DUSK)):
        r = cv.render(o, s, hora)
        solto = np.any(r.repouso != r.plate, axis=-1) & (r.rotulos == 0)
        if solto.any():
            erros.append(f"{o.nome}: {int(solto.sum())} px diferem do plate sem ser peça (ficariam soltos)")
        maxs = [pc.maximo for pc in o.pecas]
        ordem = [cv.dados(o.nome).nomes.index(pc.nome) for pc in o.pecas]
        for niv in itertools.product(*[range(m + 1) for m in maxs]):
            if any(abs(a - b) > 1 for a, b in zip((0,) + niv, niv, strict=False)):
                continue  # a cadeia não deixa
            js = [0] * len(niv)
            for i, n in zip(ordem, niv, strict=True):
                js[i] = n
            q = r.quadro(tuple(js))
            final = np.where((q[..., 3] > 0)[..., None], q, r.repouso)
            # cada pixel de peça: ou está coberto pela peça deslocada, ou é plate
            coberto = np.zeros(r.rotulos.shape, bool)
            for i, n in enumerate(js, start=1):
                ys, xs = np.nonzero(r.rotulos == i)
                coberto[ys, np.clip(xs + n * r.passo, 0, coberto.shape[1] - 1)] = True
            vazio = (r.rotulos > 0) & ~coberto
            if not np.array_equal(final[vazio], r.base[vazio]):
                erros.append(f"{o.nome} {js}: sobrou peça onde ela saiu")
            fora = (r.rotulos == 0) & ~coberto
            if not np.array_equal(final[fora], r.repouso[fora]):
                erros.append(f"{o.nome} {js}: mudou fora da peça")
    return erros


def explodida(destino: Path, hora=None, sufixo: str = "") -> None:
    from wired import cenario_vento as cv

    s = SIZE.width() / 1920
    for o in cv.OBJETOS:
        r = cv.render(o, s, hora)
        d = cv.dados(o.nome)
        h, w = r.rotulos.shape

        def rgb(a):
            return a[..., [2, 1, 0]]

        xadrez = ((np.indices((h, w)).sum(0) // 4) % 2)[..., None] * 40 + 30
        paineis = [rgb(r.repouso), rgb(r.base)]
        for i in range(1, len(d.nomes) + 1):
            m = (r.rotulos == i)[..., None]
            paineis.append(np.where(m, rgb(r.repouso), xadrez).astype(np.uint8))
        ordem = [d.nomes.index(pc.nome) for pc in o.pecas]
        for fator in (1, 2):
            js = [0] * len(o.pecas)
            ant = 0
            for i, pc in zip(ordem, o.pecas, strict=True):
                ant = min(pc.maximo, ant + 1, fator)
                js[i] = ant
            q = r.quadro(tuple(js))
            paineis.append(rgb(np.where((q[..., 3] > 0)[..., None], q, r.repouso)))
        por_linha = 4
        pw, ph = w * ZOOM + 12, h * ZOOM + 12
        linhas = (len(paineis) + por_linha - 1) // por_linha
        out = Image.new("RGB", (por_linha * pw, linhas * ph), (12, 12, 12))
        for i, pn in enumerate(paineis):
            im = Image.fromarray(np.ascontiguousarray(pn)).resize((w * ZOOM, h * ZOOM), Image.NEAREST)
            out.paste(im, ((i % por_linha) * pw, (i // por_linha) * ph))
        out.save(destino / f"{o.nome}_explodida{sufixo}.png")


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3):
        print(__doc__)
        return 2
    saida = Path(argv[1])
    saida.mkdir(parents=True, exist_ok=True)
    segundos = float(argv[2]) if len(argv) == 3 else 120.0
    _app = QGuiApplication.instance() or QGuiApplication([])
    if os.environ.get("VENTO_SEM_CEU"):  # sem a hora do dia (cenario_ceu): as camadas como estão
        from wired import palco
        palco._MODS["cenario_ceu"] = None
    erros = conferir()
    print("conferência:", "ok" if not erros else "\n  ".join([""] + erros))
    from wired import sky as ceu

    explodida(saida)
    explodida(saida, ceu.DAY, "_dia")
    _, _, img, _ = _tela(_elementos())
    img.save(str(saida / "tela_2560x1440.png"))
    m = simular(segundos, saida)
    print("custo (2560×1440): " + ", ".join(
        f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}" for k, v in m.items()))
    return 1 if erros else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
