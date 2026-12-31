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

- ``--vagas`` (vagas, Q2; PASTA padrão ``scratch/santuario-vagas/``): ``vagas_<ponto>.png`` e ``vagas.png``,
  ela, a gata e o Pikachu parados em cada ponto com as faixas deles (rosa, azul, amarelo) e as dos itens
  (laranja); imprime as larguras medidas e acusa sobreposição ou vão menor que a folga (V4) fora das
  exceções. O ``--pets`` e o ``--braseiro`` também gravam e conferem isso.

- ``--pets`` (C5; PASTA padrão ``scratch/santuario-c5/``): ``gata_troca.png`` (ela vai de casa à
  varanda; a gata sai andando pela esquerda e entra pela esquerda do andar de cima),
  ``pikachu_{baixo,cima}.png`` (o Pikachu entra pela esquerda embaixo, ou aparece em cima e desce pela
  esquerda; com a folha real se ela estiver no PC, senão uma falsa: a prévia fica só em ``scratch/``) e
  ``balao.png`` (o retângulo do balão, em rosa, e o da cabeça, em verde, em casa, no terminal, na varanda
  e no parapeito). Confere que os pets somem inteiros atrás dos painéis na borda (nenhum pixel deles muda
  a tela ali).

- ``--licenca [ARQUIVO.gif]`` (condessa-rotinas, M2; padrão ``scratch/santuario-vagas/licenca.gif``): ela vai de
  casa ao ``teclado`` pedindo licença (``condessa_pontos.Licenca``); a gata levanta e anda de 1562 a 1791, à
  direita do quiosque, e só então ela parte. Recorte do quarto em 2×, com a faixa dela no ponto em rosa. As
  poses do PC ainda não têm folha: ela chega e fica no idle.

E confere (sai com 1 se algo falha): o pé do quadro dela no piso (``ref`` do quadro × k no y do piso);
o retângulo dela e o da gata dentro do quarto (x entre ``BORDA_ESQ`` e a parede da direita); e, no andar
de cima, que a frente pintada pelo ator e pela gata dá o mesmo que colar ``frente-cima.png`` inteira por
cima de tudo (só o pedaço sobre eles, mas sem diferença).
"""

from __future__ import annotations

import dataclasses
import os
import random
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "hud"))

from PySide6.QtCore import QRect, QSize, Qt  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen  # noqa: E402

TAM = QSize(2560, 1440)
SAIDA = RAIZ / "scratch" / "santuario-c2"

#: rotina → (ponto, [(tag do loop dela, ms dentro do laço)], estado da gata)
ROTINAS = {
    "pc": ("terminal", [("costas2:digitando", 0), ("costas2:digitando", 400), ("costas2:costas", 0)],
           "gato:sentado"),
    "parapeito": ("carinho", [("terreno:carinho", 0), ("terreno:carinho", 900), ("idle", 0)],
                  "gato:deitado"),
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
        self.pk = next((e for e in self.elementos if type(e).__name__ == "Pikachu"), None)
        self.fogo = next((e for e in self.elementos if isinstance(e, cp.Braseiro)), None)
        self.aceso = False  # True: o fogo do braseiro aceso (``--braseiro``)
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
        from wired import condessa_pontos as cp
        from wired import santuario

        img = QImage(self.tam, QImage.Format.Format_RGB32)
        img.fill(QColor("#000000"))
        s = self.tam.width() / 1920
        p = QPainter(img)
        p.scale(s, s)
        santuario.paint_fundo(p, s)
        pets = [e for e in (self.gata, self.pk) if e is not None]
        for e in [e for e in pets if e.camada == "frente"]:
            e.paint(p, 0.0, None)
        self.ator.paint(p, 0.0)
        for e in [e for e in pets if e.camada == "cima"]:
            e.paint(p, 0.0, None)
        if self.fogo is not None:  # a bacia sempre; a luz e a chama com ``aceso``
            self.fogo.nivel = cp.FOGO_PASSOS if self.aceso else 0
            self.fogo.paint(p, 0.0, None)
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


SAIDA_PETS = RAIZ / "scratch" / "santuario-c5"
#: o pedaço da tela (px QHD) das prévias dos pets: da coluna de painéis até a escada, os dois andares
RECORTE_PETS = QRect(600, 300, 1450, 760)


def _folha_falsa(pasta: Path) -> Path:
    """Uma folha de Pikachu falsa (retângulos amarelos), com as tags da real: a arte real é de terceiros."""
    import json

    import numpy as np
    from PIL import Image

    tags_n = {"pk-em-pe": 1, "pk-sentado": 1, "pk-deitado": 1, "pk-dormindo": 2, "pk-andar": 4, "pk-pulo": 4,
              "pk-faisca": 3}
    frames, tags, i, W, H = [], [], 0, 40, 44
    for nome, n in tags_n.items():
        tags.append({"name": nome, "from": i, "to": i + n - 1})
        for _ in range(n):
            frames.append({"frame": {"x": i * W, "y": 0, "w": W, "h": H}, "duration": 120, "ref": [20, H]})
            i += 1
    a = np.zeros((H, i * W, 4), np.uint8)
    for k in range(i):
        a[8:H, k * W + 6:k * W + 34] = (250, 210, 40, 255)
        a[8:14, k * W + 6:k * W + 12] = (30, 20, 20, 255)  # a "orelha" do lado da frente (esquerda)
    pasta.mkdir(parents=True, exist_ok=True)
    Image.fromarray(a).save(pasta / "pk-falso.png")
    j = pasta / "pk-falso.json"
    j.write_text(json.dumps({"frames": frames, "meta": {"image": "pk-falso.png", "frameTags": tags}}))
    return j


def _tira_pets(c: Cena, quadros: list[QImage], rotulo: str, erros: list[str], sem: QImage) -> None:
    """Guarda o recorte dos pets e confere que, na borda (escondidos), eles não mudam a tela."""
    img = c.pintar()
    quadros.append(img.copy(RECORTE_PETS).scaled(RECORTE_PETS.width() // 2, RECORTE_PETS.height() // 2,
                                                  Qt.AspectRatioMode.IgnoreAspectRatio,
                                                  Qt.TransformationMode.SmoothTransformation))
    borda = c.geo.bordas["gata"].x
    s = c.tam.width() / 1920
    for nome, e in (("gata", c.gata), ("pikachu", c.pk)):
        if e is None or abs(e.x - borda) > 0.5 or (nome == "pikachu" and not e.visivel):
            continue
        r = e.disp(s, (0.0, 0.0)).intersected(QRect(0, 0, c.tam.width(), c.tam.height()))
        if img.copy(r) != sem.copy(r):
            erros.append(f"{rotulo}: {nome} na borda aparece (x {r.x()}..{r.right()})")


def main_pets(out: Path) -> int:
    from wired import pikachu
    from wired.emulador import Emulacao

    erros: list[str] = []
    s = TAM.width() / 1920

    def cena(ponto: str) -> Cena:
        c = Cena()
        c.por(ponto)
        c.ator._escala, c.ator._origem = s, (0.0, 0.0)
        return c

    def fundo(c: Cena) -> QImage:  # a tela sem os pets (a referência da borda)
        g, pk = c.gata, c.pk
        c.gata = c.pk = None
        img = c.pintar()
        c.gata, c.pk = g, pk
        return img

    # a gata: ela vai de casa à varanda (colocada direto: a escada é a C4); a gata sai e entra pela esquerda
    c = cena("casa")
    g = c.gata
    quadros: list[QImage] = []
    t, prox, tags = 0.0, 0.0, []
    for t_i in range(100):
        g.tick(t_i * 0.05, None)
    c.por("varanda")
    c.gata = g
    g.x, g.piso = c.geo.gata_pontos["casa"]
    g.player.tocar("gato:sentado", 0.0, loop=True)
    t = 5.0
    while t < 120 and not (g.piso == "cima" and g.estado == "gato:sentado" and not g.player.ocupado()):
        g.tick(t, None)
        if not tags or tags[-1] != g.player.tag:
            tags.append(g.player.tag)
        if t >= prox and g.player.tag != "gato:sentado":
            _tira_pets(c, quadros, f"gata t={t:.1f}", erros, fundo(c))
            prox = t + 1.2
        t += 0.05
    _tira_pets(c, quadros, "gata fim", erros, fundo(c))
    grade(quadros, 4).save(str(out / "gata_troca.png"))
    print("gata:", " → ".join(tags))
    if (g.x, g.piso) != c.geo.gata_pontos["varanda"]:
        erros.append(f"gata: terminou em {(g.x, g.piso)}")

    # o Pikachu: a folha real só se estiver no PC (a prévia fica em scratch/); senão uma falsa
    json_pk = pikachu.PIKACHU_JSON if pikachu.PIKACHU_JSON.exists() else _folha_falsa(out / "pk-falso")
    print("pikachu:", "folha real (fora do repo)" if json_pk == pikachu.PIKACHU_JSON else "folha falsa")

    class Rng(random.Random):
        def __init__(self, v: float) -> None:
            super().__init__(5)
            self.v = v

        def random(self) -> float:
            return self.v

    for nome, v in (("baixo", 0.1), ("cima", 0.9)):
        c = cena("casa")
        c.pk = pikachu.Pikachu(c.ator, c.gata, json_path=json_pk, rng=Rng(v), geo=c.geo)
        c.ator.emulacao = Emulacao("ryujinx", True)
        quadros, t, prox = [], 0.0, 0.0
        while t < 60:
            c.pk.tick(t, None)
            if t >= prox and c.pk.visivel:
                _tira_pets(c, quadros, f"pikachu {nome} t={t:.1f}", erros, fundo(c))
                prox = t + (1.0 if c.pk.andando else 3.0)
            if t > 5 and not c.pk.andando and (c.pk.x, c.pk.piso) == c.geo.pikachu_pontos["casa"]:
                break
            t += 0.05
        _tira_pets(c, quadros, f"pikachu {nome} fim", erros, fundo(c))
        grade(quadros, 4).save(str(out / f"pikachu_{nome}.png"))
        if (c.pk.x, c.pk.piso) != c.geo.pikachu_pontos["casa"]:
            erros.append(f"pikachu {nome}: terminou em {(c.pk.x, c.pk.piso)}")

    # o balão: rosa = balão, verde = cabeça
    imgs = []
    for ponto in ("casa", "terminal", "varanda", "parapeito"):
        c = cena(ponto)
        img = c.pintar()
        b, cab = c.ator.balao_rect, c.ator.cabeca_rect()
        p = QPainter(img)
        p.scale(s, s)
        for r, cor in ((b, "#ff5fd2"), (cab, "#5fff7a")):
            p.setPen(QPen(QColor(cor), 4 / s))
            p.drawRect(*[round(v) for v in r])
        p.end()
        imgs.append(img.scaled(1280, 720, Qt.AspectRatioMode.IgnoreAspectRatio,
                               Qt.TransformationMode.SmoothTransformation))
        print(f"balão {ponto}: {tuple(round(v) for v in b)} (cabeça {tuple(round(v) for v in cab)})")
    grade(imgs, 2).save(str(out / "balao.png"))
    erros += vagas(out)  # (vagas, Q2) as faixas e as sobreposições
    print("prévias em", out)
    for e in erros:
        print("ERRO:", e)
    return 1 if erros else 0


def main_braseiro(out: Path) -> int:
    """C3: o braseiro com o fogo aceso (8 quadros da chama) e ela sentada, cochilando, deitada e tomando
    chá; o braseiro de dia (apagado); e ela passando por ele (por trás: a bacia por cima dela). Confere
    que a chama fica sobre o carvão (o centro dela no x do carvão, a base escondida atrás da borda da
    frente) e que ela não cobre a bacia sentada."""
    from wired import santuario_pontos as sp

    c = Cena()
    erros: list[str] = []
    if c.fogo is None:
        print("sem o fogo do braseiro (itens ou folha da fogueira ausentes)", file=sys.stderr)
        return 1
    s = TAM.width() / 1920
    corte = QRect(900, 640, 700, 380)
    c.aceso = True
    chama = c.fogo.itens.rect("fogueira_chama", c.fogo.ponto, s, (0.0, 0.0))
    cx, cy = sp.BRASEIRO_CHAMA
    if abs(chama.center().x() - cx) > 4:
        erros.append(f"chama fora do carvão: centro x {chama.center().x()} (carvão {cx})")
    if not sp.BRASEIRO_BORDA_Y < chama.bottom() + 1 <= sp.BRASEIRO_BORDA_Y + 8:
        erros.append(f"base da chama em y {chama.bottom() + 1} (borda da bacia em {sp.BRASEIRO_BORDA_Y})")
    imgs = []
    for q in range(8):
        c.fogo._ms = sum(c.fogo.itens.meta["fogueira_chama"]["ms"][:q]) + 1
        c.por("braseiro", "fogueira:sentada", 0, "gato:dormindo")
        imgs.append(zoom(c.pintar().copy(QRect(1080, 820, 200, 120)), 3))
    grade(imgs, 4).save(str(out / "chama_quadros.png"))
    poses = []
    for tag, ms in (("fogueira:sentada", 0), ("fogueira:cochilar", 600), ("fogueira:dormindo-sentada", 0),
                    ("fogueira:dormindo-deitada", 0), ("comer:cha", 1200)):
        c.por("braseiro", tag, ms, "gato:dormindo")
        bacia_x1 = sp.BRASEIRO_XY[0] + sp.BRASEIRO_TAM[0]
        r = c.rect_ator()
        if tag != "fogueira:dormindo-deitada" and r.left() < bacia_x1 - 30:
            erros.append(f"{tag}: o retângulo dela começa em x {r.left()}, em cima da bacia (até {bacia_x1})")
        img = c.pintar()
        if tag == "fogueira:sentada":
            img.save(str(out / "tela_noite.png"))
        poses.append(zoom(img.copy(corte), 2))
    lado(poses[:3]).save(str(out / "noite_1.png"))
    lado(poses[3:]).save(str(out / "noite_2.png"))
    c.aceso = False
    c.por("braseiro", "fogueira:sentada", 0, "gato:sentado")
    dia = zoom(c.pintar().copy(corte), 2)
    c.por("casa", "andar", 300)
    c.ator._x = sp.base(1160)
    passa = zoom(c.pintar().copy(corte), 2)
    lado([dia, passa]).save(str(out / "dia_e_passando.png"))
    erros += vagas(out)  # (vagas, Q2) as faixas e as sobreposições
    print("prévias em", out)
    for e in erros:
        print("ERRO:", e)
    return 1 if erros else 0


SAIDA_VAGAS = RAIZ / "scratch" / "santuario-vagas"
#: (Q2, vagas) as poses dos pets medidas em cada ponto (o laço inteiro de cada uma)
#: ela: a postura parada de cada ponto (os gestos de passagem, como a pétala e a xícara, ficam de fora: o
#: braço passa por cima dos pets, que estão atrás dela no mesmo piso)
POSES_ELA = {"*": ("idle",), "parapeito": ("terreno:parapeito",), "carinho": ("terreno:carinho",),
             "terminal": ("costas2:digitando", "costas2:costas"),
             "teclado": ("idle",),  # (M2) provisório: as poses do PC ainda não têm folha (trocar com elas)
             "braseiro": ("fogueira:sentada", "fogueira:dormindo-sentada", "fogueira:dormindo-deitada")}
POSES_GATA = ("gato:sentado", "gato:deitado", "gato:dormindo")
POSES_PK = ("pk:em-pe", "pk:sentado", "pk:deitado", "pk:dormindo")
CORES_VAGAS = {"ela": "#ff5fd2", "gata": "#5fd0ff", "pikachu": "#ffe14d", "item": "#ff7a3d"}


def _faixa_laco(player, img_de, rect_de, tag: str) -> tuple[int, int] | None:
    """O x (px do dispositivo) mais à esquerda e mais à direita do sprite opaco no laço ``tag`` inteiro."""
    lo = hi = None
    player.tocar(tag, 0.0, loop=True)
    ms = 0.0
    for _ in range(40):
        player.avancar(ms)
        img, r = img_de(), rect_de()
        b = _bbox_alfa(img)
        if b is not None:
            kk = r.width() // max(1, img.width())
            x0, x1 = r.x() + b[0] * kk, r.x() + b[2] * kk
            lo, hi = (x0, x1) if lo is None else (min(lo, x0), max(hi, x1))
        ms += 100.0
    return None if lo is None else (lo, hi)


def medir_vagas(c: Cena, pk) -> dict[str, dict[str, tuple[int, int]]]:
    """Ponto → ocupante → faixa (px QHD) do sprite opaco, na pose mais larga do ponto (``POSES_ELA``; as
    poses paradas dos pets). Medido no piso de baixo (a frente de cima não entra no recorte)."""
    s = c.tam.width() / 1920
    a, g = c.ator, c.gata
    out: dict[str, dict[str, tuple[int, int]]] = {}
    for ponto in c.geo.pontos:
        m: dict[str, tuple[int, int]] = {}
        a._x, a._piso = c.geo.pontos[ponto][0], "baixo"
        for t in POSES_ELA.get(ponto, POSES_ELA["*"]):
            if not a.player.tem(t):
                continue
            f = _faixa_laco(a.player, a.imagem_atual, c.rect_ator, t)
            if f is not None:
                m["ela"] = f if "ela" not in m else (min(m["ela"][0], f[0]), max(m["ela"][1], f[1]))
        if g is not None:
            g.x, g.piso = c.geo.gata_pontos[ponto][0], "baixo"
            for t in POSES_GATA:
                f = _faixa_laco(g.player, lambda: g.quadros.imagem(g.player.indice), c.rect_gata, t)
                if f is not None:
                    m["gata"] = f if "gata" not in m else (min(m["gata"][0], f[0]), max(m["gata"][1], f[1]))
        if pk is not None:
            pk.x, pk.piso, pk.visivel = c.geo.pikachu_pontos[ponto][0], "baixo", True
            for t in POSES_PK:
                f = _faixa_laco(pk.player, lambda: pk.quadros.imagem(pk.player.indice),
                                lambda: pk.disp(s, (0.0, 0.0)), t)
                if f is not None:
                    m["pikachu"] = f if "pikachu" not in m else (min(m["pikachu"][0], f[0]),
                                                                 max(m["pikachu"][1], f[1]))
        out[ponto] = m
    return out


def sobreposicoes(geo, ponto: str, faixas: dict[str, tuple[float, float]], s: float) -> list[str]:
    """As sobreposições (e folgas menores que ``geo.folga``) das ``faixas`` medidas (px do dispositivo) entre
    si e com os itens do piso, fora das exceções declaradas (``geo.sobreposicoes_ok``)."""
    piso = geo.pontos[ponto][1]
    pisos = {"ela": piso, "gata": geo.gata_pontos[ponto][1], "pikachu": geo.pikachu_pontos[ponto][1]}
    todos = [(n, f[0] / s, f[1] / s, pisos[n]) for n, f in faixas.items()]
    todos += [(n, lo, hi, p) for n, (lo, hi, ps) in geo.ocupados.items() for p in ps]
    erros = []
    for i, (n1, a0, a1, p1) in enumerate(todos):
        for n2, b0, b1, p2 in todos[i + 1:]:
            if p1 != p2 or (n1 in geo.ocupados and n2 in geo.ocupados):
                continue
            if (ponto, n1, n2) in geo.sobreposicoes_ok or (ponto, n2, n1) in geo.sobreposicoes_ok:
                continue
            vao = max(b0 - a1, a0 - b1)
            if vao < geo.folga:
                erros.append(f"{ponto}: {n1} × {n2} (vão {vao * s:.0f} px)")
    return erros


def main_vagas(out: Path) -> int:
    erros = vagas(out)
    print("prévias em", out)
    for e in erros:
        print("ERRO:", e)
    return 1 if erros else 0


def vagas(out: Path) -> list[str]:
    """Q2 (vagas): ela, a gata e o Pikachu parados em cada ponto, com as faixas (o sprite opaco, na pose
    mais larga do ponto) e as dos itens desenhadas (``vagas_<ponto>.png``, ``vagas.png``); devolve as
    sobreposições. Imprime as larguras medidas (px QHD, a partir do centro) para conferir com
    ``geometria.LARGURAS_SANTUARIO``. O ``--pets`` e o ``--braseiro`` também chamam."""
    from wired import pikachu

    s = TAM.width() / 1920
    c = Cena()
    c.ator._escala, c.ator._origem = s, (0.0, 0.0)
    json_pk = pikachu.PIKACHU_JSON if pikachu.PIKACHU_JSON.exists() else _folha_falsa(out / "pk-falso")
    print("pikachu:", "folha real (fora do repo)" if json_pk == pikachu.PIKACHU_JSON else "folha falsa")
    pk = pikachu.Pikachu(c.ator, c.gata, json_path=json_pk, rng=random.Random(5), geo=c.geo)
    medidas = medir_vagas(c, pk)
    erros: list[str] = []
    imgs = []
    for ponto, m in medidas.items():
        centros = {"ela": c.geo.pontos[ponto][0], "gata": c.geo.gata_pontos[ponto][0],
                   "pikachu": c.geo.pikachu_pontos[ponto][0]}
        rel = {n: (round(centros[n] * s - f[0]), round(f[1] - centros[n] * s)) for n, f in m.items()}
        print(f"{ponto:12s}", "  ".join(f"{n} {f[0]}–{f[1]} (−{rel[n][0]}/+{rel[n][1]})" for n, f in m.items()))
        e = sobreposicoes(c.geo, ponto, m, s)
        for n, f in m.items():  # as faixas medidas cabem nas declaradas
            lo, hi = c.geo.faixa(n, centros[n], ponto)
            if f[0] < lo * s - 2 or f[1] > hi * s + 2:
                e.append(f"{ponto}: {n} medida {f[0]}–{f[1]} fora da declarada {lo * s:.0f}–{hi * s:.0f}")
        erros += e
        c.por(ponto, gata="gato:dormindo" if ponto == "braseiro" else "gato:sentado")
        c.ator.player.tocar(POSES_ELA.get(ponto, POSES_ELA["*"])[0], 0.0, loop=True)  # a postura do ponto
        c.ator.player.avancar(0.0)
        pk.x, pk.piso, pk.visivel = c.geo.pikachu_pontos[ponto] + (True,)
        pk.player.tocar("pk:sentado", 0.0, loop=True)
        pk.player.avancar(0.0)
        c.pk = pk
        img = c.pintar()
        p = QPainter(img)
        piso = c.geo.pontos[ponto][1]
        y = round(c.geo.pisos[piso] * s) + 30
        faixas = [(n, f[0], f[1]) for n, f in m.items()]
        faixas += [("item", round(lo * s), round(hi * s)) for lo, hi, ps in c.geo.ocupados.values() if piso in ps]
        for i, (n, x0, x1) in enumerate(faixas):
            cor = QColor(CORES_VAGAS[n])
            p.fillRect(QRect(x0, y + (i % 2) * 12, x1 - x0, 10), cor)
        p.setPen(QPen(QColor("#ff3030" if e else "#5fff7a")))
        f = p.font()
        f.setPixelSize(36)
        p.setFont(f)
        p.drawText(RECORTE_PETS.x() + 20, RECORTE_PETS.y() + 50, f"{ponto}: " + ("; ".join(e) or "ok"))
        p.end()
        imgs.append(img.copy(RECORTE_PETS))
        img.copy(RECORTE_PETS).save(str(out / f"vagas_{ponto}.png"))
    grade(imgs, 2).save(str(out / "vagas.png"))
    return erros


RECORTE_LICENCA = QRect(1370, 700, 500, 320)  # da casa ao vaso da direita, px QHD
LICENCA_MS = 80


def main_licenca(arq: Path) -> int:
    from PIL import Image

    erros: list[str] = []
    c = Cena()
    a, g, s = c.ator, c.gata, TAM.width() / 1920
    a._escala, a._origem = s, (0.0, 0.0)
    g.rng = random.Random(4)
    lic = a.licenca
    if lic.pets != [e for e in c.elementos if hasattr(e, "pedir_licenca")]:
        erros.append("ator.licenca não tem os pets da cena")
    c.pk = None
    lo, hi = (round(v * s) for v in c.geo.faixa("ela", c.geo.pontos["teclado"][0], "teclado"))
    quadros: list[Image.Image] = []
    tags: list[str] = []
    pediu = livre_em = chegou = None
    i = 0
    while i * 0.02 < 30 and (chegou is None or i * 0.02 < chegou + 2.5):
        t = i * 0.02
        if t >= 1.0 and livre_em is None:
            livre = lic.pedir("teclado") if pediu is None else lic.livre("teclado")
            pediu = t if pediu is None else pediu
            if livre:
                livre_em = t
                if not a.ir("teclado"):
                    erros.append("ela não partiu")
        a.tick(t)
        g.tick(t, None)
        if not tags or tags[-1] != g.player.tag:
            tags.append(g.player.tag)
        if a.lugar == "teclado":
            chegou = t if chegou is None else chegou
            if not g.andando and c.geo.conflita("gata", g.x, g.piso, "teclado"):
                erros.append(f"t={t:.2f}: a gata parada embaixo dela")
        if i % (LICENCA_MS // 20) == 0:
            img = c.pintar()
            p = QPainter(img)
            p.fillRect(QRect(lo, 1002, hi - lo, 3), QColor(CORES_VAGAS["ela"]))
            p.end()
            z = zoom(img.copy(RECORTE_LICENCA), 2).convertToFormat(QImage.Format.Format_RGB888)
            quadros.append(Image.frombytes("RGB", (z.width(), z.height()), bytes(z.constBits()), "raw", "RGB",
                                           z.bytesPerLine()))
        i += 1
    if not quadros or chegou is None or (g.x, g.piso) != c.geo.gata_pontos["teclado"]:
        erros.append(f"não terminou: ela {a.posicao}, a gata {(g.x, g.piso)}")
    print("gata:", " → ".join(tags))
    if livre_em is not None and chegou is not None:
        print(f"licença pedida em {pediu:.2f} s, livre em {livre_em:.2f} s, ela no teclado em {chegou:.2f} s")
    # uma paleta só (a do quadro do meio), sem pontilhado: o fundo não cintila
    pal = quadros[len(quadros) // 2].quantize(256, method=Image.Quantize.MEDIANCUT)
    qs = [q.quantize(palette=pal, dither=Image.Dither.NONE) for q in quadros]
    qs[0].save(arq, save_all=True, append_images=qs[1:], duration=LICENCA_MS, loop=0, optimize=False)
    print("prévia em", arq, f"({len(qs)} quadros)")
    for e in erros:
        print("ERRO:", e)
    return 1 if erros else 0


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--braseiro" in sys.argv:
        out = Path(args[0]) if args else SAIDA.parent / "santuario-c3"
        out.mkdir(parents=True, exist_ok=True)
        _app = QGuiApplication.instance() or QGuiApplication(sys.argv)
        return main_braseiro(out)
    if "--licenca" in sys.argv:
        arq = Path(args[0]) if args else SAIDA_VAGAS / "licenca.gif"
        arq.parent.mkdir(parents=True, exist_ok=True)
        _app = QGuiApplication.instance() or QGuiApplication(sys.argv)
        return main_licenca(arq)
    if "--vagas" in sys.argv:
        out = Path(args[0]) if args else SAIDA_VAGAS
        out.mkdir(parents=True, exist_ok=True)
        _app = QGuiApplication.instance() or QGuiApplication(sys.argv)
        return main_vagas(out)
    if "--pets" in sys.argv:
        out = Path(args[0]) if args else SAIDA_PETS
        out.mkdir(parents=True, exist_ok=True)
        _app = QGuiApplication.instance() or QGuiApplication(sys.argv)
        return main_pets(out)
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
