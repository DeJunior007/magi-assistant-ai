"""Prévia da camada de acessório (C1 de specs/condessa-acessorios): a Condessa com um acessório em
quadros escolhidos, lado a lado, ampliada (vizinho mais próximo).

    .venv/bin/python hud/tools/acessorios_check.py                       # peça sintética
    .venv/bin/python hud/tools/acessorios_check.py --jogo rdr2           # a arte de $MAGI_ACESSORIOS_DIR
    .venv/bin/python hud/tools/acessorios_check.py --tags idle:3 andar~:2 --zoom 3

Sem ``--jogo``: um acessório **sintético** (chapéu = retângulo por vista, com uma aba ``atras`` e um
lenço no pescoço) gravado numa pasta temporária: nada de arte de jogo no repo. Grava
``scratch/condessa-acessorios/<tarefa>/prévia.png`` (fora do commit).

``--magia ID [ID ...]`` (M1/M2): em vez das poses, uma tira por id, com a Condessa parada (idle) e o
acessório entrando com a magia (t = 0…3 s, de 0,2 em 0,2 s) e depois saindo (0…2 s), nas cores
daquele id (``acessorio_magia.cores_de``). A peça e o visual (recolor, Pokébola; ``--sem-visual`` tira)
são os do ``--jogo`` (ou a peça sintética); o id só dá as cores, ex.: ``--magia witcher cyberpunk rpg
pokemon``. ``--gif`` grava também um GIF a 30 quadros/s.

``--jogo cyberpunk --glitch`` (A3): a magia em glitch de corpo inteiro: a tira da entrada e da saída em
``--saida`` (.png) e, com ``--gif``, o GIF (entrar, o glitch curto, sair) com o mesmo nome.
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


def _quadro_magia(at, mono: float, rotulo: str, caixa: QRect) -> QImage:
    img = QImage(caixa.width(), caixa.height() + 18, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(QColor("#2a2633"))
    p = QPainter(img)
    p.translate(-caixa.x(), 18 - caixa.y())
    at.tick(mono)
    at.paint(p, mono)
    p.resetTransform()
    p.setPen(QColor("#ffffff"))
    p.drawText(QRect(2, 1, img.width() - 4, 16), Qt.AlignmentFlag.AlignLeft, rotulo)
    p.end()
    return img


def _visual_do_jogo(a):
    if not a.jogo or a.sem_visual:
        return None
    from wired import acessorio_hud as ah
    v = ah.VISUAIS.get(a.jogo)
    return v[1]() if v is not None and v[0]() else None


def _magia(at, id_: str, a) -> Path:
    """Tiras (e GIF) da magia: entrar e sair, uma por id de cor, a Condessa parada no idle."""
    from wired import acessorio_magia as mg
    visual = _visual_do_jogo(a)
    at.player.tocar("idle", 0.0, pos=0)
    d = at.rect_dispositivo(1.0)
    caixa = QRect(d.x() + 20, d.y() - 20, d.width() - 40, 150)   # a cabeça e o peito, com folga em cima
    tiras, gif = [], []
    for cor_id in a.magia:
        cores, av = mg.cores_de(cor_id)
        linha = []

        def entrar(t0):
            at._magia, at._troca_pendente = None, None
            at.definir_acessorio(None)
            at.definir_visual(None)
            at.trocar_acessorio(id_, visual, t0)
            at._magia = mg.Magia(True, cores, t0, av, semente=11)   # as cores do id da tira

        def sair(t0):
            at.trocar_acessorio(None, None, t0)
            at._magia = mg.Magia(False, cores, t0, av, semente=11)

        entrar(0.0)
        for i in range(16):
            linha.append(_quadro_magia(at, i * 0.2, f"entra {i / 5:.1f}s", caixa))
        sair(10.0)
        for i in range(11):
            linha.append(_quadro_magia(at, 10.0 + i * 0.2, f"sai {i / 5:.1f}s", caixa))
        tiras.append(linha)
        if a.gif:
            entrar(20.0)
            n_e, n_s = round(mg.ENTRAR_S / mg.QUADROS_S), round(mg.SAIR_S / mg.QUADROS_S)
            for i in range(n_e + 12):
                gif.append(_quadro_magia(at, 20.0 + i * mg.QUADROS_S, cor_id, caixa))
            sair(30.0)
            for i in range(n_s + 12):
                gif.append(_quadro_magia(at, 30.0 + i * mg.QUADROS_S, cor_id, caixa))
    z = a.zoom
    qw, qh = tiras[0][0].width(), tiras[0][0].height()
    folha = QImage(qw * len(tiras[0]) * z, qh * len(tiras) * z, QImage.Format.Format_ARGB32_Premultiplied)
    folha.fill(QColor("#1b1822"))
    p = QPainter(folha)
    for j, linha in enumerate(tiras):
        for i, im in enumerate(linha):
            p.drawImage(QRect(i * qw * z, j * qh * z, qw * z, qh * z), im)
    p.end()
    saida = a.saida or RAIZ / "scratch" / "condessa-acessorios" / "m2" / f"magia-{id_}.png"
    saida.parent.mkdir(parents=True, exist_ok=True)
    folha.save(str(saida))
    print(saida)
    if gif:
        from PIL import Image
        quadros = []
        for im in gif:
            b = im.convertToFormat(QImage.Format.Format_RGBA8888)
            pil = Image.frombuffer("RGBA", (b.width(), b.height()), bytes(b.constBits()), "raw", "RGBA",
                                   b.bytesPerLine(), 1)
            quadros.append(pil.convert("RGB").resize((b.width() * 3, b.height() * 3), Image.NEAREST))
        g = saida.with_suffix(".gif")
        quadros[0].save(g, save_all=True, append_images=quadros[1:], duration=round(mg.QUADROS_S * 1000),
                        loop=0)
        print(g)
    return saida


def _pil(im: QImage, zoom: int):
    from PIL import Image
    b = im.convertToFormat(QImage.Format.Format_RGBA8888)
    pil = Image.frombuffer("RGBA", (b.width(), b.height()), bytes(b.constBits()), "raw", "RGBA",
                           b.bytesPerLine(), 1)
    return pil.convert("RGB").resize((b.width() * zoom, b.height() * zoom), Image.NEAREST)


def _glitch(at, id_: str, a) -> Path:
    """(A3) A tira (entrada em cima, saída embaixo) e o GIF do glitch, de corpo inteiro no idle."""
    from PIL import Image
    from wired import acessorio_glitch as gl
    from wired import acessorio_magia as mg
    visual = _visual_do_jogo(a)
    at.player.tocar("idle", 0.0, pos=0)
    at.definir_acessorio(None)
    at.definir_visual(None)
    d = at.rect_dispositivo(1.0)
    e, c, dr, b = gl.MARGEM
    caixa = d.adjusted(-e, -c, dr, b)

    def trocar(novo, t0):
        at.trocar_acessorio(novo, visual if novo else None, t0)
        at._magia = gl.MagiaGlitch(novo is not None, gl.CORES, t0, semente=11)

    def corre(t0, dura, rotulo):
        return [_quadro_magia(at, t0 + i * mg.QUADROS_S, f"{rotulo} {i * mg.QUADROS_S:.2f}s", caixa)
                for i in range(round(dura / mg.QUADROS_S) + 1)]

    trocar(id_, 10.0)
    entra = corre(10.0, mg.ENTRAR_S, "entra")
    parada = corre(13.1, 0.7, "vestida")
    at.glitchar(20.0)
    curto = corre(20.0, 0.9, "glitch curto")
    trocar(None, 30.0)
    sai = corre(30.0, mg.SAIR_S, "sai")
    fim = corre(32.1, 0.5, "normal")
    saida = a.saida or RAIZ / "scratch" / "condessa-acessorios" / "a3" / f"glitch-{id_}.png"
    saida.parent.mkdir(parents=True, exist_ok=True)
    tiras = [[entra[i] for i in (0, 6, 15, 21, 27, 33, 39, 48, 57, 63, 68, 72, 78, 90)],
             [sai[i] for i in (0, 4, 9, 13, 18, 22, 27, 31, 36, 42, 48, 53, 57, 60)]]
    w, h = caixa.width() * a.zoom, (caixa.height() + 18) * a.zoom
    folha = Image.new("RGB", (w * len(tiras[0]), h * len(tiras)))
    for j, linha in enumerate(tiras):
        for i, im in enumerate(linha):
            folha.paste(_pil(im, a.zoom), (i * w, j * h))
    folha.save(saida)
    print(saida)
    if a.gif:
        quadros = [_pil(im, a.zoom) for im in entra + parada + curto + sai + fim]
        g = saida.with_suffix(".gif")
        quadros[0].save(g, save_all=True, append_images=quadros[1:], duration=round(mg.QUADROS_S * 1000),
                        loop=0)
        print(g)
    return saida


def _vibra(at, id_: str, a) -> Path:
    """GIF do ``vivo: vibra`` (W2): o peito no idle, 0,4 s parado, o tremor (0,6 s), 0,6 s parado."""
    from PIL import Image
    from wired import acessorio_vivo as vv
    at.definir_acessorio(id_)
    at.player.tocar("idle", 0.0, pos=0)
    at.tick(0.0)
    d = at.rect_dispositivo(1.0)
    caixa = QRect(d.x() + 30, d.y() + 40, d.width() - 60, 110)
    t0 = 0.4
    quadros = []
    n = round((t0 + vv.DURACAO_S + 0.6) / vv.QUADROS_S)
    for i in range(n):
        t = i * vv.QUADROS_S
        if abs(t - t0) < vv.QUADROS_S / 2:
            at.vibrar(t)
        im = _quadro_magia(at, t, f"{id_} vibra {t:.2f}s", caixa)
        b = im.convertToFormat(QImage.Format.Format_RGBA8888)
        pil = Image.frombuffer("RGBA", (b.width(), b.height()), bytes(b.constBits()), "raw", "RGBA",
                               b.bytesPerLine(), 1)
        quadros.append(pil.convert("RGB").resize((b.width() * a.zoom, b.height() * a.zoom), Image.NEAREST))
    saida = (a.saida or RAIZ / "scratch" / "condessa-acessorios" / "w2" / f"vibra-{id_}.png").with_suffix(".gif")
    saida.parent.mkdir(parents=True, exist_ok=True)
    quadros[0].save(saida, save_all=True, append_images=quadros[1:], duration=round(vv.QUADROS_S * 1000), loop=0)
    print(saida)
    return saida


def main(argv: list[str] | None = None) -> Path:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--jogo", help="id do acessório (padrão: sintético)")
    ap.add_argument("--tags", nargs="+", default=list(TAGS), help="tag[:pos] de cada quadro")
    ap.add_argument("--zoom", type=int, default=2)
    ap.add_argument("--tarefa", default="c1")
    ap.add_argument("--saida", type=Path)
    ap.add_argument("--magia", nargs="+", help="ids cujas cores a magia usa (tira t = 0…1 s)")
    ap.add_argument("--gif", action="store_true", help="com --magia: também o GIF (30 quadros/s)")
    ap.add_argument("--sem-visual", action="store_true", help="só a peça, sem o recolor do jogo")
    ap.add_argument("--vibra", action="store_true", help="GIF do tremor do medalhão (vivo: vibra)")
    ap.add_argument("--glitch", action="store_true", help="a magia em glitch do cyberpunk (A3)")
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
    if a.magia:
        saida = _magia(at, id_, a)
        if tmp is not None:
            tmp.cleanup()
        return saida
    if a.glitch:
        return _glitch(at, id_, a)
    at.definir_acessorio(id_)
    if a.jogo and not a.sem_visual:   # o visual do jogo (recolor, Pokébola) junto da peça
        from wired import acessorio_hud as ah
        v = ah.VISUAIS.get(id_)
        if v is not None and v[0]():
            at.definir_visual(v[1]())
    if a.vibra:
        return _vibra(at, id_, a)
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
