"""A fonte do estado dela grava fora da thread da interface (o disco ocupado parava o HUD, 2026-12-30)."""

from __future__ import annotations

import threading
from datetime import datetime

from wired import condessa_estado as ce
from wired import gravador


def test_a_fonte_grava_noutra_thread_e_o_arquivo_fica_inteiro(tmp_path, monkeypatch):
    quem = []
    antes = gravador._escrever
    monkeypatch.setattr(gravador, "_escrever",
                        lambda c, t: (quem.append(threading.current_thread()), antes(c, t))[1])
    arq = tmp_path / "estado.json"
    agora = datetime(2026, 12, 30, 15, 0)
    ce.Fonte("hud", arq).atualizar("idle", 1, agora)
    assert gravador.esperar()
    assert quem and threading.main_thread() not in quem
    assert ce.ler(arq, agora.timestamp())[1] == "hud"


def test_gravar_direto_continua_na_hora(tmp_path):
    arq = tmp_path / "estado.json"
    ce.gravar(ce.Estado(), "overlay", None, arq, 100.0)
    assert ce.ler(arq, 100.0)[1] == "overlay"
