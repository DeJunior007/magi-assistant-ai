"""Santuário em peças (E1 do SDD ``santuario-pecas``): a tabela das peças, os temas e a config. Sem Qt.

- **Peças** (``PECAS``, 27, na ordem de pintura do ambiente; ``PECAS_MOLDURAS``, a placa e o musgo): nome,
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
- **Config**: ``[hud] santuario_tema`` (ou ``MAGI_SANTUARIO_TEMA``) e ``[hud.santuario_pecas]``
  (``peça ou grupo = "tema"``). Ligar no HUD é a R3.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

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
PLANOS = ("atras", "frente", "molduras")
MODOS = ("travada", "livre", "mista")
#: peça livre (D3): cabe na caixa + ``FOLGA`` px, IoU ≥ ``IOU`` com a base, âncoras ± ``ANCORA`` px
LIVRE = {"folga": 4, "iou": 0.85, "ancora": 2}
#: luz (aviso, não falha): a luminância média dentro de ± 30% da base
LUZ_AVISO = 0.30
APROVADO = ("ok", "aviso")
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
                    (sp.PLACA[1], md.CORRENTES[0][0], md.CORRENTES[-1][0] + md.CORRENTES[-1][2] - 1),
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
    Peca("placa", 1, "molduras", "molduras", "travada", sp.PLACA, (Ancora("placa", "caixa", sp.PLACA),)),
    Peca("musgo", 2, "molduras", "molduras", "livre", _uniao(*sp.MUSGO), partes=sp.MUSGO),
)
POR_NOME: dict[str, Peca] = {p.nome: p for p in PECAS + PECAS_MOLDURAS}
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


@dataclass
class Tema:
    nome: str
    pasta: Path
    herda: str | None = BASE
    descricao: str = ""
    origem: str = ""
    conferencia: dict[str, dict] | None = None  # peça → {"resultado", "sha256", "caixa"}; None = sem


def nome_valido(nome: object) -> bool:
    """Nomes de tema e de peça: minúsculas, dígitos, ``-`` e ``_`` (nada de caminho)."""
    return isinstance(nome, str) and bool(_NOME_OK.match(nome))


def pastas_temas() -> list[Path]:
    """Onde procurar os temas, em ordem: fora do repo (``MAGI_SANTUARIO_DIR``), depois o repo."""
    raiz = os.environ.get(ENV_DIR)
    fora = Path(raiz).expanduser() if raiz else Path.home() / ".local" / "share" / "magi" / "santuario"
    return [fora / "temas", PASTA_TEMAS_REPO]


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
            ler_conferencia(pasta),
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


def peca_aprovada(tema: Tema, peca: str, conferir_hash: bool = True) -> Path | None:
    """O PNG da ``peca`` no ``tema`` se a conferência aprovou, com a mesma caixa e o mesmo hash; senão None.
    A base não tem conferência: vale o arquivo de ``pecas/``."""
    caminho = tema.pasta / f"{peca}.png"
    if tema.nome == BASE:
        return caminho
    if tema.conferencia is None or not caminho.is_file():
        return None
    conf = tema.conferencia.get(peca)
    if not conf or conf.get("resultado") not in APROVADO:
        return None
    if tuple(conf.get("caixa") or ()) != POR_NOME[peca].caixa:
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


def cadeia_peca(peca: str, cfg: ConfigPecas, pastas: list[Path] | None = None) -> list[str]:
    """Os temas a tentar para a ``peca``: troca da peça → troca do grupo → tema → herda → … → base."""
    p = POR_NOME[peca]
    out: list[str] = []
    for nome in (cfg.trocas.get(peca), cfg.trocas.get(p.grupo) if p.grupo else None, cfg.tema):
        if not nome:
            continue
        if nome == BASE:  # trocar para a base corta a cadeia ali
            break
        out += [t for t in cadeia_temas(nome, pastas) if t != BASE and t not in out]
    return out + [BASE]


def escolher(
    peca: str, cfg: ConfigPecas, pastas: list[Path] | None = None, conferir_hash: bool = True
) -> Escolha:
    """De onde vem a ``peca``: o 1º tema da cadeia que a tem aprovada; no fim, a base."""
    cache: dict[str, Tema | None] = {}
    for nome in cadeia_peca(peca, cfg, pastas):
        if nome not in cache:
            cache[nome] = carregar_tema(nome, pastas)
        t = cache[nome]
        caminho = peca_aprovada(t, peca, conferir_hash) if t is not None else None
        if caminho is not None:
            return Escolha(peca, nome, caminho)
    return Escolha(peca, BASE, PASTA_BASE / f"{peca}.png")


def montar(
    cfg: ConfigPecas, pastas: list[Path] | None = None, conferir_hash: bool = True
) -> dict[str, Escolha]:
    """A escolha de todas as peças (ambiente e molduras) para a config."""
    return {p.nome: escolher(p.nome, cfg, pastas, conferir_hash) for p in PECAS + PECAS_MOLDURAS}


# ---------------------------------------------------------------- config


def config_path() -> Path:
    env = os.environ.get("MAGI_CONFIG")
    if env:
        return Path(env).expanduser()
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "magi" / "config.toml"


def ler_config(caminho: Path | None = None) -> ConfigPecas:
    """``[hud] santuario_tema`` (``MAGI_SANTUARIO_TEMA`` por cima) e ``[hud.santuario_pecas]``. Nomes
    inválidos e chaves que não são peça nem grupo ficam de fora (com aviso); ausente → a base."""
    try:
        bruto = tomllib.loads((caminho or config_path()).read_text(encoding="utf-8"))
    except FileNotFoundError:
        bruto = {}
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        log.warning("config.toml ilegível (%s): santuário na base", e)
        bruto = {}
    hud = bruto.get("hud") if isinstance(bruto.get("hud"), dict) else {}
    tema = os.environ.get(ENV_TEMA) or hud.get("santuario_tema", BASE)
    if not nome_valido(tema):
        log.warning("santuario_tema = %r inválido: usando a base", tema)
        tema = BASE
    trocas: dict[str, str] = {}
    brutas = hud.get("santuario_pecas", {})
    for chave, valor in brutas.items() if isinstance(brutas, dict) else ():
        if chave not in POR_NOME and chave not in GRUPOS:
            log.warning("[hud.santuario_pecas] %r não é peça nem grupo: ignorado", chave)
        elif not nome_valido(valor):
            log.warning("[hud.santuario_pecas] %s = %r inválido: ignorado", chave, valor)
        else:
            trocas[chave] = valor
    return ConfigPecas(tema, trocas)
