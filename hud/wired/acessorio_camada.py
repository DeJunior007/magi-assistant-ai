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
  ou sem tocar na peça, a imagem é a mesma de antes. O chapéu (``cabeca``) não é recortado.

``acessorio.json``::

    {"id": "rdr2", "ponto": "cabeca",
     "vistas": {"frente": {"pivo": [20, 18], "z": "frente"},            # frente.png
                "costas": {"png": "costas.png", "pivo": [20, 18], "z": "atras"},
                "deitada": {"pivo": [..], "dormindo": {"png": "deitada-dormindo.png", "pivo": [..]}}},
     "pescoco": {"frente": {"pivo": [..], "z": "frente"}}}             # segunda peça (lenço), opcional

Cada vista: ``png`` (padrão ``<vista>.png``; na segunda peça, ``<ponto>-<vista>.png``),
``img`` = [x, y, w, h] opcional (recorte do png), ``pivo`` = o ponto da peça que cai na âncora (px da
peça), ``z`` = ``frente`` (padrão) ou ``atras``, ``dormindo`` = a variante dos quadros de sono (D5).
Uma vista sem peça esconde o acessório nela (o D4 pede ``costas`` em todos, mas a falta não quebra).
"""
from __future__ import annotations

import json
import logging
import math
import os
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QImage, QPainter, QTransform

from .folhas import VAZIO, QuadroM, espelhar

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


def pastas_padrao() -> list[Path]:
    """``$MAGI_ACESSORIOS_DIR`` (ou ``~/.local/share/magi/acessorios``) e a pasta do repo."""
    fora = Path(os.environ.get("MAGI_ACESSORIOS_DIR") or Path.home() / ".local/share/magi/acessorios")
    return [fora, REPO_DIR]


def _sono(tag: str) -> bool:
    return tag.rsplit(":", 1)[-1].startswith("dormindo")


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
    frente: tuple[int, int, int] | None = None   # (máscara, x, y) do que passa na frente do peito

    def ponto(self, nome: str) -> tuple[int, int]:
        return self.pescoco if nome == "pescoco" else self.cabeca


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
    """As máscaras da ``condessa-frente``: ``quadros(folha, n)`` e ``mascara(k, espelho)``."""

    def __init__(self, json_path: Path) -> None:
        d = json.loads(json_path.read_text(encoding="utf-8"))
        atlas = QImage(str(json_path.parent / d["meta"]["image"]))
        if atlas.isNull():
            raise FileNotFoundError(d["meta"]["image"])
        atlas = atlas.convertToFormat(QImage.Format.Format_Grayscale8)
        self.recortes = [tuple(int(v) for v in r) for r in d["mascaras"]]
        self._folhas = {v["folha"]: v["quadros"] for v in d["folhas"].values()}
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

    def quadros(self, folha: str, n: int) -> list:
        q = self._folhas.get(folha)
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
        for rel, lista in folhas:
            p = ancora_json.parent / rel
            if not p.exists():
                continue
            img, frames = _frames(p)
            if len(frames) != len(lista):
                raise ValueError(f"âncora de {rel} com {len(lista)} quadros, folha com {len(frames)}")
            chaves, ancs = [], []
            fre = [None] * len(lista) if self.frente is None else self.frente.quadros(rel, len(lista))
            for f, a, na_frente in zip(frames, lista, fre, strict=True):
                fr = f["frame"]
                chaves.append((img, fr["x"], fr["y"], fr["w"], fr["h"]))
                if not a or not a.get("vista"):
                    ancs.append(None)
                    continue
                esc = a.get("escala") or _escala_molde(moldes, a.get("molde"), a["vista"])
                ancs.append(Ancora(a["vista"], tuple(a["cabeca"]), tuple(a["pescoco"]), a.get("tag", ""),
                                   float(esc), False, int(a.get("inclina") or 0), na_frente))
            for chave, an in zip(chaves, ancs, strict=True):
                self._por_recorte.setdefault(chave, an)
            base = self._base(chaves)
            if base is None:
                continue
            for j, an in enumerate(ancs):
                self._cache[base + j] = an
                self._por_quadro.setdefault(quadros[base + j], an)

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
            fr = None if an.frente is None else (an.frente[0], an.frente[1] + dx, an.frente[2] + dy)
            return Ancora(an.vista, (an.cabeca[0] + dx, an.cabeca[1] + dy),
                          (an.pescoco[0] + dx, an.pescoco[1] + dy), an.tag, an.escala, an.espelho,
                          an.inclina, fr)
        if not q.img:
            return None
        orig = espelhar(q) if q.espelho else q
        if orig in self._por_quadro:
            an = self._por_quadro[orig]
        else:
            an = self._por_recorte.get((self._norm(q.img), q.x, q.y, q.w, q.h))
        if an is None or not q.espelho:
            return an
        fr = an.frente
        if fr is not None:
            fr = (fr[0], q.w - fr[1] - self.frente.recortes[fr[0]][2], fr[2])
        return Ancora(an.vista, (q.w - an.cabeca[0], an.cabeca[1]), (q.w - an.pescoco[0], an.pescoco[1]),
                      an.tag, an.escala, True, -an.inclina, fr)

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


@dataclass(frozen=True)
class Desenho:
    """Um acessório: ``pecas[(ponto, vista)]`` = (peça normal, variante de sono ou ``None``)."""

    id: str
    pecas: dict[tuple[str, str], tuple[Peca, Peca | None]]
    pasta: Path
    vivo: str | None = None     # design §4.2: ``vibra`` (medalhão; ``acessorio_vivo``)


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
    return Peca(img.convertToFormat(_FMT), (int(piv[0]), int(piv[1])), z)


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
    if vivo is not None and vivo not in ("vibra",):   # os outros (lanterna, led, vento, holo) vêm com a arte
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

    def _furar(self, img: QImage, x: int, y: int, an: Ancora) -> QImage:
        """A peça em (x, y) sem o que o braço/a mão do quadro cobre; a própria ``img`` se não tocam."""
        k, mx, my = an.frente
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
        if giro:   # a cabeça inclinada: a peça gira em volta do pivô (vizinho mais próximo, pixel art)
            t = QTransform().rotate(giro)
            m = QImage.trueMatrix(t, img.width(), img.height())
            p = m.map(QPointF(px, py))
            img = img.convertToFormat(_FMT).transformed(t, Qt.TransformationMode.FastTransformation)
            px, py = round(p.x()), round(p.y())
        r = (img, (px, py))
        self._imgs[chave] = r
        if len(self._imgs) > self.CACHE:
            self._imgs.popitem(last=False)
        return r

    def pecas(self, i: int, id_: str | None) -> list[tuple[QImage, int, int, str]]:
        """[(imagem, x, y no canvas do quadro ``i``, z)] do acessório ``id_``; vazia sem âncora/arte/vista."""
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
            peca = par[1] if par[1] is not None and _sono(an.tag) and vista == an.vista else par[0]
            giro = an.inclina - INCLINA_ARTE.get(vista, 0)
            img, (px, py) = self._pronta(peca, an.espelho, an.escala, giro)
            ax, ay = an.ponto(ponto)
            x, y = ax - px, ay - py
            if ponto == "pescoco" and peca.z == "frente" and an.frente is not None:
                img = self._furar(img, x, y, an)
            out.append((img, x, y, peca.z))
        return out


__all__ = ["Ancora", "Ancoras", "CamadaAcessorio", "Desenho", "Desenhos", "Frente", "Peca",
           "REF_VISTA", "carregar_desenho", "pastas_padrao"]
