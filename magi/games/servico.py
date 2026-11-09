"""Serviço da biblioteca de jogos: o que intents e tools chamam (spec §17.9, RL.14, RL.19). Dono: IL6.6.

Todos os métodos devolvem :class:`Resposta`. Nome ambíguo (2 candidatos a menos de 0,05) → "Qual: A
ou B?"; não achado → "Não achei {x} na sua biblioteca". Resposta de lista termina a legenda com o
``biblioteca.aviso``; a fala diz "lista aproximada" só na 1ª resposta do dia.

``vigiar_steam``: laço leve da montagem que chama ``on_aberta`` quando o processo ``steam`` aparece
com o PC ligado há ≥ 10 min (``IniciativaJogos.on_steam_aberta``, §17.8).
"""

from __future__ import annotations

import asyncio
import dataclasses
import logging
from collections.abc import Awaitable, Callable, Mapping, Sequence
from datetime import datetime
from pathlib import Path

from magi.core.catalog import normalize
from magi.games import indicar as ind_mod
from magi.games import novos, pontuacao
from magi.games.config import GamesConfig
from magi.games.tipos import (
    Biblioteca,
    Duracao,
    FonteLoja,
    Hltb,
    Indicacao,
    IndicacoesRepo,
    InfoLoja,
    Jogo,
    Pedido,
    Pesquisa,
    Preco,
    Resposta,
    SessoesRepo,
    Status,
    StatusJogo,
    StatusRepo,
    chave_local,
)

log = logging.getLogger(__name__)

AMBIGUO_DELTA = 0.05
ACHOU_MIN = 0.85  # nota mínima (0–1) do ``achar`` para valer como o jogo dito (a do seed, DSJ5)
LEGENDA_MAX = 10  # itens na legenda do HUD
CABE_BUSCAR_MAX = 12  # jogos sem duração em cache consultados no HLTB por "o que cabe"
SAY_NAO_ACHEI = "Não achei {x} na sua biblioteca."
SAY_QUAL = "Qual: {a} ou {b}?"
SAY_SEM_PESQUISA = "Não consegui pesquisar agora."
SAY_NADA = "Não achei nada pra indicar agora na sua biblioteca."
SAY_SEM_PARADOS = "Nenhum jogo parado agora."
SAY_SEM_FAVORITOS = "Ainda não sei seus favoritos: não tenho horas nem o que você disse dos jogos."
SAY_SEM_ULTIMA = "Não indiquei nenhum jogo agora."
SAY_MARCAR_O_QUE = "Marco o quê de {jogo}?"
SAY_NAO_MUDOU = "{jogo} já estava marcado pelo que você disse; mantive."

_FALA_STATUS: dict[str, str] = {
    "zerado": "Anotado: você zerou {jogo}.",
    "jogando": "Anotado: você está jogando {jogo}.",
    "largado": "Anotado: você largou {jogo}.",
    "nao_curti": "Anotado: você não curtiu {jogo}.",
    "quero_jogar": "Anotado: você quer jogar {jogo}.",
    "nunca_abri": "Anotado: você nunca abriu {jogo}.",
}
_VERBO: dict[str, str] = {
    "zerado": "Zerou",
    "jogando": "Está jogando",
    "largado": "Largou",
    "nao_curti": "Não curtiu",
    "quero_jogar": "Quer jogar",
    "nunca_abri": "Nunca abriu",
}


def fmt_preco(p: Preco | None) -> str:
    """``"R$ 59,90"`` (com ``", -30%"``); ``Preco(0)`` = ``"grátis"``; ``None`` = ``""``."""
    if p is None:
        return ""
    if p.centavos == 0:
        return "grátis"
    reais = f"{p.centavos / 100:.2f}".replace(".", ",")
    moeda = "R$" if p.moeda == "BRL" else p.moeda
    return f"{moeda} {reais}" + (f", -{p.desconto_pct}%" if p.desconto_pct else "")


def _cap(texto: str) -> str:
    return texto[:1].upper() + texto[1:] if texto else texto


def _ponto(texto: str) -> str:
    return texto if texto.endswith((".", "?", "!")) else texto + "."


def _juntar(itens: Sequence[str], conj: str = "ou") -> str:
    if len(itens) <= 1:
        return "".join(itens)
    return "; ".join(itens[:-1]) + f"; {conj} " + itens[-1]


def _chave_indicada(ind: Indicacao) -> str:
    """Chave gravada em ``game_indicacoes``: a do jogo ou ``nome:<slug>`` (novo sem appid)."""
    return ind.chave or "nome:" + chave_local(ind.nome).removeprefix("local:")


class ServicoJogos:
    """``lembrar(texto)``: grava uma memória ("{verbo} {jogo}: {motivo}"); ``None`` = não grava."""

    def __init__(
        self,
        biblioteca: Biblioteca,
        status: StatusRepo,
        sessoes: SessoesRepo,
        indicacoes: IndicacoesRepo,
        loja: FonteLoja,
        hltb: Hltb,
        pesquisa: Pesquisa | None,
        cfg: GamesConfig,
        agora: Callable[[], float],
        lembrar: Callable[[str], Awaitable[None]] | None,
        pesos_tag: Mapping[str, float],
    ) -> None:
        self.biblioteca = biblioteca
        self.status = status
        self.sessoes = sessoes
        self.indicacoes = indicacoes
        self.loja = loja
        self.hltb = hltb
        self.pesquisa = pesquisa
        self.cfg = cfg
        self.agora = agora
        self.lembrar = lembrar
        self.pesos_tag = dict(pesos_tag)
        self._dia_aviso: object = None  # dia da última fala com "lista aproximada"
        self._falados: list[Indicacao] = []  # o que a última indicação falou
        self._resto: list[Indicacao] = []  # candidatos ainda não falados da última indicação
        self._indicado_em: float | None = None

    # -- estado da última indicação (ações e tools) ---------------------------------------------

    @property
    def indicado_em(self) -> float | None:
        """Epoch da última indicação falada (janela do "esse não"); ``None`` = nenhuma."""
        return self._indicado_em

    @property
    def ultima_indicada(self) -> str | None:
        """Nome do 1º jogo da última indicação falada (alvo do "por quê?")."""
        return self._falados[0].nome if self._falados else None

    # -- auxiliares -----------------------------------------------------------------------------

    async def _status_map(self) -> dict[str, StatusJogo]:
        return {s.chave: s for s in await self.status.todos()}

    def _infos(self, jogos: Sequence[Jogo]) -> dict[int, InfoLoja]:
        out: dict[int, InfoLoja] = {}
        for j in jogos:
            if j.appid is None:
                continue
            try:
                info = self.loja.get(j.appid)  # só cache: nada de rede no turno
            except Exception:  # noqa: BLE001 - cache quebrado não derruba a resposta
                log.debug("jogos: sem info em cache de %s", j.appid, exc_info=True)
                info = None
            if info is not None:
                out[j.appid] = info
        return out

    def _duracoes(self, jogos: Sequence[Jogo]) -> dict[str, Duracao]:
        out: dict[str, Duracao] = {}
        for j in jogos:
            try:
                d = self.hltb.get(j.chave)
            except Exception:  # noqa: BLE001
                d = None
            if d is not None:
                out[j.chave] = d
        return out

    def _aviso_na_fala(self) -> bool:
        """``True`` só na 1ª resposta de lista do dia (fuso da máquina)."""
        dia = datetime.fromtimestamp(self.agora()).date()
        if self._dia_aviso == dia:
            return False
        self._dia_aviso = dia
        return True

    def _lista(self, fala: str, linhas: Sequence[str]) -> Resposta:
        aviso = self.biblioteca.aviso
        if aviso and self.biblioteca.aproximada and self._aviso_na_fala():
            fala = fala.rstrip(".") + " (lista aproximada)."
        legenda = "\n".join([*linhas[:LEGENDA_MAX], *([f"— {aviso}"] if aviso else [])])
        return Resposta(fala=fala, legenda=legenda)

    def _achar(self, nome: str) -> Jogo | Resposta:
        """O jogo dito, ou a :class:`Resposta` de "não achei" / "qual: A ou B?"."""
        nome = (nome or "").strip()
        if not nome:
            return Resposta("Qual jogo?", ok=False)
        cands = [(j, s) for j, s in self.biblioteca.achar(nome, 3) if s >= ACHOU_MIN]
        if not cands:
            return Resposta(SAY_NAO_ACHEI.format(x=nome), ok=False)
        q = normalize(nome)
        exatos = [j for j, _ in cands if normalize(j.nome) == q]
        if len(exatos) == 1:  # "Hollow Knight" × "Hollow Knight: Silksong" dão 100 no _score
            return exatos[0]
        if len(cands) >= 2 and cands[0][1] - cands[1][1] < AMBIGUO_DELTA:
            return Resposta(SAY_QUAL.format(a=cands[0][0].nome, b=cands[1][0].nome), ok=False)
        return cands[0][0]

    def _duracao_txt(self, chave: str | None, info: InfoLoja | None) -> str:
        d = None
        if chave is not None:
            try:
                d = self.hltb.get(chave)
            except Exception:  # noqa: BLE001
                d = None
        d = d or (info.hltb if info is not None else None)
        if d is None or d.principal is None:
            return ""
        return f"~{pontuacao.fmt_num(d.principal)} h de história (HLTB)"

    def _linha(self, ind: Indicacao) -> str:
        extras = [x for x in (self._duracao_txt(ind.chave, ind.info),
                              fmt_preco(ind.info.preco if ind.info else None)) if x]
        cauda = f" [{'; '.join(extras)}]" if extras else ""
        return f"- {ind.nome}: {ind.motivo}{cauda}"

    async def _registrar_falados(self, falados: list[Indicacao], resto: list[Indicacao]) -> None:
        self._falados, self._resto = falados, resto
        self._indicado_em = self.agora()
        if not falados:
            return
        try:
            await self.indicacoes.registrar([_chave_indicada(i) for i in falados], self._indicado_em)
        except Exception:  # noqa: BLE001 - banco caiu: a resposta sai mesmo assim
            log.exception("jogos: não gravei as indicações")

    def _fala_indicacoes(self, falados: Sequence[Indicacao], abre: str = "Que tal") -> str:
        itens = []
        for i in falados:
            preco = fmt_preco(i.info.preco if i.info else None) if i.origem == "novo" else ""
            itens.append(f"{i.nome} ({preco}): {i.motivo}" if preco else f"{i.nome}: {i.motivo}")
        return f"{abre} {_juntar(itens)}."

    # -- métodos do serviço ---------------------------------------------------------------------

    async def indicar(self, pedido: Pedido) -> Resposta:
        if pedido.tipo == "novos":
            return await self._indicar_novos()
        jogos = self.biblioteca.jogos()
        status = await self._status_map()
        parecido: Jogo | None = None
        if pedido.parecido_com:
            achado = self._achar(pedido.parecido_com)
            if isinstance(achado, Resposta):
                return achado
            parecido = achado
        agora = self.agora()
        recentes = await self.indicacoes.recentes(agora - self.cfg.nao_repetir_dias * 86400)
        recusas = await self.indicacoes.recusas()
        inds = ind_mod.indicar_biblioteca(
            jogos, status, self._infos(jogos), self._duracoes(jogos), self.cfg, agora, pedido,
            recentes, recusas, self.pesos_tag, parecido,
        )
        # sem nada em comum com os favoritos (nota 0) só entra se não sobrar outro
        inds = [i for i in inds if i.pontos > 0 or i.origem == "parado"] or inds
        if not inds:
            return dataclasses.replace(self._lista(SAY_NADA, []), ok=False)
        n = max(1, self.cfg.fala_max)
        await self._registrar_falados(inds[:n], inds[n:])
        return self._lista(self._fala_indicacoes(inds[:n]), [self._linha(i) for i in inds])

    async def _indicar_novos(self) -> Resposta:
        if self.pesquisa is None:
            return Resposta(SAY_SEM_PESQUISA, ok=False)
        status = await self._status_map()
        inds = await novos.sugerir(self.pesquisa, self.loja, self.biblioteca, status, self.cfg,
                                   agora=self.agora())
        if not inds:
            return Resposta(SAY_SEM_PESQUISA, ok=False)
        inds = [dataclasses.replace(i, motivo=ind_mod.motivo(i, [], cfg=self.cfg)) for i in inds]
        n = max(1, self.cfg.fala_max)
        await self._registrar_falados(inds[:n], inds[n:])
        linhas = [self._linha(i) for i in inds]
        return Resposta(self._fala_indicacoes(inds[:n], "Pra comprar:"), "\n".join(linhas))

    async def favoritos(self) -> Resposta:
        agora = self.agora()
        rk = [(j, c) for j, c in pontuacao.ranking_jogos(
            self.biblioteca.jogos(), await self._status_map(), self.cfg, agora)[: self.cfg.top_favoritos]
              if c.total > 0]
        if not rk:
            return Resposta(SAY_SEM_FAVORITOS, ok=False)
        n = max(1, self.cfg.fala_max)
        nomes = [f"{j.nome} ({pontuacao.fmt_horas(j.minutos)})" if j.minutos else j.nome for j, _ in rk[:n]]
        fala = f"Pelas horas e pelo que você disse: {_juntar(nomes, 'e')}."
        linhas = [f"{k}. {j.nome}: {pontuacao.explicar(c)}" for k, (j, c) in enumerate(rk, 1)]
        return self._lista(fala, linhas)

    async def parados(self) -> Resposta:
        agora = self.agora()
        lista = pontuacao.parados(self.biblioteca.jogos(), await self._status_map(), self.cfg, agora)
        if not lista:
            return self._lista(SAY_SEM_PARADOS, [])
        inds = [
            dataclasses.replace(i, motivo=ind_mod.motivo(i, [], jogo=j, cfg=self.cfg, agora=agora))
            for j, c in lista
            for i in [Indicacao(j.nome, "parado", "", chave=j.chave, appid=j.appid,
                                instalado=j.instalado, pontos=c.total)]
        ]
        n = max(1, self.cfg.fala_max)
        fala = f"Parados: {_juntar([f'{i.nome}: {i.motivo}' for i in inds[:n]], 'e')}."
        return self._lista(fala, [self._linha(i) for i in inds])

    async def por_que(self, nome: str) -> Resposta:
        achado = self._achar(nome)
        if isinstance(achado, Resposta):
            return achado
        jogo = achado
        indicado = next((i for i in self._falados + self._resto if i.chave == jogo.chave), None)
        conta = pontuacao.favorito(jogo, await self.status.get(jogo.chave), self.cfg, self.agora())
        partes = []
        if indicado is not None:
            partes.append(f"indiquei porque {indicado.motivo}")
        if conta.partes:
            partes.append(f"a conta dele: {pontuacao.explicar(conta)}")
        if not partes:
            partes.append("não pontua: sem horas, sem conquistas e você não disse nada dele")
        fala = _ponto(f"{jogo.nome}: " + "; ".join(partes))
        return Resposta(fala, fala)

    async def marcar(
        self,
        nome: str,
        status: Status | None = None,
        gosto: int | None = None,
        nota: int | None = None,
        motivo: str | None = None,
    ) -> Resposta:
        achado = self._achar(nome)
        if isinstance(achado, Resposta):
            return achado
        jogo = achado
        if status is None and gosto is None and nota is None:
            return Resposta(SAY_MARCAR_O_QUE.format(jogo=jogo.nome), ok=False)
        if gosto is not None:
            gosto = max(-2, min(2, int(gosto)))
        if nota is not None:
            nota = max(1, min(5, int(nota)))
        s = StatusJogo(jogo.chave, jogo.nome, status, gosto, nota, fonte="fala", atualizado_em=self.agora())
        if not await self.status.marcar(s):
            return Resposta(SAY_NAO_MUDOU.format(jogo=jogo.nome))
        if status is not None:
            fala = _FALA_STATUS[status].format(jogo=jogo.nome)
        elif gosto is not None:
            fala = (f"Anotado: você {'adora' if gosto >= 2 else 'gosta de' if gosto > 0 else 'não gosta de'}"
                    f" {jogo.nome}.") if gosto != 0 else f"Anotado: {jogo.nome} tanto faz pra você."
        else:
            fala = f"Anotado: nota {nota} para {jogo.nome}."
        motivo = " ".join((motivo or "").split())
        if motivo and self.lembrar is not None:
            verbo = (_VERBO[status] if status is not None
                     else "Adora" if (gosto or 0) >= 2 else "Gosta de" if (gosto or 0) > 0
                     else "Não gosta de" if (gosto or 0) < 0 else f"Deu nota {nota} para")
            try:
                await self.lembrar(f"{verbo} {jogo.nome}: {motivo}")
            except Exception:  # noqa: BLE001 - a memória é bônus; o status já foi gravado
                log.exception("jogos: não consegui guardar o motivo")
        return Resposta(fala)

    async def quanto_falta(self, nome: str) -> Resposta:
        achado = self._achar(nome)
        if isinstance(achado, Resposta):
            return achado
        dur = await self.hltb.duracao(achado.nome, achado.chave)
        fala = _ponto(_cap(ind_mod.quanto_falta(achado, dur)))
        return Resposta(fala, fala, ok=dur is not None and dur.principal is not None)

    async def cabe(self, horas: float) -> Resposta:
        jogos = self.biblioteca.jogos()
        status = await self._status_map()
        duracoes = self._duracoes(jogos)
        fora = {"zerado", "nao_curti"}
        sem = [j for j in jogos if j.chave not in duracoes and not j.oculto_steam
               and (status.get(j.chave) is None or status[j.chave].status not in fora)]
        sem.sort(key=lambda j: (not j.instalado, -(j.minutos or 0), j.nome.casefold()))
        for j in sem[:CABE_BUSCAR_MAX]:
            try:
                d = await self.hltb.duracao(j.nome, j.chave)
            except Exception:  # noqa: BLE001
                d = None
            if d is not None:
                duracoes[j.chave] = d
        h = pontuacao.fmt_num(horas)
        if not any(d.principal is not None for d in duracoes.values()):
            return Resposta(f"Não sei a duração dos seus jogos, então não sei o que cabe em {h} h.", ok=False)
        cabem = ind_mod.cabe(jogos, status, duracoes, horas)
        if not cabem:
            return self._lista(f"Pelo que eu sei da duração, nada cabe em {h} h.", [])
        n = max(1, self.cfg.fala_max)
        linhas = [f"- {_cap(ind_mod.quanto_falta(j, duracoes.get(j.chave)))}" for j in cabem]
        return self._lista(f"Em {h} h cabe: {_juntar([j.nome for j in cabem[:n]])}.", linhas)

    async def recusar_ultima(self) -> Resposta:
        if not self._falados:
            return Resposta(SAY_SEM_ULTIMA, ok=False)
        agora = self.agora()
        for i in self._falados:
            try:
                await self.indicacoes.recusar(_chave_indicada(i), agora)
            except Exception:  # noqa: BLE001
                log.exception("jogos: não gravei a recusa")
        n = max(1, self.cfg.fala_max)
        prox, resto = self._resto[:n], self._resto[n:]
        await self._registrar_falados(prox, resto)
        if not prox:
            self._indicado_em = None
            return Resposta("Tá, anotado. Não tenho outro pra indicar agora.")
        return Resposta(self._fala_indicacoes(prox, "Tá. Então"), "\n".join(self._linha(i) for i in prox))


# -- Steam aberta (montagem) -----------------------------------------------------------------------

STEAM_POLL_S = 30.0
STEAM_UPTIME_MIN_S = 600.0


def steam_rodando(proc: Path) -> bool:
    """Algum ``/proc/<pid>/comm`` é ``steam``? Só lê ``comm`` (barato)."""
    try:
        dirs = list(proc.iterdir())
    except OSError:
        return False
    for d in dirs:
        if not d.name.isdigit():
            continue
        try:
            if (d / "comm").read_text().strip() == "steam":
                return True
        except OSError:
            continue
    return False


def uptime_s(proc: Path) -> float:
    """Segundos desde o boot (``/proc/uptime``); ``0`` se não der para ler."""
    try:
        return float((proc / "uptime").read_text().split()[0])
    except (OSError, ValueError, IndexError):
        return 0.0


async def vigiar_steam(
    on_aberta: Callable[[], Awaitable[None]],
    proc: Path = Path("/proc"),
    intervalo_s: float = STEAM_POLL_S,
    dormir: Callable[[float], Awaitable[object]] = asyncio.sleep,
    voltas: int | None = None,
) -> None:
    """Chama ``on_aberta`` quando o processo ``steam`` aparece (não estava na volta anterior) com o
    PC ligado há ≥ 10 min. A 1ª volta só anota o estado (Steam que já estava aberta na subida não
    conta). ``voltas``: para nos testes (``None`` = para sempre)."""
    antes: bool | None = None
    k = 0
    while voltas is None or k < voltas:
        k += 1
        agora = steam_rodando(proc)
        if antes is False and agora and uptime_s(proc) >= STEAM_UPTIME_MIN_S:
            try:
                await on_aberta()
            except Exception:  # noqa: BLE001 - o laço não morre por uma fala
                log.exception("jogos: falha no aviso de Steam aberta")
        antes = agora
        await dormir(intervalo_s)
