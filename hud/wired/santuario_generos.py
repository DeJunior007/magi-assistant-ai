"""Enfeites por gênero de jogo no quarto padrão (Pedro, 2026-12-08): o mapa de vagas, o ``enfeites.toml`` e a
escolha pelo jogo aberto. Sem Qt (o desenho é o ``santuario_enfeites``).

Com um jogo de um gênero aberto (o gênero do ``acessorio_regra``: tags do SteamSpy antes dos gêneros da loja),
o quarto padrão, com o cenário e o fundo de sempre, ganha os enfeites daquele gênero; eles aparecem com a
animação e o tcham e somem quando o jogo fecha. Num tema de jogo (Night City, Lumiose) ou num cenário inteiro
nada aparece: o tema já é o enfeite dele.

**Onde mora a arte** (fora do repo: a arte é feita no AI Studio a partir de jogos de terceiros)::

    <MAGI_SANTUARIO_DIR>/generos/<id>/enfeites.toml     # padrão ~/.local/share/magi/santuario/generos/
    <MAGI_SANTUARIO_DIR>/generos/<id>/<folha>.png + .json

O ``<id>`` é um id do ``acessorio_regra.ACESSORIOS``. Sem a pasta, nada muda.

**O ``enfeites.toml``** (o formato dos ``[[cenario.elemento]]``, com o que o enfeite tem a mais)::

    [[enfeite]]
    nome = "saco"                 # minúsculas, dígitos, - e _
    vaga = "parede"        # uma das VAGAS (sem ``caixa``: a peça fica embaixo e no meio da vaga)
    folha = "saco.png"            # quadros na horizontal, com o .json ao lado (tags abaixo)
    caixa = [2000, 790, 70, 170]  # opcional, px QHD; tem de caber na vaga
    plano = "atras"               # atras (padrão: antes dela) | frente (depois dela)
    brilho = "saco-brilho.png"    # opcional: os mesmos quadros, só o que tem luz própria (neon, chama)
    luz = { x = 2035, y = 840, raio = 120, cor = "#ff4060" }   # opcional: o halo, px QHD
    [[enfeite.vez]]               # "às vezes": a tag toca uma vez, a cada intervalo sorteado (s)
    tag = "soco"
    intervalo = [40, 120]
    niveis = [0, 45, 180]         # opcional: cresce com o tempo de jogo; os minutos em que cada nível chega
    alturas = [80, 140, 190]      # opcional, com ``niveis``: px do pé ao topo do desenho em cada nível

    [[enfeite]]                   # na vaga ``ceu-alto``: passa de vez em quando, recortado pelas aberturas
    nome = "dragao"
    vaga = "ceu-alto"
    folha = "dragao.png"
    rota = [[700, 300], [2100, 250]]  # o centro, px QHD
    velocidade = 160              # px/s
    intervalo = [120, 360]        # s entre duas passagens
    primeira = 30                 # s até a primeira

**Tags da folha:** ``laco`` (ou ``parada``, um quadro só) é obrigatória; ``entrar`` e ``sair`` (opcionais)
tocam uma vez ao aparecer e ao sumir; as das ``[[enfeite.vez]]`` tocam de vez em quando e voltam ao ``laco``.
As de um enfeite que cresce (``nivel-k``, ``sobe-k``) estão no ``enfeites_niveis``; ``laco``/``parada`` segue
obrigatória (quem não liga a conta do tempo mostra essa).

No máximo ``max_quarto(id)`` enfeites nas vagas do quarto (``MAX_QUARTO``, ou mais nos gêneros de
``MAX_QUARTO_GENERO``) e ``MAX_CEU`` no céu por gênero; uma vaga só cabe um enfeite (a não ser que as caixas
não se cruzem).
"""

from __future__ import annotations

import logging
import math
import tomllib
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path

from . import santuario_pecas as pc
from .acessorio_regra import ACESSORIOS, GENEROS, SAIR_S, Debounce, Info, Jogo, Seletor, _niveis, consultar
from .enfeites_niveis import TempoDeJogo

log = logging.getLogger(__name__)

ARQUIVO = "enfeites.toml"
ENTRAR_S = 5.0
MAX_QUARTO = 4
#: Os extras aprovados na tarde de 2026-12-08 somam aos itens já aprovados (sem trocar nenhum), e o limite
#: sobe nesses gêneros. Com uma peça por vaga, o teto de verdade é o número de vagas do quarto.
MAX_QUARTO_GENERO: dict[str, int] = {"jrpg": 7, "cartas": 6, "rpg": 5}
MAX_CEU = 1
OLHAR_DE_NOVO_S = 10.0   # um jogo ainda sem gênero (a loja buscando) é olhado de novo a cada tanto
IDS_GENERO = frozenset(g.id for g in GENEROS)
PLANOS = ("atras", "frente")


@dataclass(frozen=True)
class Vaga:
    """Um lugar fixo do quarto padrão para os enfeites (px QHD). ``apoio``: onde a peça encosta (``chao``:
    a base dela na base da vaga; ``pendurada``: o topo no topo; ``parede``/``livre``: no meio).
    ``plano``: o padrão dos enfeites dela. ``nota``: o que cabe e com quem convive."""

    nome: str
    caixa: tuple[int, int, int, int]
    apoio: str = "chao"
    plano: str = "atras"
    nota: str = ""


#: O mapa de vagas do quarto padrão (aprovado em 2026-12-08 com a prévia de layout). Os
#: nomes seguem os das vagas comuns propostas em 2026-12-04 (``ceu-alto``, ``varal``, ``varal-curto``,
#: ``parede``, ``corrimao``, ``chao``), para um cenário novo poder declarar as mesmas.
#: Medidas na arte de hoje (``ambiente.webp``): ela anda em y 975 (baixo, cabeça em ~748) e 565 (cima, cabeça
#: em ~340); o corrimão de cima tem o topo em ~452; a viga do meio acaba em ~640.
#: (quarto-vivo, 2026-12-30) o piso de baixo começa em ~930 e o braseiro pisa em ~986: o que vai no chão pisa ali, e não
#: em cima da grade. A escada (x 1850..1990) e os dois caminhos dela ficam livres; nada flutua na parede de pedra.
VAGAS: dict[str, Vaga] = {v.nome: v for v in (
    Vaga("ceu-alto", (800, 185, 1190, 255), "livre", "atras",
         "o céu de cima, só nas aberturas: o que passa ao longe (o dragão do RPG)"),
    Vaga("teto", (1080, 170, 380, 215), "pendurada", "atras",
         "pendurado na viga de cima, entre as duas lanternas; quem anda na varanda passa na frente"),
    Vaga("pano", (1715, 190, 150, 200), "pendurada", "atras",
         "um pano ou quadro pendurado à direita do estandarte do gato, acima do corrimão"),
    Vaga("corrimao-esq", (900, 340, 255, 204), "chao", "frente",
         "pousado no corrimão de cima, à esquerda, ou montado nele (a sela); na frente de quem anda lá em cima"),
    Vaga("corrimao-dir", (1680, 340, 190, 128), "chao", "frente",
         "pousado no corrimão de cima, à direita, entre o vaso do corrimão e o vaso grande"),
    Vaga("varal", (885, 630, 570, 132), "pendurada", "atras",
         "pendurado na viga do meio, vão da esquerda; encosta de leve na altura da cabeça dela, que passa na frente"),
    Vaga("varal-curto", (1540, 642, 240, 100), "pendurada", "atras",
         "pendurado na viga do meio, vão da direita (sobre o quiosque)"),
    Vaga("parede", (1992, 690, 90, 302), "chao", "atras",
         "o canto do chão entre a escada e a pedra, até a lanterna (coisas altas e finas, de pé no piso)"),
    Vaga("chao-meio", (1222, 700, 262, 290), "chao", "atras",
         "o piso entre o braseiro e o pilar, na linha dos pés do braseiro; atrás de todos"),
    Vaga("chao-esq", (950, 690, 150, 300), "chao", "atras",
         "o piso entre o vaso do poste e o braseiro; atrás de todos (ela só passa ou se debruça)"),
)}


@dataclass(frozen=True)
class Vez:
    tag: str
    intervalo: tuple[float, float] = (40.0, 120.0)


@dataclass(frozen=True)
class Luz:
    x: int
    y: int
    raio: int
    cor: str


@dataclass(frozen=True)
class DefEnfeite:
    nome: str
    vaga: str
    folha: Path
    caixa: tuple[int, int, int, int] | None = None   # None: a vaga decide (pelo tamanho da folha)
    plano: str = "atras"
    brilho: Path | None = None
    luz: Luz | None = None
    vezes: tuple[Vez, ...] = ()
    rota: tuple[tuple[int, int], ...] = ()
    velocidade: float = 160.0
    intervalo: tuple[float, float] = (120.0, 360.0)
    primeira: float = 30.0
    niveis: tuple[float, ...] = ()    # minutos de jogo de cada nível (``enfeites_niveis``); vazio: não cresce
    alturas: tuple[int, ...] = ()     # px do pé ao topo em cada nível

    @property
    def ceu(self) -> bool:
        return self.vaga == "ceu-alto"

    def caixa_no_nivel(self, caixa: tuple[int, int, int, int],
                       nivel: int | None) -> tuple[int, int, int, int]:
        """O pedaço de ``caixa`` (a da folha, que cabe o nível mais alto) que o desenho ocupa no ``nivel``."""
        if nivel is None or not self.alturas:
            return caixa
        x, y, w, h = caixa
        a = self.alturas[max(1, min(nivel, len(self.alturas))) - 1]
        return x, y + h - a, w, a


@dataclass(frozen=True)
class Enfeites:
    """Os enfeites de um id (``ler``): a pasta e as definições válidas."""

    id: str
    pasta: Path
    defs: tuple[DefEnfeite, ...] = field(default_factory=tuple)


def pasta_generos() -> Path:
    """``<MAGI_SANTUARIO_DIR>/generos`` (irmã de ``temas/`` e ``jogos/``)."""
    return pc.pastas_temas()[0].parent / "generos"


def max_quarto(id_: str) -> int:
    """Quantos enfeites o gênero ``id_`` põe nas vagas do quarto."""
    return MAX_QUARTO_GENERO.get(id_, MAX_QUARTO)


def caixa_na_vaga(vaga: Vaga, w: int, h: int) -> tuple[int, int, int, int]:
    """Onde uma peça de ``w``×``h`` fica na vaga, pelo apoio dela (no meio, na horizontal)."""
    x0, y0, vw, vh = vaga.caixa
    x = x0 + (vw - w) // 2
    if vaga.apoio == "pendurada":
        y = y0
    elif vaga.apoio == "chao":
        y = y0 + vh - h
    else:
        y = y0 + (vh - h) // 2
    return x, y, w, h


def dentro(caixa: tuple[int, int, int, int], vaga: Vaga, folga: int = 2) -> bool:
    x, y, w, h = caixa
    vx, vy, vw, vh = vaga.caixa
    return x >= vx - folga and y >= vy - folga and x + w <= vx + vw + folga and y + h <= vy + vh + folga


def _par(v, nome: str) -> tuple[float, float]:
    if (not isinstance(v, (list, tuple)) or len(v) != 2
            or not all(isinstance(n, (int, float)) and not isinstance(n, bool) for n in v)
            or not 0 < v[0] <= v[1]):
        raise ValueError(f"{nome} = {v!r}: [mínimo, máximo] em s, 0 < mínimo ≤ máximo")
    return float(v[0]), float(v[1])


def _inteiros(v, n: int, nome: str) -> tuple[int, ...]:
    if (not isinstance(v, (list, tuple)) or len(v) != n
            or not all(isinstance(k, int) and not isinstance(k, bool) for k in v)):
        raise ValueError(f"{nome} = {v!r}: {n} inteiros")
    return tuple(v)


def _niveis_do(d: dict, nome: str) -> tuple[tuple[float, ...], tuple[int, ...]]:
    """(minutos, alturas) de um enfeite que cresce; ruins, ele só deixa de crescer (com aviso)."""
    if "niveis" not in d:
        return (), ()
    m, a = d["niveis"], d.get("alturas", [])
    try:
        if (not isinstance(m, list) or len(m) < 2
                or not all(isinstance(k, (int, float)) and not isinstance(k, bool) for k in m)
                or m[0] != 0 or not all(x < y for x, y in zip(m, m[1:], strict=False)) or m[-1] == math.inf):
            raise ValueError(f"niveis = {m!r}: minutos crescentes a partir de 0, dois ou mais")
        if a:
            a = _inteiros(a, len(m), "alturas")
            if min(a) <= 0:
                raise ValueError(f"alturas = {list(a)}: px acima de 0")
    except ValueError as e:
        log.warning("enfeites: %s: %s; fica sem crescer", nome, e)
        return (), ()
    return tuple(float(k) for k in m), tuple(a)


def _arquivo(pasta: Path, v, nome: str) -> Path:
    if not isinstance(v, str) or not v.endswith(".png") or "/" in v or "\\" in v or v.startswith("."):
        raise ValueError(f"{nome} = {v!r}: um .png da pasta do gênero")
    return pasta / v


def _def(pasta: Path, d: dict) -> DefEnfeite:
    nome = d.get("nome")
    if not pc.nome_valido(nome):
        raise ValueError(f"nome = {nome!r} inválido")
    vaga = d.get("vaga")
    if vaga not in VAGAS:
        raise ValueError(f"{nome}: vaga = {vaga!r} (as vagas: {', '.join(VAGAS)})")
    v = VAGAS[vaga]
    caixa = d.get("caixa")
    if caixa is not None:
        caixa = _inteiros(caixa, 4, "caixa")
        if caixa[2] <= 0 or caixa[3] <= 0:
            raise ValueError(f"{nome}: caixa = {caixa!r} sem área")
        if vaga != "ceu-alto" and not dentro(caixa, v):
            raise ValueError(f"{nome}: caixa {list(caixa)} fora da vaga {vaga} {list(v.caixa)}")
    plano = d.get("plano", v.plano)
    if plano not in PLANOS:
        raise ValueError(f"{nome}: plano = {plano!r} (atras ou frente)")
    brilho = _arquivo(pasta, d["brilho"], "brilho") if "brilho" in d else None
    luz = None
    if "luz" in d:
        lz = d["luz"]
        if not isinstance(lz, dict):
            raise ValueError(f"{nome}: luz = {{x, y, raio, cor}}")
        x, y, raio = _inteiros([lz.get("x"), lz.get("y"), lz.get("raio")], 3, "luz")
        cor = lz.get("cor", "#ffd27a")
        if not (isinstance(cor, str) and cor.startswith("#") and len(cor) == 7) or raio <= 0:
            raise ValueError(f"{nome}: luz com raio {raio} e cor {cor!r}")
        luz = Luz(x, y, raio, cor)
    vezes = []
    for vz in d.get("vez", ()):
        tag = vz.get("tag") if isinstance(vz, dict) else None
        if not isinstance(tag, str) or not tag or tag in ("laco", "parada", "entrar", "sair"):
            raise ValueError(f"{nome}: vez com tag {tag!r}")
        vezes.append(Vez(tag, _par(vz.get("intervalo", [40, 120]), "intervalo")))
    out = DefEnfeite(nome, vaga, _arquivo(pasta, d.get("folha"), "folha"), caixa, plano, brilho, luz,
                     tuple(vezes))
    niveis, alturas = _niveis_do(d, nome)
    out = replace(out, niveis=niveis, alturas=alturas)
    if vaga == "ceu-alto":
        rota = d.get("rota")
        if (not isinstance(rota, list) or len(rota) < 2
                or not all(isinstance(q, list) and len(q) == 2 and all(isinstance(k, int) for k in q)
                           for q in rota)):
            raise ValueError(f"{nome}: rota = [[x, y], [x, y], ...] (px QHD) no céu")
        vel = d.get("velocidade", 160.0)
        if not isinstance(vel, (int, float)) or vel <= 0:
            raise ValueError(f"{nome}: velocidade = {vel!r}")
        primeira = d.get("primeira", 30.0)
        if not isinstance(primeira, (int, float)) or primeira < 0:
            raise ValueError(f"{nome}: primeira = {primeira!r}")
        out = DefEnfeite(out.nome, out.vaga, out.folha, out.caixa, out.plano, out.brilho, out.luz, out.vezes,
                         tuple((q[0], q[1]) for q in rota), float(vel),
                         _par(d.get("intervalo", [120, 360]), "intervalo"), float(primeira))
    return out


def ler(id_: str, raiz: Path | None = None) -> Enfeites | None:
    """O ``enfeites.toml`` de ``id_``. Ausente → None; um enfeite ruim só tira ele (com aviso)."""
    if not pc.nome_valido(id_):
        return None
    pasta = (raiz or pasta_generos()) / id_
    try:
        bruto = tomllib.loads((pasta / ARQUIVO).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        log.warning("enfeites: %s/%s ilegível (%s): o gênero fica sem enfeites", id_, ARQUIVO, e)
        return Enfeites(id_, pasta)
    defs: list[DefEnfeite] = []
    vistos: set[str] = set()
    for d in bruto.get("enfeite", ()):
        try:
            e = _def(pasta, d if isinstance(d, dict) else {})
        except (ValueError, TypeError, KeyError) as err:
            log.warning("enfeites: %s: %s; o enfeite fica de fora", id_, err)
            continue
        if e.nome in vistos:
            log.warning("enfeites: %s: %s repetido; fica o primeiro", id_, e.nome)
            continue
        n_ceu = sum(x.ceu for x in defs)
        if e.ceu and n_ceu >= MAX_CEU or not e.ceu and len(defs) - n_ceu >= max_quarto(id_):
            log.warning("enfeites: %s: %s passa do máximo (%d no quarto, %d no céu)", id_, e.nome,
                        max_quarto(id_), MAX_CEU)
            continue
        vistos.add(e.nome)
        defs.append(e)
    return Enfeites(id_, pasta, tuple(defs))


def tem(id_: str, raiz: Path | None = None) -> bool:
    return ((raiz or pasta_generos()) / id_ / ARQUIVO).is_file() if pc.nome_valido(id_) else False


def escolher(jogo: Jogo | None, info: Info | None = None, correcao: str | None = None,
             tem_pasta: Callable[[str], bool] = tem) -> str | None:
    """O id dos enfeites do jogo, ou None. Desce os níveis do acessório (correção → específico → LEGO →
    gênero): um **específico** (Witcher, Pokémon, LEGO…) para a descida, com ou sem pasta (os enfeites dele
    vêm depois, e os de gênero não se misturam com ele); um gênero sem pasta cai no próximo gênero."""
    if jogo is None:
        return None
    vistos = set()
    for id_ in _niveis(jogo, info, correcao):
        if id_ in vistos or id_ not in ACESSORIOS:
            continue
        vistos.add(id_)
        if tem_pasta(id_):
            return id_
        if id_ not in IDS_GENERO:
            return None
    return None


class EnfeitesDoJogo:
    """Os jogos abertos → o id estável dos enfeites (``atualizar`` a cada ciclo do chip). Vale o mais
    recente a abrir (D2); o mesmo debounce do acessório (entra em 5 s, sai em 2,5 s)."""

    def __init__(self, loja=None, entrar: float = ENTRAR_S, sair: float = SAIR_S, raiz: Path | None = None,
                 tem_pasta: Callable[[str], bool] | None = None, tempo: TempoDeJogo | None = None) -> None:
        self.loja = loja
        self._ordem = Seletor()
        self.debounce = Debounce(entrar, sair)
        self.raiz = raiz
        self._tem = tem_pasta or (lambda i: tem(i, self.raiz))
        self._ids: dict[tuple, tuple[str | None, float]] = {}   # jogo aberto → (o id dele, quando olhou)
        self.tempo = tempo   # a conta do tempo de jogo dos enfeites que crescem; None: não conta
        self._cresce: tuple[str | None, bool] = (None, False)   # (o id de agora, algum enfeite dele cresce)

    def _algum(self) -> bool:
        """Há a pasta de algum gênero (sem nenhuma, nem a loja é consultada)."""
        try:
            return any((self.raiz or pasta_generos()).glob(f"*/{ARQUIVO}"))
        except OSError:
            return False

    def _id(self, jogo: Jogo) -> str | None:
        if not self._algum():
            return None
        info = correcao = None
        try:
            correcao, info = consultar(self.loja, jogo)
        except Exception:  # noqa: BLE001 - loja quebrada: sem gênero
            log.exception("enfeites: a loja falhou para %s", jogo.appid or jogo.nome)
        return escolher(jogo, info, correcao, self._tem)

    def atualizar(self, jogos: Iterable[Jogo], mono: float) -> str | None:
        jogos = list(jogos)
        atual = self._ordem.atual(jogos, mono)
        abertos = {j.chave for j in jogos}
        self._ids = {k: v for k, v in self._ids.items() if k in abertos}
        cru = None
        if atual is not None:
            antes = self._ids.get(atual.chave)
            if antes is None or (antes[0] is None and atual.appid and mono - antes[1] >= OLHAR_DE_NOVO_S):
                # sem gênero ainda: a loja pode estar buscando (nunca bloqueia); olha de novo de vez em quando
                self._ids[atual.chave] = (self._id(atual), mono)
            cru = self._ids[atual.chave][0]
        id_ = self.debounce.passo(cru, mono)
        if self.tempo is not None:
            if id_ != self._cresce[0]:
                enf = ler(id_, self.raiz) if id_ is not None else None
                self._cresce = (id_, enf is not None and any(d.niveis for d in enf.defs))
            self.tempo.passo(id_ if self._cresce[1] else None, mono)
        return id_


__all__ = [
    "ARQUIVO", "DefEnfeite", "Enfeites", "EnfeitesDoJogo", "IDS_GENERO", "Luz", "MAX_CEU", "MAX_QUARTO",
    "MAX_QUARTO_GENERO", "VAGAS", "Vaga", "Vez", "caixa_na_vaga", "dentro", "escolher", "ler", "max_quarto",
    "pasta_generos", "tem",
]
