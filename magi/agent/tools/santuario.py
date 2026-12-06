"""``santuario_tema``: troca o tema de uma camada do santuário do HUD (specs/santuario-pecas §12.6).

Só grava a escolha (``santuario_pecas.gravar_escolha``, o mesmo arquivo do menu da bandeja): o HUD aberto
vigia esse arquivo e troca sozinho, com a magia dela, até 2 s depois. Com o HUD fechado, vale quando ele
abrir. Os temas que existem vêm da mesma função do menu; nome que não existe não grava nada: ela diz quais há.
Com o tema de um jogo valendo (``santuario_jogo.ativo``, Pedro em 2026-12-03), nada é gravado: ela diz que o
tema do jogo está ativo. Os temas de jogo (``santuario_jogo.temas_de_jogo``, Pedro em 2026-12-05: "só com o
jogo") ela nem lista nem escolhe: só valem com o jogo deles aberto.
"""

from __future__ import annotations

import asyncio
import logging
import re
import sys
import unicodedata
from collections.abc import Mapping
from importlib import import_module
from pathlib import Path
from types import ModuleType
from typing import Any

from magi.agent.tools.base import arg_str
from magi.common.contracts import ActionResult, Expression, ToolSpec, TurnContext
from magi.core.actions.hud import HUD_PROCESS_PATTERN, Runner, default_runner

log = logging.getLogger(__name__)

HUD_DIR = Path(__file__).resolve().parents[3] / "hud"

#: Camada → como ela diz ("o fundo").
CAMADAS = {"fundo": "o fundo", "cenario": "o cenário", "graficos": "os gráficos"}
_DA_CAMADA = {"fundo": "do fundo", "cenario": "do cenário", "graficos": "dos gráficos"}
DE_SEMPRE = "o de sempre"
_NOMES_BASE = frozenset({"base", "de-sempre", "o-de-sempre", "normal", "padrao", "original", "antigo"})

SAY_QUAL_CAMADA = "Em qual parte: fundo, cenário ou gráficos?"
SAY_FALHOU = "Não consegui guardar o tema."
SAY_SEM_HUD = "Não achei os temas do santuário."
SAY_JOGO_ATIVO = "Agora está valendo o tema do jogo. Quando o jogo fechar, dá para trocar."
SAY_SO_COM_JOGO = "O {tema} é o tema de um jogo: só vale com ele aberto, e aí entra sozinho."

SANTUARIO_TEMA_SPEC = ToolSpec(
    name="santuario_tema",
    description=(
        "Troca o tema do santuário (a tela do HUD), uma camada por vez: fundo (o céu e a cidade), cenario "
        "(a varanda) ou graficos (as molduras dos cards). Para as três, chame três vezes. tema: o nome que "
        "ele disse; \"base\" volta ao de sempre. Para saber quais existem, chame com tema vazio: nada muda. "
        "Se ele não disse a camada, pergunte."
    ),
    parameters={
        "type": "object",
        "properties": {
            "camada": {"type": "string", "enum": list(CAMADAS)},
            "tema": {"type": "string", "description": "Nome do tema, \"base\", ou vazio para só listar"},
        },
        "required": ["camada", "tema"],
    },
)


def carregar_pecas() -> ModuleType:
    """``hud/wired/santuario_pecas.py`` (sem Qt nem numpy). O HUD não é pacote: ``hud/`` vai no fim do
    ``sys.path``, para não cobrir nada do núcleo."""
    if str(HUD_DIR) not in sys.path:
        sys.path.append(str(HUD_DIR))
    return import_module("wired.santuario_pecas")


def carregar_jogo() -> ModuleType:
    """``hud/wired/santuario_jogo.py`` (sem Qt): diz se o tema de um jogo está valendo."""
    carregar_pecas()
    return import_module("wired.santuario_jogo")


def _slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def achar_tema(dito: str, temas: list[str], base: str) -> str | None:
    """O tema que ele disse: sem acento nem caixa, ou o único que começa por isso; ``None`` = não existe."""
    alvo = _slug(dito)
    if not alvo:
        return None
    por_slug = {_slug(t): t for t in temas}
    if alvo in por_slug:
        return por_slug[alvo]
    if alvo in _NOMES_BASE:
        return base
    com = [t for s, t in por_slug.items() if t != base and s.startswith(alvo + "-")]
    return com[0] if len(com) == 1 else None


def _lista(nomes: list[str]) -> str:
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1]


class SantuarioTemaTool:
    """Grava a escolha; ``serial``: dois pedidos da mesma volta não se atropelam no arquivo."""

    serial = True
    danger = False
    spec = SANTUARIO_TEMA_SPEC

    def __init__(self, pecas: ModuleType | None = None, runner: Runner = default_runner,
                 jogo: ModuleType | None = None) -> None:
        self._pecas, self._run, self._jogo = pecas, runner, jogo

    @property
    def name(self) -> str:
        return self.spec.name

    def _temas_de_jogo(self) -> frozenset[str]:
        """Os temas de jogo (fora da escolha à mão); sem como ler, nenhum."""
        try:
            jg = self._jogo = self._jogo or carregar_jogo()
            return frozenset(jg.temas_de_jogo())
        except Exception as e:  # noqa: BLE001 - sem como saber: segue como sempre
            log.warning("santuário: não li os temas de jogo (%s)", type(e).__name__)
            return frozenset()

    async def run(self, args: Mapping[str, Any], ctx: TurnContext, text: str = "") -> ActionResult:
        camada = _slug(arg_str(args, "camada"))
        if camada not in CAMADAS:
            return ActionResult(ok=False, speech=SAY_QUAL_CAMADA, expression=Expression.CONFUSED)
        return await asyncio.to_thread(self._trocar, camada, arg_str(args, "tema"))

    def _trocar(self, camada: str, dito: str) -> ActionResult:
        try:
            pc = self._pecas = self._pecas or carregar_pecas()
            temas = pc.temas_da_camada(camada)
        except Exception as e:  # noqa: BLE001 - sem o HUD neste PC, ou tema quebrado: o turno segue
            log.warning("santuário: temas indisponíveis (%s)", type(e).__name__)
            return ActionResult(ok=False, speech=SAY_SEM_HUD, expression=Expression.CONFUSED)
        do_jogo = self._temas_de_jogo()
        escolhiveis = [t for t in temas if t not in do_jogo]
        nomes = [DE_SEMPRE if t == pc.BASE else t for t in escolhiveis]
        ha = (f"Só há {DE_SEMPRE}" if len(nomes) == 1 else f"Há {_lista(nomes)}") + f", {_DA_CAMADA[camada]}."
        if not dito:
            return ActionResult(ok=True, speech=ha)
        try:
            jg = self._jogo = self._jogo or carregar_jogo()
            travado = jg.ativo() is not None
        except Exception as e:  # noqa: BLE001 - sem como saber: segue como sempre
            log.warning("santuário: não li o tema do jogo (%s)", type(e).__name__)
            travado = False
        if travado:
            return ActionResult(ok=False, speech=SAY_JOGO_ATIVO)
        tema = achar_tema(dito, escolhiveis, pc.BASE)
        if tema is None:
            de_jogo = achar_tema(dito, [t for t in temas if t in do_jogo], pc.BASE)
            if de_jogo is not None and de_jogo != pc.BASE:
                return ActionResult(ok=False, speech=f"{SAY_SO_COM_JOGO.format(tema=de_jogo)} {ha}")
            return ActionResult(ok=False, speech=f"Esse tema eu não tenho. {ha}",
                                expression=Expression.CONFUSED)
        try:
            ja = pc.ler_config(fora=do_jogo).da_camada(camada) == tema
            pc.gravar_escolha(camada, tema)  # mesmo se já era: o HUD aberto pode estar noutro
        except (OSError, ValueError) as e:
            log.warning("santuário: não gravei a escolha (%s)", type(e).__name__)
            return ActionResult(ok=False, speech=SAY_FALHOU, expression=Expression.CONFUSED)
        nome = DE_SEMPRE if tema == pc.BASE else tema
        # ``pgrep``: 0 achou, 1 não achou; outro valor é falha dele, e aí não se diz que o HUD está fechado
        fechado = self._run(["pgrep", "-f", HUD_PROCESS_PATTERN]) == 1
        if fechado:
            fala = f"Guardei: {CAMADAS[camada]} com {nome}. Vale quando o HUD abrir."
            return ActionResult(ok=True, speech=fala)
        if ja:
            return ActionResult(ok=True, speech=f"{CAMADAS[camada].capitalize()}: já é {nome}.")
        return ActionResult(ok=True, speech=f"{CAMADAS[camada].capitalize()}: {nome}. Olha a magia.")


def santuario_tools(runner: Runner = default_runner) -> list[SantuarioTemaTool]:
    return [SantuarioTemaTool(runner=runner)]
