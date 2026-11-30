"""Placeholder da Pokébola (acessório ``pokemon``) enquanto a arte aprovada não existe.

    .venv/bin/python hud/tools/pokebola_placeholder.py            # grava se ainda não houver
    .venv/bin/python hud/tools/pokebola_placeholder.py --forcar   # regrava por cima
    .venv/bin/python hud/tools/pokebola_placeholder.py --saida /tmp/x.png

Pixel art 12×12 desenhada aqui (círculo vermelho/branco, faixa preta e botão), na grade do sprite da
Condessa. Grava **fora do repo**, em ``<$MAGI_ACESSORIOS_DIR>/pokemon/pokebola.png`` (padrão
``~/.local/share/magi/acessorios/pokemon/``), onde ``wired.visual_pokebola`` procura. A arte aprovada,
quando vier, substitui este arquivo (sem ``--forcar`` a ferramenta não a sobrescreve). A v2 (de frente,
16/18/20/22 px, 2026-11-30) já está lá; ``--previa`` sozinho só gera a prévia com ela.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage  # noqa: E402
from wired import visual_pokebola  # noqa: E402

DESENHO = (
    "....KKKK....",
    "..KKRRRRKK..",
    ".KRHRRRRRrK.",
    ".KHRRRRRRrK.",
    "KRRRKKKKRRrK",
    "KKKKKWWKKKKK",
    "KKKKKWWKKKKK",
    "KWWWKKKKWWsK",
    ".KWWWWWWWsK.",
    ".KWWWWWWssK.",
    "..KKWWWsKK..",
    "....KKKK....",
)
CORES = {
    "K": "#1b1b22",   # contorno e faixa
    "R": "#e3350d",   # vermelho
    "r": "#a8200a",   # sombra do vermelho
    "H": "#ff9a7a",   # brilho
    "W": "#f4f4f0",   # branco
    "s": "#b8b8c4",   # sombra do branco
}


def imagem() -> QImage:
    lado = len(DESENHO)
    im = QImage(lado, lado, QImage.Format.Format_RGBA8888)
    im.fill(0)
    for y, linha in enumerate(DESENHO):
        assert len(linha) == lado, (y, linha)
        for x, c in enumerate(linha):
            if c != ".":
                im.setPixelColor(x, y, QColor(CORES[c]))
    return im


RAIZ = Path(__file__).resolve().parents[2]
CONDESSA = RAIZ / "hud" / "images" / "condessa"
PREVIA = RAIZ / "scratch" / "condessa-acessorios" / "pokemon"
# (folha, tag, quadro na tag, espelhado): idle, 3/4, andar (os dois lados: o ator espelha antes do
# visual), acenar, sentada, levantar, acordar (a maior caixa), escada, virar-costas, costas, comer
QUADROS = (
    ("condessa-sheet", "idle", 7, False), ("condessa-sheet", "idle-virada", 7, False),
    ("condessa-sheet", "andar", 2, False), ("condessa-sheet", "andar", 2, True),
    ("condessa-sheet", "acenar", 10, False), ("fogueira/fogueira-sheet", "sentada", 0, False),
    ("fogueira/fogueira-sheet", "levantar", 3, False), ("fogueira/fogueira-sheet", "acordar", 3, False),
    ("escada/escada-sheet", "chegar-topo", 4, False), ("escada/escada-sheet", "chegar-topo", 10, False),
    ("costas2/costas2-sheet", "virar-costas", 3, False), ("costas2/costas2-sheet", "costas", 0, False),
    ("comer/comer-sheet", "comer-onigiri", 0, False),
)


def quadro(folha: str, tag: str, i: int, espelho: bool = False) -> QImage:
    import json
    d = json.loads((CONDESSA / f"{folha}.json").read_text())
    fr = d["frames"] if isinstance(d["frames"], list) else list(d["frames"].values())
    t = next(t for t in d["meta"]["frameTags"] if t["name"] == tag)
    f = fr[t["from"] + i]["frame"]
    im = QImage(str(CONDESSA / f"{folha}.png")).copy(f["x"], f["y"], f["w"], f["h"])
    return im.flipped(Qt.Orientation.Horizontal) if espelho else im


def previa(sprite: Path, zoom: int = 3) -> Path:
    """Antes (em cima) e o visual ``pokemon`` inteiro (casaco azul + Pokébola, embaixo) de cada quadro de
    ``QUADROS``, ampliado, fundo claro."""
    from PySide6.QtGui import QPainter
    from wired import visual_recolor
    fn = visual_recolor.compor(visual_recolor.criar("pokemon"), visual_pokebola.criar(sprite))
    pares = [(q, fn(q)) for q in (quadro(*k) for k in QUADROS)]
    cw = max(q.width() for q, _ in pares) * zoom
    ch = max(q.height() for q, _ in pares) * zoom
    out = QImage(cw * len(pares), ch * 2, QImage.Format.Format_RGBA8888)
    out.fill(QColor("#e9e4da"))
    p = QPainter(out)
    for i, (antes, depois) in enumerate(pares):
        for j, im in enumerate((antes, depois)):
            big = im.scaled(im.width() * zoom, im.height() * zoom, Qt.AspectRatioMode.IgnoreAspectRatio,
                            Qt.TransformationMode.FastTransformation)
            p.drawImage(i * cw, j * ch, big)
    p.end()
    PREVIA.mkdir(parents=True, exist_ok=True)
    saida = PREVIA / "previa.png"
    out.save(str(saida))
    return saida


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--saida", type=Path, default=None, help="padrão: o caminho do visual_pokebola")
    ap.add_argument("--forcar", action="store_true", help="regrava mesmo se já houver um sprite")
    ap.add_argument("--previa", action="store_true",
                    help="também grava scratch/condessa-acessorios/pokemon/previa.png (antes/depois)")
    a = ap.parse_args(argv)
    if a.previa:
        from PySide6.QtGui import QGuiApplication
        _app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841
    saida = a.saida or visual_pokebola.caminho()
    if saida.exists() and not a.forcar:
        print(f"já existe: {saida} (use --forcar para regravar)")
    else:
        saida.parent.mkdir(parents=True, exist_ok=True)
        if not imagem().save(str(saida)):
            print(f"falhou ao gravar {saida}", file=sys.stderr)
            return 1
        print(saida)
    if a.previa:
        print(previa(saida))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
