"""Reações novas n1 a n49 (ata ``2026-12-31-conversa-com-escolhas`` §5): limites, memória e a saída comum.

``soltar`` é o único caminho para virar ``Disparo``: confere o limite da reação e marca. Com jogo aberto,
estudo ou ela dormindo nada sai e o limite não é gasto; se o balão aparece, quem decide é o Teto do baralho.

A memória é um arquivo só (``reacoes-novas.json``, ao lado do estado da atividade), gravado inteiro e
só quando muda. Faixa, álbum e jogo entram como resumo (hash), nunca pelo nome.
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import date, datetime
from pathlib import Path
from typing import Any

from .contratos import Disparo

ARQUIVO = "reacoes-novas.json"
DIA_S = 86400.0
DORME_H, ACORDA_H = 20, 6  # o sono dela
PRESENTE_S = 300.0  # mexeu no PC há menos que isto = está aqui
# chave -> (vezes, janela em s). De um dia para cima conta por dia do calendário. Fora daqui: o evento limita.
LIMITES: dict[str, tuple[int, float]] = {
    **dict.fromkeys(("n1", "n4", "n7", "n8", "n11", "n13", "n17", "n20", "n21", "n22", "n23", "n27", "n31",
                     "n32", "n36", "n37", "n38", "n42", "n43", "n47", "n48"), (1, DIA_S)),
    **dict.fromkeys(("n2", "n5", "n9", "n16", "n34"), (1, 3 * DIA_S)),
    **dict.fromkeys(("n10", "n12", "n14", "n15", "n33", "n35", "n39", "n41", "n45", "n49"), (1, 7 * DIA_S)),
    **dict.fromkeys(("n24", "n40"), (2, 7 * DIA_S)),
    "n3": (1, 10 * DIA_S), "n18": (1, 30 * DIA_S), "n19": (1, 15 * DIA_S), "n25": (1, 14 * DIA_S),
    "n30": (1, 1800.0), "n44": (1, 2 * DIA_S),
}
# o que a memória guarda e quantas entradas (as mais velhas saem)
TAMANHO = {
    "limites": 160, "temp": 50, "fps": 80, "horas": 40, "abertura": 3, "albuns": 120, "volta": 3, "chuva": 1}


def resumo(*partes: Any) -> str:
    """Resumo curto de um nome (o arquivo não guarda o que ele ouve nem o que joga)."""
    return hashlib.sha1("\0".join(str(p) for p in partes).casefold().encode()).hexdigest()[:12]


class Memoria:
    """Dicionários pequenos que sobrevivem ao HUD fechado. ``caminho`` ``None`` = só na memória."""

    def __init__(self, caminho: Path | None) -> None:
        self.caminho = caminho
        self.suja = False
        try:
            lido = json.loads(caminho.read_text(encoding="utf-8")) if caminho else {}
        except (OSError, ValueError):
            lido = {}
        lido = lido if isinstance(lido, dict) else {}
        self.dados = {k: v if isinstance(v := lido.get(k), dict) else {} for k in TAMANHO}

    def ler(self, grupo: str, chave: str, padrao: Any = None) -> Any:
        return self.dados[grupo].get(chave, padrao)

    def por(self, grupo: str, chave: str, valor: Any) -> None:
        g = self.dados[grupo]
        if g.get(chave) == valor:
            return
        g.pop(chave, None)  # volta para o fim: a mais velha é a primeira
        g[chave] = valor
        while len(g) > TAMANHO[grupo]:
            g.pop(next(iter(g)))
        self.suja = True

    def gravar(self) -> None:
        if not self.suja:
            return
        self.suja = False
        if self.caminho is None:
            return
        try:
            self.caminho.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.caminho.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.dados), encoding="utf-8")
            os.replace(tmp, self.caminho)
        except OSError:
            pass


def memoria(ctx: dict) -> Memoria:
    """A memória deste ``Reactor`` (lida uma vez), na pasta do estado da atividade."""
    m = ctx.get("_novas_mem")
    if m is None:
        caminho = getattr(ctx.get("atividade"), "caminho", None)
        m = ctx["_novas_mem"] = Memoria(Path(caminho).with_name(ARQUIVO) if caminho else None)
    return m


def quando(ctx: dict) -> datetime:
    return datetime.fromtimestamp(float(ctx.get("relogio") or 0.0))


def dorme(hora: int) -> bool:
    return hora >= DORME_H or hora < ACORDA_H


def presente(ctx: dict, s: float = PRESENTE_S) -> bool:
    return float(ctx.get("inatividade_s") or 0.0) < s


def _na_janela(t: float, agora: float, janela: float) -> bool:
    if janela < DIA_S:
        return agora - t < janela
    return (date.fromtimestamp(agora) - date.fromtimestamp(t)).days < round(janela / DIA_S)


def saiu(ctx: dict, chave: str, sub: str = "", janela: float | None = None) -> list[float]:
    """As vezes que ``chave`` (deste ``sub``: jogo) saiu dentro da janela dela."""
    agora = float(ctx.get("relogio") or 0.0)
    janela = LIMITES[chave][1] if janela is None else janela
    vezes = memoria(ctx).ler("limites", f"{chave}:{sub}" if sub else chave, [])
    return [t for t in vezes if _na_janela(t, agora, janela)]


def soltar(ctx: dict, chave: str, motivo: str, variante: str | None = None, sub: str = "",
           **fmt: Any) -> list[Disparo]:
    """``[Disparo]`` se a reação cabe agora e no limite dela (e marca), senão ``[]``."""
    if ctx.get("jogo") or ctx.get("estudando") or dorme(quando(ctx).hour):
        return []
    if chave in LIMITES:
        vezes = saiu(ctx, chave, sub)
        if len(vezes) >= LIMITES[chave][0]:
            return []
        agora = float(ctx.get("relogio") or 0.0)
        memoria(ctx).por("limites", f"{chave}:{sub}" if sub else chave, [*vezes, agora])
        memoria(ctx).gravar()
    return [Disparo(chave, motivo, variante, fmt)]
