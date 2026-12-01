"""Os pontos da Condessa no palco e o que vive neles: a fogueira (só à noite), o parapeito e a gata Ayanami.

Coordenadas: ``arte_base(u, v)`` converte um pixel das camadas guardadas (``images/palco/fundo.webp`` e
``frente.webp``, 1854×1223, a escala do monitor 2: em 2560×1440 um pixel delas é um pixel da tela) para a
base 1920 do HUD. Os pontos foram medidos nessas camadas:

- ``casa``: onde ela sempre esteve (``condessa_ator.B_PES``, o piso da ponte, x ≈ 673);
- ``fogueira``: na ponte, à direita do vaso; ela senta à DIREITA do fogo olhando para ele (a folha da
  fogueira é assim); o fogo fica a ``fogo.canto_rel_ref`` do ponto dela (``meta.magi`` da folha);
- ``parapeito``: o pilar de pedra da folha ``terreno`` (``parapeito-tampo``/``-frente``) na ponta da cerca
  de madeira da esquerda (u ≈ 392); ela se debruça nele olhando para a esquerda (para a cidade);
- ``pc``: o computador do cenário fica no deck de cima (tela em u ≈ 1085..1210, piso do deck em v ≈ 382).
  Sem a escada (fica para depois), ela chega por trás dos cards: anda para a direita até sumir atrás do
  RÁDIO AYANAMI (``BASTIDOR``, u = 1520), passa para o deck (atrás do NOW PLAYING, onde também não
  aparece) e anda para a esquerda até o computador. O ator só faz isso se os dois pontos do bastidor
  estão inteiros atrás dos cards (em 1920×1080 a cabeça passaria do card: o ponto fica de fora).

Elementos (``palco.Elemento``), criados pelo ator (``CondessaAtor.elementos()``):

- ``Fogueira`` (camada "frente"): a luz do fogo (modo *screen*, 4 degraus de alfa) no chão, as pedras de
  trás, a chama (8 quadros) e, na frente dela, as toras cruzadas e as pedras da frente (a luz do fogo
  nelas vem da paleta). Tudo **na grade
  da arte** e com a paleta do cenário (``hud/tools/condessa_cenario_estilo.py`` →
  ``images/condessa/cenario/``; ``Itens``):
  cada célula entre as mesmas bordas do fundo, a base com o véu e a graduação da hora da camada da
  frente, a chama e a luz não (brilham). Acende ao anoitecer e apaga de manhã (``Diretor.fogo_aceso``),
  ``FOGO_PASSOS`` degraus pontilhados por célula;
- ``LuzNela`` (camada "cima"): a mesma luz, só onde ela está (recortada pela silhueta do quadro atual):
  chão → luz → fogo → Condessa → luz nela, como a folha pede;
- ``Peca`` (parapeito): o pedestal na grade e na paleta do cenário, graduado pela hora: a face de cima do
  tampo atrás dela ("frente") e o friso, o fuste e o plinto na frente dela ("cima");
- ``Gata`` (camada "frente", ou "cima" se estiver num piso mais baixo que o dela): a Ayanami, com o
  player próprio (``sprites.Player``) e um cérebro simples (sentada; às vezes deita, enrola e dorme, mais
  à noite). No mesmo andar ela não anda: quando a Condessa fica muito tempo longe, ela levanta,
  espreguiça e some num dissolve; reaparece (dissolve) no lugar dela perto da Condessa e senta. Com a borda
  ``"esquerda"`` (o santuário, D9, C5), quando a Condessa troca de andar a gata **não** usa a escada:
  levanta, anda (``gato-andar``) até a borda esquerda e some atrás dos painéis; depois entra andando pela
  borda esquerda do outro andar (o andar espelhado) até o lugar dela e senta.
"""

from __future__ import annotations

import json
import logging
import math
import os
import random
from pathlib import Path

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap, QRegion

from . import geometria as _geo
from . import palco
from .folhas import VAZIO, Montador, Quadros, com_dur, espelhar, ponte
from .geometria import Borda, Frente, Geometria
from .sprites import Folha, Player, Regra

log = logging.getLogger(__name__)

#: a geometria do palco antigo (``geometria.PALCO_PIXEL``); os elementos recebem a sua na criação. Os nomes
#: abaixo são apelidos de compatibilidade (ferramentas e testes) derivados dela.
GEO: Geometria = _geo.PALCO_PIXEL
ARTE_K = GEO.arte.k  # base 1920 por pixel das camadas guardadas (0,75)
arte_base = GEO.arte.arte_base  # pixel (u, v) das camadas guardadas → base 1920
base_arte = GEO.arte.base_arte

# pés dela no palco (o pé do antigo espaço do retrato, mockup 1672×941) na base 1920
B_PES = (palco.B_ATOR[0] + palco.B_ATOR[2] / 2, palco.B_ATOR[1] + palco.B_ATOR[3])
X_CASA, PISO_PONTE = GEO.pontos["casa"][0], GEO.pisos["ponte"]
PISO_DECK = GEO.pisos["deck"]
PISOS = dict(GEO.pisos)
#: ponto → (x na base 1920, piso)
PONTOS: dict[str, tuple[float, str]] = dict(GEO.pontos)
#: atrás dos cards da direita (RÁDIO na ponte, NOW PLAYING no deck): onde ela troca de piso sem aparecer
BASTIDOR = GEO.troca.x
#: onde a gata fica (x, piso) quando a Condessa está em cada ponto: ao lado dela, fora do corpo dela
GATA_PONTOS: dict[str, tuple[float, str]] = dict(GEO.gata_pontos)
GATA_LONGE = 220.0  # base 1920: mais longe que isso da Condessa, a gata "não está perto"
GATA_LONGE_S = 45.0  # a Condessa parada longe dela esse tempo: a gata sai e reaparece perto
GATA_SURGE_S = 6.0  # a Condessa parada no ponto novo esse tempo: a gata aparece
GATA_TROCA_S = 3.0  # (borda "esquerda") a Condessa parada no outro andar esse tempo: a gata sai pela borda
GATA_VEL = 45.0  # base 1920 por segundo andando (o ciclo ``gato-andar``: 4 quadros de 160 ms)
FOGO_PASSOS = 4
FOGO_PASSO_S = 0.4

CONDESSA_DIR = palco.IMAGES / "condessa"
GATO_JSON = CONDESSA_DIR / "gato" / "gato-sheet.json"
#: quadros extras da gata que só existem com o Pikachu (gerados junto da folha dele, fora do repositório)
GATO_EXTRA_JSON = (Path(os.environ.get("MAGI_PIKACHU_DIR", Path.home() / ".local/share/magi/pikachu"))
                   / "gata-extra-sheet.json")


def disp(x: float, y: float, s: float, origem: tuple[float, float]) -> tuple[int, int]:
    """Ponto da base 1920 → pixel inteiro do dispositivo (meio para cima: o ``round`` do Python leva .5 ao
    par e, com deslocamento ímpar do parallax, deixava o sprite 1 px fora)."""
    return math.floor(x * s + origem[0] + 0.5), math.floor(y * s + origem[1] + 0.5)


def rect_base(r: QRect, s: float, origem: tuple[float, float]) -> QRectF:
    ox, oy = origem
    return QRectF((r.x() - ox) / s, (r.y() - oy) / s, r.width() / s, r.height() / s)


def _desenhar(p: QPainter, img: QImage, dst: QRect) -> None:
    """Cola ``img`` em ``dst`` (dispositivo; k×k por pixel, sem suavizar). Painter sem transformação."""
    if dst.width() == img.width() and dst.height() == img.height():
        p.drawImage(dst.topLeft(), img)
    else:
        p.drawImage(dst, img)


def _sem_transformar(p: QPainter):
    t = p.worldTransform()
    s = t.m11() or 1.0
    p.save()
    p.resetTransform()
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    return s, (t.dx(), t.dy())


# ---------------------------------------------------------------- a frente do piso (santuário)

_FRENTES: dict[tuple, tuple[QImage, QRect] | None] = {}


def frente_no_dispositivo(fr: Frente, s: float) -> tuple[QImage, QRect] | None:
    """A ``Frente`` reamostrada para a escala ``s`` como as camadas do santuário
    (``santuario.no_dispositivo``: a tela de referência inteira para o tamanho do dispositivo, vizinho mais
    próximo se a escala é inteira, suave se não é), para casar pixel a pixel com o ambiente. Devolve
    (imagem, retângulo no dispositivo sem a origem) só do pedaço dela; ``None`` sem a imagem. Memorizada
    por imagem e tamanho."""
    tw, th = round(palco.BASE_W * s), round(palco.BASE_H * s)
    chave = (fr, tw, th)
    if chave in _FRENTES:
        return _FRENTES[chave]
    img = QImage(str(palco.IMAGES / fr.imagem))
    out = None
    if not img.isNull():
        img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        rw, rh = round(palco.BASE_W / fr.k), round(palco.BASE_H / fr.k)  # a tela de referência das camadas
        rx, ry = round(fr.x / fr.k), round(fr.y / fr.k)
        if (tw, th) == (rw, rh):
            out = img, QRect(rx, ry, img.width(), img.height())
        else:
            tela = QImage(rw, rh, QImage.Format.Format_ARGB32_Premultiplied)
            tela.fill(Qt.GlobalColor.transparent)
            q = QPainter(tela)
            q.drawImage(rx, ry, img)
            q.end()
            f = tw / rw
            tm = Qt.TransformationMode
            inteiro = f >= 1 and f.is_integer() and th == rh * f
            modo = tm.FastTransformation if inteiro else tm.SmoothTransformation
            tela = tela.scaled(tw, th, Qt.AspectRatioMode.IgnoreAspectRatio, modo)
            x0, y0 = math.floor(rx * f), math.floor(ry * f)
            x1, y1 = math.ceil((rx + img.width()) * f), math.ceil((ry + img.height()) * f)
            r = QRect(x0, y0, x1 - x0, y1 - y0).intersected(tela.rect())
            out = tela.copy(r), r
    for k in [k for k in _FRENTES if k[0] == fr]:  # uma por frente: só o tamanho atual
        del _FRENTES[k]
    _FRENTES[chave] = out
    return out


def pintar_frente(p: QPainter, geo: Geometria, piso: str, dst: QRect, s: float,
                  origem: tuple[float, float], menos: QRect | None = None) -> None:
    """Pinta, por cima do que já está em ``dst`` (dispositivo; painter sem transformação), só o pedaço da
    frente do ``piso`` (``geo.frentes``) que cai sobre ``dst``, fora de ``menos`` (o retângulo de quem vai
    pintar a mesma frente depois: a borda semitransparente dela não pode ser pintada duas vezes). Sem frente
    no piso, nada."""
    fr = geo.frentes.get(piso)
    if fr is None:
        return
    fd = frente_no_dispositivo(fr, s)
    if fd is None:
        return
    img, r = fd
    r = r.translated(round(origem[0]), round(origem[1]))
    area = QRegion(r.intersected(dst))
    if menos is not None:
        area -= QRegion(menos)
    for q in area:
        p.drawImage(q.topLeft(), img, q.translated(-r.topLeft()))


# ---------------------------------------------------------------- fogueira


# ---------------------------------------------------------------- itens na grade da arte


#: célula da arte na base 1920 (480 na largura: a mesma de ``cenario_ceu``: 4 px em 1920, 5,33 em 2560)
CEL = GEO.grade.cel
ITENS_JSON = CONDESSA_DIR / "cenario" / "itens.json"


def cel_x(i: int, geo: Geometria = GEO) -> float:
    return geo.grade.x(i)


def cel_y(j: int, geo: Geometria = GEO) -> float:
    return geo.grade.y(j)


def celula_do_ponto(ponto: str, geo: Geometria = GEO) -> tuple[int, int]:
    """(coluna, linha) da célula da arte onde fica o ponto: a coluna mais perto do x dele e a linha que
    contém o chão (a linha 0 dos itens: o pé de sombra fica nela)."""
    return geo.celula_do_ponto(ponto)


class Itens:
    """Os itens de ``images/condessa/cenario/`` (``hud/tools/condessa_cenario_estilo.py``): cada quadro em
    resolução de célula. ``dispositivo`` devolve o quadro colado na grade da arte (cada célula entre as
    bordas arredondadas ao pixel, as mesmas do fundo), com o véu da frente e a graduação da hora da
    camada da frente (``cenario_ceu.graduar``), memorizado."""

    def __init__(self, json_path: Path = ITENS_JSON, geo: Geometria = GEO,
                 cantos: dict[str, tuple[int, int]] | None = None) -> None:
        """``cantos``: item → canto em células relativo ao ponto, no lugar do ``canto_cel`` do json (o
        braseiro do santuário usa a chama e a luz da fogueira em outro lugar)."""
        import numpy as np

        from .folhas import _qimage_np
        d = json.loads(Path(json_path).read_text(encoding="utf-8"))
        img = QImage(str(Path(json_path).parent / d["imagem"]))
        if img.isNull():
            raise FileNotFoundError(d["imagem"])
        a = _qimage_np(img)  # BGRA premultiplicado
        self.meta = d["itens"]
        self.quadros: dict[str, list] = {}
        for nome, it in self.meta.items():
            w, h, y = it["w"], it["h"], it["y"]
            self.quadros[nome] = [np.ascontiguousarray(a[y:y + h, q * w:(q + 1) * w])
                                  for q in range(it["quadros"])]
            it["ciclo"] = sum(it["ms"])
            if cantos and nome in cantos:
                it["canto_cel"] = list(cantos[nome])
        self.geo = geo
        self._cache: dict[tuple, QImage] = {}

    def indice(self, nome: str, ms: float) -> int:
        it = self.meta[nome]
        t = ms % it["ciclo"]
        for i, d in enumerate(it["ms"]):
            if t < d:
                return i
            t -= d
        return len(it["ms"]) - 1

    def proximo(self, nome: str, ms: float) -> float:
        it = self.meta[nome]
        t, base, acc = ms % it["ciclo"], ms - ms % it["ciclo"], 0
        for d in it["ms"]:
            acc += d
            if t < acc:
                return base + acc
        return base + it["ciclo"]

    def celulas(self, nome: str, ponto: str) -> tuple[int, int, int, int]:
        """(i0, j0, w, h): as células do item no palco."""
        it = self.meta[nome]
        ip, jp = self.geo.celula_do_ponto(ponto)
        return ip + it["canto_cel"][0], jp + it["canto_cel"][1], it["w"], it["h"]

    def rect(self, nome: str, ponto: str, s: float, o: tuple[float, float]) -> QRect:
        i0, j0, w, h = self.celulas(nome, ponto)
        g = self.geo.grade
        x0, y0 = round(g.x(i0) * s + o[0]), round(g.y(j0) * s + o[1])
        return QRect(x0, y0, round(g.x(i0 + w) * s + o[0]) - x0, round(g.y(j0 + h) * s + o[1]) - y0)

    def dispositivo(self, nome: str, q: int, ponto: str, s: float, o: tuple[float, float], sky,
                    nivel: int = FOGO_PASSOS, graduar: bool = True) -> QImage:
        """O quadro ``q`` colado na grade (imagem do tamanho de ``rect``). ``nivel`` < ``FOGO_PASSOS``: só
        essa fração das células (Bayer 4×4 por célula: acendendo/apagando)."""
        chave = (nome, q, ponto, s, o, None if sky is None or not graduar else tuple(sky.key), nivel)
        im = self._cache.get(chave)
        if im is not None:
            return im
        import numpy as np

        from .folhas import BAYER4, _np_qimage
        cel = self.quadros[nome][q].copy()
        if nivel < FOGO_PASSOS:
            h, w = cel.shape[:2]
            i0, j0, _, _ = self.celulas(nome, ponto)
            lim = (BAYER4[((np.arange(h) + j0) % 4)[:, None], ((np.arange(w) + i0) % 4)[None, :]] + 0.5) / 16
            cel[lim >= nivel / FOGO_PASSOS] = 0
        if graduar:
            cel = self._graduar(cel, sky)
        i0, j0, w, h = self.celulas(nome, ponto)
        g = self.geo.grade
        xs = [round(g.x(i0 + i) * s + o[0]) for i in range(w + 1)]
        ys = [round(g.y(j0 + j) * s + o[1]) for j in range(h + 1)]
        larg, alt = np.diff(xs), np.diff(ys)
        dev = np.repeat(np.repeat(cel, alt, axis=0), larg, axis=1)
        im = _np_qimage(dev)
        if len(self._cache) > 96:
            self._cache.clear()
        self._cache[chave] = im
        return im

    @staticmethod
    def _graduar(cel, sky):
        """O véu da frente (só onde é opaco) e a graduação da hora da camada da frente, nas células."""
        import numpy as np

        from .folhas import _np_qimage, _qimage_np
        v, a = QColor(palco.VEU_FRENTE[0]), palco.VEU_FRENTE[1]
        out = cel.copy()
        op = out[..., 3] == 255
        for ch, comp in ((0, v.blue()), (1, v.green()), (2, v.red())):  # BGRA
            canal = out[..., ch].astype(np.float32)
            out[..., ch] = np.where(op, np.round(canal * (1 - a) + comp * a), canal).astype(np.uint8)
        mod = palco.cenario_mod("cenario_ceu")
        if sky is None or mod is None or not hasattr(mod, "graduar"):
            return out
        pm = mod.graduar("frente", QPixmap.fromImage(_np_qimage(out)), sky)
        return _qimage_np(pm.toImage())


class Fogueira:
    """A fogueira no ponto dela (``geo.itens["fogueira"]``): luz (screen, na grade) + base + chama (na
    grade, graduadas). Liga/desliga por ``ator.fogo_aceso``, em ``FOGO_PASSOS`` degraus pontilhados por
    célula."""

    camada = "frente"

    def __init__(self, ator, itens: Itens, ponto: str | None = None) -> None:
        self.ator, self.itens = ator, itens
        self.ponto = ponto or itens.geo.itens["fogueira"]
        self.nivel = 0  # 0 = apagada .. FOGO_PASSOS = acesa
        self._prox_nivel = 0.0
        self._visto: tuple | None = None
        self._ms = 0.0
        self.sky = None

    def luz_disp(self, s, origem) -> QRect:
        return self.itens.rect("fogueira_luz", self.ponto, s, origem)

    def luz_imagem(self, s, origem) -> QImage:
        q = self.itens.indice("fogueira_luz", self._ms)
        return self.itens.dispositivo("fogueira_luz", q, self.ponto, s, origem, None, graduar=False)

    @property
    def visivel(self) -> bool:
        return self.nivel > 0

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        self._ms, self.sky = mono * 1000.0, sky
        alvo = FOGO_PASSOS if getattr(self.ator, "fogo_aceso", False) else 0
        prazo = mono + 5.0
        if self.nivel != alvo:
            if mono >= self._prox_nivel:
                self.nivel += 1 if alvo > self.nivel else -1
                self._prox_nivel = mono + FOGO_PASSO_S
            prazo = min(prazo, self._prox_nivel)
        it = self.itens
        if self.nivel > 0:
            prox = min(it.proximo("fogueira_chama", self._ms), it.proximo("fogueira_luz", self._ms))
            prazo = min(prazo, prox / 1000.0)
            visto = (self.nivel, it.indice("fogueira_chama", self._ms), it.indice("fogueira_luz", self._ms),
                     None if sky is None else tuple(sky.key))
        else:
            visto = (0,)
        mudou = visto != self._visto
        self._visto = visto
        return mudou, prazo

    def rects(self) -> list[QRectF]:
        if self.nivel <= 0 and self._visto in (None, (0,)):
            return []
        s, o = self.ator.escala_atual
        r = self.luz_disp(s, o)
        for nome in ("fogueira_base", "fogueira_chama", "fogueira_frente"):
            r = r.united(self.itens.rect(nome, self.ponto, s, o))
        return [rect_base(r, s, o)]

    def paint(self, p: QPainter, mono: float, sky) -> None:
        if self.nivel <= 0:
            return
        s, o = _sem_transformar(p)
        it, n = self.itens, self.nivel
        # a luz no chão (screen), a base (a luz do fogo nela está na paleta: as faces de dentro quentes;
        # a luz por cima apagaria o contorno) e a chama
        for nome in ("luz", "fogueira_base", "fogueira_chama", "fogueira_frente"):
            if nome == "luz":
                p.setOpacity(n / FOGO_PASSOS)
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
                p.drawImage(self.luz_disp(s, o).topLeft(), self.luz_imagem(s, o))
                p.setOpacity(1.0)
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
                continue
            q = it.indice(nome, self._ms) if it.meta[nome]["quadros"] > 1 else 0
            img = it.dispositivo(nome, q, self.ponto, s, o, sky, n, graduar=not it.meta[nome].get("emissivo"))
            p.drawImage(it.rect(nome, self.ponto, s, o).topLeft(), img)
        p.restore()


class Braseiro(Fogueira):
    """O braseiro do santuário (C3), pintado **depois dela**: os pés dele (y ≈ 986 QHD) ficam mais perto de
    nós que os dela (975), então quando ela passa por ele, passa atrás. Nesta ordem:

    - à noite, a luz do fogo (*screen*, a da fogueira), que também cai nela e nos pets já pintados (faz o
      papel da ``LuzNela``);
    - a bacia (``braseiro.png``, sempre; reamostrada como as camadas);
    - à noite, a chama (os 8 quadros da fogueira, na grade, sobre o carvão) e, por cima da base dela, a
      faixa da frente da bacia (``braseiro-frente.png``).

    Liga e desliga como a fogueira (``ator.fogo_aceso``)."""

    camada = "cima"

    def __init__(self, ator, itens: Itens, ponto: str, bacia: Frente, frente: Frente | None) -> None:
        super().__init__(ator, itens, ponto)
        self.bacia, self.frente = bacia, frente

    @staticmethod
    def _disp(fr: Frente | None, s, o) -> tuple[QImage, QRect] | None:
        fd = None if fr is None else frente_no_dispositivo(fr, s)
        if fd is None:
            return None
        return fd[0], fd[1].translated(round(o[0]), round(o[1]))

    def rects(self) -> list[QRectF]:
        s, o = self.ator.escala_atual
        bd = self._disp(self.bacia, s, o)
        r = bd[1] if bd is not None else QRect()
        if self.nivel > 0 or self._visto not in (None, (0,)):
            r = r.united(self.luz_disp(s, o)).united(self.itens.rect("fogueira_chama", self.ponto, s, o))
        return [] if r.isEmpty() else [rect_base(r, s, o)]

    def paint(self, p: QPainter, mono: float, sky) -> None:
        s, o = _sem_transformar(p)
        try:
            it, n = self.itens, self.nivel
            if n > 0:
                p.setOpacity(n / FOGO_PASSOS)
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
                p.drawImage(self.luz_disp(s, o).topLeft(), self.luz_imagem(s, o))
                p.setOpacity(1.0)
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            bd = self._disp(self.bacia, s, o)
            if bd is not None:
                p.drawImage(bd[1].topLeft(), bd[0])
            if n <= 0:
                return
            q = it.indice("fogueira_chama", self._ms)
            chama = it.rect("fogueira_chama", self.ponto, s, o)
            p.drawImage(chama.topLeft(), it.dispositivo("fogueira_chama", q, self.ponto, s, o, sky, n,
                                                        graduar=False))
            fd = self._disp(self.frente, s, o)
            if fd is not None:
                img, r = fd
                area = r.intersected(chama)
                if not area.isEmpty():
                    p.drawImage(area.topLeft(), img, area.translated(-r.topLeft()))
        finally:
            p.restore()


def braseiro_cantos(geo: Geometria, ponto: str, chama: tuple[float, float],
                    meta: dict) -> dict[str, tuple[int, int]]:
    """Os cantos (em células, relativos ao ``ponto``) da chama e da luz da fogueira no braseiro: a chama
    centrada em ``chama`` (x do centro, y da base; base 1920) e a luz na mesma relação com a chama que na
    fogueira do palco (``meta``: os itens do ``itens.json``)."""
    g = geo.grade
    ch, luz = meta["fogueira_chama"], meta["fogueira_luz"]
    i0 = round((chama[0] - g.x0) / g.cel - ch["w"] / 2)
    j0 = round((chama[1] - g.y0) / g.cel) - ch["h"]
    di = luz["canto_cel"][0] - ch["canto_cel"][0]
    dj = luz["canto_cel"][1] - ch["canto_cel"][1]
    ip, jp = geo.celula_do_ponto(ponto)
    return {"fogueira_chama": (i0 - ip, j0 - jp), "fogueira_luz": (i0 + di - ip, j0 + dj - jp)}


class LuzNela:
    """A luz da fogueira por cima da Condessa, recortada pela silhueta do quadro atual (camada "cima")."""

    camada = "cima"

    def __init__(self, ator, fogueira: Fogueira) -> None:
        self.ator, self.fogueira = ator, fogueira

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        return False, mono + 60.0  # quem repinta é a fogueira (o retângulo dela cobre este)

    def _area(self, s, o) -> QRect:
        if not self.fogueira.visivel:
            return QRect()
        return self.fogueira.luz_disp(s, o).intersected(self.ator.rect_dispositivo(s, o))

    def rects(self) -> list[QRectF]:
        s, o = self.ator.escala_atual
        a = self._area(s, o)
        return [] if a.isEmpty() else [rect_base(a, s, o)]

    def paint(self, p: QPainter, mono: float, sky) -> None:
        s, o = _sem_transformar(p)
        try:
            area = self._area(s, o)
            if area.isEmpty():
                return
            luz_r = self.fogueira.luz_disp(s, o)
            ela_r = self.ator.rect_dispositivo(s, o)
            tmp = QImage(area.size(), QImage.Format.Format_ARGB32_Premultiplied)
            tmp.fill(Qt.GlobalColor.transparent)
            q = QPainter(tmp)
            q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
            q.setOpacity(self.fogueira.nivel / FOGO_PASSOS)
            q.drawImage(luz_r.topLeft() - area.topLeft(), self.fogueira.luz_imagem(s, o))
            q.setOpacity(1.0)
            q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
            _desenhar(q, self.ator.imagem_atual(), ela_r.translated(-area.topLeft()))
            q.end()
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
            p.drawImage(area.topLeft(), tmp)
        finally:
            p.restore()


class Peca:
    """Um item fixo do cenário num ponto (o pedestal do parapeito): ``camada`` "frente" (atrás dela, o
    tampo) ou "cima" (na frente dela, o fuste); na grade e graduado pela hora como a frente."""

    def __init__(self, ator, itens: Itens, nome: str, ponto: str) -> None:
        self.ator, self.itens, self.nome, self.ponto = ator, itens, nome, ponto
        self.camada = itens.meta[nome]["camada"]
        self._sky_visto = None

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        k = None if sky is None else tuple(sky.key)
        mudou = k != self._sky_visto and self._sky_visto is not None
        self._sky_visto = k
        return mudou, mono + 60.0

    def disp(self, s, o) -> QRect:
        return self.itens.rect(self.nome, self.ponto, s, o)

    def rects(self) -> list[QRectF]:
        s, o = self.ator.escala_atual
        return [rect_base(self.disp(s, o), s, o)]

    def paint(self, p: QPainter, mono: float, sky) -> None:
        s, o = _sem_transformar(p)
        p.drawImage(self.disp(s, o).topLeft(), self.itens.dispositivo(self.nome, 0, self.ponto, s, o, sky))
        p.restore()


# ---------------------------------------------------------------- a gata


def _folha_gato(json_path: Path, extra_json: Path | None = None) -> tuple[Folha, dict[str, Regra], set[str]]:
    m = Montador()
    m.add_folha(json_path, "")
    T = m.tag
    em_pe = T("gato-andar-comecar")[0]  # EM PÉ (entrada do sentar)
    em_pe_l = T("gato-levantar")[-1]  # em pé depois do levantar/espreguiçar (a pata da frente adiante)
    m.add_tag("gato:sentado", T("gato-sentado"))
    m.add_tag("gato:deitado", T("gato-deitado"))
    m.add_tag("gato:dormindo", T("gato-dormindo"))
    m.add_tag("gato:em-pe", [com_dur(em_pe, 1000)])
    m.add_tag("gato:em-pe-l", [com_dur(em_pe_l, 1000)])
    m.add_tag("gato:fora", [VAZIO])
    for t in ("sentar", "levantar", "deitar", "erguer", "enrolar", "acordar"):
        m.add_tag(f"gato:{t}", T(f"gato-{t}"))
    esp = T("gato-espreguicar")
    # sair: a pata da frente volta (dissolve curto entre as duas poses em pé), espreguiça e some
    m.add_tag("gato:sair", ponte(em_pe_l, esp[0], 2, 80) + esp + ponte(esp[-1], VAZIO, FOGO_PASSOS - 1, 120))
    m.add_tag("gato:entrar", ponte(VAZIO, em_pe, FOGO_PASSOS - 1, 120))
    # (C5) andar até a borda esquerda e entrar por ela: a folha anda para a esquerda; à direita, o espelho
    andar, comecar, parar = T("gato-andar"), T("gato-andar-comecar"), T("gato-andar-parar")
    m.add_tag("gato:andar", andar)
    m.add_tag("gato:andar-d", [espelhar(q) for q in andar])
    m.add_tag("gato:partir", ponte(em_pe_l, comecar[0], 2, 80) + comecar)
    m.add_tag("gato:chegar-d", [espelhar(q) for q in parar] + ponte(espelhar(parar[-1]), em_pe, 2, 80))
    regras = {
        "gato:sentar": Regra(de={"gato:em-pe": "gato:sentado"}, quadro_entrada=0, quadro_saida=0),
        "gato:levantar": Regra(de={"gato:sentado": "gato:em-pe-l"}, quadro_entrada=0, quadro_saida=0),
        "gato:deitar": Regra(de={"gato:sentado": "gato:deitado"}, quadro_entrada=0, quadro_saida=0),
        "gato:erguer": Regra(de={"gato:deitado": "gato:sentado"}, quadro_entrada=0, quadro_saida=0),
        "gato:enrolar": Regra(de={"gato:deitado": "gato:dormindo"}, quadro_entrada=0, quadro_saida=0),
        "gato:acordar": Regra(de={"gato:dormindo": "gato:deitado"}, quadro_entrada=0, quadro_saida=0),
        "gato:sair": Regra(de={"gato:em-pe-l": "gato:fora"}, quadro_entrada=0, quadro_saida=0),
        "gato:entrar": Regra(de={"gato:fora": "gato:em-pe"}, quadro_entrada=0, quadro_saida=0),
        "gato:partir": Regra(de={"gato:em-pe-l": "gato:andar"}, quadro_entrada=0, quadro_saida=0),
        "gato:chegar-d": Regra(de={"gato:andar-d": "gato:em-pe"}, quadro_entrada=0, quadro_saida=0),
    }
    loops = {"gato:sentado", "gato:deitado", "gato:dormindo", "gato:em-pe", "gato:em-pe-l", "gato:fora",
             "gato:andar", "gato:andar-d"}
    # a desconfiança do Pikachu (folha ao lado da dele, fora do repositório): sentada → arrepia/chia → senta
    extra = GATO_EXTRA_JSON if extra_json is None else extra_json
    if extra.exists():
        try:
            m.add_folha(extra, "extra:")
            sentado = T("gato-sentado")[0]
            arrepio = T("extra:gato-desconfiar")
            m.add_tag("gato:desconfiar", ponte(sentado, arrepio[0], 2, 70) + arrepio
                      + ponte(arrepio[-1], sentado, 2, 90))
        except (OSError, KeyError, ValueError) as e:
            log.warning("gata: folha extra desligada: %s", e)
    return m.folha(), regras, loops


class Gata:
    """A gata Ayanami: segundo ator do palco (um ``palco.Elemento``). Ver o docstring do módulo."""

    def __init__(self, ator, json_path: Path = GATO_JSON, rng: random.Random | None = None,
                 geo: Geometria = GEO) -> None:
        self.ator = ator
        self.geo = geo
        self.rng = rng or random.Random()
        self.folha, regras, self.loops = _folha_gato(json_path)
        self.quadros = Quadros(self.folha, cache=24)
        self.player = Player(self.folha, regras=regras, loop_inicial="gato:sentado")
        self.player.iniciar(0.0)
        self.x, self.piso = geo.gata_pontos[geo.casa]
        #: por onde ela sai e entra (palco antigo: o dissolve; santuário: a borda esquerda, C5)
        self.borda = geo.bordas.get("gata", Borda("dissolve"))
        self._alvo_x: float | None = None  # andando até aqui (no piso em que está)
        self._pela_borda = False  # levantando para sair pela borda (troca de andar)
        self._fora_pela_borda = False  # saiu pela borda: volta entrando por ela
        self._t_mono: float | None = None
        self._iniciado = False
        self._prox = 0.0  # próxima decisão do cérebro
        self._longe_desde: float | None = None
        self._ponto_dela: tuple | None = None
        self._ponto_desde = 0.0
        self._visto: tuple | None = None
        self._rect_antes: QRectF | None = None
        self._rects: list[QRectF] = []
        self._t_ms: float | None = None

    # -- camada: atrás dela no mesmo piso; na frente se estiver num piso mais baixo (mais perto)
    @property
    def camada(self) -> str:
        _, piso_dela = self.ator.posicao
        pisos = self.geo.pisos
        return "cima" if pisos[self.piso] > pisos[piso_dela] + 0.5 else "frente"

    @property
    def estado(self) -> str:
        return self.player.loop_final

    def _ir(self, loop: str) -> None:
        p = self.player
        for t in p.caminho(p.loop_final, loop) or []:
            p.pedir(t)

    def _noite(self) -> bool:
        d = getattr(self.ator, "diretor", None)
        return bool(getattr(d, "noite", False))

    def desconfiar(self) -> bool:
        """O Pikachu chegou: sentada (e livre), ela arrepia, chia e senta de novo. Dormindo, nem liga."""
        p = self.player
        if p.ocupado() or p.loop_final != "gato:sentado" or not p.tem("gato:desconfiar"):
            return False
        ms = (self._t_ms or 0.0)
        p.tocar("gato:desconfiar", ms, loop=False, destino="gato:sentado")
        self._prox = max(self._prox, ms / 1000.0 + 20)
        return True

    @property
    def _esquerda(self) -> bool:
        return self.borda.tipo == "esquerda" and self.borda.x is not None

    @property
    def andando(self) -> bool:
        return self._alvo_x is not None

    def _mover(self, mono: float, dt: float) -> None:
        """Anda até ``_alvo_x``: na borda some (atrás dos painéis); no lugar dela para e fica em pé."""
        p = self.player
        if self._alvo_x is None or p.ocupado():
            return
        passo, alvo = GATA_VEL * dt, self._alvo_x
        if abs(alvo - self.x) > passo:
            self.x += passo if alvo > self.x else -passo
            return
        self.x, self._alvo_x = alvo, None
        ms = mono * 1000.0
        if p.loop_final == "gato:andar-d":  # entrou: para, fica em pé (e o cérebro senta)
            p.tocar("gato:chegar-d", ms, loop=False, destino="gato:em-pe")
            self._prox = mono
        else:  # na borda: atrás dos painéis
            p.tocar("gato:fora", ms, loop=True)
            self._fora_pela_borda = True

    def _livre(self, alvo: tuple[float, str]) -> tuple[float, str]:
        """(vagas, Q3) onde ela para: o ``alvo`` ou a borda livre mais perto, fora dos itens do piso e da
        Condessa (se estiver no mesmo piso). Nos pontos da tabela (``Geometria.validar``) é o próprio alvo."""
        x, piso = alvo
        x_dela, piso_dela = self.ator.posicao
        outros = (self.geo.faixa("ela", x_dela, self.ator.lugar),) if piso_dela == piso else ()
        return self.geo.vaga_livre("gata", x, piso, outros), piso

    def _cerebro(self, mono: float) -> None:
        p = self.player
        if p.ocupado() or self._alvo_x is not None:
            return
        x_dela, piso_dela = self.ator.posicao
        lugar = self.ator.lugar
        estado = p.loop_final
        # onde ela está parada (para saber há quanto tempo)
        chave = (lugar, round(x_dela), piso_dela)
        if chave != self._ponto_dela:
            self._ponto_dela, self._ponto_desde = chave, mono
        parada_ha = mono - self._ponto_desde if lugar is not None else 0.0
        gp = self.geo.gata_pontos
        ms = mono * 1000.0
        if estado == "gato:fora":  # some e reaparece no lugar (dissolve), ou entra pela borda esquerda
            if lugar in gp and parada_ha >= GATA_SURGE_S:
                alvo = self._livre(gp[lugar])
                if self._esquerda and (self._fora_pela_borda or alvo[1] != self.piso):
                    self.x, self.piso, self._alvo_x = self.borda.x, alvo[1], alvo[0]
                    self._fora_pela_borda = False
                    p.tocar("gato:andar-d", ms, loop=True)
                    return
                self.x, self.piso = alvo
                self._ir("gato:sentado")  # entrar → em pé → sentar
                self._prox = mono + self.rng.uniform(30, 90)
            return
        if self._pela_borda:  # (borda "esquerda") de pé: começa a andar até a borda
            if estado == "gato:em-pe-l":
                self._pela_borda = False
                self._alvo_x = self.borda.x
                p.tocar("gato:partir", ms, loop=False, destino="gato:andar")
            else:
                self._ir("gato:em-pe-l")
            return
        if (self._esquerda and lugar in gp and gp[lugar][1] != self.piso and piso_dela != self.piso
                and parada_ha >= GATA_TROCA_S):
            # ela trocou de andar (pela escada): a gata sai pela esquerda e entra pela esquerda do outro
            self._pela_borda, self._longe_desde = True, None
            self._ir("gato:em-pe-l")  # (acorda, ergue,) levanta
            return
        longe = piso_dela != self.piso or abs(x_dela - self.x) > GATA_LONGE
        if longe and lugar is not None and lugar in gp and self._livre(gp[lugar]) != (self.x, self.piso):
            if self._longe_desde is None:
                self._longe_desde = mono
            if mono - self._longe_desde >= GATA_LONGE_S:
                self._longe_desde = None
                self._ir("gato:fora")  # (acorda, ergue,) levanta, espreguiça e some
                return
        else:
            self._longe_desde = None
        if mono < self._prox:
            return
        noite, r = self._noite(), self.rng.random()
        if estado == "gato:sentado":
            if r < (0.6 if noite else 0.35):
                self._ir("gato:deitado")
            self._prox = mono + self.rng.uniform(40, 120)
        elif estado == "gato:deitado":
            if r < (0.7 if noite else 0.3):
                self._ir("gato:dormindo")
            elif r < 0.85:
                self._ir("gato:sentado")
            self._prox = mono + self.rng.uniform(60, 180)
        elif estado == "gato:dormindo":
            if not noite or r < 0.15:
                self._ir("gato:deitado")
            self._prox = mono + self.rng.uniform(120, 360) * (2 if noite else 1)
        elif estado in ("gato:em-pe", "gato:em-pe-l"):
            self._ir("gato:sentado" if estado == "gato:em-pe" else "gato:fora")
            self._prox = mono + 5

    # -- palco.Elemento
    def disp(self, s, o) -> QRect:
        k = self.ator.escala_inteira(s)
        q = self.folha.quadros[self.player.indice]
        px, py = disp(self.x, self.geo.pisos[self.piso], s, o)
        return QRect(px - q.ref[0] * k, py - q.ref[1] * k, q.w * k, q.h * k)

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        ms = mono * 1000.0
        self._t_ms = ms
        dt = 0.0 if self._t_mono is None else max(0.0, min(0.5, mono - self._t_mono))
        self._t_mono = mono
        if not self._iniciado:
            self._iniciado = True
            self.player.iniciar(ms)
            self._prox = mono + self.rng.uniform(30, 90)
        self._cerebro(mono)
        self._mover(mono, dt)
        self.player.avancar(ms)
        s, o = self.ator.escala_atual
        r = rect_base(self.disp(s, o), s, o)
        visto = (self.player.indice, round(self.x, 2), self.piso)
        mudou = visto != self._visto
        self._visto = visto
        self._rects = [r] if self._rect_antes is None or self._rect_antes == r else [self._rect_antes, r]
        self._rect_antes = r
        prazo = min(self.player.proximo_ms() / 1000.0, mono + 1.0)
        if self._alvo_x is not None:
            prazo = min(prazo, mono + 1 / 30)  # andando: ~30 quadros por segundo de posição
        return mudou, prazo

    def rects(self) -> list[QRectF]:
        if self._rects:
            return list(self._rects)
        s, o = self.ator.escala_atual
        return [rect_base(self.disp(s, o), s, o)]

    def paint(self, p: QPainter, mono: float, sky) -> None:
        s, o = _sem_transformar(p)
        dst = self.disp(s, o)
        _desenhar(p, self.quadros.imagem(self.player.indice), dst)
        # no santuário, o guarda-corpo de cima; atrás dela no mesmo piso, o pedaço sob ela fica para ela
        if self.piso in self.geo.frentes:
            _, piso_dela = self.ator.posicao
            menos = (self.ator.rect_dispositivo(s, o) if piso_dela == self.piso and self.camada == "frente"
                     else None)
            pintar_frente(p, self.geo, self.piso, dst, s, o, menos)
        p.restore()


# ---------------------------------------------------------------- criação


def _imagens_braseiro() -> tuple[Frente, Frente | None] | None:
    """A bacia (``images/santuario/braseiro.png``) e a faixa da frente dela (``braseiro-frente.png``) como
    ``Frente``, cada uma no lugar dela (``santuario_pontos.BRASEIRO_XY`` / ``BRASEIRO_BORDA_Y``, px QHD).
    ``None`` sem a bacia."""
    from . import santuario_pontos as sp
    pasta = palco.IMAGES / "santuario"
    if not (pasta / "braseiro.png").exists():
        return None
    x, y = sp.base(sp.BRASEIRO_XY[0]), sp.base(sp.BRASEIRO_XY[1])
    bacia = Frente("santuario/braseiro.png", x, y, sp.BASE_K)
    frente = (Frente("santuario/braseiro-frente.png", x, sp.base(sp.BRASEIRO_BORDA_Y), sp.BASE_K)
              if (pasta / "braseiro-frente.png").exists() else None)
    return bacia, frente


def criar(ator, geo: Geometria | None = None) -> list:
    """Os elementos dos pontos novos (cada um só se a arte dele estiver lá), na geometria ``geo`` (``None``
    = a do ator, ou o palco antigo)."""
    geo = geo or getattr(ator, "geo", None) or GEO
    out: list = []
    itens = None
    cantos = None
    if ITENS_JSON.exists():
        try:
            if "braseiro" in geo.itens:
                from . import santuario_pontos as sp
                meta = json.loads(ITENS_JSON.read_text(encoding="utf-8"))["itens"]
                cx, cy = sp.BRASEIRO_CHAMA
                cantos = braseiro_cantos(geo, geo.itens["braseiro"], (sp.base(cx), sp.base(cy)), meta)
            itens = Itens(geo=geo, cantos=cantos)
        except (OSError, KeyError, ValueError) as e:
            log.warning("itens do cenário da Condessa desligados: %s", e)
    fogueira = None
    tags = getattr(ator, "folha", None).tags
    if itens is not None and "fogueira:sentar" in tags:
        if "braseiro" in geo.itens:
            imgs = _imagens_braseiro()
            if imgs is not None:
                fogueira = Braseiro(ator, itens, geo.itens["braseiro"], *imgs)
        elif "fogueira" in geo.itens:
            fogueira = Fogueira(ator, itens)
        if fogueira is not None:
            out.append(fogueira)
    if itens is not None and "terreno:chegar" in ator.folha.tags:
        for nome in ("parapeito_tampo", "parapeito_pilar"):
            if nome in itens.meta and nome in geo.itens:
                out.append(Peca(ator, itens, nome, geo.itens[nome]))
    gata = None
    if GATO_JSON.exists():
        try:
            gata = Gata(ator, geo=geo)
            out.insert(0, gata)
        except (OSError, KeyError, ValueError) as e:
            log.warning("gata desligada: %s", e)
    from . import pikachu  # com emulador Nintendo aberto (a folha fica fora do repositório)

    pk = pikachu.criar(ator, gata, geo=geo)
    if pk is not None:
        out.insert(1 if gata is not None else 0, pk)
    from . import pets_witcher  # (W4) corvo e lobo com o medalhão do Witcher (folhas fora do repositório)

    for i, pet in enumerate(pets_witcher.criar(ator, gata, geo=geo)):
        out.insert((1 if gata is not None else 0) + (pk is not None) + i, pet)
    if fogueira is not None and not isinstance(fogueira, Braseiro):  # o braseiro já pinta a luz depois dela
        out.append(LuzNela(ator, fogueira))
    return out


__all__ = ["ARTE_K", "BASTIDOR", "B_PES", "Braseiro", "CEL", "Fogueira", "GATA_PONTOS", "GEO", "Gata",
           "Itens", "LuzNela", "PISOS", "PONTOS", "Peca", "arte_base", "base_arte", "cel_x", "cel_y",
           "celula_do_ponto", "criar", "disp", "frente_no_dispositivo", "pintar_frente", "rect_base"]
