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

import numpy as np
from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap, QRegion

from . import carinho, palco
from . import geometria as _geo
from .folhas import VAZIO, Montador, Quadros, com_dur, ponte
from .geometria import Borda, Frente, Geometria, ponto_na_trilha
from .pet_vivo import (
    Marcha,
    Passeio,
    PlayerSaidas,
    desvio_do_corpo,
    espelhar_no_corpo,
    fase_do_andar,
    ler_avanco,
    ler_marcha,
    ler_vida,
    parecidos,
    tags_da_marcha,
)
from .sprites import Folha, Regra
from .voo import QUADRO_S, Voo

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
#: (I10b) na escada de degraus do cenário, o tempo de cada degrau (o andar dela segue tocando)
GATA_DEGRAU_S = 0.32
GATA_VEL = 45.0  # base 1920 por segundo andando (só sem a folha de 8 fases: com ela, quem manda é o ``avanco``)
GATA_CEDE_S = 3.0  # (R12) a Condessa parada em cima dela esse tempo, sem licença pedida: ela cede sozinha
GATA_VOLTA_S = 300.0  # (D8) em casa esse tempo sem sair: a gata volta da vaga ``geo.gata_fica``
GATA_VOLTA_JOGADA_S = 5.0  # jogada longe da Condessa: senta e, passado esse tempo, volta andando
GIRO_PASSO = 6  # graus entre um desenho e outro do giro no ar
GATA_MEIO = 32  # px do sprite dos pés ao meio do corpo, em volta do qual ela gira no ar
GATA_SAIDA = 0.09  # sentada e deitada: de todo quadro que muda até isso (do 1º) ela já pode sair do loop
GATA_PARA = 0.2  # silhueta: o quadro do andar que muda até isso para o 1º do ``parar``
LICENCA_ESPERA_S = 8.0  # o quanto o diretor espera o caminho livre antes de desistir da ação
LICENCA_VALE_S = 45.0  # a licença pedida e não usada (ela não chegou ao ponto) caduca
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


#: a profundidade (0–1) do ``mapa-profundidade`` a partir da qual o quarto fica na frente do ninho: o terminal é
#: 0,75; o guarda-corpo de baixo, 0,44; o piso onde ele assenta, 0,69
PROF_FRENTE = 0.72


def cortar_profundidade(img: QImage, caixa: QRect) -> QImage:
    """``img`` (na ``caixa``, px QHD) sem o que o quarto do repositório põe na frente dela: o terminal. Vale na
    CPU e na GPU: o shader só tampa quem está atrás de 0,79 (ela digita na frente do terminal), então o ninho já
    vai recortado. O mapa: vermelho = profundidade, azul = piso. Sem ele, como veio."""
    from . import santuario
    from . import santuario_gpu as gpu

    mapa = QImage(str(santuario.SANTUARIO_DIR / "mapa-profundidade.png"))
    if mapa.isNull():
        return img
    m = mapa.copy(caixa.translated(-gpu.TEX[0], -gpu.TEX[1])).convertToFormat(QImage.Format.Format_RGB32)
    prof = np.frombuffer(m.constBits(), np.uint8).reshape(m.height(), m.bytesPerLine() // 4, 4) / 255.0
    out = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    a = np.frombuffer(out.bits(), np.uint8).reshape(out.height(), out.bytesPerLine() // 4, 4)[:, :out.width()]
    a[(prof[..., 2] >= PROF_FRENTE) & (prof[..., 0] <= 0.9)] = 0   # BGR na memória
    return out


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


def _andar_de_4(m: Montador, T, em_pe, em_pe_l) -> None:
    """O andar da folha de 4 quadros: partir, parar e virar por dissolve."""
    andar, comecar, parar = T("gato-andar"), T("gato-andar-comecar"), T("gato-andar-parar")
    m.add_tag("gato:andar", andar)
    desvio = desvio_do_corpo(andar)  # o espelho gira no meio do corpo (onda 0 do andar)

    def vira(qs):
        return [espelhar_no_corpo(q, desvio) for q in qs]

    m.add_tag("gato:andar-d", vira(andar))
    m.add_tag("gato:partir", ponte(em_pe_l, comecar[0], 2, 80) + comecar)
    m.add_tag("gato:chegar-d", vira(parar) + ponte(vira(parar)[-1], em_pe, 2, 80))
    # (condessa-rotinas, M2) de um x a outro no mesmo piso: partir para a direita, parar vindo da direita e dar
    # meia-volta no caminho. Sem regra de propósito (``_andar``/``_mover`` tocam direto): ``caminho`` não muda
    m.add_tag("gato:partir-d", ponte(em_pe_l, vira(comecar)[0], 2, 80) + vira(comecar))
    m.add_tag("gato:chegar", parar + ponte(parar[-1], em_pe, 2, 80))
    m.add_tag("gato:virar", ponte(vira(andar)[0], andar[0], 2, 80))
    m.add_tag("gato:virar-d", ponte(andar[0], vira(andar)[0], 2, 80))


def _raio(q) -> int:
    """Metade do lado do quadrado em que o quadro ``q`` cabe girado em volta do meio do corpo."""
    mx, my = q.ref[0], q.ref[1] - GATA_MEIO
    return math.ceil(max(math.hypot(x - mx, y - my) for x in (0, q.w) for y in (0, q.h)))


def _dobrar(a: np.ndarray) -> np.ndarray:
    """O dobro do tamanho com os cantos seguindo a diagonal do desenho (Scale2x): só cores que já estão nele."""
    b = np.pad(a, 1)
    c, cima, baixo, esq, dir_ = b[1:-1, 1:-1], b[:-2, 1:-1], b[2:, 1:-1], b[1:-1, :-2], b[1:-1, 2:]
    out = np.repeat(np.repeat(a, 2, 0), 2, 1)
    vale = (cima != baixo) & (esq != dir_)
    for (i, j), u, v in (((0, 0), cima, esq), ((0, 1), cima, dir_), ((1, 0), baixo, esq), ((1, 1), baixo, dir_)):
        out[i::2, j::2] = np.where(vale & (u == v), u, c)
    return out


def girar(img: QImage, q, graus: float) -> QImage:
    """O quadro girado ``graus`` (sentido do relógio) em volta do meio do corpo, sem borrar: gira o desenho
    ampliado e colhe um pixel dele para cada pixel do resultado, sem misturar cores."""
    img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    a = np.frombuffer(img.constBits(), np.uint32).reshape(img.height(), img.bytesPerLine() // 4)[:, :img.width()]
    g, r = _dobrar(_dobrar(a)), _raio(q)
    c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))
    y, x = np.mgrid[0:2 * r, 0:2 * r] + 0.5 - r
    sx = np.floor((x * c + y * s + q.ref[0]) * 4).astype(int)
    sy = np.floor((y * c - x * s + q.ref[1] - GATA_MEIO) * 4).astype(int)
    dentro = (sx >= 0) & (sy >= 0) & (sx < g.shape[1]) & (sy < g.shape[0])
    out = np.zeros((2 * r, 2 * r), np.uint32)
    out[dentro] = g[sy[dentro], sx[dentro]]
    return QImage(out.tobytes(), 2 * r, 2 * r, 8 * r, QImage.Format.Format_ARGB32_Premultiplied).copy()


def _no_ar(m: Montador, T, em_pe) -> None:
    """(``voo``) Pega e jogada pelo mouse, só com os desenhos que ela já tem: pendurada de frente (o meio do
    giro), esticada no ar (a passada mais longa) e o pouso agachado. ``-d``: jogada para a direita."""
    virar, andar = T("gato-virar"), T("gato-andar")
    lev, dei = T("gato-levantar"), T("gato-deitar")
    if len(virar) < 4 or len(andar) < 6 or len(lev) < 3 or len(dei) < 2:
        return
    desvio = desvio_do_corpo(andar)
    ar = [com_dur(andar[5], 1000)]
    pouso = [com_dur(lev[2], 90), com_dur(dei[1], 220), com_dur(lev[2], 140)]
    m.add_tag("gato:pendurada", [com_dur(virar[2], 420), com_dur(virar[3], 340)])
    m.add_tag("gato:no-ar", ar)
    m.add_tag("gato:pousar", pouso + [com_dur(em_pe, 160)])
    m.add_tag("gato:no-ar-d", [espelhar_no_corpo(q, desvio) for q in ar])
    # caiu olhando para a direita: levanta e vira para a esquerda, o lado de todas as poses paradas
    m.add_tag("gato:pousar-d", [espelhar_no_corpo(q, desvio) for q in pouso] + T("gato:virar"))


def _folha_gato(json_path: Path, extra_json: Path | None = None,
                marcha: Marcha | None = None) -> tuple[Folha, dict[str, Regra], set[str]]:
    """``marcha``: a folha de 8 fases, com o partir, o parar e o giro desenhados (nenhum dissolve para andar e
    virar)."""
    m = Montador()
    m.add_folha(json_path, "")
    T = m.tag
    # EM PÉ (entrada do sentar); em_pe_l: depois do levantar/espreguiçar (na folha de 4 quadros, a pata da
    # frente adiante)
    em_pe = T("gato-em-pe" if marcha else "gato-andar-comecar")[0]
    em_pe_l = em_pe if marcha else T("gato-levantar")[-1]
    m.add_tag("gato:sentado", T("gato-sentado"))
    m.add_tag("gato:deitado", T("gato-deitado"))
    m.add_tag("gato:dormindo", T("gato-dormindo"))
    m.add_tag("gato:em-pe", [com_dur(em_pe, 1000)])
    m.add_tag("gato:em-pe-l", [com_dur(em_pe_l, 1000)])
    m.add_tag("gato:fora", [VAZIO])
    for t in ("sentar", "levantar", "deitar", "erguer", "enrolar", "acordar"):
        m.add_tag(f"gato:{t}", T(f"gato-{t}"))
    # (carinho) de olhos fechados, com a cabeça indo na mão: os quadros do enrolar, sem se enrolar
    fecha = T("gato-enrolar")
    m.add_tag("gato:ronrom", [com_dur(fecha[i], ms) for i, ms in
                              ((1, 700), (3, 260), (1, 900), (2, 500), (3, 300), (1, 800))])
    esp = T("gato-espreguicar")
    # sair: a pata da frente volta (dissolve curto entre as duas poses em pé), espreguiça e some
    m.add_tag("gato:sair", ([] if marcha else ponte(em_pe_l, esp[0], 2, 80)) + esp
              + ponte(esp[-1], VAZIO, FOGO_PASSOS - 1, 120))
    m.add_tag("gato:entrar", ponte(VAZIO, em_pe, FOGO_PASSOS - 1, 120))
    # (C5) andar até a borda esquerda e entrar por ela: a folha anda para a esquerda; à direita, o espelho
    if marcha:
        tags_da_marcha(m, "gato", "gato", marcha.eixo, "chegar")
    else:
        _andar_de_4(m, T, em_pe, em_pe_l)
    if marcha:
        _no_ar(m, T, em_pe)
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
            # (2026-12-04) a folha extra feita dos quadros da própria gata diz de onde vêm o levantar e o sentar
            # (os desenhos do meio dela): sem dissolve. A folha antiga (outra escala) segue com o dissolve
            lado = m.extras.get("extra", {}).get("desconfiar") or {}
            antes, depois = lado.get("antes"), lado.get("depois")
            if antes in m.tags and depois in m.tags:
                m.add_tag("gato:desconfiar", T(antes) + arrepio + T(depois))
            else:
                m.add_tag("gato:desconfiar", ponte(sentado, arrepio[0], 2, 70) + arrepio
                          + ponte(arrepio[-1], sentado, 2, 90))
        except (OSError, KeyError, ValueError) as e:
            log.warning("gata: folha extra desligada: %s", e)
    return m.folha(), regras, loops


class ComLicenca:
    """(condessa-rotinas, M2, R12) O que os pets de chão têm em comum para **dar licença**: o ponto para onde
    ela vai (``pedir_licenca``) e se o pet está ou vai parar em cima dele. Quem usa é a ``Licenca``; aqui só
    ficam o pedido e as contas: o ``_cerebro`` de cada pet levanta e anda.

    O pet diz ``NOME`` (a chave na geometria), ``aqui()`` e ``parada()``. A licença vale até ela chegar ao
    ponto, até ``cancelar_licenca`` ou por ``LICENCA_VALE_S``; enquanto vale, ele não a segue nem volta."""

    NOME = ""
    _lic_ponto: str | None = None
    _lic_ate: float | None = None

    def aqui(self) -> tuple[float, str] | None:
        """(x, piso) de agora; ``None`` fora de cena."""
        raise NotImplementedError

    def parada(self) -> tuple[float, str] | None:
        """(x, piso) onde ele está parado ou vai parar; ``None`` fora de cena ou saindo pela borda."""
        raise NotImplementedError

    def pedir_licenca(self, ponto: str) -> None:
        if ponto in self.geo.pontos and self.NOME in self.geo.larguras:
            self._lic_ponto, self._lic_ate = ponto, None

    def cancelar_licenca(self) -> None:
        self._lic_ponto = self._lic_ate = None

    def licenca_livre(self, ponto: str) -> bool:
        """Nem está nem vai parar em cima dela no ``ponto`` (passar andando por trás dela pode)."""
        return not any(v is not None and self.geo.conflita(self.NOME, *v, ponto)
                       for v in (self.aqui(), self.parada()))

    def _licenca(self, mono: float) -> str | None:
        """O ponto da licença que ainda vale."""
        if self._lic_ponto is None:
            return None
        if self._lic_ate is None:
            self._lic_ate = mono + LICENCA_VALE_S
        if self.ator.lugar == self._lic_ponto or mono >= self._lic_ate:
            self.cancelar_licenca()
        return self._lic_ponto

    def _no_caminho(self, ponto: str | None) -> bool:
        """Ele está parado (ou vai parar) em cima dela no ``ponto``."""
        v = self.parada()
        return ponto is not None and v is not None and self.geo.conflita(self.NOME, *v, ponto)

    def _faixas_dela(self, piso: str, ponto: str | None = None) -> list[tuple[float, float]]:
        """As faixas dela no ``piso`` que uma vaga tem de evitar: onde ela está e, com a licença, o ``ponto``
        para onde ela vai (fora das exceções declaradas com este pet)."""
        x, piso_dela = self.ator.posicao
        lugar, ok, out = self.ator.lugar, self.geo.sobreposicoes_ok, []
        if piso_dela == piso and (lugar, "ela", self.NOME) not in ok:
            out.append(self.geo.faixa("ela", x, lugar))
        if ponto is not None and ponto != lugar and (ponto, "ela", self.NOME) not in ok:
            xp, pp = self.geo.pontos[ponto]
            if pp == piso:
                out.append(self.geo.faixa("ela", xp, ponto))
        return out


class Licenca:
    """(condessa-rotinas, M2, R12) **Dar licença**: antes de ela ir para um ponto, o pet que está em cima dele
    levanta e anda para a vaga dele naquele ponto. ``criar`` a deixa em ``ator.licenca`` (com a gata, o Pikachu,
    o corvo e o lobo que existirem); quem chama é o passo ``("licenca", ponto)`` do diretor (M4).

    Uso, com ela ainda parada onde está::

        lic = getattr(ator, "licenca", None)     # None: ``ator.elementos()`` ainda não rodou (nada a esperar)
        livre = lic is None or lic.pedir(ponto)  # 1º tick do passo: pede; True = pode ir já
        livre = lic.livre(ponto)                 # ticks seguintes: só pergunta (não muda nada)
        # livre → ("ir", ponto). Passaram ``lic.ESPERA_S`` (8 s) sem livrar → lic.cancelar() e sorteia outra

    - ``pedir(ponto) -> bool``: todos os pets passam a deixar o ``ponto`` livre (quem não está no caminho nem se
      mexe) e devolve ``livre(ponto)``. Pode repetir: renova a validade. Um pedido novo substitui o anterior.
    - ``livre(ponto) -> bool``: nenhum pet está, nem vai parar, em cima dela no ``ponto``. Um pet que só vai
      passar andando por trás dela não segura a saída.
    - ``cancelar()``: desistiu de ir. Quem já estava andando termina o caminho; depois vale a regra de sempre.

    O pedido acaba sozinho quando ela chega ao ponto, ou em ``LICENCA_VALE_S`` (45 s). Chame também na volta
    para casa: é o mesmo caso. Não recebe relógio (os pets usam o ``mono`` do próprio ``tick``) e só age no
    próximo tick deles. Ponto desconhecido, exceção declarada ``(ponto, "ela", pet)`` em ``sobreposicoes_ok`` e
    o palco antigo (geometria sem ``larguras``): sempre livre, ninguém sai do lugar."""

    ESPERA_S = LICENCA_ESPERA_S

    def __init__(self, pets) -> None:
        self.pets: list[ComLicenca] = list(pets)

    def pedir(self, ponto: str) -> bool:
        for pet in self.pets:
            pet.pedir_licenca(ponto)
        return self.livre(ponto)

    def livre(self, ponto: str) -> bool:
        return all(pet.licenca_livre(ponto) for pet in self.pets)

    def cancelar(self) -> None:
        for pet in self.pets:
            pet.cancelar_licenca()


class Gata(Passeio, ComLicenca):
    """A gata Ayanami: segundo ator do palco (um ``palco.Elemento``). Ver o docstring do módulo.

    No santuário ela também anda de um x a outro no mesmo piso (``_andar_ate``: levanta, parte, anda, para e
    senta): para **dar licença** (``Licenca``; sem pedido, cede sozinha após ``GATA_CEDE_S``) e para voltar da
    vaga do ``geo.gata_fica`` (D8), onde fica até a Condessa completar ``GATA_VOLTA_S`` em casa."""

    NOME = "gata"
    PARAR = "chegar"

    def __init__(self, ator, json_path: Path = GATO_JSON, rng: random.Random | None = None,
                 geo: Geometria = GEO) -> None:
        self.ator = ator
        self.geo = geo
        self.rng = rng or random.Random()
        self.marcha = ler_marcha(json_path, "gato")
        self.folha, regras, self.loops = _folha_gato(json_path, marcha=self.marcha)
        self.quadros = Quadros(self.folha, cache=24)
        self.player = PlayerSaidas(self.folha, regras=regras, loop_inicial="gato:sentado")
        self.player.saidas = {n: self._parecidos(n, n, GATA_SAIDA) for n in ("gato:sentado", "gato:deitado")}
        self.player.iniciar(0.0)
        self._preparar_passeio(GATA_VEL, ("gato:andar", "gato:andar-d"), ler_avanco(json_path, "gato-andar"))
        #: (onda 0) os quadros do andar de onde o ``parar`` sai sem corte (a pata já na frente)
        self._para_em = set() if self.marcha else self._parecidos("gato:andar", "gato:chegar", GATA_PARA)
        self.x, self.piso = geo.gata_pontos[geo.casa]
        #: por onde ela sai e entra (palco antigo: o dissolve; santuário: a borda esquerda, C5)
        self.borda = geo.bordas.get("gata", Borda("dissolve"))
        self._alvo_x: float | None = None  # andando até aqui (no piso em que está)
        self._andar_ate: float | None = None  # levantando para andar até aqui (no mesmo piso)
        self._chegou_em = float("-inf")  # quando parou de andar pela última vez (o prazo da volta, D8)
        self._pela_borda = False  # levantando para sair pela borda (troca de andar)
        self._fora_pela_borda = False  # saiu pela borda: volta entrando por ela
        #: (I10b) a escada de degraus do cenário (borda ``"degraus"``): ela sobe e desce por ela
        self._degraus = geo.degraus if self.borda.tipo == "degraus" else None
        self._para_degraus = False  # andando até o pé (ou o alto) da escada para trocar de andar
        self._subida: dict | None = None  # na escada: o caminho, o piso aonde vai e quando começou
        self.voo: Voo | None = None  # na mão dele ou no ar (``pegar``)
        self.ao_pousar = None  # chamado com o ``Voo`` quando ela cai de pé
        self._pulou = False
        self._giradas: dict[tuple[int, int], QImage] = {}
        self._volta_em = float("inf")  # jogada longe: a hora de voltar andando para perto da Condessa
        self._t_mono: float | None = None
        #: (folha com ``meta.magi.vida``) o rabo, as orelhas, o pelo e a piscada em todos os quadros
        self.vida = ler_vida(json_path, self.folha, random.Random())
        self._iniciado = False
        self._prox = 0.0  # próxima decisão do cérebro
        self._longe_desde: float | None = None
        self._ponto_dela: tuple | None = None
        self._ponto_desde = 0.0
        self._visto: tuple | None = None
        self._rect_antes: QRectF | None = None
        self._rects: list[QRectF] = []
        self._t_ms: float | None = None

    def _parecidos(self, tag: str, alvo: str, maximo: float) -> set[int]:
        """Posições de ``tag`` quase iguais ao 1º quadro de ``alvo`` (``silhueta`` entre tags diferentes)."""
        qs = [[self.folha.quadros[i] for i in self.folha.tags[t].sequencia()] for t in (tag, alvo)]
        return parecidos(qs[0], qs[1][0], maximo, silhueta=tag != alvo)

    # -- camada: atrás dela no mesmo piso; na frente se estiver num piso mais baixo (mais perto)
    @property
    def camada(self) -> str:
        _, piso_dela = self.ator.posicao
        pisos = self.geo.pisos
        return "cima" if self.voo is not None or pisos[self.piso] > pisos[piso_dela] + 0.5 else "frente"

    @property
    def estado(self) -> str:
        return self.player.loop_final

    def _ir(self, loop: str, pressa: bool = False) -> None:
        p = self.player
        for t in p.caminho(p.loop_final, loop) or []:
            p.pedir(t, pressa)

    def aqui(self) -> tuple[float, str] | None:
        p = self.player
        return None if p.loop_final == "gato:fora" and not p.ocupado() else (self.x, self.piso)

    def parada(self) -> tuple[float, str] | None:
        if (self.voo is not None or self.estado == "gato:fora" or self._pela_borda or self._saindo_pela_borda
                or self._para_degraus or self._subida is not None):
            return None
        for x in (self._alvo_x, self._andar_ate):
            if x is not None:
                return x, self.piso
        return self.x, self.piso

    # -- na mão dele e no ar (``voo``)

    def toca(self, x: float, y: float) -> bool:
        """O ponto (base 1920) cai nela? Vale um pouco em volta do desenho: ela é pequena."""
        if self.aqui() is None:
            return False
        s, o = self.ator.escala_atual
        d, k = self.disp(s, o), self.ator.escala_inteira(s)
        px, py = disp(x, y, s, o)
        cx, cy = (px - d.x()) // k, (py - d.y()) // k
        img = self.quadros.imagem(self.player.indice)
        return any(img.rect().contains(cx + i, cy + j) and img.pixel(cx + i, cy + j) >> 24
                   for i in (0, -4, 4) for j in (0, -4, 4))

    def pode_pegar(self) -> bool:
        """No quarto, à vista e fora da mão da Condessa (no carinho, a gata é dela)."""
        lo, hi = self.geo.limites.get(self.piso, (self.x, self.x))
        return (self.voo is None and self.player.tem("gato:pousar") and self.aqui() is not None
                and self._subida is None and lo - 1 <= self.x <= hi + 1
                and self.ator.player.tag not in (carinho.AGACHAR, carinho.CARINHO))

    def pegar(self, mono: float) -> bool:
        if not self.pode_pegar():
            return False
        self._alvo_x = self._andar_ate = self._longe_desde = None
        self._pela_borda = self._para_degraus = self._fora_pela_borda = self._pulou = False
        self.cancelar_licenca()
        self._frear()
        self.marcha.alvo, self.marcha.sumiu = None, False
        self.player.limpar_fila()
        self.player.tocar("gato:pendurada", mono * 1000.0, loop=True)
        s = self.ator.escala_atual[0]
        alto = self.folha.quadros[self.player.indice].ref[1] * self.ator.escala_inteira(s) / s
        self.voo = Voo(self.geo, self.x, self.geo.pisos[self.piso], alto, mono, gira=True)
        return True

    @property
    def _giro(self) -> int:
        """Quanto ela está girada no ar, em passos de ``GIRO_PASSO`` graus."""
        return 0 if self.voo is None else round(self.voo.angulo / GIRO_PASSO) % (360 // GIRO_PASSO)

    def _girada(self) -> QImage:
        i, n = self.player.indice, self._giro
        if (i, n) not in self._giradas:
            if len(self._giradas) >= 80:
                self._giradas.clear()
            self._giradas[i, n] = girar(self.quadros.imagem(i), self.folha.quadros[i], n * GIRO_PASSO)
        return self._giradas[i, n]

    def _voar(self, mono: float) -> None:
        v, p, ms = self.voo, self.player, mono * 1000.0
        pousou = v.passo(mono)
        self.x, self.piso = v.x, pousou or v.piso_embaixo()
        d = "-d" if v.lado > 0 else ""
        if pousou is None:
            if not v.na_mao and p.tag != f"gato:no-ar{d}":
                p.tocar(f"gato:no-ar{d}", ms, loop=True)
            return
        livre = self._livre((self.x, self.piso))[0]
        if abs(livre - self.x) > 3 and not self._pulou:  # em cima de alguém ou de um móvel: pula
            self._pulou = True
            v.pular_para(livre, mono)
            return
        self.voo = None
        p.tocar(f"gato:pousar{d}", ms, loop=False, destino="gato:em-pe")
        self._prox, self._volta_em = mono, mono + GATA_VOLTA_JOGADA_S
        if self.ao_pousar is not None:
            self.ao_pousar(v)

    # -- o carinho (``carinho``): com a licença pedida ela vem para baixo da mão da Condessa e se deita

    def _vaga_carinho(self) -> tuple[float, str] | None:
        """Onde a mão cai nas costas dela: ``carinho.DX`` px do sprite à esquerda da Condessa no ponto."""
        p = self.geo.pontos.get(carinho.PONTO)
        if p is None or carinho.PONTO not in self.geo.gata_pontos:
            return None
        s = self.ator.escala_atual[0]
        return p[0] - carinho.DX * self.ator.escala_inteira(s) / s, p[1]

    def _na_vaga_carinho(self) -> bool:
        v = self._vaga_carinho()
        return v is not None and not self.andando and v[1] == self.piso and abs(v[0] - self.x) < 1.5

    def vem_ao_carinho(self) -> bool:
        """Está no lugar do carinho, ou no mesmo piso e acordada (vem andando)."""
        v = self._vaga_carinho()
        if v is None or self.parada() is None or self.piso != v[1]:
            return False
        return self._na_vaga_carinho() or self.estado != "gato:dormindo"

    def licenca_livre(self, ponto: str) -> bool:
        if ponto == carinho.PONTO and self._vaga_carinho() is not None:
            return self._na_vaga_carinho()
        return super().licenca_livre(ponto)

    def _no_carinho(self, lic: str | None, ms: float) -> bool:
        """Vai para o lugar do carinho e, com a Condessa ali, deita e fecha os olhos sob a mão dela.
        ``True``: é isto que ela faz agora."""
        if lic not in (None, carinho.PONTO) or self.estado == "gato:fora" \
                or carinho.PONTO not in (lic, self.ator.lugar):
            return False
        v = self._vaga_carinho()
        if v is None or v[1] != self.piso:
            return False
        if not self._na_vaga_carinho():
            self._andar_ate = v[0]
            self._ir("gato:em-pe-l", pressa=True)
            return True
        if self.ator.lugar != carinho.PONTO:   # a Condessa está vindo: espera sentada
            if self.estado in ("gato:em-pe", "gato:em-pe-l"):
                self._ir("gato:sentado")
            return True
        self._lic_ponto, self._lic_ate = carinho.PONTO, None   # renova: enfeite nenhum a chama dali
        p = self.ator.player
        if p.tag == carinho.CARINHO and self.estado == "gato:deitado":
            self.player.tocar("gato:ronrom", ms, loop=False, destino="gato:deitado")
        elif self.estado != "gato:deitado" and (p.loop_final == "idle-virada" or p.tag == carinho.CARINHO):
            self._ir("gato:deitado", pressa=True)
        self._prox = max(self._prox, ms / 1000.0 + 20)
        return True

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
    def _sobe(self) -> bool:
        """(I10b) Troca de andar pela escada de degraus do cenário."""
        return self._degraus is not None

    def _x_da_troca(self) -> float:
        """Aonde ela anda para trocar de andar: a borda, ou o pé (o alto) da escada de degraus."""
        if not self._sobe:
            return self.borda.x
        d = self._degraus
        return d.pe[0] if self.piso == d.pe[1] else d.topo[0]

    @property
    def andando(self) -> bool:
        return self._alvo_x is not None or self._subida is not None

    @property
    def _saindo_pela_borda(self) -> bool:
        return self._esquerda and self._alvo_x == self.borda.x

    def _partir(self, alvo: float, ms: float) -> None:
        """De pé (``em-pe-l``): começa a andar até ``alvo``, no piso em que está, para o lado certo."""
        self._alvo_x = alvo
        if self.marcha is not None:  # (vira, se precisa, e) parte: ``_passo_da_marcha``
            self._marchar(alvo, some=self._saindo_pela_borda, forcado=True)
            return
        self._frear()
        d = "-d" if alvo > self.x else ""
        self.player.tocar(f"gato:partir{d}", ms, loop=False, destino=f"gato:andar{d}")

    def _ceder(self, ponto: str, ms: float) -> bool:
        """Sai de cima dela no ``ponto``: anda para a vaga da gata nele (parada, levanta antes; andando, muda o
        destino e dá meia-volta se precisar). ``False`` se não há vaga melhor que a de agora."""
        gp = self.geo.gata_pontos
        if ponto not in gp or not (self._esquerda or self._sobe):
            return False
        x, piso = self._livre(gp[ponto], ponto)
        if piso != self.piso:
            if self._alvo_x is not None:
                return False  # andando: primeiro chega
            self._pela_borda = True
        elif abs(x - (self.x if self._alvo_x is None else self._alvo_x)) < 0.5:
            return False
        elif self._alvo_x is not None:
            self._alvo_x = x
            if self.marcha is not None:
                self._marchar(x, forcado=True)
                return True
            loop = "gato:andar-d" if x > self.x else "gato:andar"
            if loop != self.estado:
                self._frear()
                self.player.tocar(loop.replace("andar", "virar"), ms, loop=False, destino=loop)
            return True
        else:
            self._andar_ate = x
        self._longe_desde = None
        self._ir("gato:em-pe-l", pressa=True)  # (acorda, ergue,) levanta
        return True

    def _mover(self, mono: float, dt: float) -> None:
        """Anda até ``_alvo_x``: na borda some (atrás dos painéis); no lugar dela para e fica em pé. Nos
        degraus (I10b), sobe ou desce a escada."""
        p = self.player
        if self._subida is not None:
            self._degrau_tick(mono)
            return
        if self._alvo_x is None:
            return
        if self.marcha is not None:
            sumiu = self.marcha.sumiu
            if self._passo_da_marcha(mono):
                if sumiu:
                    self.x, self._fora_pela_borda = self._alvo_x, True
                    p.tocar("gato:fora", mono * 1000.0, loop=True)
                elif self._para_degraus:   # (I10b) no pé (ou no alto) da escada: sobe (desce)
                    self._alvo_x = None
                    self._subir(mono)
                    return
                else:  # em pé no lugar dela: o cérebro senta
                    self._prox = mono
                self._alvo_x, self._chegou_em = None, mono
            return
        # (onda 0) ocupada, só anda já no ``começar`` (depois do dissolve da partida), acelerando
        if p.ocupado() and not (p.tag.startswith("gato:partir") and p.pos_na_tag >= 2):
            return
        alvo = self._alvo_x
        if not self._passear(alvo, mono, dt) or p.ocupado():
            return
        loop = "gato:andar-d" if alvo > self.x else "gato:andar"
        if self.x != alvo:  # (casado ao quadro) o alvo mudou no meio do passo e ficou para trás
            self._frear()
            if loop != p.loop_final:
                p.tocar(loop.replace("andar", "virar"), mono * 1000.0, loop=False, destino=loop)
            return
        if self.passadas is None and alvo != self.borda.x and self._para_em and p.pos_na_tag not in self._para_em:
            return  # termina o passo: o ``parar`` entra com a pata já na frente (≤ 1 quadro)
        self._alvo_x, self._chegou_em = None, mono
        self._frear()
        ms = mono * 1000.0
        if self._para_degraus:   # (I10b) no pé (ou no alto) da escada: segue andando por ela
            self._subir(mono)
            return
        if p.loop_final == "gato:andar-d" or alvo != self.borda.x:  # para, fica em pé (e o cérebro senta)
            tag = "gato:chegar-d" if p.loop_final == "gato:andar-d" else "gato:chegar"
            p.tocar(tag, ms, loop=False, destino="gato:em-pe")
            self._prox = mono
        else:  # na borda: atrás dos painéis
            p.tocar("gato:fora", ms, loop=True)
            self._fora_pela_borda = True

    def _subir(self, mono: float) -> None:
        """(I10b) Do pé (do alto) da escada de degraus: o caminho até o outro andar. O passo começa quando o
        andar tocar (``_degrau_tick``)."""
        d = self._degraus
        self._para_degraus = False
        sobe = self.piso == d.pe[1]
        trilha = d.trilha(self.geo.pisos, sobe)
        self._subida = {"trilha": trilha, "para": d.topo[1] if sobe else d.pe[1], "t0": None,
                        "dur": GATA_DEGRAU_S * (len(trilha) - 1), "y": trilha[0][1],
                        "lado": "-d" if trilha[-1][0] > trilha[0][0] else ""}

    def _degrau_tick(self, mono: float) -> None:
        su, p = self._subida, self.player
        loop = f"gato:andar{su['lado']}"
        if su["t0"] is None:
            if p.loop_final != loop and not p.ocupado():
                self._frear()
                p.tocar(f"gato:partir{su['lado']}", mono * 1000.0, loop=False, destino=loop)
            if p.tag != loop:
                return
            su["t0"] = mono
        f = min(1.0, (mono - su["t0"]) / max(0.01, su["dur"]))
        self.x, su["y"] = ponto_na_trilha(su["trilha"], f)
        if f < 1.0:
            return
        # no outro andar: segue andando até a vaga dela perto da Condessa (ou, sem ponto, para)
        self._subida = None
        self.piso = su["para"]
        self.x = su["trilha"][-1][0]
        lugar, gp = self.ator.lugar, self.geo.gata_pontos
        alvo = self._livre(gp[lugar]) if lugar in gp and gp[lugar][1] == self.piso else None
        casa = gp[self.geo.casa]
        if alvo is None:
            alvo = self._livre(casa) if casa[1] == self.piso else (self.x, self.piso)
        if abs(alvo[0] - self.x) < 0.5:
            self._prox = mono
            tag = f"gato:chegar{su['lado']}"
            p.tocar(tag if p.tem(tag) else "gato:chegar", mono * 1000.0, loop=False, destino="gato:em-pe")
            return
        if self.marcha is not None:
            self._entrar_marchando(alvo[0], mono * 1000.0, recua=False)
            self._alvo_x = alvo[0]
            return
        self._alvo_x = alvo[0]
        if (alvo[0] > self.x) != (su["lado"] == "-d"):
            loop2 = "gato:andar-d" if alvo[0] > self.x else "gato:andar"
            p.tocar(loop2.replace("andar", "virar"), mono * 1000.0, loop=False, destino=loop2)

    def _livre(self, alvo: tuple[float, str], ponto: str | None = None) -> tuple[float, str]:
        """(vagas, Q3) onde ela para: o ``alvo`` ou a borda livre mais perto, fora dos itens do piso e da
        Condessa (se estiver no mesmo piso; com a licença, também de onde ela vai ficar no ``ponto``). Nos
        pontos da tabela (``Geometria.validar``) é o próprio alvo."""
        x, piso = alvo
        return self.geo.vaga_livre("gata", x, piso, tuple(self._faixas_dela(piso, ponto))), piso

    def _cerebro(self, mono: float) -> None:
        p = self.player
        lic = self._licenca(mono)
        if p.ocupado() or self._subida is not None or self._para_degraus:
            return
        if self._alvo_x is not None:
            if self._no_caminho(lic):  # ia parar onde a Condessa vai ficar: muda o destino
                self._ceder(lic, mono * 1000.0)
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
            if lugar in gp and parada_ha >= GATA_SURGE_S and lic is None:
                alvo = self._livre(gp[lugar])
                if self._esquerda and (self._fora_pela_borda or alvo[1] != self.piso):
                    self.x, self.piso, self._alvo_x = self.borda.x, alvo[1], alvo[0]
                    self._frear()
                    self._fora_pela_borda = False
                    if self.marcha is not None:
                        self._entrar_marchando(alvo[0], ms, recua=True)
                        return
                    p.tocar("gato:andar-d", ms, loop=True)
                    return
                self.x, self.piso = alvo
                self._ir("gato:sentado")  # entrar → em pé → sentar
                self._prox = mono + self.rng.uniform(30, 90)
            return
        if self._pela_borda:  # (borda "esquerda") de pé: começa a andar até a borda
            if estado == "gato:em-pe-l":
                self._pela_borda = False
                if self._sobe:   # (I10b) até o pé (o alto) da escada de degraus
                    self._para_degraus = True
                    self._partir(self._x_da_troca(), ms)
                    return
                if self.marcha is not None:
                    self._partir(self.borda.x, ms)
                    return
                self._alvo_x = self.borda.x
                p.tocar("gato:partir", ms, loop=False, destino="gato:andar")
            else:
                self._ir("gato:em-pe-l")
            return
        if self._andar_ate is not None:  # (M2) de pé: começa a andar até lá, no mesmo piso
            if estado == "gato:em-pe-l":
                alvo_x, self._andar_ate = self._andar_ate, None
                self._partir(alvo_x, ms)
            else:
                self._ir("gato:em-pe-l", pressa=True)
            return
        if self._no_carinho(lic, ms):
            return
        # (M2, R12) a Condessa vai para cima dela (licença) ou já está em cima dela: sai andando
        cede = lic or (lugar if parada_ha >= GATA_CEDE_S else None)
        if self._no_caminho(cede) and self._ceder(cede, ms):
            return
        # (D8) na vaga do ``gata_fica``, com a Condessa em casa, ela não vai e vem: só volta bem depois
        fica = gp.get(self.geo.gata_fica or "")
        if lugar == self.geo.casa and fica is not None and fica == (self.x, self.piso) and lic is None:
            if min(parada_ha, mono - self._chegou_em) < GATA_VOLTA_S:
                self._longe_desde = None
            elif self._ceder(lugar, ms):
                return
            self._ocio(mono, estado)
            return
        if lic is not None:  # ela está de saída: a gata não a segue
            self._longe_desde = None
            self._ocio(mono, estado)
            return
        if ((self._esquerda or self._sobe) and lugar in gp and gp[lugar][1] != self.piso
                and piso_dela != self.piso and parada_ha >= GATA_TROCA_S):
            # ela trocou de andar (pela escada): a gata sai pela esquerda e entra pela esquerda do outro
            self._pela_borda, self._longe_desde = True, None
            self._ir("gato:em-pe-l")  # (acorda, ergue,) levanta
            return
        if mono >= self._volta_em and lugar in gp:  # jogada longe: volta andando, com calma
            self._volta_em = float("inf")
            alvo = self._livre(gp[lugar])
            if alvo[1] == self.piso and abs(alvo[0] - self.x) > 2:
                self._andar_ate = alvo[0]
                self._ir("gato:em-pe-l", pressa=True)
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
        self._ocio(mono, estado)

    def _ocio(self, mono: float, estado: str) -> None:
        """Parada, na hora de mudar: senta, deita, dorme, acorda."""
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

    def pousar(self, lugar: str | None, mono: float = 0.0) -> bool:
        """(cenário inteiro, I5, D2) Feita agora na geometria nova, a areia a remonta parada na vaga dela,
        com a Condessa no ``lugar``."""
        gp, casa = self.geo.gata_pontos, self.geo.casa
        if casa not in gp:
            return False
        self.x, self.piso = self._livre(gp.get(lugar or casa, gp[casa]), lugar)
        self._subida, self._para_degraus = None, False
        return True

    # -- palco.Elemento
    def disp(self, s, o) -> QRect:
        k = self.ator.escala_inteira(s)
        q = self.folha.quadros[self.player.indice]
        y = self.geo.pisos[self.piso] if self._subida is None else self._subida["y"]
        if self.voo is not None:
            y = self.voo.y
        px, py = disp(self.x, y, s, o)
        if self._giro:  # girada em volta do meio do corpo, que fica no lugar
            r = _raio(q)
            return QRect(px - r * k, py - (GATA_MEIO + r) * k, 2 * r * k, 2 * r * k)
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
        if self.voo is not None:
            self._voar(mono)
        else:
            self._cerebro(mono)
            self._mover(mono, dt)
        self.player.avancar(ms)
        s, o = self.ator.escala_atual
        r = rect_base(self.disp(s, o), s, o)
        vida_ate = float("inf")
        if self.vida is not None and self.aqui() is not None:
            vida_ate = self.vida.tick(mono, self.player.indice, fase_do_andar(self.player, self.PARAR))
        visto = (self.player.indice, round(self.x, 2), self.piso, self.vida and self.vida.e,
                 self._subida and round(self._subida["y"], 2),
                 self.voo and (round(self.voo.y, 2), self._giro))
        mudou = visto != self._visto
        self._visto = visto
        self._rects = [r] if self._rect_antes is None or self._rect_antes == r else [self._rect_antes, r]
        self._rect_antes = r
        prazo = min(self.player.proximo_ms() / 1000.0, mono + 1.0, vida_ate)
        if self._alvo_x is not None or self._subida is not None:
            prazo = min(prazo, mono + 1 / 30)  # andando: ~30 quadros por segundo de posição
        if self.voo is not None:
            prazo = min(prazo, mono + QUADRO_S)
        return mudou, prazo

    def rects(self) -> list[QRectF]:
        if self._rects:
            return list(self._rects)
        s, o = self.ator.escala_atual
        return [rect_base(self.disp(s, o), s, o)]

    def _imagem(self) -> QImage:
        i, v = self.player.indice, self.vida
        img = self.quadros.imagem(i)
        if v is None:
            return img
        return v.imagem(i, img, self.folha.quadros[i].espelho,
                        lambda a, fechados: v.colar_palpebra(a, i) if fechados else a)

    def paint(self, p: QPainter, mono: float, sky) -> None:
        s, o = _sem_transformar(p)
        dst = self.disp(s, o)
        _desenhar(p, self._girada() if self._giro else self._imagem(), dst)
        if self.voo is not None and self.voo.na_mao:   # na mão dele, na frente de tudo
            p.restore()
            return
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
        if isinstance(fogueira, Braseiro):  # (L3) a fumaça e as fagulhas, pintadas depois dele
            from . import santuario_brasas

            out += santuario_brasas.criar(fogueira)
    if itens is not None and "terreno:chegar" in ator.folha.tags:
        for nome in ("parapeito_tampo", "parapeito_pilar"):
            if nome in itens.meta and nome in geo.itens:
                out.append(Peca(ator, itens, nome, geo.itens[nome]))
    from . import geometria_tema

    vale = geometria_tema.pets_do_tema(geo)   # (cenário inteiro) num tema do zero, só os pets com tabela
    gata = None
    if GATO_JSON.exists() and "gata" in vale:
        try:
            gata = Gata(ator, geo=geo)
            out.insert(0, gata)
        except (OSError, KeyError, ValueError) as e:
            log.warning("gata desligada: %s", e)
    from . import pikachu  # com emulador Nintendo aberto (a folha fica fora do repositório)

    pk = pikachu.criar(ator, gata, geo=geo) if "pikachu" in vale else None
    if pk is not None:
        out.insert(1 if gata is not None else 0, pk)
    from . import pets_witcher  # (W4) corvo e lobo com o medalhão do Witcher (folhas fora do repositório)

    for i, pet in enumerate(p for p in pets_witcher.criar(ator, gata, geo=geo) if p.NOME in vale):
        out.insert((1 if gata is not None else 0) + (pk is not None) + i, pet)
    cama = getattr(ator, "cama", None)   # o ninho atrás dos pets, os guardiões na frente de tudo
    if cama is not None:
        out[:0] = cama.elementos()
    ator.licenca = Licenca(e for e in out if isinstance(e, ComLicenca))  # (M2) o diretor pede antes de ela ir
    if fogueira is not None and not isinstance(fogueira, Braseiro):  # o braseiro já pinta a luz depois dela
        out.append(LuzNela(ator, fogueira))
    if "pcsentada:sentada" in tags:  # (M4) o assento do PC: só com a folha dela sentada
        from . import assento

        dx = ator.extras.get("pcsentada", {}).get("assento_dx", 0)
        ator.assento = assento.criar(ator, desloc=int(dx))
        if ator.assento is not None:
            ator.assento.definir_jogo(ator.acessorio)
            assento.inserir(out, ator.assento)
    return out


__all__ = ["ARTE_K", "BASTIDOR", "B_PES", "Braseiro", "CEL", "ComLicenca", "Fogueira", "GATA_PONTOS", "GEO",
           "Gata", "Itens", "Licenca", "LuzNela", "PISOS", "PONTOS", "Peca", "arte_base", "base_arte", "cel_x",
           "cel_y", "celula_do_ponto", "criar", "disp", "frente_no_dispositivo", "pintar_frente", "rect_base"]
