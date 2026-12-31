"""A Condessa animada (pixel art) no palco da tela principal: o ``palco.Ator`` do ``MainScreen``.

Folha: ``hud/images/condessa/condessa-sheet.{png,json}`` (cópia da exportação do Aseprite em
``~/Documentos/condessa-pet/pixel-art/sprites/``; ver o README da pasta).

Divisão do trabalho:

- **diretor** (``hud/wired/diretor.py``, sem Qt): recebe os eventos do HUD (``estado``, ``boca``,
  ``fala``, ``humor``; o ``WiredUI`` repassa) e, a cada ``tick(agora, ocupado=, cabeca=)`` (``agora`` =
  ``time.monotonic()`` em segundos), devolve uma lista de **pedidos**;
- **ator** (este módulo): a cada tick do palco faz ``aplicar(diretor.tick(...))``, toca as tags pelas
  regras de encadeamento da folha (``sprites.REGRAS``: entram no quadro 7 do loop e devolvem ao quadro
  7), desenha e diz o que repintar. Expõe ``ocupado`` (one-shot/transição tocando ou na fila) e
  ``cabeca`` (``"virada"`` quando o loop de base é o idle-virada).

Pedidos (tuplas):

- ``("tocar", tag)``: one-shot/transição (``piscada``, ``happy``, ``virar``, ``adormecer``...). Se a
  tag não sai do loop atual, o ator encadeia o caminho antes (virada → ``desvirar``; dormindo →
  ``acordar``; andando → ``parar``). Uma tag de loop vira ``("loop", tag)``. Tag sem regra é ignorada.
- ``("loop", tag)``: o loop de base (``idle``, ``idle-virada``, ``dormindo``, ``andar``). Depois de uma
  transição que já leva até ele (o diretor manda ``("tocar", "virar"), ("loop", "idle-virada")``) não
  faz nada; sozinho, pede a transição certa (``virar``, ``adormecer``, ``acordar``, ``comecar``...).
- ``("boca", n)`` com n de 0 a 4, durante a fala, e ``("boca_fim",)`` no fim. **A fala é uma camada**
  (``condessa-bocas.{png,json}`` + ``condessa-cabeca.json``, ``CamadaBoca``): o quadro i do clipe atual
  é desenhado normalmente (ela continua respirando, piscando, olhando) e, se ``cabeca[i]`` não é
  ``null`` e n > 0, a boca n daquela cabeça (frente/virada) vai por cima em ``pos`` + ``dy[i]``, na
  mesma escala inteira. Nível 0 é a boca fechada do próprio quadro; quadro com ``cabeca`` ``null``
  (expressões, sono, pulinho) fica sem boca. Andando ela fala também: o andar da IA (``andar3``) traz
  a cabeça e o (dx, dy) do rosto de cada quadro (``meta.magi.boca``), o espelho (para a direita) leva a
  boca espelhada e o dissolve da emenda a do quadro mais forte. **Fallback** (sem esses arquivos): a tag
  ``bocas`` como pose segurada no quadro 7 (o corpo para de respirar enquanto fala).

Pressa: ``tocar`` de qualquer tag fora de ``SEM_PRESSA`` e as saídas do sono e do andar vão com pressa
(``sprites.Player.pedir(..., pressa=True)``): o loop corre até o quadro 7 pelo lado mais curto (≤ ~360
ms no idle) e um gesto em curso é cortado só num quadro idêntico, pixel a pixel, ao idle (o fim das
expressões). Um pedido com pressa descarta o que estava na fila e ainda não começou. ``("apressar",)`` só faz
correr a transição em curso, se a regra dela tem ``corre`` (o onigiri, quando a conversa começa).

Desenho: **escala inteira, vizinho mais próximo, nos pixels do dispositivo.** O HUD pinta na base
1920 escalada (2560×1440 → 4/3); o ator lê a escala do painter, faz ``resetTransform`` e desenha
cada pixel do sprite como um bloco k×k, com a posição arredondada para o pixel do dispositivo. O
``k`` é o inteiro mais perto do tamanho dela no mockup (``ALTURA_MOCK``), no mínimo 1: em 2560×1440
dá 1 (229 px de altura, ~79 % do mockup; 2 seria 157 %), em 1920×1080 dá 1 (≈ o mockup), em 4K dá 2.
Os pés ficam no piso da ponte (``B_PES``, o pé do antigo espaço do retrato).

Repintura: ``rects()`` é o retângulo do quadro atual e, se ele mudou de lugar/tamanho desde o último
tick (andando, trocando de folha), também o anterior; ``tick`` só diz "mudou" quando o desenho muda
(quadro, boca, posição), então parada (pose de 640 ms, boca fechada, dormindo entre respirações)
nada é repintado.

**Acessório do jogo** (C1, ``acessorio_camada``): ``definir_acessorio(id | None)`` pinta a peça da
vista do quadro (``condessa-ancora.json``) presa à cabeça/pescoço, na mesma escala inteira, antes
(``z: atras``) ou depois (``frente``) do corpo; quadro com âncora ``null`` fica sem; sem a arte
(``$MAGI_ACESSORIOS_DIR``), nada. As peças entram no desenho comparado pelo ``tick`` e no retângulo
sujo. ``definir_visual(fn | None)``: recolor do corpo por quadro (``fn(QImage) -> QImage``, cache).
``trocar_acessorio(id, visual, mono)`` (M1/M2, ``acessorio_magia``): a troca com magia: a peça antiga e
o visual dela se desfazem em pontilhado (2,0 s), troca acessório e visual, e o novo surge com brilho,
faíscas, a roupa e a peça em pontilhado e o "tcham" (3,0 s), nas cores do acessório; ``MAGI_NO_MAGIA=1``
deixa a troca seca.
``"vivo": "vibra"`` no ``acessorio.json`` (W2, ``acessorio_vivo``): a peça treme 1 px e brilha fraco
por 0,6 s a cada 40–120 s (parada durante a magia); ``vibrar(mono)`` dispara já.

**Várias folhas** (2026-11-11): além da oficial, os temas de ``images/condessa/<tema>/`` (``TEMAS``:
fogueira, costas2, terreno, comer, comer2, expr2; ``hud/tools/condessa_temas.py``) entram na mesma folha
montada (``folhas.Montador``) com namespace ``tema:tag``; cada quadro tem canvas próprio e um **ponto
de encaixe** (``ref``) que é colado na posição dela no palco, então trocar de folha não dá pulo (os
repousos em comum com a oficial foram calibrados pixel a pixel). As regras de encadeamento dos temas
(``_regras_temas``) seguem os repousos de cada JSON; onde a pose de entrada de um tema não tem quadro
em comum com a oficial (terreno, comer) e no andar espelhado (a folha oficial só anda para a
esquerda), a tag sintética passa por um **dissolve pontilhado** curto (``folhas.ponte``).

**Andar** (``("ir", ponto)``, pontos em ``geo.pontos``, a ``geometria`` injetada): ela usa o
``comecar``/``andar``/
``parar`` da folha oficial (para a direita, o espelho dele) e a posição anda um pouco a cada quadro
(``PESOS``; ~``PASSO_ANDAR`` px do sprite por quadro do andar), distribuída para cair exatamente no
ponto ao fim do ``parar``. (g8) Com a folha ``andar3`` o ``andar`` é o da IA (18 quadros a 15 fps), o
``comecar``/``parar`` emendam nele por um dissolve e o avanço sai do ``meta.magi.avanco`` dela
(``_andar3``). Enquanto anda, ``ocupado`` e os pedidos de loop/tocar esperam (a caminhada
não é cortada no meio). O ``pc`` fica no deck de cima: ela passa por trás dos cards (``BASTIDOR``).

**Sandevistan** (F2a, ``sandevistan``): só com a roupa do Cyberpunk vestida (itens de um jogo só com ele
ativo) e fora do modo quieto (``quieto()``: ``graficos_animados = false``; a tela põe). Com jogo aberto ele
vale (Pedro, 2026-12-06: a roupa só existe com o jogo aberto; o resto do HUD é que fica quieto). Numa
ida do mesmo piso: sorteado (``sandevistan.sortear``, 1 em 4 das de pelo menos um ciclo) e, em Night City,
sempre nas longas (``TELEPORTE_LONGE``, a **rajada**; o salto do glitch, I10c, fica só na troca de piso).
Ligado, ela anda ``Estilo.acelera``× mais rápido (``Player.ritmo`` no começar/andar/parar), dá o clarão na
partida e deixa as cópias pelo caminho (o quadro que saiu e as do meio do passo, em px do sprite, então serve
para qualquer folha do andar: o avanço sai da posição dela, não de ``PASSO_ANDAR``); no fim da ida elas somem
da mais velha à mais nova. ``MAGI_NO_SANDEVISTAN=1`` desliga.

Memória: as folhas decodificadas passam de 100 MB em ARGB32. Elas são lidas uma vez, cada quadro
distinto é guardado comprimido (zlib, poucos MB no total) e só os últimos ``CACHE_QUADROS`` ficam
decodificados. Os quadros idênticos pixel a pixel a um quadro de loop viram os pontos de corte da
pressa (``sprites.equivalencias``).
"""

from __future__ import annotations

import json
import logging
import os
import random
import time
from collections import OrderedDict
from dataclasses import replace
from functools import lru_cache, partial
from pathlib import Path

import numpy as np
from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from . import acessorio_glitch as glitch
from . import acessorio_magia as magia
from . import acessorio_vivo as vivo
from . import carinho, palco, pose_tema, pre_carga, santuario_ninho, subidas
from . import condessa_pontos as pontos
from . import glitch_areia as areia
from . import glitch_salto as salto
from . import rotinas_vida as rv
from . import sandevistan as sv
from . import santuario_pontos as sp
from . import subida_carta as carta
from .acessorio_camada import Ancoras, CamadaAcessorio, Desenhos, Pontas
from .diretor import Diretor
from .folhas import Montador, QuadroM, Quadros, com_dur, espelhar, ponte
from .geometria import (
    Geometria,
    Teletransporte,
    TrocaBastidor,
    TrocaDegraus,
    TrocaEscada,
    balao_rect,
    ponto_na_trilha,
)
from .sprites import LOOPS, REGRAS, Folha, Player, Regra, equivalencias
from .voo import QUADRO_S, Voo

log = logging.getLogger(__name__)

FOLHA_DIR = palco.IMAGES / "condessa"
FOLHA_JSON = FOLHA_DIR / "condessa-sheet.json"
BOCAS_JSON = FOLHA_DIR / "condessa-bocas.json"
CABECA_JSON = FOLHA_DIR / "condessa-cabeca.json"
ANCORA_JSON = FOLHA_DIR / "condessa-ancora.json"  # (K1/C1) a âncora dos acessórios por quadro
TEMAS = ("fogueira", "costas2", "terreno", "comer", "expr2", "escada", "pcsentada", "comer2", "andar3")

# coordenadas do mockup 1672×941 (docs/design/nova-ui/PIXEL.md): centro dos pés e linha do piso
# (o pé do espaço dela, ``palco.B_ATOR``) e a altura dela no mockup (cabeça 363 → pés 553)
B_PES = pontos.B_PES
ALTURA_MOCK = 190.0
QUADRO_ANCORA = ("idle", 7)  # a pose parada: dela saem a altura e o centro dos pés
CACHE_QUADROS = 48  # quadros decodificados em memória (~160 KB cada)
CACHE_CABELO = 6    # o mesmo quadro com o cabelo em outro passo: refazer custa ~0,1 ms
_FMT = QImage.Format.Format_ARGB32_Premultiplied

#: andar: px do sprite por quadro do ``andar`` (o pé de apoio quase não escorrega; medido nas botas)
PASSO_ANDAR = 14
VOO_FORCA = 0.85  # ela pesa mais que a gata: o mesmo empurrão a joga menos alto
VOO_QUEDA = 520.0  # e desce mais devagar: a capa segura o ar
VOO_SUSTO, VOO_BRACOS = (4, 13), (6, 12)  # os quadros da ``surpresa`` e do ``pulinho`` que valem no ar
NO_CHAO = ("idle",)  # de pé e de frente: daqui dá para ser pega
LEVAR_ENCURTA = 0.45  # pela mão, o passo do fim encurta até esta fração para ela parar perto do mouse
#: quanto cada quadro do começar/andar/parar anda (fração de um quadro do andar)
PESOS = {"comecar": [0, 0, 0, 0.25, 0.5, 0.75, 1.0], "andar": [1.0] * 8,
         "parar": [1.0, 0.75, 0.5, 0.25, 0, 0, 0, 0, 0]}
PONTE_PASSOS, PONTE_MS = 3, 80  # dissolve entre poses sem quadro em comum (terreno, comer)
#: as rotinas que só entram por um dissolve (parapeito, pétala, onigiri, chá: as poses de entrada do
#: terreno e do comer não têm quadro em comum com a folha oficial, e a escala da arte difere um pouco)
#: ficam de fora do sorteio no palco antigo (``MAGI_CONDESSA_PONTES=1`` liga); no santuário estão ligadas
#: (Pedro, 2026-12-02, depois de ver os GIFs). O onigiri da folha ``comer2`` começa e acaba no idle, sem
#: dissolve, mas segue a mesma regra: a tela "pixel" não muda
PONTES_DISSOLVE = os.environ.get("MAGI_CONDESSA_PONTES") == "1"
#: (2026-12-04) o teletransporte por areia de glitch no lugar de andar, só em Night City e (2026-12-05) só com
#: a roupa do Cyberpunk ativa
#: (Pedro): sempre que muda de piso (no lugar da escada); as idas longas do mesmo piso (base 1920) vão na
#: rajada do Sandevistan (F2a). (I10c) O salto é o glitch da Capri (``glitch_salto``), não a areia.
#: "Em Night City" = o cenário da tela num destes temas (ou num que herda deles; ``cenario_temas``).
#: ``MAGI_NO_TELEPORTE=1`` desliga. (I6, D3) Num cenário inteiro quem diz é a geometria (``troca =
#: "teletransporte"``; sem a roupa, ela vai pela borda); ``TELEPORTE_TEMAS`` fica só para o cenário de peças
#: sobre o quarto (sai quando a cobertura inteira for instalada, I10)
TELEPORTE_LONGE = 420.0
#: (Sandevistan) os mapas Indexed8 do rastro (~41,6 KB cada) e as tags que ele acelera
SV_MAPAS = 48
SV_TAGS = ("comecar", "andar", "parar", "comecar~", "andar~", "parar~")
SV_TICK_S = 0.03   # o desbote e o clarão andam neste passo enquanto há rastro
TELEPORTE_TEMAS = frozenset({"night-city"})
#: (I10b) na escada de degraus (``TrocaDegraus``): quantos degraus cabem numa volta do ciclo do andar (um
#: por pé) e quantas voltas, no mínimo
DEGRAUS_POR_VOLTA, DEGRAUS_VOLTAS_MIN = 2, 2
ROTINAS_COM_DISSOLVE = frozenset({"parapeito", "petala", "onigiri", "cha"})


#: (M4, R6) com pressa, o máximo de cada quadro ao sentar/levantar e nas ações do PC
CORRE_SENTAR_MS, CORRE_ACAO_MS = 50.0, 40.0
#: (R11) o que ela faz no PC, pela tag em curso (``atividade_pc``); nas outras, ``None``
ATIVIDADE_PC = {
    "costas2:costas": "repouso", "costas2:comecar-digitar": "teclando", "costas2:digitando": "teclando",
    "costas2:parar-digitar": "teclando", rv.SENTADA: "repouso", "pcsentada:teclar": "teclando",
    "pcsentada:enter": "enter", "pcsentada:ler": "lendo", "pcsentada:queixo": "lendo",
    "pcsentada:cocar": "lendo", "pcsentada:comemorar": "comemora", "pcsentada:bufar": "bufa",
    "pcsentada:espreguicar": "repouso", "pcsentada:cafe": "repouso"}
#: com uma destas em curso, o assento está ocupado
NO_ASSENTO = frozenset({rv.SENTADA, "pcsentada:sentar", "pcsentada:levantar",
                        *(rv.PS + t for t in rv.PC_ACOES)})

#: (C5, I5) a cabeça dela: a faixa de cima da silhueta do quadro, com esta fração da altura do idle
CABECA_FRACAO = 0.24


def _faixa_de_cima(img: QImage, banda: int) -> tuple[int, int, int, int] | None:
    """(x0, y0, x1, y1) dos pixels opacos nas ``banda`` linhas a partir do topo opaco do quadro (a cabeça)."""
    a = img.convertToFormat(QImage.Format.Format_ARGB32)
    w, h = a.width(), a.height()
    if w == 0 or h == 0:
        return None
    arr = np.frombuffer(a.constBits(), np.uint8, a.sizeInBytes()).reshape(h, a.bytesPerLine())
    opaco = arr[:, :w * 4].reshape(h, w, 4)[..., 3] > 0
    linhas = np.flatnonzero(opaco.any(axis=1))
    if not len(linhas):
        return None
    y0 = int(linhas[0])
    y1 = min(h, y0 + banda)
    cols = np.flatnonzero(opaco[y0:y1].any(axis=0))
    return int(cols[0]), y0, int(cols[-1]) + 1, y1


def _ancora(img: QImage) -> tuple[float, int, int, int]:
    """(centro x dos pixels opacos, linha logo abaixo dos pés, topo opaco, altura opaca) do quadro."""
    w, h = img.width(), img.height()
    x0, x1, y0, y1 = w, -1, h, -1
    for y in range(h):
        for x in range(w):
            if img.pixel(x, y) >> 24:
                x0, x1 = min(x0, x), max(x1, x)
                y0, y1 = min(y0, y), max(y1, y)
    if x1 < 0:
        return w / 2, h, 0, h
    return (x0 + x1 + 1) / 2, y1 + 1, y0, y1 + 1 - y0


class CamadaBoca:
    """A boca da fala como camada (exportada da pixel art): ``boca(i, n)`` = (imagem da boca, x, y no
    canvas do quadro) para o quadro ``i`` da folha e o nível ``n``, ou ``None`` (sem boca nesse quadro).

    Os quadros da folha oficial (``i < n_quadros``) seguem a ``condessa-cabeca.json`` pelo índice. Os da
    montagem (``quadros``; "a boca andando", 2026-12-08) vão pelo recorte de origem: os das folhas com
    ``meta.magi.boca`` (``temas``: o andar da IA, ``andar3``, com a cabeça e o (dx, dy) do rosto de cada
    quadro), os repetidos da oficial (o ``comecar``/``parar`` emendados) pelos dela; o **espelho** (o andar
    para a direita) leva a boca espelhada (os mesmos pixels virados, como o corpo) no x espelhado; o
    **dissolve** leva a boca do quadro mais forte, no canvas da mistura, só se os dois lados têm boca (a
    ponte para um tema sem boca não pisca uma boca na metade)."""

    def __init__(self, bocas_json: Path, cabeca_json: Path, n_quadros: int,
                 quadros: list[QuadroM] | None = None, temas: dict[str, list] | None = None) -> None:
        b = json.loads(Path(bocas_json).read_text(encoding="utf-8"))
        c = json.loads(Path(cabeca_json).read_text(encoding="utf-8"))
        img = QImage(str(Path(bocas_json).parent / b["imagem"]))
        if img.isNull():
            raise FileNotFoundError(b["imagem"])
        img = img.convertToFormat(_FMT)
        self.quadros: list[tuple[str | None, int]] = [(q.get("cabeca"), int(q.get("dy") or 0))
                                                      for q in c["quadros"]]
        if len(self.quadros) != n_quadros:
            raise ValueError(f"cabeça com {len(self.quadros)} quadros, folha com {n_quadros}")
        self.bocas: dict[str, list[tuple[QImage, int, int] | None]] = {}
        for cab, niveis in b["bocas"].items():
            lista: list[tuple[QImage, int, int] | None] = [None] * 5
            for nv in niveis:
                if nv.get("vazia") or "folha" not in nv:
                    continue
                f, pos = nv["folha"], nv["pos"]
                recorte = img.copy(f["x"], f["y"], f["w"], f["h"])
                lista[int(nv["nivel"])] = (recorte, int(pos["x"]), int(pos["y"]))
            self.bocas[cab] = lista
        self._espelhadas: dict[int, QImage] = {}
        # o quadro i da montagem → (cabeça, dx, dy, w do canvas se espelhado ou 0), ou None
        self._lugar: list[tuple[str, int, int, int] | None] = [
            (cab, 0, dy, 0) if cab else None for cab, dy in self.quadros]
        if quadros is None:
            return
        por_recorte: dict[tuple, tuple[str, int, int] | None] = {}
        for q, (cab, dy) in zip(quadros[:n_quadros], self.quadros, strict=True):
            por_recorte.setdefault(_recorte(q), (cab, 0, dy) if cab else None)
        for img_tema, (frames, lista) in (temas or {}).items():
            if len(frames) != len(lista):
                raise ValueError(f"boca de {img_tema} com {len(lista)} quadros, folha com {len(frames)}")
            for fr, bq in zip(frames, lista, strict=True):
                r = fr["frame"]
                lugar = (bq["cabeca"], int(bq.get("dx") or 0), int(bq.get("dy") or 0)) \
                    if bq and bq.get("cabeca") else None
                por_recorte.setdefault((os.path.normpath(img_tema), r["x"], r["y"], r["w"], r["h"]), lugar)
        self._lugar += [self._resolver(q, por_recorte) for q in quadros[n_quadros:]]

    @classmethod
    def _resolver(cls, q: QuadroM, por_recorte: dict) -> tuple[str, int, int, int] | None:
        if q.mistura is not None:
            a, b, t = q.mistura
            la, lb = cls._resolver(a, por_recorte), cls._resolver(b, por_recorte)
            if la is None or lb is None:
                return None
            src, (cab, dx, dy, w) = (b, lb) if t >= 0.5 else (a, la)
            mx, my = q.ref[0] - src.ref[0], q.ref[1] - src.ref[1]
            # espelhada, a boca vai em w - (x + dx) - largura (``boca``): somar mx a dx e 2·mx a w a leva mx
            # para a direita, como a sem espelho
            return (cab, dx + mx, dy + my, w + 2 * mx if w else 0)
        if q.origem is not None:
            return cls._resolver(espelhar(q.origem) if q.espelho else q.origem, por_recorte)
        if not q.img:
            return None
        lugar = por_recorte.get(_recorte(q))
        if lugar is None:
            return None
        cab, dx, dy = lugar
        return (cab, dx, dy, q.w if q.espelho else 0)

    def cabeca(self, i: int) -> str | None:
        lugar = self._lugar[i] if 0 <= i < len(self._lugar) else None
        return lugar[0] if lugar else None

    def boca(self, i: int, n: int | None) -> tuple[QImage, int, int] | None:
        if not n or not 0 <= i < len(self._lugar) or self._lugar[i] is None:
            return None
        cab, dx, dy, w = self._lugar[i]
        lista = self.bocas.get(cab)
        if not lista or not 0 < n < len(lista) or lista[n] is None:
            return None
        im, x, y = lista[n]
        if not w:
            return im, x + dx, y + dy
        esp = self._espelhadas.get(im.cacheKey())
        if esp is None:
            esp = self._espelhadas[im.cacheKey()] = im.flipped(Qt.Orientation.Horizontal)
        return esp, w - (x + dx) - im.width(), y + dy


def _recorte(q: QuadroM) -> tuple:
    return (os.path.normpath(q.img), q.x, q.y, q.w, q.h)


def _bocas_temas(json_path: str, temas: tuple[str, ...]) -> dict[str, tuple[list, list]]:
    """{imagem da folha do tema: (frames, ``meta.magi.boca``)} dos temas que trazem a boca (o ``andar3``)."""
    out = {}
    for tema in temas:
        p = Path(json_path).parent / tema / f"{tema}-sheet.json"
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        boca = d.get("meta", {}).get("magi", {}).get("boca")
        if boca:
            frames = d["frames"] if isinstance(d["frames"], list) else list(d["frames"].values())
            out[str(p.parent / d["meta"].get("image", p.with_suffix(".png").name))] = (frames, boca)
    return out


@lru_cache(maxsize=2)
def _camada_boca(bocas_json: str, cabeca_json: str, json_path: str,
                 temas: tuple[str, ...]) -> CamadaBoca | None:
    try:
        mt = _carregar(json_path, temas)
        return CamadaBoca(Path(bocas_json), Path(cabeca_json), mt.n_oficial, mt.folha.quadros,
                          _bocas_temas(json_path, mt.temas))
    except (OSError, ValueError, KeyError, TypeError) as e:
        log.warning("camada da boca indisponível (%s): a fala usa a tag bocas", e)
        return None


# ---------------------------------------------------------------- montagem das folhas


@lru_cache(maxsize=2)
def _ancoras(ancora_json: str, json_path: str, temas: tuple[str, ...]) -> Ancoras | None:
    try:
        return Ancoras(Path(ancora_json), _carregar(json_path, temas).folha.quadros)
    except (OSError, ValueError, KeyError, TypeError) as e:
        log.warning("acessórios desligados: âncora %s ilegível (%s)", ancora_json, e)
        return None


def _regras_temas(m: Montador) -> tuple[dict[str, Regra], set[str], dict[str, list[float]]]:
    """Tags sintéticas (andar espelhado, pontes) + regras e loops dos temas presentes; pesos do andar."""
    regras: dict[str, Regra] = {}
    loops: set[str] = set()
    tem = m.tags.__contains__
    T = m.tag

    def R(nome, de, e=0, s=0):  # noqa: N802 - regra curta
        regras[nome] = Regra(de=de, quadro_entrada=e, quadro_saida=s)

    pesos = {k: list(v) for k, v in PESOS.items()}
    if all(tem(t) for t in ("comecar", "andar", "parar", "idle")):
        # (g7) com a folha ``andar3``, o andar da IA entra no lugar do ``andar`` oficial (e o comecar/parar
        # emendam nele); ``fecha`` = quantos quadros do fim do parar vêm depois do de olhos fechados
        fecha = len(T("parar")) - 7
        _andar3(m, pesos)
        c, a, pa = T("comecar"), T("andar"), T("parar")
        f = len(pa) - fecha
        # a folha só anda para a esquerda: para a direita, o espelho. A troca (presilha, brinco e mechas
        # mudam de lado) acontece de olhos fechados, de frente: no começar, depois do quadro 1 (fechado,
        # de frente) entra o espelho dele; no parar, o espelho do 7 (fechado, de frente) volta ao 7 normal
        m.add_tag("comecar~", c[:2] + [espelhar(q) for q in c[1:]])
        m.add_tag("andar~", [espelhar(q) for q in a])
        m.add_tag("parar~", [espelhar(q) for q in pa[:f + 1]] + pa[f:])
        R("comecar~", {"idle": "andar~"}, 7, 0)
        R("parar~", {"andar~": "idle"}, 0, 7)
        loops.add("andar~")
        pesos["comecar~"] = pesos["comecar"][:2] + pesos["comecar"][1:]
        pesos["andar~"] = pesos["andar"]
        pesos["parar~"] = pesos["parar"][:f + 1] + pesos["parar"][f:]
    vir7 = T("idle-virada")[7] if tem("idle-virada") else None
    if tem("fogueira:sentar") and vir7 is not None:
        S, DS, DD = "fogueira:sentada", "fogueira:dormindo-sentada", "fogueira:dormindo-deitada"
        loops |= {S, DS, DD}
        from . import cabelo_dormindo  # o cabelo ao vento no DS, com o dissolve curto na entrada e na saída
        cabelo_dormindo.instalar(m)
        R("fogueira:sentar", {"idle-virada": S}, 7, 0)
        R("fogueira:levantar", {S: "idle-virada"}, 0, 7)
        R("fogueira:cochilar", {S: S})
        R("fogueira:adormecer-sentada", {S: DS})
        R("fogueira:acordar", {DS: S})
        R("fogueira:deitar", {S: DD})
        R("fogueira:virar-dormindo", {DD: DD})
        # a folha não tem "levantar da deitada": o deitar ao contrário (ela se senta de novo, acordada)
        m.add_tag("fogueira:erguer", list(reversed(T("fogueira:deitar"))))
        R("fogueira:erguer", {DD: S})
    if tem("costas2:virar-costas"):
        C, D = "costas2:costas", "costas2:digitando"
        loops |= {C, D}
        R("costas2:virar-costas", {"idle": C}, 7, 0)
        R("costas2:comecar-digitar", {C: D})
        R("costas2:parar-digitar", {D: C})
        R("costas2:desvirar-costas", {C: "idle"}, 0, 7)
    if all(tem(rv.PS + t) for t in rv.PC_BASE):  # (M4) sentada no PC; com pressa, o gesto se desfaz (R6)
        E, N = rv.EM_PE, rv.SENTADA
        loops |= {E, N}
        R("pcsentada:entrar", {"idle": E}, 7, 0)
        R("pcsentada:sair", {E: "idle"}, 0, 7)
        # ``manual``: só senta quando pedem pelo nome (o assento tem de estar pronto)
        regras["pcsentada:sentar"] = Regra(de={E: N}, quadro_entrada=0, quadro_saida=0, manual=True,
                                           corre=CORRE_SENTAR_MS)
        regras["pcsentada:levantar"] = Regra(de={N: E}, quadro_entrada=0, quadro_saida=0,
                                             corre=CORRE_SENTAR_MS)
        for t in rv.PC_ACOES:
            if tem(rv.PS + t):
                regras[rv.PS + t] = Regra(de={N: N}, quadro_entrada=0, quadro_saida=0, corre=CORRE_ACAO_MS)
    if tem("terreno:parapeito-chegar") and vir7 is not None:
        ch, sa, pe = T("terreno:parapeito-chegar"), T("terreno:parapeito-sair"), T("terreno:petala")
        m.add_tag("terreno:chegar", ponte(vir7, ch[0], PONTE_PASSOS, PONTE_MS) + ch)
        m.add_tag("terreno:sair", sa + ponte(sa[-1], vir7, PONTE_PASSOS, PONTE_MS))
        m.add_tag("terreno:pegar-petala", ponte(vir7, pe[0], PONTE_PASSOS, PONTE_MS) + pe
                  + ponte(pe[-1], vir7, PONTE_PASSOS, PONTE_MS))
        loops.add("terreno:parapeito")
        R("terreno:chegar", {"idle-virada": "terreno:parapeito"}, 7, 0)
        R("terreno:sair", {"terreno:parapeito": "idle-virada"}, 0, 7)
        R("terreno:pegar-petala", {"idle-virada": "idle-virada"}, 7, 7)
        if tem("virar") and tem("comecar") and len(pe) == PETALA_N:
            _jogar_carta(m, vir7, pe)
        novas, novos = carinho.instalar(m, vir7)
        regras |= novas
        loops |= novos
    if tem("comer:comer-onigiri") and vir7 is not None:
        if not tem(rv.ONIGIRI):  # com o onigiri novo, o antigo nunca toca: as pontes dele só ocupariam memória
            on = T("comer:comer-onigiri")
            m.add_tag("comer:onigiri", ponte(vir7, on[0], PONTE_PASSOS, PONTE_MS) + on
                      + ponte(on[-1], vir7, PONTE_PASSOS, PONTE_MS))
            R("comer:onigiri", {"idle-virada": "idle-virada"}, 7, 7)
        if tem("fogueira:sentada"):
            sent = T("fogueira:sentada")[0]
            cs, tc = T("comer:cha-segurar"), T("comer:tomar-cha")
            m.add_tag("comer:cha", ponte(sent, cs[0], PONTE_PASSOS, PONTE_MS) + cs + tc + cs
                      + ponte(cs[-1], sent, PONTE_PASSOS, PONTE_MS))
            R("comer:cha", {"fogueira:sentada": "fogueira:sentada"})
    if tem(rv.ONIGIRI):  # o onigiri novo, de frente; com pressa, corre para o lado mais curto
        regras[rv.ONIGIRI] = Regra(de={"idle": "idle"}, quadro_entrada=7, quadro_saida=7, corre=CORRE_ACAO_MS)
    for nome in [n for n in m.tags if n.startswith("expr2:")]:
        R(nome, {"idle": "idle"}, 7, 7)
    return regras, loops, pesos


#: (a subida por tema) os quadros da pétala que servem de jogar a carta: os dedos juntos na altura do rosto,
#: com os olhos abertos, a piscada e o sorriso, e a mão aberta já sem a pétala; (quadro, ms)
PETALA_N = 34
CARTA_NOS_DEDOS, CARTA_SOLTA = ((12, 160), (14, 80), (16, 320)), (33, 480)
CARTA_MAO = (91, 69)  # o meio da carta nesses quadros, com a ponta de baixo entre os dedos
JOGAR = "terreno:jogar-carta"


def _jogar_carta(m: Montador, vir7: QuadroM, pe: list[QuadroM]) -> None:
    """``terreno:jogar-carta`` (e a espelhada, ``~``): do idle, ela se vira, ergue os dedos e abre a mão. Só o
    ``_subir_no_tema`` usa, sem o player (não tem regra). Para a direita, a troca de lado é de olhos
    fechados, como no andar."""
    dedos = [com_dur(pe[i], ms) for i, ms in CARTA_NOS_DEDOS]
    solta = com_dur(pe[CARTA_SOLTA[0]], CARTA_SOLTA[1])
    fim = [*ponte(vir7, dedos[0], PONTE_PASSOS, PONTE_MS), *dedos, solta]
    c, v = m.tag("comecar"), m.tag("virar")
    m.add_tag(JOGAR, v + fim)
    m.add_tag(JOGAR + "~", c[:2] + [espelhar(q) for q in c[1:2] + v + fim])


def _andar3(m: Montador, pesos: dict[str, list[float]]) -> bool:
    """(g7 → g8, 2026-12-08) O andar da IA (``images/condessa/andar3/``, ``hud/tools/condessa_andar3.py``)
    no lugar do ``andar`` da folha oficial: os quadros da folha (g8: 18) a 15 fps. O ``comecar``/``parar``
    são os oficiais só com os quadros de pés parados (o giro) e um dissolve pontilhado (``folhas.ponte``: só
    pixels dos dois quadros) até a passagem do ciclo e dela de volta (``meta.magi.emenda``). O avanço de cada
    quadro vem de ``meta.magi.avanco`` (px do sprite, o pé preso medido; g8: 8 e 7 alternados), em
    ``PASSO_ANDAR`` como os ``PESOS``. ``False`` (o andar antigo fica) sem a folha ou com o json
    incoerente."""
    e = m.extras.get("andar3", {})
    av, em = e.get("avanco", {}), e.get("emenda", {})
    if "andar3:andar" not in m.tags or not av or not em:
        return False
    T = m.tag
    a = T("andar3:andar")
    c = T("comecar")[slice(*em["comecar"])]
    pa = T("parar")[slice(*em["parar"])]
    n, ms = int(em["ponte"]), int(em["ponte_ms"])
    novo = {"comecar": c + ponte(c[-1], a[0], n, ms), "andar": a, "parar": ponte(a[0], pa[0], n, ms) + pa}
    if any(len(av.get(t, ())) != len(q) for t, q in novo.items()) or em["parar"][1] != len(T("parar")):
        log.warning("andar3: avanço/emenda não batem com os quadros; fica o andar da folha oficial")
        return False
    for t, q in novo.items():
        m.add_tag(t, q)
        pesos[t] = [float(v) / PASSO_ANDAR for v in av[t]]
    return True


#: a escada: quantas voltas do ciclo as tags montadas cobrem (o ator escolhe pela escala)
ESCADA_VOLTAS = (1, 2, 3, 4)


def _escada_tags(m: Montador, regras: dict[str, Regra]) -> dict[str, list[tuple[str, int, int]]]:
    """Tags da escada montadas (``escada:subir<n>``/``escada:descer<n>``, n voltas do ciclo) e, para cada
    posição delas, (grupo, degrau j a partir do chão, y do apoio no canvas): o ator cola o quadro pelo grupo
    (``chao`` no pé, ``topo`` lá em cima, ``degrau`` com o apoio no degrau j). Vazio sem a folha, o costas2
    ou o idle-virada.

    Subir: (idle → virar-costas →) costas → ``subir-escada`` → n × ciclo → ``chegar-topo`` → dissolve até o
    idle-virada 7. Descer: idle-virada 7 → dissolve → ``descer-escada`` → n × ciclo → ``sair-escada`` →
    costas. As regras são ``manual`` (o ``caminho`` entre os loops não passa pela escada)."""
    tem = m.tags.__contains__
    info = m.extras.get("escada", {}).get("quadros")
    nomes = ("subir-escada", "subir-escada-ciclo", "chegar-topo", "descer-escada", "descer-escada-ciclo",
             "sair-escada")
    if not info or not all(tem(f"escada:{n}") for n in nomes) or not tem("costas2:costas") \
            or not tem("idle-virada"):
        return {}
    T = m.tag
    vir7 = T("idle-virada")[7]
    # índice de origem de cada quadro das tags da escada (na ordem da folha: as tags são contíguas)
    base, orig = 0, {}
    for n in nomes:
        orig[n] = list(range(base, base + len(T(f"escada:{n}"))))
        base += len(orig[n])

    def lista(n: str, j0: int = 0) -> tuple[list[QuadroM], list[tuple[str, int, int]]]:
        qs, inf = T(f"escada:{n}"), []
        for i in orig[n]:
            g, sobe, _ax, ay = info[i]
            inf.append((g, j0 + sobe if g == "degrau" else 0, ay))
        return qs, inf

    out: dict[str, list[tuple[str, int, int]]] = {}
    for n in ESCADA_VOLTAS:
        topo_j = 2 * n
        qs, inf = lista("subir-escada")
        for v in range(n):
            a, b = lista("subir-escada-ciclo", 2 * v)
            qs, inf = qs + a, inf + b
        a, b = lista("chegar-topo", topo_j)
        pt = ponte(a[-1], vir7, PONTE_PASSOS, PONTE_MS)
        qs, inf = qs + a + pt, inf + b + [("topo", 0, 0)] * len(pt)
        m.add_tag(f"escada:subir{n}", qs)
        regras[f"escada:subir{n}"] = Regra(de={"costas2:costas": "idle-virada"}, quadro_entrada=1,
                                           quadro_saida=7, manual=True)
        out[f"escada:subir{n}"] = inf
        a, b = lista("descer-escada", topo_j)
        pt = ponte(vir7, a[0], PONTE_PASSOS, PONTE_MS)
        qs, inf = pt + a, [("topo", 0, 0)] * len(pt) + b
        for v in range(n):
            a, b = lista("descer-escada-ciclo", topo_j - 2 * v)
            qs, inf = qs + a, inf + b
        a, b = lista("sair-escada")
        m.add_tag(f"escada:descer{n}", qs + a)
        regras[f"escada:descer{n}"] = Regra(de={"idle-virada": "costas2:costas"}, quadro_entrada=7,
                                            quadro_saida=5, manual=True)
        out[f"escada:descer{n}"] = inf + b
    return out


def _ajustar_saidas(folha: Folha, chaves: list[bytes], regras: dict[str, Regra]) -> dict[str, Regra]:
    """Transição que já termina no quadro de saída do loop (repouso repetido): sai no seguinte."""
    out = {}
    for nome, r in regras.items():
        t = folha.tags.get(nome)
        dest = set(r.de.values())
        if t is None or len(dest) != 1:
            out[nome] = r
            continue
        d = folha.tags.get(dest.pop())
        seq, dseq = t.sequencia(), d.sequencia() if d else []
        s = r.quadro_saida
        if dseq and len(dseq) > 1 and chaves[seq[-1]] == chaves[dseq[s % len(dseq)]]:
            s = (s + 1) % len(dseq)
        out[nome] = replace(r, quadro_saida=s)
    return out


class Montagem:
    """Tudo o que sai das folhas (lido uma vez por processo)."""

    def __init__(self, json_path: str, temas: tuple[str, ...]) -> None:
        oficial = Folha.carregar(json_path)
        img = pre_carga.imagem(oficial.imagem)
        if img.isNull():
            raise FileNotFoundError(oficial.imagem)
        img = img.convertToFormat(_FMT)
        tag, pos = QUADRO_ANCORA
        t = oficial.tags.get(tag)
        i = t.sequencia()[pos] if t is not None and pos < len(t.sequencia()) else 0
        q = oficial.quadros[i]
        self.ancora = _ancora(img.copy(q.x, q.y, q.w, q.h))
        ref = (round(self.ancora[0]), self.ancora[1])
        m = Montador()
        m.add_folha(json_path, "", ref=ref)
        self.n_oficial = len(m.quadros)
        for tema in temas:
            p = Path(json_path).parent / tema / f"{tema}-sheet.json"
            if p.exists():
                try:
                    m.add_folha(p, f"{tema}:")
                except (OSError, ValueError, KeyError) as e:
                    log.warning("tema %s ilegível (%s): fica de fora", tema, e)
        regras, loops, self.pesos = _regras_temas(m)
        self.escada = _escada_tags(m, regras)
        esc = self.escada and m.extras["escada"]
        self.escada_dc = tuple(esc["dc"]) if esc else (0, 0)
        self.escada_dt = tuple(esc["dt"]) if esc else (0, 0)
        self.escada_beirada = int(esc["beirada_px"]) if esc else 0
        self.folha = m.folha()
        self.quadros = carinho.QuadrosDela(self.folha, cache=CACHE_QUADROS, mapas=m.mapas)
        self.regras = {**REGRAS, **_ajustar_saidas(self.folha, self.quadros.chaves, regras)}
        self.loops = set(LOOPS) | loops
        self.equivalentes = equivalencias(self.folha, lambda i: self.quadros.chaves[i], self.loops)
        self.extras = dict(m.extras)
        self.temas = tuple(t for t in temas if t in self.extras)


@lru_cache(maxsize=2)
def _carregar(json_path: str, temas: tuple[str, ...] = TEMAS) -> Montagem:
    """Folhas + quadros + regras: lidos uma vez por processo (vários ``WiredUI`` nos testes não releem)."""
    return Montagem(json_path, temas)


Pedido = tuple  # ("tocar", tag[, pressa]) | ("loop", tag) | ("boca", n) | ("boca_fim",) | ("ir", ponto)

#: gestos ociosos esperam o quadro 7 no ritmo normal; o resto do ``tocar`` (expressões do estado,
#: acordar, desvirar antes de uma expressão, comemoração) vai com pressa
SEM_PRESSA = {"piscada", "virar", "adormecer", "acenar", "orgulhosa"}
TICK_MAX_S = 0.25  # o tick volta pelo menos a cada 0,25 s (os relógios do diretor: piscada, olhar...)
ANDAR = {"comecar", "andar", "parar", "comecar~", "andar~", "parar~"}


class PlayerDela(Player):
    """O ``Player`` com a ``porta``: enquanto ela diz que sim para a primeira da fila, o loop segue no passo
    dele e a transição espera (ela não levanta do ninho ainda no alto)."""

    porta = None

    def _fechada(self) -> bool:
        return self.porta is not None and bool(self._fila) and self.porta(self._fila[0])

    def _correndo(self, c) -> int:
        return 0 if c.loop and self._fechada() else super()._correndo(c)

    def _tentar_entrar(self, quando: float) -> None:
        if not self._fechada():
            super()._tentar_entrar(quando)


class CondessaAtor:
    """``palco.Ator`` (``tick``/``rects``/``paint``) + ``aplicar(pedidos)``, ``ocupado``, ``cabeca``,
    ``lugar`` e ``elementos()`` (fogueira, parapeito, gata: ``condessa_pontos``).

    ``diretor``: quem dá os pedidos a cada ``tick`` (``None`` = um ``diretor.Diretor`` novo, com as
    rotinas dos temas presentes; ``False`` = sem diretor, só ``aplicar`` de fora). ``temas``: quais
    folhas novas carregar (``()`` = só a oficial, como antes). ``geo``: a geometria do quarto (pisos,
    pontos, troca de piso; ``None`` = o palco antigo, ``geometria.PALCO_PIXEL``); o diretor novo e os
    elementos recebem a mesma."""

    def __init__(self, json_path: str | Path = FOLHA_JSON, *, diretor=None, relogio=time.monotonic,
                 bocas_json: str | Path | None = BOCAS_JSON, cabeca_json: str | Path = CABECA_JSON,
                 temas: tuple[str, ...] = TEMAS, geo: Geometria | None = None,
                 ancora_json: str | Path | None = ANCORA_JSON, desenhos: Desenhos | None = None) -> None:
        self.geo: Geometria = geo or pontos.GEO
        mt = _carregar(str(json_path), tuple(temas))
        self._json_temas = (str(json_path), tuple(temas))
        self.montagem = mt
        self.folha, self.quadros = mt.folha, mt.quadros
        self.extras = mt.extras
        self.loops = mt.loops
        # a boca da fala como camada; ``bocas_json=None`` (ou arquivos ausentes) = fallback na tag bocas
        self.camada_boca = (None if bocas_json is None else
                            _camada_boca(str(bocas_json), str(cabeca_json), *self._json_temas))
        self._ancora_x, self._pe_y, self._topo, self._altura = mt.ancora
        self.relogio = relogio
        self.player = PlayerDela(self.folha, regras=dict(mt.regras), equivalentes=dict(mt.equivalentes),
                                 aviso=self._aviso)
        self._agora_ms: float | None = None  # instante do tick em curso (``aplicar`` usa)
        self._cabelo_ms: float | None = None  # o do último tick: o passo do cabelo solto sai dele
        self._cabelo_cache: OrderedDict[tuple, QImage] = OrderedDict()
        self._boca: int | None = None  # abertura pedida durante a fala
        # posição: x dos pés na base 1920 e o piso (``geo.pisos``)
        self._x, self._piso = self.geo.pontos[self.geo.casa]
        self._plano: list | None = None  # pernas da caminhada em curso
        self._passo: dict | None = None  # a perna em curso
        self._escada: dict | None = None  # o lance de escada em curso (``_iniciar_escada``)
        self.voo: Voo | None = None  # na mão dele ou no ar (``pegar``)
        self.ao_pousar = None  # chamado com o ``Voo`` e o piso de onde saiu, quando ela cai de pé
        self._voo_de = ""
        self._y_degrau: float | None = None  # (I10b) nos degraus: o y dos pés (base 1920) no lugar do piso
        #: (I10b) o sorteio da areia ou da escada a cada ida (``Teletransporte.chance``)
        self.rng_troca = random.Random()
        self.cobertura = None  # QPainterPath do palco sem os cards (o palco passa na pintura)
        self._escondido: tuple = (None, False)
        self.player.iniciar(relogio() * 1000.0)
        if diretor is None:
            diretor = Diretor(rng=random.Random(), rotinas=self.rotinas_disponiveis(), geo=self.geo)
        self.diretor = None if diretor is False else diretor
        self._visto: tuple | None = None  # desenho devolvido no último ``tick``
        self._escala = 2560 / palco.BASE_W  # base → dispositivo (o monitor 2, até a 1ª pintura)
        self._origem = (0.0, 0.0)
        self._rect_antes: QRectF | None = None
        self._rects: list[QRectF] = []
        self.pinturas = 0
        self._elementos: list | None = None
        #: (M4) ``condessa_pontos.Licenca`` e ``assento.Assento`` (``criar`` os põe; o diretor usa)
        self.licenca = None
        self.assento = None
        #: (I5) tamanho do balão de fala (base 1920; a tela pode trocar) e o último lugar dele fora da escada
        self.balao_tam = (palco.BALAO.width(), palco.BALAO.height())
        self._balao_fixo: tuple[float, float, float, float] | None = None
        self._faixas: dict[int, tuple[int, int, int, int] | None] = {}
        # (C1) o acessório do jogo (camada antes/depois do corpo) e o visual (recolor do corpo)
        self._ancora_json = None if ancora_json is None or os.environ.get("MAGI_NO_ACESSORIOS") == "1" \
            else str(ancora_json)
        self._desenhos = desenhos
        self._camada_acc: CamadaAcessorio | None | bool = False  # False = ainda não montada
        self._acessorio_forcado = os.environ.get("MAGI_ACESSORIO") or None
        self._acessorio: str | None = self._acessorio_forcado
        self._visual = None  # fn(QImage) -> QImage
        self._visual_cache: OrderedDict = OrderedDict()
        # (M1) a magia da troca: a em curso, a troca que espera a saída acabar e o cache do pontilhado
        self._magia: magia.Magia | None = None
        self._troca_pendente: tuple | None = None
        self._magia_mono = 0.0
        self._pontilhado: OrderedDict = OrderedDict()
        # (M2) o visual sem e com o acessório durante a magia (None = as cores dela) e os caches da roupa
        self._magia_base = None
        self._magia_com = None
        self._base_cache: OrderedDict = OrderedDict()
        self._roupa: OrderedDict = OrderedDict()
        self._itens: dict = {}
        # (W2) o ``vivo`` da peça: (id do acessório, Vibra) e o cache das peças brilhando
        self._vivo: tuple[str, vivo.Vibra] | None = None
        self._vivo_mono = 0.0
        self._queda: tuple[str, vivo.Queda] | None = None   # o chapéu que desce no sono
        self._pontas: tuple[str, str, Pontas] | None = None  # (acessório, vista) as do cachecol, que o braço guarda
        self._sob_chapeu: OrderedDict[tuple, QImage] = OrderedDict()
        self._brilho: OrderedDict = OrderedDict()
        # (A3) o glitch do Cyberpunk: o curto, com o visual vestido, e os últimos quadros compostos
        self._pulso: glitch.Pulso | None = None
        self._glitch_cache: OrderedDict = OrderedDict()
        # o teletransporte em curso: (Teleporte, ponto de destino, escala, origem da tela, a geometria e
        # o piso de onde ela saiu: na troca de cenário, a de antes)
        self._teleporte: tuple[areia.Teleporte | salto.Salto | carta.Salto | subidas.Cena, str, float, tuple[float, float],
                               Geometria, str] | None = None
        #: (a subida por tema) () -> o gênero do jogo aberto no quarto padrão (a tela põe o dela)
        self.genero = lambda: None
        self.escuro = lambda: False   # é noite no quarto? (quem manda é a tela)
        #: () -> os temas do cenário da tela (o tema e os que ele herda); a tela do santuário põe o dela
        #: (``TelaSantuario.cenario_temas``). Sem tela, nenhum: ela sempre anda
        self.cenario_temas = tuple
        #: (netrunner) () -> as ``pose_tema.PoseTema`` do cenário de agora (a tela do santuário põe as do tema
        #: inteiro); a pose em curso e as folhas já lidas (as duas últimas)
        self.poses_cenario = tuple
        self._pose: pose_tema.Atuacao | None = None
        self._folhas_pose: OrderedDict = OrderedDict()
        #: (Sandevistan) () -> True com ``graficos_animados = false`` (o ``WiredUI`` põe; o jogo não conta)
        self.quieto = lambda: False
        self._sv: sv.Rastro | None = None        # o rastro (vivo ou sumindo)
        self._sv_ida = False                     # a ida em curso vai com ele
        self._sv_ant: tuple | None = None        # (quadro, x) do último quadro dela na ida
        self._sv_mapas = sv.Mapas(limite=SV_MAPAS)
        self._sv_clarao: OrderedDict = OrderedDict()
        self._sv_rng = random.Random()
        self._sv_t = 0.0
        #: o ninho em que ela dorme (``santuario_ninho``); sem a arte dele, nada muda
        self.cama = santuario_ninho.Cama(self)
        self.player.porta = self.cama.segura

    # ---------------------------------------------------------------- o que existe

    def rotinas_disponiveis(self) -> frozenset[str]:
        """Rotinas que as folhas carregadas permitem (o diretor só sorteia estas)."""
        t = self.folha.tags
        out = set()
        if "comecar~" in t:
            out.add("andar")
        if "fogueira:sentar" in t:
            out |= {"fogueira"}
        if "costas2:virar-costas" in t:
            out.add("pc")
        if "terreno:chegar" in t:
            out |= {"parapeito", "petala"}
        if carinho.CARINHO in t:
            out.add("carinho")
        if rv.ONIGIRI in t:
            out |= {"onigiri", rv.ONIGIRI}
        if "comer:onigiri" in t:
            out.add("onigiri")
        if "comer:cha" in t:
            out.add("cha")
        if any(n.startswith("expr2:") for n in t):
            out.add("expr2")
        if rv.SENTADA in self.loops:
            out |= {"pcsentada"} | {n for n in t if n.startswith(rv.PS)}
        if not PONTES_DISSOLVE and self.geo.nome != "santuario":
            out -= ROTINAS_COM_DISSOLVE
        return frozenset(out)

    def elementos(self) -> list:
        """Elementos do palco ligados a ela (fogueira, parapeito, gata), criados uma vez."""
        if self._elementos is None:
            try:
                self._elementos = pontos.criar(self, self.geo)
            except Exception:  # noqa: BLE001 - um ponto quebrado não derruba a Condessa
                log.exception("pontos da Condessa: criar falhou")
                self._elementos = []
        return self._elementos

    def definir_geo(self, geo: Geometria) -> None:
        """(o ninho) A mesma geometria com ou sem o ponto e a faixa dele: ninguém sai do lugar."""
        antes, self.geo = self.geo, geo
        for e in (*(self._elementos or ()), self.assento):
            if getattr(e, "geo", None) is antes:
                e.geo = geo
        if self.diretor is not None and hasattr(self.diretor, "_por_geo"):
            self.diretor._por_geo(geo)

    def ja_dormindo(self, loop: str) -> bool:
        """(o HUD abriu com ela dormindo) Já no ninho, no ``loop`` de sono; ``False`` = não há ninho."""
        n = self.cama.ninho
        if n is None or loop not in self.loops or self._agora_ms is None or self._plano is not None:
            return False
        self._x, self._piso = self.geo.pontos[santuario_ninho.PONTO]
        self.player.limpar_fila()
        self.player.tocar(loop, self._agora_ms, loop=True)
        self.cama.ja()
        return True

    @property
    def altura_ninho(self) -> int:
        """Quanto ela está acima do piso, no ninho (px QHD; 0 = os pés ou o corpo no chão)."""
        return self.cama.altura.px

    @property
    def fogo_aceso(self) -> bool:
        return bool(getattr(self.diretor, "fogo_aceso", False))

    # ---------------------------------------------------------------- contrato com o diretor

    @property
    def ocupado(self) -> bool:
        """Tocando (ou com algo na fila) uma one-shot/transição, ou andando. A pose da fala não conta."""
        p = self.player
        c = p._clipe
        return (self._plano is not None or self._pose is not None or bool(p.fila)
                or (c is not None and not c.loop and not c.parado))

    @property
    def cabeca(self) -> str:
        """``"virada"`` quando o loop de base é (ou vai ser, depois da transição) o idle-virada."""
        return "virada" if self.player.loop_atual == "idle-virada" else "frente"

    @property
    def atividade_pc(self) -> str | None:
        """(R11) ``"repouso"``, ``"teclando"``, ``"enter"``, ``"lendo"``, ``"comemora"``, ``"bufa"`` ou
        ``None`` (longe do PC, chegando ou saindo): a tela do quiosque lê daqui."""
        return ATIVIDADE_PC.get(self.player.tag)

    @property
    def posicao(self) -> tuple[float, str]:
        """(x dos pés na base 1920, piso)."""
        return self._x, self._piso

    @property
    def lugar(self) -> str | None:
        """O ponto em que ela está parada (``None`` andando ou entre pontos)."""
        if self._plano is not None:
            return None
        for nome, (x, piso) in self.geo.pontos.items():
            if piso == self._piso and abs(x - self._x) < 0.5:
                return nome
        return None

    @property
    def piso_frente(self) -> str:
        """O piso cuja frente vai por cima dela: na escada, a da troca (a viga de cima)."""
        if self.voo is not None and self.voo.na_mao:
            return ""  # na mão dele, na frente de tudo
        t = self.geo.troca
        if self._escada is not None and self._escada_ponto(self._escala, self._origem) is not None \
                and isinstance(t, TrocaEscada) and t.frente:
            return t.frente
        return self._piso

    @property
    def andando(self) -> bool:
        return self._plano is not None

    def alcanca(self) -> frozenset[str]:
        """Pontos aonde ela consegue ir agora: os do piso da casa sempre; os dos outros pisos só se a
        troca de piso der (no palco antigo, o ``pc``: o bastidor escondido pelos cards)."""
        g = self.geo
        out = {n for n, (_, piso) in g.pontos.items() if piso == g.piso_casa}
        if "comecar~" in self.folha.tags and self._troca_disponivel():
            out |= {n for n, (_, piso) in g.pontos.items() if piso != g.piso_casa}
        return frozenset(out)

    def _troca_disponivel(self) -> bool:
        t = self.geo.troca
        if isinstance(t, Teletransporte):   # (D3) com a roupa, a areia; sem ela, a borda: sempre dá
            return True
        if isinstance(t, TrocaBastidor):
            return self._bastidor_escondido() if t.coberta else True
        if isinstance(t, TrocaDegraus):   # (I10b) anda pelos degraus: sempre dá
            return True
        return bool(self.montagem.escada)

    def aplicar(self, pedidos) -> None:
        """Executa os pedidos do diretor (ver o docstring do módulo); pedido inválido é ignorado."""
        agora = self._agora_ms if self._agora_ms is not None else self.relogio() * 1000.0
        for ped in pedidos or ():
            try:
                tipo = ped[0]
                if tipo == "tocar":
                    self._tocar(str(ped[1]), ped[2] if len(ped) > 2 else None)
                elif tipo == "loop":
                    self._loop(str(ped[1]))
                elif tipo == "boca":
                    self._boca_pedida(int(ped[1]))
                elif tipo == "boca_fim":
                    self._boca_fim(agora)
                elif tipo == "ir":
                    self.ir(str(ped[1]))
                elif tipo == "interromper":
                    self.interromper()
                elif tipo == "pose_fim":
                    self.pose_encerrar()
                elif tipo == "apressar":
                    self.player.apressar()
                else:
                    log.debug("pedido desconhecido: %r", ped)
            except (IndexError, TypeError, ValueError):
                log.debug("pedido malformado: %r", ped)

    def _encadear(self, tag: str, pressa: bool) -> bool:
        """Pede ``tag`` (transição) a partir do loop em que a fila termina, com o caminho antes."""
        p = self.player
        regra = p.regras.get(tag)
        if regra is None or not p.tem(tag):
            return False
        origem = p.loop_final
        rotas = [p.caminho(origem, o) for o in regra.de]
        rotas = [r for r in rotas if r is not None]
        if not rotas:
            return False
        for t in min(rotas, key=len):
            p.pedir(t, pressa)
        return p.pedir(tag, pressa)

    def _tocar(self, tag: str, pressa: bool | None = None) -> None:
        if self._plano is not None or self._pose is not None:
            return  # andando: a caminhada termina antes (o diretor espera o ``ocupado``)
        if tag in self.loops:
            self._loop(tag)
            return
        if tag == "bocas" or tag not in self.player.regras:
            log.debug("tag sem regra (ignorada): %s", tag)
            return
        if tag == "pcsentada:sentar" and (self.assento is None or not self.assento.sentar()):
            log.debug("sem assento pronto: não senta")
            return
        if pressa is None:
            pressa = tag not in SEM_PRESSA
        if pressa:
            self.player.limpar_fila()  # o que não começou cede a vez
        self._encadear(tag, bool(pressa))

    def _assento_tick(self) -> None:
        """Ela já está de pé (ou o sentar nem começou e foi esquecido): o assento fica livre."""
        a, p = self.assento, self.player
        if a is not None and a.sentada and p.tag not in NO_ASSENTO and "pcsentada:sentar" not in p.fila:
            a.levantar()

    def _loop(self, alvo: str) -> None:
        if self._pose is not None:   # na pose do tema: ela sai dela (pela saída da pose) e fica de pé
            self.pose_encerrar()
            return
        if self._plano is not None:
            return
        p = self.player
        rota = p.caminho(p.loop_final, alvo)
        if not rota:
            return
        # sair do sono, do andar ou de uma pose dos temas é reação (vai com pressa); entrar neles, não
        pressa = p.loop_final in ("dormindo", "andar") or (
            p.loop_final not in LOOPS and p.loop_final not in ANDAR and alvo in ("idle", "idle-virada"))
        if pressa:
            p.limpar_fila()
            rota = p.caminho(p.loop_final, alvo) or []
        for t in rota:
            p.pedir(t, pressa)

    # fala: com a camada da boca só guarda o nível (o paint cola a boca); sem ela, a tag bocas segurada
    def _boca_pedida(self, n: int) -> None:
        p = self.player
        self._boca = max(0, min(4, n))
        if self.camada_boca is not None:  # camada: só guarda o nível; o paint cola a boca
            return
        if p.segurando:
            p.pose(self._boca)
        elif "bocas" not in p.fila:
            p.limpar_fila()
            self._encadear("bocas", pressa=True)

    def _boca_fim(self, agora: float) -> None:
        p = self.player
        self._boca = None
        if self.camada_boca is not None:
            return
        if p.segurando:
            p.soltar(agora)
        elif "bocas" in p.fila:
            p.limpar_fila()

    # ---------------------------------------------------------------- andar

    def ir(self, ponto: str) -> bool:
        """Anda até ``ponto`` (``geo.pontos``). Só parte do idle de frente, sem nada na fila;
        ``False`` se não dá (ponto desconhecido ou fora de alcance, ou ela não está livre)."""
        if ponto not in self.geo.pontos or self._plano is not None or self._pose is not None:
            return False
        p = self.player
        if p.loop_final != "idle" or p.fila or ponto not in self.alcanca() and ponto != self.lugar:
            return False
        # pernas (x alvo, troca de piso no fim dela ou None): a rota da geometria, em que a troca de piso
        # é um ponto seguido de outro com o mesmo x noutro piso (no palco antigo, o bastidor)
        pernas: list = []
        piso_ant = self._piso
        for xi, pi in self.geo.rota(self._piso, self.geo.pontos[ponto]):
            if pi != piso_ant and pernas:
                pernas[-1] = (pernas[-1][0], (xi, pi))
            else:
                pernas.append((xi, None))
            piso_ant = pi
        if self._teleporte_pode(ponto):
            return self._teleportar(ponto)
        if self._subir_no_tema(ponto):
            return True
        self._sv_ida = self._sv_decidir(ponto, pernas)
        self._sv_ant = None
        self.player.ritmo = dict.fromkeys(SV_TAGS, sv.ESTILO.acelera) if self._sv_ida else {}
        self._plano = pernas
        if not self._nova_perna():
            self._plano = None
            self._sv_fim()
        return True

    # ---------------------------------------------------------------- teletransporte por areia (Night City)

    def em_night_city(self) -> bool:
        """(legado, antes do cenário inteiro) O cenário de peças de Night City sobre o quarto: ela troca de
        andar pela areia em vez da escada. Num cenário inteiro quem diz é a geometria (``Teletransporte``)."""
        try:
            return not TELEPORTE_TEMAS.isdisjoint(self.cenario_temas())
        except Exception:  # noqa: BLE001 - na dúvida, ela anda
            log.exception("condessa: o tema do cenário falhou; ela anda")
            return False

    def _teleporte_pode(self, ponto: str) -> bool:
        if os.environ.get("MAGI_NO_TELEPORTE") == "1" or self._magia is not None \
                or self._teleporte is not None:
            return False
        if self._acessorio not in glitch.IDS or self._visual is None:
            return False   # só com a roupa do Cyberpunk ativa: itens de um jogo só valem com ele (2026-12-05)
        # (I6, D3) a geometria do cenário diz (``troca = "teletransporte"``); no quarto, o legado: só com o
        # cenário de peças de Night City
        t = self.geo.troca
        if not isinstance(t, Teletransporte) and not self.em_night_city():
            return False
        x, piso = self.geo.pontos[ponto]
        if piso == self._piso:
            return False   # (Sandevistan, 2026-12-06) as longas do mesmo piso vão na rajada
        # (I10b) com a escada de degraus, o glitch (I10c, o ``Salto``) é uma escolha dela, às vezes
        # (``chance``)
        chance = t.chance if isinstance(t, Teletransporte) else 1.0
        return chance >= 1.0 or self.rng_troca.random() < chance

    def _teleportar(self, ponto: str) -> bool:
        """Some daqui no glitch da Capri e volta por ele em ``ponto`` (o idle de frente lá; I10c)."""
        s, o = self._escala, self._origem
        k = self.escala_inteira(s)
        mono = self._agora_ms / 1000.0 if self._agora_ms is not None else self.relogio()
        img = self.imagem_atual()
        a = self.rect_dispositivo(s, o)
        x0, p0 = self._x, self._piso
        self._x, self._piso = self.geo.pontos[ponto]
        b = self.rect_dispositivo(s, o)
        self._x, self._piso = x0, p0
        ox, oy = o

        def canto(r: QRect) -> tuple[int, int]:
            return round((r.x() - ox) / k), round((r.y() - oy) / k)

        semente = hash((ponto, round(mono * 10))) & 0xffff
        # (I10c) o glitch da Capri (as lascas de trás dela e o corpo falhando), não a areia: a areia fica só
        # para a troca de cenário (``trocar_geometria``)
        tp = salto.Salto(img, canto(a), canto(b), mono, semente=semente)
        self._teleporte = (tp, ponto, s, o, self.geo, self._piso)
        self._plano = []   # ocupada e fora de qualquer ponto até chegar
        return True

    # ---------------------------------------------------------------- a subida por tema (``subida_carta``)

    def _subir_no_tema(self, ponto: str) -> bool:
        """Troca de piso no jeito do gênero (``subidas``); ``False`` = pela escada (outro gênero, o sorteio, o
        modo quieto, sem a arte ou qualquer erro)."""
        x, piso = self.geo.pontos[ponto]
        if (piso == self._piso or not isinstance(self.geo.troca, TrocaEscada) or self.geo.tema
                or self._magia is not None or self._teleporte is not None
                or os.environ.get("MAGI_NO_SUBIDA_TEMA") == "1"):
            return False
        try:
            genero = self.genero() or ""
            if genero in subidas.SO_DE_NOITE and not self.escuro():
                return False
            if self.quieto() or self.em_night_city() \
                    or self.rng_troca.random() >= subidas.SUBIDAS.get(genero, 0.0):
                return False
            s, o = self._escala, self._origem
            k = self.escala_inteira(s)
            mono = self._agora_ms / 1000.0 if self._agora_ms is not None else self.relogio()

            def pes(xb: float, p: str) -> tuple[int, int]:
                px, py = pontos.disp(xb, self.geo.pisos[p], s, o)
                return round((px - round(o[0])) / k), round((py - round(o[1])) / k)

            a, b = pes(self._x, self._piso), pes(x, piso)
            semente = hash((ponto, round(mono * 10))) & 0xffff
            ctx = subidas.Ctx(a, b, self._corpo_inteiro(self.player.indice), self._corpo_da_tag,
                              np.random.default_rng(semente), -1 if x <= self._x else 1, b[1] < a[1])
            if genero == "cartas":
                tp = self._salto_na_carta(x, a, b, mono, semente)
            else:
                tp = subidas.criar(genero, ctx, mono)
            if tp is None:
                return False
            usados = [e for e in self._enfeites_a_vista() if e.d.nome in tp.usa + tp.leva]
            if any(e.ocupado_por is not None or not e.no_lugar(mono) for e in usados):
                return False   # um pet está nele, ou ele ainda está chegando: sem cópia, ela vai pela escada
            if usados:
                tp = subidas.NoBolso(tp, ctx, mono, [self._objeto(e, mono) for e in usados if e.d.nome in tp.usa],
                                     [e.d.nome for e in usados if e.d.nome in tp.leva], self._mao_aberta)
        except Exception:  # noqa: BLE001 - na dúvida, a escada
            log.exception("condessa: a subida por tema falhou; ela vai pela escada")
            return False
        self._teleporte = (tp, ponto, s, o, self.geo, self._piso)
        self._plano = []   # ocupada e fora de qualquer ponto até chegar
        for e in usados:
            e.guardar(partial(self._no_bolso, tp, e.d.nome))
        return True

    def _no_bolso(self, tp, nome: str, mono: float) -> float | None:
        """Quanto do enfeite está no lugar; ``None`` quando a subida acabou (ou foi largada no meio)."""
        return tp.nivel(nome, mono) if self._teleporte is not None and self._teleporte[0] is tp else None

    def _enfeites_a_vista(self) -> list:
        convivio = getattr(self.diretor, "enfeites", None)
        return [] if convivio is None else list(convivio.vivos())

    def _objeto(self, e, mono: float) -> subidas.Objeto:
        """O enfeite na grade dela (px do quadro, 1 a cada célula do sprite)."""
        s, o = self._escala, self._origem
        k = self.escala_inteira(s)
        x, y, w, h = e.p.caixa
        (x0, y0), (x1, y1) = (pontos.disp(sp.base(u), sp.base(v), s, o)
                              for u, v in ((x, y), (x + w, y + h)))
        img = e.agora(mono).scaled(max(1, round((x1 - x0) / k)), max(1, round((y1 - y0) / k)))
        return subidas.Objeto(e.d.nome, magia._np(img), round((x0 - round(o[0])) / k),
                              round((y0 - round(o[1])) / k))

    def _mao_aberta(self, lado: int) -> list[carta.Corpo]:
        """Ela se vira para o lado (-1 = esquerda) e abre a mão: o gesto da carta, sem a carta."""
        q = self.folha.tags.get(JOGAR if lado < 0 else JOGAR + "~")
        if q is None:
            return []
        seq = q.sequencia()
        vira = seq[:len(seq) - 1 - len(CARTA_NOS_DEDOS) - PONTE_PASSOS]
        return [self._corpo_inteiro(i) for i in (*vira, seq[-1])]

    def _corpo_da_tag(self, tag: str, i: int) -> carta.Corpo:
        """O quadro ``i`` da animação ``tag`` (para as ``subidas``); ``KeyError`` sem a folha."""
        return self._corpo_inteiro(self.folha.tags[tag].sequencia()[i])

    def _salto_na_carta(self, x: float, a: tuple[int, int], b: tuple[int, int], mono: float,
                        semente: int) -> carta.Salto | None:
        """Ela joga a carta e aparece onde a carta caiu."""
        tag = JOGAR if x <= self._x else JOGAR + "~"
        arte = carta.ler() if tag in self.folha.tags else None
        if arte is None:
            return None
        seq = self.folha.tags[tag].sequencia()
        com_carta = len(seq) - 1 - len(CARTA_NOS_DEDOS) - PONTE_PASSOS
        ref = self.folha.quadros[seq[-2]].ref
        mao = CARTA_MAO[0] - ref[0]
        if tag != JOGAR:   # o quadro espelhado conta da outra ponta
            mao = self.folha.quadros[seq[-2]].w - CARTA_MAO[0] - ref[0]
        gesto = [carta.Passo(self.folha.quadros[i].dur / 1000.0, self._corpo_inteiro(i),
                             (mao, CARTA_MAO[1] - ref[1]) if com_carta <= n else None)
                 for n, i in enumerate(seq)]
        return carta.Salto(gesto, self._corpo_inteiro(self.player.indice), a, b, arte, mono, semente=semente)

    def _corpo_inteiro(self, i: int) -> carta.Corpo:
        """O quadro ``i`` com o visual e as peças do acessório."""
        q = self.folha.quadros[i]
        img = QImage(q.w, q.h, QImage.Format.Format_RGBA8888)
        img.fill(0)
        c = self.camada_acessorio if self._acessorio and self._ancora_json is not None else None
        pecas = c.pecas(i, self._acessorio) if c is not None else ()
        p = QPainter(img)
        for im, x, y, z in pecas:
            if z == "atras":
                p.drawImage(x, y, im)
        p.drawImage(0, 0, self._recolor(i, self.quadros.imagem(i)))
        for im, x, y, z in pecas:
            if z != "atras":
                p.drawImage(x, y, im)
        p.end()
        return carta.Corpo(magia._np(img), q.ref)

    @property
    def sem_sombra(self) -> bool:
        """No meio da subida na carta ela não está em piso nenhum."""
        tp = self._teleporte and self._teleporte[0]
        return getattr(tp, "por_tema", False) and tp.sumida(self._vivo_mono)

    def _teleporte_tick(self, mono: float) -> None:
        if self._teleporte is None:
            return
        tp, ponto, s, *_ = self._teleporte
        if getattr(tp, "por_tema", False):
            if tp.voltou and tp.acabou(mono):   # interrompida antes de soltar a carta: ficou
                self._teleporte = self._plano = None
                return
            if tp.chegando(mono):   # a sombra, o balão e a câmera já vão com ela
                self._x, self._piso = self.geo.pontos[ponto]
        if tp.acabou(mono) or s != self._escala:   # a escala da tela mudou: chega já (o parallax só desloca)
            self._x, self._piso = self.geo.pontos[ponto]
            self._teleporte = None
            self._plano = None

    # ---------------------------------------------------------------- Sandevistan (F2a)

    def _sv_pode(self) -> bool:
        """Com a roupa do Cyberpunk vestida, fora da magia e fora do modo quieto."""
        if os.environ.get("MAGI_NO_SANDEVISTAN") == "1" or self._magia is not None:
            return False
        if not sv.ativo(self._acessorio, self._visual):
            return False   # itens de um jogo só com ele ativo
        try:
            return not self.quieto()
        except Exception:  # noqa: BLE001 - na dúvida, quieta
            log.exception("condessa: o modo quieto falhou; sem Sandevistan")
            return False

    def _sv_decidir(self, ponto: str, pernas: list) -> bool:
        """Esta ida vai com o Sandevistan? Só no mesmo piso: em Night City as longas sempre (a rajada), as
        outras no sorteio."""
        if not self._sv_pode() or any(troca is not None for _x, troca in pernas):
            return False
        x = self.geo.pontos[ponto][0]
        nc = isinstance(self.geo.troca, Teletransporte) or self.em_night_city()
        if nc and abs(x - self._x) >= TELEPORTE_LONGE:
            return True
        k = self.escala_inteira(self._escala)
        dist = abs(self._disp_x(x) - self._disp_x(self._x)) / k   # px do sprite
        return sv.sortear(dist, PASSO_ANDAR * sum(self.montagem.pesos["andar"]), self._sv_rng)

    @property
    def sandevistan(self) -> bool:
        """A ida em curso vai com o Sandevistan."""
        return self._sv_ida

    def _sv_semear(self) -> None:
        """Quadro novo dela na ida: o que saiu fica onde estava e, entre lá e cá, as cópias do meio do passo.
        Parada no lugar (o começo do começar, o fim do parar), nada nasce."""
        i = self.player.indice
        ant, self._sv_ant = self._sv_ant, (i, self._x)
        if ant is None or ant[1] == self._x:
            return
        t = self._agora_ms if self._agora_ms is not None else self.relogio() * 1000.0
        if self._sv is None or self._sv.desligou is not None:
            self._sv = sv.Rastro(sv.ESTILO, self._sv_mapas)
        k = self.escala_inteira(self._escala)
        y = self._y_pes()
        vis = id(self._visual)

        def fonte(j: int):
            return lambda: self._recolor(j, self.quadros.imagem(j))

        antes = ((ant[0], vis), fonte(ant[0]), ant[1], y)
        agora = ((i, vis), fonte(i), self._x, y)
        self._sv.semear_caminho(t, antes, agora, (self._x - ant[1]) * self._escala / k)

    def _sv_fim(self) -> None:
        """A ida acabou: o passo volta ao normal e as cópias somem (da mais velha à mais nova)."""
        self._sv_ida, self._sv_ant = False, None
        self.player.ritmo = {}
        if self._sv is not None:
            self._sv.desligar(self._agora_ms if self._agora_ms is not None else self.relogio() * 1000.0)

    def _sv_cortar(self) -> None:
        """Sem rastro já (o modo quieto, a roupa saiu, o cenário mudou)."""
        self._sv_fim()
        self._sv = None

    def _sv_tick(self, ms: float) -> None:
        self._sv_t = ms
        if (self._sv_ida or self._sv is not None) and not self._sv_pode():
            self._sv_cortar()
        elif self._sv_ida and self._plano is None:
            self._sv_fim()
        if self._sv is not None and self._sv.acabou(ms):
            self._sv = None

    def _sv_desenho(self) -> tuple | None:
        r = self._sv
        if r is None:
            return None
        return tuple((id(c), nv) for c, nv in r.visiveis(self._sv_t)), r.tcham(self._sv_t)

    def _sv_retangulo(self, c, s: float, o: tuple[float, float], k: int) -> QRect:
        """Onde a cópia ``c`` cai no dispositivo: os pés dela (base 1920, no parallax) e o ref do quadro."""
        q = self.folha.quadros[c.chave[0]]
        ref = q.ref if isinstance(q, QuadroM) else (round(self._ancora_x), self._pe_y)
        px, py = pontos.disp(c.x, c.y, s, o)
        return QRect(px - ref[0] * k, py - ref[1] * k, q.w * k, q.h * k)

    def _sv_caixa(self, s: float, o: tuple[float, float], k: int) -> QRect:
        r = QRect()
        if self._sv is not None:
            for c, _nv in self._sv.visiveis(self._sv_t):
                r = r.united(self._sv_retangulo(c, s, o, k))
        return r

    def _sv_pintar(self, p: QPainter, t_ms: float, s: float, k: int) -> QRect:
        """As cópias, atrás dela; devolve a caixa delas (vazia sem rastro)."""
        if self._sv is None:
            return QRect()
        o = self._origem
        self._sv.pintar(p, t_ms, lambda c, _im: self._sv_retangulo(c, s, o, k))
        return self._sv_caixa(s, o, k)

    def _sv_pintar_clarao(self, p: QPainter, dst: QRect, t_ms: float) -> None:
        """O clarão da partida por cima dela (3 fases de 40 ms)."""
        r = self._sv
        fase = 0 if r is None else r.tcham(t_ms)
        if not fase:
            return
        i = self.player.indice
        chave = (i, id(self._visual), fase)
        im = self._sv_clarao.get(chave)
        if im is None:
            corpo = sv.rgba(self._recolor(i, self.quadros.imagem(i)))
            a = sv.clarao(corpo, r.cor(t_ms), fase, r.est.clarao_forte)
            h, w = a.shape[:2]
            im = QImage(np.ascontiguousarray(a).tobytes(), w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
            self._sv_clarao[chave] = im
            while len(self._sv_clarao) > 6:
                self._sv_clarao.popitem(last=False)
        p.drawImage(dst, im)

    # ---------------------------------------------------------------- a troca de cenário (I5, D1)

    @property
    def dormindo(self) -> bool:
        return self.player.loop_final in rv.LOOPS_SONO

    def pronta_para_mudar(self) -> bool:
        """(fase 1) De pé no idle, sem nada na fila, fora da escada e sem o assento à vista; dormindo também
        (ela muda dormindo)."""
        if self._teleporte is not None or self._pose is not None:
            return False
        if self.dormindo and not self.ocupado:
            return True
        a = self.assento
        return (not self.ocupado and self._escada is None and self.player.loop_final == "idle"
                and (a is None or not a.visivel))

    def cores_da_areia(self) -> areia.Cores:
        """(D1) A areia na cor da magia; a de glitch só com a roupa do Cyberpunk vestida."""
        return areia.GLITCH if self._acessorio in glitch.IDS and self._visual is not None else areia.LILAS

    def _fica_na(self, geo: Geometria, lugar: str | None) -> bool:
        """O lugar dela existe na geometria nova, no mesmo canto da tela (o mesmo x e a mesma altura)."""
        if lugar is None or lugar not in geo.pontos:
            return False
        x, piso = geo.pontos[lugar]
        return abs(x - self._x) < 0.5 and abs(geo.pisos[piso] - self.geo.pisos[self._piso]) < 0.5

    def destino_na(self, geo: Geometria) -> str:
        """Aonde ela vai na geometria nova: dormindo, ao ponto da noite (sem ele, a casa: D5); senão ao lugar
        de mesmo nome, ou à casa."""
        if self.dormindo:
            p = geo.rotinas.get("noite")
            return p if p in geo.pontos else geo.casa
        lugar = self.lugar
        return lugar if lugar in geo.pontos else geo.casa

    def trocar_geometria(self, geo: Geometria, mono: float | None = None) -> str | None:
        """(I5, D1) A troca de cenário passa a vida dela para ``geo``, dentro da magia: se o lugar dela
        existe lá no mesmo canto, ela fica; senão vira **areia** (``cores_da_areia``) e se remonta no
        ``destino_na``.
        Dormindo, continua dormindo. Os elementos (os pets, o assento, a fogueira) são refeitos na geometria
        nova na próxima ``elementos()``. Devolve o ponto aonde a areia vai (``None``: ficou)."""
        if geo == self.geo and geo.tema == self.geo.tema:
            return None
        mono = (self._agora_ms / 1000.0 if self._agora_ms is not None else self.relogio()) if mono is None \
            else mono
        if self._teleporte is not None:   # no meio de uma ida: chega primeiro (sem a areia de lá)
            tp, ponto, *_ = self._teleporte
            self._x, self._piso = self.geo.pontos[ponto]
            self._teleporte, self._plano = None, None
        if self.voo is not None:   # no ar: pousa já, a areia a leva
            self.voo = self._plano = None
        s, o = self._escala, self._origem
        k = self.escala_inteira(s)
        lugar = None if self._plano is not None else self.lugar
        fica = self._fica_na(geo, lugar) and not self.dormindo
        geo_a, piso_a = self.geo, self._piso
        antes, a = self.imagem_atual(mono), self.rect_dispositivo(s, o)
        destino = lugar if fica else self.destino_na(geo)
        dormindo = self.dormindo
        geo = self.cama.trocar(geo, dormindo)   # com o ponto do ninho de lá
        if not fica:
            destino = self.destino_na(geo)
        # tudo o que era da geometria de antes acaba aqui (a areia esconde o corte)
        self._plano = self._passo = self._escada = self._y_degrau = None
        self._sv_cortar()
        self._balao_fixo = None
        self._escondido = (None, False)
        if not dormindo and (self.player.loop_final != "idle" or self.player.fila):
            self.player.iniciar(mono * 1000.0)
        self.geo = geo
        self._elementos = None
        self.licenca = self.assento = None
        self._x, self._piso = geo.pontos[destino]
        d = self.diretor
        if d is not None and hasattr(d, "trocar_geometria"):
            d.trocar_geometria(geo, agora=mono)
        if fica:
            return None
        depois, b = self.imagem_atual(mono), self.rect_dispositivo(s, o)
        ox, oy = o

        def canto(r: QRect) -> tuple[int, int]:
            return round((r.x() - ox) / k), round((r.y() - oy) / k)

        try:
            semente = hash((destino, round(mono * 10))) & 0xffff
            tp = areia.Teleporte(antes, canto(a), depois, canto(b), mono, semente=semente,
                                 cores=self.cores_da_areia())
        except ValueError:   # sem desenho (folha sem o quadro): chega já
            return destino
        self._teleporte = (tp, destino, s, o, geo_a, piso_a)
        self._plano = []   # ocupada e fora de qualquer ponto até chegar
        return destino

    @property
    def teleportando(self) -> bool:
        return self._teleporte is not None

    def _teleporte_rect(self, mono: float) -> QRect | None:
        """Onde o quadro do teletransporte cai (dispositivo) e a caixa do que tem desenho nele."""
        if self._teleporte is None:
            return None
        tp, _p, s, *_ = self._teleporte
        o = self._origem
        k = self.escala_inteira(s)
        qd = tp.quadro(mono)
        x, y = round(o[0]) + qd.x * k, round(o[1]) + qd.y * k
        x0, y0, x1, y1 = qd.caixa
        return QRect(x + x0 * k, y + y0 * k, max(1, (x1 - x0) * k), max(1, (y1 - y0) * k))

    # ---------------------------------------------------------------- jogada para cima (``voo``)

    def pegar(self, mono: float) -> bool:
        """Ele a tirou do chão com o mouse (Pedro, 2026-12-31). Só de pé e solta; no meio de uma caminhada
        também vale. No ar ela fica sempre de pé: o corpo dela não gira."""
        if (self.voo is not None or self._teleporte is not None or self._escada is not None
                or self._pose is not None or self.nos_degraus
                or self._passo is None and self.player.loop_final not in NO_CHAO):
            return False
        self._passo, self._plano = None, []  # ocupada e fora de qualquer ponto até pousar
        self._sv_cortar()
        self._sv_ida, self.player.ritmo = False, {}
        self.player.limpar_fila()
        self.voo = Voo(self.geo, self._x, self._y_pes(), self._altura * self.escala_inteira(self._escala)
                       / self._escala, mono, forca=VOO_FORCA, queda=VOO_QUEDA)
        self._voo_de = self._piso
        self._voo_quadro(mono * 1000.0)
        return True

    def _voo_quadro(self, ms: float) -> None:
        """Na mão, a cara de susto; solta, os braços para cima. Os dois ficam no meio da expressão."""
        p, na_mao = self.player, self.voo.na_mao
        tag, (de, ate) = ("expr2:surpresa", VOO_SUSTO) if na_mao else ("pulinho", VOO_BRACOS)
        if not p.tem(tag):
            tag, (de, ate) = "pulinho", VOO_BRACOS
        if p.tag != tag:
            p.tocar(tag, ms, loop=False, destino="idle", pos=0 if na_mao else 2)
        elif p.pos_na_tag > ate:
            p.tocar(tag, ms, loop=False, destino="idle", pos=de)

    def _voo_tick(self, mono: float) -> None:
        v = self.voo
        if v is None:
            return
        pousou = v.passo(mono)
        self._x, self._piso = v.x, pousou or v.piso_embaixo()
        if pousou is None:
            self._voo_quadro(mono * 1000.0)
            return
        self.voo = self._plano = None
        self.player.tocar("pulinho", mono * 1000.0, loop=False, destino="idle", pos=VOO_BRACOS[1] + 1)
        if self.ao_pousar is not None:
            self.ao_pousar(v, self._voo_de)

    def levar(self, x: float) -> bool:
        """(``companhia.mao``) Pela mão: anda até ``x`` no piso em que está. Pode ser chamado a cada quadro:
        no meio do caminho o alvo muda sem ela parar; se ele ficou para trás, ela para no fim do passo (e a
        chamada seguinte a vira). ``True`` = está indo."""
        if self._teleporte is not None or self._escada is not None or self._pose is not None:
            return False
        ps, d_falta = self._passo, self._disp_x(x) - self._disp_x(self._x)
        k = PASSO_ANDAR * self.escala_inteira(self._escala)
        if self._plano is None:
            p = self.player
            pesos = self.montagem.pesos
            minimo = LEVAR_ENCURTA * k * sum(sum(pesos[n]) for n in ("comecar", "andar", "parar"))
            if abs(d_falta) < minimo or p.loop_final != "idle" or p.fila:
                return False
            self._sv_ida, self._sv_ant, self.player.ritmo = False, None, {}
            self._plano = [(x, None)]
            if not self._nova_perna(pressa=True):  # puxada pela mão, ela não espera o fim da respiração
                self._plano = None
                return False
            return True
        if ps is None or "trilha" in ps or self._plano[0][1] is not None or ps["parar_pedido"] \
                or ps["andar"] == 0:
            return True
        comecar, andar, parar = ps["tags"]
        pesos, fim = self.montagem.pesos[andar], sum(self.montagem.pesos[parar])
        pos = (ps["andar"] - 1) % len(pesos)
        volta = sum(pesos[pos + 1:])  # o que falta desta volta do andar
        lado = -1 if ps["d"] < 0 else 1
        mais = 0 if d_falta * lado <= 0 else max(0, round((abs(d_falta) / k - volta - fim) / sum(pesos)))
        if not mais:  # perto ou para trás: para no fim desta volta, com o passo mais curto se precisar
            inteiro = k * (volta + fim)
            d_falta = round(lado * min(inteiro, max(LEVAR_ENCURTA * inteiro, d_falta * lado)))
            x = self._x + d_falta / self._escala
            lo, hi = self.geo.limites.get(self._piso, (x, x))
            x = min(hi, max(lo, x))
            d_falta = self._disp_x(x) - self._disp_x(self._x)
        ps.update(x0=self._x, d=d_falta or lado, w=max(volta + mais * sum(pesos) + fim, 1e-6), c=0.0,
                  n=(ps["andar"] - 1) // len(pesos) + 1 + mais)
        self._plano[0] = (x, None)
        return True

    def _disp_x(self, x: float) -> int:
        return round(x * self._escala + self._origem[0])

    def _nova_perna(self, pressa: bool = False) -> bool:
        """Começa a perna seguinte do plano; ``False`` se não há (o plano acabou). ``pressa``: sem esperar a
        volta do idle acabar."""
        while self._plano:
            alvo, troca = self._plano[0]
            if troca is not None and troca[0] == "degraus":
                return self._perna_degraus(alvo, troca[1])
            d = self._disp_x(alvo) - self._disp_x(self._x)
            if d == 0:
                self._fim_perna()
                if self._escada is not None:
                    return True  # chegou ao pé/topo: o lance segue (``_escada_aviso``)
                continue
            esq = d < 0
            comecar, andar, parar = ("comecar", "andar", "parar") if esq else ("comecar~", "andar~", "parar~")
            k = self.escala_inteira(self._escala)
            wc, wp = sum(self.montagem.pesos[comecar]), sum(self.montagem.pesos[parar])
            n = max(1, round((abs(d) / (PASSO_ANDAR * k) - wc - wp) / sum(self.montagem.pesos[andar])))
            total = wc + wp + n * sum(self.montagem.pesos[andar])
            self._passo = {"x0": self._x, "d": d, "w": total, "c": 0.0, "n": n, "andar": 0,
                           "tags": (comecar, andar, parar), "parar_pedido": False, "saiu": False}
            if not self.player.pedir(comecar, pressa):
                self._passo = None
                self._plano = None
                return False
            return True
        self._plano = None
        return False

    def _perna_degraus(self, alvo: float, piso: str) -> bool:
        """(I10b) A perna da escada de degraus: o mesmo ``comecar``/``andar``/``parar`` do chão, para o lado
        em que a escada vai, com os pés passando de degrau em degrau (``geometria.ponto_na_trilha``): um
        degrau por pé, as voltas que couberem."""
        dg = self.geo.degraus
        sobe = piso == dg.topo[1]
        trilha = dg.trilha(self.geo.pisos, sobe)
        d = self._disp_x(alvo) - self._disp_x(self._x)
        esq = d < 0
        comecar, andar, parar = ("comecar", "andar", "parar") if esq else ("comecar~", "andar~", "parar~")
        wc, wp = sum(self.montagem.pesos[comecar]), sum(self.montagem.pesos[parar])
        n = max(DEGRAUS_VOLTAS_MIN, round((len(trilha) - 1) / DEGRAUS_POR_VOLTA))
        total = wc + wp + n * sum(self.montagem.pesos[andar])
        self._passo = {"x0": self._x, "d": d, "w": total, "c": 0.0, "n": n, "andar": 0,
                       "tags": (comecar, andar, parar), "parar_pedido": False, "saiu": False,
                       "trilha": trilha}
        self._y_degrau = trilha[0][1]
        if not self.player.pedir(comecar):
            self._passo = self._plano = self._y_degrau = None
            return False
        return True

    @property
    def nos_degraus(self) -> bool:
        """(I10b) Subindo ou descendo a escada de degraus (fora do chão)."""
        return self._passo is not None and "trilha" in self._passo

    def _y_pes(self) -> float:
        """O y dos pés (base 1920): o do piso, o do degrau em que ela está (I10b) ou o do voo."""
        if self.voo is not None:
            return self.voo.y
        return self.geo.pisos[self._piso] if self._y_degrau is None else self._y_degrau

    def _fim_perna(self) -> None:
        alvo, troca = self._plano.pop(0)
        self._x = alvo
        self._passo = None
        self._y_degrau = None
        if troca is not None:
            if isinstance(self.geo.troca, TrocaEscada):
                self._iniciar_escada(troca[1])
                return
            if troca[0] == "degraus":   # (I10b) chegou ao fim da escada de degraus: está no outro piso
                self._piso = troca[1]
                return
            if self.geo.degraus is not None:   # (I10b) no pé (ou no alto): a perna seguinte é a escada
                self._plano.insert(0, (troca[0], ("degraus", troca[1])))
                return
            self._x, self._piso = troca

    # ---------------------------------------------------------------- escada (santuário, D9)

    @property
    def na_escada(self) -> bool:
        """Num lance de escada (do virar no pé/topo até voltar ao idle do outro piso), ou nos degraus
        (I10b)."""
        return self._escada is not None or self.nos_degraus

    def interromper(self) -> None:
        """A conversa chegou no meio de uma ida (D9): termina o lance em curso e para. Andando até a escada,
        para no pé/topo sem subir/descer; na escada, termina o lance (subindo, ainda sai de trás do vaso, até
        ``saida_x``); andando no piso, termina a perna. Com a troca pelo bastidor (palco antigo), nada
        muda."""
        t = self.geo.troca
        if self._teleporte is not None and getattr(self._teleporte[0], "por_tema", False):
            self._teleporte[0].interromper(self._agora_ms / 1000.0 if self._agora_ms is not None
                                           else self.relogio())
            return
        if self.geo.degraus is not None and self._plano:   # (I10b) nos degraus, termina a escada; antes, para
            alvo, troca = self._plano[0]
            na_escada = self.nos_degraus or (troca is not None and troca[0] == "degraus")
            self._plano = self._plano[:1] if na_escada else [(alvo, None)]
            return
        if not isinstance(t, TrocaEscada) or self._plano is None:
            return
        e = self._escada
        if e is not None:
            resto = self._plano[:1]
            if e["sobe"] and resto and t.saida_x is not None:
                resto = [(max(resto[0][0], min(t.saida_x, e["x0"])), None)]
            self._plano = resto if e["sobe"] else []
        elif self._plano:
            self._plano = [(self._plano[0][0], None)]

    def _voltas(self, sobe: bool) -> int:
        """Quantas voltas do ciclo cabem entre o pé e o topo na escala atual (o passo fica perto de
        ``TrocaEscada.degrau``)."""
        s = self._escala
        k = self.escala_inteira(s)
        g, mt, t = self.geo, self.montagem, self.geo.troca
        alto = (g.pisos[g.pontos[t.pe][1]] - g.pisos[g.pontos[t.topo][1]]) * s
        resto = alto - (mt.escada_beirada - mt.escada_dt[1] + mt.escada_dc[1]) * k
        n = round(resto / (2 * t.degrau * s))
        return min(max(n, ESCADA_VOLTAS[0]), ESCADA_VOLTAS[-1])

    def _iniciar_escada(self, piso_destino: str) -> None:
        """Chegou ao pé (ou ao topo): vira de costas (ou de lado), sobe (desce) e volta ao idle."""
        sobe = piso_destino == self.geo.pontos[self.geo.troca.topo][1]
        n = self._voltas(sobe)
        tag = f"escada:{'subir' if sobe else 'descer'}{n}"
        passos = (("costas2:virar-costas", tag, "desvirar") if sobe
                  else ("virar", tag, "costas2:desvirar-costas"))
        p = self.player
        if not all(p.pedir(t) for t in passos):
            p.limpar_fila()  # sem a escada: fica onde está
            self._plano = []
            return
        self._escada = {"tag": tag, "n": n, "sobe": sobe, "x0": self._x, "piso0": self._piso,
                        "piso1": piso_destino, "tocou": False, "fim": False}

    def _escada_ancoras(self, s: float, origem: tuple[float, float]) -> tuple[tuple, tuple, float, int]:
        """(pé, topo, passo, k) em pixels do dispositivo: onde ela fica em pé embaixo e em cima e o passo de
        um degrau. O centro da escada vem de onde ela começou (``dc``/``dt`` da folha), então não há pulo
        em nenhuma escala; no QHD ele cai no ``ESCADA_X`` do quarto."""
        e, mt, g = self._escada, self.montagem, self.geo
        k = self.escala_inteira(s)
        (dcx, dcy), (dtx, dty) = mt.escada_dc, mt.escada_dt
        ax, ay = pontos.disp(e["x0"], g.pisos[e["piso0"]], s, origem)
        by = pontos.disp(0, g.pisos[e["piso1"]], s, origem)[1]
        if e["sobe"]:
            pe, topo = (ax, ay), (ax + (dtx - dcx) * k, by)
        else:
            pe, topo = (ax + (dcx - dtx) * k, by), (ax, ay)
        passo = (pe[1] - dcy * k - topo[1] - (mt.escada_beirada - dty) * k) / (2 * e["n"])
        return pe, topo, passo, k

    def _escada_ponto(self, s: float, origem: tuple[float, float]) -> tuple[int, int] | None:
        """Onde o ``ref`` do quadro atual da escada cai (dispositivo); ``None`` fora da tag da escada."""
        e, c = self._escada, self.player._clipe
        if e is None or c is None or c.tag != e["tag"]:
            return None
        grupo, j, _ay = self.montagem.escada[e["tag"]][c.pos]
        pe, topo, passo, _k = self._escada_ancoras(s, origem)
        if grupo == "topo":
            return topo
        if grupo == "chao":
            return pe
        return pe[0], pe[1] - round(j * passo)

    def _escada_aviso(self, tag: str) -> bool:
        """Quadro novo durante o lance: ``True`` se o lance cuidou dele."""
        e = self._escada
        if e is None:
            return False
        if tag == e["tag"]:
            e["tocou"] = True
            return True
        if e["tocou"] and not e["fim"]:  # saiu da escada: ela fica em pé no outro piso
            e["fim"] = True
            pe, topo, _p, _k = self._escada_ancoras(self._escala, self._origem)
            x = (topo if e["sobe"] else pe)[0]
            self._x, self._piso = (x - self._origem[0]) / self._escala, e["piso1"]
        if e["fim"] and tag == "idle" and not self.player.fila:
            self._escada = None
            self._nova_perna()
        return True

    def _aviso(self, tag: str, pos: int) -> None:
        """Quadro novo do player: anda a posição no ritmo do andar e encerra a perna no fim do parar."""
        if self._escada_aviso(tag):
            return
        ps = self._passo
        if ps is None:
            return
        comecar, andar, parar = ps["tags"]
        if tag in (comecar, andar, parar):
            ps["saiu"] = True
            pesos = self.montagem.pesos.get(tag, [])
            if tag == parar and pos == 0 and ps.get("ultimo") == (andar, 0):
                ps["c"] -= self.montagem.pesos[andar][0]  # o quadro 0 do andar não chegou a aparecer
            ps["ultimo"] = (tag, pos)
            ps["c"] += pesos[pos] if pos < len(pesos) else 0.0
            if "trilha" in ps:   # (I10b) nos degraus: x e y pelo caminho dos pés
                self._x, self._y_degrau = ponto_na_trilha(ps["trilha"], min(1.0, ps["c"] / ps["w"]))
            else:
                off = round(ps["d"] * min(1.0, ps["c"] / ps["w"]))
                self._x = ps["x0"] + off / self._escala
            if self._sv_ida:
                self._sv_semear()
            if tag == andar:
                ps["andar"] += 1
                # pede o parar já dentro da última volta (no 2º quadro dela): ele entra no quadro 0
                # seguinte, depois de exatamente n voltas (pedido no quadro 0, entraria nele mesmo)
                if not ps["parar_pedido"] and ps["andar"] >= len(pesos) * (ps["n"] - 1) + 2:
                    ps["parar_pedido"] = self.player.pedir(parar)
        elif ps["saiu"] and tag == "idle":
            self._fim_perna()
            if self._escada is None:
                self._nova_perna()
            if self._plano is None:
                self._sv_fim()

    def _bastidor_escondido(self) -> bool:
        """Os dois pontos do bastidor ficam inteiros fora do palco visível (atrás dos cards)?"""
        clip = self.cobertura
        if clip is None:
            return False
        s, o = self._escala, self._origem
        chave = (id(clip), s, o)
        if self._escondido[0] == chave:
            return self._escondido[1]
        r = self._calc_escondido(clip, s, o)
        self._escondido = (chave, r)
        return r

    def _calc_escondido(self, clip, s, o) -> bool:
        k = self.escala_inteira(s)
        g = self.geo
        for piso in g.pisos:
            px, py = pontos.disp(g.troca.x, g.pisos[piso], s, o)
            for tag in ("comecar", "andar", "parar", "idle", "comecar~", "andar~", "parar~"):
                for i in self.folha.tags[tag].sequencia():
                    q = self.folha.quadros[i]
                    x0, y0, x1, y1 = self.quadros.caixa_opaca(i)  # só o que aparece
                    r = QRect(px + (x0 - q.ref[0]) * k, py + (y0 - q.ref[1]) * k,
                              (x1 - x0) * k, (y1 - y0) * k)
                    if clip.intersects(pontos.rect_base(r, s, o).adjusted(0.5, 0.5, -0.5, -0.5)):
                        return False
        return True

    # ---------------------------------------------------------------- geometria

    def escala_inteira(self, s: float) -> int:
        """k: pixels do dispositivo por pixel do sprite, para a escala ``s`` da base 1920."""
        alvo = ALTURA_MOCK * palco.F * s
        return max(1, round(alvo / max(1, self._altura)))

    @property
    def escala_atual(self) -> tuple[float, tuple[float, float]]:
        """(escala, origem) da última pintura (os elementos ligados a ela usam)."""
        return self._escala, self._origem

    def rect_dispositivo(self, s: float, origem: tuple[float, float] = (0.0, 0.0)) -> QRect:
        """Onde o quadro atual (canvas inteiro × k) cai em pixels do dispositivo."""
        k = self.escala_inteira(s)
        q = self.folha.quadros[self.player.indice]
        ref = q.ref if isinstance(q, QuadroM) else (round(self._ancora_x), self._pe_y)
        pt = self._escada_ponto(s, origem) if self._escada is not None else None
        px, py = pt or pontos.disp(self._x, self._y_pes(), s, origem)
        alto = self.cama.altura.px
        if alto:   # erguida pelo ninho
            py -= round(alto * sp.base(1.0) * s)
        return QRect(px - ref[0] * k, py - ref[1] * k, q.w * k, q.h * k)

    def cabeca_rect(self) -> tuple[float, float, float, float] | None:
        """A cabeça dela no quadro atual (x, y, w, h na base 1920, na escala da última pintura): a faixa de
        cima da silhueta (``CABECA_FRACAO`` da altura do idle). ``None`` num quadro vazio."""
        s, o = self._escala, self._origem
        i = self.player.indice
        if i not in self._faixas:
            banda = max(1, round(self._altura * CABECA_FRACAO))
            self._faixas[i] = _faixa_de_cima(self.quadros.imagem(i), banda)
        f = self._faixas[i]
        if f is None:
            return None
        q = self.folha.quadros[i]
        d = self.rect_dispositivo(s, o)
        kx, ky = d.width() / max(1, q.w), d.height() / max(1, q.h)
        r = QRect(d.x() + round(f[0] * kx), d.y() + round(f[1] * ky), round((f[2] - f[0]) * kx),
                  round((f[3] - f[1]) * ky))
        b = pontos.rect_base(r, s, o)
        return b.x(), b.y(), b.width(), b.height()

    @property
    def balao_rect(self) -> tuple[float, float, float, float]:
        """Onde o balão de fala fica (x, y, w, h na base 1920; a tela desenha). No palco antigo (sem
        ``geo.balao``), o fixo ``palco.BALAO``. No santuário (I5), acima da cabeça dela, preso à área livre
        (``geometria.balao_rect``); na escada, no último lugar fixo de antes do lance."""
        g = self.geo
        if g.balao is None:
            b = palco.BALAO
            return b.x(), b.y(), b.width(), b.height()
        if self._escada is None or self._balao_fixo is None:
            c = self.cabeca_rect()
            if c is None:
                r = self._rect_base()
                c = (r.x(), r.y(), r.width(), 0.0)
            self._balao_fixo = balao_rect(c, self.balao_tam, g.balao, g.balao_folga)
        return self._balao_fixo

    # ---------------------------------------------------------------- o cabelo solto (``cabelo_solto``)

    def _cabelo_passo(self) -> tuple[int, float]:
        """(o mapa do cabelo agora, o instante em ms em que ele muda); (-1, inf) = o quadro como é."""
        q = self.folha.quadros[self.player.indice]
        cab = q.cabelo if isinstance(q, QuadroM) else ()
        c = self.player._clipe
        if not cab or c is None:
            return -1, float("inf")
        dur = max(1.0, q.dur / (self.player.ritmo.get(c.tag) or 1.0))
        n = len(cab)
        ms = c.inicio if self._cabelo_ms is None else self._cabelo_ms
        k = max(0, min(n - 1, int((ms - c.inicio) * n / dur + 1e-6)))
        j = k + 1
        while j < n and cab[j] == cab[k]:
            j += 1
        return cab[k], c.inicio + j * dur / n if j < n else float("inf")

    def _com_cabelo(self, img: QImage) -> QImage:
        """``img`` (o quadro atual, já com o visual) com o cabelo no passo de agora."""
        n = self._cabelo_passo()[0]
        if n < 0:
            return img
        c = self._cabelo_cache
        chave = (img.cacheKey(), n)
        r = c.get(chave)
        if r is None:
            q = self.folha.quadros[self.player.indice]
            r = c[chave] = self.quadros.mapas.aplicar_imagem(img, n, q.espelho)
            if len(c) > CACHE_CABELO:
                c.popitem(last=False)
        return r

    def imagem_atual(self, mono: float | None = None) -> QImage:
        """O quadro com o visual e o cabelo no passo de agora; com ``mono`` e a magia trocando o visual (M2),
        no meio da troca."""
        if mono is not None:
            g = self._corpo_glitch(mono, boca=False)
            if g is not None:   # (A3) só o canvas do quadro (a pintura usa a margem também)
                q = self.folha.quadros[self.player.indice]
                return g.copy(glitch.MARGEM[0], glitch.MARGEM[1], q.w, q.h)
        return self._com_cabelo(self._imagem_visual(mono))

    def _imagem_visual(self, mono: float | None = None) -> QImage:
        i = self.player.indice
        bruto = self.quadros.imagem(i)
        img = self._recolor(i, bruto)
        m = self._magia
        if mono is None or m is None or isinstance(m, glitch.MagiaGlitch):
            return img
        if self._magia_com is self._magia_base or self._visual is not self._magia_com:
            return img
        nivel, clarao = m.nivel_roupa(mono), m.clarao(mono)
        if nivel >= magia.NIVEIS and not clarao:
            return img
        chave = (id(m), i, nivel, clarao)
        c = self._roupa
        r = c.get(chave)
        if r is None:
            antes = self._visual_base(i, bruto)
            r = c[chave] = antes if nivel <= 0 and not clarao else magia.pontilhar_visual(
                antes, img, nivel, QColor(m.cores[0]), clarao)
            if len(c) > 48:
                c.popitem(last=False)
        return r

    def _visual_base(self, i: int, bruto: QImage) -> QImage:
        fn = self._magia_base
        if fn is None:
            return bruto
        c = self._base_cache
        chave = (id(fn), i)
        r = c.get(chave)
        if r is None:
            r = c[chave] = fn(bruto)
            if len(c) > CACHE_QUADROS:
                c.popitem(last=False)
        return r

    # ---------------------------------------------------------------- (A3) o glitch do Cyberpunk

    def _glitch_ativo(self, mono: float) -> bool:
        if self._magia is not None:
            return isinstance(self._magia, glitch.MagiaGlitch)
        return self._pulso is not None and self._pulso.ativo(mono)

    def _corpo_glitch(self, mono: float, boca: bool = True) -> QImage | None:
        """O corpo (com a boca da fala) no glitch, com ``glitch.MARGEM`` em volta do canvas; None = normal."""
        if not self._glitch_ativo(mono):
            return None
        m = self._magia
        fonte = self._pulso if m is None else m
        e = fonte.estado(mono)
        if e is None or e.parado:
            return None
        i = self.player.indice
        b = self.boca_visivel() if boca else None
        chave = (m is None, fonte.semente, None if m is None else (m.t0, m.entrando), e, i, id(self._visual),
                 None if b is None else (b[0].cacheKey(), b[1], b[2]), self._cabelo_passo()[0])
        c = self._glitch_cache
        r = c.get(chave)
        if r is not None:
            return r
        bruto = self.quadros.imagem(i)
        antes = depois = self._recolor(i, bruto)
        troca = m is not None and self._visual is self._magia_com and self._magia_com is not self._magia_base
        if troca:
            antes = self._visual_base(i, bruto)
        antes, depois = self._com_cabelo(antes), self._com_cabelo(depois)
        if b is not None:
            depois = self._com_boca(depois, b, self._recolor(("boca", b[0].cacheKey()), b[0]))
            antes = depois if not troca else self._com_boca(
                antes, b, b[0] if self._magia_base is None else self._magia_base(b[0]))
        r = c[chave] = glitch.compor(antes, depois, e, fonte.semente, None if m is None else m.limiar)
        if len(c) > 4:
            c.popitem(last=False)
        return r

    @staticmethod
    def _com_boca(img: QImage, b: tuple[QImage, int, int], boca: QImage) -> QImage:
        out = img.copy()
        p = QPainter(out)
        p.drawImage(b[1], b[2], boca)
        p.end()
        return out

    @staticmethod
    def _rect_glitch(dst: QRect, k: int) -> QRect:
        e, c, d, b = glitch.MARGEM
        return dst.adjusted(-e * k, -c * k, d * k, b * k)

    def _pulso_tick(self, mono: float) -> None:
        """O glitch curto de vez em quando, só com o visual vestido e fora da magia."""
        id_ = self._acessorio
        if id_ not in glitch.IDS or self._visual is None or self._ancora_json is None:
            self._pulso = None
            return
        if self._pulso is None:
            self._pulso = glitch.Pulso(mono, semente=hash((id_, round(mono))) & 0xffff)
        if self._magia is None and self._teleporte is None:
            self._pulso.tick(mono)

    def glitchar(self, mono: float) -> bool:
        """Dispara o glitch curto já; False sem o visual do Cyberpunk."""
        self._pulso_tick(mono)
        if self._pulso is None:
            return False
        self._pulso.disparar(mono)
        return True

    # ---------------------------------------------------------------- acessório e visual (C1)

    @property
    def acessorio(self) -> str | None:
        return self._acessorio

    def definir_acessorio(self, id_: str | None) -> None:
        """O acessório do jogo (``acessorio_regra.ACESSORIOS``) ou ``None``; sem arte, nada aparece (D12).
        ``MAGI_ACESSORIO=<id>`` fixa um (prévias) e ignora isto; ``MAGI_NO_ACESSORIOS=1`` desliga tudo."""
        if self._acessorio_forcado is None:
            self._acessorio = id_ or None
            self._assento_jogo(self._acessorio)

    def _assento_jogo(self, id_: str | None) -> None:
        if self.assento is not None:  # com ela sentada, troca embaixo dela, sem ela levantar (R9)
            self.assento.definir_jogo(id_)

    def definir_visual(self, fn=None) -> None:
        """Recolor do corpo (Rebecca, Witcher: ``visual_recolor``, fora do repo): ``fn(QImage) -> QImage``
        por quadro (e na boca da fala), com cache; ``None`` volta às cores dela."""
        if fn is not self._visual:
            self._visual = fn
            self._visual_cache.clear()

    def trocar_acessorio(self, id_: str | None, visual=None, mono: float | None = None) -> None:
        """(M1) A troca com magia: com acessório antes, ele se desfaz (``SAIR_S``) e só então entram o novo
        acessório e o ``visual``, surgindo (``ENTRAR_S``); sem antes, entram já surgindo. Sem ``mono`` ou
        com ``MAGI_NO_MAGIA=1``, a troca é seca. Uma troca no meio da magia termina a anterior na hora."""
        id_ = id_ or None
        if self._troca_pendente is not None:   # a saída anterior não acabou: a troca dela vale já
            self._troca_pendente = None
            if self._acessorio_forcado is None:
                self._acessorio = None
            self.definir_visual(None)
        self._magia = None
        velho = self._acessorio
        seca = mono is None or os.environ.get("MAGI_NO_MAGIA") == "1"
        if self._acessorio_forcado is not None:   # prévia fixa: só o visual muda
            self.definir_visual(visual)
            return
        if seca or velho == id_:
            self.definir_acessorio(id_)
            self.definir_visual(visual)
            return
        if velho is not None:
            self._magia = self._nova_magia(False, velho, mono)
            self._magia_base, self._magia_com = None, self._visual   # o visual dele se desfaz junto
            self._troca_pendente = (id_, visual)
            self._assento_jogo(id_)   # o assento não espera a magia da roupa
        else:
            self._entrar(id_, visual, mono)

    def _entrar(self, id_: str | None, visual, mono: float) -> None:
        antes = self._visual
        self.definir_acessorio(id_)
        self.definir_visual(visual)
        if id_ is None:
            self._magia = None
            return
        self._magia = self._nova_magia(True, id_, mono)
        self._magia_base, self._magia_com = antes, visual

    @staticmethod
    def _nova_magia(entrando: bool, id_: str, mono: float) -> magia.Magia:
        """A magia do acessório: o glitch no Cyberpunk (A3), o pontilhado com faíscas nos outros."""
        semente = hash((id_, round(mono))) & 0xffff
        if id_ in glitch.IDS:
            return glitch.MagiaGlitch(entrando, glitch.CORES, mono, semente=semente)
        cores, av = magia.cores_de(id_)
        return magia.Magia(entrando, cores, mono, av, semente=semente)

    @property
    def magia(self) -> magia.Magia | None:
        return self._magia

    # ---------------------------------------------------------------- (W2) o vivo da peça

    def _vibra(self) -> vivo.Vibra | None:
        return None if self._vivo is None else self._vivo[1]

    def _vivo_tick(self, mono: float) -> None:
        """Monta/desmonta o ``Vibra`` conforme o acessório à vista e anda a linha do tempo dele."""
        self._vivo_mono = mono
        id_ = self._acessorio
        c = self.camada_acessorio if id_ and self._ancora_json is not None else None
        if self._magia is None and self._camada_acc:
            self._camada_acc.led_tick(id_, self, mono)  # o LED da narrativa segue o humor dela
        des = None if c is None else c.desenhos.get(id_)
        if des is None or des.vivo != "vibra":
            self._vivo = None
            return
        if self._vivo is None or self._vivo[0] != id_:
            self._vivo = (id_, vivo.Vibra(mono, semente=hash((id_, round(mono))) & 0xffff))
        if self._magia is None:
            self._vivo[1].tick(mono)

    def _queda_tick(self, mono: float) -> None:
        """O chapéu que desce sobre os olhos no sono e sobe ao acordar (``acessorio_vivo.Queda``)."""
        c = self.camada_acessorio if self._acessorio and self._ancora_json is not None else None
        dorme = None if c is None else c.desce(self.player.indice, self._acessorio)
        if dorme is None:      # outra vista ou outro acessório: da próxima vez ele já aparece no lugar
            self._queda = None
            return
        if self._queda is None or self._queda[0] != self._acessorio:
            self._queda = (self._acessorio, vivo.Queda())
        self._queda[1].alvo(dorme, mono)

    def _pontas_tick(self, mono: float) -> None:
        """As pontas do cachecol que sobem quando o braço passa na frente e voltam depois (``Pontas``)."""
        c = self.camada_acessorio if self._acessorio and self._ancora_json is not None else None
        r = None if c is None else c.pontas(self.player.indice, self._acessorio)
        if r is None:          # outra vista ou outro acessório: da próxima vez elas já aparecem no lugar
            self._pontas = None
            return
        if self._pontas is None or self._pontas[:2] != (self._acessorio, r[0]):
            self._pontas = (self._acessorio, r[0], Pontas(r[1]))
        self._pontas[2].alvo(r[1], mono)

    def _dentro_do_chapeu(self, img: QImage) -> QImage:
        """O corpo sem o cabelo que sobraria acima da aba do chapéu (``CamadaAcessorio.escondido``)."""
        c = self.camada_acessorio if self._acessorio and self._ancora_json is not None else None
        if c is None:
            return img
        q = None if self._queda is None else self._queda[1].valor(self._vivo_mono)
        m = c.escondido(self.player.indice, self._acessorio, q)
        if m is None:
            return img
        chave = (img.cacheKey(), m.cacheKey())
        r = self._sob_chapeu.get(chave)
        if r is None:
            r = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
            p = QPainter(r)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
            p.drawImage(0, 0, m)
            p.end()
            self._sob_chapeu[chave] = r
            if len(self._sob_chapeu) > 48:
                self._sob_chapeu.popitem(last=False)
        return r

    def _queda_ativa(self, mono: float) -> bool:
        return self._queda is not None and self._queda[1].ativo(mono)

    def _queda_brilho(self, mono: float) -> list[tuple[int, int]]:
        """O tcham pequeno: duas estrelinhas nas pontas da aba quando o chapéu assenta (px do quadro)."""
        b = self._queda[1].tcham(mono) if self._queda is not None and self._magia is None else 0
        if not b:
            return []
        im, x, y, _z = self.pecas_visiveis()[0]      # a da cabeça vem primeiro
        ys, xs = np.nonzero(magia._np(im)[..., 3])
        if not len(xs):
            return []
        pontas = [(x + int(xs[i]), y + int(ys[i])) for i in (int(xs.argmin()), int(xs.argmax()))]
        return [(cx + dx, cy + dy) for cx, cy in pontas for dx, dy in magia.estrela_px(b, False)]

    def vibrar(self, mono: float) -> bool:
        """Dispara o tremor do medalhão já (o lobo do W4 entrando); False sem peça que vibre."""
        self._vivo_tick(mono)
        v = self._vibra()
        if v is None:
            return False
        v.disparar(mono)
        return True

    def _vivo_estado(self, mono: float | None) -> tuple[int, int] | None:
        v = self._vibra()
        if v is None or mono is None or self._magia is not None:
            return None
        return v.estado(mono)

    def _peca_viva(self, im: QImage, nivel: int) -> QImage:
        if nivel <= 0:
            return im
        chave = (im.cacheKey(), nivel)
        c = self._brilho
        r = c.get(chave)
        if r is None:
            r = c[chave] = vivo.brilhar(im, nivel)
            if len(c) > 4 * vivo.NIVEIS:
                c.popitem(last=False)
        return r

    def _magia_tick(self, mono: float) -> None:
        m = self._magia
        self._magia_mono = mono
        if m is None or not m.acabou(mono):
            return
        if not m.entrando and self._troca_pendente is not None:
            id_, visual = self._troca_pendente
            self._troca_pendente = None
            self.definir_visual(None)   # a saída terminou nas cores dela
            self._entrar(id_, visual, mono)
        else:
            self._magia = None

    def _magia_centro(self) -> tuple[tuple[float, float], float, tuple[int, int]] | None:
        """(centro da cabeça, raio, alto da cabeça) em px do quadro atual, pela âncora; None sem âncora."""
        c = self.camada_acessorio if self._ancora_json is not None else None
        an = None if c is None else c.ancoras.do_indice(self.player.indice)
        if an is None:
            return None
        (hx, hy), (nx, ny) = an.cabeca, an.pescoco
        raio = max(8.0, 0.5 * ((hx - nx) ** 2 + (hy - ny) ** 2) ** 0.5)
        return ((hx + nx) / 2, (hy + ny) / 2), raio, (hx, hy)

    def _peca_magica(self, im: QImage, x: int, y: int, mono: float) -> tuple[QImage, int, int] | None:
        """A peça como a magia mostra no instante: pontilhada, com o contorno (1 px a mais em volta)."""
        m = self._magia
        if m is None:
            return im, x, y
        if m.clarao(mono):   # (M2) o tcham: a peça pisca branca
            r = self._pontilhado.get(("branco", im.cacheKey()))
            if r is None:
                r = self._pontilhado[("branco", im.cacheKey())] = magia.branco(im)
            return r, x, y
        nivel, cont = m.nivel(mono), m.contorno(mono)
        if nivel >= magia.NIVEIS and cont is None:
            return im, x, y
        if nivel <= 0 and cont is None:
            return None
        chave = (im.cacheKey(), nivel, None if cont is None else cont.rgb(), x % magia.LADO, y % magia.LADO)
        c = self._pontilhado
        r = c.get(chave)
        if r is None:
            r = c[chave] = magia.pontilhar(im, nivel, cont, (x, y))
            if len(c) > 96:
                c.popitem(last=False)
        d = 0 if cont is None else 1
        return r, x - d, y - d

    def _recolor(self, chave, img: QImage) -> QImage:
        fn = self._visual
        if fn is None:
            return img
        c = self._visual_cache
        r = c.get(chave)
        if r is None:
            r = c[chave] = fn(img)
            if len(c) > CACHE_QUADROS:
                c.popitem(last=False)
        else:
            c.move_to_end(chave)
        return r

    @property
    def camada_acessorio(self) -> CamadaAcessorio | None:
        """A camada (montada na primeira vez que há acessório), ou ``None`` (sem âncora/desligada)."""
        if self._camada_acc is False:
            an = None if self._ancora_json is None else _ancoras(self._ancora_json, *self._json_temas)
            self._camada_acc = None if an is None else CamadaAcessorio(an, self._desenhos or Desenhos())
        return self._camada_acc

    def tem_arte(self, id_: str) -> bool:
        """Para o ``Seletor(tem_arte=...)`` da I1 (D12)."""
        c = self.camada_acessorio
        return c is not None and c.desenhos.tem_arte(id_)

    def pecas_visiveis(self) -> list[tuple[QImage, int, int, str]]:
        """As peças do acessório no quadro atual: (imagem, x, y no canvas do quadro, z)."""
        if not self._acessorio or self._ancora_json is None:
            return []
        c = self.camada_acessorio
        if c is None:
            return []
        q = None if self._queda is None else self._queda[1].valor(self._vivo_mono)
        return c.pecas(self.player.indice, self._acessorio, q,
                       None if self._pontas is None else self._pontas[2].valor(self._vivo_mono))

    def _pecas_dispositivo(self, dst: QRect, k: int, mono: float | None = None
                           ) -> list[tuple[QImage, QRect, str]]:
        """As peças no dispositivo; com ``mono`` e magia em curso, como a magia as mostra (pontilhado)."""
        out = []
        ev = self._vivo_estado(mono)
        for im, x, y, z in self.pecas_visiveis():
            if mono is not None and self._magia is not None:
                r = self._peca_magica(im, x, y, mono)
                if r is None:
                    continue
                im, x, y = r
            elif ev is not None:   # (W2) o medalhão tremendo e brilhando
                im, x = self._peca_viva(im, ev[1]), x + ev[0]
            out.append((im, QRect(dst.x() + x * k, dst.y() + y * k, im.width() * k, im.height() * k), z))
        return out

    def _pintar_magia(self, p: QPainter, dst: QRect, k: int, mono: float) -> None:
        """(M1) Estrela, faíscas e o brilho do fecho por cima de tudo, em blocos k×k."""
        m = self._magia
        cc = self._magia_centro() if m is not None else None
        if cc is None:
            return
        centro, raio, (hx, hy) = cc

        def px(x, y, tam, cor):
            p.fillRect(QRect(dst.x() + x * k, dst.y() + y * k, tam * k, tam * k), cor)

        for x, y, tam, cor in m.particulas(mono, centro, raio):
            px(x, y, tam, cor)
        e = m.estrela(mono)
        if e is not None:
            braco, x_, cor = e
            for dx, dy in magia.estrela_px(braco, x_):
                px(hx + dx, hy - 2 + dy, 1, cor)
        for x, y, cor in m.estouro(mono, (hx, hy - 2)):   # (M2) o tcham
            px(x, y, 1, cor)
        pisc = m.piscadas(mono, self._itens_novos())
        for x, y, braco, cor in pisc:
            for dx, dy in magia.estrela_px(braco, False):
                px(x + dx, y + dy, 1, cor)

    def _itens_novos(self) -> list[tuple[int, int]]:
        """(M2) Onde pisca a estrelinha do tcham: o alto de cada peça da frente e os pontos do visual (o
        botão da Pokébola: ``fn.pontos(quadro)``), em px do quadro; cache por magia e quadro."""
        i = self.player.indice
        chave = (id(self._magia), i)
        r = self._itens.get(chave)
        if r is not None:
            return r
        if len(self._itens) > 64:
            self._itens.clear()
        r = []
        for im, x, y, z in self.pecas_visiveis():
            if z == "atras":
                continue
            al = magia._np(im)[..., 3] > 0
            ys, xs = np.nonzero(al)
            if len(ys):
                topo = ys.min()
                linha = xs[ys == topo]
                r.append((x + int(linha[len(linha) // 2]), y + int(topo) - 1))
        if isinstance(self._magia, glitch.MagiaGlitch) and self._visual is not None:
            r += glitch.itens(self._recolor(i, self.quadros.imagem(i)))
        pontos = getattr(self._magia_com, "pontos", None)
        if pontos is not None:
            try:
                r += [(int(px_), int(py_)) for px_, py_ in pontos(self.quadros.imagem(i))]
            except Exception:   # noqa: BLE001 — o tcham não derruba a pintura
                log.debug("pontos do visual falharam", exc_info=True)
        self._itens[chave] = r
        return r

    # ---------------------------------------------------------------- palco.Ator

    def tick(self, mono: float) -> tuple[bool, float]:
        """``aplicar(diretor.tick(mono))`` e anda o player; (o desenho mudou, próximo prazo em s)."""
        ms = mono * 1000.0
        self._agora_ms = self._cabelo_ms = ms
        try:
            self.cama.passo(mono)   # antes do diretor: a geometria já com o ponto do ninho
            if self.diretor is not None:
                self.aplicar(self._pedidos(mono))
            p = self.player
            p.avancar(ms)
            self._voo_tick(mono)
            if p.segurando and self._boca is not None:  # acabou de entrar na pose: a boca já sai certa
                p.pose(self._boca)
            self._assento_tick()
            self._pose_tick(ms)
        finally:
            self._agora_ms = None
        self._magia_tick(mono)
        self._vivo_tick(mono)
        self._queda_tick(mono)
        self._pontas_tick(mono)
        self._pulso_tick(mono)
        self._teleporte_tick(mono)
        self._sv_tick(ms)
        visto = self._desenho()
        mudou = visto != self._visto
        self._visto = visto
        r = self._rect_sujo()
        self._rects = [r] if self._rect_antes is None or self._rect_antes == r else [self._rect_antes, r]
        self._rect_antes = r
        prazo = mono + (magia.QUADROS_S if self._magia is not None else TICK_MAX_S)
        v = self._vibra()
        if v is not None and self._magia is None:
            prazo = min(prazo, v.prazo(mono))
        if self._pulso is not None and self._magia is None:
            prazo = min(prazo, self._pulso.prazo(mono))
        if self._teleporte is not None:
            prazo = min(prazo, self._teleporte[0].prazo(mono))
        if self.voo is not None:
            prazo = min(prazo, mono + QUADRO_S)
        if self._queda is not None:
            prazo = min(prazo, self._queda[1].prazo(mono))
        if self._pontas is not None:
            prazo = min(prazo, self._pontas[2].prazo(mono))
        if self._pose is not None:
            prazo = min(prazo, self._pose.prazo_ms(ms) / 1000.0)
        if self._sv is not None:
            prazo = min(prazo, mono + SV_TICK_S)
        prazo = min(prazo, self.cama.prazo(mono))
        if self._pose is None and self._teleporte is None:
            prazo = min(prazo, self._cabelo_passo()[1] / 1000.0)
        return mudou, min(self.player.proximo_ms() / 1000.0, prazo)

    def _pedidos(self, mono: float) -> list:
        d = self.diretor
        if getattr(d, "rotinas", None):
            d.corpo = self
            return d.tick(mono, ocupado=self.ocupado, cabeca=self.cabeca, lugar=self.lugar,
                          alcanca=self.alcanca(), loop=self.player.loop_final)
        return d.tick(mono, ocupado=self.ocupado, cabeca=self.cabeca)

    def boca_visivel(self) -> tuple[QImage, int, int] | None:
        """A boca da camada no quadro atual (imagem, x, y no canvas), ou ``None``."""
        if self.camada_boca is None:
            return None
        return self.camada_boca.boca(self.player.indice, self._boca)

    def _desenho(self) -> tuple:
        """O que está na tela: o quadro, a boca por cima e o lugar (o ``tick`` compara para repintar)."""
        b = self.boca_visivel()
        acc = tuple((im.cacheKey(), x, y, z) for im, x, y, z in self.pecas_visiveis())
        p = None if self._magia is not None else self._pulso
        pulso = None if p is None else p.estado(self._vivo_mono)
        return (self.player.indice, None if b is None else (b[0].cacheKey(), b[1], b[2]),
                round(self._x * self._escala), (self._piso, self.cama.altura.px,
                                                self.voo and round(self.voo.y * self._escala)),
                self._escada is not None, acc, id(self._visual),
                None if self._magia is None else (id(self._magia), self._magia.quadro(self._magia_mono)),
                self._vivo_estado(self._vivo_mono), pulso,
                0 if self._queda is None else self._queda[1].tcham(self._vivo_mono),
                None if self._teleporte is None else self._teleporte[0].quadro_n(self._vivo_mono),
                None if self._pose is None else self._pose.desenho(self._pose._t), self._sv_desenho(),
                self._cabelo_passo()[0])

    def _rect_base(self) -> QRectF:
        s, o = self._escala, self._origem
        return pontos.rect_base(self.rect_dispositivo(s, o), s, o)

    def _rect_sujo(self) -> QRectF:
        """O quadro e as peças do acessório (que podem passar da caixa do quadro), na base 1920."""
        s, o = self._escala, self._origem
        tr = self._teleporte_rect(self._vivo_mono)
        if tr is not None:
            return pontos.rect_base(tr, s, o)
        d = self.rect_dispositivo(s, o)
        r = d
        k = self.escala_inteira(s)
        if self._pose is not None:   # (netrunner) o quadro da pose em volta dos pés (o neon cabe nele)
            x, y, w, h = self._pose.caixa(self._pose.em.quadro(self._pose._t))
            px, py = pontos.disp(self._x, self.geo.pisos[self._piso], s, o)
            return pontos.rect_base(d.united(QRect(px + x * k, py + y * k, w * k, h * k)), s, o)
        for _im, pr, _z in self._pecas_dispositivo(d, k):
            f = 3 * k if self._magia is not None else k   # o contorno passa 1 px; a estrelinha do tcham, 3
            r = r.united(pr.adjusted(-f, -f, f, f))
        if self._queda_ativa(self._vivo_mono):   # o chapéu descendo: a união do caminho (e da estrelinha)
            for q in (-0.1, 0.0, 1.0):
                for im, x, y, _z in self.camada_acessorio.pecas(self.player.indice, self._acessorio, q):
                    r = r.united(QRect(d.x() + (x - 3) * k, d.y() + (y - 3) * k, (im.width() + 6) * k,
                                       (im.height() + 6) * k))
        cc = self._magia_centro() if self._magia is not None else None
        if cc is not None:   # (M1) faíscas e estrela: a caixa da magia em volta da cabeça
            x0, y0, x1, y1 = self._magia.caixa(cc[0], cc[1])
            y0 = min(y0, cc[2][1] - 8)
            r = r.united(QRect(d.x() + x0 * k, d.y() + y0 * k, (x1 - x0 + 1) * k, (y1 - y0 + 1) * k))
        if self._glitch_ativo(self._vivo_mono):   # (A3) as lascas e as fatias passam do quadro
            r = r.united(self._rect_glitch(d, k))
        if self._sv is not None:   # (Sandevistan) as cópias pelo caminho
            r = r.united(self._sv_caixa(s, o, k))
        return pontos.rect_base(r, s, o)

    def rects(self) -> list[QRectF]:
        return list(self._rects) if self._rects else [self._rect_sujo()]

    def paint(self, p: QPainter, mono: float) -> None:
        t = p.worldTransform()
        s = t.m11() or 1.0
        self._escala, self._origem = s, (t.dx(), t.dy())
        if self._teleporte is not None and self._pintar_teleporte(p, mono):
            self.pinturas += 1
            return
        if self._pose is not None:
            self._pintar_pose(p, mono)
            self.pinturas += 1
            return
        dst = self.rect_dispositivo(s, self._origem)
        corpo_g = self._corpo_glitch(mono)
        img = self.imagem_atual(mono) if corpo_g is None else corpo_g
        if corpo_g is None and self._magia is None:
            img = self._dentro_do_chapeu(img)
        p.save()
        p.resetTransform()  # o recorte (palco menos os cards) continua valendo
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        k = dst.width() // max(1, self.folha.quadros[self.player.indice].w)
        trilha = self._sv_pintar(p, mono * 1000.0, s, k)   # (Sandevistan) as cópias, atrás de tudo dela
        pecas = self._pecas_dispositivo(dst, k, mono)
        for im, r, z in pecas:  # (C1) o que fica atrás do corpo: a aba do chapéu de costas, o cachecol
            if z == "atras":
                p.drawImage(r, im)
        area = dst if corpo_g is None else self._rect_glitch(dst, k)
        if k == 1:
            p.drawImage(area.topLeft(), img)
        else:
            p.drawImage(area, img)
        b = self.boca_visivel() if corpo_g is None else None   # no glitch a boca já vai no corpo
        if b is not None:  # a boca da fala por cima, na mesma escala inteira
            bi, bx, by = b
            bi = self._recolor(("boca", bi.cacheKey()), bi)
            p.drawImage(QRect(dst.x() + bx * k, dst.y() + by * k, bi.width() * k, bi.height() * k), bi)
        for im, r, z in pecas:  # (C1) e o que fica na frente (o chapéu sobre o cabelo, o medalhão)
            if z != "atras":
                p.drawImage(r, im)
        for x, y in self._queda_brilho(self._vivo_mono):   # o tcham do chapéu que assentou
            p.fillRect(QRect(dst.x() + x * k, dst.y() + y * k, k, k), QColor(vivo.BRILHO_QUEDA))
        self._sv_pintar_clarao(p, dst, mono * 1000.0)
        if self._magia is not None:   # (M1) a magia por cima do corpo e das peças
            self._pintar_magia(p, dst, k, mono)
        # o que fica na frente do piso dela (no santuário, o guarda-corpo de cima), só sobre o quadro dela
        if not trilha.isEmpty():
            area = area.united(trilha)
        pontos.pintar_frente(p, self.geo, self.piso_frente, area, s, self._origem)
        p.restore()
        self.pinturas += 1


    def _pintar_pose(self, p: QPainter, mono: float) -> None:
        """(netrunner) A pose do tema no lugar do corpo: o neon, ela, o ``por_cima`` e a ``ela_cima``; na
        ponte, o pontilhado do quadro dela de pé para a pose. A frente do piso por cima, como no corpo."""
        s, o = self._escala, self._origem
        k = self.escala_inteira(s)
        px, py = pontos.disp(self._x, self.geo.pisos[self._piso], s, o)
        q = self.folha.quadros[self.player.indice]
        ref = q.ref if isinstance(q, QuadroM) else (round(self._ancora_x), self._pe_y)
        p.save()
        p.resetTransform()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        area = self._pose.pintar(p, mono * 1000.0, px, py, k, self._visual, id(self._visual),
                                 (self.imagem_atual(), ref))
        if not area.isEmpty():
            pontos.pintar_frente(p, self.geo, self.piso_frente, area, s, self._origem)
        p.restore()

    # ---------------------------------------------------------------- a pose do tema (netrunner)

    def _pose_de(self, rotina: str) -> pose_tema.PoseTema | None:
        for p in self.poses_cenario() or ():
            if p.rotina == rotina:
                return p
        return None

    def _pose_vale(self, p: pose_tema.PoseTema) -> bool:
        """Itens de um jogo só com ele ativo: a pose que pede a roupa de um jogo só com ela vestida."""
        return not p.roupa or (self._acessorio == p.roupa and self._visual is not None)

    def poses(self) -> dict[str, bool]:
        """(o diretor) Rotina → a pose do cenário para ela vale agora? Uma pose que não vale tira a rotina do
        sorteio (o lugar dela é da pose). O carinho sem a gata por perto também sai."""
        out = {p.rotina: self._pose_vale(p) for p in self.poses_cenario() or ()}
        if self.geo.rotinas.get("parapeito") == carinho.PONTO and not self._gata_vem():
            out["parapeito"] = False
        return out

    def _gata_vem(self) -> bool:
        """Há gata no quarto, e ela está no lugar do carinho ou vai até lá."""
        return any(e.vem_ao_carinho() for e in self._elementos or () if isinstance(e, pontos.Gata))

    def pose_pedir(self, rotina: str) -> bool:
        """Começa a pose da ``rotina`` (o passo ``("pose", rotina)``): só de pé no idle, parada no ponto da
        rotina, com a roupa que ela pede. ``False`` se não dá."""
        p = self._pose_de(rotina)
        if (p is None or not self._pose_vale(p) or self._pose is not None or self.ocupado
                or self.player.loop_final != "idle" or self.lugar is None
                or self.lugar != self.geo.rotinas.get(rotina)):
            return False
        f = self._folhas_pose.get(p)
        if f is None:
            try:
                f = pose_tema.FolhasPose(p)
            except (OSError, ValueError, KeyError, TypeError) as e:
                log.warning("pose %s desligada: %s", p.nome, e)
                return False
            self._folhas_pose[p] = f
            while len(self._folhas_pose) > 2:
                self._folhas_pose.popitem(last=False)
        t = self._agora_ms if self._agora_ms is not None else self.relogio() * 1000.0
        self._pose = pose_tema.Atuacao(p, f, t)
        return True

    @property
    def pose_ativa(self) -> bool:
        return self._pose is not None

    def pose_encerrar(self) -> None:
        """Ela sai da pose já (pela saída dela: desplugar, levantar), sem corte seco."""
        if self._pose is not None:
            self._pose.encerrar(self._agora_ms if self._agora_ms is not None else self.relogio() * 1000.0)

    def _pose_tick(self, ms: float) -> None:
        a = self._pose
        if a is None:
            return
        if not self._pose_vale(a.pose) or a.pose not in (self.poses_cenario() or ()):
            a.encerrar(ms)   # tirou a roupa ou o cenário mudou: ela levanta
        a.tick(ms)
        if a.acabou:
            self._pose = None

    def _pintar_teleporte(self, p: QPainter, mono: float) -> bool:
        tp, ponto, s, _o, geo_a, piso_a = self._teleporte
        if s != self._escala:
            return False
        o = self._origem   # o parallax desloca a areia junto com o quarto
        k = self.escala_inteira(s)
        qd = tp.quadro(mono)
        img = qd.imagem
        if img.isNull():
            return True
        ox, oy = round(o[0]), round(o[1])
        dst = QRect(ox + qd.x * k, oy + qd.y * k, img.width() * k, img.height() * k)
        p.save()
        p.resetTransform()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.drawImage(dst, img)
        # o guarda-corpo do piso por cima dela lá e cá; a areia no ar passa na frente
        lados = ((geo_a, piso_a), (self.geo, self.geo.pontos[ponto][1]))
        for (x, y, w, h), (geo, piso) in zip(tp.caixas(), lados, strict=True):
            r = QRect(ox + (tp.x + x) * k, oy + (tp.y + y) * k, w * k, h * k).intersected(dst)
            if not r.isEmpty():
                pontos.pintar_frente(p, geo, piso, r, s, self._origem)
        if getattr(tp, "por_tema", False):   # as cartas passam na frente até do guarda-corpo
            p.drawImage(dst, tp.cartas(mono))
        p.restore()
        return True


def criar(json_path: str | Path = FOLHA_JSON, **kw) -> CondessaAtor | None:
    """O ator, ou ``None`` se a folha não estiver lá (instalação incompleta: o palco fica sem ela)."""
    try:
        return CondessaAtor(json_path, **kw)
    except (OSError, ValueError, KeyError) as e:
        log.warning("Condessa do palco desligada: folha %s ilegível (%s)", json_path, e)
        return None


__all__ = ["ALTURA_MOCK", "ANCORA_JSON", "B_PES", "BOCAS_JSON", "CABECA_JSON", "CamadaBoca", "CondessaAtor",
           "FOLHA_JSON",
           "Pedido", "Quadros", "TEMAS", "criar"]
