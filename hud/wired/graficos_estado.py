"""Os gráficos do HUD sobrevivem ao reinício (frente "energia", 2026-12-04).

Antes, o LOAD HISTORY (60 min, ``data.LoadHistory``) e a rede (60 s, ``data.NetRate``) moravam só na memória:
o HUD reabria com tudo zerado. Agora os últimos pontos de cada série vão para
``~/.local/state/magi/hud-graficos.json`` (``MAGI_HUD_GRAFICOS`` muda) a cada ``GRAVAR_S`` e ao fechar, de
forma atômica (arquivo temporário + ``os.replace``). Ao abrir, ``carregar`` devolve as séries: sai o que é
mais velho que a janela do gráfico e o tempo em que o HUD esteve fechado vira buraco (``None``), que o
gráfico pinta como uma faixa apagada (``santuario_textos._Tela._buracos``): ele não liga o antes ao depois.

O FPS não entra: ele zera de propósito quando o jogo fecha.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

log = logging.getLogger(__name__)

ENV = "MAGI_HUD_GRAFICOS"
GRAVAR_S = 60.0
VERSAO = 1


def caminho_padrao() -> Path:
    env = os.environ.get(ENV)
    return Path(env).expanduser() if env else Path.home() / ".local/state/magi/hud-graficos.json"


def _num(v):
    return None if v is None else round(float(v), 3)


def gravar(history, net, wall: float, caminho: Path | None = None) -> bool:
    """Grava as séries de ``history`` (``LoadHistory``) e ``net`` (``NetRate``). ``wall``: o instante do
    último ponto da rede (o poll de 1 s). Erro de disco não derruba o HUD: devolve False."""
    caminho = caminho or caminho_padrao()
    d = {"versao": VERSAO, "t": wall,
         "historico": {"intervalo": history.interval,
                       "pontos": [[p[0], *(_num(v) for v in p[1:])] for p in history.points]},
         "rede": {"down": [_num(v) for v in net.down_series], "up": [_num(v) for v in net.up_series]}}
    try:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        tmp = caminho.with_name(f"{caminho.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(d, separators=(",", ":")), encoding="utf-8")
        os.replace(tmp, caminho)
        return True
    except OSError as e:
        log.debug("graficos_estado: não gravou (%s)", e)
        return False


def carregar(history, net, wall: float, caminho: Path | None = None) -> bool:
    """Põe em ``history`` e ``net`` o que foi gravado, com o buraco do tempo fechado. Sem arquivo, ilegível,
    de outra versão ou com o relógio andando para trás: não mexe em nada e devolve False."""
    caminho = caminho or caminho_padrao()
    try:
        d = json.loads(caminho.read_text(encoding="utf-8"))
        if not isinstance(d, dict) or d.get("versao") != VERSAO:
            return False
        t = float(d["t"])
    except (OSError, ValueError, TypeError, KeyError):
        return False
    if t > wall + 5:  # gravado "no futuro": relógio mudou; não dá para saber o buraco
        return False
    ok = False
    h = d.get("historico")
    if isinstance(h, dict) and h.get("intervalo") == history.interval and isinstance(h.get("pontos"), list):
        history.restaurar(h["pontos"], wall)
        ok = bool(history.points)
    r = d.get("rede")
    if isinstance(r, dict) and isinstance(r.get("down"), list) and isinstance(r.get("up"), list):
        try:
            net.restaurar(r["down"], r["up"], max(0.0, wall - t))
            ok = ok or bool(net.down_series)
        except (TypeError, ValueError):
            pass
    return ok
