"""Santuário em peças (E1 do SDD ``santuario-pecas``): a tabela das peças, os temas e a config. Sem Qt.

- **Peças** (``PECAS``, 27, na ordem de pintura do ambiente; ``PECAS_MOLDURAS``, a placa e o musgo;
  ``APOSENTADAS`` não são mais pintadas): nome,
  ordem, plano (``atras``/``frente`` da Condessa, ou ``molduras``), grupo, modo (``travada``/``livre``/
  ``mista``, D3), se é viva (o santuário-vivo a anima fora da pilha), a caixa da base e as âncoras
  funcionais com a tolerância de cada uma (design §4). Os números vêm de ``santuario_pontos`` e de
  ``santuario_pecas_medidas`` (E0); este módulo só os arruma.
- **Temas** (design §5): procurados em ``MAGI_SANTUARIO_DIR/temas/<tema>/`` (padrão
  ``~/.local/share/magi/santuario/temas/``, fora do repo) e depois em ``hud/images/santuario/temas/``. Um
  tema tem ``tema.toml`` (``nome``, ``herda``, ``descricao``, ``origem``), ``<peça>.png`` e
  ``conferencia.json``. A base é um tema como os outros, que mora em ``hud/images/santuario/pecas/``.
- **Cadeia** de uma peça: a troca por peça → a troca do grupo → o tema → ``herda`` → … → ``base``. Uma peça
  de um tema só entra se a conferência dele a aprovou (``ok``/``aviso``), com a caixa da base e o hash do
  arquivo iguais aos gravados; sem ``conferencia.json`` o tema não entra (cai no próximo da cadeia).
- **Três camadas** (2026-12-02, design §12), cada uma com o seu tema: ``fundo`` (``ceu``), ``cenario`` (as 27
  peças, ou a ``estrutura-inteira`` no lugar de paredes, madeira, piso e viga) e ``graficos``
  (``molduras-inteira``, ``molduras-led``, ``placa``, ``musgo``). ``resolver(cfg)`` diz que arquivos montam a
  tela; o que ficar ``None`` é o ``.webp`` de hoje, e uma pilha incompleta vale ``None`` (o ``ambiente.webp``
  inteiro).
- **Fundo na luz em shader** (``santuario-luz``, só com ``[hud] luz = "gpu"``): a tabela ``[fundo]`` do
  ``tema.toml`` (``Fundo``) diz o que o shader põe no céu do tema, e ``ceu-profundidade.png`` (opcional)
  o que está perto.
- **Cenário inteiro** (SDD ``santuario-cenario-inteiro``): ``[cenario] inteiro = true`` no ``tema.toml`` faz a
  ``estrutura-inteira`` do tema tomar o lugar da pilha toda (nada das peças, do braseiro, das acesas nem da
  ``frente-cima``), com o ``por-cima`` próprio de cada piso (D10), o fundo dele (D7: ``[cenario] fundo``; com
  outro fundo fica o quarto) e a ``[geometria]`` do tema (``geometria_tema``, D8) na ``Montagem.geometria``.
  Só entra com a conferência aprovada (``conferencia.json``: a estrutura nas ``pecas`` e o ``cenario`` com os
  hashes da geometria e de cada ``por-cima``).
- **Config**: ``[hud] santuario_fundo``, ``santuario_cenario``, ``santuario_graficos``; ``santuario_tema``
  é o atalho
  das três. A escolha do menu da bandeja (``gravar_escolha``, D11) vale por cima delas, e
  ``MAGI_SANTUARIO_TEMA`` por
  cima de tudo. ``[hud.santuario_pecas]``: ``peça ou grupo = "tema"``.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import sys
import tomllib
from collections.abc import Collection
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

from wired import santuario_pecas_medidas as md
from wired import santuario_pontos as sp

log = logging.getLogger(__name__)

TELA = sp.QHD
BASE = "base"
PASTA_IMAGENS = Path(__file__).resolve().parent.parent / "images" / "santuario"
PASTA_BASE = PASTA_IMAGENS / "pecas"
PASTA_TEMAS_REPO = PASTA_IMAGENS / "temas"
ENV_TEMA = "MAGI_SANTUARIO_TEMA"
ENV_DIR = "MAGI_SANTUARIO_DIR"
ENV_ESCOLHA = "MAGI_SANTUARIO_ESCOLHA"
PLANOS = ("fundo", "atras", "frente", "molduras")
MODOS = ("travada", "livre", "mista")
#: peça livre (D3): cabe na caixa + ``FOLGA`` px, IoU ≥ ``IOU`` com a base, âncoras ± ``ANCORA`` px
LIVRE = {"folga": 4, "iou": 0.85, "ancora": 2}
#: luz (aviso, não falha): a luminância média dentro de ± 30% da base
LUZ_AVISO = 0.30
APROVADO = ("ok", "aviso")
_COR_OK = re.compile(r"^#[0-9a-fA-F]{6}$")
_NOME_OK = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")


# ---------------------------------------------------------------- a tabela


@dataclass(frozen=True)
class Ancora:
    """Um ponto, linha ou caixa funcional da peça. ``valor``: ``ponto`` (x, y); ``linha_y`` (y, x0, x1);
    ``linha_x`` (x, y0, y1); ``caixa`` (x, y, w, h). ``tol`` em px."""

    nome: str
    tipo: str
    valor: tuple
    tol: int = 2


@dataclass(frozen=True)
class Peca:
    nome: str
    ordem: int
    plano: str
    grupo: str | None
    modo: str
    caixa: tuple[int, int, int, int]
    ancoras: tuple[Ancora, ...] = ()
    viva: bool = False  # o santuário-vivo anima: sai da pilha parada e vira elemento no mesmo lugar
    elemento: bool = False  # já pinta fora da pilha (o braseiro da C3)
    partes: tuple[tuple[int, int, int, int], ...] = ()  # sub-caixas, quando a peça é espalhada


def _uniao(*cx: tuple) -> tuple[int, int, int, int]:
    x0 = min(c[0] for c in cx)
    y0 = min(c[1] for c in cx)
    x1 = max(c[0] + c[2] for c in cx)
    y1 = max(c[1] + c[3] for c in cx)
    return (x0, y0, x1 - x0, y1 - y0)


def _ponto(x: int, y: int) -> tuple[int, int, int, int]:
    return (x, y, 1, 1)


def _lanterna(nome: str, ordem: int) -> Peca:
    lt = sp.LANTERNAS[nome]
    gx, gy = md.LANTERNA_GANCHO[nome]
    return Peca(
        f"lanterna-{nome}",
        ordem,
        "atras",
        "lanternas",
        "livre",
        _uniao(lt["halo"], _ponto(gx, gy)),
        (
            Ancora("gancho", "ponto", (gx, gy)),
            Ancora("vidro", "caixa", lt["vidro"]),
            Ancora("chama", "ponto", lt["chama"]),
        ),
        viva=True,
    )


def _vaso(nome: str, ordem: int) -> Peca:
    v = sp.VASOS[nome]
    px, py = v["pe"]
    fx, _, fw, _ = v["folhas"]
    fundo = md.VASO_FUNDO[nome]
    return Peca(
        f"vaso-{nome}",
        ordem,
        "atras",
        "vasos",
        "livre",
        _uniao(v["folhas"], (fx, py, fw, fundo - py + 1)),
        (Ancora("pe", "ponto", (px, py)), Ancora("folhas", "caixa", v["folhas"], 4)),
        viva=True,
    )


def _tabela() -> tuple[Peca, ...]:
    (t0a, t0b), (t1a, t1b) = sp.ESCADA_TRILHOS
    bx0, bx1 = sp.LIMITES["baixo"]
    cx0, cx1 = sp.LIMITES["cima"]
    fx, fy = sp.FRENTE_CIMA_XY
    fw, _ = sp.FRENTE_CIMA_TAM
    gx, gy, gw, _ = sp.GUARDA_CORPO_BAIXO
    piso_x0, piso_x1 = md.PISO_BAIXO_X
    viga0, viga1 = md.VIGA_CIMA
    qx, qy, qw, _ = sp.QUIOSQUE
    bz = (*sp.BRASEIRO_XY, *sp.BRASEIRO_TAM)
    flores = (*sp.FLORES, sp.PLANTA_FLORIDA)
    lado = lambda y: (y, t0b + 1, t1a - 1)  # noqa: E731 — um degrau entre os trilhos

    pecas = [
        Peca("paredes", 1, "atras", "estrutura", "travada", (0, 0, *TELA)),
        Peca("madeira", 2, "atras", "estrutura", "travada", md.MADEIRA),
        Peca("escada-lateral", 3, "atras", "estrutura", "travada", md.ESCADA_LATERAL),
        Peca(
            "piso-baixo",
            4,
            "atras",
            "pisos",
            "travada",
            (
                piso_x0,
                md.PISO_BAIXO_FUNDO,
                piso_x1 - piso_x0 + 1,
                md.PISO_BAIXO_FRENTE - md.PISO_BAIXO_FUNDO + 1,
            ),
            (
                Ancora("pes", "linha_y", (sp.PISO_BAIXO, bx0, bx1)),
                Ancora("fundo", "linha_y", (md.PISO_BAIXO_FUNDO, bx0, bx1), 3),
                Ancora("frente", "linha_y", (md.PISO_BAIXO_FRENTE, bx0, bx1), 3),
            ),
        ),
        Peca(
            "guarda-corpo-baixo",
            5,
            "atras",
            "guarda-corpos",
            "livre",
            (gx, gy, gw, md.PISO_BAIXO_FUNDO - gy + 1),
            (
                Ancora("topo", "linha_y", (md.GUARDA_BAIXO_TOPO, bx0, bx1), 3),
                Ancora("pe", "linha_y", (md.PISO_BAIXO_FUNDO, bx0, bx1), 3),
            ),
        ),
        Peca(
            "escada",
            6,
            "atras",
            None,
            "travada",
            (t0a - 2, sp.ESCADA_TOPO - 4, t1b - t0a + 5, sp.ESCADA_PE - sp.ESCADA_TOPO + 6),
            (
                Ancora(
                    "trilho-esq", "caixa", (t0a, sp.ESCADA_TOPO, t0b - t0a + 1, sp.ESCADA_PE - sp.ESCADA_TOPO)
                ),
                Ancora(
                    "trilho-dir", "caixa", (t1a, sp.ESCADA_TOPO, t1b - t1a + 1, sp.ESCADA_PE - sp.ESCADA_TOPO)
                ),
                *(Ancora(f"degrau-{i}", "linha_y", lado(y)) for i, y in enumerate(md.ESCADA_DEGRAUS)),
                Ancora("pe", "linha_y", lado(sp.ESCADA_PE)),
            ),
        ),
        Peca(
            "viga-cima",
            7,
            "frente",
            "pisos",
            "travada",
            (fx, viga0, fw, viga1 - viga0),
            (Ancora("faixa", "caixa", (cx0, 545, cx1 - cx0, viga1 - 545), 0),),
        ),
        Peca(
            "guarda-corpo-cima",
            8,
            "frente",
            "guarda-corpos",
            "livre",
            (fx, fy + 10, fw, md.GUARDA_CIMA_BASE - fy - 10),
            (
                Ancora("topo", "linha_y", (md.GUARDA_CIMA_TOPO, cx0, cx1), 3),
                Ancora("base", "linha_y", (md.GUARDA_CIMA_BASE, cx0, cx1), 3),
            ),
        ),
        Peca(
            "vasinhos",
            9,
            "frente",
            "vasos",
            "livre",
            _uniao(*md.VASINHOS),
            tuple(Ancora(f"vasinho-{i}", "caixa", c, 4) for i, c in enumerate(md.VASINHOS)),
            partes=md.VASINHOS,
        ),
        Peca(
            "correntes",
            10,
            "atras",
            "decoracao",
            "livre",
            _uniao(*md.CORRENTES),
            (
                Ancora(
                    "placa",
                    "linha_y",
                    (md.PLACA_ANTIGA[1], md.CORRENTES[0][0], md.CORRENTES[-1][0] + md.CORRENTES[-1][2] - 1),
                ),
            ),
            partes=md.CORRENTES,
        ),
        Peca(
            "estandarte",
            11,
            "atras",
            "decoracao",
            "livre",
            sp.ESTANDARTE_CAIXA,
            (
                Ancora(
                    "barra",
                    "linha_y",
                    (
                        sp.ESTANDARTE_CAIXA[1],
                        sp.ESTANDARTE_CAIXA[0],
                        sp.ESTANDARTE_CAIXA[0] + sp.ESTANDARTE_CAIXA[2] - 1,
                    ),
                ),
            ),
            viva=True,
        ),
        *(_lanterna(n, 12 + i) for i, n in enumerate(sp.LANTERNAS)),
        *(_vaso(n, 18 + i) for i, n in enumerate(sp.VASOS)),
        Peca(
            "quiosque",
            23,
            "atras",
            None,
            "mista",
            _uniao(sp.QUIOSQUE_TELA, (qx, qy, qw, md.QUIOSQUE_PE - qy + 1)),
            (
                Ancora("tela", "caixa", sp.QUIOSQUE_TELA),
                Ancora("pe", "linha_y", (md.QUIOSQUE_PE, qx, qx + qw - 1)),
                Ancora("digitar", "ponto", (sp.PONTOS["terminal"][0], sum(m[1] for m in md.MAOS_PC) // 2), 3),
            ),
            viva=True,
        ),
        Peca(
            "sakura",
            24,
            "atras",
            "decoracao",
            "livre",
            md.SAKURA,
            (Ancora("copa", "caixa", sp.SAKURA_COPA, 4),),
            viva=True,
        ),
        Peca("trepadeiras", 25, "atras", "decoracao", "livre", md.TREPADEIRAS),
        Peca(
            "flores",
            26,
            "atras",
            "decoracao",
            "livre",
            _uniao(*flores),
            tuple(Ancora(f"cacho-{i}", "caixa", c, 4) for i, c in enumerate(flores)),
            viva=True,
            partes=flores,
        ),
        Peca(
            "braseiro",
            27,
            "frente",
            None,
            "travada",
            bz,
            (
                Ancora("borda", "linha_y", (sp.BRASEIRO_BORDA_Y, bz[0], bz[0] + bz[2] - 1)),
                Ancora("chama", "ponto", sp.BRASEIRO_CHAMA),
            ),
            elemento=True,
        ),
    ]
    return tuple(pecas)


PECAS: tuple[Peca, ...] = _tabela()
PECAS_MOLDURAS: tuple[Peca, ...] = (
    Peca("placa", 1, "molduras", "molduras", "travada", md.PLACA_ANTIGA,
         (Ancora("placa", "caixa", md.PLACA_ANTIGA),)),
    Peca("musgo", 2, "molduras", "molduras", "livre", _uniao(*sp.MUSGO), partes=sp.MUSGO),
)
#: peças de tela inteira (2026-12-02): o céu, as molduras e a varanda vazia numa peça só
CEU, ESTRUTURA, MOLDURAS = "ceu", "estrutura-inteira", "molduras-inteira"
#: (§12.7) a fita de LED das molduras do tema, só a luz, com alfa: a tela a pinta por cima delas, com o pulso
LED = "molduras-led"
CEUS_LUZ = ("ceu-dia", "ceu-tarde")  # com o ``ceu`` (a noite), os três do tema; os dois ou nenhum
CEU_PROF = "ceu-profundidade"  # em cinza, preto = longe; só a luz em shader usa
#: (§10 da santuario-luz) o fundo em planos, por cima do ``ceu``: o longe e o perto, com alfa, cada um nas
#: três horas ou só na noite (sem o sufixo); a hora que falta usa a da noite
CEUS_PLANOS = tuple(f"ceu-{p}{h}" for p in ("longe", "perto") for h in ("", "-dia", "-tarde"))
PECAS_INTEIRAS: tuple[Peca, ...] = (
    Peca(CEU, 0, "fundo", None, "travada", (0, 0, *TELA)),
    *(Peca(n, 0, "fundo", None, "travada", (0, 0, *TELA)) for n in (*CEUS_LUZ, CEU_PROF, *CEUS_PLANOS)),
    Peca(ESTRUTURA, 0, "atras", None, "livre", (0, 0, *TELA)),
    Peca(MOLDURAS, 0, "molduras", None, "livre", (0, 0, *TELA)),
    Peca(LED, 0, "molduras", None, "livre", (0, 0, *TELA)),
)
#: a lanterna acesa (só o vidro dela é usado), na caixa da apagada
PECAS_ACESAS: tuple[Peca, ...] = tuple(
    Peca(f"{p.nome}-acesa", 0, "atras", None, "livre", p.caixa) for p in PECAS if p.grupo == "lanternas")
#: o que a ``estrutura-inteira`` já traz pintado
ESTRUTURA_COBRE = ("paredes", "madeira", "piso-baixo", "viga-cima")
#: (2026-12-03) a placa do momento dela saiu do quarto, e com ela as correntes: um tema ou uma config que
#: ainda as traga continua valendo, e elas só não são pintadas
APOSENTADAS = ("placa", "correntes")
#: sem elas a pilha não fica com buraco (as heras são da D7; a escada lateral fica atrás do card da rádio)
OPCIONAIS = ("trepadeiras", "escada-lateral")
#: nome do arquivo na pasta da arte → peça (``estrutura`` e ``molduras`` são nomes de grupo)
APELIDOS = {"estrutura": ESTRUTURA, "molduras": MOLDURAS}
CAMADAS = ("fundo", "cenario", "graficos")
POR_NOME: dict[str, Peca] = {p.nome: p for p in PECAS + PECAS_MOLDURAS + PECAS_INTEIRAS + PECAS_ACESAS}


def camada_da(peca: str) -> str:
    """A camada (``CAMADAS``) da peça: cada uma tem o seu tema."""
    plano = POR_NOME[peca].plano
    return {"fundo": "fundo", "molduras": "graficos"}.get(plano, "cenario")


GRUPOS: dict[str, tuple[str, ...]] = {}
for _p in PECAS + PECAS_MOLDURAS:
    if _p.grupo:
        GRUPOS.setdefault(_p.grupo, ())
        GRUPOS[_p.grupo] += (_p.nome,)
del _p
#: as peças que a ``FRENTE_CIMA`` (790–2005 × 430–585) recorta da pilha: cobrem a Condessa lá em cima
NA_FRENTE_CIMA = ("viga-cima", "guarda-corpo-cima", "vasinhos")
#: a pilha parada quando o santuário-vivo anima (sem as vivas: o fundo limpo aparece)
PILHA_PARADA = tuple(p.nome for p in PECAS if not p.viva and not p.elemento)


# ---------------------------------------------------------------- temas


class Plano(NamedTuple):
    """``[fundo.longe]`` e ``[fundo.perto]``: onde o plano fica (0 = o céu, 0,28 = o mais perto que um fundo
    chega), a névoa por cima dele (0 a 1) e o desfoque (px). Só a profundidade (§10) usa."""

    profundidade: float
    nevoa: float
    foco: float


class Falha(NamedTuple):
    """(2026-12-10) ``[fundo.falha]``: o neon da própria arte falha de vez em quando (só na GPU,
    ``santuario_neon``). ``cidade`` e ``casa``: segundos entre uma falha e outra (o menor e o maior;
    ``[0, 0]`` desliga), nos tubos achados nos planos longe e perto e nos do apartamento. ``tubos``: onde
    ficam os do apartamento (``[x, y, w, h]`` px QHD, um circuito por caixa: o que brilha nela falha
    junto)."""

    cidade: tuple[float, float] = (8.0, 22.0)
    casa: tuple[float, float] = (70.0, 180.0)
    tubos: tuple[tuple[int, int, int, int], ...] = ()


def _ler_falha(bruto: dict, tema: str) -> Falha:
    out = Falha()._asdict()

    def num(v) -> bool:
        return isinstance(v, (int, float)) and not isinstance(v, bool)

    for k, v in bruto.items():
        if k in ("cidade", "casa") and isinstance(v, list) and len(v) == 2 and all(num(x) for x in v) \
                and 0 <= v[0] <= v[1]:
            out[k] = (float(v[0]), float(v[1]))
        elif k == "tubos" and isinstance(v, list) and all(
                isinstance(t, list) and len(t) == 4 and all(isinstance(x, int) and x >= 0 for x in t)
                and t[2] > 0 and t[3] > 0 for t in v):
            out[k] = tuple(tuple(t) for t in v)
        else:
            log.warning("tema %s: [fundo.falha] %s = %r ignorado (cidade e casa: [menor, maior] em segundos; "
                        "tubos: [[x, y, w, h], ...])", tema, k, v)
    return Falha(**out)


class Fundo(NamedTuple):
    """``[fundo]`` do ``tema.toml``: o que a luz em shader põe no céu do tema. Sem a chave, o padrão daqui."""

    chuva: bool = True  # chove aqui quando o clima manda (gotas, piso molhado, trovoada)
    nuvens: bool = True  # as nuvens da chuva passam na abertura de cima
    nevoa: bool = True  # a névoa rente ao horizonte
    sol: bool = False  # desenha o sol de dia e de tarde (a arte do tema não tem um)
    lua: bool = False  # desenha a lua do quarto de sempre, de noite
    # (2026-12-09) os planos em pixel art, só na GPU: sem borrão (o longe em células da grade, o perto
    # nítido), a névoa na cor do céu atrás (o contraste cai com a distância) e a chuva em riscos na grade
    nitido: bool = False
    # (2026-12-10) a cidade de neon de noite: a névoa escura, e a névoa, a noite e a chuva só no que não brilha
    neon: bool = False
    # (2026-12-10) quando chove, gotas grudam no vidro das janelas e escorrem (só na GPU, no passe do fim)
    vidro_molhado: bool = False
    longe: Plano = Plano(0.10, 0.42, 2.2)
    perto: Plano = Plano(0.28, 0.10, 0.6)
    falha: Falha | None = None  # ``[fundo.falha]``: o neon da arte falhando (sem a tabela, não falha)
    animados: tuple = ()  # ``[[fundo.animado]]``: hologramas, telão e veículos (``santuario_animados``)


def _ler_plano(bruto: dict, padrao: Plano, tema: str, nome: str) -> Plano:
    out = padrao._asdict()
    for k, v in bruto.items():
        limite = {"profundidade": 0.28, "nevoa": 1.0, "foco": 6.0}.get(k)
        numero = isinstance(v, (int, float)) and not isinstance(v, bool)
        if limite is not None and numero and 0 <= v <= limite:
            out[k] = float(v)
        else:
            log.warning("tema %s: [fundo.%s] %s = %r ignorado (profundidade 0 a 0,28, nevoa 0 a 1, "
                        "foco 0 a 6)", tema, nome, k, v)
    return Plano(**out)


def ler_fundo(bruto: object, tema: str = "") -> Fundo:
    out = {}
    for k, v in bruto.items() if isinstance(bruto, dict) else ():
        if k == "animado":
            if "PySide6.QtGui" not in sys.modules:
                continue  # o núcleo (sem Qt) só lista os temas: os animados são do HUD e puxariam o Qt
            from . import santuario_animados

            out["animados"] = santuario_animados.ler(bruto, tema)
        elif k in ("longe", "perto") and isinstance(v, dict):
            out[k] = _ler_plano(v, Fundo._field_defaults[k], tema, k)
        elif k == "falha" and isinstance(v, dict):
            out[k] = _ler_falha(v, tema)
        elif k in Fundo._fields and k not in ("longe", "perto", "animados", "falha") and isinstance(v, bool):
            out[k] = v
        else:
            log.warning("tema %s: [fundo] %s = %r ignorado (as chaves são %s, true ou false)", tema, k, v,
                        ", ".join(Fundo._fields))
    return Fundo(**out)


class PorCima(NamedTuple):
    """(D10) O que fica na frente de quem está num piso: o arquivo do tema e o canto dele (px QHD)."""

    piso: str
    arquivo: str
    x: int = 0
    y: int = 0


class Cenario(NamedTuple):
    """``[cenario]`` do ``tema.toml`` (cenário inteiro). ``bruto``: a tabela inteira (os elementos e as luzes
    são lidos por quem os usa)."""

    inteiro: bool = False
    fundo: str = ""  # (D7) o tema do fundo com que ele monta; vazio = o próprio tema
    por_cima: tuple[PorCima, ...] = ()
    bruto: dict = {}


def ler_cenario(bruto: object, tema: str = "") -> Cenario | None:
    """``[cenario]`` do tema, ou ``None`` sem a tabela. Valores estranhos ficam de fora com aviso."""
    if not isinstance(bruto, dict):
        return None
    pcs = []
    for piso, v in (bruto.get("por_cima") or {}).items() if isinstance(bruto.get("por_cima"), dict) else ():
        if isinstance(v, str):
            v = {"arquivo": v}
        ok = isinstance(v, dict) and isinstance(v.get("arquivo"), str) and all(
            isinstance(v.get(k, 0), int) and not isinstance(v.get(k, 0), bool) for k in ("x", "y"))
        arq = v.get("arquivo", "") if ok else ""
        if not ok or not arq.endswith(".png") or "/" in arq or ".." in arq:
            log.warning("tema %s: [cenario.por_cima] %s = %r ignorado (arquivo .png na pasta, x e y)", tema,
                        piso, v)
            continue
        pcs.append(PorCima(str(piso), arq, int(v.get("x", 0)), int(v.get("y", 0))))
    fundo = bruto.get("fundo", "")
    if not (fundo == "" or nome_valido(fundo)):
        log.warning("tema %s: [cenario] fundo = %r inválido: o do próprio tema", tema, fundo)
        fundo = ""
    return Cenario(bruto.get("inteiro") is True, fundo or tema, tuple(pcs), dict(bruto))


QUANDO = ("sempre", "noite")   # e "rotina:<nome>" (o elemento acende com ela na rotina) e "vezes:…"
#: ``longe``: no plano longe do fundo, atrás da estrutura e do plano perto (só aparece nos vãos)
PLANOS_ELEMENTO = ("atras", "frente", "longe")
#: ``vezes:<fora>/<dentro>``, cada um ``a-b`` em segundos: às vezes, sorteado (apagado de a a b s, aceso de
#: a a b s), como um baú que espia de vez em quando
_VEZES = re.compile(r"^vezes:(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)/(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)$")


def ler_vezes(q: object) -> tuple[tuple[float, float], tuple[float, float]] | None:
    """``"vezes:60-180/4-8"`` → ((60, 180), (4, 8)); ``None`` se não for um ``vezes`` válido (0 < a ≤ b)."""
    m = _VEZES.match(q) if isinstance(q, str) else None
    if m is None:
        return None
    a, b, c, d = (float(v) for v in m.groups())
    return ((a, b), (c, d)) if 0 < a <= b and 0 < c <= d else None


def _quando_ok(q: object) -> bool:
    return q in QUANDO or ler_vezes(q) is not None or (
        isinstance(q, str) and q.startswith("rotina:") and "|" not in q)


class ElementoTema(NamedTuple):
    """(I7) ``[[cenario.elemento]]``: uma peça própria do cenário inteiro, animada pelo HUD. ``folha``: o PNG
    (quadros na horizontal) com o ``.json`` ao lado (tags ``apagada``/``acender``/``acesa``/``apagar``, ou só
    ``parada``); ``caixa``: onde ela cola (px QHD); ``quando``: ``sempre``, ``noite`` ou ``rotina:<nome>``, ou
    uma lista deles (I10: a lareira holo na noite **e** no chá), guardada com ``|``, ou
    ``vezes:<fora>/<dentro>`` (às vezes, sorteado). ``plano``: ``atras`` (antes dela), ``frente`` (depois) ou
    ``longe`` (no plano longe: recortado pela estrutura e pelo plano perto). ``tcham``: as estrelinhas no fim
    do ``acender`` (``false``: só ao surgir, como um baú que espia; o tcham de quando o tema entra fica)."""

    nome: str
    folha: Path
    caixa: tuple[int, int, int, int]
    plano: str = "atras"
    quando: str = "sempre"
    tcham: bool = True


class LuzTema(NamedTuple):
    """(I7) ``[[cenario.luz]]``: uma lâmpada do tema (px QHD). ``elemento``: acende e apaga com ele (o tcham
    dele); sem ele, com a noite (as lanternas do quarto)."""

    nome: str
    x: int
    y: int
    raio: int = 140
    cor: str = "#ffc870"
    elemento: str = ""


def _int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def ler_elementos(bruto: object, pasta: Path, tema: str = "") -> tuple[ElementoTema, ...]:
    """Os ``[[cenario.elemento]]`` válidos (os estranhos ficam de fora, com aviso). A folha mora na pasta do
    tema (uma subpasta no máximo, nada de ``..``)."""
    out = []
    for e in bruto if isinstance(bruto, list) else ():
        ok = isinstance(e, dict) and nome_valido(e.get("nome")) and isinstance(e.get("folha"), str)
        caixa = e.get("caixa") if ok else None
        ok = ok and isinstance(caixa, list) and len(caixa) == 4 and all(_int(c) for c in caixa)
        folha = e.get("folha", "") if ok else ""
        quando = e.get("quando", "sempre") if ok else ""
        partes = quando if isinstance(quando, list) and quando else [quando]
        ok = ok and folha.endswith(".png") and ".." not in folha and folha.count("/") <= 1 \
            and not folha.startswith("/") and e.get("plano", "atras") in PLANOS_ELEMENTO \
            and all(_quando_ok(q) for q in partes) and isinstance(e.get("tcham", True), bool)
        quando = "|".join(partes) if ok else quando
        if not ok:
            log.warning("tema %s: [[cenario.elemento]] %r ignorado", tema, e)
            continue
        out.append(ElementoTema(e["nome"], (pasta / folha).absolute(), tuple(caixa), e.get("plano", "atras"),
                                quando, e.get("tcham", True)))
    return tuple(out)


def ler_luzes(bruto: object, tema: str = "") -> tuple[LuzTema, ...]:
    out = []
    for v in bruto if isinstance(bruto, list) else ():
        ok = isinstance(v, dict) and all(_int(v.get(k)) for k in ("x", "y")) \
            and _int(v.get("raio", 140)) and 0 < v.get("raio", 140) <= 600 \
            and _COR_OK.match(str(v.get("cor", "#ffc870"))) is not None \
            and isinstance(v.get("elemento", ""), str)
        if not ok:
            log.warning("tema %s: [[cenario.luz]] %r ignorada", tema, v)
            continue
        out.append(LuzTema(str(v.get("nome", "")), v["x"], v["y"], v.get("raio", 140),
                           v.get("cor", "#ffc870"), v.get("elemento", "")))
    return tuple(out)


class VooTema(NamedTuple):
    """``[[cenario.voo]]``: o que passa voando ao longe, no céu do cenário inteiro, de vez em quando (um
    bando, um balão). ``folha``: os quadros na horizontal com o ``.json`` ao lado (o bater de asas, em laço;
    a arte olha para a DIREITA e, indo para a esquerda, vira). ``grupo``: os voos do mesmo grupo dividem o
    céu (passa um de cada vez, sorteado, a cada ``[cenario.voos]`` ``<grupo> = [a, b]`` s). ``altura``: a
    faixa (y px QHD) por onde passa o meio dele; ``travessia``: quantos s ele leva para cruzar; ``onda``: o
    sobe e desce da trajetória (amplitude px, período s; ``[0, 0]`` = reto). O resto é para dar movimento,
    bem de leve: ``bate`` (px): o corpo sobe e desce com o bater de asas (o laço da folha); ``balanco``
    (graus, período s): balança devagar, como um balão; ``rastro`` (``{ cor = "#rrggbb", vida = s }``):
    deixa brilhos para trás, que somem em ``vida`` s (``None``: sem)."""

    nome: str
    grupo: str
    folha: Path
    altura: tuple[int, int]
    travessia: tuple[float, float]
    onda: tuple[float, float] = (0.0, 0.0)
    bate: float = 0.0
    balanco: tuple[float, float] = (0.0, 0.0)
    rastro: tuple[str, float] | None = None


#: o máximo do sobe e desce com as asas (px) e do balanço (graus): é para ser de leve
BATE_MAX = 8.0
BALANCO_MAX = 10.0
RASTRO_VIDA_MAX = 3.0


def _rastro(v: object) -> tuple[str, float] | None:
    """``{ cor = "#rrggbb", vida = s }`` (0 < vida ≤ ``RASTRO_VIDA_MAX``; sem ela, 0,6 s) → (cor, vida)."""
    if not isinstance(v, dict) or not _COR_OK.match(str(v.get("cor", ""))):
        return None
    vida = v.get("vida", 0.6)
    if not isinstance(vida, int | float) or isinstance(vida, bool) or not 0 < vida <= RASTRO_VIDA_MAX:
        return None
    return str(v["cor"]), float(vida)


def _par(v, inteiro: bool = False, ordem: bool = True) -> tuple | None:
    """``[a, b]`` com a, b ≥ 0 (e a ≤ b, com ``ordem``; inteiros, com ``inteiro``) → (a, b); senão
    ``None``."""
    ok = isinstance(v, list) and len(v) == 2 and all(
        _int(x) if inteiro else (isinstance(x, int | float) and not isinstance(x, bool)) for x in v)
    return (v[0], v[1]) if ok and min(v) >= 0 and (not ordem or v[0] <= v[1]) else None


def ler_voos(bruto: object, grupos: object, pasta: Path,
             tema: str = "") -> tuple[tuple[VooTema, ...], tuple[tuple[str, tuple[float, float]], ...]]:
    """Os ``[[cenario.voo]]`` válidos e os intervalos dos grupos usados (``[cenario.voos]``: grupo → [a, b] s,
    0 < a ≤ b). Um voo estranho, ou de um grupo sem intervalo, fica de fora com aviso. A folha mora na pasta
    do tema (uma subpasta no máximo, nada de ``..``)."""
    inter = {}
    for g, v in grupos.items() if isinstance(grupos, dict) else ():
        par = _par(v)
        if nome_valido(g) and par is not None and par[0] > 0:
            inter[g] = (float(par[0]), float(par[1]))
        else:
            log.warning("tema %s: [cenario.voos] %s = %r ignorado (o intervalo é [a, b] s, 0 < a ≤ b)", tema,
                        g, v)
    out = []
    for e in bruto if isinstance(bruto, list) else ():
        ok = isinstance(e, dict) and nome_valido(e.get("nome")) and isinstance(e.get("folha"), str)
        folha = e.get("folha", "") if ok else ""
        alt = _par(e.get("altura"), inteiro=True) if ok else None
        trav = _par(e.get("travessia")) if ok else None
        onda = _par(e.get("onda", [0, 0]), ordem=False) if ok else None
        bate = e.get("bate", 0) if ok else None
        bal = _par(e.get("balanco", [0, 0]), ordem=False) if ok else None
        rastro = _rastro(e.get("rastro")) if ok and "rastro" in e else None
        ok = ok and folha.endswith(".png") and ".." not in folha and folha.count("/") <= 1 \
            and not folha.startswith("/") and e.get("grupo") in inter and alt is not None \
            and trav is not None and trav[0] > 0 and onda is not None \
            and isinstance(bate, int | float) and not isinstance(bate, bool) and 0 <= bate <= BATE_MAX \
            and bal is not None and bal[0] <= BALANCO_MAX and (bal[0] == 0 or bal[1] > 0) \
            and ("rastro" not in e or rastro is not None)
        if not ok:
            log.warning("tema %s: [[cenario.voo]] %r ignorado", tema, e)
            continue
        out.append(VooTema(e["nome"], e["grupo"], (pasta / folha).absolute(), (int(alt[0]), int(alt[1])),
                           (float(trav[0]), float(trav[1])), (float(onda[0]), float(onda[1])), float(bate),
                           (float(bal[0]), float(bal[1])), rastro))
    usados = {v.grupo for v in out}
    return tuple(out), tuple(sorted((g, i) for g, i in inter.items() if g in usados))


@dataclass
class Tema:
    nome: str
    pasta: Path
    herda: str | None = BASE
    descricao: str = ""
    origem: str = ""
    luz: str = ""  # a cor das lâmpadas ("#rrggbb"): as peças vêm apagadas e o HUD acende
    conferencia: dict[str, dict] | None = None  # peça → {"resultado", "sha256", "caixa"}; None = sem
    fundo: Fundo = Fundo()
    cenario: Cenario | None = None  # (cenário inteiro) ``[cenario]``
    geometria: dict | None = None  # ``[geometria]`` (px QHD, ``geometria_tema``)
    vagas: tuple = ()  # ``[[vaga]]``
    conf_cenario: dict | None = None  # o ``cenario`` do ``conferencia.json``


def nome_valido(nome: object) -> bool:
    """Nomes de tema e de peça: minúsculas, dígitos, ``-`` e ``_`` (nada de caminho)."""
    return isinstance(nome, str) and bool(_NOME_OK.match(nome))


def pastas_temas() -> list[Path]:
    """Onde procurar os temas, em ordem: fora do repo (``MAGI_SANTUARIO_DIR``), depois o repo."""
    raiz = os.environ.get(ENV_DIR)
    fora = Path(raiz).expanduser() if raiz else Path.home() / ".local" / "share" / "magi" / "santuario"
    return [fora / "temas", PASTA_TEMAS_REPO]


def _ler_conferencia_json(pasta: Path) -> dict | None:
    try:
        bruto = json.loads((pasta / "conferencia.json").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return bruto if isinstance(bruto, dict) else None


def ler_conferencia_cenario(pasta: Path) -> dict | None:
    """(cenário inteiro) O ``cenario`` do ``conferencia.json``: ``resultado``, o hash da ``geometria`` e os de
    cada ``por_cima`` (piso → {``sha256``, ``caixa``}). ``None`` sem ele."""
    bruto = _ler_conferencia_json(pasta)
    c = bruto.get("cenario") if bruto is not None else None
    return c if isinstance(c, dict) else None


def ler_conferencia(pasta: Path) -> dict[str, dict] | None:
    """O ``conferencia.json`` do tema (``{"pecas": {peça: {...}}}``); ausente ou ilegível → None."""
    try:
        bruto = json.loads((pasta / "conferencia.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        log.warning("conferencia.json ilegível em %s (%s): o tema não entra", pasta, e)
        return None
    pecas = bruto.get("pecas") if isinstance(bruto, dict) else None
    return {k: v for k, v in pecas.items() if isinstance(v, dict)} if isinstance(pecas, dict) else None


def _vagas(v: object) -> tuple:
    return tuple(x for x in v if isinstance(x, dict)) if isinstance(v, list) else ()


def carregar_tema(nome: str, pastas: list[Path] | None = None) -> Tema | None:
    """O tema ``nome``: a base sempre existe; os outros pelo ``tema.toml`` na 1ª pasta que o tiver."""
    if nome == BASE:
        return Tema(BASE, PASTA_BASE, herda=None, descricao="o quarto original, partido em peças")
    if not nome_valido(nome):
        return None
    for raiz in pastas if pastas is not None else pastas_temas():
        pasta = raiz / nome
        try:
            bruto = tomllib.loads((pasta / "tema.toml").read_text(encoding="utf-8"))
        except FileNotFoundError:
            continue
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
            log.warning("tema.toml ilegível em %s (%s)", pasta, e)
            continue
        herda = bruto.get("herda", BASE)
        if not nome_valido(herda) or herda == nome:
            herda = BASE
        return Tema(
            nome,
            pasta,
            herda,
            str(bruto.get("descricao", "")),
            str(bruto.get("origem", "")),
            luz if _COR_OK.match(luz := str(bruto.get("luz", ""))) else "",
            ler_conferencia(pasta),
            ler_fundo(bruto.get("fundo"), nome),
            ler_cenario(bruto.get("cenario"), nome),
            bruto.get("geometria") if isinstance(bruto.get("geometria"), dict) else None,
            _vagas(bruto.get("vaga")),
            ler_conferencia_cenario(pasta),
        )
    return None


def cadeia_temas(tema: str, pastas: list[Path] | None = None) -> list[str]:
    """O tema e os que ele herda, até a base (sem ciclo; um nome desconhecido some da cadeia)."""
    out: list[str] = []
    atual: str | None = tema
    while atual and atual != BASE and atual not in out:
        t = carregar_tema(atual, pastas)
        if t is None:
            log.warning("tema %r não encontrado: segue para a base", atual)
            break
        out.append(atual)
        atual = t.herda
    return out + [BASE]


def _sha256(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def tamanho_png(caminho: Path) -> tuple[int, int] | None:
    """(largura, altura) pelo cabeçalho do PNG, sem decodificar; None se não é PNG."""
    try:
        with caminho.open("rb") as f:
            cab = f.read(24)
    except OSError:
        return None
    if len(cab) < 24 or cab[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return int.from_bytes(cab[16:20], "big"), int.from_bytes(cab[20:24], "big")


def peca_aprovada(
    tema: Tema, peca: str, conferir_hash: bool = True, conferir_tamanho: bool = False
) -> Path | None:
    """O PNG da ``peca`` no ``tema`` se a conferência aprovou, com a mesma caixa e o mesmo hash; senão None.
    A base não tem conferência: vale o arquivo de ``pecas/``."""
    caminho = tema.pasta / f"{peca}.png"
    caixa = POR_NOME[peca].caixa
    if tema.nome == BASE:
        return caminho
    if not caminho.is_file():
        return None
    if conferir_tamanho and tamanho_png(caminho) != caixa[2:]:
        log.warning("tema %s: %s.png tem %s, a caixa é %s: recusada", tema.nome, peca, tamanho_png(caminho),
                    caixa[2:])
        return None
    conf = (tema.conferencia or {}).get(peca)
    if not conf or conf.get("resultado") not in APROVADO:
        log.warning("tema %s: %s.png sem conferência aprovada: fica de fora", tema.nome, peca)
        return None
    if tuple(conf.get("caixa") or ()) != caixa:
        log.warning("tema %s: %s.png conferida com outra caixa: fica de fora", tema.nome, peca)
        return None
    if conferir_hash and conf.get("sha256") != _sha256(caminho):
        log.warning("peça %s do tema %s mudou depois da conferência: cai na base", peca, tema.nome)
        return None
    return caminho


@dataclass(frozen=True)
class Escolha:
    peca: str
    tema: str
    caminho: Path


@dataclass
class ConfigPecas:
    tema: str = BASE
    trocas: dict[str, str] = field(default_factory=dict)  # peça ou grupo → tema
    fundo: str | None = None  # o tema da camada; None = o ``tema``
    cenario: str | None = None
    graficos: str | None = None

    def da_camada(self, camada: str) -> str:
        return getattr(self, camada) or self.tema


def cadeia_peca(peca: str, cfg: ConfigPecas, pastas: list[Path] | None = None) -> list[str]:
    """Os temas a tentar para a ``peca``: troca da peça → troca do grupo → tema → herda → … → base."""
    p = POR_NOME[peca]
    out: list[str] = []
    for nome in (cfg.trocas.get(peca), cfg.trocas.get(p.grupo) if p.grupo else None,
                 cfg.da_camada(camada_da(peca))):
        if not nome:
            continue
        if nome == BASE:  # trocar para a base corta a cadeia ali
            break
        out += [t for t in cadeia_temas(nome, pastas) if t != BASE and t not in out]
    return out + [BASE]


def escolher(
    peca: str, cfg: ConfigPecas, pastas: list[Path] | None = None, conferir_hash: bool = True,
    conferir_tamanho: bool = False,
) -> Escolha:
    """De onde vem a ``peca``: o 1º tema da cadeia que a tem aprovada; no fim, a base."""
    cache: dict[str, Tema | None] = {}
    for nome in cadeia_peca(peca, cfg, pastas):
        if nome not in cache:
            cache[nome] = carregar_tema(nome, pastas)
        t = cache[nome]
        caminho = peca_aprovada(t, peca, conferir_hash, conferir_tamanho) if t is not None else None
        if caminho is not None:
            return Escolha(peca, nome, caminho)
    return Escolha(peca, BASE, PASTA_BASE / f"{peca}.png")


def montar(
    cfg: ConfigPecas, pastas: list[Path] | None = None, conferir_hash: bool = True
) -> dict[str, Escolha]:
    """A escolha de todas as peças (ambiente e molduras) para a config."""
    return {p.nome: escolher(p.nome, cfg, pastas, conferir_hash) for p in PECAS + PECAS_MOLDURAS}


@dataclass(frozen=True)
class Arte:
    """Um arquivo da montagem: a peça, onde está e onde cola (px QHD). O ``mtime`` distingue a arte
    refeita."""

    peca: str
    caminho: Path
    caixa: tuple[int, int, int, int]
    mtime: int


@dataclass(frozen=True)
class Montagem:
    """O que monta a tela. ``None`` (ou vazio) = o arquivo de hoje."""

    ceu: Arte | None = None
    pilha: tuple[Arte, ...] | None = None
    molduras: Arte | None = None
    enfeites: tuple[Arte, ...] = ()
    braseiro: Arte | None = None
    ceus: tuple[Arte, ...] = ()  # dia e entardecer (o ``ceu`` é a noite)
    luz: str = ""  # a cor das lâmpadas; vazio = a luz está pintada na arte
    acesas: tuple[Arte, ...] = ()
    ceu_prof: Arte | None = None  # só a luz em shader usa estes dois; sem ``ceu`` do tema são ``None``
    fundo: Fundo | None = None
    planos: tuple[Arte | None, ...] = ()  # na ordem de ``CEUS_PLANOS``; vazio = o fundo é uma imagem só
    led: Arte | None = None  # (§12.7) a fita de LED das molduras do tema; só com as molduras do mesmo tema
    pasta_fundo: Path | None = None  # a pasta do tema do céu (a arte dos ``fundo.animados`` mora nela)
    #: (cenário inteiro) a estrutura do tema é a pilha toda; a geometria dele (``None`` = a do quarto); os
    #: ``por-cima`` de cada piso (D10); os elementos e as luzes do tema (I7); a pasta do tema do cenário
    inteiro: bool = False
    geometria: object | None = None
    por_cima: tuple[Arte, ...] = ()
    elementos: tuple = ()
    luzes: tuple = ()
    pasta_cenario: Path | None = None
    #: os ``[[cenario.voo]]`` conferidos e os intervalos dos grupos deles (``ler_voos``)
    voos: tuple = ()
    grupos_voo: tuple = ()
    #: (netrunner) as poses do tema (``pose_tema.PoseTema``): só as conferidas pela T1
    poses: tuple = ()

    def plano(self, nome: str, hora: int) -> Arte | None:
        """O plano ``nome`` (``"longe"`` ou ``"perto"``) na hora (0 dia, 1 tarde, 2 noite; a que falta é a
        da noite)."""
        if not self.planos:
            return None
        base = CEUS_PLANOS.index(f"ceu-{nome}")
        return (self.planos[base + 1 + hora] if hora < 2 else None) or self.planos[base]

    @property
    def usa_hora(self) -> bool:
        return bool(self.ceus or self.luz or (self.inteiro and self.luzes))

    def da_camada(self, camada: str) -> tuple:
        return {"fundo": (self.ceu, self.ceus, self.ceu_prof, self.fundo, self.planos),
                "cenario": (self.pilha, self.braseiro, self.luz, self.acesas, self.inteiro, self.geometria,
                            self.por_cima, self.elementos, self.luzes, self.poses, self.voos,
                            self.grupos_voo),
                "graficos": (self.molduras, self.enfeites, self.led)}[camada]


PADRAO = Montagem()


def resolver(cfg: ConfigPecas, pastas: list[Path] | None = None, conferir_hash: bool = True) -> Montagem:
    """A ``Montagem`` da config. Lê o hash dos arquivos dos temas (a troca com o HUD aberto chama fora da
    linha
    do desenho). Sem tema e sem trocas, devolve ``PADRAO`` sem ler nada."""
    if all(cfg.da_camada(c) == BASE for c in CAMADAS) and all(v == BASE for v in cfg.trocas.values()):
        return PADRAO

    def arte(nome: str) -> tuple[Arte | None, str]:
        e = escolher(nome, cfg, pastas, conferir_hash, conferir_tamanho=True)
        caixa = POR_NOME[nome].caixa
        if e.tema == BASE and tamanho_png(e.caminho) != caixa[2:]:
            return None, BASE
        return Arte(nome, e.caminho, caixa, e.caminho.stat().st_mtime_ns), e.tema

    def de_tema(nome: str) -> Arte | None:  # só conta se vem de um tema: a base destas é o arquivo de hoje
        a, tema = arte(nome)
        return a if tema != BASE else None

    ceu, ceu_tema = arte(CEU)
    ceu = ceu if ceu_tema != BASE else None
    pilha: tuple[Arte, ...] | None = None
    inteiro = _inteiro(cfg, pastas, conferir_hash, arte, ceu_tema if ceu is not None else BASE)
    if inteiro is not None:
        pilha = inteiro["pilha"]
    quer = inteiro is None and cfg.da_camada("cenario") != BASE or inteiro is None and any(
        v != BASE and any(camada_da(p) == "cenario" and p not in ("braseiro", *APOSENTADAS)
                          for p in GRUPOS.get(k, (k,)))
        for k, v in cfg.trocas.items())
    if quer:
        est, est_tema = arte(ESTRUTURA)
        itens, faltam = ([est] if est else []), []
        for p in PECAS:
            if p.elemento or p.nome in APOSENTADAS:
                continue
            a, tema = arte(p.nome)
            if est is not None and p.nome in ESTRUTURA_COBRE:  # solta só se vem antes (ou junto) da inteira
                cadeia = cadeia_peca(p.nome, cfg, pastas)
                if a is not None and cadeia.index(tema) <= (
                        cadeia.index(est_tema) if est_tema in cadeia else len(cadeia)):
                    itens.append(a)
            elif a is not None:
                itens.append(a)
            elif p.nome not in OPCIONAIS:
                faltam.append(p.nome)
        if faltam:
            log.warning("cenário %r incompleto (faltam %s): usando o ambiente.webp",
                        cfg.da_camada("cenario"), ", ".join(faltam))
        else:
            pilha = tuple(itens)
    molduras = de_tema(MOLDURAS)
    musgo = de_tema("musgo")
    led = de_tema(LED) if molduras is not None else None
    if led is not None and led.caminho.parent != molduras.caminho.parent:
        log.warning("fita de LED de outro tema que não o das molduras: ignorada")
        led = None
    if musgo is not None and molduras is None:
        log.warning("musgo do tema sem as molduras dele: ignorado (o antigo apareceria por baixo)")
        musgo = None
    luzes = [arte(n) for n in CEUS_LUZ] if ceu is not None else []
    ceus = tuple(a for a, t in luzes if a is not None and t == ceu_tema)
    if len(ceus) != len(CEUS_LUZ):
        ceus = ()
    prof, prof_tema = arte(CEU_PROF) if ceu is not None else (None, BASE)
    planos = tuple(a if t == ceu_tema else None for a, t in map(arte, CEUS_PLANOS)) if ceu is not None else ()
    if planos and not (planos[0] or planos[3]):  # sem o longe nem o perto da noite não há planos
        planos = ()
    do_ceu = carregar_tema(ceu_tema, pastas) if ceu is not None else None
    tema = carregar_tema(cfg.da_camada("cenario"), pastas) if pilha is not None else None
    luz = tema.luz if tema is not None else ""
    acesas = tuple(a for a in (de_tema(p.nome) for p in PECAS_ACESAS) if a) if luz and inteiro is None else ()
    geo = inteiro["geometria"] if inteiro is not None else (
        _geometria_herdada(tema, conferir_hash) if tema is not None else None)
    return Montagem(ceu, pilha, molduras, (musgo,) if musgo is not None else (),
                    de_tema("braseiro") if inteiro is None else None,
                    ceus, luz, acesas, prof if prof_tema == ceu_tema else None,
                    do_ceu.fundo if do_ceu is not None else None, planos, led,
                    do_ceu.pasta if do_ceu is not None else None,
                    inteiro=inteiro is not None, geometria=geo,
                    por_cima=inteiro["por_cima"] if inteiro is not None else (),
                    elementos=inteiro["elementos"] if inteiro is not None else (),
                    luzes=inteiro["luzes"] if inteiro is not None else (),
                    poses=inteiro["poses"] if inteiro is not None else (),
                    voos=inteiro["voos"] if inteiro is not None else (),
                    grupos_voo=inteiro["grupos_voo"] if inteiro is not None else (),
                    pasta_cenario=tema.pasta if tema is not None else None)


def _conf_geometria_ok(tema: Tema, conferir_hash: bool) -> bool:
    from . import geometria_tema

    c = tema.conf_cenario or {}
    if c.get("resultado") not in APROVADO:
        log.warning("tema %s: cenário sem conferência aprovada: fica o quarto", tema.nome)
        return False
    if conferir_hash and c.get("geometria") != geometria_tema.hash_normalizado(tema.geometria, tema.vagas):
        log.warning("tema %s: a [geometria] mudou depois da conferência: fica o quarto", tema.nome)
        return False
    return True


def _geometria_herdada(tema: Tema, conferir_hash: bool):
    """(I11, D9) Um cenário de peças com ``[geometria] herda = "santuario"``: o quarto com os ajustes do tema.
    Sem a tabela, ou sem a conferência dela, ``None`` (o quarto)."""
    if tema.geometria is None or (tema.cenario is not None and tema.cenario.inteiro):
        return None
    if tema.geometria.get("herda", "") != "santuario" or not _conf_geometria_ok(tema, conferir_hash):
        return None
    from . import geometria_tema

    geo, erros = geometria_tema.ler(tema.geometria, tema.nome, vagas=tema.vagas)
    if erros:
        log.warning("tema %s: geometria recusada (%s): fica o quarto", tema.nome, "; ".join(erros[:3]))
    return geo


def _inteiro(cfg: ConfigPecas, pastas, conferir_hash: bool, arte, ceu_tema: str) -> dict | None:
    """(cenário inteiro) A pilha, a geometria e os ``por-cima`` do tema do cenário, se ele é inteiro e tudo
    confere; senão ``None`` (o caminho de sempre: as peças, ou o ``ambiente.webp``)."""
    nome = cfg.da_camada("cenario")
    if nome == BASE:
        return None
    tema = carregar_tema(nome, pastas)
    c = tema.cenario if tema is not None else None
    if c is None or not c.inteiro:
        return None
    if ceu_tema != c.fundo:   # (D7) o cenário inteiro leva o fundo dele
        log.warning("cenário inteiro %s só monta com o fundo %r (agora %r): fica o quarto", nome, c.fundo,
                    ceu_tema)
        return None
    est, est_tema = arte(ESTRUTURA)
    if est is None or est_tema != nome:
        log.warning("cenário inteiro %s sem a estrutura-inteira dele aprovada: fica o quarto", nome)
        return None
    if not _conf_geometria_ok(tema, conferir_hash):
        return None
    from . import geometria_tema

    confs = (tema.conf_cenario or {}).get("por_cima") or {}
    por_cima, frentes = [], {}
    for pc_ in c.por_cima:
        caminho = (tema.pasta / pc_.arquivo).absolute()
        conf = confs.get(pc_.piso) if isinstance(confs, dict) else None
        tam = tamanho_png(caminho)
        caixa = (pc_.x, pc_.y, *tam) if tam is not None else None
        if caixa is None or not isinstance(conf, dict) or tuple(conf.get("caixa") or ()) != caixa:
            log.warning("tema %s: por-cima %s sem conferência (ou com outra caixa): fica o quarto", nome,
                        pc_.piso)
            return None
        if conferir_hash and conf.get("sha256") != _sha256(caminho):
            log.warning("tema %s: por-cima %s mudou depois da conferência: fica o quarto", nome, pc_.piso)
            return None
        por_cima.append(Arte(f"por-cima-{pc_.piso}", caminho, caixa, caminho.stat().st_mtime_ns))
        frentes[pc_.piso] = geometria_tema.frente_do_arquivo(caminho, pc_.x, pc_.y)
    geo, erros = geometria_tema.ler(tema.geometria, nome, vagas=tema.vagas, frentes=frentes)
    if geo is None:
        log.warning("cenário inteiro %s: geometria recusada (%s): fica o quarto", nome, "; ".join(erros[:3]))
        return None
    els = []
    conf_els = (tema.conf_cenario or {}).get("elementos") or {}
    for e in ler_elementos(c.bruto.get("elemento"), tema.pasta, nome):
        conf = conf_els.get(e.nome) if isinstance(conf_els, dict) else None
        if not e.folha.is_file() or not isinstance(conf, dict) or (
                conferir_hash and conf.get("sha256") != _sha256(e.folha)):
            log.warning("tema %s: elemento %s sem a folha conferida: fica de fora", nome, e.nome)
            continue
        els.append(e)
    nomes = {e.nome for e in els}
    luzes = tuple(v for v in ler_luzes(c.bruto.get("luz"), nome) if not v.elemento or v.elemento in nomes)
    voos, grupos = ler_voos(c.bruto.get("voo"), c.bruto.get("voos"), tema.pasta, nome)
    conf_voos = (tema.conf_cenario or {}).get("voos") or {}
    bons = []
    for v in voos:
        conf = conf_voos.get(v.nome) if isinstance(conf_voos, dict) else None
        if not v.folha.is_file() or not isinstance(conf, dict) or (
                conferir_hash and conf.get("sha256") != _sha256(v.folha)):
            log.warning("tema %s: voo %s sem a folha conferida: fica de fora", nome, v.nome)
            continue
        bons.append(v)
    usados = {v.grupo for v in bons}
    return {"pilha": (est,), "geometria": geo, "por_cima": tuple(por_cima), "elementos": tuple(els),
            "luzes": luzes, "poses": _poses_conferidas(tema, c, conferir_hash), "voos": tuple(bons),
            "grupos_voo": tuple(g for g in grupos if g[0] in usados)}


def _poses_conferidas(tema: Tema, c, conferir_hash: bool) -> tuple:
    """(netrunner) As ``[[cenario.pose]]`` do tema com todos os arquivos conferidos pela T1 (o ``sha256`` de
    cada um no ``conferencia.json``); uma pose sem conferência fica de fora (a rotina volta ao normal)."""
    from . import pose_tema

    out = []
    confs = (tema.conf_cenario or {}).get("poses") or {}
    for p in pose_tema.ler_poses(c.bruto.get("pose"), tema.pasta, tema.nome):
        conf = confs.get(p.nome) if isinstance(confs, dict) else None
        arqs = pose_tema.arquivos(p)
        ok = isinstance(conf, dict) and all(a.is_file() for a in arqs) and (
            not conferir_hash or all(conf.get(a.name) == _sha256(a) for a in arqs))
        if not ok:
            log.warning("tema %s: pose %s sem a folha conferida: fica de fora", tema.nome, p.nome)
            continue
        out.append(p)
    return tuple(out)


def temas_da_camada(camada: str, pastas: list[Path] | None = None, fora: Collection[str] = ()) -> list[str]:
    """Os temas que podem entrar na ``camada`` (o menu da bandeja): a base e os que montam alguma coisa
    nela. ``fora``: os que não se escolhem à mão (os temas de jogo, ``santuario_jogo.temas_de_jogo``)."""
    nomes = {p.parent.name for raiz in (pastas if pastas is not None else pastas_temas())
             for p in raiz.glob("*/tema.toml")}
    out = [BASE]
    for n in sorted(nomes):
        if nome_valido(n) and n != BASE and n not in fora:
            m = resolver(ConfigPecas(**{camada: n}), pastas, conferir_hash=False)
            if any(m.da_camada(camada)):
                out.append(n)
    return out


# ---------------------------------------------------------------- config


def config_path() -> Path:
    env = os.environ.get("MAGI_CONFIG")
    if env:
        return Path(env).expanduser()
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "magi" / "config.toml"


def escolha_path() -> Path:
    """Onde fica a escolha feita no menu ou pedida à Condessa (``MAGI_SANTUARIO_ESCOLHA``): o HUD vigia."""
    env = os.environ.get(ENV_ESCOLHA)
    return Path(env).expanduser() if env else Path.home() / ".local/state/magi/santuario-temas.json"


def ler_escolha() -> dict[str, str]:
    """camada → tema, só os nomes válidos; ausente ou ilegível → {}."""
    try:
        bruto = json.loads(escolha_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {c: bruto[c] for c in CAMADAS if nome_valido(bruto.get(c))} if isinstance(bruto, dict) else {}


def gravar_escolha(camada: str, tema: str) -> None:
    """Grava o ``tema`` da ``camada``; o HUD aberto troca sozinho, com a animação. É a porta de entrada do
    menu da
    bandeja e do pedido à Condessa."""
    if camada not in CAMADAS or not nome_valido(tema):
        raise ValueError(f"camada ou tema inválido: {camada!r}, {tema!r}")
    caminho = escolha_path()
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_name(f"{caminho.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps({**ler_escolha(), camada: tema}) + "\n", encoding="utf-8")
    os.replace(tmp, caminho)  # o HUD nunca lê pela metade


def ler_config(caminho: Path | None = None, fora: Collection[str] = ()) -> ConfigPecas:
    """``[hud] santuario_tema`` (``MAGI_SANTUARIO_TEMA`` por cima) e ``[hud.santuario_pecas]``. Nomes
    inválidos e chaves que não são peça nem grupo ficam de fora (com aviso); ausente → a base.

    ``fora``: temas que não valem escolhidos à mão (os temas de jogo, Pedro em 2026-12-05: "só com o jogo").
    Cada nível que pede um deles é pulado: a escolha gravada cai para o ``config.toml``, e ele para a base.
    ``MAGI_SANTUARIO_TEMA`` (prévias, testes) não é filtrado."""
    try:
        bruto = tomllib.loads((caminho or config_path()).read_text(encoding="utf-8"))
    except FileNotFoundError:
        bruto = {}
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        log.warning("config.toml ilegível (%s): santuário na base", e)
        bruto = {}
    hud = bruto.get("hud") if isinstance(bruto.get("hud"), dict) else {}
    env = os.environ.get(ENV_TEMA)
    tema = env or hud.get("santuario_tema", BASE)
    if not nome_valido(tema):
        log.warning("santuario_tema = %r inválido: usando a base", tema)
        tema = BASE
    elif not env and tema in fora:
        tema = BASE
    camadas: dict[str, str] = {}
    for c in () if env else CAMADAS:
        v = hud.get(f"santuario_{c}")
        if v is None:
            continue
        if not nome_valido(v):
            log.warning("santuario_%s = %r inválido: usando a base", c, v)
            v = BASE
        if v in fora:
            continue
        camadas[c] = v
    if not env:  # o que ele escolheu no menu vale por cima do arquivo
        camadas.update({c: t for c, t in ler_escolha().items() if t not in fora})
    trocas: dict[str, str] = {}
    brutas = hud.get("santuario_pecas", {})
    for chave, valor in brutas.items() if isinstance(brutas, dict) else ():
        if chave not in POR_NOME and chave not in GRUPOS:
            log.warning("[hud.santuario_pecas] %r não é peça nem grupo: ignorado", chave)
        elif not nome_valido(valor):
            log.warning("[hud.santuario_pecas] %s = %r inválido: ignorado", chave, valor)
        elif valor not in fora:
            trocas[chave] = valor
    return ConfigPecas(tema, trocas, **camadas)
