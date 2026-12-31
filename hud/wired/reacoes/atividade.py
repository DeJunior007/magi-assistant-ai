"""Atividade do Pedro: "evento real", último uso e primeiro do dia (spec §5). Dono: R1.4.

Evento real = clique no HUD, faixa nova, Claude Code passou a rodar, Magui ouvindo, jogo abriu e a volta do
mouse/teclado. Com o sinal do ``magi-ocioso`` (``mexendo``; só "mexeu ou não", nunca o quê), ele mexendo no PC
é presença, mesmo sem tocar no HUD.
Estado em ``~/.local/state/magi/condessa-presenca.json`` (até 2026-12 era o ``condessa-atividade.json``, que o
``condessa_estado`` regrava a cada 4 s com outro formato: a data sumia e saía um bom dia por HUD aberto):

- ``ultimo``: relógio de parede (epoch) do último evento real;
- ``dia``: data local (``AAAA-MM-DD``) do último "primeiro evento do dia" (o que dispara o 57);
- ``primeiro_do_dia``: o último evento foi o primeiro do dia depois das 05h.

O caminho é injetável; com ``caminho=None`` vale o ``ESTADO_FILE`` do módulo, lido na hora (os
testes o trocam). Sem o arquivo novo, a data vem do antigo ou do último ``bom_dia`` do registro.
Arquivo ausente ou ruim = estado vazio; falha ao gravar não derruba o HUD.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

ESTADO_FILE = Path.home() / ".local/state/magi/condessa-presenca.json"
ANTIGO = "condessa-atividade.json"  # ao lado do novo: hoje é só do condessa_estado
REGISTRO = "reacoes.jsonl"
DIA_COMECA_H = 5  # antes das 05h ainda é "ontem" para o bom-dia


def dia_local(agora: float) -> str:
    """Data local ``AAAA-MM-DD`` do relógio de parede ``agora``."""
    return time.strftime("%Y-%m-%d", time.localtime(agora))


def _json(caminho: Path) -> dict:
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return dados if isinstance(dados, dict) else {}


def _migrar(pasta: Path, agora: float) -> dict:
    """O que se sabe de antes da separação: o arquivo antigo, se ainda tem a ``dia``, ou o último bom dia
    do registro (linha com data futura não vale)."""
    antigo = _json(pasta / ANTIGO)
    if isinstance(antigo.get("dia"), str):
        return antigo
    for nome in (REGISTRO, REGISTRO + ".1"):
        try:
            linhas = (pasta / nome).read_text(encoding="utf-8").splitlines()
        except (OSError, ValueError):
            continue
        for linha in reversed(linhas):
            if '"bom_dia"' not in linha:
                continue
            try:
                t = float(json.loads(linha)["t"])
            except (ValueError, KeyError, TypeError):
                continue
            if t <= agora:
                return {"dia": dia_local(t), "ultimo": t}
    return {}


class Atividade:
    """Guarda o último evento real do Pedro e se o de hoje já foi o primeiro do dia."""

    def __init__(self, caminho: Path | None = None) -> None:
        self._caminho = caminho
        self._lido = False
        self.ultimo: float | None = None
        self.dia: str | None = None
        self.primeiro_do_dia: bool = False
        self.motivo: str | None = None
        self._mexendo: bool | None = None  # mouse/teclado (None = sem o sinal)

    @property
    def caminho(self) -> Path:
        return self._caminho if self._caminho is not None else ESTADO_FILE

    def _ler(self, agora: float) -> None:
        if self._lido:
            return
        self._lido = True
        dados = _json(self.caminho)
        if not dados and self.caminho.name == ESTADO_FILE.name:
            dados = _migrar(self.caminho.parent, agora)
        ultimo = dados.get("ultimo")
        self.ultimo = float(ultimo) if isinstance(ultimo, (int, float)) else None
        dia = dados.get("dia")
        self.dia = dia if isinstance(dia, str) else None
        self.primeiro_do_dia = bool(dados.get("primeiro_do_dia", False))

    def _gravar(self) -> None:
        dados = {"ultimo": self.ultimo, "dia": self.dia, "primeiro_do_dia": self.primeiro_do_dia}
        try:
            self.caminho.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.caminho.with_suffix(".tmp")
            tmp.write_text(json.dumps(dados), encoding="utf-8")
            os.replace(tmp, self.caminho)
        except OSError:
            pass

    def evento(self, agora: float, motivo: str) -> bool:
        """Registra um evento real em ``agora`` (epoch). Devolve se foi o primeiro do dia (≥ 05h)."""
        self._ler(agora)
        primeiro = time.localtime(agora).tm_hour >= DIA_COMECA_H and self.dia != dia_local(agora)
        if primeiro:
            self.dia = dia_local(agora)
        self.primeiro_do_dia = primeiro
        self.ultimo = agora
        self.motivo = motivo
        self._gravar()
        return primeiro

    def mexendo(self, agora: float, sim: bool | None,
                ocioso_s: float = 0.0) -> tuple[bool, float | None] | None:
        """O sinal de mouse/teclado (``None`` = sem ele). Só a mudança conta: na volta, registra o evento e
        devolve (primeiro do dia, segundos fora); na parada, o último uso foi há ``ocioso_s``."""
        antes, self._mexendo = self._mexendo, sim
        if sim == antes:
            return None
        if sim:
            self._mexendo = None  # quanto ele ficou fora se mede sem o sinal
            fora = self.parado_s(agora)
            self._mexendo = True
            return self.evento(agora, "mexeu"), fora
        if antes:
            self._ler(agora)
            self.ultimo = max(self.ultimo or 0.0, agora - (ocioso_s if sim is False else 0.0))
            self._gravar()
        return None

    def parado_s(self, agora: float) -> float | None:
        """Segundos desde o último evento real (None = nenhum ainda); 0 com ele mexendo no PC."""
        if self._mexendo:
            return 0.0
        self._ler(agora)
        if self.ultimo is None:
            return None
        return max(0.0, agora - self.ultimo)
