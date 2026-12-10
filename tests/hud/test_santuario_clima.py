"""Quando chove no santuário (SDD ``santuario-luz``, S5), sem rede: fonte e relógio de mentira. As
coordenadas daqui são pontos quaisquer no mar."""

from __future__ import annotations

import io
import json
import logging
import random
import re
import threading
import tomllib
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import pytest
from wired import santuario_clima as cl
from wired import santuario_gpu_horas as horas

RAIZ = Path(__file__).resolve().parents[2]
MAR = cl.Lugar(12.34, -56.78)
SECO, MEIO, NUBLADO = cl.Leitura(0, 0.0, 10.0), cl.Leitura(2, 0.0, 60.0), cl.Leitura(3, 0.0, 70.0)


class Relogio:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


class Nunca(cl.Sorteio):
    """Um sorteio que se pode mandar, e que conta as vezes em que recomeçou."""

    def __init__(self, v: cl.Chuva = cl.SECO) -> None:
        self.n, self.v = 0, v

    def recomecar(self) -> None:
        self.n += 1

    def agora(self, agora: float) -> cl.Chuva:
        return self.v


FORTE = cl.Chuva(True, 0.8)
RALA = cl.Chuva(True, cl.RALA)


def _resposta(codigo=0, chuva=0.0, nuvens=0) -> bytes:
    atual = {"time": "2026-12-03T12:00", "interval": 900, "weather_code": codigo}
    return json.dumps({"current": {**atual, "precipitation": chuva, "cloud_cover": nuvens}}).encode()


def _toml(tmp_path: Path, texto: str) -> Path:
    p = tmp_path / "config.toml"
    p.write_text(texto, encoding="utf-8")
    return p


# ---------------------------------------------------------------- a chave


def test_lugar_do_config_com_duas_casas(tmp_path):
    p = _toml(tmp_path, "[hud]\nclima = { lat = 12.341999, lon = -56.7849 }\n")
    assert cl.ler_lugar(p) == cl.Lugar(12.34, -56.78)
    assert cl.ler_lugar(_toml(tmp_path, "[hud]\nclima = { lat = 12, lon = -56 }\n")) == cl.Lugar(12.0, -56.0)


@pytest.mark.parametrize(
    "texto", ["", "hud = 3\n", "[hud]\nluz = 'gpu'\n", "[hud\n", "[hud]\nclima = { lat = 1.0 "]
)
def test_sem_chave_ou_sem_toml(tmp_path, texto):
    assert cl.ler_lugar(_toml(tmp_path, texto)) is None
    assert cl.ler_lugar(tmp_path / "nao-existe.toml") is None


@pytest.mark.parametrize(
    "valor",
    [
        "'algum lugar'",
        "{ lat = 12.34 }",
        "{ lat = 91.0, lon = 0.0 }",
        "{ lat = 0.0, lon = 181.0 }",
        "{ lat = nan, lon = 0.0 }",
        "{ lat = true, lon = 0.0 }",
        "{ lat = '12.34', lon = 0.0 }",
        "[12.34, -56.78]",
    ],
)
def test_chave_errada_avisa_sem_dizer_o_valor(tmp_path, caplog, valor):
    with caplog.at_level(logging.DEBUG):
        assert cl.ler_lugar(_toml(tmp_path, f"[hud]\nclima = {valor}\n")) is None
    assert "clima" in caplog.text and not re.search(r"12\.34|56\.78|algum|91|181", caplog.messages[0])


def test_sem_chave_nao_ha_thread_nem_rede():
    def fonte(_):
        raise AssertionError("sem lugar não se lê nada")

    c = cl.Clima(None, fonte, Relogio(), Nunca(FORTE))
    c.iniciar()
    assert c._thread is None and c.agora() == FORTE


# ---------------------------------------------------------------- a chamada


def test_so_a_coordenada_vai_na_url(monkeypatch):
    pedidos = []

    def abrir(req, timeout):
        pedidos.append((req, timeout))
        return io.BytesIO(_resposta(61, 0.4, 90))

    monkeypatch.setattr(cl, "_abrir_url", abrir)
    assert cl.buscar(cl.Lugar(12.0, -56.78)) == cl.Leitura(61, 1.6, 90.0)  # 0,4 mm em 15 min
    ((req, timeout),) = pedidos
    assert req.full_url == (
        "https://api.open-meteo.com/v1/forecast?latitude=12.00&longitude=-56.78"
        "&current=weather_code,precipitation,cloud_cover,temperature_2m,precipitation_probability,is_day"
        "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max&forecast_days=1"
        "&timezone=auto"
    )
    assert req.headers == {"User-agent": "weather-client/1.0"} and req.data is None
    assert timeout <= 5


def test_sem_cookie_e_sem_seguir_desvio():
    op = urllib.request.build_opener(cl._SemDesvio)
    assert not any(isinstance(h, urllib.request.HTTPCookieProcessor) for h in op.handlers)
    desvios = [h for h in op.handlers if isinstance(h, urllib.request.HTTPRedirectHandler)]
    assert [type(h) for h in desvios] == [cl._SemDesvio]
    assert desvios[0].redirect_request(None, None, 302, "", {}, "https://example.com/") is None


@pytest.mark.parametrize(
    "corpo",
    [
        b"",
        b"<html>manutencao</html>",
        b"\xff\xfe\x00",
        b"[]",
        b"null",
        b'{"error": true, "reason": "x"}',
        b'{"current": []}',
        b'{"current": {"weather_code": 3, "precipitation": 0}}',
        _resposta("61"),
        _resposta(None),
        _resposta(True),
        _resposta(61, -1.0),
        _resposta(61, float("nan")),
        _resposta(61, float("inf")),
        _resposta(nuvens=101),
        _resposta(codigo=1000),
    ],
)
def test_resposta_estranha_e_erro(corpo):
    with pytest.raises(ValueError):
        cl.interpretar(corpo)


def test_resposta_grande_demais(monkeypatch):
    monkeypatch.setattr(cl, "_abrir_url", lambda *_a, **_k: io.BytesIO(b" " * (cl.MAX_BYTES + 10)))
    with pytest.raises(ValueError):
        cl.buscar(MAR)


# ---------------------------------------------------------------- a regra


@pytest.mark.parametrize(
    ("x", "chove"),
    [
        (SECO, False),
        (MEIO, False),
        (NUBLADO, True),  # nublado já chove
        (cl.Leitura(3, 0.0, 69.0), False),
        (cl.Leitura(0, 0.1, 0.0), True),
        (cl.Leitura(73, 0.0, 10.0), False),  # neve só conta pela precipitação
        (cl.Leitura(45, 0.0, 10.0), False),  # neblina
        *((cl.Leitura(c, 0.0, 10.0), True) for c in (51, 57, 61, 67, 80, 82, 95, 99)),
    ],
)
def test_o_que_conta_como_chuva(x, chove):
    assert cl.molha(x) is chove and cl.Regra().ler(x).fechado is chove


def _fechado(r, *xs):
    return [r.ler(x).fechado for x in xs]


def test_histerese():
    r = cl.Regra()
    assert _fechado(r, MEIO, NUBLADO, MEIO, MEIO, MEIO) == [False, True, True, True, True]
    assert _fechado(r, SECO, SECO) == [True, False]  # só a segunda leitura seca para
    assert _fechado(r, MEIO, MEIO, SECO) == [False, False, False]
    # perto do limite e com uma leitura seca no meio não liga e desliga
    r.ler(NUBLADO)
    vai_e_vem = [cl.Leitura(3, 0.0, n) for n in (69, 71, 68, 72, 54, 70, 54, 56, 54, 71)]
    assert all(_fechado(r, *vai_e_vem))


def test_a_forca_cresce_com_o_clima():
    ordem = [cl.Leitura(c, 0.0, 100.0) for c in (3, 51, 53, 55, 61, 63, 65, 82)]
    forcas = [cl.Regra().ler(x).forca for x in ordem]
    assert forcas[0] == cl.RALA and forcas == sorted(set(forcas)) and forcas[-1] <= 1
    mm = [cl.forca(cl.Leitura(3, v / 10, 100.0)) for v in range(400)]  # contínua nos mm/h
    assert mm == sorted(mm) and mm[0] == cl.RALA and mm[-1] == 1.0
    assert max(b - a for a, b in zip(mm, mm[1:], strict=False)) < 0.04
    assert cl.forca(cl.Leitura(61, 20.0, 100.0)) > 0.85  # o código diz fraca, o pluviômetro não
    assert cl.Regra().ler(cl.Leitura(95, 0.0, 10.0)).trovoada and not cl.Regra().ler(ordem[-1]).trovoada


@pytest.mark.parametrize(("seg", "mmh"), [(900, 2.0), (3600, 0.5), (None, 2.0), (0, 2.0), ("x", 2.0)])
def test_mm_por_hora_pelo_intervalo(seg, mmh):
    atual = {"weather_code": 61, "precipitation": 0.5, "cloud_cover": 90, "interval": seg}
    assert cl.interpretar(json.dumps({"current": atual}).encode()).precipitacao == pytest.approx(mmh)


@pytest.mark.parametrize(
    ("linha", "liga"),
    [
        ("", True),
        ("clima_clarao = true", True),
        ("clima_clarao = false", False),
        ("clima_clarao = 'não'", False),
    ],
)
def test_chave_do_clarao(tmp_path, linha, liga):
    p = _toml(tmp_path, f"[hud]\n{linha}\n")
    assert cl.ler_clarao(p) is liga and cl.criar(p).clarao is liga


# ---------------------------------------------------------------- a falta de rede


def _com_fila(*fila, sorteio=None):
    rel, fila = Relogio(), list(fila)

    def fonte(lugar):
        assert lugar == MAR
        x = fila.pop(0)
        if isinstance(x, Exception):
            raise x
        return x

    return cl.Clima(MAR, fonte, rel, sorteio or Nunca()), rel


def test_falha_guarda_tres_horas_e_cai_no_sorteio(caplog):
    so = Nunca()
    c, rel = _com_fila(
        NUBLADO, TimeoutError(), urllib.error.URLError("12.34"), ValueError("-56.78"), SECO, sorteio=so
    )
    assert c.agora() == cl.SECO and so.n == 0  # ainda sem leitura: o sorteio
    assert c.consultar() and c.agora() == RALA
    with caplog.at_level(logging.DEBUG):
        for _ in range(3):
            rel.t += 1800
            assert c.consultar() is False and c.agora() == RALA
    assert caplog.text.count("leitura falhou") == 1 and not re.search(r"12\.34|56\.78", caplog.text)
    rel.t += cl.VALIDADE_S - 3 * 1800 - 1
    assert c.agora() == RALA
    rel.t += 1
    assert c.agora() == cl.SECO and so.n == 1  # venceu: o sorteio, do descanso
    so.v = FORTE
    assert c.agora() == FORTE and so.n == 1
    assert c.consultar() and c.agora() == cl.SECO  # a rede voltou seca, e a histerese velha não segura


def test_timeout_sai_por_erro_e_nao_derruba(monkeypatch):
    def abrir(req, timeout):
        raise TimeoutError("timed out")

    monkeypatch.setattr(cl, "_abrir_url", abrir)
    c = cl.Clima(MAR, None, Relogio(), Nunca())
    assert c.consultar() is False and c.agora() == cl.SECO


# ---------------------------------------------------------------- a thread


def test_thread_de_trinta_em_trinta_fora_da_interface():
    rel, donos, dormidas = Relogio(), [], []

    def fonte(_):
        donos.append((threading.current_thread(), rel.t))
        return NUBLADO

    c = cl.Clima(MAR, fonte, rel, Nunca())

    class Parar:
        fim = False

        def is_set(self):
            return self.fim

        def set(self):
            self.fim = True

        def wait(self, s):
            dormidas.append(s)
            rel.t += s
            self.fim = self.fim or len(donos) == 3
            return self.fim

    c._parar = Parar()
    c.iniciar()
    t = c._thread
    c.iniciar()
    assert c._thread is t and t.daemon and t.name == "santuario-clima"
    t.join(5)
    assert not t.is_alive() and {d for d, _ in donos} == {t}
    assert [m for _, m in donos] == [1000.0, 2800.0, 4600.0] and max(dormidas) <= cl.OLHAR_S
    assert c.agora() == RALA


def test_fechar_solta_a_thread_e_nao_reabre():
    c = cl.Clima(MAR, lambda _: SECO, Relogio(), Nunca())
    c.iniciar()
    c.fechar()
    c._thread.join(5)
    assert not c._thread.is_alive()
    d = cl.Clima(MAR, lambda _: SECO, Relogio(), Nunca())
    d.fechar()
    d.iniciar()
    assert d._thread is None


# ---------------------------------------------------------------- o sorteio


def test_sorteio_de_vez_em_quando_e_com_forca_propria():
    s, antes, muda, molhado = cl.Sorteio(random.Random(3)), False, [], 0
    dias, niveis = 90, []
    for minuto in range(dias * 1440):
        c = s.agora(minuto * 60.0)
        molhado += c.fechado
        if c.fechado != antes:
            muda.append((minuto, c.fechado))
            antes = c.fechado
            if antes:
                niveis.append(c)
        assert not c.fechado or c == niveis[-1]  # uma força por chuva
        assert c.fechado or c == cl.SECO
    assert muda[0][1] and muda[0][0] >= 180  # começa no descanso
    for (a, v), (b, _) in zip(muda, muda[1:], strict=False):
        assert (19 <= b - a <= 46) if v else (179 <= b - a <= 481)
    assert 0.05 < molhado / (dias * 1440) < 0.15
    assert all(cl.RALA <= c.forca <= 1 for c in niveis) and len({c.forca for c in niveis}) > 100
    raras = sum(c.trovoada for c in niveis) / len(niveis)
    assert 0 < raras < 0.12 and all(c.forca >= 0.85 for c in niveis if c.trovoada)
    assert 0.1 < sum(c == RALA for c in niveis) / len(niveis) < 0.4


def test_sorteio_aceita_um_salto_grande():
    s = cl.Sorteio(random.Random(1))
    s.agora(0.0)
    s.agora(90 * 86400.0)
    assert s._fim > 90 * 86400.0


# ---------------------------------------------------------------- a rampa


def _rampa(r, mono, seg, chuva, passo=1 / 15):
    out, fim = [], mono + seg
    while mono < fim:
        mono += passo
        out.append((mono, r.andar(chuva, mono)))
    return mono, out


def _quando(passos, vale):
    return next(m for m, t in passos if vale(t))


def test_chuva_entra_e_sai_devagar_e_em_ordem():
    r, forte = horas.RampaChuva(), cl.Chuva(True, 0.8)
    assert r.andar(cl.SECO, 0.0) == horas.SEM_CHUVA
    mono, vem = _rampa(r, 0.0, 90, forte)
    assert vem[-1][1] == pytest.approx(horas.cheio(0.8))
    meio = [_quando(vem, lambda t, i=i: t[i] > 0.4) for i in (0, 1, 2)]
    assert meio == sorted(meio) and 45 < _quando(vem, lambda t: t.piso > 0.95) < 75
    t0 = mono
    mono, vai = _rampa(r, mono, 130, cl.SECO)
    assert vai[-1][1] == horas.SEM_CHUVA
    fim = [_quando(vai, lambda t, i=i: t[i] < 0.02) for i in (1, 0, 2)]
    assert fim == sorted(fim) and 80 < fim[-1] - t0 < 125


def test_entre_niveis_e_mudando_de_ideia_nao_ha_salto():
    r = horas.RampaChuva()
    mono, antes = 0.0, r.andar(cl.SECO, 0.0)
    for seg, forca, trovao in (
        *((25, 0.35, 0), (40, 0.35, 0), (12, 0.9, 1), (40, 1.0, 1), (3, 0.08, 0), (40, 0.6, 0)),
        *((7, None, 0), (30, 0.2, 0), (200, None, 0)),
    ):
        c = cl.SECO if forca is None else cl.Chuva(True, forca, bool(trovao))
        mono, passos = _rampa(r, mono, seg, c)
        for _, t in passos:
            d = [abs(a - b) for a, b in zip(antes, t, strict=True)]
            assert max(d[:4]) < 0.004 and d[4] < 0.012
            antes = t
    assert antes == horas.SEM_CHUVA


def test_fraca_virando_forte_so_cresce():
    r = horas.RampaChuva()
    mono, _ = _rampa(r, 0.0, 120, cl.Chuva(True, 0.35))
    _, passos = _rampa(r, mono, 60, cl.Chuva(True, 0.85))
    for i in (0, 1, 2, 3):
        v = [t[i] for _, t in passos]
        assert v == sorted(v)
    assert 12 < _quando(passos, lambda t: t.gotas > 0.83) - mono < 30


def test_tela_escondida_volta_pronta():
    r = horas.RampaChuva()
    r.andar(cl.Chuva(True, 0.5), 0.0)
    assert r.andar(cl.Chuva(True, 0.5), 4000.0) == pytest.approx(horas.cheio(0.5))


# ---------------------------------------------------------------- a chuva de cada hora

PUROS = {"dia": (1.0, 0.0, 0.0), "tarde": (0.0, 1.0, 0.0), "noite": (0.0, 0.0, 1.0)}


def _claro(r, chave) -> float:
    return sum(x * y for x, y in zip(r[chave], (0.3, 0.59, 0.11), strict=True))


def test_de_dia_a_chuva_e_clara_e_de_noite_escura():
    for forca in (cl.RALA, 0.35, 0.85, 1.0):
        rs = [horas.misturar(horas.Alvo(p), horas.cheio(forca)) for p in PUROS.values()]
        for chave in ("topo", "horizonte", "amb"):
            v = [_claro(r, chave) for r in rs]
            assert v[0] > 1.15 * v[1] and v[0] > 1.25 * v[2] and v[1] > 0.95 * v[2], (forca, chave)


def test_mais_chuva_mais_escuro_mais_gotas_mais_agua():
    for pesos in PUROS.values():
        rs = [horas.misturar(horas.Alvo(pesos), horas.cheio(f)) for f in (cl.RALA, 0.2, 0.35, 0.6, 0.85)]
        rs.append(horas.misturar(horas.Alvo(pesos), horas.cheio(0.9, True)))
        for chave in ("topo", "amb"):
            v = [_claro(r, chave) for r in rs]
            assert v == sorted(v, reverse=True) and v[0] > v[-1]
        for chave in ("chuva", "molhado", "nuvens"):
            v = [r[chave] for r in rs]
            assert v == sorted(v) and v[0] < v[-1]
        assert rs[0]["chuva"] < 0.1 and rs[0]["molhado"] < 0.2  # só nublado: quase sem gotas


def test_sem_chuva_a_receita_e_a_de_sempre():
    t = horas.Transicao()
    t.para(horas.Alvo((0.3, 0.7, 0.0)), 0.0)
    r = t.receita(1.0)
    assert (r["chuva"], r["molhado"], r["nuvens"], r["clarao"], r["teto"]) == (0, 0, 0, 0, 1)
    pouca = t.receita(1.0, horas.Tempo(0.01, 0.0, 0.0, 0.0, 0.0))  # e a entrada começa dela
    assert all(
        np.abs(np.subtract(r[k], pouca[k])).max() < 0.02
        for k in r
        if k != "lanternas" and k in horas.RECEITAS["dia"] and k not in ("raio_sol", "sol_em")
    )


# ---------------------------------------------------------------- o clarão


def test_clarao_raro_suave_e_um_so():
    c, fps = horas.Clarao(random.Random(4)), 15
    v = [c.agora(1.0, i / fps) for i in range(3600 * fps)]
    assert max(abs(b - a) for a, b in zip(v, v[1:], strict=False)) < 0.12  # nunca de uma vez
    comeca = [i / fps for i in range(1, len(v)) if v[i] > 0 and v[i - 1] == 0]
    assert 30 < len(comeca) < 110
    assert min(b - a for a, b in zip(comeca, comeca[1:], strict=False)) >= horas.Clarao.ESPERA_S[0]
    for m in comeca:  # um morro só: sobe, desce, e não volta a subir
        i = round(m * fps)
        morro = v[i : i + 4 * fps]
        pico = morro.index(max(morro))
        assert morro[:pico] == sorted(morro[:pico]) and morro[pico:] == sorted(morro[pico:], reverse=True)
        assert pico / fps >= 0.8
    assert {c.agora(0.0, 5000 + i / fps) for i in range(300 * fps)} == {0.0}


def test_clarao_mexe_pouco_no_quarto():
    r = horas.misturar(horas.Alvo(), horas.cheio(1.0, True))
    assert horas.com_clarao(r, 0.0) is r
    q = horas.com_clarao(r, 1.0)
    assert q["clarao"] == 1.0 and r["clarao"] == 0.0
    assert all(b <= a * 1.1 for a, b in zip(r["amb"], q["amb"], strict=True))


# ---------------------------------------------------------------- a cidade não mora aqui


def test_repositorio_sem_lugar_de_ninguem():
    exemplo = (RAIZ / "config.example.toml").read_text(encoding="utf-8")
    assert "clima" not in tomllib.loads(exemplo)["hud"]
    assert len(re.findall(r"^# clima = \{ lat = 51\.48, lon = 0\.00 \}", exemplo, re.M)) == 1
    livres = {(51.48, 0.0), (12.34, -56.78)}
    num = r"(-?\d+\.\d+)"
    pares = re.compile(rf"lat\w*\s*[=:]\s*{num}.{{0,12}}?lon\w*\s*[=:]\s*{num}", re.I)
    fontes = [
        p for d in ("hud", "specs") for x in ("*.py", "*.md", "*.toml", "*.json") for p in (RAIZ / d).rglob(x)
    ]
    for p in [RAIZ / "config.example.toml", *fontes]:
        texto = p.read_text(encoding="utf-8", errors="ignore")
        if "clima" in texto or "meteo" in texto:
            assert {(float(a), float(b)) for a, b in pares.findall(texto)} <= livres, p.name


def test_chuva_forcada_pelo_ambiente(monkeypatch):
    assert cl.chuva_forcada(None) is None and cl.chuva_forcada("x") is None
    assert cl.chuva_forcada("0.7") == cl.Chuva(True, 0.7, False)
    assert cl.chuva_forcada("2,trovoada") == cl.Chuva(True, 1.0, True)
    monkeypatch.setenv(cl.ENV_CHUVA, "0.5")
    assert cl.Clima(relogio=lambda: 0.0).agora() == cl.Chuva(True, 0.5, False)
