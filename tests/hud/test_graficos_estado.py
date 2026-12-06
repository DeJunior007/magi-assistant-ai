"""Os gráficos sobrevivem ao reinício do HUD (graficos_estado): dados inventados, arquivo no tmp_path."""

from __future__ import annotations

import json

import pytest
from wired import graficos_estado as GE
from wired.data import LoadHistory, NetRate

T0 = 1_800_000_000.0


def _cheio(n: int = 120, t_fim: float = T0) -> LoadHistory:
    h = LoadHistory()
    for i in range(n):
        h.points.append((t_fim - 30.0 * (n - 1 - i), 10.0 + i % 7, 50.0, 40.0 + i % 3))
    return h


def _rede(n: int = 60) -> NetRate:
    r = NetRate(path="/nonexistent/net/dev", sys_net=None)
    r.down_series.extend(float(1000 + i) for i in range(n))
    r.up_series.extend(float(200 + i) for i in range(n))
    return r


def test_ida_e_volta_sem_buraco(tmp_path):
    arq = tmp_path / "g.json"
    h, r = _cheio(), _rede()
    assert GE.gravar(h, r, T0, arq)
    assert not list(tmp_path.glob("*.tmp"))
    h2, r2 = LoadHistory(), NetRate(path="/nonexistent", sys_net=None)
    assert GE.carregar(h2, r2, T0 + 1, arq)  # reabriu logo
    assert h2.series("cpu") == h.series("cpu")
    assert list(r2.down_series) == list(r.down_series) and list(r2.up_series) == list(r.up_series)
    assert h2.axis() == h.axis()


def test_buraco_do_tempo_fechado(tmp_path):
    arq = tmp_path / "g.json"
    GE.gravar(_cheio(), _rede(), T0, arq)
    h2, r2 = LoadHistory(), NetRate(path="/nonexistent", sys_net=None)
    GE.carregar(h2, r2, T0 + 10 * 60, arq)  # 10 min fechado
    cpu = h2.series("cpu")
    assert len(cpu) == 120
    assert cpu[-19:] == [None] * 19  # 20 intervalos sem ponto; o 20.º vem no primeiro push
    assert all(v is not None for v in cpu[:-19])
    # o que passou da janela de 60 min saiu: os 20 pontos mais velhos não voltam
    assert min(h2.times()) >= T0 + 600 - h2.janela() - h2.interval
    # tempo uniforme: o eixo segue andando de 30 em 30 s
    ts = h2.times()
    assert all(b - a == pytest.approx(30.0) for a, b in zip(ts, ts[1:], strict=False))
    # a rede (60 s) não tem o que mostrar depois de 10 min
    assert not r2.down_series


def test_rede_com_buraco_curto(tmp_path):
    arq = tmp_path / "g.json"
    GE.gravar(_cheio(), _rede(), T0, arq)
    r2 = NetRate(path="/nonexistent", sys_net=None)
    GE.carregar(LoadHistory(), r2, T0 + 8, arq)  # 8 s para reabrir
    v = list(r2.down_series)
    assert len(v) == 60 and v[-7:] == [None] * 7 and v[-8] == 1059.0


def test_primeiro_push_depois_de_abrir_grava_na_hora(tmp_path):
    arq = tmp_path / "g.json"
    GE.gravar(_cheio(10), _rede(5), T0, arq)
    h2 = LoadHistory()
    GE.carregar(h2, NetRate(path="/nonexistent", sys_net=None), T0 + 95, arq)
    n = len(h2.points)
    assert h2.push(20.0, 30.0, 40.0, T0 + 95)
    assert len(h2.points) == n + 1 and h2.series("cpu")[-1] == 20.0
    assert h2.series("cpu")[-3:-1] == [None, None]


def test_velho_demais_volta_vazio(tmp_path):
    arq = tmp_path / "g.json"
    GE.gravar(_cheio(), _rede(), T0, arq)
    h2 = LoadHistory()
    assert not GE.carregar(h2, NetRate(path="/nonexistent", sys_net=None), T0 + 2 * 3600, arq)
    assert not h2.points


def test_arquivo_ruim_ou_do_futuro_nao_mexe(tmp_path):
    arq = tmp_path / "g.json"
    h = LoadHistory()
    assert not GE.carregar(h, NetRate(path="/nonexistent", sys_net=None), T0, arq)  # não existe
    arq.write_text("{quebrado")
    assert not GE.carregar(h, NetRate(path="/nonexistent", sys_net=None), T0, arq)
    arq.write_text(json.dumps({"versao": 99, "t": T0}))
    assert not GE.carregar(h, NetRate(path="/nonexistent", sys_net=None), T0, arq)
    GE.gravar(_cheio(), _rede(), T0 + 3600, arq)  # o relógio voltou
    assert not GE.carregar(h, NetRate(path="/nonexistent", sys_net=None), T0, arq)
    assert not h.points
    arq.write_text(json.dumps({"versao": 1, "t": T0, "historico": {"intervalo": 30.0, "pontos": [
        ["x", 1, 2, 3], [T0 - 30, 1, 2], [T0 - 60, "a", 2, 3], [T0 - 30, 10, None, 30]]},
        "rede": {"down": "nada", "up": []}}))
    assert GE.carregar(h, NetRate(path="/nonexistent", sys_net=None), T0 + 1, arq)
    assert h.series("cpu") == [10.0] and h.series("gpu") == [None]


def test_intervalo_diferente_nao_volta(tmp_path):
    arq = tmp_path / "g.json"
    GE.gravar(_cheio(), _rede(), T0, arq)
    h2 = LoadHistory(interval=10.0)
    GE.carregar(h2, NetRate(path="/nonexistent", sys_net=None), T0 + 1, arq)
    assert not h2.points


def test_gravar_sem_permissao_nao_levanta():
    from pathlib import Path

    assert not GE.gravar(_cheio(), _rede(), T0, Path("/nonexistent/g.json"))


def test_fechar_guarda_o_intervalo_em_curso():
    h = LoadHistory()
    h.push(10.0, 20.0, 30.0, T0)  # grava na hora
    h.push(50.0, 60.0, 70.0, T0 + 5)
    h.push(70.0, 80.0, 90.0, T0 + 10)
    assert len(h.points) == 1
    h.fechar(T0 + 12)
    assert len(h.points) == 2 and h.series("cpu")[-1] == 60.0


def test_wired_ui_grava_e_volta(tmp_path, monkeypatch):
    """O HUD inteiro: fecha com o histórico e reabre com ele (o arquivo é o MAGI_HUD_GRAFICOS do conftest)."""
    from wired.integration import WiredUI

    monkeypatch.setenv("MAGI_NO_CONDESSA", "1")
    ui = WiredUI(history=_cheio(t_fim=T0), net=_rede())
    ui.gravar_estado(final=True, wall=T0 + 1)
    assert (tmp_path / "hud-graficos.json").exists()
    h2 = LoadHistory()
    GE.carregar(h2, NetRate(path="/nonexistent", sys_net=None), T0 + 2, tmp_path / "hud-graficos.json")
    assert h2.series("ram") == ui.history.series("ram")
