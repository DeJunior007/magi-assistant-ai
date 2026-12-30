"""O cabelo solto da Condessa em toda animação (Pedro, 2026-12-30: "o cabelo dela sempre tá muito duro").

Os quadros da folha ficam parados até 2,5 s e o cabelo congelava junto. Ao lado de cada folha,
``<folha>-cabelo.{png,json}`` (``hud/tools/condessa_cabelo.py``) traz as **variantes do cabelo** do quadro:
um passo a cada ~80 ms, com a onda e o atraso das pontas. A variante não tem cor: é um **mapa** (PNG com
paleta) que diz, para cada pixel, de onde ele vem no próprio quadro. Então:

- nada é pintado (a paleta é a da origem) e o mapa vale igual sobre o quadro já com a roupa do jogo: o recolor
  é feito uma vez por quadro, não uma por variante;
- os índices, as durações, as âncoras e as bocas não mudam: o quadro é o mesmo, só o cabelo sai do lugar.

``Mapas`` guarda os mapas (comprimidos) e os aplica; ``QuadroM.cabelo`` leva os números dos mapas dele, na
ordem do tempo (-1 = o quadro como é). Sem a folha irmã, ``cabelo`` fica vazio e nada muda.
"""

from __future__ import annotations

import json
import logging
import zlib
from collections import OrderedDict
from pathlib import Path

import numpy as np
from PySide6.QtGui import QImage

log = logging.getLogger(__name__)

SUFIXO = "-cabelo"
DX, DY = 11, 5              # o maior deslocamento, em px do sprite
L = 2 * DX + 1
IGUAL, FURO = 0, 255        # códigos do mapa: o pixel fica como é; o pixel fica transparente
VERSAO = 1


def codigo(dx, dy):
    """O código (1..253) de "este pixel vem de (x - dx, y - dy)"."""
    return (np.asarray(dy) + DY) * L + np.asarray(dx) + DX + 1


def ao_lado(folha_json: str | Path) -> Path:
    """O json da folha irmã: ``x-sheet.json`` → ``x-sheet-cabelo.json``."""
    p = Path(folha_json)
    return p.with_name(p.stem + SUFIXO + ".json")


def _deslocamentos() -> np.ndarray:
    d = np.zeros((256, 2), np.int32)
    c = np.arange(L * (2 * DY + 1))
    d[c + 1, 0] = c % L - DX
    d[c + 1, 1] = c // L - DY
    return d


_DESL = _deslocamentos()


class Mapas:
    """Os mapas de todas as folhas; o número de um mapa é a ordem em que ele entrou."""

    def __init__(self) -> None:
        self._dados: list[tuple[int, int, int, int, bytes]] = []    # (x, y, w, h, zlib) no canvas do quadro
        self._prontos: OrderedDict[tuple, tuple] = OrderedDict()
        self.arquivos: list[str] = []

    def __len__(self) -> int:
        return len(self._dados)

    def bytes_comprimidos(self) -> int:
        return sum(len(d[4]) for d in self._dados)

    def caixa(self, n: int, w: int, espelho: bool = False) -> tuple[int, int, int, int] | None:
        """(x, y, w, h) do que o mapa ``n`` mexe no quadro de largura ``w``; ``None`` = nada."""
        if n < 0:
            return None
        x, y, cw, h, _z = self._dados[n]
        return (w - x - cw if espelho else x), y, cw, h

    def mapa(self, n: int) -> np.ndarray:
        """Os códigos do mapa ``n`` (h, w), só na caixa dele."""
        _x, _y, w, h, z = self._dados[n]
        return np.frombuffer(zlib.decompress(z), np.uint8).reshape(h, w)

    def carregar(self, folha_json: str | Path, tags: dict[str, int]) -> dict[str, list[tuple[int, ...]]]:
        """Lê a folha irmã: {tag: [números dos mapas de cada quadro]}; vazio sem ela (ou se não casa com
        ``tags``, {nome: quantos quadros a tag tem na folha})."""
        p = ao_lado(folha_json)
        if not p.exists():
            return {}
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if d["versao"] != VERSAO:
                raise ValueError(f"versão {d['versao']}")
            png = p.with_name(d["imagem"])
            im = QImage(str(png))
            if im.isNull() or im.format() != QImage.Format.Format_Indexed8:
                raise ValueError(f"{png.name}: não é uma PNG com paleta de 8 bits")
            a = np.frombuffer(im.constBits(), np.uint8, count=im.sizeInBytes())
            a = a.reshape(im.height(), im.bytesPerLine())
            novos = []
            for sx, sy, w, h, x, y in d["mapas"]:
                corte = a[sy:sy + h, sx:sx + w]
                if corte.shape != (h, w):
                    raise ValueError("mapa fora da imagem")
                novos.append((x, y, w, h, zlib.compress(corte.tobytes(), 6)))
            base = len(self._dados)
            out = {}
            for nome, quadros in d["tags"].items():
                if tags.get(nome, len(quadros)) != len(quadros):
                    raise ValueError(f"a tag {nome} tem {tags[nome]} quadros, o cabelo {len(quadros)}")
                if any(not -1 <= n < len(novos) for q in quadros for n in q):
                    raise ValueError(f"a tag {nome} pede um mapa que não existe")
                out[nome] = [tuple(n if n < 0 else base + n for n in q) for q in quadros]
        except (OSError, ValueError, KeyError, TypeError) as e:
            log.warning("cabelo solto de %s ilegível (%s): fica o cabelo parado", Path(folha_json).name, e)
            return {}
        self._dados += novos
        self.arquivos += [str(p), str(png)]
        return out

    def _pronto(self, n: int, w: int, espelho: bool) -> tuple:
        """(linhas, colunas, linhas de origem, colunas de origem, furo) do mapa ``n`` no quadro."""
        k = (n, w, espelho)
        r = self._prontos.get(k)
        if r is None:
            x, y, cw, _h, _z = self._dados[n]
            m = self.mapa(n)
            ys, xs = np.nonzero(m)
            c = m[ys, xs]
            furo = c == FURO
            dx, dy = _DESL[c, 0], _DESL[c, 1]
            ys, xs = ys + y, xs + x
            if espelho:
                xs, dx = w - 1 - xs, -dx
            r = self._prontos[k] = (ys, xs, ys - dy, xs - dx, furo if furo.any() else None)
            if len(self._prontos) > 4:
                self._prontos.popitem(last=False)
        return r

    def aplicar(self, a: np.ndarray, n: int, espelho: bool = False,
                corte: tuple[int, int] = (0, 0)) -> np.ndarray:
        """O quadro ``a`` (h, w, 4) com o cabelo no lugar do mapa ``n`` (``a`` não muda); ``corte`` = onde
        ``a`` começa no canvas do quadro (só sem ``espelho``)."""
        if n < 0:
            return a
        ys, xs, oy, ox, furo = self._pronto(n, a.shape[1], espelho)
        if corte != (0, 0):
            ys, oy, xs, ox = ys - corte[1], oy - corte[1], xs - corte[0], ox - corte[0]
            h, w = a.shape[:2]
            fora = (oy < 0) | (oy >= h) | (ox < 0) | (ox >= w)  # além do recorte só há transparente
            if fora.any():
                oy, ox = np.clip(oy, 0, h - 1), np.clip(ox, 0, w - 1)
                furo = fora if furo is None else furo | fora
        px = a[oy, ox]
        if furo is not None:
            px[furo] = 0
        out = a.copy()
        out[ys, xs] = px
        return out

    def aplicar_imagem(self, im: QImage, n: int, espelho: bool = False) -> QImage:
        """``aplicar`` num ``QImage`` de 32 bits (o formato fica o mesmo)."""
        if n < 0:
            return im
        w, h = im.width(), im.height()
        out = im.copy()
        v = np.frombuffer(out.bits(), np.uint32).reshape(h, out.bytesPerLine() // 4)
        ys, xs, oy, ox, furo = self._pronto(n, w, espelho)
        px = v[oy, ox]
        if furo is not None:
            px[furo] = 0
        v[ys, xs] = px
        return out


__all__ = ["DX", "DY", "FURO", "IGUAL", "Mapas", "SUFIXO", "VERSAO", "ao_lado", "codigo"]
