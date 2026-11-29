"""Santuário (SDD specs/santuario, T1): as camadas do fundo novo da tela principal.

São três camadas do tamanho da tela inteira, feitas por ``hud/tools/santuario_camadas.py`` no tamanho
do monitor DP-1 (2560×1440, ``REF``), e pintadas nesta ordem (de trás para a frente):

1. **céu** (``images/santuario/ceu.webp``, opaco): uma cidade e um horizonte atrás das aberturas;
2. **ambiente** (``ambiente.webp``, com alfa): a varanda de dois andares, a escada, o quiosque. É o
   **plano da Condessa**: ela, os pets (a gata e o Pikachu) e as peças do plano dela andam por ele;
3. **molduras** (``molduras.webp``, com alfa): as caixas dos textos, o card da rádio. Ficam paradas.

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

Cada camada é reamostrada uma vez para o tamanho do dispositivo e guardada por tamanho (vizinho mais
próximo quando a escala é inteira, suave quando não é), e colada 1:1. O painter vem na base 1920
escalado (como no ``palco``); ``s`` é a escala para o dispositivo.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap

from .santuario_pontos import FOLGA_AMBIENTE_BORDA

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


def limpar_cache() -> None:
    _ORIGINAL.clear()
    _NO_DISP.clear()


def _original(path: Path) -> QImage | None:
    chave = str(path)
    if chave not in _ORIGINAL:
        img = QImage(chave)
        _ORIGINAL[chave] = None if img.isNull() else img.convertToFormat(
            QImage.Format.Format_ARGB32_Premultiplied)
    return _ORIGINAL[chave]


def camadas_ok() -> bool:
    return all(_original(p) is not None for p in caminhos().values())


def _papel_chave() -> tuple | None:
    """Chave do papel de fora (caminho e mtimes) ou ``None`` se ele não existe. Só ``stat``: a
    imagem é lida só quando a chave muda."""
    pasta = papel_dir()
    png, js = pasta / "papel.png", pasta / "papel.json"
    try:
        return (str(png), png.stat().st_mtime_ns, js.stat().st_mtime_ns)
    except OSError:
        return None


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


def _com_papel(base: QImage, papel: tuple[QImage, QRect]) -> QImage:
    img, rect = papel
    out = base.copy()
    k = out.width() / REF[0]
    alvo = QRectF(rect.x() * k, rect.y() * k, rect.width() * k, rect.height() * k)
    q = QPainter(out)
    q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, k != 1)
    q.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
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
    base = _original(caminhos()[nome])
    if base is None:
        return None
    chave = _papel_chave() if nome == "molduras" else None
    key = (nome, tamanho.width(), tamanho.height(), chave)
    pm = _NO_DISP.get(key)
    if pm is None:
        papel = _papel(chave) if chave else None
        img = _com_papel(base, papel) if papel else base
        if img.size() != tamanho:
            fator = tamanho.width() / img.width()
            inteiro = fator >= 1 and fator.is_integer() and tamanho.height() == img.height() * fator
            tm = Qt.TransformationMode
            modo = tm.FastTransformation if inteiro else tm.SmoothTransformation
            img = img.scaled(tamanho, Qt.AspectRatioMode.IgnoreAspectRatio, modo)
        pm = QPixmap.fromImage(img)
        for k in [k for k in _NO_DISP if k[0] == nome]:  # uma por camada: só o tamanho atual
            del _NO_DISP[k]
        _NO_DISP[key] = pm
    return pm


def ambiente_estendido(tamanho: QSize) -> tuple[QPixmap | None, int]:
    """O ambiente no dispositivo com a borda estendida das laterais: (pixmap ``2·b`` px mais largo, ``b``).
    Só ele fica em cache (o ambiente sem borda sai do cache depois de usado)."""
    b = borda_ambiente(tamanho.width())
    key = ("ambiente+borda", tamanho.width(), tamanho.height(), b)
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


def paint_molduras(p: QPainter, s: float) -> None:
    """As molduras (paradas), com o papel de fora colado se existir."""
    pm = no_dispositivo("molduras", tamanho_dispositivo(s))
    if pm is not None:
        _colar(p, pm)
