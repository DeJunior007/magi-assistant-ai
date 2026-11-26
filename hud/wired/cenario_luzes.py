"""Luzes do palco (camada "frente"): a lanterna da ponte e a tela do computador de gato.

O cenário só reage à hora do dia (``sky.Sky``), nunca ao estado do MAGI nem à música.

**Lanterna** (à esquerda, no poste da ponte):

- a chama (4 desenhos em ``chama.png``) troca de desenho a cada 80–210 ms, sorteado entre os
  desenhos do degrau atual (ritmo irregular, ~7 trocas/s); o degrau (0..2) anda ±1 a cada
  0,5–2 s, então o brilho nunca pula forte;
- os vidros são redesenhados em células (``vidro.png``: caixilho, 4 classes de distância à chama e
  as células do reflexo): acesos, numa rampa tirada dos próprios vidros da arte; apagados, num vidro
  escuro com reflexo, com as cores da camada graduada pela hora;
- o halo (``halo.png``: 3 anéis com dither ordenado, células de 4 px) soma luz quente na parede,
  no poste e na ponte (``CompositionMode_Plus``), num dos 3 degraus da chama;
- hora: noite e madrugada = forte; amanhecer e pôr do sol = fraca (halo e vidro mais fracos);
  de dia = apagada (só o vidro, sem chama, sem halo, sem repintura nenhuma).

**Tela do computador** (na plataforma à direita):

- o gato da tela pisca a cada 4–10 s (meio, fechado, meio; às vezes duas vezes);
- um terminal na coluna da esquerda: prompt com cursor piscando; de vez em quando ela "digita" um
  comando, ele sobe e umas linhas de saída aparecem uma a uma (como se tivesse deixado algo
  rodando);
- uma scanline (1 célula, mais clara) desce devagar e some por uns segundos;
- um brilho lilás em volta (bisel, teclado, mesa), mais forte à noite.

Pixels: tudo em pixels do arquivo ``frente.webp`` (escala do monitor 2, 2560 de largura), onde a
célula da arte medida é de ~4 px na lanterna e ~3 px no conteúdo da tela (``CEL``/``CEL_TELA``). Cada
parte é uma imagem pequena nesses pixels, desenhada sem transformação (``resetTransform``) e sem
suavizar: em 2560×1440 sai 1:1 sobre a arte; em outras resoluções, ampliada pelo vizinho mais
próximo, como a arte (0,75 em 1920, 1,5 em 4K). As cores da tela e do vidro apagado vêm da camada
"frente" graduada pela hora (``palco.camada_graduada``), memorizadas por ``sky.key``.

Repintura: cada elemento só diz "mudou" quando o que ele mostra muda, com retângulos pequenos: a
chama (28×24 px), o halo com o vidro (só quando o degrau muda), o terminal, os olhos, a faixa da
scanline e o brilho da tela (só quando a hora muda). As imagens saem de
``hud/tools/cenario_luzes_preparar.py``; sem elas, o módulo não cria elementos.
"""

from __future__ import annotations

import random
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from . import palco
from .sky import DAY, NIGHT

LUZES_DIR = Path(palco.PALCO_DIR) / "luzes"
PX = palco.LAYER_K / palco.STORE_SCALE  # base 1920 por pixel do arquivo (0,75)
CEL = 4  # célula da arte na lanterna e nas luzes (px do arquivo; ~4,0–4,3 medido)
CEL_TELA = 3  # célula do conteúdo da tela (contorno do gato, olhos, barras: ~3 px)

# ---------------------------------------------------------------- geometria (px do arquivo)

VIDRO = (58, 539, 56, 60)  # caixa dos vidros da lanterna (x 58..113, y 539..598)
BARRAS_X = ((68, 71), (100, 103))  # montantes do caixilho, alinhados à grade de 4 px
BARRAS_Y = ((556, 559), (584, 587))  # travessas
PAINEL = (72, 560, 28, 24)  # vão do meio (7×6 células): onde a chama fica
CHAMA_CENTRO = (85.5, 576.0)  # centro do brilho nos vidros
HALO = (40, 500, 120, 148)  # caixa do halo (a borda esquerda para no card MAGI SYSTEM)
HALO_CENTRO = (85.5, 572.0)
HALO_RAIOS = (7.0, 11.5, 16.5)  # anéis (células): forte, médio, fraco

TELA = (1089, 243, 119, 95)  # caixa da tela (máscara em ``tela.png``)
OLHOS = ((1131, 293), (1153, 293))  # canto do retalho 11×12 de cada olho do gato
OLHO_TAM = (11, 12)
TERMINAL = (1090, 285, 39, 51)  # x 1090..1128, y 285..335
TERM_APAGA = ((285, 317, 1118), (318, 335, 1128))  # (y0, y1, x máximo) da área limpa do terminal
TERM_X = 1100  # início das linhas
LINHAS_Y = (288, 294, 300, 306, 312, 318)  # linhas de saída (1 célula de altura)
PROMPT_Y = 327
SAIDA_MAX = 5  # células por linha de saída (não encosta no gato)
COMANDO_MAX = 3  # células do comando (com o prompt e o espaço, cabe numa linha de saída)
SCAN_Y = (246, 336)  # faixa que a scanline percorre

BRILHO = (1048, 264, 196, 136)  # caixa do brilho da tela (até a beirada da mesa)
BRILHO_CENTRO = (1146.0, 334.0)
BRILHO_RAIOS = ((16.0, 10.0), (24.0, 15.0))  # elipses (células): forte, fraco

# ---------------------------------------------------------------- ritmo (segundos)

CHAMA_S = (0.09, 0.23)  # cada desenho da chama (~6 trocas/s)
DEGRAU_S = (0.5, 2.0)  # cada degrau do halo
QUADROS_DO_DEGRAU = {0: (0, 1), 1: (1, 2, 3), 2: (2, 3)}
PISCAR_S = (4.0, 10.0)
PISCADA = (("meio", 0.05), ("fechado", 0.10), ("meio", 0.05))
CURSOR_S = 0.6
COMANDO_S = (12.0, 35.0)  # entre um comando e outro
TECLA_S = (0.14, 0.30)
ENTER_S = (0.4, 0.9)
SAIDA_S = (0.3, 1.1)
SCAN_PASSO_S = 0.5  # 1 célula (3 px) por passo: ~15 s de cima a baixo
SCAN_PAUSA_S = (4.0, 9.0)

# ---------------------------------------------------------------- cores (luz somada, RGB 0..255)

LUZ_QUENTE = (255, 160, 70)
HALO_NIVEL = {1: 0.10, 2: 0.19, 3: 0.30}  # por anel
HALO_DEGRAU = (0.8, 0.9, 1.0)  # por degrau da chama
LUZ_TELA = (175, 110, 255)
BRILHO_NIVEL = {1: 0.06, 2: 0.12}
SCAN_LUZ = 0.10
FORCA_MODO = {"forte": 1.0, "fraca": 0.5, "apagada": 0.0}
BRILHO_MODO = {"forte": 1.0, "fraca": 0.65, "apagada": 0.3}
# vidros acesos: a rampa dos vidros da arte (sob o véu da frente) puxada para o âmbar, do canto à
# chama; e a chama, mais clara que qualquer vidro (laranja, amarelo, miolo)
RAMPA = ((150, 84, 62), (184, 118, 74), (196, 138, 80), (208, 158, 90), (220, 182, 110))
CHAMA_CORES = {1: (238, 166, 82), 2: (250, 208, 122), 3: (255, 240, 200)}
# índice na rampa por classe de distância (0 = perto da chama .. 3), por degrau da chama
RAMPA_DEGRAU = {2: (4, 4, 3, 2), 1: (4, 3, 3, 2), 0: (3, 3, 2, 1)}

# ---------------------------------------------------------------- hora do dia


def forca(sky) -> float:
    """0 (dia) .. 1 (noite), pela fração de janelas acesas do céu."""
    luz = NIGHT.lights if sky is None else sky.lights
    return max(0.0, min(1.0, (luz - DAY.lights) / (NIGHT.lights - DAY.lights)))


def modo(sky) -> str:
    """"forte" (noite, madrugada), "fraca" (amanhecer, pôr do sol) ou "apagada" (dia)."""
    f = forca(sky)
    return "forte" if f >= 0.75 else "fraca" if f >= 0.2 else "apagada"


PLUS = QPainter.CompositionMode.CompositionMode_Plus  # luz somada


def _ceu_key(sky) -> tuple:
    return () if sky is None else tuple(sky.key)


# ---------------------------------------------------------------- pixels


_CAM = palco.camada_rect()


def base_rect(x: float, y: float, w: float, h: float) -> QRectF:
    """Retângulo em px do arquivo → base 1920."""
    return QRectF(_CAM.left() + x * PX, _CAM.top() + y * PX, w * PX, h * PX)


def blit(p: QPainter, img: QImage, x: int, y: int, modo_comp=None, fonte: QRect | None = None) -> None:
    """Desenha ``img`` (px do arquivo, canto em ``x, y``) no dispositivo, sem suavizar."""
    t = p.worldTransform()
    s = t.m11() or 1.0
    src = fonte or img.rect()
    sx, sy = x + src.x(), y + src.y()

    def dev(ax: float, ay: float) -> tuple[int, int]:
        return (round(t.dx() + s * (_CAM.left() + ax * PX)), round(t.dy() + s * (_CAM.top() + ay * PX)))

    x0, y0 = dev(sx, sy)
    p.save()
    p.resetTransform()  # o recorte (palco menos os cards) continua valendo
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
    if modo_comp is not None:
        p.setCompositionMode(modo_comp)
    if abs(s * PX - 1.0) < 1e-3:
        p.drawImage(QPoint(x0, y0), img, src)
    else:
        x1, y1 = dev(sx + src.width(), sy + src.height())
        p.drawImage(QRect(x0, y0, x1 - x0, y1 - y0), img, src)
    p.restore()


def _indices(nome: str) -> QImage | None:
    """PNG em tons de cinza cujo valor é um índice → ``Format_Indexed8`` (a cor vem da tabela)."""
    img = QImage(str(LUZES_DIR / nome))
    if img.isNull():
        return None
    g = img.convertToFormat(QImage.Format.Format_Grayscale8)
    out = QImage(bytes(g.constBits()), g.width(), g.height(), g.bytesPerLine(),
                 QImage.Format.Format_Indexed8).copy()
    return out


def _pintar(idx: QImage, tabela: dict[int, int], amplia: int = 1) -> QImage:
    """Índices + tabela {índice: ARGB} → imagem ARGB pré-multiplicada (``amplia`` = célula em px)."""
    img = QImage(idx)
    cores = [0] * 256
    for i, c in tabela.items():
        cores[i] = c
    img.setColorTable(cores)
    out = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    if amplia > 1:
        out = out.scaled(out.width() * amplia, out.height() * amplia, Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.FastTransformation)
    return out


def _rgb(c) -> int:
    c = QColor(*c) if isinstance(c, tuple) else c
    return QColor(c.red(), c.green(), c.blue(), 255).rgba()


def _luz(cor: tuple[int, int, int], k: float) -> int:
    """Cor opaca para somar (``CompositionMode_Plus``): ``cor × k``."""
    return QColor(*(max(0, min(255, round(v * k))) for v in cor)).rgba()


def _mix(a: QColor, b: QColor | tuple, t: float) -> QColor:
    b = QColor(*b) if isinstance(b, tuple) else b
    return QColor(round(a.red() + (b.red() - a.red()) * t), round(a.green() + (b.green() - a.green()) * t),
                  round(a.blue() + (b.blue() - a.blue()) * t))


def _lum(c: QColor) -> float:
    return 0.3 * c.red() + 0.59 * c.green() + 0.11 * c.blue()


def _mediana(cores: list[QColor]) -> QColor:
    if not cores:
        return QColor(0, 0, 0)
    m = len(cores) // 2
    return QColor(*(sorted(getattr(c, k)() for c in cores)[m] for k in ("red", "green", "blue")))


_RECORTES: dict[tuple, QImage] = {}


def recorte(caixa: tuple[int, int, int, int], sky, graduada: bool = True) -> QImage | None:
    """Os pixels da camada "frente" (com véu; graduada pela hora se ``graduada``) em ``caixa``."""
    key = (caixa, _ceu_key(sky) if graduada else ())
    img = _RECORTES.get(key)
    if img is None:
        pm = palco.camada_graduada("frente", sky if graduada else None)
        if pm is None:
            return None
        if len(_RECORTES) > 12:
            _RECORTES.clear()
        img = _RECORTES[key] = pm.copy(QRect(*caixa)).toImage().convertToFormat(QImage.Format.Format_ARGB32)
    return img


def _amostra(img: QImage, caixa: tuple[int, int, int, int], x0: int, y0: int) -> list[QColor]:
    x, y, w, h = caixa
    return [QColor(img.pixel(i - x0, j - y0)) for j in range(y, y + h) for i in range(x, x + w)]


# ---------------------------------------------------------------- recursos (imagens de índices)


class Recursos:
    """As imagens de ``LUZES_DIR`` (índices) e as cores tiradas da arte, memorizadas."""

    def __init__(self) -> None:
        self.vidro = _indices("vidro.png")
        self.chama = _indices("chama.png")
        self.halo = _indices("halo.png")
        self.tela = _indices("tela.png")
        self.brilho = _indices("brilho.png")
        self.olhos = _indices("olhos.png")
        self._cache: dict[tuple, object] = {}

    def ok(self) -> bool:
        imgs = (self.vidro, self.chama, self.halo, self.tela, self.brilho, self.olhos)
        return all(i is not None for i in imgs)

    def _memo(self, key: tuple, fazer):
        v = self._cache.get(key)
        if v is None:
            if len(self._cache) > 64:
                self._cache.clear()
            v = self._cache[key] = fazer()
        return v

    # -- lanterna

    def rampa(self) -> list[QColor]:
        return [QColor(*c) for c in RAMPA]

    def cores_chama(self) -> dict[int, int]:
        return {i: _rgb(c) for i, c in CHAMA_CORES.items()}

    def quadro_chama(self, q: int) -> QImage:
        def fazer():
            w = PAINEL[2] // CEL
            return _pintar(self.chama.copy(q * w, 0, w, PAINEL[3] // CEL), self.cores_chama(), CEL)
        return self._memo(("chama", q), fazer)

    def vidro_aceso(self, md: str, degrau: int, sky) -> QImage:
        def fazer():
            rampa = self.rampa()
            idx = RAMPA_DEGRAU[degrau]
            baixa = 1 if md == "fraca" else 0
            tab = {1: _rgb(self.moldura(sky))}
            for c in range(4):
                cor = _rgb(rampa[max(0, idx[c] - baixa)])
                tab[2 + c] = tab[6 + c] = cor
            return _pintar(self.vidro, tab)
        return self._memo(("vidro", md, degrau, _ceu_key(sky)), fazer)

    def moldura(self, sky) -> QColor:
        """Cor do caixilho: a dos montantes da arte, graduada pela hora."""
        def fazer():
            img = recorte(VIDRO, sky)
            if img is None:
                return QColor("#3c1a14")
            cores = _amostra(img, (69, 562, 2, 18), VIDRO[0], VIDRO[1]) + \
                _amostra(img, (100, 562, 2, 18), VIDRO[0], VIDRO[1])
            return _mediana(cores)
        return self._memo(("moldura", _ceu_key(sky)), fazer)

    def vidro_apagado(self, sky) -> QImage:
        """De dia: vidro escuro (o caixilho puxado para a pedra ao lado) e o reflexo mais claro."""
        def fazer():
            mold = self.moldura(sky)
            pedra = QColor("#5a4a5e")
            caixa = (2, 540, 40, 56)
            img = recorte(caixa, sky)
            if img is not None:
                pedra = _mediana(_amostra(img, caixa, caixa[0], caixa[1]))
            corpo = _mix(mold, pedra, 0.45)
            reflexo = _mix(corpo, (236, 228, 240), 0.16)
            tab = {1: _rgb(mold)}
            for c in range(4):
                tab[2 + c] = _rgb(_mix(corpo, mold, 0.08 * c))
                tab[6 + c] = _rgb(reflexo)
            return _pintar(self.vidro, tab)
        return self._memo(("vidro_apagado", _ceu_key(sky)), fazer)

    def halo_img(self, md: str, degrau: int) -> QImage:
        def fazer():
            k = FORCA_MODO[md] * HALO_DEGRAU[degrau]
            return _pintar(self.halo, {n: _luz(LUZ_QUENTE, a * k) for n, a in HALO_NIVEL.items()}, CEL)
        return self._memo(("halo", md, degrau), fazer)

    # -- tela

    def cores_tela(self, sky) -> dict:
        """Fundo da tela por linha, lilás claro (barras), lilás do contorno do gato e o texto apagado."""
        def fazer():
            img = recorte(TELA, sky)
            x0, y0 = TELA[0], TELA[1]
            fundo: dict[int, QColor] = {}
            if img is None:
                return {"fundo": {}, "claro": QColor("#c88cf0"), "olho": QColor("#e8b4f4"),
                        "texto": QColor("#9a5ae0")}
            for y in range(y0, y0 + TELA[3]):
                cs = [QColor(img.pixel(x - x0, y - y0)) for x in range(1094, 1170, 3)
                      if self.tela.pixelIndex(x - x0, y - y0)]
                if cs:
                    m = _lum(_mediana(cs))
                    fundo[y] = _mediana([c for c in cs if _lum(c) <= m + 18] or cs)
            for y in range(y0, y0 + TELA[3]):  # linhas sem amostra: a vizinha mais perto
                if y not in fundo and fundo:
                    fundo[y] = fundo[min(fundo, key=lambda v: abs(v - y))]
            claro = _mediana(_amostra(img, (1116, 250, 54, 3), x0, y0))
            olho_px = _amostra(img, (1132, 295, 9, 9), x0, y0) + _amostra(img, (1154, 295, 8, 9), x0, y0)
            olho_px.sort(key=_lum)
            olho = _mediana(olho_px[-len(olho_px) // 4:])
            meio = fundo.get(306, QColor("#6e20d0"))
            return {"fundo": fundo, "claro": claro, "olho": olho, "texto": _mix(meio, claro, 0.5)}
        return self._memo(("cores_tela", _ceu_key(sky)), fazer)

    def fundo_terminal(self, sky) -> QImage:
        """A área do terminal limpa (fundo da tela por linha), dentro da máscara da tela."""
        def fazer():
            cores = self.cores_tela(sky)["fundo"]
            x0, y0, w, h = TERMINAL
            img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
            img.fill(0)
            for ya, yb, xmax in TERM_APAGA:
                for y in range(ya, yb + 1):
                    c = cores.get(y)
                    if c is None:
                        continue
                    for x in range(x0, xmax + 1):
                        if self.tela.pixelIndex(x - TELA[0], y - TELA[1]):
                            img.setPixel(x - x0, y - y0, _rgb(c))
            return img
        return self._memo(("fundo_terminal", _ceu_key(sky)), fazer)

    def olho(self, quadro: str, sky) -> QImage:
        def fazer():
            cores = self.cores_tela(sky)
            w, h = OLHO_TAM
            q = {"meio": 0, "fechado": 1}[quadro]
            img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
            img.fill(0)
            for y in range(h):
                fundo = cores["fundo"].get(OLHOS[0][1] + y)
                for x in range(w):
                    v = self.olhos.pixelIndex(q * w + x, y)
                    if v == 1 and fundo is not None:
                        img.setPixel(x, y, _rgb(fundo))
                    elif v == 2:
                        img.setPixel(x, y, _rgb(cores["olho"]))
            return img
        return self._memo(("olho", quadro, _ceu_key(sky)), fazer)

    def brilho_img(self, md: str) -> QImage:
        def fazer():
            k = BRILHO_MODO[md]
            return _pintar(self.brilho, {n: _luz(LUZ_TELA, a * k) for n, a in BRILHO_NIVEL.items()})
        return self._memo(("brilho", md), fazer)

    def scan_img(self) -> QImage:
        return self._memo(("scan",), lambda: _pintar(self.tela, {255: _luz(LUZ_TELA, SCAN_LUZ)}))


# ---------------------------------------------------------------- estado (sem Qt)


def _sorteio(rng: random.Random, faixa: tuple[float, float]) -> float:
    return rng.uniform(*faixa)


class Fogo:
    """A chama da lanterna: desenho atual (0..3) e degrau do halo (0..2). Avança uma vez por
    ``mono`` (a luz e a chama leem o mesmo estado)."""

    def __init__(self, rng: random.Random) -> None:
        self.rng = rng
        self.degrau = 1
        self.quadro = 1
        self.modo: str | None = None
        self._prox_q: float | None = None
        self._prox_d: float | None = None
        self._t: float | None = None

    def avancar(self, mono: float, sky) -> None:
        if mono == self._t:
            return
        self._t = mono
        md = modo(sky)
        if md != self.modo:
            self.modo, self._prox_q, self._prox_d = md, None, None
            if md == "fraca":
                self.degrau = min(self.degrau, 1)
                if self.quadro not in QUADROS_DO_DEGRAU[self.degrau]:
                    self.quadro = QUADROS_DO_DEGRAU[self.degrau][0]
        if md == "apagada":
            return
        r = self.rng
        if self._prox_d is None or not (self._prox_d - 10 <= mono <= self._prox_d + 5):
            self._prox_d = mono + _sorteio(r, DEGRAU_S)  # começo ou o relógio pulou (suspensão)
            self._prox_q = mono + _sorteio(r, CHAMA_S)
            return
        topo = 2 if md == "forte" else 1
        if mono >= self._prox_d:
            d = self.degrau
            d = 1 if d <= 0 else topo - 1 if d >= topo else d + r.choice((-1, 1))
            self.degrau = d
            self._prox_d = mono + _sorteio(r, DEGRAU_S)
            self._prox_q = mono  # a chama muda junto com o halo (uma repintura só)
        if mono >= self._prox_q:
            self.quadro = r.choice([q for q in QUADROS_DO_DEGRAU[self.degrau] if q != self.quadro])
            self._prox_q = mono + _sorteio(r, CHAMA_S)

    def prazo(self, mono: float) -> float:
        if self.modo == "apagada" or self._prox_q is None or self._prox_d is None:
            return mono + 30.0
        return min(self._prox_q, self._prox_d)


def _linha(rng: random.Random, maximo: int, minimo: int = 2) -> tuple[int, ...]:
    """Palavras (tamanhos em células, separadas por 1 célula vazia) que cabem em ``maximo``."""
    alvo = rng.randint(minimo, maximo)
    out: list[int] = []
    usado = 0
    while True:
        resta = alvo - usado - (1 if out else 0)
        if resta < 1:
            break
        n = rng.randint(1, min(3, resta))
        out.append(n)
        usado += n + (1 if len(out) > 1 else 0)
    return tuple(out)


def _celulas(palavras: tuple[int, ...], col0: int = 0) -> list[int]:
    out, c = [], col0
    for n in palavras:
        out += list(range(c, c + n))
        c += n + 1
    return out


class Monitor:
    """O que a tela mostra: olhos do gato, terminal (linhas, comando, cursor) e scanline."""

    def __init__(self, rng: random.Random) -> None:
        self.rng = rng
        self.olhos: str | None = None  # None (abertos), "meio", "fechado"
        self.cursor = True
        # linhas de saída: ("saida" | "comando", palavras); a última fica logo acima do prompt
        self.linhas: list[tuple[str, tuple[int, ...]]] = [("saida", _linha(rng, SAIDA_MAX)) for _ in range(3)]
        self.linhas.insert(1, ("comando", _linha(rng, COMANDO_MAX, 1)))
        self.estado = "ocioso"  # | "digitando" | "rodando"
        self.alvo: tuple[int, ...] = ()  # comando sendo digitado
        self.digitadas = 0  # células do comando já à vista
        self.saidas = 0  # linhas que ainda vão sair
        self.scan: int | None = None  # linha (células) da scanline; None = pausa
        self._t: float | None = None
        self._piscada: list[tuple[str | None, float]] = []
        self._prox: dict[str, float] = {}

    # -- tempo

    def _agendar(self, mono: float) -> None:
        r = self.rng
        self._prox = {"piscar": mono + _sorteio(r, PISCAR_S), "cursor": mono + CURSOR_S,
                      "terminal": mono + _sorteio(r, (4.0, 12.0)), "scan": mono + _sorteio(r, (0.5, 3.0))}

    def avancar(self, mono: float) -> None:
        if mono == self._t:
            return
        self._t = mono
        p = self._prox
        if not p or not (min(p.values()) - 60 <= mono <= min(p.values()) + 5):
            self._agendar(mono)  # começo ou o relógio pulou
            self.olhos, self._piscada = None, []
            return
        r = self.rng
        # olhos do gato
        if mono >= p["piscar"]:
            if self._piscada:
                q, dur = self._piscada.pop(0)
                self.olhos = q
                p["piscar"] = mono + dur
            else:
                seq = list(PISCADA) + [(None, 0.0)]
                if r.random() < 0.25:
                    seq = seq[:-1] + [(None, 0.12)] + list(PISCADA) + [(None, 0.0)]
                q, dur = seq.pop(0)
                self.olhos = q
                self._piscada = seq
                p["piscar"] = mono + dur
            if self.olhos is None and not self._piscada:
                p["piscar"] = mono + _sorteio(r, PISCAR_S)
        # terminal
        if self.estado == "ocioso":
            if mono >= p["cursor"]:
                self.cursor = not self.cursor
                p["cursor"] = mono + CURSOR_S
            if mono >= p["terminal"]:
                self.estado, self.alvo, self.digitadas = "digitando", _linha(r, COMANDO_MAX, 1), 0
                self.cursor = True
                p["terminal"] = mono + _sorteio(r, TECLA_S)
                p["cursor"] = float("inf")
        elif mono >= p["terminal"]:
            if self.estado == "digitando":
                total = len(_celulas(self.alvo))
                if self.digitadas < total:
                    self.digitadas += 1
                    espera = TECLA_S if self.digitadas < total else ENTER_S
                    p["terminal"] = mono + _sorteio(r, espera)
                else:  # enter: o comando sobe e o programa começa a escrever
                    self._empurrar(("comando", self.alvo))
                    self.estado, self.alvo, self.digitadas = "rodando", (), 0
                    self.saidas, self.cursor = r.randint(2, 6), False
                    p["terminal"] = mono + _sorteio(r, SAIDA_S)
            else:  # rodando
                self._empurrar(("saida", _linha(r, SAIDA_MAX)))
                self.saidas -= 1
                if self.saidas > 0:
                    p["terminal"] = mono + _sorteio(r, SAIDA_S)
                else:
                    self.estado, self.cursor = "ocioso", True
                    p["cursor"] = mono + CURSOR_S
                    p["terminal"] = mono + _sorteio(r, COMANDO_S)
        # scanline
        if mono >= p["scan"]:
            if self.scan is None:
                self.scan = 0
            else:
                self.scan += 1
                if SCAN_Y[0] + self.scan * CEL_TELA >= SCAN_Y[1]:
                    self.scan = None
            p["scan"] = mono + (SCAN_PASSO_S if self.scan is not None else _sorteio(r, SCAN_PAUSA_S))

    def _empurrar(self, linha: tuple[str, tuple[int, ...]]) -> None:
        self.linhas = (self.linhas + [linha])[-len(LINHAS_Y):]

    def prazo(self, mono: float) -> float:
        return min(self._prox.values()) if self._prox else mono + 1.0


# ---------------------------------------------------------------- elementos (palco.Elemento)


class _Elemento:
    camada = "frente"

    def __init__(self, rec: Recursos) -> None:
        self.rec = rec
        self._visto: object = None

    def _chave(self, sky) -> object:
        raise NotImplementedError

    def _mudou(self, sky) -> bool:
        k = self._chave(sky)
        if k == self._visto:
            return False
        self._visto = k
        return True


class LuzLanterna(_Elemento):
    """Halo (luz somada) e vidros da lanterna: muda quando o degrau da chama ou a hora mudam."""

    RECT = base_rect(*HALO).united(base_rect(*VIDRO))

    def __init__(self, rec: Recursos, fogo: Fogo) -> None:
        super().__init__(rec)
        self.fogo = fogo

    def _chave(self, sky):
        md = modo(sky)
        return (md, self.fogo.degrau if md != "apagada" else None, _ceu_key(sky))

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        self.fogo.avancar(mono, sky)
        return self._mudou(sky), self.fogo.prazo(mono)

    def rects(self) -> list[QRectF]:
        return [self.RECT]

    def paint(self, p: QPainter, mono: float, sky) -> None:
        md = modo(sky)
        if md == "apagada":
            blit(p, self.rec.vidro_apagado(sky), VIDRO[0], VIDRO[1])
            return
        d = self.fogo.degrau
        blit(p, self.rec.halo_img(md, d), HALO[0], HALO[1], PLUS)
        blit(p, self.rec.vidro_aceso(md, d, sky), VIDRO[0], VIDRO[1])


class ChamaLanterna(_Elemento):
    """O desenho da chama no vão do meio (só acesa)."""

    RECT = base_rect(*PAINEL)

    def __init__(self, rec: Recursos, fogo: Fogo) -> None:
        super().__init__(rec)
        self.fogo = fogo

    def _chave(self, sky):
        md = modo(sky)
        return None if md == "apagada" else (md, self.fogo.quadro)

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        self.fogo.avancar(mono, sky)
        return self._mudou(sky), self.fogo.prazo(mono)

    def rects(self) -> list[QRectF]:
        return [self.RECT]

    def paint(self, p: QPainter, mono: float, sky) -> None:
        if modo(sky) == "apagada":
            return
        blit(p, self.rec.quadro_chama(self.fogo.quadro), PAINEL[0], PAINEL[1])


class BrilhoTela(_Elemento):
    """Brilho lilás da tela no bisel, no teclado e na mesa; muda só com a hora."""

    RECT = base_rect(*BRILHO)

    def _chave(self, sky):
        return modo(sky)

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        return self._mudou(sky), mono + 30.0

    def rects(self) -> list[QRectF]:
        return [self.RECT]

    def paint(self, p: QPainter, mono: float, sky) -> None:
        blit(p, self.rec.brilho_img(modo(sky)), BRILHO[0], BRILHO[1], PLUS)


class TerminalTela(_Elemento):
    """O terminal da coluna da esquerda: linhas de saída, prompt, comando e cursor."""

    RECT = base_rect(*TERMINAL)

    def __init__(self, rec: Recursos, mon: Monitor) -> None:
        super().__init__(rec)
        self.mon = mon
        self._img: tuple[object, QImage] | None = None

    def _chave(self, sky):
        m = self.mon
        return (tuple(m.linhas), m.alvo, m.digitadas, m.cursor, _ceu_key(sky))

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        self.mon.avancar(mono)
        return self._mudou(sky), self.mon.prazo(mono)

    def rects(self) -> list[QRectF]:
        return [self.RECT]

    def imagem(self, sky) -> QImage:
        k = self._chave(sky)
        if self._img is None or self._img[0] != k:
            self._img = (k, self._desenhar(sky))
        return self._img[1]

    def _desenhar(self, sky) -> QImage:
        m, cores = self.mon, self.rec.cores_tela(sky)
        img = QImage(self.rec.fundo_terminal(sky))
        x0, y0 = TERMINAL[0], TERMINAL[1]
        q = QPainter(img)

        def celula(col: int, y: int, cor: QColor) -> None:
            q.fillRect(TERM_X + col * CEL_TELA - x0, y - y0, CEL_TELA, CEL_TELA, cor)

        base = len(LINHAS_Y) - len(m.linhas)
        for i, (tipo, palavras) in enumerate(m.linhas):
            y = LINHAS_Y[base + i]
            if tipo == "comando":
                celula(0, y, cores["claro"])
                for c in _celulas(palavras, 2):
                    celula(c, y, cores["claro"])
            else:
                for c in _celulas(palavras):
                    celula(c, y, cores["texto"])
        celula(0, PROMPT_Y, cores["claro"])  # prompt
        cels = _celulas(m.alvo, 2)[:m.digitadas]
        for c in cels:
            celula(c, PROMPT_Y, cores["claro"])
        if m.cursor:
            celula((cels[-1] + 2) if cels else 2, PROMPT_Y, cores["claro"])
        q.end()
        return img

    def paint(self, p: QPainter, mono: float, sky) -> None:
        blit(p, self.imagem(sky), TERMINAL[0], TERMINAL[1])


class OlhosTela(_Elemento):
    """As pálpebras do gato da tela (só durante a piscada)."""

    RECT = base_rect(OLHOS[0][0], OLHOS[0][1], OLHOS[1][0] + OLHO_TAM[0] - OLHOS[0][0], OLHO_TAM[1])

    def __init__(self, rec: Recursos, mon: Monitor) -> None:
        super().__init__(rec)
        self.mon = mon

    def _chave(self, sky):
        return (self.mon.olhos, _ceu_key(sky) if self.mon.olhos else None)

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        self.mon.avancar(mono)
        return self._mudou(sky), self.mon.prazo(mono)

    def rects(self) -> list[QRectF]:
        return [self.RECT]

    def paint(self, p: QPainter, mono: float, sky) -> None:
        if self.mon.olhos is None:
            return
        img = self.rec.olho(self.mon.olhos, sky)
        for x, y in OLHOS:
            blit(p, img, x, y)


class ScanlineTela(_Elemento):
    """A faixa clara que desce pela tela (luz somada, só dentro da máscara da tela)."""

    def __init__(self, rec: Recursos, mon: Monitor) -> None:
        super().__init__(rec)
        self.mon = mon
        self._antes: int | None = None
        self._agora: int | None = None

    def _chave(self, sky):
        return self.mon.scan

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        self.mon.avancar(mono)
        antes = self._visto
        mudou = self._mudou(sky)
        if mudou:
            self._antes, self._agora = antes, self.mon.scan
        else:
            self._antes = None
        return mudou, self.mon.prazo(mono)

    @staticmethod
    def faixa(n: int) -> tuple[int, int, int, int]:
        return (TELA[0], SCAN_Y[0] + n * CEL_TELA, TELA[2], CEL_TELA)

    def rects(self) -> list[QRectF]:
        return [base_rect(*self.faixa(n)) for n in (self._antes, self._agora) if isinstance(n, int)]

    def paint(self, p: QPainter, mono: float, sky) -> None:
        n = self._agora
        if n is None:
            return
        x, y, w, h = self.faixa(n)
        blit(p, self.rec.scan_img(), TELA[0], TELA[1], PLUS,
             QRect(x - TELA[0], y - TELA[1], w, h))


def criar(semente: int | None = None) -> list:
    """Os elementos das luzes, na ordem de pintura (``palco.CENARIO``). Sem as imagens, nenhum."""
    rec = Recursos()
    if not rec.ok():
        return []
    r = random.Random(semente)
    fogo = Fogo(random.Random(r.random()))
    mon = Monitor(random.Random(r.random()))
    return [LuzLanterna(rec, fogo), ChamaLanterna(rec, fogo), BrilhoTela(rec), TerminalTela(rec, mon),
            OlhosTela(rec, mon), ScanlineTela(rec, mon)]


__all__ = ["BrilhoTela", "ChamaLanterna", "Fogo", "LuzLanterna", "Monitor", "OlhosTela", "Recursos",
           "ScanlineTela", "TerminalTela", "base_rect", "blit", "criar", "forca", "modo"]
