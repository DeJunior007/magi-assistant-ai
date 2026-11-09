"""Indicação da biblioteca, motivo, quanto falta e o que cabe (spec §17.7, RL.17–RL.20). Dono: IL6.4.

Funções puras sobre os tipos da §17.1. ``infos``: appid → :class:`InfoLoja`; ``duracoes``: chave →
:class:`Duracao`; ``recentes``: chaves indicadas nos últimos ``nao_repetir_dias``; ``recusas``: chave →
quantas vezes recusou; ``pesos_tag``: tabela ``[tags]`` do seed.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping, Sequence

from magi.games.config import TIERS_PROTON, GamesConfig
from magi.games.pontuacao import fmt_horas, fmt_num, fmt_tempo, parados, ranking_jogos
from magi.games.tipos import Duracao, Indicacao, InfoLoja, Jogo, Pedido, StatusJogo

PESO_DEV = 1.5
PESO_FRANQUIA = 2.0
PESO_QUERO = 1.0
FATOR_RECUSA = 0.5
MAX_MESMA_TAG = 2
_CANDIDATO_STATUS = frozenset({None, "nunca_abri", "quero_jogar"})
_COOP_ONLINE_LAN = frozenset({"online co-op", "lan co-op"})
_TIER_PT = {"borked": "quebrado", "bronze": "bronze", "silver": "prata", "gold": "ouro",
            "platinum": "platina", "native": "nativo"}


def _cf(xs: Sequence[str]) -> set[str]:
    return {x.casefold() for x in xs}


def _info(jogo: Jogo, infos: Mapping[int, InfoLoja]) -> InfoLoja | None:
    return infos.get(jogo.appid) if jogo.appid is not None else None


def _duracao(jogo: Jogo, info: InfoLoja | None, duracoes: Mapping[str, Duracao]) -> Duracao | None:
    return duracoes.get(jogo.chave) or (info.hltb if info is not None else None)


def _restante(jogo: Jogo, duracao: Duracao | None) -> float | None:
    if duracao is None or duracao.principal is None:
        return None
    return duracao.principal - (jogo.minutos or 0) / 60


def _e_coop(info: InfoLoja | None, jogadores: int | None) -> bool:
    if info is None:
        return False  # sem categorias da loja: "não sei", não indica
    cats = _cf(info.categorias)
    if jogadores is not None and jogadores > 2:
        return bool(cats & _COOP_ONLINE_LAN)
    return any("co-op" in c or "coop" in c or "multi-player" in c or "multiplayer" in c for c in cats)


def _abaixo(tier: str | None, limite: str) -> bool:
    if tier is None or tier not in TIERS_PROTON or limite not in TIERS_PROTON:
        return False
    return TIERS_PROTON.index(tier) < TIERS_PROTON.index(limite)


def aviso_proton(info: InfoLoja | None, cfg: GamesConfig) -> str:
    """``", mas no Linux roda {tier}"`` abaixo de ``proton_avisa_abaixo``; senão ``""``."""
    tier = info.proton if info is not None else None
    if not _abaixo(tier, cfg.proton_avisa_abaixo):
        return ""
    return f", mas no Linux roda {_TIER_PT.get(tier or '', tier)}"


def indicar_biblioteca(
    jogos: Sequence[Jogo],
    status: Mapping[str, StatusJogo],
    infos: Mapping[int, InfoLoja],
    duracoes: Mapping[str, Duracao],
    cfg: GamesConfig,
    agora: float,
    pedido: Pedido,
    recentes: set[str],
    recusas: Mapping[str, int],
    pesos_tag: Mapping[str, float],
    parecido: Jogo | None,
) -> list[Indicacao]:
    """Candidatos nunca abertos / ``quero_jogar`` pontuados pelo top (passos 1–8 da §17.7)."""
    # 1. top (ou só o "tipo X")
    if parecido is not None:
        top: list[tuple[Jogo, float]] = [(parecido, 1.0)]
    else:
        rk = [(j, c.total) for j, c in ranking_jogos(jogos, status, cfg, agora)[: cfg.top_favoritos]]
        maior = max((t for _, t in rk), default=0.0)
        top = [(j, t / maior) for j, t in rk if t > 0] if maior > 0 else []
    top_jogos = [j for j, _ in top]
    top_chaves = {j.chave for j in top_jogos}

    # 2. peso das tags
    peso: dict[str, float] = {}
    for j, norm in top:
        info = _info(j, infos)
        for tag in dict.fromkeys(_cf(info.tags) if info else ()):
            peso[tag] = peso.get(tag, 0.0) + norm
    for tag, p in pesos_tag.items():
        peso[tag.casefold()] = peso.get(tag.casefold(), 0.0) + float(p)
    devs_top = set().union(*(_cf(j.desenvolvedores) for j in top_jogos)) if top_jogos else set()
    fran_top = set().union(*(_cf(j.franquias) for j in top_jogos)) if top_jogos else set()

    # 3–6. candidatos, nota e filtros do pedido
    notas: list[tuple[float, Jogo, InfoLoja | None]] = []
    for j in jogos:
        st = status.get(j.chave)
        st_nome = st.status if st is not None else None
        if j.minutos or st_nome not in _CANDIDATO_STATUS or j.oculto_steam:
            continue
        if j.chave in recentes or j.chave in top_chaves:
            continue
        info = _info(j, infos)
        if info is not None and info.proton in cfg.proton_esconde:
            continue
        if pedido.tipo == "coop" and not _e_coop(info, pedido.jogadores):
            continue
        if pedido.horas is not None:
            r = _restante(j, _duracao(j, info, duracoes))
            if r is None or r > pedido.horas:
                continue
        nota = sum(peso.get(t, 0.0) for t in _cf(info.tags)) if info is not None else 0.0
        nota += PESO_DEV * len(_cf(j.desenvolvedores) & devs_top)
        nota += PESO_FRANQUIA * len(_cf(j.franquias) & fran_top)
        if st_nome == "quero_jogar":
            nota += PESO_QUERO
        nota *= FATOR_RECUSA ** max(0, int(recusas.get(j.chave, 0)))
        notas.append((nota, j, info))
    notas.sort(key=lambda t: (-t[0], t[1].nome.casefold(), t[1].chave))

    # 7. variedade: no máximo 2 com a mesma 1ª tag entre os fala_max primeiros
    frente: list[tuple[float, Jogo, InfoLoja | None]] = []
    resto: list[tuple[float, Jogo, InfoLoja | None]] = []
    contagem: dict[str, int] = {}
    for item in notas:
        info = item[2]
        tag1 = info.tags[0].casefold() if info is not None and info.tags else None
        if len(frente) < cfg.fala_max:
            if tag1 is not None and contagem.get(tag1, 0) >= MAX_MESMA_TAG:
                resto.append(item)
                continue
            if tag1 is not None:
                contagem[tag1] = contagem.get(tag1, 0) + 1
            frente.append(item)
        else:
            resto.append(item)
    resto.sort(key=lambda t: (-t[0], t[1].nome.casefold(), t[1].chave))

    out: list[Indicacao] = []
    for nota, j, info in frente + resto:
        ind = Indicacao(j.nome, "biblioteca", "", chave=j.chave, appid=j.appid, instalado=j.instalado,
                        info=info, pontos=nota)
        out.append(dataclasses.replace(
            ind, motivo=motivo(ind, top_jogos, jogo=j, cfg=cfg, agora=agora, infos=infos)))

    # 8. "hoje": o 1º parado entra em 2º
    if pedido.tipo == "hoje" and parecido is None:
        for pj, conta in parados(jogos, status, cfg, agora):
            info = _info(pj, infos)
            if pj.chave in recentes or (info is not None and info.proton in cfg.proton_esconde):
                continue
            ind = Indicacao(pj.nome, "parado", "", chave=pj.chave, appid=pj.appid,
                            instalado=pj.instalado, info=info, pontos=conta.total)
            ind = dataclasses.replace(ind, motivo=motivo(ind, top_jogos, jogo=pj, cfg=cfg, agora=agora))
            out.insert(min(1, len(out)), ind)
            break
    return out


def _fav_com(top: Sequence[Jogo], pred) -> Jogo | None:
    return next((t for t in top if pred(t)), None)


def motivo(
    ind: Indicacao,
    top: Sequence[Jogo],
    *,
    jogo: Jogo | None = None,
    cfg: GamesConfig | None = None,
    agora: float = 0.0,
    ultima_conquista: str | None = None,
    infos: Mapping[int, InfoLoja] | None = None,
) -> str:
    """Uma frase, na ordem do que pesou mais ("é do mesmo estúdio do {fav}…", "é da série…",
    "tem {tag1} e {tag2}, como {fav}", parado: "você tem {h} h e parou há {tempo}"), mais o aviso do
    Proton abaixo de ``cfg.proton_avisa_abaixo``. ``jogo``: o candidato na biblioteca (devs,
    franquias, horas); ``ultima_conquista``: nome da última conquista do parado, se houver;
    ``infos``: appid → :class:`InfoLoja` do top, para o molde das tags (sem ele, esse molde não entra)."""
    cfg = cfg or GamesConfig()
    aviso = aviso_proton(ind.info, cfg)

    if ind.origem == "novo":
        return uma_frase(ind.motivo) + aviso

    if ind.origem == "parado":
        minutos = jogo.minutos if jogo is not None else None
        ultima = jogo.ultima_vez if jogo is not None else None
        frase = f"você tem {fmt_horas(minutos)}"
        if ultima is not None:
            t = fmt_tempo(agora - ultima)
            frase += " e parou hoje" if t == "hoje" else f" e parou há {t}"
        if ultima_conquista:
            frase += f", a última conquista foi {uma_frase(ultima_conquista)}"
        return frase + aviso

    # biblioteca: o molde que pesou mais
    opcoes: list[tuple[float, str]] = []
    if jogo is not None:
        for f in jogo.franquias:
            if _fav_com(top, lambda t, f=f: f.casefold() in _cf(t.franquias)):
                opcoes.append((PESO_FRANQUIA, f"é da série {f}"))
                break
        devs = _cf(jogo.desenvolvedores)
        fav = _fav_com(top, lambda t: bool(devs & _cf(t.desenvolvedores)))
        if fav is not None:
            frase = f"é do mesmo estúdio do {fav.nome}"
            if fav.minutos:
                frase += f", que você jogou {fmt_horas(fav.minutos)}"
            opcoes.append((PESO_DEV, frase))
    if ind.info is not None and infos:
        meus = list(dict.fromkeys(ind.info.tags))
        melhor: tuple[int, Jogo | None, list[str]] = (0, None, [])
        for t in top:
            ti = infos.get(t.appid) if t.appid is not None else None
            if ti is None:
                continue
            delas = _cf(ti.tags)
            comuns = [x for x in meus if x.casefold() in delas]
            if len(comuns) > melhor[0]:
                melhor = (len(comuns), t, comuns)
        n, fav, comuns = melhor
        if fav is not None:
            tags = f"{comuns[0]} e {comuns[1]}" if n >= 2 else comuns[0]
            # cada tag em comum vale ~ a pontuação normalizada de um favorito (≤ 1)
            opcoes.append((min(n, 2) * 0.9, f"tem {tags}, como {fav.nome}"))
    if opcoes:
        frase = max(opcoes, key=lambda o: o[0])[1]
    else:
        frase = "está na sua biblioteca e você ainda não abriu"
    return frase + aviso


def uma_frase(texto: str) -> str:
    """Só a 1ª frase, sem o ponto final e sem quebra de linha."""
    t = " ".join(texto.split())
    for i, c in enumerate(t):
        if c in ".!?" and (i + 1 == len(t) or t[i + 1] == " "):
            return t[:i].strip()
    return t.strip()


def quanto_falta(jogo: Jogo, duracao: Duracao | None) -> str:
    """Frase com o que falta pela duração do HLTB menos as horas jogadas (RL.20)."""
    if duracao is None or duracao.principal is None:
        return f"não sei a duração de {jogo.nome}"
    jogadas = (jogo.minutos or 0) / 60
    principal = _h(duracao.principal)
    falta = duracao.principal - jogadas
    if jogadas <= 0:
        return f"a história principal de {jogo.nome} dura umas {principal}"
    if falta <= 0:
        return (f"você já jogou {fmt_horas(jogo.minutos)} de {jogo.nome}, mais que as {principal} "
                "da história principal")
    return (f"faltam umas {_h(falta)} da história principal de {jogo.nome} "
            f"(dura {principal} e você jogou {fmt_horas(jogo.minutos)})")


def _h(horas: float) -> str:
    return f"{round(horas)} h" if horas >= 10 else f"{fmt_num(horas)} h"


def cabe(
    jogos: Sequence[Jogo],
    status: Mapping[str, StatusJogo],
    duracoes: Mapping[str, Duracao],
    horas: float,
) -> list[Jogo]:
    """Jogos cujo restante (HLTB principal − jogadas) cabe em ``horas`` (RL.20)."""
    itens: list[tuple[float, Jogo]] = []
    for j in jogos:
        st = status.get(j.chave)
        if j.oculto_steam or (st is not None and st.status in ("zerado", "nao_curti")):
            continue
        r = _restante(j, duracoes.get(j.chave))
        if r is not None and 0 < r <= horas:
            itens.append((r, j))
    # o que mais aproveita as horas primeiro
    itens.sort(key=lambda t: (-t[0], t[1].nome.casefold()))
    return [j for _, j in itens]
