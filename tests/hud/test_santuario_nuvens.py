"""As nuvens proporcionais ao céu de verdade (Pedro, 2026-12-08): a cobertura do clima, a rampa, o shader (a
forma, o ar no alfa da cena) e a CPU (a camada, as máscaras do céu e do vão, a repintura). Sem rede e sem
placa."""

from __future__ import annotations

import re
from datetime import datetime

import numpy as np
import pytest
from PySide6.QtCore import QRect, QSize
from PySide6.QtGui import QColor, QImage, QPainter
from wired import condessa_ator as ca
from wired import geometria, santuario, santuario_luz
from wired import santuario_chuva_cpu as cc
from wired import santuario_clima as cl
from wired import santuario_gpu as gpu
from wired import santuario_gpu_luz as gl
from wired import santuario_gpu_shaders as sh
from wired import santuario_gpu_vigia as vg
from wired import santuario_nuvens as nv
from wired import santuario_pecas as pc
from wired import santuario_textos as st
from wired import tela_santuario as ts

QHD = QSize(2560, 1440)
CAMADAS = pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")


@pytest.fixture(autouse=True)
def _limpo(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_HUD_LUZ_MARCA", str(tmp_path / "luz.marca"))  # nunca a marca de verdade
    santuario.definir_montagem(pc.PADRAO)
    santuario.definir_deslocamento(0, 0)
    yield
    santuario.definir_montagem(pc.PADRAO)
    santuario.definir_deslocamento(0, 0)


# ---------------------------------------------------------------- a forma e a rampa


def test_a_forma_segue_a_cobertura():
    assert nv.forma(0.0)[1] == 0.0 and nv.forma(nv.SURGE[0])[1] == 0.0  # céu limpo: nenhuma nuvem
    assert 0 < nv.forma(0.12)[1] < 1  # as primeiras aparecem em degradê
    assert nv.forma(nv.DE) == (nv.LIMIAR[0], 1.0)  # em 20% só as pontas passam
    assert nv.forma(nv.CHEIO) == (nv.LIMIAR[1], 1.0) == nv.forma(1.0)  # em 70% fecham o céu
    lims = [nv.forma(c / 100)[0] for c in range(0, 101, 5)]
    assert lims == sorted(lims, reverse=True)  # mais cobertura, mais e maiores
    assert nv.CHEIO == cl.NUBLADO / 100  # onde o clima também fecha o céu e põe a garoa


def test_a_rampa_nunca_pula_e_chega():
    r = nv.RampaNuvens()
    vals, mono = [], 0.0
    for alvo, ate in ((0.4, 60.0), (1.0, 160.0), (0.0, 300.0)):
        while mono < ate:
            vals.append(r.andar(alvo, mono))
            mono += 0.25
        assert r.agora == pytest.approx(alvo, abs=0.002)
    assert max(abs(b - a) for a, b in zip(vals, vals[1:], strict=False)) <= 0.25 / nv.RITMO_S + 1e-6
    r2 = nv.RampaNuvens()
    r2.andar(1.0, 0.0)
    assert r2.andar(1.0, 1e6) == 1.0  # a tela escondida muito tempo: já chegou (até 10 min)
    assert r2.andar(5.0, 1e6 + 1) == 1.0  # o pedido fica entre 0 e 1


def test_a_cobertura_vem_da_ultima_leitura_boa():
    agora = [1000.0]
    c = cl.Clima(cl.Lugar(1.0, 2.0), fonte=lambda _l: cl.Leitura(3, 0.0, 40.0), relogio=lambda: agora[0])
    assert c.cobertura() == 0.0  # sem leitura: céu limpo
    c.consultar()
    assert c.cobertura() == pytest.approx(0.40)
    agora[0] += cl.VALIDADE_S
    assert c.cobertura() == 0.0  # vencida
    assert cl.Clima().cobertura() == 0.0  # sem lugar (o sorteio): só a chuva fecha o céu
    assert nv.cobertura_de(None) == 0.0 and nv.cobertura_de(object()) == 0.0
    assert nv.cobertura_de(c) == 0.0


# ---------------------------------------------------------------- o shader


def test_o_shader_usa_a_forma_do_estudo():
    luz = sh.LUZ
    assert "uniform vec2 nuvem_k;" in luz
    assert f"cn.x / {nv.ESCALA[0]:.1f} + t * {nv.VEL}" in luz and f"cn.y / {nv.ESCALA[1]:.1f}" in luz
    for peso, freq in nv.OITAVAS[1:]:
        assert f"{peso:.2f} * vnoise(qn * {freq}" in luz
    assert f"smoothstep(nuvem_k.x, nuvem_k.x + {nv.BORDA:.2f}, f)" in luz
    assert f"smoothstep({nv.FAIXA[1]:.1f}, {nv.FAIXA[0]:.1f}, c.y)" in luz
    assert f"degrau(a * {nv.OPACA}, 10.0) * ar" in luz
    assert re.search(r"const float NAO_AR = ([\d.]+);", sh.COMUM).group(1) == str(nv.NAO_AR)


def test_a_cena_diz_a_luz_onde_e_ar():
    cena = sh.CENA
    assert "AR_NUVEM = longe;" in cena  # o tema: só o que está bem longe (atrás dos planos e das torres)
    assert "AR_NUVEM = min(AR_PLANO, 1.0 - smoothstep(0.95, 0.80, r)" in cena  # o quarto: não nos prédios
    assert "step(s.a, ar_ate - 0.001)" in cena  # o fundo em planos (§10)
    assert "if (ceu && d < 0.1) d = (1.0 - AR_NUVEM * (1.0 - e.a)) * NAO_AR;" in cena  # nem na frente dela
    # o alfa do céu continua abaixo do corte que o resto dos passes usa para "é céu" (as gotas, o brilho)
    assert nv.NAO_AR < 0.1 < 0.2
    assert "float alto = smoothstep(380.0, 250.0, c.y) * ar;" in sh.LUZ  # o céu fechado da chuva também


class _Motor:
    placa, pendente = "falsa", False

    def __init__(self):
        self.desenhos = []

    def enviar(self, *_a):
        pass

    def por_ceus(self, _imgs):
        pass

    def desenhar(self, receita, *_a, **_k):
        self.desenhos.append(receita)

    def ler(self, img):
        img.fill(QColor(10, 20, 30))

    def pedir(self):
        pass

    def descartar(self):
        pass

    def soltar(self):
        pass

    def fechar(self):
        pass


class _Clima:
    tem_lugar, falhou, clarao = True, False, True

    def __init__(self, cob: float = 0.0):
        self.cob = cob

    def cobertura(self):
        return self.cob

    def agora(self):
        return cl.SECO

    def tempo(self):
        return None

    def iniciar(self):
        pass

    def fechar(self):
        pass


def _tela(gpu_falsa: bool = False, cob: float = 0.0):
    t = ts.TelaSantuario()
    t.palco.ator = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=geometria.SANTUARIO)
    t.clima = _Clima(cob)
    t.nuvens.sincrona = True
    if gpu_falsa:
        motor = _Motor()
        t.luz = gl.LuzGpu(t, gl.Config("gpu"), motor=lambda *_a, **_k: motor,
                          vigia=vg.Vigia(lambda: (0.0, 80.0)), pbo=False)
        t.luz.hora = lambda: santuario_luz.hora_em(datetime(2026, 12, 3, 22, 0))
        t.luz.clima, t.luz.nuvens = t.clima, t.nuvens.rampa  # como o ``ligar_luz``
        t.falso = motor
    return t


def _ate(t, mono, fim, img=None):
    while mono < fim:
        rects, prazo = t.scene_tick(mono, QHD)
        if img is not None:
            for r in rects:
                _pintar(t, mono, r, img)
        mono = max(mono + 0.004, min(prazo, mono + 0.5))
    return mono


def _pintar(t, mono, region=None, img=None, gaming=False):
    d = st.dados_exemplo() | {"gaming": gaming}
    d.pop("agora")
    img = img or QImage(QHD, QImage.Format.Format_RGB32)
    p = QPainter(img)
    t.paint(p, QHD, st.snapshot(d), datetime(2026, 12, 6, 23, 0), mono=mono, region=region)
    p.end()
    return img


@CAMADAS
def test_a_cobertura_chega_ao_motor_pela_rampa():
    t = _tela(gpu_falsa=True, cob=0.0)
    _pintar(t, 0.0)
    mono = _ate(t, 0.0, 3.0)
    assert t.falso.desenhos and t.falso.desenhos[-1]["nuvem_k"][1] == 0.0  # céu limpo: a conta é pulada
    t.clima.cob = 0.4
    n = len(t.falso.desenhos)
    mono = _ate(t, mono, mono + 60.0)
    cobs = [d["cobertura"] for d in t.falso.desenhos[n:]]
    assert cobs[0] < 0.02 and cobs[-1] == pytest.approx(0.4, abs=0.002) and cobs == sorted(cobs)
    assert t.falso.desenhos[-1]["nuvem_k"] == nv.forma(cobs[-1])
    assert t.luz.nuvens is t.nuvens.rampa  # a CPU segue de onde a placa estava


def test_um_tema_sem_nuvens_fica_limpo(monkeypatch):
    t = _tela(cob=0.9)
    monkeypatch.setattr(santuario, "montagem", lambda: pc.Montagem(fundo=pc.Fundo(nuvens=False)))
    alvos = []
    monkeypatch.setattr(t.nuvens, "tick", lambda alvo, *a: (alvos.append(alvo), ([], 1.0))[1])
    t._nuvens_tick(0.0, QHD, False)
    assert alvos == [0.0]


# ---------------------------------------------------------------- a CPU


def test_a_camada_da_volta_sem_emenda():
    f = nv.campo(round(nv.ESCALA[0]) * 3, 200, 0.0).astype(np.float32)
    assert f.dtype == np.float32 and f.shape == (200, 1020)
    passo = np.abs(np.diff(f, axis=1)).max()
    assert np.abs(f[:, 0] - f[:, -1]).max() <= passo + 1  # a última coluna emenda na primeira
    assert np.array_equal(nv.campo(1020, 200, 0.0), nv.campo(1020, 200, 0.0))  # sempre a mesma
    assert 60 < f.mean() < 200 and f.std() > 10


def _camada_falsa(h: int = 300, w: int = 680) -> nv.Camada:
    vazio = QImage(10, 10, QImage.Format.Format_Alpha8)
    return nv.Camada(1.0, QRect(0, 0, w, h), vazio, vazio, nv.campo(w, h, 0.0), w,
                     np.full(h, 0.3, np.float32), gpu.REC[1] + 700, nv.QPoint(0, 0))


def test_mais_cobertura_mais_nuvem_e_nenhuma_perto_do_horizonte():
    c = _camada_falsa()
    assert nv.pintar_camada(c, 0.0, nv.ncor((1, 0, 0))) is None
    medias = []
    for cob in (0.25, 0.4, 0.55, 0.7):
        a = cc._rgba(nv.pintar_camada(c, cob, nv.ncor((1, 0, 0))))[..., 3]
        medias.append(a.mean())
        linha = nv.FAIXA[1] - (c.y0 - gpu.REC[1])  # do horizonte para baixo, nada
        assert a[int(linha) + 1:].max() == 0
    assert medias == sorted(medias) and medias[0] > 0
    assert cc._rgba(nv.pintar_camada(c, 0.7, nv.ncor((1, 0, 0))))[..., 3].max() <= round(255 * nv.OPACA) + 1


def test_a_cor_segue_o_ceu_e_a_hora():
    dia, noite = nv.ncor((1, 0, 0)), nv.ncor((0, 0, 1))
    assert dia != noite
    claro, escuro = nv.cor_base(np.array([0.8]), dia)[0], nv.cor_base(np.array([0.1]), dia)[0]
    assert (claro > escuro).all()  # num céu escuro a nuvem é mais escura


def test_o_ar_de_um_tema_e_o_que_esta_bem_longe(monkeypatch):
    x, y, w, h = gpu.TEX
    a = np.zeros((h, w, 4), np.uint8)
    a[:, w // 2:, 3] = round(0.10 / 0.28 * 255)  # o plano de longe (ou uma torre) na metade da direita
    img = QImage(np.ascontiguousarray(a).data, w, h, w * 4, gpu.RGBA).copy()
    monkeypatch.setattr(gl, "ceus_do_tema", lambda quer, torres=False: {"noite": img} if torres else None)
    m = pc.Montagem(ceu=object(), fundo=pc.Fundo())
    ar = nv._ar_do_ceu(m, QImage())
    assert ar[y + 10, x + 10] == 1.0 and ar[y + 10, x + w - 10] == 0.0
    assert ar[:y].max() == 0.0  # fora do recorte da luz, nada


@CAMADAS
def test_o_ar_do_quarto_nao_passa_na_frente_dos_predios():
    ar = nv._ar_do_ceu(pc.PADRAO, santuario._original(santuario.CEU_PATH))
    assert ar[250:450, 1000:1600].mean() > 0.97  # o vão de cima é céu aberto
    baixo = ar[700:880, 900:1800]
    assert (baixo < 0.05).mean() > 0.3 and (baixo > 0.95).mean() > 0.1  # os prédios de baixo tapam


@CAMADAS
def test_na_cpu_as_nuvens_ficam_no_vao_e_andam():
    t = _tela(cob=0.5)
    t.nuvens.rampa.andar(0.5, 0.0)
    t.nuvens.rampa._v = t.nuvens.rampa._s = 0.5  # já assentada
    seco = _pintar(_tela(cob=0.0), 0.0)
    _pintar(t, 0.0)
    mono = _ate(t, 0.0, 3.0)
    assert t.nuvens.visiveis
    um = _pintar(t, mono)
    c = t.nuvens.camada(QHD)
    r = c.rect
    a, b = cc._rgba(seco).astype(int), cc._rgba(um).astype(int)
    no_vao = np.abs(a - b)[r.top(): r.bottom() + 1, r.left(): r.right() + 1, :3].max(axis=2) > 3
    assert no_vao.sum() > 20000  # há nuvem na tela
    so = QImage(QHD, QImage.Format.Format_ARGB32_Premultiplied)  # só as nuvens, numa folha transparente
    so.fill(0)
    p = QPainter(so)
    t.nuvens.pintar(p, QRect(0, 0, QHD.width(), QHD.height()), QHD)
    p.end()
    nuvem = cc._rgba(so)[..., 3] > 0
    ys, xs = np.where(nuvem)
    assert nuvem.sum() > 20000
    assert xs.min() >= r.left() and xs.max() <= r.right() and ys.min() >= r.top() and ys.max() <= r.bottom()
    alfa = cc._rgba(santuario._original(santuario.AMBIENTE_PATH))[..., 3]
    assert (alfa[nuvem] < nv.CEU_ALFA).all()  # só no vão: nada sobre a parede nem o guarda-corpo
    ar = nv.ar_do_ceu(pc.PADRAO, santuario._original(santuario.CEU_PATH))
    assert (ar[nuvem] > 0).all()  # nem na frente dos prédios
    # anda: ~4 px QHD por segundo, de 2 em 2, repintando só o vão
    passo = t.nuvens._passo
    rects, prazo = t.scene_tick(mono + 0.6, QHD)
    assert t.nuvens._passo > passo
    assert QRect(r) in rects or any(x.contains(r) for x in rects)
    assert prazo - (mono + 0.6) <= nv.PASSO_PX / nv.VEL_PX + 0.01
    dois = _pintar(t, mono + 0.6)
    assert (cc._rgba(dois) != cc._rgba(um)).any()


@CAMADAS
def test_a_cobertura_muda_em_degraus_e_para_com_jogo_aberto():
    t = _tela(cob=0.0)
    _pintar(t, 0.0)
    mono = _ate(t, 0.0, 2.0)
    assert not t.nuvens.visiveis
    t.clima.cob = 0.6
    mostras, mono0 = [], mono
    while mono < mono0 + 70:
        t.scene_tick(mono, QHD)
        mostras.append(t.nuvens.mostra)
        mono += 0.25
    assert mostras[0] == 0.0 and mostras[-1] == pytest.approx(0.6) and mostras == sorted(mostras)
    assert len(set(mostras)) >= 10  # nada seco: uma dezena de degraus no caminho
    # jogo aberto (``quieto``): as nuvens param no lugar
    passo = t.nuvens._passo
    for k in range(20):
        t.nuvens.tick(0.6, mono + k, True, True, QHD)
    assert t.nuvens._passo == passo


@CAMADAS
def test_com_a_gpu_mandando_a_cpu_nao_pinta_nuvem():
    t = _tela(cob=0.5)
    t.nuvens.rampa._v = t.nuvens.rampa._s = 0.5
    _pintar(t, 0.0)
    _ate(t, 0.0, 1.0)
    assert t.nuvens.visiveis
    rects, _ = t.nuvens.tick(0.5, 2.0, False, False, QHD)  # a placa assumiu: o vão uma última vez
    assert rects and not t.nuvens.visiveis
    assert t.nuvens.tick(0.5, 3.0, False, False, QHD)[0] == []


@CAMADAS
def test_a_camada_de_outro_tema_entra_devagar(monkeypatch):
    t = _tela(cob=0.5)
    n = t.nuvens
    n.rampa._v = n.rampa._s = 0.5
    for k in range(10):  # a primeira também entra devagar (já havia nuvem pedida)
        n.tick(0.5, k * 0.5, True, False, QHD)
    assert n.visiveis and n.entrada == 1.0
    monkeypatch.setattr(cc, "chave", lambda: ("outro",))  # o tema mudou
    entradas, mono = [], 6.0
    while mono < 6.0 + nv.ENTRADA_S + 1:
        n.tick(0.5, mono, True, False, QHD)
        entradas.append(n.entrada)
        mono += 0.1
    assert entradas[0] == 0.0 and entradas[-1] == 1.0 and entradas == sorted(entradas)
    assert len(set(entradas)) == nv.ENTRADA_PASSOS + 1


@CAMADAS
def test_a_chuva_da_cpu_fecha_so_o_ceu():
    m = cc.mascaras(QHD)
    ar = nv.ar_do_ceu(pc.PADRAO, santuario._original(santuario.CEU_PATH))
    a = cc._rgba(m.nuvem)[..., 3]
    r = m.ceu_rect
    sob = ar[r.top(): r.top() + a.shape[0], r.left(): r.left() + a.shape[1]]
    assert a[sob < 0.01].max() == 0 and a.max() > 200
