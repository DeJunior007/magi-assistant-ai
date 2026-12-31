"""Santuário (SDD specs/santuario, T1): as camadas do fundo novo da tela principal.

São três camadas do tamanho da tela inteira, feitas por ``hud/tools/santuario_camadas.py`` no tamanho
do monitor DP-1 (2560×1440, ``REF``), e pintadas nesta ordem (de trás para a frente):

1. **céu** (``images/santuario/ceu.webp``, opaco): uma cidade e um horizonte atrás das aberturas;
2. **ambiente** (``ambiente.webp``, com alfa): a varanda de dois andares, a escada, o quiosque. É o
   **plano da Condessa**: ela, os pets (a gata e o Pikachu) e as peças do plano dela andam por ele;
3. **molduras** (``molduras.webp``, com alfa): as caixas dos textos, o card da rádio. Ficam paradas. O livro
   pintado na do topo sai na carga (``tampar_livro``): a moldura é do clima do topo.

Entre o ambiente e as molduras entram as partes vivas (a Condessa, os pets, o cenário): quem pinta é a
tela (``paint_fundo`` → partes vivas → ``paint_molduras``).

DESLOCAMENTO (gancho do parallax, SDD ``santuario-vivo``): ``deslocamento()`` é o deslocamento do
plano do ambiente ``(dx, dy)`` em pixels do dispositivo, ``(0, 0)`` por padrão (``definir_deslocamento``
muda). O ambiente é pintado com ele inteiro; o céu com ``FRACAO_CEU`` vezes ele (D1: o céu anda **mais**,
como numa janela); as molduras (e os textos por cima delas) nunca. **Contrato (V0):** a Condessa, os pets
e as peças do plano do ambiente somam o mesmo ``(dx, dy)`` quando se pintam (a ``TelaSantuario``
translada o painter da cena), para andarem junto com o chão. Folga: o ambiente ganha, na carga, uma
borda estendida de ``borda_ambiente`` px nas laterais (replica a beira, parede escura e lisa; a M0 mediu
±1 px sem ela) e cobre ±3 px; o céu não precisa (só aparece no meio, com ≥ 169 px de margem).

O papel preso no card da rádio é arte de terceiros e não está no repo: as molduras trazem o papel
liso, e se existir ``papel.png`` + ``papel.json`` (``x, y, w, h`` em ``REF``) em ``MAGI_SANTUARIO_DIR``
(padrão ``~/.local/share/magi/santuario/``) ele é colado por cima (o tool grava os dois com
``--papel-saida``). Sem eles a moldura sai como está.

TEMAS (SDD ``santuario-pecas``, design §12): cada camada pode vir de um tema (``definir_montagem``, uma
``santuario_pecas.Montagem``): o ``ceu`` do tema, a pilha de peças no lugar do ``ambiente.webp`` e as molduras
com o musgo. O que for ``None`` é o ``.webp`` de hoje. A fita de LED das molduras do tema (§12.7,
``molduras-led``) é pintada pela tela por cima delas (``paint_led``), com o nível do pulso. Com uma pilha, o
recorte da frente de cima sai dela (``frentes``). A troca com a tela aberta é animada (``santuario_troca``):
enquanto ela corre,
``_EM_TROCA`` tem as camadas em obras. Se o tema traz a luz (três céus, peças apagadas), a ``hora`` entra na
montagem e no cache (``santuario_luz``); no padrão ela não muda um pixel.

Cada camada é reamostrada uma vez para o tamanho do dispositivo e guardada por tamanho (vizinho mais
próximo quando a escala é inteira, suave quando não é), e colada 1:1. O painter vem na base 1920
escalado (como no ``palco``); ``s`` é a escala para o dispositivo.
"""

from __future__ import annotations

import json
import logging
import math
import os
import time
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap, QRegion

from . import pre_carga
from . import santuario_luz as luz
from . import santuario_pecas as pecas
from . import santuario_pontos as sp
from .santuario_pontos import FOLGA_AMBIENTE_BORDA

log = logging.getLogger(__name__)

IMAGES = Path(__file__).resolve().parent.parent / "images"
SANTUARIO_DIR = IMAGES / "santuario"
CEU_PATH = SANTUARIO_DIR / "ceu.webp"
AMBIENTE_PATH = SANTUARIO_DIR / "ambiente.webp"
MOLDURAS_PATH = SANTUARIO_DIR / "molduras.webp"

BASE_W, BASE_H = 1920, 1080  # base lógica da tela (a do painter)
REF = (2560, 1440)  # tamanho das camadas (e das coordenadas do papel.json)
FRACAO_CEU = 3.6  # o céu anda isto vezes o deslocamento do ambiente (D1 do santuario-vivo)
FALLBACK = "#140c29"  # reserva quando falta o céu (ou na faixa descoberta pelo deslocamento)

_deslocamento: tuple[int, int] = (0, 0)


def caminhos() -> dict[str, Path]:
    return {"ceu": CEU_PATH, "ambiente": AMBIENTE_PATH, "molduras": MOLDURAS_PATH}


def deslocamento() -> tuple[int, int]:
    """Deslocamento do plano do ambiente ``(dx, dy)``, em pixels do dispositivo."""
    return _deslocamento


def definir_deslocamento(dx: int, dy: int) -> None:
    global _deslocamento
    _deslocamento = (int(dx), int(dy))


def papel_dir() -> Path:
    env = os.environ.get("MAGI_SANTUARIO_DIR")
    return Path(env).expanduser() if env else Path.home() / ".local" / "share" / "magi" / "santuario"


# ------------------------------------------------------------------ carga e cache

_ORIGINAL: dict[str, QImage | None] = {}
_NO_DISP: dict[tuple, QPixmap] = {}
_montagem = pecas.PADRAO
_hora = luz.Hora()  # só conta quando a montagem traz a luz (``usa_hora``)
#: durante a troca animada: camada ("ceu", "ambiente" já com a borda, "molduras") → pixmap em obras
_EM_TROCA: dict[str, QPixmap] = {}
_FRENTES: dict[tuple, dict[str, tuple[QImage, QRect]]] = {}
_LED: dict[tuple, tuple[QPixmap, list[QRect]] | None] = {}  # (§12.7) só o atual


def limpar_cache() -> None:
    _ORIGINAL.clear()
    _NO_DISP.clear()
    _EM_TROCA.clear()
    _FRENTES.clear()
    _LED.clear()


def montagem() -> pecas.Montagem:
    return _montagem


def definir_montagem(m: pecas.Montagem) -> None:
    """Passa a pintar ``m``, sem animação (para abrir o HUD, e o fim da troca). Chame ``santuario_troca`` para
    trocar com a tela aberta."""
    global _montagem
    _montagem = m
    _EM_TROCA.clear()


def hora() -> luz.Hora:
    return _hora


def definir_hora(h: luz.Hora) -> None:
    global _hora
    _hora = h


def _artes(nome: str, m: pecas.Montagem) -> tuple | None:
    """Os arquivos do tema na camada ``nome``; ``None`` = o arquivo de hoje."""
    if nome == "ceu":
        return (m.ceu,) if m.ceu else None
    if nome == "ambiente":
        return m.pilha
    return (m.molduras, *m.enfeites) if m.molduras or m.enfeites else None


def chave_tema(nome: str, m: pecas.Montagem, h: luz.Hora) -> tuple | None:
    """O que distingue a camada no cache: os arquivos e, se o tema traz a luz, a hora. ``None`` no padrão."""
    artes = _artes(nome, m)
    if nome == "ceu" and (m.ceus or m.planos):
        return (artes, m.ceus, m.planos, h.ceu)
    if nome == "ambiente" and (m.luz or (m.inteiro and m.luzes)):
        return (artes, m.luz, m.acesas, m.luzes, h.cena)
    return artes


def com_planos(img: QImage, m: pecas.Montagem, hora: int, abrir) -> QImage:
    """O céu do tema com os planos dele por cima (o longe, depois o perto), na ``hora`` (0 dia, 1 tarde,
    2 noite). ``abrir``: ``Arte`` → ``QImage`` (quem chama confere o tamanho)."""
    planos = [a for a in (m.plano("longe", hora), m.plano("perto", hora)) if a is not None]
    if planos:
        q = QPainter(img)
        for a in planos:
            q.drawImage(0, 0, abrir(a))
        q.end()
    return img


def _compor(nome: str, m: pecas.Montagem, h: luz.Hora) -> QImage | None:
    """A camada em px QHD (``REF``), do tema ou do arquivo de hoje. Só ``QImage``: serve fora da linha do
    desenho. Uma peça ilegível derruba a camada para o arquivo de hoje."""
    artes = _artes(nome, m)
    argb = QImage.Format.Format_ARGB32_Premultiplied
    if artes is None:
        img = QImage(str(caminhos()[nome]))
        return None if img.isNull() else img.convertToFormat(argb)

    class Ruim(Exception):
        pass

    def abrir(a: pecas.Arte) -> QImage:
        img = QImage(str(a.caminho))
        if img.size() != QSize(*a.caixa[2:]):
            raise Ruim(a.caminho)
        return img.convertToFormat(argb)

    try:
        if nome == "ceu":
            ceus = (*m.ceus, m.ceu) if m.ceus else (m.ceu,) * 3
            de, para, t = h.ceu
            out = com_planos(abrir(ceus[de]), m, de, abrir)
            if m.ceus and t:
                outro = com_planos(abrir(ceus[para]), m, para, abrir)
                q = QPainter(out)
                q.setOpacity(t / 16)
                q.drawImage(0, 0, outro)
                q.end()
            return out
        lanternas, caixas = {}, {}
        imgs = [(a, abrir(a)) for a in artes if a is not None]
        acesas = {a.peca.removeprefix("lanterna-").removesuffix("-acesa"): abrir(a) for a in m.acesas}
    except Ruim as e:
        log.warning("santuário: %s ilegível ou com outro tamanho: %s volta ao de hoje", e, nome)
        return _compor(nome, pecas.PADRAO, h)
    out = QImage(*REF, argb)
    out.fill(Qt.GlobalColor.transparent)
    q = QPainter(out)
    if artes[0] is None:  # o enfeite do tema por cima das molduras de hoje
        q.drawImage(0, 0, QImage(str(caminhos()[nome])).convertToFormat(argb))
    for a, img in imgs:
        q.drawImage(a.caixa[0], a.caixa[1], img)
        if a.peca.startswith("lanterna-"):
            n = a.peca.removeprefix("lanterna-")
            lanternas[n], caixas[n] = img, a.caixa
    q.end()
    if nome == "ambiente" and m.inteiro:   # (I7) o véu (só com ``luz``) e as lâmpadas do tema, sem lanternas
        if m.luz:
            luz.aplicar(out, replace(h, lampadas=(0,) * len(h.lampadas)), m.luz, {}, {}, {})
        luz.aplicar_luzes(out, m.luzes, luz.nivel_noite(h))
    elif nome == "ambiente" and m.luz:
        luz.aplicar(out, h, m.luz, lanternas, acesas, caixas)
    return out


#: (2026-12-06) o livro pintado nas molduras de hoje e nas do night-city (a arte e a
#: fita), em células da arte (480 × 270): (c0, r0, c1, r1), c1/r1 exclusivos. O clima do topo mora ali agora
#: (``santuario_clima_topo``): o livro sai das molduras na carga, antes de reamostrar.
LIVRO = (311, 9, 326, 19)
GRADE = (480, 270)


def _cel(c: int, r: int) -> QRect:
    """A célula ``(c, r)`` da arte em px ``REF``."""
    x0, x1 = (round(k * REF[0] / GRADE[0]) for k in (c, c + 1))
    y0, y1 = (round(k * REF[1] / GRADE[1]) for k in (r, r + 1))
    return QRect(x0, y0, x1 - x0, y1 - y0)


def tampar_livro(img: QImage, apagar: bool = False) -> QImage:
    """``img`` (px ``REF``) sem o livro (``LIVRO``), numa cópia: cada célula vira a mistura das vizinhas de
    fora da esquerda e da direita, na mesma linha (o miolo liso da moldura, sem emenda). ``apagar``: só
    transparente (a fita de LED). Outro tamanho (ou camadas menores que a grade): devolve como veio."""
    if img.isNull() or img.size() != QSize(*REF) or REF[0] < GRADE[0] or REF[1] < GRADE[1]:
        return img
    c0, r0, c1, r1 = LIVRO
    out = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied).copy()
    if apagar:
        cores = [(_cel(c0, r0).united(_cel(c1 - 1, r1 - 1)), QColor(Qt.GlobalColor.transparent))]
    else:
        def media(c: int, r: int) -> tuple[float, ...]:
            cel = _cel(c, r)
            px = [out.pixelColor(x, y) for x in range(cel.left(), cel.right() + 1)
                  for y in range(cel.top(), cel.bottom() + 1)]
            canais = ("red", "green", "blue", "alpha")
            return tuple(sum(getattr(k, n)() for k in px) / len(px) for n in canais)

        cores = []
        for r in range(r0, r1):
            esq, dir_ = media(c0 - 1, r), media(c1, r)
            for c in range(c0, c1):
                f = (c - c0 + 1) / (c1 - c0 + 1)
                mistura = (round(a + (b - a) * f) for a, b in zip(esq, dir_, strict=True))
                cores.append((_cel(c, r), QColor(*mistura)))
    q = QPainter(out)
    q.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
    for ret, cor in cores:
        q.fillRect(ret, cor)
    q.end()
    return out


def _escalar(img: QImage, tamanho: QSize) -> QImage:
    """``img`` no tamanho do dispositivo: vizinho mais próximo se a escala é inteira, suave se não é."""
    if img.size() == tamanho:
        return img
    fator = tamanho.width() / img.width()
    inteiro = fator >= 1 and fator.is_integer() and tamanho.height() == img.height() * fator
    tm = Qt.TransformationMode
    modo = tm.FastTransformation if inteiro else tm.SmoothTransformation
    return img.scaled(tamanho, Qt.AspectRatioMode.IgnoreAspectRatio, modo)


def imagens(nomes: tuple[str, ...], m: pecas.Montagem, tamanho: QSize, h: luz.Hora | None = None
            ) -> dict[str, QImage]:
    """As camadas ``nomes`` de ``m`` no dispositivo, sem tocar nos caches: a troca chama fora da linha do
    desenho. O ambiente vem com a borda estendida; as molduras, com o papel de fora."""
    out = {}
    for nome in nomes:
        img = _compor(nome, m, h or _hora)
        if img is None:
            continue
        if nome == "molduras":
            img = tampar_livro(img)
        chave = _papel_chave() if nome == "molduras" else None
        papel = _papel(chave) if chave else None
        img = _escalar(_com_papel(img, papel) if papel else img, tamanho)
        out[nome] = _com_borda(img, borda_ambiente(tamanho.width())) if nome == "ambiente" else img
    return out


def _recorte(img: QImage, x: int, y: int, tamanho: QSize) -> tuple[QImage, QRect]:
    """``img`` (px QHD, canto em ``x, y``) no dispositivo, reamostrada como as camadas."""
    if tamanho == QSize(*REF):
        return img, QRect(x, y, img.width(), img.height())
    tela = QImage(*REF, QImage.Format.Format_ARGB32_Premultiplied)
    tela.fill(Qt.GlobalColor.transparent)
    q = QPainter(tela)
    q.drawImage(x, y, img)
    q.end()
    r = _no_disp_rect(x, y, img.width(), img.height(), tamanho)
    return _escalar(tela, tamanho).copy(r), r


def _no_disp_rect(x: int, y: int, w: int, h: int, tamanho: QSize) -> QRect:
    f = tamanho.width() / REF[0]
    x0, y0 = math.floor(x * f), math.floor(y * f)
    r = QRect(x0, y0, math.ceil((x + w) * f) - x0, math.ceil((y + h) * f) - y0)
    return r.intersected(QRect(0, 0, tamanho.width(), tamanho.height()))


def frentes(m: pecas.Montagem, tamanho: QSize, ambiente: QImage | None = None, h: luz.Hora | None = None
            ) -> dict[str, tuple[QImage, QRect]]:
    """Os recortes do tema que cobrem a Condessa, pelo arquivo que substituem (``frente-cima.png``,
    ``braseiro.png``, ``braseiro-frente.png``): (imagem, retângulo no dispositivo). Vazio no padrão.
    ``ambiente``: a camada já pronta (com a borda), para não montar de novo."""
    if m.pilha is None and m.braseiro is None:
        return {}
    h = h or _hora
    key = (chave_tema("ambiente", m, h), m.braseiro, tamanho.width(), tamanho.height())
    if key in _FRENTES:
        return _FRENTES[key]
    out = {}
    if m.pilha is not None and not m.inteiro:  # o cenário inteiro tem o ``por-cima`` dele (D10)
        ambiente = ambiente or imagens(("ambiente",), m, tamanho, h).get("ambiente")
        if ambiente is not None:
            r = _no_disp_rect(*sp.FRENTE_CIMA_XY, *sp.FRENTE_CIMA_TAM, tamanho)
            out["frente-cima.png"] = (ambiente.copy(r.translated(borda_ambiente(tamanho.width()), 0)), r)
    if m.braseiro is not None:
        img = QImage(str(m.braseiro.caminho)).convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        x, y, w, alt = m.braseiro.caixa
        if img.size() == QSize(w, alt):
            if m.luz and h.veu[3]:
                luz.escurecer(img, h.veu)
            out["braseiro.png"] = _recorte(img, x, y, tamanho)
            dy = sp.BRASEIRO_BORDA_Y - y
            faixa = pecas.tamanho_png(SANTUARIO_DIR / "braseiro-frente.png")  # a mesma altura da de hoje
            if faixa is not None:
                out["braseiro-frente.png"] = _recorte(img.copy(0, dy, w, faixa[1]), x, y + dy, tamanho)
    _FRENTES.clear()  # só a atual
    _FRENTES[key] = out
    return out


def _original(path: Path) -> QImage | None:
    chave = str(path)
    if chave not in _ORIGINAL:
        img = pre_carga.imagem(chave)
        _ORIGINAL[chave] = None if img.isNull() else img.convertToFormat(
            QImage.Format.Format_ARGB32_Premultiplied)
    return _ORIGINAL[chave]


def camadas_ok() -> bool:
    return all(_original(p) is not None for p in caminhos().values())


PAPEL_VISTA_S = 1.0  # o ``stat`` do papel vale por 1 s: as molduras pedem a chave a cada pintura
_PAPEL_VISTO: list = [None, -1e9, None]  # [de onde (o ambiente), quando (mono), chave]


def _papel_chave() -> tuple | None:
    """Chave do papel de fora (caminho e mtimes) ou ``None`` se ele não existe. Só ``stat``, e com
    o papel lá no máximo um por ``PAPEL_VISTA_S`` para a mesma pasta (sem papel, olha sempre: o
    papel novo aparece na hora). A imagem é lida só quando a chave muda."""
    # o ambiente, e não o ``Path``: montar a pasta a cada pergunta custava mais que o ``stat``
    onde = (os.environ.get("MAGI_SANTUARIO_DIR"), os.environ.get("HOME"))
    agora = time.monotonic()
    if _PAPEL_VISTO[0] == onde and agora - _PAPEL_VISTO[1] < PAPEL_VISTA_S:
        return _PAPEL_VISTO[2]
    pasta = papel_dir()
    png, js = pasta / "papel.png", pasta / "papel.json"
    try:
        chave = (str(png), png.stat().st_mtime_ns, js.stat().st_mtime_ns)
    except OSError:
        _PAPEL_VISTO[0] = None
        return None
    _PAPEL_VISTO[:] = [onde, agora, chave]
    return chave


def _papel(chave: tuple) -> tuple[QImage, QRect] | None:
    png = Path(chave[0])
    try:
        r = json.loads((png.parent / "papel.json").read_text(encoding="utf-8"))
        rect = QRect(int(r["x"]), int(r["y"]), int(r["w"]), int(r["h"]))
    except (OSError, ValueError, KeyError, TypeError):
        return None
    img = QImage(str(png))
    if img.isNull() or rect.isEmpty():
        return None
    return img, rect


@lru_cache(maxsize=4)
def papel_caixa(chave: tuple) -> QRect | None:
    """Só o lugar do papel (px QHD), guardado pela chave: o cartaz pergunta a cada pintura e a cada tick, e
    abrir o PNG para isso era 44% do trabalho do HUD (2026-12-30)."""
    papel = _papel(chave)
    return papel[1] if papel else None


def _com_papel(base: QImage, papel: tuple[QImage, QRect]) -> QImage:
    img, rect = papel
    out = base.copy()
    k = out.width() / REF[0]
    alvo = QRectF(rect.x() * k, rect.y() * k, rect.width() * k, rect.height() * k)
    q = QPainter(out)
    q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, k != 1)
    q.drawImage(alvo, img, QRectF(img.rect()))
    q.end()
    return out


def tamanho_dispositivo(s: float) -> QSize:
    return QSize(round(BASE_W * s), round(BASE_H * s))


def borda_ambiente(largura: int) -> int:
    """A borda estendida do ambiente (px do dispositivo, de cada lado) para a tela de ``largura`` px:
    ``FOLGA_AMBIENTE_BORDA`` px QHD na escala dela, no mínimo ``FOLGA_AMBIENTE_BORDA``."""
    return max(FOLGA_AMBIENTE_BORDA, math.ceil(FOLGA_AMBIENTE_BORDA * largura / REF[0]))


def _com_borda(img: QImage, b: int) -> QImage:
    """``img`` com ``b`` colunas a mais de cada lado, cópias da primeira e da última coluna."""
    w, h = img.width(), img.height()
    out = QImage(w + 2 * b, h, img.format())
    q = QPainter(out)
    q.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
    q.drawImage(b, 0, img)
    esq, dir_ = img.copy(0, 0, 1, h), img.copy(w - 1, 0, 1, h)
    for i in range(b):
        q.drawImage(i, 0, esq)
        q.drawImage(b + w + i, 0, dir_)
    q.end()
    return out


def no_dispositivo(nome: str, tamanho: QSize) -> QPixmap | None:
    """A camada ``nome`` ("ceu", "ambiente", "molduras") reamostrada para ``tamanho`` (pixels do
    dispositivo). Memorizada por nome e tamanho (e, nas molduras, pelo papel de fora)."""
    obra = _EM_TROCA.get(nome) if nome != "ambiente" else None
    if obra is not None and obra.size() == tamanho:
        return obra
    chave = _papel_chave() if nome == "molduras" else None
    tema = chave_tema(nome, _montagem, _hora)
    key = (nome, tamanho.width(), tamanho.height(), chave, tema)
    pm = _NO_DISP.get(key)
    if pm is None:
        base = _original(caminhos()[nome]) if tema is None else _compor(nome, _montagem, _hora)
        if base is None:
            return None
        if nome == "molduras":
            base = tampar_livro(base)
        papel = _papel(chave) if chave else None
        img = _com_papel(base, papel) if papel else base
        pm = QPixmap.fromImage(_escalar(img, tamanho))
        for k in [k for k in _NO_DISP if k[0] == nome]:  # uma por camada: só o tamanho atual
            del _NO_DISP[k]
        _NO_DISP[key] = pm
    return pm


def plano_no_dispositivo(nome: str, tamanho: QSize) -> QPixmap | None:
    """Só o plano ``nome`` (``"longe"``/``"perto"``) do céu do tema, no dispositivo, na hora do céu de agora;
    ``None`` sem planos. As camadas animadas do plano de trás passam por baixo dele."""
    a = _montagem.plano(nome, _hora.ceu[0]) if _montagem.planos else None
    if a is None:
        return None
    key = (f"plano-{nome}", tamanho.width(), tamanho.height(), a.caminho, a.mtime)
    pm = _NO_DISP.get(key)
    if pm is None:
        img = QImage(str(a.caminho))
        if img.isNull() or img.size() != QSize(*a.caixa[2:]):
            return None
        img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        pm = QPixmap.fromImage(_escalar(img, tamanho))
        for k in [k for k in _NO_DISP if k[0] == key[0]]:
            del _NO_DISP[k]
        _NO_DISP[key] = pm
    return pm


def ambiente_estendido(tamanho: QSize) -> tuple[QPixmap | None, int]:
    """O ambiente no dispositivo com a borda estendida das laterais: (pixmap ``2·b`` px mais largo, ``b``).
    Só ele fica em cache (o ambiente sem borda sai do cache depois de usado)."""
    b = borda_ambiente(tamanho.width())
    obra = _EM_TROCA.get("ambiente")
    if obra is not None and obra.size() == QSize(tamanho.width() + 2 * b, tamanho.height()):
        return obra, b
    key = ("ambiente+borda", tamanho.width(), tamanho.height(), b, chave_tema("ambiente", _montagem, _hora))
    pm = _NO_DISP.get(key)
    if pm is None:
        sem = no_dispositivo("ambiente", tamanho)
        if sem is None:
            return None, 0
        pm = QPixmap.fromImage(_com_borda(sem.toImage(), b))
        for k in [k for k in _NO_DISP if k[0] in ("ambiente", "ambiente+borda")]:
            del _NO_DISP[k]
        _NO_DISP[key] = pm
    return pm, b


# ------------------------------------------------------------------ pintura


def _colar(p: QPainter, pm: QPixmap, dx: int = 0, dy: int = 0) -> None:
    """Cola ``pm`` 1:1 no canto da tela mais ``(dx, dy)`` px do dispositivo (o painter vem na base
    1920 escalado; a translação dele é respeitada)."""
    t = p.worldTransform()
    p.save()
    p.resetTransform()
    p.drawPixmap(QPoint(round(t.dx()) + dx, round(t.dy()) + dy), pm)
    p.restore()


def paint_fundo(p: QPainter, s: float, fracao_ceu: float = FRACAO_CEU, fallback: str = FALLBACK) -> None:
    """Céu (com ``fracao_ceu`` do deslocamento) e ambiente (com o deslocamento inteiro)."""
    tam = tamanho_dispositivo(s)
    dx, dy = deslocamento()
    ceu = no_dispositivo("ceu", tam)
    if ceu is None or (dx, dy) != (0, 0):
        p.fillRect(QRectF(0, 0, BASE_W, BASE_H), QColor(fallback))
    if ceu is not None:
        _colar(p, ceu, round(dx * fracao_ceu), round(dy * fracao_ceu))
    amb, b = ambiente_estendido(tam)
    if amb is not None:
        _colar(p, amb, dx - b, dy)


def led_no_dispositivo(tamanho: QSize, m: pecas.Montagem | None = None) -> tuple[QPixmap, list[QRect]] | None:
    """(§12.7) A fita de LED das molduras do tema no dispositivo e os retângulos dela (o que repinta a cada
    degrau do pulso). ``None`` sem fita (a base e os temas sem ``molduras-led``) ou com a arte ilegível."""
    m = m or _montagem
    if m.led is None:
        return None
    key = (m.led, tamanho.width(), tamanho.height())
    if key not in _LED:
        _LED.clear()
        img = QImage(str(m.led.caminho))
        if img.isNull() or img.size() != QSize(*REF):
            log.warning("santuário: a fita de LED %s está ilegível ou com outro tamanho: sem fita",
                        m.led.caminho)
            _LED[key] = None
        else:
            import numpy as np

            from . import santuario_molduras

            img = _escalar(tampar_livro(img, apagar=True), tamanho)  # o livro aceso também sai
            bits = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine() // 4, 4)
            alfa = bits[:, : img.width(), 3]
            rects = [QRect(*r) for r in santuario_molduras.faixas(alfa)]
            _LED[key] = (QPixmap.fromImage(img), rects)
    return _LED[key]


def _luz(p: QPainter, pm: QPixmap, dev: QRect, nivel: float) -> None:
    if nivel <= 0:
        return
    p.setOpacity(min(1.0, nivel))
    p.drawPixmap(dev, pm, dev)
    if nivel > 1:  # o clarão do "tcham": a fita somada de novo, com ``nivel − 1``
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        p.setOpacity(min(1.0, nivel - 1))
        p.drawPixmap(dev, pm, dev)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)


def paint_led(p: QPainter, dev: QRect, tamanho: QSize, base: float, canal: float | None = None,
              canais: list[QRect] | tuple = ()) -> None:
    """A fita por cima das molduras, em px do dispositivo (o painter sem escala): a luz toda com a opacidade
    ``base`` e, dentro de ``canais`` (o risco aceso da fita do metal), com ``canal`` (o pulso)."""
    canal = base if canal is None else canal
    if max(base, canal) <= 0:
        return
    led = led_no_dispositivo(tamanho)
    if led is None:
        return
    pm = led[0]
    p.save()
    p.setClipRect(dev, Qt.ClipOperation.IntersectClip)
    if canal == base or not canais:
        _luz(p, pm, dev, base)
    else:
        dentro = QRegion()
        for r in canais:
            if r.intersects(dev):
                dentro = dentro.united(r.intersected(dev))
        if dentro.isEmpty():
            _luz(p, pm, dev, base)
        else:
            p.save()
            p.setClipRegion(QRegion(dev).subtracted(dentro), Qt.ClipOperation.IntersectClip)
            _luz(p, pm, dev, base)
            p.restore()
            p.setClipRegion(dentro, Qt.ClipOperation.IntersectClip)
            _luz(p, pm, dev, canal)
    p.restore()


def paint_molduras(p: QPainter, s: float) -> None:
    """As molduras (paradas), com o papel de fora colado se existir."""
    pm = no_dispositivo("molduras", tamanho_dispositivo(s))
    if pm is not None:
        _colar(p, pm)
