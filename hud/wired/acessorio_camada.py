"""A camada de acessório no ator da Condessa (C1 de specs/condessa-acessorios; design §4.1–4.3).

- ``Ancoras``: a ``condessa-ancora.json`` (K1) traduzida para os quadros da folha **montada** do ator
  (oficial + temas + tags sintéticas): cada ``QuadroM`` é achado pela folha de origem e pelo recorte;
  os espelhados herdam a âncora espelhada (``x → w − x``), os misturados (dissolve) a do quadro mais
  forte, deslocada para o canvas da mistura; ``null`` (vista vazia) = sem acessório neste quadro.
  **Escala:** a arte de cada vista é desenhada sobre o molde de referência da vista (``REF_VISTA``); um
  quadro casado com outro molde da mesma vista (o ``frente-comer``/``frente-mastigar`` do onigiri, com a
  cabeça ~1,2× maior) leva ``escala`` = √(área da caixa do molde ÷ área da caixa da referência),
  arredondada a 0,05 (abaixo de 5 % fica 1). Um campo ``escala`` no quadro do json vence a conta.
- ``Desenhos``: a arte de cada acessório, numa pasta ``<id>/`` com ``acessorio.json`` e um png por vista,
  procurada em ``$MAGI_ACESSORIOS_DIR`` (padrão ``~/.local/share/magi/acessorios``, fora do repo, como o
  Pikachu) e depois em ``hud/images/acessorios`` (os gêneros, no repo). Sem a pasta ou sem peça: nada
  (D12; quem cai para o próximo nível é o ``acessorio_regra.Seletor``, com ``tem_arte`` daqui).
- ``CamadaAcessorio.pecas(i, id)``: as peças do acessório no quadro ``i`` (imagem já espelhada e
  escalada, x, y no canvas do quadro, ``z``), que o ator pinta antes (``atras``) ou depois (``frente``)
  do corpo, na mesma escala inteira k.
- ``Frente`` (braços na frente): a ``condessa-frente.{png,json}`` ao lado da âncora
  (``hud/tools/condessa_frente.py``) diz, por quadro da folha, o que passa na frente do peito (mão no queixo,
  braços cruzados, onigiri, caneca). As peças do ponto ``pescoco`` com ``z: frente`` saem já furadas por ela
  (em px do quadro, então vale na magia, no glitch e em qualquer visual recolorido); sem máscara no quadro,
  ou sem tocar na peça, a imagem é a mesma de antes. O brinco de papel (``ofuda``) fica na frente das peças do
  pescoço; os punhos erguidos (``maos``) na frente das da cabeça; os ``simbolos`` (pontinhos, "z") na frente de
  todas.
- **Corte do braço** (``cortar``): em volta do braço a peça ganha contorno escuro de 1 px e 1 px de sombra (o desenho
  do braço não muda). O pedaço que o braço separou do resto, o fiapo e a sobra pequena somem. As ``pontas`` do
  cachecol (polígonos na vista) somem **inteiras** quando o braço cobre ``PONTA_MAX`` delas em algum quadro do
  ``trecho`` (quadros seguidos da folha com braço na frente, mesma vista), no trecho todo: nada pisca nem sobra em
  tiras.
- **Sono:** nas tags ``dormindo*`` vale a variante ``dormindo``; com ``"transicoes": true`` nela (ou ``alto``), vale
  também em ``Ancora.sono``: no ``virar-dormindo`` e nas pontas de olhos fechados do ``adormecer*`` e do
  ``acordar``. Com ``"alto": [dx, dy]`` nela, a peça **desce**
  até o lugar do sono em vez de trocar seca: ``alto`` é quanto ela está deslocada quando ainda está "em cima"
  (px da peça); ``pecas(..., queda=q)`` a põe na fração ``q`` do caminho (0 em cima, 1 embaixo; quem anima é o
  ator, com o ``acessorio_vivo.Queda``). Enquanto o chapéu está baixado, ou sempre na peça com
  ``"esconde": true``, o cabelo acima da aba some (``escondido``: a cabeça está dentro da copa).

``acessorio.json``::

    {"id": "rdr2", "ponto": "cabeca",
     "vistas": {"frente": {"pivo": [20, 18], "z": "frente"},            # frente.png
                "costas": {"png": "costas.png", "pivo": [20, 18], "z": "atras"},
                "deitada": {"pivo": [..], "dormindo": {"png": "deitada-dormindo.png", "pivo": [..]}}},
     "pescoco": {"frente": {"pivo": [..], "z": "frente"}}}             # segunda peça (lenço), opcional

Cada vista: ``png`` (padrão ``<vista>.png``; na segunda peça, ``<ponto>-<vista>.png``),
``img`` = [x, y, w, h] opcional (recorte do png), ``pontas`` = [{"poligono": [[x, y], ...], "max": 0.35}] opcional
(px da peça; o que some inteiro atrás do braço), ``pivo`` = o ponto da peça que cai na âncora (px da
peça), ``z`` = ``frente`` (padrão) ou ``atras``, ``dormindo`` = a variante dos quadros de sono (D5).
Uma vista sem peça esconde o acessório nela (o D4 pede ``costas`` em todos, mas a falta não quebra).
"""
from __future__ import annotations

import json
import logging
import math
import os
from collections import OrderedDict
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPolygon, QTransform

from .acessorio_vivo import VIVOS, Led, acender, humor_do_ator
from .folhas import VAZIO, QuadroM, espelhar
from .visual_recolor import _trechos

log = logging.getLogger(__name__)

_FMT = QImage.Format.Format_ARGB32_Premultiplied
REPO_DIR = Path(__file__).resolve().parents[1] / "images" / "acessorios"
#: o molde em que a arte de cada vista é desenhada (escala 1)
REF_VISTA = {"frente": "frente", "virada": "virada", "costas": "costas", "sentada": "sentada-dormindo",
             "deitada": "deitada"}
PONTOS = ("cabeca", "pescoco")
#: a inclinação (graus) em que a arte de cada vista é desenhada (a do molde de referência dela); a peça gira
#: ``inclina do quadro − esta``
INCLINA_ARTE = {"deitada": -45}
#: vista sem arte → a que a substitui, girada (RQ1: o boné deitada; o medalhão já some dormindo)
RESERVA = {"deitada": "virada"}
Z = ("atras", "frente")
#: o corte do braço (``cortar``)
CONTORNO = (10, 8, 14)
SOMBRA = 0.62
# as pontas que se guardam e voltam (2026-12-02): frações do caminho, um passo por quadro
PONTA_PASSO_S = 0.05
GUARDA = (0.25, 0.6, 0.9, 1.0)
SOLTA = (0.35, 0.8, 1.0)
BALANCO = (2, 1, -1, -1, 1)                  # px da barra, depois de descer
PONTA_MAX = 0.35        # fração da ponta coberta a partir da qual ela some inteira (``max`` na ponta vence)
RESTO_MIN = 0.3         # a peça com menos que isto à vista some inteira
PARTE_MIN = 0.12        # o que o braço separou fica se for uma parte grande (a volta do cachecol atrás do cabelo)
ACIMA_MIN = 70          # px da sobra acima do braço que fica (a volta do pescoço entre o queixo e a mão)
FIO_MIN = 0.85          # o mesmo, para a corrente do medalhão
PEDACO_MIN = 0.7        # o pedaço solto da arte (nó do lenço, medalhão) com menos que isto some


def pastas_padrao() -> list[Path]:
    """``$MAGI_ACESSORIOS_DIR`` (ou ``~/.local/share/magi/acessorios``) e a pasta do repo."""
    fora = Path(os.environ.get("MAGI_ACESSORIOS_DIR") or Path.home() / ".local/share/magi/acessorios")
    return [fora, REPO_DIR]


def _sono(tag: str) -> bool:
    return tag.rsplit(":", 1)[-1].startswith("dormindo")


def _sonos(lista: list) -> list[bool]:
    """Quadro a quadro, se ela já (ou ainda) dorme: as tags de sono, a última sequência de olhos fechados (o molde
    ``*-dormindo``) do ``adormecer*`` e a primeira do ``acordar``."""
    tags = [(a or {}).get("tag") or "" for a in lista]
    fechado = [str((a or {}).get("molde") or "").endswith("-dormindo") for a in lista]
    out = [_sono(t) or t == "virar-dormindo" for t in tags]
    n = len(lista)
    for i in range(n):          # acordar: do começo, enquanto fechado
        if tags[i] == "acordar" and fechado[i]:
            out[i] = i == 0 or tags[i - 1] != "acordar" or out[i - 1]
    for i in reversed(range(n)):   # adormecer: do fim para trás
        if tags[i].startswith("adormecer") and fechado[i]:
            out[i] = i == n - 1 or tags[i + 1] != tags[i] or out[i + 1]
    return out


# ---------------------------------------------------------------- âncoras


@dataclass(frozen=True)
class Ancora:
    """A âncora no canvas do quadro montado (px do quadro, ponto entre pixels como o ``ref``)."""

    vista: str
    cabeca: tuple[int, int]
    pescoco: tuple[int, int]
    tag: str
    escala: float = 1.0
    espelho: bool = False
    inclina: int = 0          # graus, + = horário (a cabeça girada; a peça gira junto)
    inclina_cabeca: int = 0   # graus a mais só na peça da cabeça (a cabeça torta sobre o corpo reto, no PC)
    frente: tuple[int, int, int] | None = None   # (máscara, x, y) do que passa na frente do peito
    ofuda: tuple[int, int, int] | None = None    # o brinco, na frente das peças do pescoço
    maos: tuple[int, int, int] | None = None     # os punhos na frente das peças da cabeça
    simbolos: tuple[int, int, int] | None = None  # pontinhos, "z" e brilhos: na frente de todas
    sono: bool = False        # dormindo, transições inclusive (``_sonos``)
    trecho: int = -1          # quadros seguidos com braço na frente (``Ancoras.trechos``)

    def mascaras(self, ponto: str) -> list[tuple[int, int, int]]:
        do_ponto = (self.frente, self.ofuda) if ponto == "pescoco" else (self.maos,)
        return [m for m in (*do_ponto, self.simbolos) if m is not None]

    def ponto(self, nome: str) -> tuple[int, int]:
        return self.pescoco if nome == "pescoco" else self.cabeca


CANAIS = {"frente": "quadros", "ofuda": "ofuda", "maos": "maos", "simbolos": "simbolos"}   # campo → json


def _escala_molde(moldes: dict, nome: str | None, vista: str) -> float:
    ref = moldes.get(REF_VISTA.get(vista, ""))
    mo = moldes.get(nome or "")
    if not ref or not mo or "caixa" not in ref or "caixa" not in mo:
        return 1.0
    area = lambda c: max(1, (c[2] - c[0]) * (c[3] - c[1]))  # noqa: E731 - caixa x0, y0, x1, y1
    e = math.sqrt(area(mo["caixa"]) / area(ref["caixa"]))
    e = round(e * 20) / 20
    return 1.0 if abs(e - 1) < 0.05 else e


def _frames(json_path: Path) -> tuple[str, list[dict]]:
    d = json.loads(json_path.read_text(encoding="utf-8"))
    frames = d["frames"]
    if isinstance(frames, dict):
        frames = list(frames.values())
    img = d.get("meta", {}).get("image", json_path.with_suffix(".png").name)
    return os.path.normpath(str((json_path.parent / img).resolve())), frames


class Frente:
    """As máscaras da ``condessa-frente``: ``quadros(folha, n, canal)`` e ``mascara(k, espelho)``."""

    def __init__(self, json_path: Path) -> None:
        d = json.loads(json_path.read_text(encoding="utf-8"))
        atlas = QImage(str(json_path.parent / d["meta"]["image"]))
        if atlas.isNull():
            raise FileNotFoundError(d["meta"]["image"])
        atlas = atlas.convertToFormat(QImage.Format.Format_Grayscale8)
        self.recortes = [tuple(int(v) for v in r) for r in d["mascaras"]]
        self._folhas = {(v["folha"], c): v[c] for v in d["folhas"].values() for c in CANAIS.values() if c in v}
        self._imgs: dict[tuple[int, bool], QImage] = {}
        self._atlas = atlas

    @classmethod
    def ao_lado(cls, ancora_json: Path) -> Frente | None:
        p = ancora_json.with_name("condessa-frente.json")
        if not p.exists():
            return None
        try:
            return cls(p)
        except (OSError, ValueError, KeyError, TypeError) as e:
            log.warning("máscara da frente ilegível em %s (%s): a peça do pescoço cobre os braços", p, e)
            return None

    def quadros(self, folha: str, n: int, canal: str = "quadros") -> list:
        q = self._folhas.get((folha, canal))
        if q is None or len(q) != n:
            if q is not None:
                log.warning("máscara da frente de %s com %d quadros, folha com %d: ignorada",
                            folha, len(q), n)
            return [None] * n
        return [None if v is None else tuple(v) for v in q]

    def mascara(self, k: int, espelho: bool = False) -> QImage:
        r = self._imgs.get((k, espelho))
        if r is None:
            m = self._atlas.copy(*self.recortes[k])
            m.reinterpretAsFormat(QImage.Format.Format_Alpha8)
            r = m.convertToFormat(_FMT)
            if espelho:
                r = r.flipped(Qt.Orientation.Horizontal)
            self._imgs[(k, espelho)] = r
        return r


class Ancoras:
    """``ancora(q)`` / ``do_indice(i)``: a ``Ancora`` de um quadro da folha montada, ou ``None``."""

    def __init__(self, ancora_json: Path, quadros: list[QuadroM]) -> None:
        ancora_json = Path(ancora_json)
        d = json.loads(ancora_json.read_text(encoding="utf-8"))
        moldes = d.get("meta", {}).get("moldes", {})
        folhas = [(d["folha"], d["quadros"])]
        folhas += [(t["folha"], t["quadros"]) for t in d.get("temas", {}).values()]
        self.quadros = quadros
        self.frente = Frente.ao_lado(ancora_json)
        self._img_norm: dict[str, str] = {}
        self._cache: dict[int, Ancora | None] = {}
        # os quadros das folhas entram em ordem no ``Montador`` (base + j): esses pelo índice; os sintéticos
        # (espelhos, pontes) pelo ``QuadroM`` de origem e, em último caso, pelo recorte (quadros repetidos
        # da folha dividem o recorte, mas a vista vem da tag: o índice resolve)
        self._por_quadro: dict[QuadroM, Ancora | None] = {}
        self._por_recorte: dict[tuple, Ancora | None] = {}
        self.trechos: list[list[Ancora]] = []
        for rel, lista in folhas:
            p = ancora_json.parent / rel
            if not p.exists():
                continue
            img, frames = _frames(p)
            if len(frames) != len(lista):
                raise ValueError(f"âncora de {rel} com {len(lista)} quadros, folha com {len(frames)}")
            chaves, ancs = [], []
            masc = {c: [None] * len(lista) if self.frente is None else self.frente.quadros(rel, len(lista), j)
                    for c, j in CANAIS.items()}
            sonos = _sonos(lista)
            for i, (f, a) in enumerate(zip(frames, lista, strict=True)):
                fr = f["frame"]
                chaves.append((img, fr["x"], fr["y"], fr["w"], fr["h"]))
                if not a or not a.get("vista"):
                    ancs.append(None)
                    continue
                esc = a.get("escala") or _escala_molde(moldes, a.get("molde"), a["vista"])
                esp = bool(a.get("espelho"))      # a folha já traz o quadro virado (o giro da ``pcsentada``)
                ms = {c: m[i] for c, m in masc.items()}
                ancs.append(Ancora(a["vista"], tuple(a["cabeca"]), tuple(a["pescoco"]), a.get("tag", ""),
                                   float(esc), esp, int(a.get("inclina") or 0),
                                   inclina_cabeca=int(a.get("inclina_cabeca") or 0), sono=sonos[i],
                                   **(self._virar(ms, fr["w"]) if esp else ms)))
            self._trechos(ancs)
            for chave, an in zip(chaves, ancs, strict=True):
                self._por_recorte.setdefault(chave, an)
            base = self._base(chaves)
            if base is None:
                continue
            for j, an in enumerate(ancs):
                self._cache[base + j] = an
                self._por_quadro.setdefault(quadros[base + j], an)

    def _trechos(self, ancs: list[Ancora | None]) -> None:
        """Numera (``trecho``) as sequências de quadros com braço na frente e guarda as âncoras de cada uma."""
        ant = None
        for i, an in enumerate(ancs):
            if an is None or an.frente is None:
                ant = None
                continue
            if ant is None or ant.vista != an.vista:
                self.trechos.append([])
            ant = ancs[i] = replace(an, trecho=len(self.trechos) - 1)
            self.trechos[-1].append(ant)

    def _base(self, chaves: list[tuple]) -> int | None:
        """Onde a folha começa na montagem (o primeiro quadro dela, sem espelho, com os recortes em ordem)."""
        qs, n = self.quadros, len(chaves)
        for i, q in enumerate(qs):
            if q.img and not q.espelho and q.mistura is None and self._norm(q.img) == chaves[0][0]:
                if i + n <= len(qs) and all((self._norm(qs[i + j].img), qs[i + j].x, qs[i + j].y, qs[i + j].w,
                                             qs[i + j].h) == chaves[j] for j in range(n)):
                    return i
                return None
        return None

    def _norm(self, img: str) -> str:
        n = self._img_norm.get(img)
        if n is None:
            n = self._img_norm[img] = os.path.normpath(str(Path(img).resolve()))
        return n

    def ancora(self, q: QuadroM) -> Ancora | None:
        if q is VAZIO:
            return None
        if q.mistura is not None:  # o dissolve: a âncora do mais forte, no canvas da mistura
            a, b, t = q.mistura
            src = b if t >= 0.5 else a
            an = self.ancora(src)
            if an is None:
                return None
            dx, dy = q.ref[0] - src.ref[0], q.ref[1] - src.ref[1]
            return replace(an, cabeca=(an.cabeca[0] + dx, an.cabeca[1] + dy),
                           pescoco=(an.pescoco[0] + dx, an.pescoco[1] + dy),
                           **{c: (m[0], m[1] + dx, m[2] + dy) for c in CANAIS if (m := getattr(an, c))})
        if q.origem is not None:  # quadro redesenhado (o cabelo dormindo): corpo e âncora são os da origem
            return self.ancora(espelhar(q.origem) if q.espelho else q.origem)
        if not q.img:
            return None
        orig = espelhar(q) if q.espelho else q
        if orig in self._por_quadro:
            an = self._por_quadro[orig]
        else:
            an = self._por_recorte.get((self._norm(q.img), q.x, q.y, q.w, q.h))
        if an is None or not q.espelho:
            return an
        return replace(an, cabeca=(q.w - an.cabeca[0], an.cabeca[1]), pescoco=(q.w - an.pescoco[0], an.pescoco[1]),
                       espelho=not an.espelho, inclina=-an.inclina, inclina_cabeca=-an.inclina_cabeca,
                       **self._virar({c: getattr(an, c) for c in CANAIS}, q.w))

    def _virar(self, ms: dict, w: int) -> dict:
        """As máscaras ``{campo: (máscara, x, y)}`` no quadro espelhado de largura ``w``."""
        return {c: (m[0], w - m[1] - self.frente.recortes[m[0]][2], m[2]) for c, m in ms.items() if m}

    def do_indice(self, i: int) -> Ancora | None:
        if i not in self._cache:
            self._cache[i] = self.ancora(self.quadros[i]) if 0 <= i < len(self.quadros) else None
        return self._cache[i]


# ---------------------------------------------------------------- desenhos


@dataclass(frozen=True)
class Peca:
    img: QImage
    pivo: tuple[int, int]
    z: str = "frente"
    transicoes: bool = False  # (só na variante de sono) vale também em ``Ancora.sono``
    esconde: bool = False     # o corpo acima da peça some (a cabeça dentro da copa)
    alto: tuple[int, int] | None = None    # (só na variante de sono) o deslocamento da peça ainda em cima
    pontas: tuple[Peca, ...] = ()          # cada ponta (a mesma imagem só com ela): some inteira atrás do braço
    max: float = PONTA_MAX                 # (só na ponta) a fração coberta a partir da qual ela some


@dataclass(frozen=True)
class Desenho:
    """Um acessório: ``pecas[(ponto, vista)]`` = (peça normal, variante de sono ou ``None``)."""

    id: str
    pecas: dict[tuple[str, str], tuple[Peca, Peca | None]]
    pasta: Path
    vivo: str | None = None     # design §4.2: ``vibra`` ou ``led`` (``acessorio_vivo``)


def _peca(pasta: Path, e: dict, png_padrao: str) -> Peca:
    img = QImage(str(pasta / (e.get("png") or png_padrao)))
    if img.isNull():
        raise FileNotFoundError(pasta / (e.get("png") or png_padrao))
    if e.get("img"):
        x, y, w, h = (int(v) for v in e["img"])
        img = img.copy(x, y, w, h)
    z = e.get("z", "frente")
    if z not in Z:
        raise ValueError(f"z {z!r}")
    piv = e.get("pivo") or (img.width() // 2, img.height())
    alto = e.get("alto")
    img, pivo = img.convertToFormat(_FMT), (int(piv[0]), int(piv[1]))
    pontas = tuple(Peca(_so_poligono(img, p["poligono"]), pivo, z, max=float(p.get("max", PONTA_MAX)))
                   for p in e.get("pontas") or ())
    return Peca(img, pivo, z, bool(e.get("transicoes") or alto), bool(e.get("esconde")),
                None if not alto else (int(alto[0]), int(alto[1])), pontas)


def _so_poligono(img: QImage, pts: list) -> QImage:
    """A imagem só dentro do polígono (borda inclusive)."""
    m = QImage(img.size(), _FMT)
    m.fill(0)
    p = QPainter(m)
    p.setPen(QColor(255, 255, 255))
    p.setBrush(QColor(255, 255, 255))
    p.drawPolygon(QPolygon([QPoint(int(x), int(y)) for x, y in pts]))
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    p.drawImage(0, 0, img)
    p.end()
    return m


def carregar_desenho(pasta: Path) -> Desenho:
    d = json.loads((pasta / "acessorio.json").read_text(encoding="utf-8"))
    principal = d.get("ponto", "cabeca")
    if principal not in PONTOS:
        raise ValueError(f"ponto {principal!r}")
    grupos = [(principal, d.get("vistas", {}), "")]
    grupos += [(pt, d[pt], f"{pt}-") for pt in PONTOS if pt != principal and isinstance(d.get(pt), dict)]
    pecas: dict[tuple[str, str], tuple[Peca, Peca | None]] = {}
    for ponto, vistas, pre in grupos:
        for vista, e in vistas.items():
            normal = _peca(pasta, e, f"{pre}{vista}.png")
            dorm = e.get("dormindo")
            sono = None
            if isinstance(dorm, dict):
                sono = _peca(pasta, {"pivo": e.get("pivo"), "z": e.get("z", "frente"), **dorm},
                             f"{pre}{vista}-dormindo.png")
            pecas[(ponto, vista)] = (normal, sono)
    if not pecas:
        raise ValueError("sem vistas")
    vivo = d.get("vivo") or None
    if vivo is not None and vivo not in VIVOS:   # os outros (lanterna, vento, holo) vêm com a arte
        raise ValueError(f"vivo {vivo!r}")
    return Desenho(str(d.get("id") or pasta.name), pecas, pasta, vivo)


class Desenhos:
    """Acha e carrega (uma vez) a arte dos acessórios nas ``pastas`` (a primeira que tiver o id vence)."""

    def __init__(self, pastas: list[Path] | None = None) -> None:
        self.pastas = [Path(p) for p in (pastas if pastas is not None else pastas_padrao())]
        self._cache: dict[str, Desenho | None] = {}

    def get(self, id_: str) -> Desenho | None:
        if id_ in self._cache:
            return self._cache[id_]
        des = None
        for base in self.pastas:
            pasta = base / id_
            if not (pasta / "acessorio.json").exists():
                continue
            try:
                des = carregar_desenho(pasta)
                break
            except (OSError, ValueError, KeyError, TypeError) as e:
                log.warning("acessório %s ilegível em %s (%s)", id_, pasta, e)
        if des is None:
            log.info("acessório %s sem arte (D12): fica sem", id_)
        self._cache[id_] = des
        return des

    def tem_arte(self, id_: str) -> bool:
        """Para o ``acessorio_regra.Seletor(tem_arte=...)``."""
        return self.get(id_) is not None


# ---------------------------------------------------------------- a camada


def _do_quadro(normal: Peca, sono: Peca | None, an: Ancora) -> Peca:
    """A peça normal ou a variante de sono, conforme o quadro."""
    dorme = sono is not None and (an.sono if sono.transicoes else _sono(an.tag))
    return sono if dorme else normal


def _alfa(img: QImage) -> np.ndarray:
    im = img.convertToFormat(_FMT)
    a = np.frombuffer(im.constBits(), np.uint8, count=im.sizeInBytes()).reshape(im.height(), im.bytesPerLine())
    return a[:, :im.width() * 4].reshape(im.height(), im.width(), 4)[..., 3].copy()


def _pixels(img: QImage) -> np.ndarray:
    """Cópia (h, w, 4) dos bytes da imagem ``_FMT`` (b, g, r, a)."""
    a = np.frombuffer(img.constBits(), np.uint8, count=img.sizeInBytes()).reshape(img.height(), img.bytesPerLine())
    return a[:, :img.width() * 4].reshape(img.height(), img.width(), 4).copy()


# A morfologia que o corte usa, em numpy puro: o HUD roda no python do sistema, sem scipy. Mesma origem (blocos pares
# inclusive) e mesma borda (fora da imagem = vazio) do ``scipy.ndimage``; ``test_morfologia_igual_ao_scipy`` confere.


def _varre(m: np.ndarray, eixo: int, de: int, ate: int, junta) -> np.ndarray:
    """``junta`` (ou/e) de ``m`` deslocado de ``de`` a ``ate`` no ``eixo``, com vazio fora da imagem."""
    n = m.shape[eixo]
    a, b = max(0, -de), max(0, ate)
    folga = [(0, 0), (0, 0)]
    folga[eixo] = (a, b)
    p = np.pad(m, folga)
    r = None
    for o in range(de, ate + 1):
        f = p[a + o:a + o + n] if eixo == 0 else p[:, a + o:a + o + n]
        r = f.copy() if r is None else junta(r, f, out=r)
    return r


def _dilatar(m: np.ndarray, alt: int, larg: int) -> np.ndarray:
    """``binary_dilation`` com um bloco ``alt`` × ``larg`` (o 3 × 3 em n voltas é um bloco de 2n + 1)."""
    for eixo, n in ((0, alt), (1, larg)):
        if n > 1:
            m = _varre(m, eixo, -((n - 1) // 2), n // 2, np.logical_or)
    return m


def _erodir(m: np.ndarray, alt: int, larg: int) -> np.ndarray:
    """``binary_erosion`` com um bloco ``alt`` × ``larg``."""
    for eixo, n in ((0, alt), (1, larg)):
        if n > 1:
            m = _varre(m, eixo, -(n // 2), (n - 1) // 2, np.logical_and)
    return m


def _cruz(m: np.ndarray) -> np.ndarray:
    """``binary_dilation`` padrão: o pixel e os 4 vizinhos."""
    return _dilatar(m, 3, 1) | _dilatar(m, 1, 3)


def _rotulos(m: np.ndarray) -> tuple[np.ndarray, int]:
    """``label`` em 8 vizinhos: (0 no vazio e 1 a n em cada pedaço, n)."""
    lab = np.zeros(m.shape, np.intp)
    y, x0, x1, raiz = _trechos(m)
    if not len(y):
        return lab, 0
    raizes, k = np.unique(raiz, return_inverse=True)
    lab[m] = np.repeat(k + 1, x1 - x0)          # os trechos vêm na ordem de leitura, a mesma de ``lab[m]``
    return lab, len(raizes)


def _abre(m: np.ndarray, lado: int = 2) -> np.ndarray:
    """O que sobra de ``m`` sem o que tem menos de ``lado`` px de largura (a borda da imagem não conta como vazio)."""
    p = np.pad(m, lado, mode="edge")
    return _dilatar(_erodir(p, lado, lado), lado, lado)[lado:-lado, lado:-lado] & m


def sobras(era: np.ndarray, fica: np.ndarray, braco: np.ndarray, lado: int = 2) -> np.ndarray:
    """O que fica de bom da peça ``era`` depois do corte (``fica`` = o que o braço deixou à vista): sem pedaço órfão,
    sem fiapo (menos de ``lado`` px) junto do braço. O que aparece **acima** do braço, no pescoço, fica."""
    fiapo = fica & ~_abre(fica, lado) & _abre(era, lado) & _dilatar(braco, 7, 7)
    acima = ~np.logical_or.accumulate(braco, 0)
    lab, n = _rotulos(era)
    out = np.zeros_like(fica)
    for k in range(1, n + 1):
        inteiro = lab == k
        total = int(inteiro.sum())
        resto = fica & inteiro & ~(fiapo & (total >= 150))        # o medalhão e a corrente são finos mesmo
        if np.array_equal(resto, inteiro):
            out |= resto
            continue
        pl, pn = _rotulos(resto)
        if not pn:
            continue
        z = np.bincount(pl.ravel(), minlength=pn + 1)[1:]
        minimo = (FIO_MIN if total < 30 else PEDACO_MIN if total < 150 else PARTE_MIN) * total
        topo = np.bincount(pl[acima], minlength=pn + 1)[1:]
        out |= np.isin(pl, [j + 1 for j in range(pn) if z[j] >= minimo
                            or (lado == 2 and total >= 150 and z[j] >= ACIMA_MIN and topo[j] >= 0.8 * z[j])])
    return out if out.sum() >= RESTO_MIN * era.sum() else np.zeros_like(out)


def cortar(px: np.ndarray, braco: np.ndarray, oculta: np.ndarray, lado: int = 2) -> np.ndarray:
    """A peça (bytes ``_FMT``) atrás do ``braco``, sem as pontas ``oculta``, com contorno e sombra em volta dele."""
    era = (px[..., 3] > 0) & ~oculta
    fica = sobras(era, era & ~braco, braco, lado)
    px = px.copy()
    px[~fica] = 0
    cruz = _cruz(braco)
    sombra = fica & ~cruz & _dilatar(braco, 5, 5)
    px[sombra, :3] = (px[sombra, :3] * SOMBRA).astype(np.uint8)
    # a borda nova (do braço e de onde a ponta foi tirada) em traço escuro
    linha = fica & (cruz | _cruz(oculta))
    px[linha] = (*CONTORNO[::-1], 255)
    return px


class Pontas:
    """As pontas da peça (cachecol, lenço) que o braço manda guardar: em vez de sumir de um quadro para o outro, cada
    uma sobe para dentro da volta da gola (``GUARDA``) e, quando o braço sai, desce e balança (``SOLTA``, ``BALANCO``).
    É só a linha do tempo (relógio injetado): o gesto dela não ganha nenhum ms. ``alvo`` a cada tick; interrompida,
    continua de onde está; a primeira vez assenta sem animar."""

    def __init__(self, alvo: tuple[bool, ...]) -> None:
        self._p = [(float(v), float(v), -math.inf) for v in alvo]     # (de, para, início) de cada ponta

    def alvo(self, alvo: tuple[bool, ...], mono: float) -> None:
        agora = self.valor(mono)
        for j, v in enumerate(alvo):
            if float(v) != self._p[j][1]:
                self._p[j] = (agora[j][0], float(v), mono)

    def valor(self, mono: float) -> tuple[tuple[float, int], ...]:
        """(quanto está guardada, 0 a 1; o balanço, px para o lado na barra) de cada ponta."""
        out = []
        for de, para, ini in self._p:
            curva = GUARDA if para else SOLTA
            n = max(0, int((mono - ini) / PONTA_PASSO_S + 1e-6)) if mono - ini < 10 else 99
            f = curva[n] if n < len(curva) else 1.0
            k = n - len(curva)
            dx = BALANCO[k] if not para and 0 <= k < len(BALANCO) else 0
            out.append((round((de + (para - de) * f) * 16) / 16, dx))
        return tuple(out)

    def ativo(self, mono: float) -> bool:
        return any(mono - ini < PONTA_PASSO_S * (len(GUARDA) if para else len(SOLTA) + len(BALANCO))
                   for _de, para, ini in self._p)

    def prazo(self, mono: float) -> float:
        return mono + PONTA_PASSO_S / 2 if self.ativo(mono) else math.inf


def mover_ponta(px: np.ndarray, m: np.ndarray, f: float, dx: int) -> np.ndarray:
    """A ponta (``m``) da peça subida ``f`` (0 a 1) para trás da volta dela, com a barra ``dx`` px para o lado."""
    out = px.copy()
    out[m] = 0
    ys, xs = np.nonzero(m)
    if not len(ys) or f >= 1:
        return out
    y0, alt = int(ys.min()), int(ys.max() - ys.min() + 1)
    topo = np.where(m.any(0), m.argmax(0), px.shape[0])
    d = round(f * alt)
    nx = xs + np.rint(dx * (ys - y0) / alt).astype(int)
    vale = (ys - d >= topo[xs]) & (nx >= 0) & (nx < px.shape[1])
    ys, xs, nx = ys[vale], xs[vale], nx[vale]
    livre = out[ys - d, nx, 3] == 0
    out[ys[livre] - d, nx[livre]] = px[ys[livre], xs[livre]]
    if dx:            # o vão de 1 ou 2 px que o balanço abre no meio do pano
        cheio = out[..., 3] > 0
        vao = m & ~cheio & _erodir(_dilatar(np.pad(cheio, 3), 1, 5), 1, 5)[3:-3, 3:-3]
        out[vao] = px[vao]
    return out


def _colar(base: np.ndarray, m: np.ndarray, x: int, y: int) -> None:
    """``base |= m`` com o canto de ``m`` em (x, y), cortado na borda."""
    h, w = base.shape
    x0, y0, x1, y1 = max(0, x), max(0, y), min(w, x + m.shape[1]), min(h, y + m.shape[0])
    if x0 < x1 and y0 < y1:
        base[y0:y1, x0:x1] |= m[y0 - y:y1 - y, x0 - x:x1 - x]


def _scale2x(a: np.ndarray) -> np.ndarray:
    """Scale2x (EPX) de uma imagem de cores empacotadas (h, w) uint32: o dobro, com as diagonais do desenho
    seguidas e nenhuma cor nova."""
    p = np.pad(a, 1, mode="edge")
    e, b, h, d, f = p[1:-1, 1:-1], p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]
    o = np.empty((a.shape[0] * 2, a.shape[1] * 2), a.dtype)
    o[0::2, 0::2] = np.where((d == b) & (b != f) & (d != h), d, e)
    o[0::2, 1::2] = np.where((b == f) & (b != d) & (f != h), f, e)
    o[1::2, 0::2] = np.where((d == h) & (d != b) & (h != f), d, e)
    o[1::2, 1::2] = np.where((h == f) & (d != h) & (b != f), f, e)
    return o


GIRO_ZOOM = 3   # Scale2x três vezes (8×) antes de girar


def girar_pixel(img: QImage, t: QTransform) -> QImage:
    """``img`` (``_FMT``) girada por ``t`` como o ``QImage.transformed`` (mesmo tamanho e lugar), mas pelo
    RotSprite: a peça é ampliada 8× com Scale2x e cada pixel novo pega a cor do ponto girado nela. Sem
    borrar nem cor nova, e as linhas finas (costura, aba) seguem inteiras em vez de quebrar em escadinha."""
    w, h = img.width(), img.height()
    m = QImage.trueMatrix(t, w, h)
    W, H = img.transformed(t, Qt.TransformationMode.FastTransformation).size().toTuple()
    inv, _ok = m.inverted()
    px = _pixels(img)
    px[px[..., 3] == 0] = 0                       # transparente é uma cor só (o Scale2x compara cores)
    a = np.ascontiguousarray(px).view(np.uint32)[..., 0]
    for _ in range(GIRO_ZOOM):
        a = _scale2x(a)
    k = 2 ** GIRO_ZOOM
    yy, xx = np.mgrid[0:H, 0:W] + 0.5
    sx = inv.m11() * xx + inv.m21() * yy + inv.dx()
    sy = inv.m12() * xx + inv.m22() * yy + inv.dy()
    ix, iy = np.floor(sx * k).astype(int), np.floor(sy * k).astype(int)
    ok = (ix >= 0) & (iy >= 0) & (ix < w * k) & (iy < h * k)
    out = np.zeros((H, W), np.uint32)
    out[ok] = a[iy[ok], ix[ok]]
    b = np.ascontiguousarray(out.view(np.uint8).reshape(H, W, 4))
    return QImage(b.tobytes(), W, H, W * 4, _FMT).copy()


def _escalar(img: QImage, e: float) -> QImage:
    w, h = max(1, round(img.width() * e)), max(1, round(img.height() * e))
    return img.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation)


class CamadaAcessorio:
    """As peças de um acessório em cada quadro da folha montada (``pecas``) e a caixa delas (``caixa``)."""

    CACHE = 64
    CACHE_FRENTE = 128     # peças furadas: uma por (peça, máscara, encaixe); ~40 num acessório

    def __init__(self, ancoras: Ancoras, desenhos: Desenhos) -> None:
        self.ancoras = ancoras
        self.desenhos = desenhos
        self._imgs: OrderedDict[tuple, tuple[QImage, tuple[int, int]]] = OrderedDict()
        self._furadas: OrderedDict[tuple, QImage] = OrderedDict()
        self._escondidos: OrderedDict[tuple, QImage] = OrderedDict()
        self._cortadas: OrderedDict[tuple, QImage] = OrderedDict()
        self.led: Led | None = None       # ``vivo: led``: a cor de agora (``led_tick``); None = a da arte
        self._acesas: OrderedDict[tuple, QImage] = OrderedDict()
        self._sem_ponta: dict[tuple, tuple[Peca, ...]] = {}

    def escondido(self, i: int, id_: str | None, queda: float | None = None) -> QImage | None:
        """O que o chapéu esconde do corpo no quadro ``i`` (px do canvas, opaco = some), ou ``None``: em cada coluna,
        tudo o que sobra acima da aba, menos as mãos e os símbolos, que ficam na frente."""
        an = self.ancoras.do_indice(i) if id_ else None
        des = self.desenhos.get(id_) if an is not None else None
        par = None if des is None else des.pecas.get(("cabeca", an.vista))
        if par is None or an.vista == "deitada":
            return None
        sono = par[1]
        peca = _do_quadro(par[0], sono, an)
        baixado = queda is not None and sono is not None and sono.alto is not None and queda > 0
        if peca.z != "frente" or not (peca.esconde or baixado):
            return None
        img, x, y, _z = self.pecas(i, id_, queda)[0]      # a da cabeça é a primeira (``PONTOS``)
        q = self.ancoras.quadros[i]
        chave = (img.cacheKey(), x, y, q.w, q.h, an.maos, an.simbolos, an.espelho)
        r = self._escondidos.get(chave)
        if r is None:
            alfa = np.zeros((q.h, q.w), bool)
            _colar(alfa, _alfa(img) > 0, x, y)
            some = np.logical_or.accumulate(alfa[::-1])[::-1] & ~alfa
            for k, mx, my in an.mascaras("cabeca"):
                fica = np.zeros_like(some)
                _colar(fica, _alfa(self.ancoras.frente.mascara(k, an.espelho)) > 0, mx, my)
                some &= ~fica
            a = np.ascontiguousarray(some[..., None].repeat(4, -1).astype(np.uint8) * 255)
            r = self._escondidos[chave] = QImage(a.tobytes(), q.w, q.h, q.w * 4, _FMT).copy()
            if len(self._escondidos) > self.CACHE:
                self._escondidos.popitem(last=False)
        else:
            self._escondidos.move_to_end(chave)
        return r

    def _ocultas(self, peca: Peca, an: Ancora, giro: int, ponto: str) -> tuple[Peca, ...]:
        """As pontas da peça que o braço cobre demais em algum quadro do trecho."""
        if not peca.pontas or an.trecho < 0:
            return ()
        chave = (peca.img.cacheKey(), an.trecho)
        r = self._sem_ponta.get(chave)
        if r is None:
            r = []
            for ponta in peca.pontas:
                pior = 0.0
                for o in self.ancoras.trechos[an.trecho]:
                    g = o.inclina - (an.inclina - giro)
                    img, (px, py) = self._pronta(ponta, o.espelho, o.escala, g)
                    m = _alfa(img) > 0
                    b = np.zeros_like(m)
                    k, mx, my = o.frente
                    ax, ay = o.ponto(ponto)
                    _colar(b, _alfa(self.ancoras.frente.mascara(k, o.espelho)) > 0, mx - ax + px, my - ay + py)
                    pior = max(pior, float((b & m).sum()) / max(1, int(m.sum())))
                if pior >= ponta.max:
                    r.append(ponta)
            r = self._sem_ponta[chave] = tuple(r)
        return r

    def _atras_do_braco(self, img: QImage, x: int, y: int, an: Ancora, peca: Peca, giro: int,
                        pontas: tuple | None = None) -> QImage:
        """A peça do pescoço em (x, y) cortada pelo braço (``cortar``); a própria ``img`` se não se tocam.
        ``pontas``: onde cada ponta está na animação (``Pontas.valor``)."""
        k, mx, my = an.frente or (-1, 0, 0)
        dx, dy = mx - x, my - y
        if pontas is None:
            fora = self._ocultas(peca, an, giro, "pescoco")
        else:
            fora = tuple(p for p, (f, _b) in zip(peca.pontas, pontas, strict=True) if f >= 1)
        chave = (img.cacheKey(), k, an.espelho, dx, dy, len(fora) and tuple(p.img.cacheKey() for p in fora), pontas)
        r = self._cortadas.get(chave)
        if r is not None:
            self._cortadas.move_to_end(chave)
            return r
        px = np.pad(_pixels(img), ((1, 1), (1, 1), (0, 0)))     # 1 px em volta: o braço encostado na borda da imagem
        for p, (f, b) in zip(peca.pontas, pontas or (), strict=False):
            if 0 < f < 1 or b:
                px = mover_ponta(px, np.pad(_alfa(self._pronta(p, an.espelho, an.escala, giro)[0]) > 0, 1), f, b)
        braco = np.zeros(px.shape[:2], bool)
        if an.frente is not None:
            _colar(braco, _alfa(self.ancoras.frente.mascara(k, an.espelho)) > 0, dx + 1, dy + 1)
        r = img
        if fora or pontas or (_cruz(braco) & (px[..., 3] > 0)).any():
            oculta = np.zeros_like(braco)
            for p in fora:
                oculta[1:-1, 1:-1] |= _alfa(self._pronta(p, an.espelho, an.escala, giro)[0]) > 0
            a = cortar(px, braco, oculta, 2 if an.escala <= 1.0 else 5)     # no desenho maior o fiapo é mais grosso
            a = np.ascontiguousarray(a[1:-1, 1:-1])
            r = QImage(a.tobytes(), img.width(), img.height(), img.width() * 4, _FMT).copy()
        self._cortadas[chave] = r
        if len(self._cortadas) > self.CACHE_FRENTE:
            self._cortadas.popitem(last=False)
        return r

    def _furar(self, img: QImage, x: int, y: int, an: Ancora, masc: tuple[int, int, int] | None = None) -> QImage:
        """A peça em (x, y) sem o que a máscara (padrão: o braço) cobre; a própria ``img`` se não tocam."""
        k, mx, my = masc or an.frente
        dx, dy = mx - x, my - y
        chave = (img.cacheKey(), k, an.espelho, dx, dy)
        r = self._furadas.get(chave)
        if r is not None:
            self._furadas.move_to_end(chave)
            return r
        _, _, w, h = self.ancoras.frente.recortes[k]
        r = img
        if dx < img.width() and dy < img.height() and dx + w > 0 and dy + h > 0:
            r = img.convertToFormat(_FMT)     # cópia na primeira pintura
            p = QPainter(r)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
            p.drawImage(dx, dy, self.ancoras.frente.mascara(k, an.espelho))
            p.end()
            if r == img:
                r = img
        self._furadas[chave] = r
        if len(self._furadas) > self.CACHE_FRENTE:
            self._furadas.popitem(last=False)
        return r

    def _pronta(self, peca: Peca, espelho: bool, escala: float, giro: int = 0) -> tuple[QImage, tuple[int, int]]:
        chave = (peca.img.cacheKey(), espelho, escala, giro)
        r = self._imgs.get(chave)
        if r is not None:
            self._imgs.move_to_end(chave)
            return r
        img, (px, py) = peca.img, peca.pivo
        if escala != 1.0:
            img = _escalar(img, escala)
            px, py = round(px * escala), round(py * escala)
        if espelho:
            img = img.flipped(Qt.Orientation.Horizontal)
            px = img.width() - px
        if giro:   # a cabeça inclinada: a peça gira em volta do pivô (RotSprite: pixel art, sem cor nova)
            t = QTransform().rotate(giro)
            m = QImage.trueMatrix(t, img.width(), img.height())
            p = m.map(QPointF(px, py))
            img = girar_pixel(img.convertToFormat(_FMT), t)
            px, py = round(p.x()), round(p.y())
        r = (img, (px, py))
        self._imgs[chave] = r
        if len(self._imgs) > self.CACHE:
            self._imgs.popitem(last=False)
        return r

    def pontas(self, i: int, id_: str | None) -> tuple[str, tuple[bool, ...]] | None:
        """(a vista, se cada ponta está guardada) no quadro ``i`` com a peça parada; ``None`` se ela não tem pontas
        nesta vista: aí nada se anima."""
        an = self.ancoras.do_indice(i) if id_ else None
        des = self.desenhos.get(id_) if an is not None else None
        par = None if des is None else des.pecas.get(("pescoco", an.vista))
        peca = None if par is None else _do_quadro(*par, an)
        if peca is None or not peca.pontas or peca.z != "frente":
            return None
        fora = () if an.frente is None else self._ocultas(peca, an, an.inclina - INCLINA_ARTE.get(an.vista, 0),
                                                          "pescoco")
        return an.vista, tuple(p in fora for p in peca.pontas)

    def desce(self, i: int, id_: str | None) -> bool | None:
        """O chapéu do acessório está (``True``) ou não (``False``) embaixo no quadro ``i``; ``None`` se a peça não
        desce nesta vista (sem âncora, sem arte ou sem ``alto``): aí nada se anima."""
        an = self.ancoras.do_indice(i) if id_ else None
        des = self.desenhos.get(id_) if an is not None else None
        par = None if des is None else des.pecas.get(("cabeca", an.vista))
        return an.sono if par is not None and par[1] is not None and par[1].alto is not None else None

    def led_tick(self, id_: str | None, ator, mono: float) -> None:
        """O LED do acessório ``id_`` anda com o humor do ``ator``; noutro acessório ele se desfaz."""
        des = self.desenhos.get(id_) if id_ else None
        if des is None or des.vivo != "led":
            self.led = None
            return
        self.led = self.led or Led()
        humor, curta = humor_do_ator(ator)
        self.led.alvo(humor, mono, curta)

    def _acesa(self, img: QImage) -> QImage:
        """A peça com o LED de agora; a mesma imagem enquanto a cor e o nível não mudam (o ator compara)."""
        chave = (img.cacheKey(), *self.led.estado())
        r = self._acesas.get(chave)
        if r is None:
            r = self._acesas[chave] = acender(img, *chave[1:])
            if len(self._acesas) > self.CACHE:
                self._acesas.popitem(last=False)
        else:
            self._acesas.move_to_end(chave)
        return r

    def pecas(self, i: int, id_: str | None, queda: float | None = None,
              pontas: tuple | None = None) -> list[tuple[QImage, int, int, str]]:
        """[(imagem, x, y no canvas do quadro ``i``, z)] do acessório ``id_``; vazia sem âncora/arte/vista.
        ``queda``: a fração do caminho do chapéu (padrão: parado no lugar do quadro); ``pontas``: ``Pontas.valor``
        (padrão: cada ponta parada, à mostra ou guardada)."""
        if not id_:
            return []
        an = self.ancoras.do_indice(i)
        if an is None:
            return []
        des = self.desenhos.get(id_)
        if des is None:
            return []
        out = []
        for ponto in PONTOS:
            vista = an.vista
            par = des.pecas.get((ponto, vista))
            if par is None and vista in RESERVA:   # deitada sem arte: a de perfil, girada com a cabeça
                vista = RESERVA[vista]
                par = des.pecas.get((ponto, vista))
            if par is None:
                continue
            sono = par[1] if vista == an.vista else None
            peca = _do_quadro(par[0], sono, an)
            giro = an.inclina + (an.inclina_cabeca if ponto == "cabeca" else 0) - INCLINA_ARTE.get(vista, 0)
            img, (px, py) = self._pronta(peca, an.espelho, an.escala, giro)
            ax, ay = an.ponto(ponto)
            x, y = ax - px, ay - py
            if queda is not None and sono is not None and sono.alto is not None:
                f = ((1.0 - queda) if an.sono else -queda) * an.escala
                x += round(sono.alto[0] * f) * (-1 if an.espelho else 1)
                y += round(sono.alto[1] * f)
            if peca.z == "frente":
                if ponto == "pescoco":
                    pt = pontas if pontas is not None and len(pontas) == len(peca.pontas) else None
                    if pt is not None:     # parada no lugar do quadro: o mesmo desenho (e cache) de sempre
                        fora = () if an.frente is None else self._ocultas(peca, an, giro, ponto)
                        if pt == tuple((float(p in fora), 0) for p in peca.pontas):
                            pt = None
                    if an.frente is not None or pt is not None:
                        img = self._atras_do_braco(img, x, y, an, peca, giro, pt)
                for m in an.mascaras(ponto):
                    if ponto == "pescoco" and m == an.frente:
                        continue
                    img = self._furar(img, x, y, an, m)
            if self.led is not None and des.vivo == "led":
                img = self._acesa(img)
            out.append((img, x, y, peca.z))
        return out


__all__ = ["Ancora", "Ancoras", "CamadaAcessorio", "Desenho", "Desenhos", "Frente", "Peca", "Pontas",
           "REF_VISTA", "carregar_desenho", "pastas_padrao"]
