"""C2 do santuário: a Condessa e a gata nos pontos do santuário (``geometria.SANTUARIO``), fora da tela.

    QT_QPA_PLATFORM=offscreen .venv/bin/python hud/tools/santuario_condessa_check.py [PASTA]

PASTA padrão: ``scratch/santuario-c2/`` (ignorada pelo git). Como a tela do santuário ainda não existe
(T3), monta as camadas de ``santuario.py`` na mão, na ordem da tela: céu + ambiente → gata (camada
"frente") → Condessa → gata (camada "cima") → molduras. Ela e a gata são colocadas **direto** em cada
ponto (o andar de cima só é alcançável pela escada, que é a C4: aqui ninguém anda até lá).

Grava, em 2560×1440 (o monitor DP-1):

- ``tela_<ponto>_{dia,noite}.png``: a tela inteira com ela parada no ponto (de noite, a gata dormindo);
- ``ponto_<ponto>_{dia,noite}.png``: o recorte em volta do ponto, ampliado 2×;
- ``rotina_<nome>.png``: o recorte de cada rotina, ampliado 2×, em três quadros do laço dela (pc no
  terminal, de costas digitando; parapeito; pétala na varanda de cima, atrás do guarda-corpo; noite e chá
  no braseiro);
- ``tela_varanda_1920.png``: a varanda em 1920×1080 (a frente de cima reamostrada como as camadas);
- ``--escada`` (C4; PASTA padrão ``scratch/santuario-c4/``): ``escada_{subindo,descendo}[_1920].png``, a ida
  de casa à varanda e a volta, andando de verdade (``ator.ir``), em quadros a cada ~200 ms em volta da
  escada, com a linha do apoio (o pé/mão que segura o peso) em vermelho nos quadros de degrau; e
  ``escada_fim_*.png``, a tela inteira onde ela para em cima e embaixo. Confere em **todos** os quadros
  do lance que o apoio cai no degrau ``j`` (±1 px) e não escorrega entre quadros do mesmo degrau, que ela
  termina no ponto e no piso certos e que nenhum quadro dá pulo maior que ``PULO_MAX`` px.

E confere (sai com 1 se algo falha): o pé do quadro dela no piso (``ref`` do quadro × k no y do piso);
o retângulo dela e o da gata dentro do quarto (x entre ``BORDA_ESQ`` e a parede da direita); e, no andar
de cima, que a frente pintada pelo ator e pela gata dá o mesmo que colar ``frente-cima.png`` inteira por
cima de tudo (só o pedaço sobre eles, mas sem diferença).
"""

from __future__ import annotations

import dataclasses
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "hud"))

from PySide6.QtCore import QRect, QSize, Qt  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter  # noqa: E402

TAM = QSize(2560, 1440)
SAIDA = RAIZ / "scratch" / "santuario-c2"

#: rotina → (ponto, [(tag do loop dela, ms dentro do laço)], estado da gata)
ROTINAS = {
    "pc": ("terminal", [("costas2:digitando", 0), ("costas2:digitando", 400), ("costas2:costas", 0)],
           "gato:sentado"),
    "parapeito": ("parapeito", [("terreno:parapeito", 0), ("terreno:parapeito", 900), ("idle-virada", 0)],
                  "gato:sentado"),
    "petala": ("varanda", [("idle-virada", 0), ("terreno:pegar-petala", 600), ("terreno:pegar-petala", 1400)],
               "gato:sentado"),
    "noite": ("braseiro", [("fogueira:sentada", 0), ("fogueira:dormindo-sentada", 0),
                           ("fogueira:dormindo-deitada", 0)], "gato:dormindo"),
    "cha": ("braseiro", [("fogueira:sentada", 0), ("comer:cha", 800), ("comer:cha", 1800)], "gato:deitado"),
}


class Cena:
    def __init__(self, tam: QSize = TAM) -> None:
        from wired import condessa_ator as ca
        from wired import condessa_pontos as cp
        from wired import geometria as g

        self.geo = g.SANTUARIO
        self.tam = tam
        self.ator = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=self.geo)
        self.elementos = self.ator.elementos()
        self.gata = next((e for e in self.elementos if isinstance(e, cp.Gata)), None)
        self.frente_extra = False  # True: cola a frente inteira por cima de tudo (a referência)

    def por(self, ponto: str, tag: str = "idle", ms: float = 0.0, gata: str = "gato:sentado") -> None:
        """Ela parada em ``ponto`` (direto, sem andar), no loop ``tag`` em ``ms``; a gata ao lado dela."""
        a = self.ator
        a._x, a._piso = self.geo.pontos[ponto]
        a.player.tocar(tag, 0.0, loop=True)
        a.player.avancar(ms)
        if self.gata is not None:
            gp = self.geo.gata_pontos[ponto]
            self.gata.x, self.gata.piso = gp
            self.gata.player.tocar(gata, 0.0, loop=True)
            self.gata.player.avancar(0.0)

    def pintar(self) -> QImage:
        from wired import santuario

        img = QImage(self.tam, QImage.Format.Format_RGB32)
        img.fill(QColor("#000000"))
        s = self.tam.width() / 1920
        p = QPainter(img)
        p.scale(s, s)
        santuario.paint_fundo(p, s)
        for e in [self.gata] if self.gata is not None and self.gata.camada == "frente" else []:
            e.paint(p, 0.0, None)
        self.ator.paint(p, 0.0)
        for e in [self.gata] if self.gata is not None and self.gata.camada == "cima" else []:
            e.paint(p, 0.0, None)
        if self.frente_extra:
            self._frente_inteira(p, s)
        santuario.paint_molduras(p, s)
        p.end()
        return img

    def _frente_inteira(self, p: QPainter, s: float) -> None:
        from wired import condessa_pontos as cp

        for fr in self.geo.frentes.values():
            fd = cp.frente_no_dispositivo(fr, s)
            if fd is not None:
                p.save()
                p.resetTransform()
                p.drawImage(fd[1].topLeft(), fd[0])
                p.restore()

    def rect_ator(self) -> QRect:
        return self.ator.rect_dispositivo(self.tam.width() / 1920)

    def rect_gata(self) -> QRect:
        s = self.tam.width() / 1920
        return self.gata.disp(s, (0.0, 0.0)) if self.gata is not None else QRect()


def zoom(img: QImage, f: int) -> QImage:
    return img.scaled(img.width() * f, img.height() * f, Qt.AspectRatioMode.IgnoreAspectRatio,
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


def recorte(c: Cena) -> QRect:
    r = c.rect_ator().united(c.rect_gata())
    return r.adjusted(-120, -60, 120, 60).intersected(QRect(0, 0, c.tam.width(), c.tam.height()))


def conferir(c: Cena, rotulo: str) -> list[str]:
    from wired import santuario_pontos as sp

    erros = []
    a = c.ator
    s = c.tam.width() / 1920
    k = a.escala_inteira(s)
    q = a.folha.quadros[a.player.indice]
    ref_y = q.ref[1] if hasattr(q, "ref") else a._pe_y
    pe = a.rect_dispositivo(s).y() + ref_y * k
    piso = round(c.geo.pisos[a._piso] * s)
    if pe != piso:
        erros.append(f"{rotulo}: pé em y {pe}, piso {piso}")
    lo, hi = sp.BORDA_ESQ * c.tam.width() / sp.QHD[0], sp.ESCADA_TRILHOS[1][1] * c.tam.width() / sp.QHD[0]
    for nome, r in (("ela", c.rect_ator()), ("gata", c.rect_gata())):
        img = a.imagem_atual() if nome == "ela" else c.gata.quadros.imagem(c.gata.player.indice)
        b = _bbox_alfa(img)
        if b is None:
            continue
        kk = r.width() // max(1, img.width())
        x0, x1 = r.x() + b[0] * kk, r.x() + b[2] * kk
        if x0 < lo or x1 > hi + 40:
            erros.append(f"{rotulo}: {nome} em x {x0}..{x1} fora do quarto ({lo:.0f}..{hi:.0f})")
    if a._piso in c.geo.frentes:
        # referência: eles sem a frente e a frente inteira colada por cima (como na prévia da M1); dentro dos
        # retângulos deles tem que dar o mesmo pixel
        com = c.pintar()
        geo = c.geo
        sem = dataclasses.replace(geo, frentes={})
        a.geo = sem
        if c.gata is not None:
            c.gata.geo = sem
        c.frente_extra = True
        try:
            ref = c.pintar()
        finally:
            c.frente_extra = False
            a.geo = geo
            if c.gata is not None:
                c.gata.geo = geo
        for nome, r in (("ela", c.rect_ator()), ("gata", c.rect_gata())):
            if nome == "gata" and c.gata is not None and c.gata.piso not in geo.frentes:
                continue
            if com.copy(r) != ref.copy(r):
                erros.append(f"{rotulo}: a frente de cima sobre {nome} difere da frente inteira por cima")
    return erros


def _bbox_alfa(img: QImage) -> tuple[int, int, int, int] | None:
    import numpy as np
    from wired.folhas import _qimage_np

    a = _qimage_np(img)[..., 3]
    ys, xs = np.nonzero(a)
    if not len(xs):
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


SAIDA_ESCADA = RAIZ / "scratch" / "santuario-c4"
PULO_MAX = 40  # px do dispositivo entre dois quadros seguidos (o ciclo sobe ~26 por quadro no QHD)
TIRA_MS = 200


def apoios_escada(a) -> tuple[str, int, int, int] | None:
    """(grupo, degrau, y do apoio no dispositivo, y esperado) do quadro atual da escada, ou ``None``."""
    e, cl = a._escada, a.player._clipe
    if e is None or cl is None or cl.tag != e["tag"]:
        return None
    grupo, j, ay = a.montagem.escada[e["tag"]][cl.pos]
    s, o = a._escala, a._origem
    r = a.rect_dispositivo(s, o)
    pe, _topo, passo, k = a._escada_ancoras(s, o)
    esperado = pe[1] - a.montagem.escada_dc[1] * k - round(j * passo)
    return grupo, j, r.y() + ay * k, esperado


def percorrer(c: Cena, de: str, ate: str, rotulo: str, tira_ms: int = TIRA_MS):
    """Ela parada em ``de`` (idle) anda até ``ate`` com ``ator.ir``; devolve (quadros da tira, erros, tags
    tocadas). A tira: o recorte em volta da escada a cada ``tira_ms`` enquanto ela está no lance."""
    from PySide6.QtGui import QPen

    a = c.ator
    c.por(de)
    c.pintar()  # a escala e a origem vêm da pintura
    s = c.tam.width() / 1920
    erros: list[str] = []
    if not a.ir(ate):
        return [], [f"{rotulo}: ir({ate}) recusou"], []
    g = c.geo
    xe = round(g.pontos[g.troca.pe][0] * s)
    q = c.tam.width() / 2560  # as medidas da caixa em px QHD
    caixa = QRect(xe - round(330 * q), round(250 * q), round(420 * q), round(780 * q))
    tiras, tags, ant, prox, mono = [], [], None, 0.0, 0.0
    apoio_ant = None
    while (a.andando or a.player.fila or a.ocupado) and mono < 60.0:
        mono += 0.01
        a.tick(mono)
        cl = a.player._clipe
        if not tags or tags[-1] != cl.tag:
            tags.append(cl.tag)
        r = a.rect_dispositivo(s)
        ap = apoios_escada(a)
        if ap is not None:
            grupo, j, y, esp = ap
            if grupo == "degrau":
                if abs(y - esp) > 1:
                    erros.append(f"{rotulo} {cl.tag}[{cl.pos}]: apoio em y {y}, degrau {j} em {esp}")
                if apoio_ant is not None and apoio_ant[0] == j and abs(apoio_ant[1] - y) > 1:
                    erros.append(f"{rotulo} {cl.tag}[{cl.pos}]: o apoio escorregou {apoio_ant[1]} → {y}")
                apoio_ant = (j, y)
        if ant is not None and ant[0] != a.player.indice:
            dx, dy = r.x() - ant[1].x(), r.y() - ant[1].y()
            # o canvas muda de lugar entre quadros: compara o canto do corpo (caixa opaca)
            b0 = a.quadros.caixa_opaca(ant[0])
            b1 = a.quadros.caixa_opaca(a.player.indice)
            k = r.width() // max(1, a.folha.quadros[a.player.indice].w)
            pulo = max(abs(dx + (b1[0] - b0[0]) * k), abs(dy + (b1[3] - b0[3]) * k))
            # só onde o ator decide o lugar (degraus e as emendas com eles); o resto é a folha como veio
            if pulo > PULO_MAX and "degrau" in (ant[2], ap and ap[0]):
                erros.append(f"{rotulo} {cl.tag}[{cl.pos}]: pulo de {pulo} px")
        ant = (a.player.indice, r, ap and ap[0])
        if a.na_escada and mono * 1000 >= prox:
            prox = mono * 1000 + tira_ms
            img = c.pintar()
            if ap is not None and ap[0] == "degrau":
                p = QPainter(img)
                p.setPen(QPen(QColor("#ff2030"), 1))
                q = a.folha.quadros[a.player.indice]
                kk = r.width() // max(1, q.w)
                cx = r.x() + q.ref[0] * kk
                p.drawLine(cx - 40, ap[2], cx + 40, ap[2])
                p.end()
            tiras.append(img.copy(caixa))
    a.tick(mono + 0.01)
    x, piso = g.pontos[ate]
    if a.posicao[1] != piso or abs(a.posicao[0] - x) > 0.5 or a.lugar != ate:
        erros.append(f"{rotulo}: terminou em {a.posicao}, não em {ate} {x, piso}")
    return tiras, erros, tags


def grade(imgs: list[QImage], por_linha: int = 8) -> QImage:
    linhas = [lado(imgs[i:i + por_linha]) for i in range(0, len(imgs), por_linha)]
    w = max(i.width() for i in linhas)
    out = QImage(w, sum(i.height() for i in linhas) + 6 * (len(linhas) - 1), QImage.Format.Format_RGB32)
    out.fill(QColor("#000000"))
    p = QPainter(out)
    y = 0
    for i in linhas:
        p.drawImage(0, y, i)
        y += i.height() + 6
    p.end()
    return out


def main_escada(out: Path) -> int:
    erros: list[str] = []
    for tam, suf in ((TAM, ""), (QSize(1920, 1080), "_1920")):
        c = Cena(tam)
        for de, ate, nome in (("casa", "varanda", "subindo"), ("varanda", "casa", "descendo")):
            tiras, er, tags = percorrer(c, de, ate, f"{nome}{suf}")
            erros += er
            print(f"{nome}{suf}: {len(tiras)} quadros; tags: {' → '.join(tags)}")
            if tiras:
                grade(tiras).save(str(out / f"escada_{nome}{suf}.png"))
            c.pintar().save(str(out / f"escada_fim_{ate}{suf}.png"))
    print("prévias em", out)
    for e in erros:
        print("ERRO:", e)
    return 1 if erros else 0


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--escada" in sys.argv:
        out = Path(args[0]) if args else SAIDA_ESCADA
        out.mkdir(parents=True, exist_ok=True)
        _app = QGuiApplication.instance() or QGuiApplication(sys.argv)
        return main_escada(out)
    out = Path(args[0]) if args else SAIDA
    out.mkdir(parents=True, exist_ok=True)
    _app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    c = Cena()
    if c.gata is None:
        print("sem a gata (folha ausente)", file=sys.stderr)
    erros: list[str] = []
    for ponto in c.geo.pontos:
        for quando, gata in (("dia", "gato:sentado"), ("noite", "gato:dormindo")):
            c.por(ponto, gata=gata)
            erros += conferir(c, f"{ponto}/{quando}")
            img = c.pintar()
            img.save(str(out / f"tela_{ponto}_{quando}.png"))
            zoom(img.copy(recorte(c)), 2).save(str(out / f"ponto_{ponto}_{quando}.png"))
    for nome, (ponto, quadros, gata) in ROTINAS.items():
        imgs = []
        for tag, ms in quadros:
            if not c.ator.player.tem(tag):
                erros.append(f"rotina {nome}: sem a tag {tag}")
                continue
            c.por(ponto, tag, ms, gata)
            erros += conferir(c, f"rotina {nome} {tag}@{ms}")
            imgs.append(zoom(c.pintar().copy(recorte(c)), 2))
        if imgs:
            lado(imgs).save(str(out / f"rotina_{nome}.png"))
    c2 = Cena(QSize(1920, 1080))
    c2.por("varanda")
    erros += conferir(c2, "varanda 1920")
    c2.pintar().save(str(out / "tela_varanda_1920.png"))
    print("prévias em", out)
    for e in erros:
        print("ERRO:", e)
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
