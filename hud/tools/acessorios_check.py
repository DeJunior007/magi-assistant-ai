"""Prévia da camada de acessório (C1 de specs/condessa-acessorios): a Condessa com um acessório em
quadros escolhidos, lado a lado, ampliada (vizinho mais próximo).

    .venv/bin/python hud/tools/acessorios_check.py                       # peça sintética
    .venv/bin/python hud/tools/acessorios_check.py --jogo rdr2           # a arte de $MAGI_ACESSORIOS_DIR
    .venv/bin/python hud/tools/acessorios_check.py --tags idle:3 andar~:2 --zoom 3

Sem ``--jogo``: um acessório **sintético** (chapéu = retângulo por vista, com uma aba ``atras`` e um
lenço no pescoço) gravado numa pasta temporária: nada de arte de jogo no repo. Grava
``scratch/condessa-acessorios/<tarefa>/prévia.png`` (fora do commit). A magia (``--magia``) e a hora
entram com a M1.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QRect, Qt  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
TAGS = ("idle:3", "andar:2", "andar~:2", "fogueira:sentada:0", "costas2:costas:0",
        "comer:comer-onigiri:0", "fogueira:dormindo-deitada:0", "escada:subir-escada-ciclo:0")
VISTAS = ("frente", "virada", "costas", "sentada", "deitada")
COR = {"frente": "#d03cff", "virada": "#2fd0ff", "costas": "#ffd23a", "sentada": "#3cff7a",
       "deitada": "#ff8a3c"}


def sintetico(base: Path, id_: str = "sintetico") -> Path:
    """Chapéu (copa + aba; de costas a aba vai ``atras``) + lenço no pescoço, um por vista."""
    pasta = base / id_
    pasta.mkdir(parents=True, exist_ok=True)
    vistas, pescoco = {}, {}
    for v in VISTAS:
        im = QImage(36, 16, QImage.Format.Format_ARGB32)
        im.fill(0)
        p = QPainter(im)
        p.fillRect(8, 0, 20, 12, QColor(COR[v]))
        p.fillRect(0, 12, 36, 4, QColor(COR[v]).darker(140))
        p.fillRect(8, 9, 20, 2, QColor("#ffffff"))
        p.end()
        im.save(str(pasta / f"{v}.png"))
        vistas[v] = {"pivo": [18, 16], "z": "atras" if v == "costas" else "frente"}
        lenco = QImage(16, 6, QImage.Format.Format_ARGB32)
        lenco.fill(QColor("#c0392b"))
        lenco.save(str(pasta / f"pescoco-{v}.png"))
        pescoco[v] = {"pivo": [8, 3], "z": "frente"}
    (pasta / "acessorio.json").write_text(json.dumps({"id": id_, "ponto": "cabeca", "vistas": vistas,
                                                      "pescoco": pescoco}))
    return base


def _tag_pos(s: str) -> tuple[str, int]:
    tag, _, pos = s.rpartition(":")
    return (tag, int(pos)) if tag and pos.isdigit() else (s, 0)


def main(argv: list[str] | None = None) -> Path:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--jogo", help="id do acessório (padrão: sintético)")
    ap.add_argument("--tags", nargs="+", default=list(TAGS), help="tag[:pos] de cada quadro")
    ap.add_argument("--zoom", type=int, default=2)
    ap.add_argument("--tarefa", default="c1")
    ap.add_argument("--saida", type=Path)
    a = ap.parse_args(argv)
    _app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841

    from wired import acessorio_camada as ac
    from wired import condessa_ator as ca

    tmp = None
    if a.jogo:
        id_, desenhos = a.jogo, ac.Desenhos()
    else:
        tmp = tempfile.TemporaryDirectory()
        id_, desenhos = "sintetico", ac.Desenhos([sintetico(Path(tmp.name))])
    at = ca.CondessaAtor(diretor=False, relogio=lambda: 0.0, desenhos=desenhos)
    at.definir_acessorio(id_)
    quadros = []
    for s in a.tags:
        tag, pos = _tag_pos(s)
        if not at.player.tocar(tag, 0.0, pos=pos):
            print(f"sem a tag {tag}", file=sys.stderr)
            continue
        q = at.folha.quadros[at.player.indice]
        an = at.camada_acessorio.ancoras.do_indice(at.player.indice) if at.camada_acessorio else None
        img = QImage(q.w + 40, q.h + 40, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(QColor("#2a2633"))
        p = QPainter(img)
        d = at.rect_dispositivo(1.0)
        p.translate(20 - d.x(), 20 - d.y())
        at.paint(p, 0.0)
        p.resetTransform()
        p.setPen(QColor("#ffffff"))
        esc = f" ×{an.escala:.2f}" if an and an.escala != 1 else ""
        p.drawText(QRect(2, 2, img.width() - 4, 16), Qt.AlignmentFlag.AlignLeft,
                   f"{tag}:{pos} {an.vista if an else 'null'}{esc}")
        p.end()
        quadros.append(img)
    z = a.zoom
    w = sum(i.width() for i in quadros) * z
    h = max(i.height() for i in quadros) * z
    folha = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    folha.fill(QColor("#1b1822"))
    p = QPainter(folha)
    x = 0
    for i in quadros:
        p.drawImage(QRect(x, 0, i.width() * z, i.height() * z), i)
        x += i.width() * z
    p.end()
    saida = a.saida or RAIZ / "scratch" / "condessa-acessorios" / a.tarefa / f"previa-{id_}.png"
    saida.parent.mkdir(parents=True, exist_ok=True)
    folha.save(str(saida))
    print(saida)
    if tmp is not None:
        tmp.cleanup()
    return saida


if __name__ == "__main__":
    main()
