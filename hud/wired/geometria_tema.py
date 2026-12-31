"""A geometria de um tema (I1 do SDD ``santuario-cenario-inteiro``, §2): a tabela ``[geometria]`` do
``tema.toml`` vira uma ``geometria.Geometria``. Sem Qt (só números).

Os números ficam no ``tema.toml``, ao lado da arte e fora do repositório (D8): um tema novo não pede código, e
as medidas de uma arte de terceiros não entram no repositório público. Aqui só mora a leitura.

- Coordenadas em **px QHD** (2560×1440), como em ``santuario_pontos``; a ``Geometria`` sai na base 1920.
- ``herda = "santuario"``: parte do quarto (``geometria.SANTUARIO``) e troca só as chaves dadas. Uma tabela
  vazia apaga (``itens = {}`` tira o fogo). ``herda = ""`` (o padrão): do zero; ``pisos``, ``limites``,
  ``pontos.casa`` e ``troca`` são obrigatórias.
- ``rotinas``: rotina → ponto; ``""`` (ou a rotina ausente, num tema do zero) = fora do sorteio (D5). A
  ``noite`` nunca sai: sem ponto, ela dorme sentada na casa (quem decide é o diretor).
- ``troca``: ``"escada"`` (a do quarto; só herdando), ``"teletransporte"`` (com a roupa do jogo; sem ela, a
  borda, D3), ``"borda"`` (sempre pela borda dos pets) ou ``"degraus"`` (I10b: a escada de degraus da arte,
  na tabela ``[geometria.degraus]``: ``pe``/``topo`` = [x, piso], ``passos`` = [[x, y], ...] dos degraus de
  baixo para cima e ``glitch`` = a chance, a cada ida, de ela ir pela areia em vez da escada, só com a roupa
  do jogo; 0 = nunca). Nos degraus a gata sobe e desce como ela; os outros pets, pela ``borda_pets_x``.
- Pets: ``[geometria.pets.<pet>]`` (ponto dela → [x, piso] do pet). Um pet sem tabela, num tema do zero, não
  entra naquele cenário (``pets_do_tema``). ``borda_pets_x``: por onde eles (e ela, na troca pela borda) saem.
- As larguras dos sprites (``LARGURAS_SANTUARIO``) e a folga das vagas são das folhas, não do cenário:
  valem as do quarto.
- ``[[vaga]]`` (no topo do ``tema.toml``) e ``[[geometria.poleiro]]`` ficam na geometria para quem os usa.

``ler(bruto, ...)`` devolve ``(geometria, erros)``: com erro, a geometria é ``None`` e o tema de cenário
inteiro não entra (fica o quarto). ``hash_normalizado`` é o que a T1 grava no ``conferencia.json``.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

from . import geometria as G
from . import santuario_pontos as sp

base = sp.base
HERDAS = ("", "santuario")
TROCAS = ("escada", "teletransporte", "borda", "degraus")
OBRIGATORIAS = ("pisos", "limites", "troca")
#: os pets que o HUD conhece: as tabelas deles vão para ``gata_pontos``, ``pikachu_pontos`` ou ``pets_pontos``
PETS = ("gata", "pikachu", "lobo", "corvo")
#: pets que só andam no piso da casa (W4, D7: o lobo não sobe)
SO_EM_CASA = ("lobo",)
CHAVES = frozenset({
    "herda", "pisos", "limites", "troca", "borda_pets_x", "balao", "casa", "pontos", "rotinas", "itens",
    "ocupados", "pets", "gata_fica", "sobreposicoes_ok", "poleiro", "degraus"})
#: (I10b) as chaves de ``[geometria.degraus]``
CHAVES_DEGRAUS = frozenset({"pe", "topo", "passos", "glitch"})
#: (I10b) os pets que sobem os degraus (os outros saem pela ``borda_pets_x``, se houver)
SOBEM_DEGRAUS = ("gata",)


class Invalida(ValueError):
    """Um valor do ``[geometria]`` que não dá para ler (o tipo errado)."""


def _num(v: object, onde: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise Invalida(f"{onde}: {v!r} não é número")
    return float(v)


def _tabela(v: object, onde: str) -> Mapping:
    if not isinstance(v, Mapping):
        raise Invalida(f"{onde}: {v!r} não é tabela")
    return v


def _ponto(v: object, onde: str) -> G.Ponto:
    """[x, piso] em px QHD → (x na base 1920, piso)."""
    if not (isinstance(v, (list, tuple)) and len(v) == 2 and isinstance(v[1], str)):
        raise Invalida(f"{onde}: {v!r} não é [x, piso]")
    return base(_num(v[0], onde)), v[1]


def _pontos(v: object, onde: str) -> dict[str, G.Ponto]:
    return {str(n): _ponto(p, f"{onde}.{n}") for n, p in _tabela(v, onde).items()}


def _faixa(v: object, onde: str) -> tuple[float, float]:
    if not (isinstance(v, (list, tuple)) and len(v) == 2):
        raise Invalida(f"{onde}: {v!r} não é [x0, x1]")
    return base(_num(v[0], onde)), base(_num(v[1], onde))


def _caixa(v: object, onde: str) -> tuple[float, float, float, float]:
    if not (isinstance(v, (list, tuple)) and len(v) == 4):
        raise Invalida(f"{onde}: {v!r} não é [x, y, w, h]")
    x, y, w, h = (_num(c, onde) for c in v)
    return base(x), base(y), base(w), base(h)


def normalizar(bruto: Mapping) -> dict:
    """A tabela ``[geometria]`` (e os ``[[vaga]]``) em JSON canônico: o que o hash cobre."""
    return json.loads(json.dumps(bruto, sort_keys=True, default=str))


def hash_normalizado(bruto: Mapping | None, vagas: object = ()) -> str:
    """sha256 da ``[geometria]`` normalizada, com as vagas: a T1 grava, o HUD confere (barato)."""
    vg = normalizar({"v": list(vagas or ())})["v"]
    texto = json.dumps({"geometria": normalizar(bruto or {}), "vagas": vg},
                       sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _bordas(pisos: Mapping[str, float], casa_piso: str, x: float | None, degraus: bool = False
            ) -> dict[str, G.Borda]:
    todos = tuple(pisos)
    out = {} if x is None else {
        pet: G.Borda("esquerda", x, "painéis", (casa_piso,) if pet in SO_EM_CASA else todos) for pet in PETS}
    if degraus:
        out |= {pet: G.Borda("degraus", None, "degraus", todos) for pet in SOBEM_DEGRAUS}
    return out


def _degraus(v: object) -> tuple[G.TrocaDegraus, float]:
    """(I10b) ``[geometria.degraus]`` → (a troca, a chance do glitch)."""
    t = _tabela(v, "degraus")
    erros = [f"degraus: chave desconhecida {k}" for k in t if k not in CHAVES_DEGRAUS]
    if erros:
        raise Invalida("; ".join(erros))
    if "pe" not in t or "topo" not in t:
        raise Invalida("degraus: faltam pe e topo")
    passos = t.get("passos", ())
    if not isinstance(passos, (list, tuple)) or not all(
            isinstance(d, (list, tuple)) and len(d) == 2 for d in passos):
        raise Invalida(f"degraus.passos: {passos!r} não é [[x, y], ...]")
    chance = _num(t.get("glitch", 0), "degraus.glitch")
    if not 0 <= chance <= 1:
        raise Invalida(f"degraus.glitch: {chance} fora de 0..1")
    troca = G.TrocaDegraus(_ponto(t["pe"], "degraus.pe"), _ponto(t["topo"], "degraus.topo"),
                           tuple((base(_num(x, "degraus.passos")), base(_num(y, "degraus.passos")))
                                 for x, y in passos))
    return troca, chance


def _troca(nome: object, borda_x: float | None, herdada: G.Geometria | None,
           degraus: object = None) -> object:
    if nome not in TROCAS:
        raise Invalida(f"troca: {nome!r} (vale {', '.join(TROCAS)})")
    if nome == "degraus":
        if degraus is None:
            raise Invalida("troca degraus: falta [geometria.degraus]")
        t, chance = _degraus(degraus)
        return G.Teletransporte(t, chance) if chance > 0 else t
    if nome == "escada":
        if herdada is None or not isinstance(herdada.troca, G.TrocaEscada):
            raise Invalida("troca: a escada só vale herdando a do quarto")
        return herdada.troca
    if borda_x is None:
        raise Invalida(f"troca {nome}: falta borda_pets_x")
    alt = G.TrocaBastidor(borda_x, coberta=False)
    return G.Teletransporte(alt) if nome == "teletransporte" else alt


def ler(bruto: Mapping | None, tema: str, *, vagas: object = (), frentes: Mapping[str, G.Frente] | None = None
        ) -> tuple[G.Geometria | None, list[str]]:
    """A ``Geometria`` do tema ``tema`` a partir da tabela ``[geometria]`` (``bruto``), as ``[[vaga]]`` do
    tema e os ``frentes`` (piso → ``Frente`` do ``por-cima``, que a montagem conhece). Devolve
    (geometria, erros); com erro, ``None``."""
    if not isinstance(bruto, Mapping):
        return None, ["sem [geometria]"]
    erros: list[str] = [f"chave desconhecida: {k}" for k in bruto if k not in CHAVES]
    try:
        geo = _montar(bruto, tema, vagas, frentes)
    except Invalida as e:
        return None, [*erros, str(e)]
    erros += geo.validar() + _erros_do_tema(geo, bruto)
    return (None if erros else geo), erros


def _montar(bruto: Mapping, tema: str, vagas: object, frentes: Mapping[str, G.Frente] | None) -> G.Geometria:
    herda = bruto.get("herda", "")
    if herda not in HERDAS:
        raise Invalida(f"herda: {herda!r} (vale \"\" ou \"santuario\")")
    pai = G.SANTUARIO if herda == "santuario" else None
    if pai is None:
        faltam = [k for k in OBRIGATORIAS if k not in bruto]
        if "casa" not in _tabela(bruto.get("pontos", {}), "pontos") and bruto.get("casa", "casa") == "casa":
            faltam.append("pontos.casa")
        if faltam:
            raise Invalida(f"faltam {', '.join(faltam)} (um tema do zero precisa delas)")
    pisos = ({n: base(_num(y, f"pisos.{n}")) for n, y in _tabela(bruto["pisos"], "pisos").items()}
             if "pisos" in bruto else dict(pai.pisos))
    limites = ({n: _faixa(f, f"limites.{n}") for n, f in _tabela(bruto["limites"], "limites").items()}
               if "limites" in bruto else dict(pai.limites))
    pontos = dict(pai.pontos) if pai is not None else {}
    if "pontos" in bruto:
        novos = _pontos(bruto["pontos"], "pontos")
        pontos = novos if pai is None or not novos else {**pontos, **novos}
    casa = str(bruto.get("casa", pai.casa if pai is not None else "casa"))
    borda_x = (base(_num(bruto["borda_pets_x"], "borda_pets_x")) if "borda_pets_x" in bruto
               else (pai.bordas["gata"].x if pai is not None else None))
    troca = _troca(bruto["troca"], borda_x, pai, bruto.get("degraus")) if "troca" in bruto else pai.troca
    if "degraus" in bruto and bruto.get("troca") != "degraus":
        raise Invalida("degraus: só com troca = \"degraus\"")
    rotinas = dict(pai.rotinas) if pai is not None else {}
    for r, p in _tabela(bruto.get("rotinas", {}), "rotinas").items():
        if not isinstance(p, str):
            raise Invalida(f"rotinas.{r}: {p!r} não é nome de ponto")
        if p:
            rotinas[str(r)] = p
        else:
            rotinas.pop(str(r), None)   # D5: "" = fora do sorteio neste cenário
    if "parapeito" in bruto.get("pontos", {}) and "parapeito" not in bruto.get("rotinas", {}):
        rotinas["parapeito"] = "parapeito"   # o tema tem o seu: ela se debruça nele, não no ``corrimao``
    itens = dict(pai.itens) if pai is not None else {}
    if "itens" in bruto:
        t = _tabela(bruto["itens"], "itens")
        itens = {str(k): str(v) for k, v in t.items()} if (pai is None or not t) else {**itens, **t}
    ocupados = dict(pai.ocupados) if pai is not None else {}
    if "ocupados" in bruto:
        t = _tabela(bruto["ocupados"], "ocupados")
        novos = {}
        for n, v in t.items():
            if not (isinstance(v, (list, tuple)) and len(v) == 3 and isinstance(v[2], (list, tuple))):
                raise Invalida(f"ocupados.{n}: {v!r} não é [x0, x1, [pisos]]")
            lo, hi = _faixa(v[:2], f"ocupados.{n}")
            novos[str(n)] = (lo, hi, tuple(str(p) for p in v[2]))
        ocupados = novos if pai is None or not t else {**ocupados, **novos}
    pets = _tabela(bruto.get("pets", {}), "pets")
    for pet in pets:
        if pet not in PETS:
            raise Invalida(f"pets.{pet}: pet desconhecido (vale {', '.join(PETS)})")
    gata = dict(pai.gata_pontos) if pai is not None else {}
    pk = dict(pai.pikachu_pontos) if pai is not None else {}
    outros = {n: dict(v) for n, v in pai.pets_pontos.items()} if pai is not None else {}
    for pet, tab in pets.items():
        t = _pontos(tab, f"pets.{pet}")
        if pet == "gata":
            gata = t if pai is None or not t else {**gata, **t}
        elif pet == "pikachu":
            pk = t if pai is None or not t else {**pk, **t}
        else:
            outros[pet] = t if pai is None or not t else {**outros.get(pet, {}), **t}
    outros = {n: v for n, v in outros.items() if v}
    sob = set(pai.sobreposicoes_ok) if pai is not None else set()
    for v in bruto.get("sobreposicoes_ok", ()):
        if not (isinstance(v, (list, tuple)) and len(v) == 3):
            raise Invalida(f"sobreposicoes_ok: {v!r} não é [ponto, ocupante, item]")
        sob.add(tuple(str(c) for c in v))
    balao = _caixa(bruto["balao"], "balao") if "balao" in bruto else (
        pai.balao if pai is not None else G.SANTUARIO.balao)
    piso_casa = pontos.get(casa, (0.0, next(iter(pisos), "")))[1]
    sobe = isinstance(troca, G.TrocaDegraus) or (
        isinstance(troca, G.Teletransporte) and isinstance(troca.alternativa, G.TrocaDegraus))
    novas = pai is None or "borda_pets_x" in bruto or "pisos" in bruto or sobe
    bordas = _bordas(pisos, piso_casa, borda_x, sobe) if novas else dict(pai.bordas)
    gata_fica = bruto.get("gata_fica", pai.gata_fica if pai is not None else None) or None
    poleiros = None
    if "poleiro" in bruto:
        lista = bruto["poleiro"]
        if not isinstance(lista, (list, tuple)):
            raise Invalida("poleiro: não é [[geometria.poleiro]]")
        poleiros = tuple((str(_tabela(p, "poleiro").get("nome", "")), str(p.get("grupo", "")),
                          _num(p.get("x"), "poleiro.x"), _num(p.get("y"), "poleiro.y")) for p in lista)
    elif pai is None:
        poleiros = ()     # do zero: sem poleiro, o corvo não entra (§1.5)
    vg, vg_op = {}, {}
    for v in vagas or ():
        t = _tabela(v, "vaga")
        nome = str(t.get("nome", ""))
        vg[nome] = _caixa(t.get("caixa"), f"vaga {nome}")
        op = {}
        if "escala" in t:  # (o líder) escala inteira, sem filtro
            e = t["escala"]
            if isinstance(e, bool) or not isinstance(e, int) or not 1 <= e <= 4:
                raise Invalida(f"vaga {nome}: escala {e!r} não é inteira de 1 a 4")
            op["escala"] = e
        if "virar" in t:  # (o líder) espelhado, olhando para a direita
            if not isinstance(t["virar"], bool):
                raise Invalida(f"vaga {nome}: virar {t['virar']!r} não é true/false")
            op["virar"] = t["virar"]
        if op:
            vg_op[nome] = op
    s = G.SANTUARIO
    return G.Geometria(
        nome="santuario", tema=tema, pisos=pisos, limites=limites, pontos=pontos, casa=casa, rotinas=rotinas,
        gata_pontos=gata, pikachu_pontos=pk, troca=troca, bordas=bordas, itens=itens, arte=s.arte,
        grade=s.grade,
        frentes=dict(frentes if frentes is not None else (pai.frentes if pai is not None else {})),
        balao=balao, balao_folga=s.balao_folga, larguras=s.larguras, ocupados=ocupados,
        sobreposicoes_ok=frozenset(sob), folga=s.folga, pets_pontos=outros,
        gata_fica=gata_fica if gata_fica in gata else None, vagas=vg, vagas_opcoes=vg_op,
        poleiros=poleiros)


def _erros_do_tema(geo: G.Geometria, bruto: Mapping) -> list[str]:
    """O que o ``validar()`` do quarto não confere e um tema pode errar."""
    erros = []
    if geo.casa not in geo.pontos:
        return erros   # o validar já disse
    for tabela, valores in (("gata", geo.gata_pontos), ("pikachu", geo.pikachu_pontos),
                            *geo.pets_pontos.items()):
        for ponto in valores:
            if ponto not in geo.pontos:
                erros.append(f"pets.{tabela}: {ponto!r} não é ponto dela")
        if valores and geo.casa not in valores:
            erros.append(f"pets.{tabela}: falta o ponto da casa ({geo.casa!r})")
    g = bruto.get("gata_fica")
    if g and g not in geo.gata_pontos:
        erros.append(f"gata_fica: {g!r} não é ponto da gata")
    for nome, (_x, _y, w, h) in geo.vagas.items():
        if not nome or w <= 0 or h <= 0:
            erros.append(f"vaga {nome!r}: caixa vazia")
    for nome, _grupo, x, y in geo.poleiros or ():
        if not nome or not (0 <= x <= sp.QHD[0] and 0 <= y <= sp.QHD[1]):
            erros.append(f"poleiro {nome!r}: fora da tela")
    if isinstance(geo.troca_a_pe, G.TrocaBastidor) and len(geo.pisos) > 1 and not geo.bordas:
        erros.append("troca pela borda sem borda_pets_x")
    return erros


def pets_do_tema(geo: G.Geometria) -> frozenset[str]:
    """(§2.5) Os pets que entram no cenário desta geometria: no quarto (e nos temas herdados), todos; num tema
    do zero, só os que têm tabela."""
    if not geo.tema:
        return frozenset(PETS)
    return frozenset({"gata"} if geo.gata_pontos else set()) | (
        {"pikachu"} if geo.pikachu_pontos else set()) | {p for p, t in geo.pets_pontos.items() if t}


def com_frentes(geo: G.Geometria, frentes: Mapping[str, G.Frente]) -> G.Geometria:
    return replace(geo, frentes=dict(frentes))


def frente_do_arquivo(caminho: Path, x: float, y: float) -> G.Frente:
    """O ``por-cima`` de um piso como ``Frente``: o arquivo (caminho absoluto, fora do repo) e o canto em px
    QHD."""
    return G.Frente(str(caminho), base(x), base(y), sp.BASE_K)


__all__ = ["CHAVES", "CHAVES_DEGRAUS", "HERDAS", "Invalida", "PETS", "SOBEM_DEGRAUS", "TROCAS", "com_frentes",
           "frente_do_arquivo", "hash_normalizado", "ler", "normalizar", "pets_do_tema"]
