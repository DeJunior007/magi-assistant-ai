"""Jogos novos para comprar, pela pesquisa com fontes (spec §17.7, RL.19). Dono: IL6.4.

O prompt só leva nomes (nada de horas exatas nem dado pessoal); a resposta vem uma linha por jogo,
``Nome | motivo curto``, só premissa, sem enredo.
"""

from __future__ import annotations

import dataclasses
import logging
import re
from collections.abc import Mapping, Sequence

from magi.core.catalog import _Key, _score, normalize
from magi.games.config import GamesConfig
from magi.games.indicar import uma_frase
from magi.games.pontuacao import ranking_jogos
from magi.games.tipos import Biblioteca, FonteLoja, Indicacao, InfoLoja, Pesquisa, StatusJogo, chave_steam

log = logging.getLogger(__name__)

NOTA_MIN = 0.85
MAX_TENHO = 150  # nomes da biblioteca no prompt; o filtro de verdade é no código
_MARCADOR = re.compile(r"^\s*(?:[-*•]+|\d+[.)])\s*")
_CITACAO = re.compile(r"\[\d+(?:,\s*\d+)*\]")


def _lista(rotulo: str, nomes: Sequence[str]) -> str:
    limpos = [" ".join(n.split()) for n in nomes if n and n.strip()]
    return f"{rotulo}: {'; '.join(dict.fromkeys(limpos))}." if limpos else ""


def montar_prompt(
    top: Sequence[str],
    zerados: Sequence[str],
    nao_curti: Sequence[str],
    tenho: Sequence[str],
    n: int,
) -> str:
    """Pede ``n`` jogos **de PC** que ele não tem, no formato ``Nome | motivo curto``."""
    linhas = [
        f"Sugira {n} jogos de PC (à venda na Steam) que eu ainda não tenho, no estilo dos que eu mais gosto.",
        _lista("Meus favoritos", top),
        _lista("Já zerei", zerados),
        _lista("Não curti (evite parecidos)", nao_curti),
        _lista("Já tenho (não sugira)", list(tenho)[:MAX_TENHO]),
        "Responda só com uma linha por jogo, no formato: Nome | motivo curto",
        "O motivo é uma frase curta sobre a premissa e o estilo de jogo, sem enredo nem spoiler.",
    ]
    return "\n".join(x for x in linhas if x)


def _linhas(answer: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for bruta in answer.splitlines():
        if "|" not in bruta:
            continue
        linha = _CITACAO.sub("", _MARCADOR.sub("", bruta)).replace("**", "").strip().strip("|")
        nome, _, mot = linha.partition("|")
        nome = nome.strip().strip("\"'“”")
        mot = mot.strip().strip("|").strip()
        if not nome or normalize(nome) in ("nome", "jogo") or set(nome) <= set("-: "):
            continue
        out.append((nome, mot))
    return out


async def _seguro(coro):
    try:
        return await coro
    except Exception as e:  # noqa: BLE001 - loja fora do ar não derruba a sugestão
        log.warning("jogos novos: loja falhou: %s", type(e).__name__)
        return None


async def sugerir(
    pesquisa: Pesquisa,
    loja: FonteLoja,
    biblioteca: Biblioteca,
    status: Mapping[str, StatusJogo],
    cfg: GamesConfig,
    *,
    agora: float,
    top: Sequence[str] = (),
) -> list[Indicacao]:
    """≤ ``novos_max`` indicações ``origem="novo"`` com preço e info, sem o que ele tem, já marcou ou
    é ``borked``. Pesquisa falhou → ``[]``. ``top``: nomes dos favoritos (vazio = calcula pelo
    ``ranking``); nada é gravado no ``game_status``."""
    jogos = biblioteca.jogos()
    if not top:
        rk = ranking_jogos(jogos, status, cfg, agora)[: cfg.top_favoritos]
        top = [j.nome for j, c in rk if c.total > 0]
    zerados = [s.nome for s in status.values() if s.status == "zerado"]
    nao_curti = [s.nome for s in status.values() if s.status == "nao_curti"]
    prompt = montar_prompt(top, zerados, nao_curti, [j.nome for j in jogos], cfg.novos_max)
    try:
        res, _ = await pesquisa.lookup(prompt)
    except Exception as e:  # noqa: BLE001 - pesquisa falhou = "não consegui pesquisar agora"
        log.warning("jogos novos: pesquisa falhou: %s", type(e).__name__)
        return []
    if res is None or not res.answer:
        return []

    appids = {j.appid for j in jogos if j.appid is not None}
    chaves = {j.chave for j in jogos} | set(status)
    marcados = [_Key(s.nome) for s in status.values() if s.nome]
    vistos: set[str] = set()
    out: list[Indicacao] = []
    for nome, mot in _linhas(res.answer):
        if len(out) >= cfg.novos_max:
            break
        norm = normalize(nome)
        if not norm or norm in vistos:
            continue
        vistos.add(norm)
        if any(s >= NOTA_MIN for _, s in biblioteca.achar(nome, 1)):  # achar: nota 0..1
            continue
        if any(_score(norm, k)[0] / 100 >= NOTA_MIN for k in marcados):  # _score: 0..100
            continue
        appid = await _seguro(loja.buscar(nome))
        if appid is not None and (appid in appids or chave_steam(appid) in chaves):
            continue
        info: InfoLoja | None = None
        if appid is not None:
            info = await _seguro(loja.info(appid))
            if info is not None and info.proton in cfg.proton_esconde:
                continue
            preco = await _seguro(loja.preco(appid))
            if preco is not None:
                info = dataclasses.replace(info, preco=preco) if info else InfoLoja(appid, preco=preco)
        out.append(Indicacao(
            nome, "novo", uma_frase(mot) if mot else "foi o que a pesquisa trouxe",
            chave=chave_steam(appid) if appid is not None else None, appid=appid, info=info,
        ))
    return out
