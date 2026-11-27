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
  (expressões, sono, pulinho) fica sem boca. **Fallback** (sem esses arquivos): a tag ``bocas`` como
  pose segurada no quadro 7 (o corpo para de respirar enquanto fala).

Pressa: ``tocar`` de qualquer tag fora de ``SEM_PRESSA`` e as saídas do sono e do andar vão com pressa
(``sprites.Player.pedir(..., pressa=True)``): o loop corre até o quadro 7 pelo lado mais curto (≤ ~360
ms no idle) e um gesto em curso é cortado só num quadro idêntico, pixel a pixel, ao idle (o fim das
expressões). Um pedido com pressa descarta o que estava na fila e ainda não começou.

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

**Várias folhas** (2026-11-11): além da oficial, os temas de ``images/condessa/<tema>/`` (``TEMAS``:
fogueira, costas2, terreno, comer, expr2; ``hud/tools/condessa_temas.py``) entram na mesma folha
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
ponto ao fim do ``parar``. Enquanto anda, ``ocupado`` e os pedidos de loop/tocar esperam (a caminhada
não é cortada no meio). O ``pc`` fica no deck de cima: ela passa por trás dos cards (``BASTIDOR``).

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
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QRect, QRectF
from PySide6.QtGui import QImage, QPainter

from . import condessa_pontos as pontos
from . import palco
from .diretor import Diretor
from .folhas import Montador, QuadroM, Quadros, espelhar, ponte
from .geometria import Geometria, TrocaBastidor
from .sprites import LOOPS, REGRAS, Folha, Player, Regra, equivalencias

log = logging.getLogger(__name__)

FOLHA_DIR = palco.IMAGES / "condessa"
FOLHA_JSON = FOLHA_DIR / "condessa-sheet.json"
BOCAS_JSON = FOLHA_DIR / "condessa-bocas.json"
CABECA_JSON = FOLHA_DIR / "condessa-cabeca.json"
TEMAS = ("fogueira", "costas2", "terreno", "comer", "expr2")

# coordenadas do mockup 1672×941 (docs/design/nova-ui/PIXEL.md): centro dos pés e linha do piso
# (o pé do espaço dela, ``palco.B_ATOR``) e a altura dela no mockup (cabeça 363 → pés 553)
B_PES = pontos.B_PES
ALTURA_MOCK = 190.0
QUADRO_ANCORA = ("idle", 7)  # a pose parada: dela saem a altura e o centro dos pés
CACHE_QUADROS = 48  # quadros decodificados em memória (~160 KB cada)
_FMT = QImage.Format.Format_ARGB32_Premultiplied

#: andar: px do sprite por quadro do ``andar`` (o pé de apoio quase não escorrega; medido nas botas)
PASSO_ANDAR = 14
#: quanto cada quadro do começar/andar/parar anda (fração de um quadro do andar)
PESOS = {"comecar": [0, 0, 0, 0.25, 0.5, 0.75, 1.0], "andar": [1.0] * 8,
         "parar": [1.0, 0.75, 0.5, 0.25, 0, 0, 0, 0, 0]}
PONTE_PASSOS, PONTE_MS = 3, 80  # dissolve entre poses sem quadro em comum (terreno, comer)
#: as rotinas que só entram por um dissolve (parapeito, pétala, onigiri, chá: as poses de entrada do
#: terreno e do comer não têm quadro em comum com a folha oficial, e a escala da arte difere um pouco)
#: ficam de fora do sorteio até haver quadros de ponte desenhados; ``MAGI_CONDESSA_PONTES=1`` liga
PONTES_DISSOLVE = os.environ.get("MAGI_CONDESSA_PONTES") == "1"
ROTINAS_COM_DISSOLVE = frozenset({"parapeito", "petala", "onigiri", "cha"})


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
    canvas do quadro) para o quadro ``i`` da folha e o nível ``n``, ou ``None`` (sem boca nesse quadro)."""

    def __init__(self, bocas_json: Path, cabeca_json: Path, n_quadros: int) -> None:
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

    def cabeca(self, i: int) -> str | None:
        return self.quadros[i][0] if 0 <= i < len(self.quadros) else None

    def boca(self, i: int, n: int | None) -> tuple[QImage, int, int] | None:
        if not n or not 0 <= i < len(self.quadros):
            return None
        cab, dy = self.quadros[i]
        lista = self.bocas.get(cab) if cab else None
        if not lista or not 0 < n < len(lista) or lista[n] is None:
            return None
        im, x, y = lista[n]
        return im, x, y + dy


@lru_cache(maxsize=2)
def _camada_boca(bocas_json: str, cabeca_json: str, n_quadros: int) -> CamadaBoca | None:
    try:
        return CamadaBoca(Path(bocas_json), Path(cabeca_json), n_quadros)
    except (OSError, ValueError, KeyError, TypeError) as e:
        log.warning("camada da boca indisponível (%s): a fala usa a tag bocas", e)
        return None


# ---------------------------------------------------------------- montagem das folhas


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
        c, a, pa = T("comecar"), T("andar"), T("parar")
        # a folha só anda para a esquerda: para a direita, o espelho. A troca (presilha, brinco e mechas
        # mudam de lado) acontece de olhos fechados, de frente: no começar, depois do quadro 1 (fechado,
        # de frente) entra o espelho dele; no parar, o espelho do 7 (fechado, de frente) volta ao 7 normal
        m.add_tag("comecar~", c[:2] + [espelhar(q) for q in c[1:]])
        m.add_tag("andar~", [espelhar(q) for q in a])
        m.add_tag("parar~", [espelhar(q) for q in pa[:8]] + pa[7:])
        R("comecar~", {"idle": "andar~"}, 7, 0)
        R("parar~", {"andar~": "idle"}, 0, 7)
        loops.add("andar~")
        pesos["comecar~"] = pesos["comecar"][:2] + pesos["comecar"][1:]
        pesos["andar~"] = pesos["andar"]
        pesos["parar~"] = pesos["parar"][:8] + pesos["parar"][7:]
    vir7 = T("idle-virada")[7] if tem("idle-virada") else None
    if tem("fogueira:sentar") and vir7 is not None:
        S, DS, DD = "fogueira:sentada", "fogueira:dormindo-sentada", "fogueira:dormindo-deitada"
        loops |= {S, DS, DD}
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
    if tem("comer:comer-onigiri") and vir7 is not None:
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
    for nome in [n for n in m.tags if n.startswith("expr2:")]:
        R(nome, {"idle": "idle"}, 7, 7)
    return regras, loops, pesos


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
        out[nome] = Regra(de=dict(r.de), quadro_entrada=r.quadro_entrada, quadro_saida=s)
    return out


class Montagem:
    """Tudo o que sai das folhas (lido uma vez por processo)."""

    def __init__(self, json_path: str, temas: tuple[str, ...]) -> None:
        oficial = Folha.carregar(json_path)
        img = QImage(str(oficial.imagem))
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
        self.folha = m.folha()
        self.quadros = Quadros(self.folha, cache=CACHE_QUADROS)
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
                 temas: tuple[str, ...] = TEMAS, geo: Geometria | None = None) -> None:
        self.geo: Geometria = geo or pontos.GEO
        mt = _carregar(str(json_path), tuple(temas))
        self.montagem = mt
        self.folha, self.quadros = mt.folha, mt.quadros
        self.extras = mt.extras
        self.loops = mt.loops
        # a boca da fala como camada; ``bocas_json=None`` (ou arquivos ausentes) = fallback na tag bocas
        self.camada_boca = (None if bocas_json is None else
                            _camada_boca(str(bocas_json), str(cabeca_json), mt.n_oficial))
        self._ancora_x, self._pe_y, self._topo, self._altura = mt.ancora
        self.relogio = relogio
        self.player = Player(self.folha, regras=dict(mt.regras), equivalentes=dict(mt.equivalentes),
                             aviso=self._aviso)
        self._agora_ms: float | None = None  # instante do tick em curso (``aplicar`` usa)
        self._boca: int | None = None  # abertura pedida durante a fala
        # posição: x dos pés na base 1920 e o piso (``geo.pisos``)
        self._x, self._piso = self.geo.pontos[self.geo.casa]
        self._plano: list | None = None  # pernas da caminhada em curso
        self._passo: dict | None = None  # a perna em curso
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
        if "comer:onigiri" in t:
            out.add("onigiri")
        if "comer:cha" in t:
            out.add("cha")
        if any(n.startswith("expr2:") for n in t):
            out.add("expr2")
        if not PONTES_DISSOLVE:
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

    @property
    def fogo_aceso(self) -> bool:
        return bool(getattr(self.diretor, "fogo_aceso", False))

    # ---------------------------------------------------------------- contrato com o diretor

    @property
    def ocupado(self) -> bool:
        """Tocando (ou com algo na fila) uma one-shot/transição, ou andando. A pose da fala não conta."""
        p = self.player
        c = p._clipe
        return self._plano is not None or bool(p.fila) or (c is not None and not c.loop and not c.parado)

    @property
    def cabeca(self) -> str:
        """``"virada"`` quando o loop de base é (ou vai ser, depois da transição) o idle-virada."""
        return "virada" if self.player.loop_atual == "idle-virada" else "frente"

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
        if isinstance(t, TrocaBastidor):
            return self._bastidor_escondido() if t.coberta else True
        return False  # a escada é a C4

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
        if self._plano is not None:
            return  # andando: a caminhada termina antes (o diretor espera o ``ocupado``)
        if tag in self.loops:
            self._loop(tag)
            return
        if tag == "bocas" or tag not in self.player.regras:
            log.debug("tag sem regra (ignorada): %s", tag)
            return
        if pressa is None:
            pressa = tag not in SEM_PRESSA
        if pressa:
            self.player.limpar_fila()  # o que não começou cede a vez
        self._encadear(tag, bool(pressa))

    def _loop(self, alvo: str) -> None:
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
        if ponto not in self.geo.pontos or self._plano is not None:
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
        self._plano = pernas
        if not self._nova_perna():
            self._plano = None
        return True

    def _disp_x(self, x: float) -> int:
        return round(x * self._escala + self._origem[0])

    def _nova_perna(self) -> bool:
        """Começa a perna seguinte do plano; ``False`` se não há (o plano acabou)."""
        while self._plano:
            alvo, _ = self._plano[0]
            d = self._disp_x(alvo) - self._disp_x(self._x)
            if d == 0:
                self._fim_perna()
                continue
            esq = d < 0
            comecar, andar, parar = ("comecar", "andar", "parar") if esq else ("comecar~", "andar~", "parar~")
            k = self.escala_inteira(self._escala)
            wc, wp = sum(self.montagem.pesos[comecar]), sum(self.montagem.pesos[parar])
            n = max(1, round((abs(d) / (PASSO_ANDAR * k) - wc - wp) / len(self.montagem.pesos[andar])))
            total = wc + wp + n * sum(self.montagem.pesos[andar])
            self._passo = {"x0": self._x, "d": d, "w": total, "c": 0.0, "n": n, "andar": 0,
                           "tags": (comecar, andar, parar), "parar_pedido": False, "saiu": False}
            if not self.player.pedir(comecar):
                self._passo = None
                self._plano = None
                return False
            return True
        self._plano = None
        return False

    def _fim_perna(self) -> None:
        alvo, troca = self._plano.pop(0)
        self._x = alvo
        if troca is not None:
            self._x, self._piso = troca
        self._passo = None

    def _aviso(self, tag: str, pos: int) -> None:
        """Quadro novo do player: anda a posição no ritmo do andar e encerra a perna no fim do parar."""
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
            off = round(ps["d"] * min(1.0, ps["c"] / ps["w"]))
            self._x = ps["x0"] + off / self._escala
            if tag == andar:
                ps["andar"] += 1
                # pede o parar já dentro da última volta (no 2º quadro dela): ele entra no quadro 0
                # seguinte, depois de exatamente n voltas (pedido no quadro 0, entraria nele mesmo)
                if not ps["parar_pedido"] and ps["andar"] >= len(pesos) * (ps["n"] - 1) + 2:
                    ps["parar_pedido"] = self.player.pedir(parar)
        elif ps["saiu"] and tag == "idle":
            self._fim_perna()
            self._nova_perna()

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
        px, py = pontos.disp(self._x, self.geo.pisos[self._piso], s, origem)
        return QRect(px - ref[0] * k, py - ref[1] * k, q.w * k, q.h * k)

    def imagem_atual(self) -> QImage:
        return self.quadros.imagem(self.player.indice)

    # ---------------------------------------------------------------- palco.Ator

    def tick(self, mono: float) -> tuple[bool, float]:
        """``aplicar(diretor.tick(mono))`` e anda o player; (o desenho mudou, próximo prazo em s)."""
        ms = mono * 1000.0
        self._agora_ms = ms
        try:
            if self.diretor is not None:
                self.aplicar(self._pedidos(mono))
            p = self.player
            p.avancar(ms)
            if p.segurando and self._boca is not None:  # acabou de entrar na pose: a boca já sai certa
                p.pose(self._boca)
        finally:
            self._agora_ms = None
        visto = self._desenho()
        mudou = visto != self._visto
        self._visto = visto
        r = self._rect_base()
        self._rects = [r] if self._rect_antes is None or self._rect_antes == r else [self._rect_antes, r]
        self._rect_antes = r
        return mudou, min(self.player.proximo_ms() / 1000.0, mono + TICK_MAX_S)

    def _pedidos(self, mono: float) -> list:
        d = self.diretor
        if getattr(d, "rotinas", None):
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
        return (self.player.indice, None if b is None else (b[0].cacheKey(), b[1], b[2]),
                round(self._x * self._escala), self._piso)

    def _rect_base(self) -> QRectF:
        s, o = self._escala, self._origem
        return pontos.rect_base(self.rect_dispositivo(s, o), s, o)

    def rects(self) -> list[QRectF]:
        return list(self._rects) if self._rects else [self._rect_base()]

    def paint(self, p: QPainter, mono: float) -> None:
        t = p.worldTransform()
        s = t.m11() or 1.0
        self._escala, self._origem = s, (t.dx(), t.dy())
        dst = self.rect_dispositivo(s, self._origem)
        img = self.quadros.imagem(self.player.indice)
        p.save()
        p.resetTransform()  # o recorte (palco menos os cards) continua valendo
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        k = dst.width() // max(1, img.width())
        if k == 1:
            p.drawImage(dst.topLeft(), img)
        else:
            p.drawImage(dst, img)
        b = self.boca_visivel()
        if b is not None:  # a boca da fala por cima, na mesma escala inteira
            bi, bx, by = b
            p.drawImage(QRect(dst.x() + bx * k, dst.y() + by * k, bi.width() * k, bi.height() * k), bi)
        # o que fica na frente do piso dela (no santuário, o guarda-corpo de cima), só sobre o quadro dela
        pontos.pintar_frente(p, self.geo, self._piso, dst, s, self._origem)
        p.restore()
        self.pinturas += 1


def criar(json_path: str | Path = FOLHA_JSON, **kw) -> CondessaAtor | None:
    """O ator, ou ``None`` se a folha não estiver lá (instalação incompleta: o palco fica sem ela)."""
    try:
        return CondessaAtor(json_path, **kw)
    except (OSError, ValueError, KeyError) as e:
        log.warning("Condessa do palco desligada: folha %s ilegível (%s)", json_path, e)
        return None


__all__ = ["ALTURA_MOCK", "B_PES", "BOCAS_JSON", "CABECA_JSON", "CamadaBoca", "CondessaAtor", "FOLHA_JSON",
           "Pedido", "Quadros", "TEMAS", "criar"]
