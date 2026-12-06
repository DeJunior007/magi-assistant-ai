"""O clima no topo do santuário (2026-12-06): no lugar do botão LEARNING. Sem rede: leituras de mentira."""

from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QRect, QSize
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter
from wired import condessa_ator as ca
from wired import geometria, santuario
from wired import santuario_clima as cl
from wired import santuario_clima_topo as ct
from wired import santuario_layout as L
from wired import santuario_textos as st
from wired import tela_santuario as ts
from wired.integration import WiredUI

QHD = QSize(2560, 1440)
TARDE, NOITE = datetime(2026, 12, 6, 15, 0), datetime(2026, 12, 6, 23, 0)
SOL = cl.Leitura(0, 0.0, 8.0, 29.4, 5.0, True, 31.0, 22.0, 20.0)


@pytest.fixture(scope="module", autouse=True)
def _app():
    return QGuiApplication.instance() or QGuiApplication([])


def _tempo(x: cl.Leitura) -> cl.Tempo:
    return cl.Tempo(x, cl.Regra().ler(x))


def _chuva(mmh: float, codigo: int = 61, **kw) -> cl.Leitura:
    return cl.Leitura(codigo, mmh, 100.0, 21.0, 70.0, True, 24.0, 18.0, 90.0, **kw)


# ---------------------------------------------------------------- a leitura (santuario_clima)


def test_a_resposta_traz_a_temperatura_a_chance_e_o_dia():
    corpo = json.dumps({
        "current": {"interval": 900, "weather_code": 61, "precipitation": 0.4, "cloud_cover": 90,
                    "temperature_2m": 21.4, "precipitation_probability": 70, "is_day": 0},
        "daily": {"temperature_2m_max": [24.5], "temperature_2m_min": [17.9],
                  "precipitation_probability_max": [90]},
    }).encode()
    assert cl.interpretar(corpo) == cl.Leitura(61, 1.6, 90.0, 21.4, 70.0, False, 24.5, 17.9, 90.0)


@pytest.mark.parametrize("extra", [
    {}, {"temperature_2m": "21"}, {"temperature_2m": None, "precipitation_probability": -3, "is_day": 2},
    {"temperature_2m": float("inf"), "precipitation_probability": 101, "is_day": 0.5},
])
def test_o_que_o_topo_le_e_opcional_e_a_chuva_continua(extra):
    atual = {"interval": 900, "weather_code": 3, "precipitation": 0, "cloud_cover": 80, **extra}
    for daily in ({}, {"daily": {"temperature_2m_max": [], "temperature_2m_min": "x"}}, {"daily": 3}):
        x = cl.interpretar(json.dumps({"current": atual, **daily}).encode())
        assert x[:3] == (3, 0.0, 80.0)
        assert x.temperatura is None and x.chance is None and x.dia is None and x.maxima is None


def test_tempo_so_com_leitura_valida_e_a_chuva_da_mesma_regra():
    rel = [1000.0]
    c = cl.Clima(cl.Lugar(12.34, -56.78), lambda _l: _chuva(12.0, 65), lambda: rel[0])
    assert c.tem_lugar and c.tempo() is None
    assert c.consultar()
    t = c.tempo()
    assert t.leitura.temperatura == 21.0 and t.chuva == c.agora() and t.chuva.forca > 0.7
    rel[0] += cl.VALIDADE_S
    assert c.tempo() is None  # venceu (o quarto cai no sorteio; o topo, no "sem rede")
    assert not cl.Clima(None).tem_lugar


def test_falhou_diz_se_a_ultima_consulta_falhou():
    def fonte(_):
        raise TimeoutError

    c = cl.Clima(cl.Lugar(12.34, -56.78), fonte)
    assert not c.falhou and not c.consultar() and c.falhou


# ---------------------------------------------------------------- o que mostrar (pela força)


@pytest.mark.parametrize(("mmh", "codigo", "nome", "gotas"), [
    (0.0, 3, "NUBLADO", 0), (0.2, 51, "GAROA", 2), (1.6, 61, "CHUVA FRACA", 3),
    (4.0, 63, "CHUVA MODERADA", 4), (12.0, 65, "CHUVA FORTE", 5), (8.0, 95, "TROVOADA", 0),
])
def test_a_condicao_e_a_da_forca_que_o_quarto_usa(mmh, codigo, nome, gotas):
    v = ct.visual(_tempo(_chuva(mmh, codigo)), True, TARDE)
    assert (v.cond, v.gotas) == (nome, gotas) and v.real
    assert v.icone == {"NUBLADO": "nuvem", "TROVOADA": "trovoada"}.get(nome, "chuva")


def test_cada_nivel_do_sorteio_tem_um_nome_so():
    for _, a, b, trovoada in cl.SORTEIO_NIVEIS:
        if not trovoada:
            assert ct.nivel(a) == ct.nivel(b), (a, b)
    nomes = [ct.nivel(f)[0] for f in (cl.RALA, 0.2, 0.4, 0.6, 0.85)]
    assert nomes == ["NUBLADO", "GAROA", "CHUVA FRACA", "CHUVA MODERADA", "CHUVA FORTE"]


def test_sol_de_dia_lua_de_noite_e_as_fases_da_linha():
    v = ct.visual(_tempo(SOL), True, TARDE)
    assert (v.icone, v.cond, v.temp) == ("sol", "ENSOLARADO", 29.4)
    assert v.fases == ("CHANCE DE CHUVA 5%", "CHUVA HOJE: ATÉ 20%", "MÍN 22° · MÁX 31°")
    assert ct.visual(_tempo(SOL._replace(dia=False)), True, TARDE).icone == "lua"
    sem_dia = SOL._replace(dia=None)  # a resposta não disse: vale a hora
    assert ct.visual(_tempo(sem_dia), True, NOITE).cond == "CÉU LIMPO"
    assert ct.visual(_tempo(SOL._replace(codigo=1)), True, TARDE).icone == "sol-nuvem"
    assert ct.visual(_tempo(SOL._replace(codigo=45)), True, TARDE).cond == "NEBLINA"
    chuva = ct.visual(_tempo(_chuva(1.6)), True, TARDE)
    assert chuva.fases[0] == "1,6 MM/H · CHANCE 70%" and ct.mm(12.4) == "12"
    nada = ct.visual(_tempo(cl.Leitura(0, 0.0, 5.0)), True, TARDE)  # a resposta sem os campos do topo
    assert nada.temp is None and nada.fases == ("SEM CHUVA AGORA",) and ct.graus(None) == "– –°"


@pytest.mark.parametrize(("lugar", "falhou", "aviso"), [
    (False, False, "SEM LUGAR NO CONFIG"), (True, False, "LENDO O TEMPO…"), (True, True, "SEM REDE"),
])
def test_sem_leitura_diz_o_porque(lugar, falhou, aviso):
    v = ct.visual(None, lugar, TARDE, falhou)
    assert (v.icone, v.cond, v.temp, v.fases, v.real) == ("sem", "CLIMA", None, (aviso,), False)


def test_os_textos_cabem_na_caixa():
    for v in (ct.visual(_tempo(x), True, TARDE) for x in (SOL, _chuva(99.9, 99), _chuva(4.0, 63))):
        for fase in v.fases:
            d = st.dados_exemplo() | {"clima_vis": ct.Visual(v.icone, v.gotas, v.cond, -88.0, (fase,), True)}
            img = QImage(QHD, QImage.Format.Format_RGB32)
            p = QPainter(img)
            regs = st.desenhar(p, QHD.width() / 1920, d, ["clima"])
            p.end()
            x0, y0, x1, y1 = L.caixa_tela(L.CAIXAS["clima"], QHD.width(), QHD.height())
            for r in regs:
                assert QRect(x0, y0, x1 - x0, y1 - y0).contains(r.rect) and "…" not in r.texto, r.texto


# ---------------------------------------------------------------- a animação


def _ate(topo: ct.Topo, vis, mono: float, fim: float, quieto=False, passo=0.02):
    sujos = []
    while mono < fim:
        s, _ = topo.tick(vis, mono, quieto)
        sujos.append((mono, s, topo.mostra()))
        mono += passo
    return mono, sujos


def test_aparece_impresso_escrito_e_com_o_tcham():
    v = ct.visual(_tempo(SOL), True, TARDE)
    topo = ct.Topo()
    _, q = _ate(topo, v, 0.0, ct.ESCREVE_S + ct.TCHAM_S + 0.3)
    rev = [m["revela"] for _, _, m in q]
    assert rev[0] == 0.0 and rev[-1] == 1.0 and rev == sorted(rev)
    meio = next(m for t, _, m in q if t >= ct.ESCREVE_S / 2)
    assert 0 < len(meio["cond"][0]) < len("ENSOLARADO") and 0 < meio["revela"] < 1
    tch = [m for t, _, m in q if ct.ESCREVE_S + 0.02 < t < ct.ESCREVE_S + ct.TCHAM_S - 0.02]
    assert tch and all(m["brilho"] and m["linha"][0].endswith("◆") for m in tch)
    fim = q[-1][2]
    assert fim["cond"] == ("ENSOLARADO", None) and fim["temp"] == ("29°", None) and not fim["brilho"]
    assert not fim["linha"][0].endswith("◆")
    n = sum(1 for t, s, _ in q if s and t < ct.ESCREVE_S + ct.TCHAM_S)
    assert n >= (ct.ESCREVE_S + ct.TCHAM_S) * ct.QPS - 1  # anima: repinta no ritmo dos quadros


def test_com_jogo_aberto_aparece_direto_e_parado():
    topo = ct.Topo()
    v = ct.visual(_tempo(_chuva(12.0, 65)), True, TARDE)
    s, prazo = topo.tick(v, 0.0, True)
    m = topo.mostra()
    assert s == "tudo" and m["revela"] == 1.0 and m["cond"][0] == "CHUVA FORTE" and not m["brilho"]
    assert m["gota"] == 0 and prazo == ct.ALTERNA_S  # sem gotas caindo: só a troca da linha
    assert topo.tick(v, 0.5, True)[0] is None


def test_a_temperatura_rola_e_o_icone_se_desfaz_e_refaz():
    topo = ct.Topo()
    sol = ct.visual(_tempo(SOL), True, TARDE)
    mono, _ = _ate(topo, sol, 0.0, 3.0)
    chuva = ct.visual(_tempo(_chuva(1.6)), True, TARDE)
    _, q = _ate(topo, chuva, mono, mono + ct.ROLA_S + ct.TCHAM_S + 0.3)
    temps = [m["temp"][0] for _, _, m in q]
    assert temps[0] == "29°" and temps[-1] == "21°" and len(set(temps)) > 3  # passa pelos do meio
    fs = [m["icone"][4] for _, _, m in q]
    assert fs[0] < 0.1 and fs[-1] == 1.0 and fs == sorted(fs)
    assert q[0][2]["icone"][:3:2] == ("sol", "chuva")
    assert any(m["brilho"] for _, _, m in q) and not q[-1][2]["brilho"]
    assert any(len(m["cond"][0]) < 5 for _, _, m in q)  # a condição apaga e escreve
    assert any(m["temp"][1] == "ti" for _, _, m in q)  # o tcham da temperatura


def test_a_linha_alterna_sem_tcham_e_volta():
    topo = ct.Topo()
    v = ct.visual(_tempo(SOL), True, TARDE)
    _, q = _ate(topo, v, 0.0, 3 * ct.ALTERNA_S + 1.0, passo=0.05)
    vistas = [m["linha"][0] for t, _, m in q if (t % ct.ALTERNA_S) > 1.0]
    for fase in v.fases:
        assert fase in vistas
    trocando = [m["linha"][0] for t, _, m in q if t > ct.ALTERNA_S + 0.1 and (t % ct.ALTERNA_S) < 0.95]
    assert not any(x.endswith("◆") for x in trocando)  # o rodízio não é dado novo


def test_as_gotas_caem_so_com_chuva_e_parado_nao_repinta():
    topo = ct.Topo()
    chuva = ct.visual(_tempo(_chuva(4.0, 63)), True, TARDE)
    mono, _ = _ate(topo, chuva, 0.0, 2.0)
    _, q = _ate(topo, chuva, mono, mono + 2.0, passo=0.05)
    gotas = [s for _, s, _ in q if s == "icone"]
    assert 4 <= len(gotas) <= 8 and len({m["gota"] for _, _, m in q}) >= 3  # ~3 por segundo
    sol = ct.Topo()
    v = ct.visual(_tempo(SOL._replace(chance=None, chance_dia=None, minima=None)), True, TARDE)
    mono, _ = _ate(sol, v, 0.0, 2.0)
    s, prazo = sol.tick(v, mono, False)
    assert s is None and prazo == math.inf  # uma fase só e sem chuva: nada a fazer


def test_o_icone_acende_celulas_na_grade_da_arte():
    img = QImage(QHD, QImage.Format.Format_RGB32)
    img.fill(QColor("#000000"))
    p = QPainter(img)
    ct.pintar(p, QHD.width(), QHD.height(), None)
    p.end()
    x, y, w, h = ct.area(QHD.width(), QHD.height())
    acesos = [(i, j) for i in range(x, x + w) for j in range(y, y + h) if img.pixel(i, j) & 0xFFFFFF]
    assert acesos
    fora = [(i, j) for i in range(0, 2560, 7) for j in range(0, 300, 7)
            if not (x <= i < x + w and y <= j < y + h) and img.pixel(i, j) & 0xFFFFFF]
    assert not fora
    for nome, desenho in ct.ICONES.items():
        assert len(desenho) == ct.ICONE_H and {len(r) for r in desenho} == {ct.ICONE_W}, nome
        assert set("".join(desenho)) <= set(ct.COR) | {"."}, nome


# ---------------------------------------------------------------- o livro sai das molduras


@pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")
def test_o_livro_pintado_sai_das_molduras_sem_emenda():
    antes = santuario._original(santuario.caminhos()["molduras"])
    depois = santuario.tampar_livro(antes)
    c0, r0, c1, r1 = santuario.LIVRO
    livro = santuario._cel(c0, r0).united(santuario._cel(c1 - 1, r1 - 1))

    def claros(img):
        xs, ys = range(livro.left(), livro.right() + 1), range(livro.top(), livro.bottom() + 1)
        return sum(1 for x in xs for y in ys if QColor(img.pixel(x, y)).lightness() > 200)

    assert claros(antes) > 100 and claros(depois) == 0  # o livro branco estava lá e saiu
    for x, y in ((livro.left() - 1, livro.center().y()), (livro.right() + 1, livro.top()), (100, 100)):
        assert antes.pixel(x, y) == depois.pixel(x, y)  # fora dele, nada muda
    for y in range(livro.top(), livro.bottom() + 1, 3):  # a costura com a moldura é lisa
        a, b = QColor(depois.pixel(livro.left() - 1, y)), QColor(depois.pixel(livro.left(), y))
        assert abs(a.lightness() - b.lightness()) <= 6
    assert santuario.tampar_livro(QImage(10, 10, QImage.Format.Format_ARGB32)).size() == QSize(10, 10)
    led = QImage(QSize(*santuario.REF), QImage.Format.Format_ARGB32_Premultiplied)
    led.fill(QColor("#5ef6ff"))
    sem = santuario.tampar_livro(led, apagar=True)
    assert QColor.fromRgba(sem.pixel(livro.center())).alpha() == 0
    assert QColor.fromRgba(sem.pixel(10, 10)).alpha() == 255


# ---------------------------------------------------------------- na tela


class _Falso:
    def __init__(self, x):
        self.x, self.tem_lugar, self.falhou, self.inicios = x, True, False, 0

    def tempo(self):
        return None if self.x is None else _tempo(self.x)

    def agora(self):
        return cl.SECO

    def iniciar(self):
        self.inicios += 1

    def fechar(self):
        pass


def _tela(x):
    t = ts.TelaSantuario()
    t.palco.ator = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=geometria.SANTUARIO)
    t.clima = _Falso(x)
    return t


def _pintar(t, mono, region=None, img=None):
    d = st.dados_exemplo() | {"gaming": False}  # com jogo aberto, tudo troca direto
    agora = d.pop("agora")
    img = img or QImage(QHD, QImage.Format.Format_RGB32)
    p = QPainter(img)
    t.paint(p, QHD, st.snapshot(d), agora, mono=mono, region=region)
    p.end()
    return img


@pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")
def test_na_tela_o_clima_aparece_animado_no_lugar_do_learning():
    t = _tela(SOL)
    img = _pintar(t, 0.0)
    assert t.dados(t._snap, TARDE)["clima"] is ct.VAZIO  # antes da primeira vez: nada (a aparição escreve)
    t.a_vista = False
    assert t.scene_tick(0.0, QHD) and not t.topo.visto and t.clima.inicios == 0  # escondida: espera
    t.a_vista = True
    caixa = ts.dev_rect(ts.CAIXAS_RECT["clima"], QHD.width() / 1920)
    mono, pintou = 0.0, 0
    while mono < 2.0:
        rects, prazo = t.scene_tick(mono, QHD)
        for r in rects:
            if r.intersects(caixa):
                pintou += 1
                _pintar(t, mono, r, img)
        mono = max(mono + 0.01, min(prazo, mono + 0.1))
    assert t.clima.inicios >= 1 and t.topo.visto and pintou >= 8  # a aparição em vários quadros
    x, y, w, h = ct.area(QHD.width(), QHD.height(), brilho=False)
    sol = QColor(L.cor("cr"))
    assert any(QColor(img.pixel(i, j)) == sol for i in range(x, x + w) for j in range(y, y + h))
    regs_txt = t.dados(t._snap, TARDE)["clima"]
    assert regs_txt["cond"] == ("ENSOLARADO", None) and regs_txt["temp"][0] == "29°"


@pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")
def test_a_chuva_de_agora_repinta_so_o_icone():
    t = _tela(_chuva(4.0, 63))
    _pintar(t, 0.0)
    mono = 0.0
    while mono < 3.0:  # passa a aparição
        _, prazo = t.scene_tick(mono, QHD)
        mono = max(mono + 0.01, min(prazo, mono + 0.1))
    icone = ts.dev_rect(ts.CLIMA_ICONE, QHD.width() / 1920)
    rects = []
    while mono < 4.0:
        r, prazo = t.scene_tick(mono, QHD)
        rects += r
        mono = max(mono + 0.01, min(prazo, mono + 0.1))
    assert icone in rects


# ---------------------------------------------------------------- o Learning Mode continua alcançável


def test_o_learning_mode_continua_pela_voz_e_pela_espera_antiga():
    import yaml

    raiz = Path(__file__).resolve().parents[2]
    intents = yaml.safe_load((raiz / "magi" / "core" / "intents.yaml").read_text(encoding="utf-8"))
    achados = [i for i in _intents(intents) if i.get("id") == "learning.start"]
    assert achados and {"modo aula", "learning mode"} <= set(achados[0]["phrases"])  # a voz
    ui = WiredUI(tela="santuario")
    btn = ui.standby.learn_btn  # sem a arte do Modo Discreto, a espera antiga tem o [ LEARNING ]
    s = QHD.width() / 1920
    pos = QPoint(round(btn.center().x() * s), round(btn.center().y() * s))
    assert ui.standby.hit_test(pos, QHD) == "learning"


def _intents(no):
    if isinstance(no, dict):
        if "id" in no and "phrases" in no:
            yield no
        for v in no.values():
            yield from _intents(v)
    elif isinstance(no, list):
        for v in no:
            yield from _intents(v)
