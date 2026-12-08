"""A chuva do quarto sem a placa (2026-12-06, "tá chovendo mas não tá chovendo pra Condessa") e o piso molhado
de cada tema (a linha do espelho e o que molha), na CPU e no mapa da GPU. Sem rede e sem placa."""

from __future__ import annotations

import random
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QRect, QSize
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter
from wired import condessa_ator as ca
from wired import geometria, santuario
from wired import santuario_chuva_cpu as cc
from wired import santuario_clima as cl
from wired import santuario_gpu as gpu
from wired import santuario_gpu_horas as horas
from wired import santuario_gpu_inteiro as gi
from wired import santuario_gpu_shaders as sh
from wired import santuario_pecas as pc
from wired import santuario_textos as st
from wired import tela_santuario as ts

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_inteiro_sintetico as sint  # noqa: E402

QHD = QSize(2560, 1440)
FORTE = cl.Chuva(True, 0.85, False)
TROVOADA = cl.Chuva(True, 0.95, True)
NOITE = (0.0, 0.0, 1.0)


@pytest.fixture(scope="module", autouse=True)
def _app():
    return QGuiApplication.instance() or QGuiApplication([])


def _assentar(c: cc.ChuvaCpu, chuva, mono: float = 0.0, ate: float = 240.0, **kw) -> float:
    """Anda a chuva até ``ate`` (a rampa leva uns 2 min para assentar)."""
    while mono < ate:
        c.tick(chuva, mono, kw.get("ativa", True), kw.get("quieto", False))
        mono += 0.5
    return mono


# ---------------------------------------------------------------- o relógio


def test_sem_clima_nada_chove_nem_repinta():
    c = cc.ChuvaCpu()
    for mono in range(0, 60, 1):
        sujo, prazo = c.tick(None, float(mono), True, False)
        assert sujo is None and prazo > mono
    assert not c.molhando and c.mostra == horas.SEM_CHUVA


def test_a_chuva_chega_pela_mesma_rampa_e_em_degraus():
    c = cc.ChuvaCpu()
    tudo, mono = 0, 0.0
    while mono < 240:
        sujo, _ = c.tick(FORTE, mono, True, True)  # quieto: só os degraus (sem as gotas)
        tudo += sujo == "tudo"
        mono += 0.25
    assert c.mostra.ceu == 1.0 and c.mostra.piso == 1.0 and c.mostra.gotas == pytest.approx(0.8, abs=0.11)
    assert 3 <= tudo <= 4 * cc.PASSOS_QUIETO  # a rampa sobe em degraus (cada um, uma repintura)
    gpu_rampa, cpu = horas.RampaChuva(), cc.ChuvaCpu()  # o mesmo caminho da GPU, passo a passo
    for i in range(0, 120):
        cpu.tick(FORTE, i * 0.5, True, False)
        assert cpu.tempo == gpu_rampa.andar(FORTE, i * 0.5)


def test_a_garoa_so_umedece_e_a_forte_enche_as_pocas():
    garoa, forte = cc.ChuvaCpu(), cc.ChuvaCpu()
    _assentar(garoa, cl.Chuva(True, 0.2, False))
    _assentar(forte, FORTE)
    assert 0 < garoa.mostra.piso < cc.POCA_DE + 0.05 < forte.mostra.piso  # a garoa não chega nas poças
    assert cc._suave(cc.POCA_DE, cc.POCA_ATE, garoa.mostra.piso) < 0.05
    assert cc._suave(cc.POCA_DE, cc.POCA_ATE, forte.mostra.piso) == 1.0


def test_o_piso_seca_devagar_depois_que_para():
    c = cc.ChuvaCpu()
    mono = _assentar(c, FORTE)
    fim = mono
    while c.mostra.gotas > 0:
        c.tick(cl.SECO, fim, True, False)
        fim += 0.5
    assert c.mostra.piso > 0.3  # as gotas acabam e o chão continua molhado
    while c.mostra.piso > 0:
        c.tick(cl.SECO, fim, True, False)
        fim += 0.5
    assert fim - mono > 60  # (Pedro) 30 s para molhar, 90 para secar


def test_as_gotas_andam_no_ritmo_e_param_com_jogo_aberto():
    c = cc.ChuvaCpu()
    mono = _assentar(c, FORTE)
    quadros, prazos = 0, []
    fim = mono + 2.0
    while mono < fim:
        sujo, prazo = c.tick(FORTE, mono, True, False)
        quadros += sujo == "gotas"
        prazos.append(prazo)
        mono = max(mono + 0.001, prazo)
    assert 2 * cc.GOTAS_QPS - 2 <= quadros <= 2 * cc.GOTAS_QPS + 1
    sujos = [c.tick(FORTE, mono + i * 0.05, True, True)[0] for i in range(1, 60)]
    assert sujos[0] == "tudo" and set(sujos[1:]) == {None}  # parado: só a troca de degraus, uma vez


def test_com_a_gpu_mandando_nada_daqui_repinta_e_na_volta_repinta_tudo():
    c = cc.ChuvaCpu()
    mono = _assentar(c, FORTE, ativa=False)
    assert not c.molhando
    for i in range(20):
        assert c.tick(FORTE, mono + i * 0.1, False, False)[0] is None
    assert c.tick(FORTE, mono + 3.0, True, False)[0] == "tudo"  # o disjuntor abriu: a CPU assume inteira
    assert c.molhando


def test_tema_sem_chuva_fica_seco():
    c = cc.ChuvaCpu()
    mono = 0.0
    while mono < 120:
        c.tick(FORTE, mono, True, False, chove=False)
        mono += 0.5
    assert c.mostra == horas.SEM_CHUVA and not c.molhando


def test_o_clarao_so_na_trovoada_e_nunca_com_jogo_aberto():
    c = cc.ChuvaCpu()
    c.clarao.rng = random.Random(3)
    mono = _assentar(c, TROVOADA)
    vistos = []
    fim = mono + 120
    while mono < fim:
        sujo, prazo = c.tick(TROVOADA, mono, True, False)
        vistos.append(c.flash)
        mono = max(mono + 0.01, min(prazo, mono + 0.5))
    assert max(vistos) > 0.5 and min(vistos) == 0.0  # cresce e some (o mesmo Clarao da GPU)
    sem = cc.ChuvaCpu()
    sem.clarao.rng = random.Random(3)
    mono = _assentar(sem, TROVOADA)
    for i in range(1200):
        sem.tick(TROVOADA, mono + i * 0.1, True, True)
        assert sem.flash == 0.0
    desligado = cc.ChuvaCpu()
    mono = _assentar(desligado, TROVOADA)
    for i in range(1200):
        desligado.tick(TROVOADA, mono + i * 0.1, True, False, clarao=False)
        assert desligado.flash == 0.0


def test_o_veu_segue_a_hora():
    c = cc.ChuvaCpu()
    assert c.veu(NOITE) is None
    _assentar(c, FORTE)
    noite, dia = c.veu(NOITE), c.veu((1.0, 0.0, 0.0))
    assert noite.alpha() > 0 and dia.alpha() > 0
    assert noite.lightness() < dia.lightness()


# ---------------------------------------------------------------- as gotas


def test_a_telha_das_gotas_se_repete_e_engrossa_com_a_chuva():
    cam = cc.CAMADAS_GOTAS[0]
    rala = cc.telha(cam, 0.2, 600, 1.0, 0.5)
    forte = cc.telha(cam, 1.0, 600, 1.0, 0.5)
    assert rala.height() == round(cc.TELHA_CELULAS * cam[1]) and rala.width() % round(cam[0]) == 0

    def acesos(img):
        a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())
        return int((a[:, 3::4] > 0).sum())

    assert 0 < acesos(rala) < acesos(forte)


# ---------------------------------------------------------------- o piso de cada tema (CPU e GPU)


@pytest.fixture
def sintetico(tmp_path):
    sint.instalar_a_mao(tmp_path)
    return pc.resolver(pc.ConfigPecas(sint.NOME), [tmp_path])


def test_o_piso_molha_so_ao_ar_livre_ou_embaixo_de_janela():
    alfa = np.full((400, 300), 255, np.uint8)
    alfa[50:250, 100:200] = 0  # uma janela, acima do piso que começa em 300
    e = gi.exposto(alfa, 300)
    assert e[150] == 1.0 and e[10] == 0.0 and e[290] == 0.0
    assert 0 < e[90] < 1  # a beirada se desfaz
    assert not gi.exposto(alfa, 30).any()  # um piso acima da janela não pega nada


def test_o_mapa_da_gpu_diz_onde_molha(sintetico):
    est = QImage(str(sintetico.pilha[0].caminho))
    prof, _ = gi.mapas(est, gi.pisos_qhd(sintetico.geometria))
    a = gi._rgba(prof)
    tx, ty = gpu.TEX[:2]

    def em(x, y):
        return a[y - ty, x - tx]

    assert em(1300, sint.PISO_BAIXO - 10)[3] == 255  # embaixo da janela de baixo
    assert em(800, sint.PISO_BAIXO - 10)[2] == 255 and em(800, sint.PISO_BAIXO - 10)[3] == 0  # parede: seco
    assert em(800, 300)[3] == 255  # o que não é piso fica como estava


def test_cada_piso_espelha_na_linha_dele():
    geo = geometria.SANTUARIO
    assert gi.espelhos(geo)[0] < gi.espelhos(geo)[1]
    tema = type("G", (), {"pisos": {"baixo": 985 * 0.75, "cima": 556 * 0.75}})()  # o Night City
    assert gi.espelhos(tema) == (556 - 40 - 150.0, 985 - 40 - 150.0, -1.0e4, -1.0e4)
    assert gpu.ESPELHO_QUARTO[0] == 775.0  # o quarto não muda
    luz = sh.LUZ if hasattr(sh, "LUZ") else "".join(v for v in vars(sh).values() if isinstance(v, str))
    assert "linha_piso" in luz and "2.0 * 775.0" not in luz and "uniform vec4 espelho" in luz


@pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")
@pytest.mark.parametrize("tam", [QHD, QSize(1920, 1080)])
def test_as_mascaras_do_quarto(tam):
    santuario.definir_montagem(pc.PADRAO)
    m = cc.mascaras(tam)
    assert m is not None and m.ceu is not None and m.faixas
    k = tam.width() / QHD.width()
    assert m.ceu_rect.contains(QRect(round(1300 * k), round(250 * k), 10, 10))  # o vão de cima
    assert m.umido is not None and m.pocas is not None
    assert m.piso_rect.top() <= round(940 * k) <= m.piso_rect.bottom()  # as tábuas de baixo
    alfa = QColor.fromRgba(m.ceu.pixel(round(1300 * k) - m.ceu_rect.x(), round(250 * k) - m.ceu_rect.y()))
    assert alfa.alpha() == 255


def test_as_mascaras_do_cenario_inteiro_seguem_a_geometria(sintetico):
    santuario.definir_montagem(sintetico)
    try:
        molha, linhas = cc.piso_qhd(cc._rgba(QImage(str(sintetico.pilha[0].caminho)))[..., 3])
    finally:
        santuario.definir_montagem(pc.PADRAO)
    assert linhas == [sint.PISO_CIMA - gi.PISO_ACIMA, sint.PISO_BAIXO - gi.PISO_ACIMA]
    assert molha[sint.PISO_BAIXO - 10, 1300] == 1.0 and molha[sint.PISO_BAIXO - 10, 800] == 0.0


# ---------------------------------------------------------------- na tela


class _Clima:
    clarao, tem_lugar, falhou = True, True, False

    def __init__(self, chuva):
        self.chuva = chuva

    def agora(self):
        return self.chuva

    def tempo(self):
        return None

    def iniciar(self):
        pass

    def fechar(self):
        pass


def _tela(chuva):
    t = ts.TelaSantuario()
    t.palco.ator = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=geometria.SANTUARIO)
    t.clima = _Clima(chuva)
    return t


def _pintar(t, mono, region=None, img=None, gaming=False):
    d = st.dados_exemplo() | {"gaming": gaming}
    d.pop("agora")
    img = img or QImage(QHD, QImage.Format.Format_RGB32)
    p = QPainter(img)
    t.paint(p, QHD, st.snapshot(d), datetime(2026, 12, 6, 23, 0), mono=mono, region=region)
    p.end()
    return img


def _ate(t, mono, fim):
    while mono < fim:
        _, prazo = t.scene_tick(mono, QHD)
        mono = max(mono + 0.01, min(prazo, mono + 0.5))
    return mono


@pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")
def test_na_cpu_o_quarto_chove_e_os_quadros_das_gotas_repintam_so_os_vaos():
    santuario.definir_montagem(pc.PADRAO)
    seco = _pintar(_tela(cl.SECO), 0.0)
    t = _tela(FORTE)
    _pintar(t, 0.0)
    mono = _ate(t, 0.0, 200.0)
    assert t.chuva.molhando
    img = _pintar(t, mono)
    k = QHD.width() / 2560

    def lum(im, x, y):
        return QColor(im.pixel(round(x * k), round(y * k))).lightness()

    assert lum(img, 1000, 960) != lum(seco, 1000, 960)  # o piso
    assert img != seco
    vaos = t.chuva.faixas(QHD)
    rects, prazo = [], mono
    while not rects or prazo <= mono:
        mono = max(mono + 0.01, prazo)
        rects, prazo = t.scene_tick(mono, QHD)
    cheia = QRect(0, 0, QHD.width(), QHD.height())
    assert any(r in vaos for r in rects) and cheia not in rects


@pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")
def test_com_a_gpu_mandando_a_cpu_nao_pinta_chuva():
    santuario.definir_montagem(pc.PADRAO)
    t = _tela(FORTE)

    class Manda:
        manda, k, morta = True, 1.0, ""

        def tick(self, mono, size, sujos):
            return [], mono + 1.0, True

        def cobre(self, r):
            return False

        def colar(self, p, dev):
            pass

    t.luz = Manda()
    _pintar(t, 0.0)
    _ate(t, 0.0, 200.0)
    assert not t.chuva.molhando


def test_a_gpu_e_a_cpu_andam_na_mesma_chuva(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_HUD_LUZ", "gpu")  # só cria a LuzGpu: a placa abriria no primeiro tick
    monkeypatch.setenv("MAGI_HUD_LUZ_MARCA", str(tmp_path / "marca"))  # nunca a marca do HUD de verdade
    cfg = tmp_path / "config.toml"
    cfg.write_text('[hud]\nluz = "gpu"\n')
    t = ts.TelaSantuario()
    t.ligar_luz(cfg)
    try:
        assert t.luz is not None
        assert t.luz.rampa is t.chuva.rampa and t.luz.clarao is t.chuva.clarao  # o disjuntor não faz pular
    finally:
        t.fechar_luz()
