"""As seis bandeiras da equipe Pokémon na viga do santuário (PROPOSTA-jogos-e-luz §3.3; lugar E1).

Só com ``[hud] pokemon_equipe = true`` e um jogo com leitor aberto. Quem lê o save é o ``pokemon_vigia``; a
tela recebe a equipe por ``Bandeiras.definir`` (linha da interface) e cada ``Bandeira`` é um elemento do
palco, atrás dela, no plano do ambiente: recebe a luz da hora como as peças do cenário. O brilho (clarão e
estrelinhas) tem luz própria: na GPU vai à camada ``vivo`` por ``paint_brilho``.

Nada é seco. Um só contador, ``passo``, faz tudo: 0 = nada, 1 a ``VARA`` = a vara cresce do meio com o pano
enrolado e as ponteiras saltam no fim; até ``ABERTA`` = o rolo desce, acelerando, e o pano quica, com um
clarão em diagonal e estrelas em volta. Vaga vazia para na vara. Trocou: enrola, muda e desce de novo. Subiu
de nível: clarão dourado e o número vira como uma placa. Desmaiado: o pano perde a cor, a corda da direita
cede e a vara cai daquele lado. Brilhante: estrelinhas de quatro pontas em volta do desenho.

O vento: em calma, a ponta balança devagar (no máximo uma repintura por segundo). Numa rajada do
``vivo_tecnica.Vento`` a onda desce pelo pano, da vara à ponta, e a rajada passa de uma bandeira à outra, da
esquerda para a direita.

O pano é pixel art na grade de 2 px do cenário (``CEL``): contorno escuro puxado para o roxo, barra, costura,
dobras com luz da esquerda, bainha sob a vara e um medalhão claro atrás do desenho, que ganha sombra. As cores
vêm da paleta do próprio desenho (``paleta``: o pano na cor principal, a barra na segunda cor viva); sem
desenho, o pano no primeiro tipo e a barra no segundo (ou latão, com um tipo só). Faltando o desenho, ele
baixa sozinho (``pokemon_icones``) e a bandeira enrola e desce de novo com ele.

O desenho é de terceiros e mora fora do repo: ``<$MAGI_SANTUARIO_DIR>/jogos/pokemon/<número>[-<forma>]
[-brilhante].png`` (ou ``ovo.png``; os de batalha em ``batalha/``). Cada ``Molde`` diz o tamanho da bandeira
e de onde vem o desenho, sempre inteiro (1:1 ou 2× sem filtro) e só se o recorte opaco couber. Sem ele, a
bandeira mostra a bola e o nível. O log nunca diz quem é.
"""
from __future__ import annotations

import logging
import math
import os
import random
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, QRectF, Qt
from PySide6.QtGui import QBitmap, QColor, QFont, QImage, QPainter, QRegion

from . import fonts, pokemon_icones, vivo_tecnica
from . import pokemon_dados as dados
from . import santuario_pontos as sp

log = logging.getLogger(__name__)

N = 6
Y0 = 616  # px QHD: logo abaixo da viga da frente (que acaba em 615); na GPU ela tampa o que pende mais acima
CEL = 2  # a grade da arte do cenário
MARGEM = 8  # dos lados: as ponteiras, o vento e as estrelas
QUEDA = 3  # células que a ponta direita cai no desmaio
VARA, ABERTA = 4, 12
QUADRO_S = 0.1
ESCALONA_S = 0.25  # desenrolam uma a uma
CLARAO = 10  # quadros
BALANCO_S, OLHAR_S = 6.0, 1.0  # calma: período do balanço e de quanto em quanto se olha
RAJADA_S = 0.2  # na rajada, um quadro da onda a cada RAJADA_S
ONDA_Q = 6  # quadros de uma volta da onda
ATRASO_S = 0.15  # a rajada chega a cada bandeira este tanto depois da vizinha da esquerda
ESTRELAS = (20.0, 40.0)
ESTRELAS_Q = 12
PX_NIVEL = 26


@dataclass(frozen=True)
class Molde:
    """O tamanho de uma bandeira e de onde vem o desenho (``fontes``: (subpasta, escala) por ordem)."""

    nome: str
    larg: int
    alt: int
    x0: int       # px QHD do pano da primeira
    passo_x: int  # de uma bandeira à outra
    desenho: QRect
    nivel: QRect
    fontes: tuple[tuple[str, int], ...]
    bico: int = 12      # px da ponta em V
    px_nivel: int = 26  # a fonte do número
    bola_r: int = 8     # a bola da ponta

    @property
    def fundo(self) -> int:
        """Onde o pano começa a fechar na ponta (px)."""
        return self.ponta - self.bico

    @property
    def ponta(self) -> int:
        return self.alt - CEL


# a de hoje: seis de 64 × 84 no vão grande da viga (870 a 1480), o ícone pequeno 1:1
ICONE = Molde("icone", 64, 84, 893, 100, QRect(2, 12, 60, 36), QRect(0, 47, 64, 23), (("", 1),))
# maiores (a comparação): 84 × 124 a cada 102 px; a bola da ponta acaba em y 740, e a cabeça dela começa
# em ≈ 745 (só o desmaio leva o canto direito 6 px abaixo)
BATALHA = Molde("batalha", 84, 124, 878, 102, QRect(2, 12, 80, 80), QRect(0, 90, 84, 24),
                (("batalha", 1), ("", 2), ("", 1)), bico=10)
ICONE_2X = Molde("icone-2x", 84, 124, 878, 102, QRect(2, 12, 80, 80), QRect(0, 90, 84, 24),
                 (("", 2), ("", 1)), bico=10)
MOLDES = {m.nome: m for m in (ICONE, BATALHA, ICONE_2X)}
MOLDE = ICONE  # o que a tela usa

# o vão da viga do quarto onde as seis ficam (px QHD): a vaga ``varal`` de um cenário inteiro é medida dele
VARAL_QUARTO = (870, Y0)

# os nomes de antes (a de hoje)
X0, PASSO_X, LARG, ALT = ICONE.x0, ICONE.passo_x, ICONE.larg, ICONE.alt
DESENHO, NIVEL = ICONE.desenho, ICONE.nivel

#: de onde vem a cor do pano: "paleta" (do desenho do Pokémon; aprovada pelo Pedro em 2026-12-04) ou "tipo"
CORES_PANO = "paleta"
CORES = {
    "normal": "#8d8a78", "fogo": "#c9552b", "agua": "#3f72c4", "planta": "#4f9440", "eletrico": "#c79a1c",
    "gelo": "#5ba6ab", "lutador": "#a3352f", "venenoso": "#8a3f93", "terra": "#a9853f", "voador": "#7c79c2",
    "psiquico": "#c84a78", "inseto": "#8a9a22", "pedra": "#8f7d38", "fantasma": "#5f4c87",
    "dragao": "#5a3fc0", "sombrio": "#57463b", "aco": "#7d7f9c", "fada": "#c271a0",
}
BOLAS = {"great": "#3b6fd0", "ultra": "#33333c", "master": "#7a3fa8", "premier": "#e6e2da",
         "safari": "#4f7a38", "net": "#2f8f98", "dive": "#3a86c8", "nest": "#6c9a3c",
         "luxury": "#2a2430", "dusk": "#2f5a38",
         "heal": "#d878a0", "quick": "#3d7fd0", "cherish": "#a82828", "friend": "#4f9440", "moon": "#3c5a80"}
BOLA_COMUM = "#cf3b35"
CINZA = "#6b6a70"
MADEIRA, MADEIRA_CLARA, MADEIRA_ESCURA = "#4a2f2a", "#7a5240", "#2b1a1e"
LATAO = ("#5a3a1c", "#9a6a2a", "#d2a446", "#ffe39a")  # contorno, sombra, base, luz
CORDA, CORDA_ESCURA = "#c2a676", "#6e5638"
TINTA, CREME, OURO, ROXO = "#1a1224", "#fff3d6", "#ffd45e", "#3b2a5c"
VAZIA = "vazia"  # vaga da equipe sem ninguém: só a vara, com o pano recolhido
NEUTRA = (0, 0, 0)  # a onda parada: (viés, amplitude, fase)

# a rampa de cada cor: contorno, sombra funda, sombra, base, luz, brilho
CON, SF, SOM, BAS, LUZ, BRI = range(6)


def pasta_desenhos() -> Path:
    raiz = os.environ.get("MAGI_SANTUARIO_DIR")
    fora = Path(raiz).expanduser() if raiz else Path.home() / ".local" / "share" / "magi" / "santuario"
    return fora / "jogos" / "pokemon"


def _recorte(img: QImage) -> QImage | None:
    img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    r = QRegion(QBitmap.fromImage(img.createAlphaMask())).boundingRect()
    return None if r.isEmpty() else img.copy(r)


def carregar_desenho(p, pasta: Path | None = None, molde: Molde = ICONE) -> QImage | None:
    """O desenho de ``p`` (``pokemon_save.Pokemon``) sem as sobras, já na escala do molde; ``None`` = não
    há ou não cabe. Outra forma nunca usa o desenho da comum."""
    if p.ovo:
        nomes = ["ovo"]
    else:
        base = f"{p.nacional}-{p.forma}" if p.forma else str(p.nacional)
        nomes = [f"{base}-brilhante", base] if p.brilhante else [base]
    pasta = pasta or pasta_desenhos()
    area = molde.desenho
    for sub, k in molde.fontes:
        for nome in nomes:
            img = QImage(str((pasta / sub if sub else pasta) / f"{nome}.png"))
            if img.isNull() or max(img.width(), img.height()) > 512:
                continue
            r = _recorte(img)
            if r is None or r.width() * k > area.width() or r.height() * k > area.height():
                continue
            if k != 1:  # inteiro e sem filtro: cada pixel vira um quadrado de k × k
                r = r.scaled(r.width() * k, r.height() * k, Qt.AspectRatioMode.IgnoreAspectRatio,
                             Qt.TransformationMode.FastTransformation)
            return r
    return None


def paleta(desenho: QImage | None) -> tuple[QColor, QColor] | None:
    """As duas cores do próprio Pokémon (pedido do Pedro, 2026-12-04): a mais presente no desenho vira o pano e a
    mais presente de outro matiz vira a barra. Fora o contorno escuro e os brilhos quase brancos. None = sem
    desenho ou sem cor (fica a cor do tipo)."""
    if desenho is None or desenho.isNull():
        return None
    img = desenho.convertToFormat(QImage.Format.Format_ARGB32)
    conta: dict[tuple[int, int, int], list] = {}
    for y in range(img.height()):
        for x in range(img.width()):
            c = QColor.fromRgba(img.pixel(x, y))
            if c.alpha() < 200:
                continue
            h, sat, v, _ = c.getHsv()
            if v < 60 or (sat < 40 and v > 215):  # contorno e brilho
                continue
            chave = (-1 if sat < 40 else h // 15, sat // 64, v // 64)
            par = conta.setdefault(chave, [0, 0, 0, 0])
            par[0] += 1
            par[1] += c.red()
            par[2] += c.green()
            par[3] += c.blue()
    if not conta:
        return None
    grupos = sorted(conta.items(), key=lambda kv: -kv[1][0])

    def media(par) -> QColor:
        n = par[0]
        return QColor(round(par[1] / n), round(par[2] / n), round(par[3] / n))

    base = media(grupos[0][1])
    bh = base.hsvHue()
    total = sum(par[0] for _, par in grupos)
    barra = None
    for viva in (True, False):  # primeiro uma cor viva (o vermelho dos espinhos), senão um tom bem diferente
        for chave, par in grupos[1:]:
            c = media(par)
            if par[0] < total * 0.02 or (viva and c.hsvSaturation() < 90):
                continue
            dh = 180 if c.hsvHue() < 0 or bh < 0 else min(abs(c.hsvHue() - bh), 360 - abs(c.hsvHue() - bh))
            if dh >= 35 or (not viva and abs(c.value() - base.value()) >= 90):
                barra = c
                break
        if barra is not None:
            break
    if barra is None:
        barra = QColor(LATAO[2])
    # o pano um pouco mais fundo que o desenho, para ele aparecer no medalhão
    return _mix(base.darker(112), ROXO, 0.12), barra


def _mix(a, b, t: float) -> QColor:
    p, q = QColor(a), QColor(b)
    return QColor(*(round(x + (y - x) * t) for x, y in zip(p.getRgb()[:3], q.getRgb()[:3], strict=True)))


def _rampa(cor) -> tuple[int, ...]:
    """Seis tons de uma cor, com a sombra puxada para o roxo do santuário e a luz para o creme."""
    c = QColor(cor)
    tons = (_mix(c.darker(240), TINTA, 0.35), _mix(c.darker(165), ROXO, 0.22), _mix(c.darker(128), ROXO, 0.1),
            c, _mix(c.lighter(118), CREME, 0.1), _mix(c, CREME, 0.42))
    return tuple(t.rgba() for t in tons)


class _Grade:
    """Uma imagem em células de ``CEL`` px; ``imagem()`` a devolve em px, sem filtro."""

    def __init__(self, w: int, h: int) -> None:
        self.w, self.h = w, h
        self.img = QImage(w, h, QImage.Format.Format_ARGB32)
        self.img.fill(0)

    def pinta(self, x: int, y: int, rgba: int) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            self.img.setPixel(x, y, rgba)

    def imagem(self) -> QImage:
        return self.img.scaled(self.w * CEL, self.h * CEL, Qt.AspectRatioMode.IgnoreAspectRatio,
                               Qt.TransformationMode.FastTransformation).convertToFormat(
            QImage.Format.Format_ARGB32_Premultiplied)


def _bola(p: QPainter, cx: int, cy: int, r: int, cor: str) -> None:
    """Uma bola de duas cores em células de ``CEL`` px, com contorno, brilho e o botão."""
    n = r // CEL
    cima = _rampa(cor)
    for j in range(-n, n):
        for i in range(-n, n):
            d = math.hypot(i + 0.5, j + 0.5)
            if d > n:
                continue
            if d < max(1.2, n * 0.3):
                c = QColor(CREME) if d < max(0.8, n * 0.18) else QColor(TINTA)
            elif d > n - 1 or j in (-1, 0):
                c = QColor(TINTA)
            elif j < 0:
                lado = i + 0.5 - (j + 0.5)  # a luz vem de cima, à esquerda
                ton = BRI if lado < -n * 0.9 else SOM if lado > n * 0.9 else BAS
                c = QColor.fromRgba(cima[ton])
            else:
                c = QColor("#c9c1b4" if i + 0.5 > n * 0.35 else "#ece6da")
            p.fillRect(cx + i * CEL, cy + j * CEL, CEL, CEL, c)


def _estrela(p: QPainter, cx: int, cy: int, tam: int, centro: str, braco: str) -> None:
    """Estrela de quatro pontas em células: 1 = um ponto, 2 = cruz, 3 e 4 = braços longos e os cantos."""
    if tam <= 0:
        return
    c, b = QColor(centro), QColor(braco)
    for k in range(1, tam):
        for dx, dy in ((k, 0), (-k, 0), (0, k), (0, -k)):
            p.fillRect(cx + dx * CEL, cy + dy * CEL, CEL, CEL, c if k == 1 and tam > 2 else b)
    if tam >= 3:
        b2 = QColor(b)
        b2.setAlpha(150)
        for dx, dy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            p.fillRect(cx + dx * CEL, cy + dy * CEL, CEL, CEL, b2)
    p.fillRect(cx, cy, CEL, CEL, c)


def _forma(m: Molde) -> tuple[int, int, list[tuple[int, int]]]:
    """(colunas, linhas, [(esq, dir)] por linha) do pano em células; linhas antes do topo = (1, 0)."""
    w, h = m.larg // CEL, m.alt // CEL
    topo, fundo, ponta = 3, m.fundo // CEL, m.ponta // CEL
    linhas = []
    for r in range(h):
        if r < topo or r > ponta:
            linhas.append((1, 0))
        elif r < fundo:
            linhas.append((0, w - 1))
        else:
            k = (r - fundo + 1) / (ponta - fundo + 1)
            esq = min(w // 2 - 1, math.ceil(w / 2 * k))
            linhas.append((esq, w - 1 - esq))
    return w, h, linhas


def pintar_pano(p, desenho: QImage | None, queda: int = 0, nivel: int | None = None, molde: Molde = ICONE,
                numero: bool = True, cores: str = "tipo") -> QImage:
    """A bandeira aberta e parada (``larg`` × ``alt`` do molde), sem a vara. ``nivel``: o número (0 = sem
    número); ``numero=False`` deixa o número para quem chama (o que vira na subida de nível)."""
    tipos = ("normal",) if p.ovo else p.tipos
    apaga = 0.8 * queda / QUEDA
    c1 = _mix(CORES.get(tipos[0], CORES["normal"]), CINZA, apaga)
    barra = _mix(CORES.get(tipos[-1], CORES["normal"]), CINZA, apaga) if len(tipos) > 1 else _mix(
        LATAO[2], CINZA, apaga)
    pal = paleta(desenho) if cores == "paleta" and not p.ovo else None
    if pal is not None:
        c1, barra = _mix(pal[0], CINZA, apaga), _mix(pal[1], CINZA, apaga)
    corpo, faixa = _rampa(c1), _rampa(barra)
    w, h, linhas = _forma(molde)
    baixo = [max((r for r, (e, d) in enumerate(linhas) if e <= x <= d), default=-1) for x in range(w)]
    g = _Grade(w, h)
    topo = 3
    for r, (e, d) in enumerate(linhas):
        for x in range(e, d + 1):
            dist = min(x - e, d - x, baixo[x] - r)
            if dist == 0:
                cor = corpo[CON]
            elif r <= topo + 1:  # a bainha que abraça a vara (a primeira linha fica sob ela)
                cor = faixa[SF] if r == topo else faixa[SOM]
            elif r == topo + 2:
                cor = corpo[SF] if x % 2 else faixa[SF]  # a costura da bainha
            elif dist == 1:
                cor = faixa[LUZ] if x - e == 1 else faixa[BAS] if d - x == 1 else faixa[BAS]
            elif dist == 2:
                cor = faixa[SOM]
            elif dist == 3 and baixo[x] - r == 3 and (x + r) % 2 == 0:
                cor = faixa[BRI]  # o ponto da costura na bainha de baixo
            else:
                u = (x + 0.5) / w
                v = 0.6 * math.sin(2 * math.pi * u * 2 + 0.7) - 0.55 * (u - 0.45)
                xadrez = (x + r) % 2 == 0
                if r == topo + 3 and xadrez:
                    cor = corpo[SOM]  # a sombra da bainha no pano
                elif v > 0.5 or (v > 0.44 and xadrez):
                    cor = corpo[LUZ]
                elif v < -0.8 or (v < -0.74 and xadrez):
                    cor = corpo[SF]
                elif v < -0.4 or (v < -0.34 and xadrez):
                    cor = corpo[SOM]
                else:
                    cor = corpo[BAS]
            g.pinta(x, r, cor)
    # o medalhão atrás do desenho, do tamanho dele: claro, com o aro em sombra, luz em cima à esquerda
    a = molde.desenho
    bola_r = min(18, a.height() // 2 // CEL * CEL - 2)
    dw, dh = (desenho.width(), desenho.height()) if desenho is not None else (2 * bola_r, 2 * bola_r)
    cx, cy = (a.x() + a.width() / 2) / CEL, (a.y() + a.height() / 2) / CEL
    rx = min(a.width() / 2, dw / 2 + 7) / CEL
    ry = min(a.height() / 2 + 1, dh / 2 + 5) / CEL
    med = _rampa(_mix(c1, CREME, 0.3))
    for r in range(int(cy - ry) - 1, int(cy + ry) + 2):
        for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
            u, v = (x + 0.5 - cx) / rx, (r + 0.5 - cy) / ry
            q = math.hypot(u, v)
            e, d = linhas[r] if 0 <= r < h else (1, 0)
            if q > 1 or not e < x < d:
                continue
            if q > 1 - 1.2 / min(rx, ry):
                g.pinta(x, r, corpo[SF] if u + v > 0.4 else corpo[SOM])
            elif q > 0.55 and u + v < -0.75:
                g.pinta(x, r, med[LUZ])
            elif q > 0.62 and u + v > 0.85:
                g.pinta(x, r, med[SOM])
            else:
                g.pinta(x, r, med[BAS])
    img = g.imagem()
    q = QPainter(img)
    bola = BOLAS.get(dados.bola(p.bola), BOLA_COMUM)
    meio = molde.larg // 2
    if desenho is not None:
        x = a.x() + (a.width() - desenho.width()) // 2
        y = a.y() + (a.height() - desenho.height()) // 2
        sombra = QImage(desenho.size(), QImage.Format.Format_ARGB32_Premultiplied)
        sombra.fill(QColor.fromRgba(corpo[SF]))
        s = QPainter(sombra)
        s.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        s.drawImage(0, 0, desenho)
        s.end()
        q.setOpacity(0.55)
        q.drawImage(x + CEL, y + CEL, sombra)
        q.setOpacity(1 - apaga / 2 if apaga else 1)
        q.drawImage(x, y, desenho)
        q.setOpacity(1)
        _bola(q, meio, molde.ponta - molde.bola_r + 2, molde.bola_r, bola)
    else:
        _bola(q, meio, a.y() + a.height() // 2, bola_r, bola)
    q.end()
    n = (0 if p.ovo else p.nivel) if nivel is None else nivel
    if numero and n:
        q = QPainter(img)
        num = imagem_numero(n, px=molde.px_nivel)
        q.drawImage(_lugar_numero(molde, num), num)
        q.end()
    return img


_numeros: dict[tuple[int, str, int], QImage] = {}


def imagem_numero(n: int, cor: str = CREME, px: int = PX_NIVEL) -> QImage:
    """O nível em pixel: contorno de 2 px, a sombra embaixo e o miolo em ``cor``, sem antisserrilhado."""
    chave = (n, cor, px)
    if chave not in _numeros:
        f = QFont(fonts.font("pixel", px))
        f.setStyleStrategy(QFont.StyleStrategy.NoAntialias)
        img = QImage(px * 3, px + 10, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        q = QPainter(img)
        q.setFont(f)
        caixa = QRect(0, 0, img.width(), img.height())
        voltas = ((0, 4, ROXO), (-2, 2, ROXO), (2, 2, ROXO),  # a sombra embaixo
                  (-2, 0, TINTA), (2, 0, TINTA), (0, -2, TINTA), (0, 2, TINTA))  # o contorno de 2 px
        for dx, dy, c in voltas:
            q.setPen(QColor(c))
            q.drawText(caixa.translated(dx, dy), Qt.AlignmentFlag.AlignCenter, str(n))
        q.setPen(QColor(cor))
        q.drawText(caixa, Qt.AlignmentFlag.AlignCenter, str(n))
        q.end()
        _numeros[chave] = _recorte(img) or img
    return _numeros[chave]


def _lugar_numero(m: Molde, img: QImage) -> QPoint:
    r = m.nivel
    return QPoint(r.x() + (r.width() - img.width()) // 2, r.y() + (r.height() - img.height()) // 2)


def _quem(v) -> tuple | str | None:
    """Quem está na vaga, sem o nível e a vida: mudou isto, a bandeira enrola e desce outra."""
    return v if v is None or v is VAZIA else (v.nacional, v.forma, v.brilhante, v.ovo, v.apelido, v.bola)


# o clarão: as estrelas em volta (quadro de início, x, y relativos ao pano: fração da largura e px de cima)
_ESTRELAS_CLARAO = ((0, -0.06, 0.30), (2, 1.04, 0.52), (4, -0.04, 0.74), (3, 0.5, -0.02))
_ESTRELAS_OURO = _ESTRELAS_CLARAO + ((1, 1.05, 0.18), (5, 0.9, 0.9))
_TAMANHO = (1, 2, 3, 4, 3, 2, 1)
_QUIQUE = (4, 2, -2, 0)  # px a mais (ou a menos) no comprimento do pano, logo que abre
_VIRA = (1, 1, 0.75, 0.5, 0.25, 0.25, 0.5, 0.75, 1, 1)  # a altura do número no clarão dourado
# brilhante: três estrelas em volta do desenho (atraso em quadros, x, y em fração da área do desenho)
_ESTRELAS_BRILHO = ((0, 0.12, 0.1, "#fff6c8"), (3, 0.9, 0.35, "#c8f2ff"), (6, 0.62, 0.95, "#fff6c8"))


class Bandeira:
    """Uma vaga (``palco.Elemento``)."""

    camada, plano = "fundo", "ambiente"

    def __init__(self, i: int, vento: vivo_tecnica.Vento | None = None,
                 rng: random.Random | None = None, molde: Molde = ICONE) -> None:
        self.i, self.vento, self.rng, self.molde = i, vento, rng or random.Random(), molde
        self.desloc = (0, 0)  # px QHD: a vaga ``varal`` de um cenário inteiro, em relação à viga do quarto
        self.alvo = None   # o que a equipe diz: None, VAZIA ou um Pokemon
        self.atual = None  # o que está pendurado
        self.passo = 0
        self.queda = 0
        self.onda = NEUTRA
        self._clarao: tuple[int, bool] | None = None  # (quadro, dourado)
        self._nivel = 0  # o número à vista
        self._estrela: int | None = None
        self._prox_estrela: float | None = None
        self._prox_balanco = 0.0
        self._prox_quadro: float | None = None
        self._desenho: QImage | None = None
        self._refazer = False  # o desenho que faltava chegou: enrola e desce de novo com ele
        self._pano: tuple[tuple, QImage] | None = None
        self._quadro_img: tuple[tuple, QImage, QImage | None] | None = None

    @property
    def balanco(self) -> int:
        """O viés da ponta, em células (o nome de antes)."""
        return self.onda[0]

    # -- o tempo

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        if self.alvo is None and self.atual is None and self.passo == 0:
            self._prox_quadro = None
            return False, mono + 1.0
        if self._prox_quadro is None or mono - self._prox_quadro > 1.0:  # começou agora, ou o HUD parou
            self._prox_quadro = mono + (self.i * ESCALONA_S if self.passo == 0 else 0.0)
        mudou = False
        while mono >= self._prox_quadro:
            mudou |= self._quadro(mono)
            self._prox_quadro += QUADRO_S
        if self._parada():
            espera = min(self._prox_balanco, self._prox_estrela or math.inf)
            self._prox_quadro = max(self._prox_quadro, espera) if self.passo == ABERTA else mono + 1.0
        return mudou, self._prox_quadro

    def _parada(self) -> bool:
        certo = VARA if self.atual is VAZIA else ABERTA
        return (self.atual is not None and _quem(self.atual) == _quem(self.alvo) and self.passo == certo
                and self._clarao is None and self._estrela is None and self.queda == self._queda_alvo())

    def _queda_alvo(self) -> int:
        return QUEDA if self.passo == ABERTA and getattr(self.atual, "desmaiado", False) else 0

    def _quadro(self, mono: float) -> bool:
        antes = (self.passo, self.queda, self.onda, self._clarao, self._estrela, self._nivel)
        if self._chegou_desenho():
            self._refazer = True
        mesmo = _quem(self.atual) == _quem(self.alvo) and not self._refazer
        if mesmo and self.atual is not None and self.atual is not VAZIA:
            if self.passo == ABERTA and self.alvo.nivel > self.atual.nivel:
                self._clarao = (0, True)
            elif self._clarao is None and not self.alvo.ovo:
                self._nivel = self.alvo.nivel
            self.atual = self.alvo
        if not mesmo and self.passo <= VARA:  # enrolada: troca
            if self.alvo is not None:
                self._por(self.alvo)
                return True
            if self.passo == 0:
                self._por(None)
        if self.alvo is None:
            certo = 0
        else:  # com outra ainda pendurada (ou a mesma esperando o desenho novo), primeiro enrola
            certo = ABERTA if self.alvo is not VAZIA and mesmo else VARA
        if self.passo != certo:
            if self.passo > certo and (self.queda or self.onda != NEUTRA):  # endireita antes de enrolar
                self.queda = max(0, self.queda - 1)
                self.onda = NEUTRA
            else:
                self.passo += 1 if certo > self.passo else -1
                self._clarao = (0, False) if self.passo == ABERTA else None
                self._estrela = None
        elif self.passo == ABERTA:
            self._viva(mono)
        if self._clarao is not None and antes[3] == self._clarao:
            k, ouro = self._clarao
            if ouro and k == CLARAO // 2:
                self._nivel = self.atual.nivel
            self._clarao = (k + 1, ouro) if k + 1 < CLARAO else None
        return antes != (self.passo, self.queda, self.onda, self._clarao, self._estrela, self._nivel)

    def _viva(self, mono: float) -> None:
        alvo = self._queda_alvo()
        self.queda += (alvo > self.queda) - (alvo < self.queda)
        if mono >= self._prox_balanco:
            self.onda, passo = self._vento(mono)
            self._prox_balanco = mono + passo
        if not self.atual.brilhante:
            self._prox_estrela = None
        elif self._estrela is not None:
            self._estrela = self._estrela + 1 if self._estrela + 1 < ESTRELAS_Q else None
        elif self._prox_estrela is None or mono >= self._prox_estrela:
            if self._prox_estrela is not None:
                self._estrela = 0
            self._prox_estrela = mono + self.rng.uniform(*ESTRELAS)

    def _vento(self, mono: float) -> tuple[tuple[int, int, int], float]:
        """(viés, amplitude, fase) da onda e quando olhar de novo. Desmaiada, o pano pende parado."""
        if self.queda:
            return NEUTRA, OLHAR_S
        f = 1.0
        if self.vento is not None:
            garantir = getattr(self.vento, "_garantir", None)
            if garantir is not None:
                garantir(mono)
            f = self.vento.forca(mono - self.i * ATRASO_S)
        g = max(0.0, min(1.0, f - 1.0))
        if g < 0.08:  # calma: a ponta vai e vem devagar
            b = math.sin(2 * math.pi * mono / BALANCO_S + self.i * 0.9)
            return (round(b), 0, 0), OLHAR_S
        fase = int(mono / RAJADA_S) % ONDA_Q
        return (1 + round(2 * g), 1 if g < 0.5 else 2, fase), RAJADA_S

    def _por(self, v) -> None:
        self.atual, self._pano, self._desenho, self.queda, self._prox_estrela = v, None, None, 0, None
        self._refazer = False
        if v is not None and v is not VAZIA:
            self._nivel = 0 if v.ovo else v.nivel
            self._desenho = carregar_desenho(v, molde=self.molde)
            if self._desenho is None:
                _avisar_falta()
                if not v.ovo:  # baixa sozinho (pokemon_icones); quando chegar, ela troca com animação
                    pokemon_icones.pedir(v.nacional, v.forma, pasta_desenhos())

    def _chegou_desenho(self) -> bool:
        """A pendurada está sem desenho e o dela acabou de baixar."""
        v = self.atual
        return (not self._refazer and v is not None and v is not VAZIA and not v.ovo and self._desenho is None
                and self.passo == ABERTA and pokemon_icones.chegou(v.nacional, v.forma))

    # -- a pintura

    def rects(self) -> list[QRectF]:
        if self.alvo is None and self.atual is None and self.passo == 0 and self._prox_quadro is None:
            return []
        m, (dx, dy) = self.molde, self.desloc
        return [QRectF(sp.base(m.x0 + dx + self.i * m.passo_x - MARGEM), sp.base(Y0 + dy),
                       sp.base(m.larg + 2 * MARGEM),
                       sp.base(m.alt + QUEDA * CEL))]

    def _estado_quadro(self) -> tuple:
        return (self.passo, self.queda, self.onda, self._clarao, self._estrela, self._nivel,
                _quem(self.atual),
                id(self._desenho))

    def imagem(self) -> QImage:
        """O quadro de agora, em px QHD, com a ``MARGEM`` dos lados (o pano e o brilho juntos)."""
        base, brilho = self._imagens()
        if brilho is None:
            return base
        img = base.copy()
        q = QPainter(img)
        q.drawImage(0, 0, brilho)
        q.end()
        return img

    def _imagens(self) -> tuple[QImage, QImage | None]:
        chave = self._estado_quadro()
        if self._quadro_img is None or self._quadro_img[0] != chave:
            self._quadro_img = (chave, *self._montar())
        return self._quadro_img[1], self._quadro_img[2]

    def _novo(self) -> QImage:
        m = self.molde
        img = QImage(m.larg + 2 * MARGEM, m.alt + QUEDA * CEL, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        return img

    def _montar(self) -> tuple[QImage, QImage | None]:
        m = self.molde
        img = self._novo()
        if self.passo == 0:
            return img, None
        q = QPainter(img)
        q.translate(MARGEM, 0)
        tem_pano = self.atual is not None and self.atual is not VAZIA
        desce = estica = 0
        brilho_pano = None
        if self.passo > VARA and tem_pano:
            k = (self.passo - VARA) / (ABERTA - VARA)
            desce = round((m.alt - 6) * k ** 1.5 / CEL) * CEL  # o rolo acelera ao descer
            pano = self._pano_de()
            if self._clarao is not None and not self._clarao[1] and self._clarao[0] < len(_QUIQUE):
                estica = _QUIQUE[self._clarao[0]]
            self._pintar_pano(q, pano, 6 + desce, estica)
            if self.passo == ABERTA:
                self._pintar_numero(q, estica)
                if self._clarao is not None:
                    brilho_pano = self._brilho_do_clarao(pano, estica)
        if self.passo < ABERTA:
            self._pintar_rolo(q, 6 + desce if tem_pano and self.passo > VARA else 6)
        self._pintar_vara(q)
        q.end()
        brilho = None
        if brilho_pano is not None or self._clarao is not None or self._estrela is not None:
            brilho = self._novo()
            q = QPainter(brilho)
            q.translate(MARGEM, 0)
            if brilho_pano is not None:
                self._pintar_pano(q, brilho_pano, m.alt, estica)
            if self._clarao is not None and self.passo == ABERTA:
                self._pintar_estrelas_clarao(q, *self._clarao)
            if self._estrela is not None:
                self._pintar_brilhante(q, self._estrela)
            q.end()
        if self.queda:
            img = self._cair(img)
            brilho = self._cair(brilho) if brilho is not None else None
        return img, brilho

    def _pano_de(self) -> QImage:
        chave = (self.atual.tipos, self.atual.forma, self.atual.bola, self.queda, id(self._desenho))
        if self._pano is None or self._pano[0] != chave:
            pano = pintar_pano(self.atual, self._desenho, self.queda, 0, self.molde, numero=False, cores=CORES_PANO)
            self._pano = chave, pano
        return self._pano[1]

    def _deslocamento(self, y: int) -> int:
        """px que a linha ``y`` do pano anda com o vento: nada junto da vara, o mais na ponta."""
        vies, amp, fase = self.onda
        if not (vies or amp):
            return 0
        t = max(0.0, (y - 8) / (self.molde.alt - 8))
        v = vies * t ** 1.3
        if amp:
            v += amp * t * math.sin(2 * math.pi * fase / ONDA_Q - t * math.pi * 1.6)
        lim = MARGEM // CEL - 1
        return max(-lim, min(lim, round(v))) * CEL

    def _pintar_pano(self, q: QPainter, pano: QImage, ate: int, estica: int) -> None:
        """O pano até a linha ``ate`` (o resto ainda enrolado), com a onda do vento e o quique."""
        meio = self.molde.desenho.bottom() + 1  # o quique estica (ou encolhe) abaixo do desenho
        y = 0
        while y < min(ate, pano.height()):
            dy = estica if y >= meio else 0
            h = min(CEL, ate - y)
            q.drawImage(self._deslocamento(y + dy), y + dy, pano, 0, y, pano.width(), h)
            if estica > 0 and y == meio - CEL:  # preenche o vão repetindo a linha de cima
                for k in range(CEL, estica + CEL, CEL):
                    q.drawImage(self._deslocamento(y + k), y + k, pano, 0, y, pano.width(), CEL)
            y += CEL

    def _pintar_numero(self, q: QPainter, estica: int) -> None:
        if not self._nivel:
            return
        alt = 1.0
        cor = CREME
        if self._clarao is not None and self._clarao[1]:
            k = self._clarao[0]
            alt = _VIRA[k] if k < len(_VIRA) else 1.0
            cor = OURO if 2 <= k <= 7 else CREME
        n = imagem_numero(self._nivel, cor, self.molde.px_nivel)
        lugar = _lugar_numero(self.molde, n)
        if alt < 1:
            h = max(CEL, round(n.height() * alt / CEL) * CEL)
            lugar.setY(lugar.y() + (n.height() - h) // 2)
            n = n.scaled(n.width(), h, Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.FastTransformation)
        y = lugar.y() + (estica if lugar.y() > self.molde.desenho.bottom() else 0)
        q.drawImage(lugar.x() + self._deslocamento(y + n.height() // 2), y, n)

    def _brilho_do_clarao(self, pano: QImage, estica: int) -> QImage:
        """A faixa de luz que corre o pano em diagonal, só onde há pano."""
        k, ouro = self._clarao
        m = self.molde
        img = QImage(pano.size(), QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        q = QPainter(img)
        c = QColor(OURO if ouro else CREME)
        total = m.larg + m.alt * 0.6 + 24
        meio = -12 + total * k / (CLARAO - 2)
        for x in range(0, m.larg, CEL):
            for y in range(0, m.alt, CEL):
                d = abs(x + y * 0.6 - meio)
                if d < 10:
                    c.setAlpha(210 if d < 4 else 110 if d < 7 else 50)
                    q.fillRect(x, y, CEL, CEL, c)
        if ouro and 2 <= k <= 7:  # o número brilha enquanto vira
            r = m.nivel.adjusted(6, 0, -6, 0)
            c.setAlpha(70)
            q.fillRect(r, c)
        q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        q.drawImage(0, 0, pano)
        q.end()
        return img

    def _pintar_estrelas_clarao(self, q: QPainter, k: int, ouro: bool) -> None:
        m = self.molde
        for ini, fx, fy in (_ESTRELAS_OURO if ouro else _ESTRELAS_CLARAO):
            j = k - ini
            if 0 <= j < len(_TAMANHO):
                x = round(m.larg * fx / CEL) * CEL
                y = max(2 * CEL, round(m.alt * fy / CEL) * CEL)
                _estrela(q, x, y, _TAMANHO[j], "#ffffff", OURO if ouro else "#ffe9a8")

    def _pintar_brilhante(self, q: QPainter, k: int) -> None:
        a = self.molde.desenho
        for ini, fx, fy, cor in _ESTRELAS_BRILHO:
            j = k - ini
            if 0 <= j < len(_TAMANHO):
                x = round((a.x() + a.width() * fx) / CEL) * CEL
                y = round((a.y() + a.height() * fy) / CEL) * CEL
                _estrela(q, x + self._deslocamento(y), y, _TAMANHO[j], "#ffffff", cor)

    def _pintar_rolo(self, q: QPainter, y: int) -> None:
        """O pano enrolado: um cilindro com a espiral, do tamanho que a vara já tem."""
        m = self.molde
        meia = self._meia_vara() - 4
        if meia <= 0:
            return
        cor = _mix(CORES["normal"], MADEIRA, 0.35)
        if self.atual is not None and self.atual is not VAZIA and not self.atual.ovo:
            cor = QColor(CORES.get(self.atual.tipos[0], CORES["normal"]))
        r = _rampa(cor)
        x0 = m.larg // 2 - meia
        for j, ton in enumerate((LUZ, BAS, SOM, SF)):
            for x in range(x0, x0 + 2 * meia, CEL):
                c = r[CON] if x in (x0, x0 + 2 * meia - CEL) else r[ton]
                if 0 < j < 3 and (x // CEL + j) % 5 == 0:
                    c = r[SF]  # a espiral
                q.fillRect(x, y + j * CEL, CEL, CEL, QColor.fromRgba(c))

    def _meia_vara(self) -> int:
        m = self.molde
        return (m.larg // 2 + 2) * min(self.passo, VARA) // VARA // CEL * CEL

    def _pintar_vara(self, q: QPainter) -> None:
        """A vara de madeira, com veio, as cordas e as ponteiras de latão (que saltam quando ela acaba de
        crescer)."""
        m = self.molde
        meia = self._meia_vara()
        x0, x1 = m.larg // 2 - meia, m.larg // 2 + meia
        for y, cor in ((2, MADEIRA_CLARA), (4, MADEIRA), (6, MADEIRA_ESCURA)):
            q.fillRect(x0, y, x1 - x0, CEL, QColor(cor))
        for x in range(x0 + 6, x1 - 2, 10):  # o veio
            q.fillRect(x, 4, CEL * 2, CEL, QColor(MADEIRA_ESCURA))
        if self.passo == VARA - 1:  # as ponteiras brotam: um ponto de latão em cada ponta
            for cx in (x0 - CEL, x1):
                q.fillRect(cx, 4, CEL, CEL, QColor(LATAO[3]))
        if self.passo < VARA:
            return
        for x in (6, m.larg - 8):  # as cordas até a viga
            q.fillRect(x, 0, CEL, CEL, QColor(CORDA))
            q.fillRect(x, 2, CEL, CEL, QColor(CORDA_ESCURA))
        for cx in (-6, m.larg):
            self._ponteira(q, cx, 2)

    @staticmethod
    def _ponteira(q: QPainter, x: int, y: int) -> None:
        """Uma bola de latão de 3 × 3 células, com a luz em cima à esquerda."""
        con, som, bas, luz = (QColor(c) for c in LATAO)
        for j, linha in enumerate(((None, luz, None), (luz, bas, som), (None, som, None))):
            for i, c in enumerate(linha):
                if c is not None:
                    q.fillRect(x + i * CEL, y + j * CEL, CEL, CEL, c)
        for i, j in ((0, 0), (2, 0), (0, 2), (2, 2)):
            c = QColor(con)
            c.setAlpha(170)
            q.fillRect(x + i * CEL, y + j * CEL, CEL, CEL, c)

    def _cair(self, img: QImage) -> QImage:
        """Desmaio: a corda da direita cede e tudo pende para aquele lado, em colunas de 8 px."""
        out = self._novo()
        q = QPainter(out)
        m = self.molde
        def desce(x: int) -> int:
            return round(self.queda * max(0.0, min(1.0, (x // 8 * 8 - MARGEM) / (m.larg + 6)))) * CEL

        for x in range(0, img.width(), 8):
            q.drawImage(x, desce(x), img, x, 0, 8, img.height())
        if self.passo >= VARA:  # a corda da direita, esticada até onde a vara caiu
            x = MARGEM + m.larg - 8
            q.fillRect(x, 0, CEL, 2 + desce(x), QColor(CORDA_ESCURA))
            q.fillRect(x, 0, CEL, CEL, QColor(CORDA))
        q.end()
        return out

    def _onde(self, p: QPainter) -> QRect:
        d = p.worldTransform().mapRect(self.rects()[0])  # px inteiros do dispositivo: na QHD é 1:1
        return QRect(round(d.x()), round(d.y()), round(d.width()), round(d.height()))

    def paint(self, p: QPainter, mono: float, sky, brilho: bool = True) -> None:
        if not self.passo:
            return
        base, luz = self._imagens()
        r = self._onde(p)
        p.save()
        p.resetTransform()
        p.drawImage(r, base)
        if brilho and luz is not None:
            p.drawImage(r, luz)
        p.restore()

    def paint_brilho(self, p: QPainter, mono: float) -> None:
        """Só o que tem luz própria (o clarão e as estrelas): a tela iluminada o põe por cima da luz."""
        if not self.passo:
            return
        luz = self._imagens()[1]
        if luz is None:
            return
        r = self._onde(p)
        p.save()
        p.resetTransform()
        p.drawImage(r, luz)
        p.restore()

    def __repr__(self) -> str:  # nunca quem está nela
        return f"Bandeira[{self.i}]"


_avisou = False


def _avisar_falta() -> None:
    global _avisou
    if not _avisou:
        _avisou = True
        log.info("bandeiras: falta desenho em santuario/jogos/pokemon; fica a bola com o nível")


class Bandeiras:
    """As seis, para a tela: ``elementos`` entram no palco; ``definir`` recebe a equipe nova ou ``None``."""

    def __init__(self, vento: vivo_tecnica.Vento | None = None, rng: random.Random | None = None,
                 molde: Molde = ICONE) -> None:
        self.molde = molde
        self.elementos = [Bandeira(i, vento, rng, molde) for i in range(N)]

    def definir(self, equipe, desloc: tuple[int, int] = (0, 0)) -> None:
        """``desloc``: onde fica o varal (px QHD, em relação à viga do quarto). Só muda com elas enroladas;
        com uma já à vista, a troca de lugar fica para a próxima vez que enrolarem."""
        vagas = equipe.vagas if equipe is not None else (None,) * N
        for b, v in zip(self.elementos, vagas, strict=True):
            b.alvo = None if equipe is None else VAZIA if v is None else v
            if b.passo == 0:
                b.desloc = desloc


def desloc_do_varal(caixa_base: tuple[float, float, float, float]) -> tuple[int, int]:
    """A vaga ``varal`` (base 1920, ``[[vaga]]`` do tema) → o deslocamento em px QHD das seis, na grade
    ``CEL``, alinhando o canto da vaga ao vão da viga do quarto (``VARAL_QUARTO``)."""
    x, y = (round(c / sp.BASE_K) for c in caixa_base[:2])
    return (round((x - VARAL_QUARTO[0]) / CEL) * CEL, round((y - VARAL_QUARTO[1]) / CEL) * CEL)


__all__ = ["BATALHA", "ICONE", "ICONE_2X", "MOLDES", "Bandeira", "Bandeiras", "Molde", "VAZIA",
           "carregar_desenho", "desloc_do_varal", "imagem_numero", "pasta_desenhos", "pintar_pano"]
