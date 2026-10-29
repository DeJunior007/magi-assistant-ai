"""CA-P14 (ayanami-plataforma spec §7): janela, ``threads_lote`` e ``ceder`` com relógio falso."""

from __future__ import annotations

import logging
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from ayanami import config, plataforma
from ayanami.plataforma import BRT, ceder, env_threads, na_janela, threads_lote
from ayanami.relogio import RelogioFalso

CFG = config.de_dict({"geral": {"url_base": "https://x.exemplo"}})


def _local(h: int, m: int = 0) -> datetime:
    return datetime(2026, 10, 29, h, m, tzinfo=BRT)


def test_threads_lote_e_janela():
    assert threads_lote(_local(1), CFG) == 6
    assert threads_lote(_local(8), CFG) == 3
    assert na_janela(_local(0), CFG) and not na_janela(_local(7), CFG)
    # UTC convertido para BRT (UTC−3 fixo): 05h UTC = 02h local
    assert na_janela(datetime(2026, 10, 29, 5, tzinfo=UTC), CFG)
    assert not na_janela(datetime(2026, 10, 29, 11, tzinfo=UTC), CFG)


def test_janela_que_cruza_meia_noite():
    p = replace(CFG.plataforma, janela="23:00-07:00")
    assert na_janela(_local(23, 30), p) and na_janela(_local(3), p) and not na_janela(_local(22, 59), p)
    assert threads_lote(_local(23, 30), p) == 6 and threads_lote(_local(12), p) == 3


class Fila:
    """Fila ``rapida`` falsa: job ``todo`` desde ``desde`` até ``ate`` (relógio falso)."""

    def __init__(self, r: RelogioFalso, idade_inicial: float, esvazia_em_s: float | None) -> None:
        self.r = r
        self.t0 = r.monotonico() - idade_inicial
        self.fim = None if esvazia_em_s is None else r.monotonico() + esvazia_em_s

    async def __call__(self) -> float | None:
        agora = self.r.monotonico()
        if self.fim is not None and agora >= self.fim:
            return None
        return agora - self.t0


async def test_fora_da_janela_dorme_ate_a_fila_esvaziar():
    r = RelogioFalso(_local(15).astimezone(UTC))
    dormido = await ceder(Fila(r, 3.0, 10.0), r, CFG)
    assert dormido == 10.0 and r.dormidas == [1.0] * 10


async def test_na_janela_nao_dorme():
    r = RelogioFalso(_local(3).astimezone(UTC))
    assert await ceder(Fila(r, 3.0, 10.0), r, CFG) == 0.0 and r.dormidas == []


async def test_job_recente_nao_faz_ceder_e_aceita_funcao_sincrona():
    r = RelogioFalso(_local(15).astimezone(UTC))
    assert await ceder(lambda: 1.5, r, CFG) == 0.0
    assert await ceder(lambda: None, r, CFG) == 0.0 and r.dormidas == []


async def test_ceder_max_estoura_e_segue_com_log(caplog):
    r = RelogioFalso(_local(15).astimezone(UTC))
    p = replace(CFG.plataforma, ceder_max_s=5)
    with caplog.at_level(logging.WARNING, logger="ayanami.plataforma"):
        assert await ceder(Fila(r, 3.0, None), r, p) == 5.0
    assert "ceder_max_s" in caplog.text


async def test_para_de_ceder_quando_a_janela_abre():
    r = RelogioFalso((_local(0) - timedelta(seconds=3)).astimezone(UTC))
    assert await ceder(Fila(r, 3.0, None), r, CFG) == 3.0


def test_env_threads_e_janela_invalida():
    env = env_threads(6, {"PATH": "/bin"})
    assert env["OMP_NUM_THREADS"] == env["MKL_NUM_THREADS"] == "6" and env["PATH"] == "/bin"
    with pytest.raises(ValueError):
        na_janela(_local(1), replace(CFG.plataforma, janela="x"))
    assert callable(plataforma.baixar_prioridade)
