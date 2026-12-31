"""Detector do dia de trabalho com o Claude Code (condessa-companhia v1 a v21), sobre a fila do hook.
Dono: Rodada companhia, V1.

Lê ``snap.claude.eventos`` (``companhia.claude_sessoes``), decide o que merece reação e entrega **uma por
vez**: o ``Disparo`` leva a chave do baralho (``v1``…), a variante e, no ``fmt``, os campos da fala e
``fala`` (``False`` = só o gesto). Cada id tem o seu limite; por cima deles:

- 25 s entre duas reações daqui; uma fala a cada 4 min e 6 por hora (``v2`` e ``v4`` não esperam);
- em jogo só passa ``v2``; em foco (``v20``) só ``v2``, ``v4`` e ``v11``; com ele fora, só ``v2``;
- de madrugada ou com ele mal, nada de zoeira.

``ctx`` que sai daqui: ``claude_sessoes`` (o estado, para o clique nela), ``claude_foco`` (a situação
``foco`` do teto) e ``claude_esperando``. O que passa de um dia para o outro (uma vez por dia, último uso
de cada projeto) fica em ``claude-vida.json``, ao lado do estado da atividade.
"""

from __future__ import annotations

import json
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .. import gravador
from ..companhia.claude_projetos import Projetos
from ..companhia.claude_sessoes import Estado, Evento, Fim, Sessoes
from . import atividade
from .contratos import Disparo

MIN, H, DIA = 60.0, 3600.0, 86400.0
RECENTE_S = 2 * MIN  # evento mais velho só monta o estado (o HUD abriu agora, o PC acordou)
GESTO_S = 25.0
FALA_S, FALAS_HORA = 4 * MIN, 6
AUSENTE_S = 3 * MIN  # sem mouse nem teclado há isso: o aviso espera ele
FORA_S = 15 * MIN  # v7
TERMINOU_S, LONGO_S = 5 * MIN, 15 * MIN  # v1
DEGRAUS = ((0.0, "olha"), (2 * MIN, "padrao"), (5 * MIN, "demora"))  # v2
ESPERA_MAX_S = 30 * MIN  # degrau que o PC dormindo pulou não sai depois disso
EQUIPE, ASSENTA_S = 3, 20.0  # v3: a rajada de agentes assenta antes de ela contar
JANELA_S = 5 * H  # v5: sem a hora do reset, o pior caso
COMPANHIA_S, COMPANHIA_CADA_S = 10 * MIN, 30 * MIN  # v6
VERMELHO_N, VERMELHO_S, VERDE_CADA_S = 2, 10 * MIN, 30 * MIN  # v8
MURO_N, MURO_S = 5, 30 * MIN  # v9
COMMITS_N, COMMITS_S = 10, 30 * MIN  # v13
PARADO_S = 7 * DIA  # v18
FRENTES, FRENTES_S = 4, 30 * MIN  # v19
FOCO_N, FOCO_S, FOCO_PAUSA_S, FOCO_DURA_S = 5, 15 * MIN, 5 * MIN, 10 * MIN  # v20
FECHA_H, FECHA_PAUSA_S, FECHA_MIN = 18, 30 * MIN, 5  # v21
VIRA_H = 4  # o dia dela vira às 4h

#: da mais urgente para a que pode esperar
ORDEM = ("v2", "v4", "v12", "v11", "v7", "v1", "v10", "v8", "v5", "v14", "v9", "v18", "v16", "v17", "v21",
         "v3", "v15", "v19", "v13", "v6", "v20")
SEM_ESPERAR = frozenset({"v2", "v4"})
FURA_FOCO = frozenset({"v2", "v4", "v11"})
ZOEIRA = frozenset({"v15", "v18", "v19"})
#: chave ou chave/variante → (gesto de ``companhia.corpo.GESTOS`` ou de rotina, prioridade no corpo)
GESTOS: dict[str, tuple[str, int]] = {
    "v1": ("acenar", 2), "v1/longo": ("orgulhosa", 2), "v2/olha": ("olhar", 1), "v2": ("acenar", 2),
    "v2/demora": ("emburrar", 2), "v3": ("teclar", 1), "v4": ("surpresa", 2), "v5": ("pular", 1),
    "v6": ("comer", 1), "v7": ("orgulhosa", 2), "v8": ("pular", 2), "v9": ("pensar", 1),
    "v10": ("orgulhosa", 2), "v11": ("confusa", 2), "v12": ("brava", 2), "v13": ("pular", 1),
    "v13/brilho": ("piscar", 1), "v14": ("bocejar", 2), "v15": ("surpresa", 1), "v16": ("teclar", 1),
    "v17": ("acenar", 1), "v18": ("feliz", 1), "v19": ("confusa", 1), "v20": ("teclar", 1),
    "v21": ("orgulhosa", 1),
}


def dia(t: float) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(t - VIRA_H * H))


def _hora(t: float) -> int:
    return time.localtime(t).tm_hour


@dataclass
class Pedido:
    chave: str
    motivo: str
    ate: float  # validade
    variante: str | None = None
    fmt: dict = field(default_factory=dict)
    guarda: bool = False  # espera a vez de falar, em vez de sair só com o gesto
    desde: float = 0.0  # não sai antes


class Vigia:
    def __init__(self, projetos: Projetos | None = None, arquivo: Path | None = None) -> None:
        self.projetos = projetos or Projetos()
        self.arquivo = arquivo or atividade.ESTADO_FILE.with_name("claude-vida.json")
        self.sessoes = Sessoes()
        self.visto = 0
        self.ligado = False  # o hook novo já mandou um pedido
        self.pedidos: list[Pedido] = []
        self.ultima = -1e18  # última reação e as últimas falas
        self.falas: deque[float] = deque(maxlen=FALAS_HORA)
        self.prompts: deque[tuple[float, str]] = deque(maxlen=400)
        self.commits: deque[float] = deque(maxlen=400)
        self.degraus: dict[tuple[str, float], int] = {}  # (sessão, desde) → degraus já dados
        self.falhas: dict[tuple[str, str], list[float]] = {}
        self.vermelho: dict[str, tuple[float, int]] = {}
        self.enquanto_fora: list[Fim] = []
        self.fora_desde: float | None = None
        self.equipe: dict | None = None
        self.acompanhou: set[tuple[str, int]] = set()
        self.foco_ate = 0.0
        self.limite_em = -1e18
        self.janela_ate = 0.0  # v4: uma por janela
        self.volta_em: float | None = None  # v5
        self.hoje = ""
        self.conta = {"prompts": 0, "agentes": 0, "projetos": set()}
        self.memo = self._abrir()

    # ---------------------------------------------------------------- memória

    def _abrir(self) -> dict:
        try:
            d = json.loads(self.arquivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = {}
        d = d if isinstance(d, dict) else {}
        return {k: {a: float(t) for a, t in (d.get(k) if isinstance(d.get(k), dict) else {}).items()
                    if isinstance(t, (int, float))} for k in ("marcas", "uso")}

    def _marcar(self, nome: str, t: float) -> None:
        self.memo["marcas"][nome] = t
        self._gravar(t)

    def _gravar(self, t: float) -> None:
        self.memo["marcas"] = {k: v for k, v in self.memo["marcas"].items() if t - v < 7 * DIA}
        gravador.depois(self.arquivo, json.dumps(self.memo, ensure_ascii=False))

    def _faz(self, nome: str, t: float) -> float:
        return t - self.memo["marcas"].get(nome, -1e18)

    def _uma_por_dia(self, nome: str, t: float, vezes: int = 1) -> bool:
        """Ainda cabe hoje? Se cabe, já conta."""
        for i in range(vezes):
            marca = self.memo["marcas"].get(f"{nome}#{i}")
            if marca is None or dia(marca) != dia(t):
                self._marcar(f"{nome}#{i}", t)
                return True
        return False

    def _pedir(self, chave: str, motivo: str, t: float, vale_s: float = MIN, variante: str | None = None,
               guarda: bool = False, desde: float = 0.0, proj: str | None = None, **fmt) -> None:
        if proj is not None:
            fmt["projeto"] = self.projetos.falar(proj)
        self.pedidos.append(Pedido(chave, motivo, t + vale_s, variante, fmt, guarda, desde))

    # ---------------------------------------------------------------- eventos

    def evento(self, e: Evento, agora: float, madrugada: bool, ausente: bool, janela: float | None) -> None:
        novo = agora - e.t <= RECENTE_S
        fim = self.sessoes.aplicar(e)
        self._virar(e.t)
        if fim is not None:
            if fim.t - fim.dur_s > self.limite_em:  # pedido feito depois do limite e respondido: já voltou
                self.volta_em = None
                self.pedidos = [p for p in self.pedidos if p.chave != "v5"]
            self._acabou(fim, novo, ausente)
        if e.ev == "prompt":
            self._prompt(e, novo)
        elif e.ev == "agente+":
            self.conta["agentes"] += 1
        elif e.ev == "limite":
            self._limite(e.t, novo, janela)
        elif self.volta_em is not None and e.ev == "volta":
            self.volta_em = None
            if novo:
                self._pedir("v5", "a cota voltou", e.t, 3 * H, guarda=True)
        elif e.ev in ("ok", "fail"):
            self._comando(e, novo, madrugada, ausente)
        elif e.ev == "ci" and novo:
            self._ci(e)

    def _virar(self, t: float) -> None:
        if dia(t) > self.hoje:
            self.hoje = dia(t)
            self.conta = {"prompts": 0, "agentes": 0, "projetos": set()}

    def _prompt(self, e: Evento, novo: bool) -> None:
        self.ligado = True
        t, proj = e.t, e.proj
        self.conta["prompts"] += 1
        self.conta["projetos"].add(proj)
        self.prompts.append((t, proj))
        self.pedidos = [p for p in self.pedidos if not (p.chave == "v1" and p.fmt.get("_s") == e.s)]
        antes = self.memo["uso"].get(proj)
        self.memo["uso"][proj] = max(t, antes or 0.0)
        manha = _hora(t) >= 5
        primeiro_no_projeto = manha and self._uma_por_dia(f"v17:{proj}", t)
        primeiro = manha and self._uma_por_dia("v16", t)
        self._gravar(t)
        if not novo:
            return
        if primeiro:
            self._pedir("v16", "primeiro pedido do dia", t, 5 * MIN)
        if antes is not None and t - antes >= PARADO_S:  # fora da lista pode ser de cliente: sem graça
            self._pedir("v18", "projeto parado que voltou", t, 5 * MIN, proj=proj,
                        variante=None if self.projetos.conhecido(proj) else "sobrio")
        if primeiro_no_projeto:
            self._onde_paramos(proj, t)
        frentes = {p for tp, p in self.prompts if t - tp <= FRENTES_S}
        if len(frentes) >= FRENTES and self._uma_por_dia("v19", t):
            self._pedir("v19", "vários projetos em meia hora", t, projetos=len(frentes))
        seguidos = [tp for tp, _ in self.prompts if t - tp <= FOCO_S]
        if len(seguidos) >= FOCO_N and all(b - a <= FOCO_PAUSA_S for a, b in zip(seguidos, seguidos[1:],
                                                                                strict=False)):
            if t > self.foco_ate:
                self._pedir("v20", "ele engatou", t)
            self.foco_ate = t + FOCO_DURA_S

    def _onde_paramos(self, proj: str, t: float) -> None:
        nota = self.projetos.nota(proj)
        if nota is None:
            return
        item, n = nota.pendencias[0], len(nota.pendencias)
        dias = None
        if nota.data:
            try:
                dias = round((time.mktime(time.strptime(dia(t), "%Y-%m-%d"))
                              - time.mktime(time.strptime(nota.data, "%Y-%m-%d"))) / DIA)
            except (ValueError, OverflowError):
                pass
        fmt: dict[str, Any] = {"pendencias": n}
        variante = None if n >= 2 else "aberta"
        if item:
            fmt["pendencia"] = item
            variante = "ontem" if dias == 1 else "aberta"
            if dias is None or dias >= 7:  # nota velha: ela diz de quando é
                if dias is None:
                    return
                variante = "velha"
                fmt["dia"] = f"{int(nota.data[8:])}/{nota.data[5:7]}"
        elif n < 2 or dias is None or dias >= 7:
            return
        self._pedir("v17", "primeira sessão do dia no projeto", t, 15 * MIN, variante, True, proj=proj, **fmt)

    def _acabou(self, f: Fim, novo: bool, ausente: bool) -> None:
        if f.dur_s < TERMINOU_S or not novo:
            return
        if ausente:
            self.enquanto_fora.append(f)
        else:
            self._terminou(f)

    def _terminou(self, f: Fim, t: float | None = None) -> None:
        self._pedir("v1", f"pedido de {f.dur_s / 60:.0f} min acabou", f.t if t is None else t, MIN,
                    "longo" if f.dur_s >= LONGO_S else None, proj=f.proj, minutos=int(f.dur_s // 60),
                    dur_s=f.dur_s, _s=f.s)

    def _limite(self, t: float, novo: bool, janela: float | None) -> None:
        repetido = t < self.janela_ate  # as sessões que caem juntas são uma notícia só
        self.limite_em = t
        if not repetido:
            fim = janela if janela is not None and t < janela <= t + JANELA_S else t + JANELA_S
            self.janela_ate = fim
        self.volta_em = self.janela_ate
        if repetido:
            return
        if novo:
            self._pedir("v4", "a cota acabou", t, 10 * MIN, guarda=True)

    def _comando(self, e: Evento, novo: bool, madrugada: bool, ausente: bool) -> None:
        t, proj = e.t, e.proj
        for c in e.cl:
            if c == "outro":
                continue
            chave = (proj, c)
            if e.ev == "fail":
                n = self.falhas[chave] = [x for x in self.falhas.get(chave, []) if t - x <= MURO_S] + [t]
                if len(n) >= MURO_N and self._faz("v9", t) >= H:
                    self._marcar("v9", t)
                    if novo:
                        self._pedir("v9", f"{len(n)} falhas de {c} em meia hora", t, 5 * MIN,
                                    "calma" if madrugada else "cinco" if len(n) == MURO_N else None,
                                    proj=proj)
                if c == "teste":
                    desde, k = self.vermelho.get(proj, (t, 0))
                    self.vermelho[proj] = (desde, k + 1)
                continue
            self.falhas.pop(chave, None)
            if c == "teste":
                self._verde(proj, t, novo)
            elif c == "deploy" and self._faz(f"v10:{proj}", t) >= H:
                self._marcar(f"v10:{proj}", t)
                if novo:
                    self._pedir("v10", "deploy acabou bem", t, 5 * MIN, proj=proj)
            elif c == "commit":
                self._commit(t, novo, ausente)
            elif c == "push" and e.main and novo and not self.projetos.main_normal(proj) \
                    and not madrugada and self._uma_por_dia("v15", t, 2):
                self._pedir("v15", "push na principal", t, proj=proj)

    def _verde(self, proj: str, t: float, novo: bool) -> None:
        desde, n = self.vermelho.pop(proj, (t, 0))
        if n and (n >= VERMELHO_N or t - desde >= VERMELHO_S) and self._faz(f"v8:{proj}", t) >= VERDE_CADA_S:
            self._marcar(f"v8:{proj}", t)
            if novo:
                self._pedir("v8", f"{n} falhas e depois passou", t, 2 * MIN, proj=proj)

    def _commit(self, t: float, novo: bool, ausente: bool) -> None:
        self.commits.append(t)
        if 1 <= _hora(t) < 5:
            noite = time.strftime("v14:%Y-%m-%d", time.localtime(t - 6 * H))
            if novo and not ausente and self._faz(noite, t) > DIA:
                self._marcar(noite, t)
                self._pedir("v14", "commit de madrugada", t, 2 * MIN)
            return
        primeiro = self._uma_por_dia("v13p", t)
        if not novo or self._faz("v13", t) < COMMITS_S:
            return
        self._marcar("v13", t)
        n = sum(t - x <= COMMITS_S for x in self.commits)
        self._pedir("v13", f"{n} commits em meia hora", t,
                    variante="primeiro" if primeiro else "muitos" if n >= COMMITS_N else "brilho", commits=n)

    def _ci(self, e: Evento) -> None:
        r, parada = (e.cl or ("",))[0], f"v12:{e.proj}"
        if r in ("verde", "quebrou"):
            self.memo["marcas"].pop(parada, None)  # voltou a rodar
            if r == "quebrou":
                self._pedir("v11", "a CI do push falhou", e.t, 5 * MIN, proj=e.proj)
        elif r in ("nem_comecou", "cobranca"):
            self.memo["marcas"][parada] = e.t
            if self._uma_por_dia("v12", e.t):
                self._pedir("v12", r, e.t, 10 * MIN, None if r == "cobranca" else "sem_motivo", True)

    # ---------------------------------------------------------------- o que só o tempo diz

    def passar(self, agora: float, parado: float, jogo: bool) -> None:
        ausente = parado >= AUSENTE_S
        for f in self.sessoes.passar(agora):
            self._acabou(f, agora - f.t <= RECENTE_S + MIN, ausente)
        self._volta(agora, parado, ausente)
        self._perguntas(agora)
        self._equipe(agora)
        if self.volta_em is not None and agora >= self.volta_em:
            if agora - self.volta_em < 12 * H:
                self._pedir("v5", "passou a hora do reset", agora, 12 * H, guarda=True)
            self.volta_em = None
        trabalhando = self.sessoes.em(Estado.TRABALHANDO)
        for s in trabalhando:
            pedido = (s.id, s.pedido_n)
            if s.pedido_em is None or pedido in self.acompanhou or ausente or jogo:
                continue
            ha = agora - s.pedido_em
            if ha >= COMPANHIA_S:
                self.acompanhou.add(pedido)
                if ha < 2 * COMPANHIA_S and self._faz("v6", agora) >= COMPANHIA_CADA_S:
                    self._marcar("v6", agora)
                    self._pedir("v6", "pedido comprido", agora, minutos=int(ha // 60))
        ultimo = self.prompts[-1][0] if self.prompts else None
        h = _hora(agora)
        if ((h >= FECHA_H or h < VIRA_H) and ultimo is not None and agora - ultimo >= FECHA_PAUSA_S
                and dia(ultimo) == dia(agora) == self.hoje and not trabalhando and not ausente
                and self.conta["prompts"] >= FECHA_MIN and self._uma_por_dia("v21", agora)):
            self._pedir("v21", "pausa longa depois das 18h", agora, 30 * MIN, guarda=True,
                        agentes=self.conta["agentes"], projetos=len(self.conta["projetos"]))

    def _volta(self, agora: float, parado: float, ausente: bool) -> None:
        """v7: o que terminou enquanto ele estava fora, num recado só."""
        if ausente:
            if self.fora_desde is None:
                self.fora_desde = agora - parado
            return
        fora = agora - self.fora_desde if self.fora_desde is not None else 0.0
        self.fora_desde = None
        fins, self.enquanto_fora = self.enquanto_fora, []
        if not fins:
            return
        if fora < FORA_S:
            self._terminou(fins[-1], agora)
            return
        self._pedir("v7", f"{len(fins)} acabaram com ele fora", agora, 5 * MIN,
                    None if len(fins) > 1 else "um", True, proj=fins[-1].proj, prontos=len(fins),
                    minutos=int((agora - fins[-1].t) // 60))

    def _perguntas(self, agora: float) -> None:
        abertas = {}
        for s in self.sessoes.em(Estado.ESPERANDO):
            chave = (s.id, s.desde)
            dados = abertas[chave] = self.degraus.get(chave, 0)
            ha = s.ha(agora)
            devidos = sum(ha >= d for d, _ in DEGRAUS)
            if devidos <= dados:
                continue
            abertas[chave] = devidos
            if ha > ESPERA_MAX_S:
                continue
            variante = DEGRAUS[devidos - 1][1]
            # duas esperando: um aviso só
            self.pedidos = [p for p in self.pedidos if p.chave != "v2"]
            self._pedir("v2", f"pergunta aberta há {ha / 60:.0f} min", agora, MIN, variante, proj=s.proj,
                        minutos=int(ha // 60), _s=s.id)
        self.degraus = abertas
        esperando = {s for s, _ in abertas}
        self.pedidos = [p for p in self.pedidos if p.chave != "v2" or p.fmt["_s"] in esperando]

    def _equipe(self, agora: float) -> None:
        n, op = self.sessoes.agentes(), self.equipe
        if op is None:
            if n >= EQUIPE:
                self.equipe = {"n": n, "mudou": agora, "disse": False, "fechou": False}
            return
        if n != op["n"]:
            op["n"], op["mudou"] = n, agora
        assentou = agora - op["mudou"] >= ASSENTA_S
        if n == 0 and assentou:
            self.equipe = None
        elif n >= EQUIPE and assentou and not op["disse"]:
            op["disse"] = True
            self._pedir("v3", f"{n} agentes ao mesmo tempo", agora, 2 * MIN, "abriu", agentes=n)
        elif n == EQUIPE - 1 and op["disse"] and not op["fechou"]:
            op["fechou"] = True
            self._pedir("v3", "a operação está fechando", agora, 2 * MIN, "fechando", agentes=n)

    # ---------------------------------------------------------------- a vez

    def _cabe(self, p: Pedido, agora: float, jogo: bool, ausente: bool, quieto: bool) -> bool:
        if p.chave == "v2":
            return True
        if jogo or ausente or (agora < self.foco_ate and p.chave not in FURA_FOCO | {"v20"}):
            return False
        if p.chave == "v5":
            return 6 <= _hora(agora) < 23
        return not (quieto and p.chave in ZOEIRA)

    def escolher(self, agora: float, jogo: bool, ausente: bool, quieto: bool,
                 bom_dia_ha: float = 1e18) -> Disparo | None:
        """A reação deste tick, ou ``None``."""
        self.pedidos = [p for p in self.pedidos if agora <= p.ate]
        fala_livre = (not self.falas or agora - self.falas[-1] >= FALA_S) and (
            len(self.falas) < FALAS_HORA or agora - self.falas[0] >= H)
        for p in sorted(self.pedidos, key=lambda p: ORDEM.index(p.chave)):
            if agora - self.ultima < GESTO_S and p.chave != "v2":
                continue
            if not self._cabe(p, agora, jogo, ausente, quieto):
                continue
            muda = p.chave == "v20" or p.variante in ("olha", "brilho") or (
                p.chave == "v16" and bom_dia_ha < 10 * MIN)  # divide a vez com o bom dia
            fala = not muda and (fala_livre or p.chave in SEM_ESPERAR)
            if p.guarda and not fala and not muda:
                continue
            self.pedidos.remove(p)
            self.ultima = agora
            if fala:
                self.falas.append(agora)
            fmt = {k: v for k, v in p.fmt.items() if k[0] != "_"}
            fmt.update(fala=fala, causa=f"{p.chave}:{agora:.0f}")
            if p.chave in FURA_FOCO:
                fmt["fura"] = "claude"
            return Disparo(p.chave, p.motivo, p.variante, fmt)
        return None


def detectar(anterior: Any, snap: Any, ctx: dict) -> list[Disparo]:
    """O dia de trabalho deste tick; sem a fila do hook, nada."""
    view = getattr(snap, "claude", None)
    eventos = getattr(view, "eventos", ())
    v: Vigia | None = ctx.get("_claude_vigia")
    if v is None:
        if not eventos:
            return []
        v = ctx["_claude_vigia"] = Vigia()
    agora = float(ctx.get("relogio") or 0.0)
    parado, jogo = float(ctx.get("inatividade_s") or 0.0), bool(ctx.get("jogo"))
    ausente = parado >= AUSENTE_S
    madrugada = bool(ctx.get("madrugada")) or _hora(agora) < 5
    if eventos and eventos[-1].n > v.visto:
        i = len(eventos)
        while i and eventos[i - 1].n > v.visto:
            i -= 1
        for e in eventos[i:]:
            v.evento(e, agora, madrugada, ausente, getattr(view, "window_end_t", None))
        v.visto = eventos[-1].n
    if not v.ligado:  # só a instalação antiga do hook: seguem as reações antigas
        return []
    v.passar(agora, parado, jogo)
    ctx["claude_ligado"], ctx["claude_sessoes"] = True, v.sessoes
    ctx["claude_foco"] = agora < v.foco_ate
    toques = getattr(ctx.get("estado"), "toques", {}).get("bom_dia")
    d = v.escolher(agora, jogo, ausente, madrugada or bool(ctx.get("pedro_mal")),
                   agora - toques[-1] if toques else 1e18)
    return [d] if d is not None else []


__all__ = ["GESTOS", "ORDEM", "Vigia", "detectar", "dia"]
