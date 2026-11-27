"""T2 do santuário: os textos, as barras e os gráficos (``santuario_textos``) sobre as camadas, fora da tela.

    QT_QPA_PLATFORM=offscreen .venv/bin/python hud/tools/santuario_check.py [PASTA]

PASTA padrão: ``scratch/santuario-t2/`` (ignorada pelo git). Grava ``tela_<W>_{exemplo,extremos}.png``
(céu + ambiente + molduras + textos) em 1920×1080, 2560×1440 e 3840×2160, e ``zoom_<caixa>_<W>_<dados>``
no QHD (o recorte de cada grupo de caixas, ampliado 2×).

Confere (sai com 1 se algo falha), pelo que foi **pintado**:

- a tinta dos textos numa camada à parte: nenhum pixel pintado fora das caixas da tabela;
- o retângulo de tinta de cada texto, barra e gráfico dentro da caixa dele;
- dois itens da mesma caixa sem se encostar;
- todo caractere pintado com glifo na MAGI Pixel, e nenhuma troca (caractere sem glifo) nos dados.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "hud"))

import numpy as np  # noqa: E402
from PySide6.QtCore import QRect  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage, QPainter  # noqa: E402
from wired import santuario  # noqa: E402
from wired import santuario_layout as L  # noqa: E402
from wired import santuario_textos as T  # noqa: E402

TAMANHOS = ((1920, 1080), (2560, 1440), (3840, 2160))
ZOOM = {"topo": (0, 0, 1672, 110), "esquerda": (0, 125, 520, 480), "baixo": (480, 660, 1440, 941),
        "direita": (1340, 120, 1672, 600), "placa": (660, 160, 990, 215)}


def _imagem(w: int, h: int) -> QImage:
    img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    return img


def pintar(w: int, h: int, dados: dict, camadas: bool = True) -> tuple[QImage, list[T.Registro]]:
    """A tela ``w``×``h`` (com as camadas ou só os textos, em fundo transparente)."""
    img = _imagem(w, h)
    s = w / 1920
    p = QPainter(img)
    p.scale(s, s)
    if camadas:
        santuario.paint_fundo(p, s)
        santuario.paint_molduras(p, s)
    regs = T.desenhar(p, s, dados)
    p.end()
    return img, regs


def _alfa(img: QImage) -> np.ndarray:
    ptr = img.constBits()
    a = np.frombuffer(ptr, np.uint8, img.sizeInBytes()).reshape(img.height(), img.bytesPerLine())
    return a[:, : img.width() * 4].reshape(img.height(), img.width(), 4)[:, :, 3]


def conferir(w: int, h: int, dados: dict) -> list[str]:
    """Os erros dos textos em ``w``×``h`` com ``dados`` (lista vazia = tudo dentro)."""
    erros: list[str] = []
    img, regs = pintar(w, h, dados, camadas=False)
    trocas = list(T.trocas)
    caixas = {}
    for n, c in L.CAIXAS.items():
        x0, y0, x1, y1 = L.caixa_tela(c, w, h)
        caixas[n] = QRect(x0, y0, x1 - x0, y1 - y0)
    fora = _alfa(img) > 0
    for r in caixas.values():
        fora[r.top():r.bottom() + 1, r.left():r.right() + 1] = False
    if fora.any():
        ys, xs = np.nonzero(fora)
        erros.append(f"{w}×{h}: {len(xs)} px de tinta fora das caixas, ex. ({xs[0]}, {ys[0]})")
    for rg in regs:
        if not caixas[rg.caixa].contains(rg.rect):
            erros.append(f"{w}×{h}: {rg.tipo} {rg.texto!r} fora de {rg.caixa}: {rg.rect.getCoords()} "
                         f"não cabe em {caixas[rg.caixa].getCoords()}")
        falta = T.sem_glifo(rg.texto)
        if falta:
            erros.append(f"{w}×{h}: sem glifo na MAGI Pixel: {falta!r} em {rg.texto!r}")
    for i, a in enumerate(regs):
        for b in regs[i + 1:]:
            if a.caixa == b.caixa and a.rect.intersects(b.rect) and "grafico" not in (a.tipo, b.tipo):
                erros.append(f"{w}×{h}: {a.texto or a.tipo!r} encosta em {b.texto or b.tipo!r} ({a.caixa})")
    if trocas:
        erros.append(f"{w}×{h}: caracteres sem glifo trocados: {''.join(sorted(set(trocas)))!r}")
    return erros


def main(argv: list[str]) -> int:
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])  # noqa: F841
    pasta = Path(argv[1]) if len(argv) > 1 else RAIZ / "scratch" / "santuario-t2"
    pasta.mkdir(parents=True, exist_ok=True)
    erros: list[str] = []
    for nome, dados in (("exemplo", T.dados_exemplo()), ("extremos", T.dados_extremos())):
        for w, h in TAMANHOS:
            erros += [f"[{nome}] {e}" for e in conferir(w, h, dados)]
            img, _ = pintar(w, h, dados)
            img.save(str(pasta / f"tela_{w}_{nome}.png"))
            if w == 2560:
                for z, (x0, y0, x1, y1) in ZOOM.items():
                    r = QRect(round(L.tela_x(x0, w)), round(L.tela_y(y0, h)),
                              round(L.tela_x(x1 - x0, w)), round(L.tela_y(y1 - y0, h)))
                    zoom = img.copy(r).scaled(r.width() * 2, r.height() * 2)
                    zoom.save(str(pasta / f"zoom_{z}_{w}_{nome}.png"))
    for e in erros:
        print(e)
    print(f"{len(erros)} erro(s); prévias em {pasta}")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
