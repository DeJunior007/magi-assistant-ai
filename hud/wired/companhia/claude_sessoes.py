"""O que cada sessão do Claude Code está fazendo, a partir da fila de eventos do hook
(``hud/tools/claude_hook.py``). Puro, sem Qt nem relógio: a hora vem de fora.

"Trabalhando" é um pedido aberto, não um processo aberto: a aba do editor fica aberta o dia todo.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import StrEnum

EVENTOS = frozenset({"prompt", "stop", "limite", "caiu", "parou", "fim", "pergunta", "notify", "segue",
                     "agente+", "agente-", "ok", "fail", "volta", "ci"})
AGENTE_MAX_S = 90 * 60.0  # agente que morreu sem avisar (a mediana de um é 15 min)
PRESO_S = 3 * 3600.0  # pedido sem nenhum sinal há tanto tempo: o Claude fechou sem avisar
SOBRA_S = 90.0  # o turno parou com agentes rodando, eles acabaram e ninguém retomou: acabou


@dataclass(frozen=True)
class Evento:
    n: int  # ordem na fila, sempre crescente
    t: float
    ev: str
    proj: str = ""
    s: str = ""
    ag: str = ""
    cl: tuple[str, ...] = ()
    bg: int | None = None
    main: bool = False


def ler(linha: bytes | str, n: int = 0) -> Evento | None:
    """Uma linha do arquivo, ou ``None`` se não for um evento."""
    try:
        d = json.loads(linha)
        cl = d.get("cl")
        bg = d.get("bg")
        ev = Evento(n, float(d["t"]), str(d["ev"]), str(d.get("proj") or ""), str(d.get("s") or ""),
                    str(d.get("ag") or ""), tuple(map(str, cl)) if isinstance(cl, list) else (),
                    bg if isinstance(bg, int) else None, bool(d.get("main")))
    except (ValueError, TypeError, KeyError, AttributeError):
        return None
    return ev if ev.ev in EVENTOS else None


class Estado(StrEnum):
    TRABALHANDO = "trabalhando"
    ESPERANDO = "esperando"  # ele precisa responder
    TERMINOU = "terminou"
    LIMITE = "limite"


@dataclass
class Sessao:
    id: str
    proj: str
    estado: Estado = Estado.TERMINOU
    desde: float = 0.0  # quando entrou neste estado
    pedido_em: float | None = None  # o pedido aberto; ``None`` = não vimos começar
    pedido_n: int = 0
    visto_em: float = 0.0
    parou_em: float | None = None  # o turno parou, mas ainda há agente rodando
    agentes: dict[str, float] = field(default_factory=dict)  # hash → início

    def ha(self, agora: float) -> float:
        return max(0.0, agora - self.desde)


@dataclass(frozen=True)
class Fim:
    """Um pedido que acabou (não quer dizer que deu certo)."""
    s: str
    proj: str
    n: int  # o pedido
    t: float
    dur_s: float


@dataclass(frozen=True)
class Resumo:
    trabalhando: int
    esperando: int
    limite: int
    agentes: int
    mais_velho_s: float  # há quanto tempo roda o pedido mais antigo


class Sessoes:
    def __init__(self) -> None:
        self.por_id: dict[str, Sessao] = {}

    def aplicar(self, e: Evento) -> Fim | None:
        """Atualiza a sessão do evento; devolve o pedido que acabou de terminar."""
        if e.ev in ("ci", "volta"):
            return None
        chave = e.s or f"?{e.proj}"
        if e.ev == "fim":
            self.por_id.pop(chave, None)
            return None
        s = self.por_id.get(chave)
        if s is None:
            s = self.por_id[chave] = Sessao(chave, e.proj, desde=e.t)
        s.visto_em = e.t
        if e.ev == "prompt":
            s.proj = e.proj or s.proj
            s.pedido_em, s.pedido_n, s.parou_em = e.t, e.n, None
            self._mudar(s, Estado.TRABALHANDO, e.t)
        elif e.ev in ("pergunta", "notify"):
            self._mudar(s, Estado.ESPERANDO, e.t)
        elif e.ev in ("segue", "ok", "fail"):
            if s.estado == Estado.ESPERANDO and (e.ev == "segue" or not e.ag):  # agente não responde
                self._mudar(s, Estado.TRABALHANDO, e.t)
            if e.ev == "segue":
                s.parou_em = None
        elif e.ev == "agente+" and e.ag:
            s.agentes[e.ag] = e.t
        elif e.ev == "agente-":
            s.agentes.pop(e.ag, None)
            if e.bg == 0:
                s.agentes.clear()
        elif e.ev == "stop":
            if e.bg == 0:
                s.agentes.clear()  # quem conta é o Claude: limpa o que morreu calado
            if e.bg or s.agentes:
                s.parou_em = e.t
                self._mudar(s, Estado.TRABALHANDO, e.t)
            else:
                return self._terminar(s, e.t)
        elif e.ev in ("limite", "caiu", "parou"):
            s.agentes.clear()
            s.pedido_em = s.parou_em = None
            self._mudar(s, Estado.LIMITE if e.ev == "limite" else Estado.TERMINOU, e.t)
        return None

    def passar(self, agora: float) -> list[Fim]:
        """O que só o tempo decide: agente que sumiu, turno que acabou junto com os agentes, sessão morta."""
        fins = []
        for chave, s in list(self.por_id.items()):
            for ag, t in list(s.agentes.items()):
                if agora - t > AGENTE_MAX_S:
                    del s.agentes[ag]
            if s.parou_em is not None and not s.agentes and agora - s.visto_em > SOBRA_S:
                fim = self._terminar(s, s.visto_em)
                if fim is not None:
                    fins.append(fim)
            if agora - s.visto_em > PRESO_S and not s.agentes:
                del self.por_id[chave]
        return fins

    def _terminar(self, s: Sessao, t: float) -> Fim | None:
        fim = Fim(s.id, s.proj, s.pedido_n, t, t - s.pedido_em) if s.pedido_em is not None else None
        s.pedido_em = s.parou_em = None
        self._mudar(s, Estado.TERMINOU, t)
        return fim

    @staticmethod
    def _mudar(s: Sessao, estado: Estado, t: float) -> None:
        if s.estado != estado:
            s.estado, s.desde = estado, t

    # ---------------------------------------------------------------- perguntas

    def em(self, estado: Estado) -> list[Sessao]:
        """As sessões neste estado, a mais antiga primeiro."""
        return sorted((s for s in self.por_id.values() if s.estado == estado), key=lambda s: s.desde)

    def agentes(self) -> int:
        return sum(len(s.agentes) for s in self.por_id.values())

    def resumo(self, agora: float) -> Resumo:
        rodando = self.em(Estado.TRABALHANDO)
        inicio = min((s.pedido_em for s in rodando if s.pedido_em is not None), default=agora)
        return Resumo(len(rodando), len(self.em(Estado.ESPERANDO)), len(self.em(Estado.LIMITE)),
                      self.agentes(), max(0.0, agora - inicio))


__all__ = ["Estado", "Evento", "Fim", "Resumo", "Sessao", "Sessoes", "ler"]
