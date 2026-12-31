"""A luz do santuário na GPU (SDD ``santuario-luz``, T1 a T5b), sem placa: mapas, horas, vigia, escada,
disjuntor, a tela com um motor de mentira e a sombra por quadro. O OpenGL de verdade é conferido à mão
(``hud/tools/santuario_gpu_check.py``).
"""

from __future__ import annotations

import json
import math
import os
import random
import threading
import time
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PySide6.QtCore import QRect, QSize
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter
from wired import condessa_ator as ca
from wired import geometria, pet_vivo, santuario, santuario_luz
from wired import santuario_camera as camera
from wired import santuario_clima as clima
from wired import santuario_gpu as gpu
from wired import santuario_gpu_horas as horas
from wired import santuario_gpu_luz as gl
from wired import santuario_gpu_shaders as sh
from wired import santuario_gpu_vigia as vg
from wired import santuario_pontos as sp
from wired import santuario_textos as st
from wired import tela_santuario as ts

QHD = QSize(2560, 1440)
pytestmark = pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")


@pytest.fixture(scope="module", autouse=True)
def _app():
    return QGuiApplication.instance() or QGuiApplication([])


@pytest.fixture(autouse=True)
def _limpo(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_HUD_LUZ_MARCA", str(tmp_path / "luz.marca"))
    santuario.definir_deslocamento(0, 0)
    yield
    santuario.definir_deslocamento(0, 0)


# ---------------------------------------------------------------- T1: os mapas


def _mapa(nome: str) -> np.ndarray:
    img = QImage(str(santuario.SANTUARIO_DIR / nome)).convertToFormat(gpu.RGBA)
    assert (img.width(), img.height()) == gpu.TEX[2:]
    return gpu._rgba(img)


def test_mapa_de_profundidade():
    m = _mapa("mapa-profundidade.png")
    amb = QImage(str(santuario.AMBIENTE_PATH)).convertToFormat(gpu.RGBA).copy(*gpu.TEX)
    prof, atras, mat = m[..., 0] / 255, m[..., 1] / 255, m[..., 2]
    assert not prof[gpu._rgba(amb)[..., 3] == 0].any()  # onde a arte é um vão, é céu
    assert (atras[(prof > 0)] <= prof[prof > 0] + 1 / 255).mean() > 0.99  # o que está atrás está atrás
    # fora das rampas (piso e paredes inclinadas), as superfícies caem nos 32 degraus que o shader procura
    v = prof[(prof > 0) & (mat < 200)] * 32
    assert (np.abs(v - v.round()) < 0.07).mean() > 0.80
    # os pés dela, na casa, caem no pivô da câmera (23/32): ela não sai do lugar
    x, y = sp.PONTOS["casa"][0] - gpu.TEX[0], sp.PISO_BAIXO - gpu.TEX[1]
    assert abs(prof[y, x] - 23 / 32) < 0.02 and mat[y, x] == 255
    # o guarda-corpo e a viga de cima ficam na frente dela (o corte do shader é 0,79)
    assert prof[sp.FRENTE_CIMA_XY[1] + 130 - gpu.TEX[1], 1300 - gpu.TEX[0]] > 0.85


def test_nada_da_cena_fica_na_frente_das_bandeiras():
    """O shader só mostra a camada dela onde a cena está atrás (profundidade < 0,79): a viga da frente tampa
    o que pender acima de y 616."""
    from wired import santuario_bandeiras as sb

    prof = _mapa("mapa-profundidade.png")[..., 0] / 255
    for m in sb.MOLDES.values():
        x0, y0 = m.x0 - sb.MARGEM - gpu.TEX[0], sb.Y0 - gpu.TEX[1]
        x1 = m.x0 + (sb.N - 1) * m.passo_x + m.larg + sb.MARGEM - gpu.TEX[0]
        assert (prof[y0 : y0 + m.alt + sb.QUEDA * sb.CEL, x0:x1] < 0.79).all(), m.nome
    assert (prof[588 - gpu.TEX[1] : 610 - gpu.TEX[1], 900 - gpu.TEX[0] : 1400 - gpu.TEX[0]] >= 0.79).any()


def test_mapa_de_tras_so_perto_das_silhuetas():
    m = _mapa("mapa-atras.png")
    assert 0.05 < m[..., :3].any(-1).mean() < 0.5


def test_mapa_ausente_ou_errado_e_falha(tmp_path):
    vazia = QImage(*santuario.REF, gpu.RGBA)
    with pytest.raises(gpu.Falhou):
        gpu.Motor(vazia, vazia, tmp_path)


# ---------------------------------------------------------------- T3: as horas


def _hora(h: float):
    return santuario_luz.hora_em(datetime(2026, 12, 3, int(h), round(h % 1 * 60)))


def test_horas_puras_dao_a_receita_aprovada():
    for h, nome in ((12, "dia"), (18.25, "tarde"), (22, "noite"), (2, "noite")):
        r = horas.misturar(horas.alvo(_hora(h)))
        assert {k: r[k] for k in horas.RECEITAS[nome]} == pytest.approx(horas.RECEITAS[nome])
        assert r["lanternas"] == pytest.approx((horas.RECEITAS[nome]["forca"],) * 6), nome


def test_a_noite_e_a_variante_com_mais_contraste():
    n = horas.RECEITAS["noite"]
    assert n["amb"] == (0.36, 0.36, 0.60) and n["forca"] == 2.1 and n["ceu_k"] == 0.70


def test_receitas_com_as_mesmas_chaves_e_tamanhos():
    base = horas.RECEITAS["noite"]
    for r in horas.RECEITAS.values():
        assert set(r) == set(base)
        assert all(isinstance(r[k], tuple) == isinstance(base[k], tuple) for k in base)


def test_o_dia_inteiro_sem_salto_de_um_minuto_para_o_outro():
    antes = None
    for m in range(1441):
        r = horas.misturar(horas.alvo(_hora((m % 1440) / 60)))
        v = np.array([*r["amb"], *r["ela"], r["mistura"], r["sol_k"], *r["lanternas"]])
        if antes is not None:
            assert np.abs(v - antes).max() < 0.45, (
                m
            )  # o maior é uma lanterna acendendo (e a transição leva 2 s)
        antes = v


def test_ceu_noite_provisorio():
    assert horas.alvo(_hora(12), ceu="noite").pesos == (0.0, 0.0, 1.0)


def test_transicao_leva_dois_segundos_e_muda_de_rumo_sem_pulo():
    t = horas.Transicao()
    dia, noite = horas.alvo(_hora(12)), horas.alvo(_hora(22))
    t.para(dia, 0.0)
    assert t.agora(0.0) == dia
    t.para(noite, 10.0)
    assert t.agora(10.0).pesos == dia.pesos
    passos = [t.agora(10 + i / 15).pesos[2] for i in range(31)]
    assert passos[-1] == 1.0 and all(0 <= b - a < 0.12 for a, b in zip(passos, passos[1:], strict=False))
    t.para(dia, 11.0)  # no meio
    assert t.agora(11.0).pesos[2] == pytest.approx(0.5)
    assert t.agora(13.0) == dia


# ---------------------------------------------------------------- T4: vigia, escada, disjuntor

BOA, RUIM = vg.Medida(1.0, 90, 4), vg.Medida(2.4, 90, 4)


def test_vigia_junta_a_cada_5_s():
    ns = [0.0]
    v = vg.Vigia(lambda: (ns[0], 85.0))
    assert v.olhar(0.0) is None
    for i in range(20):
        v.quadro(float(i))
    ns[0] = 0.1e9  # 100 ms de GPU
    assert v.olhar(4.9) is None
    m = v.olhar(5.0)
    assert m == vg.Medida(pytest.approx(2.0), 85.0, 19.0)
    v.parar()
    assert v.olhar(100.0) is None  # a pausa não entra na conta


def test_tetos():
    assert BOA.cabe() and not RUIM.cabe()
    assert not vg.Medida(1, 401, 1).cabe() and not vg.Medida(1, 10, 30).cabe()
    assert (vg.TETO_GPU, vg.TETO_VRAM_MB) == (2.0, 400.0)  # os do Pedro


def test_disjuntor(tmp_path):
    marca, agora = tmp_path / "sub" / "m", [1e9]
    d = vg.Disjuntor(marca, lambda: agora[0])
    assert d.abrir() and marca.exists()
    d.quadro_bom(0.0)
    d.quadro_bom(29.0)
    assert marca.exists()
    d.quadro_bom(30.0)
    assert not marca.exists()
    assert vg.Disjuntor(marca, lambda: agora[0]).abrir()  # esta sessão "morre" sem fechar
    agora[0] += 60
    d = vg.Disjuntor(marca, lambda: agora[0])
    assert not d.abrir()
    d.fechar()
    assert marca.exists()  # quem não ligou não apaga a marca dos outros
    agora[0] += vg.VALE_S
    d = vg.Disjuntor(marca, lambda: agora[0])
    assert d.abrir()
    d.fechar()
    assert not marca.exists()


def test_processo_nao_quebra_sem_placa():
    ns, mb = vg.processo()
    assert ns >= 0 and mb >= 0


# ---------------------------------------------------------------- configuração


def test_config(tmp_path, monkeypatch):
    monkeypatch.delenv("MAGI_HUD_LUZ", raising=False)
    f = tmp_path / "c.toml"
    assert gl.ler_config(f) == gl.Config("cpu", "suave", "igual", "shader")  # o padrão é desligada
    f.write_text('[hud]\nluz = "gpu"\nluz_estilo = "pixel"\nluz_jogo = "cpu"\nluz_ceu = "xis"\n')
    assert gl.ler_config(f) == gl.Config("gpu", "pixel", "cpu", "shader")
    monkeypatch.setenv("MAGI_HUD_LUZ", "cpu")
    assert gl.ler_config(f).luz == "cpu"


# ---------------------------------------------------------------- T5: na tela

COR = QColor(10, 200, 30)


class MotorFalso:
    """O contrato do ``santuario_gpu.Motor``, sem OpenGL. ``erro``: em que chamada falha."""

    placa = "falsa"

    def __init__(self, *_a, erro: str = "") -> None:
        self.erro, self.fechado, self.pendente, self.pronta = erro, 0, False, True
        self.desenhos, self.envios, self.lidas, self.ceus = [], [], [], []

    def _talvez(self, nome: str) -> None:
        if self.erro == nome:
            raise gpu.Falhou(f"{nome} falhou")

    def enviar(self, camada, img, r):
        self._talvez("enviar")
        self.envios.append((camada, QRect(r)))

    def por_ceus(self, imgs):
        self.ceus.append(imgs)

    def desenhar(self, receita, t, cam, atores, fogo, lanternas, **kw):
        self._talvez("desenhar")
        self.desenhos.append((receita, t, cam, atores, fogo, lanternas, kw))

    def pedir(self):
        self.pendente = True

    def descartar(self):
        self.pendente = False

    def receber(self, img, espera_ms=0.0):
        self._talvez("receber")
        if not self.pronta:
            return False
        self.pendente = False
        self.lidas.append("pbo")
        img.fill(COR)
        return True

    def ler(self, img):
        self.lidas.append("direta")
        img.fill(COR)

    def soltar(self):
        pass

    def fechar(self):
        self.fechado += 1


def _tela(**kw):
    t = ts.TelaSantuario()
    t.palco.ator = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=geometria.SANTUARIO)
    if kw.pop("gpu", True):
        motor = MotorFalso(erro=kw.pop("erro", ""))
        t.luz = gl.LuzGpu(
            t, gl.Config("gpu", **kw), motor=lambda *_a, **_k: motor, vigia=vg.Vigia(lambda: (0.0, 80.0))
        )
        t.luz.hora = lambda: _hora(22)
        t.falso = motor
    return t


def _snap(**kw):
    d = st.dados_exemplo()
    agora = d.pop("agora")
    s = st.snapshot(d)
    for k, v in kw.items():
        setattr(s, k, v)
    return s, agora


def _pintar(t, region=None, img=None, mono=0.0, **kw) -> QImage:
    s, agora = _snap(**kw)
    img = img or QImage(QHD, QImage.Format.Format_RGB32)
    p = QPainter(img)
    t.paint(p, QHD, s, agora, mono=mono, region=region)
    p.end()
    return img


def _ate(t, mono: float, fim: float, img=None) -> float:
    while mono < fim:
        rects, prazo = t.scene_tick(mono, QHD)
        for r in rects:
            if img is not None:
                _pintar(t, r, img, mono)
        mono = max(mono + 0.004, min(prazo, mono + 0.1))
    return mono


def test_cpu_e_o_padrao_e_pinta_igual(tmp_path, monkeypatch):
    """Com ``"cpu"`` nada é criado e os pixels são os mesmos, parada, andando e com a câmera deslocada."""
    monkeypatch.delenv("MAGI_HUD_LUZ", raising=False)
    a, b = _tela(gpu=False), _tela(gpu=False)
    b.ligar_luz(tmp_path / "sem.toml", lambda: True)
    assert b.luz is None
    b.fechar_luz()
    for x in (a, b):
        x.palco.ator.ir("teclado")
        x.palco.elementos = [e for e in x.palco.elementos if type(e).__name__ not in ("Vaga", "VagaVagalume")]
    for mono in (0.0, 0.5, 1.0, 2.5):
        ia = ib = None
        for x in (a, b):  # cada uma com a câmera dela
            santuario.definir_deslocamento(0, 0)
            rects, prazo = x.scene_tick(mono, QHD)
            img = _pintar(x, mono=mono)
            ia, ib = (img, None) if x is a else (ia, img)
        assert ia == ib, mono


def test_falha_volta_a_pintura_de_sempre_pixel_a_pixel():
    t, base = _tela(), _tela(gpu=False)
    _ate(t, 0.0, 1.5)
    t.falso.erro = "desenhar"
    _ate(t, 1.5, 3.0)
    assert t.luz.morta and t.luz.k == 0 and t.luz.img is None
    santuario.definir_deslocamento(0, 0)
    t._static = t._static_desl = None
    for x in (t, base):  # o mesmo quadro dela e da gata, sem as pétalas (cada tela sorteia as suas)
        x.palco.elementos = [e for e in x.palco.elementos if type(e).__module__ == "wired.condessa_pontos"]
        x.vento_canto._visto = None  # as flores do canto paradas (cada tela tem o seu vento)
        for tf in x.vento_musgo.tufos:  # e o musgo das molduras também
            tf.visto = None
        x.palco.ator.player.tocar("idle", 0.0, loop=True)
        x.palco.ator._cabelo_ms = 0.0  # e o cabelo solto no mesmo passo
        gata = next(e for e in x.palco.elementos if type(e).__name__ == "Gata")
        gata.player.tocar("gato:sentado", 0.0, loop=True)
        gata.vida.e = pet_vivo.QUIETO  # o rabo, as orelhas e a piscada também no mesmo ponto
        x.palco.ator._origem = (0.0, 0.0)
    assert _pintar(t) == _pintar(base)


def test_entra_com_mistura_e_cola_so_no_quarto():
    t = _tela()
    img = _pintar(t)
    rects, _ = t.scene_tick(0.0, QHD)
    assert 0 <= t.luz.k < 1 and t.falso.lidas == ["direta"]  # o primeiro não espera o seguinte
    ks = []
    mono = 0.0
    while mono < 1.0:
        rects, prazo = t.scene_tick(mono, QHD)
        ks.append(t.luz.k)
        for r in rects:
            _pintar(t, r, img, mono)
        mono = max(mono + 0.004, min(prazo, mono + 0.1))
    assert ks[-1] == 1.0 and max(b - a for a, b in zip(ks, ks[1:], strict=False)) < 0.25  # nada seco
    assert "pbo" in t.falso.lidas
    assert img.pixelColor(1200, 700) == COR  # o quarto
    assert img.pixelColor(400, 1200) != COR  # o painel, por cima
    assert img.pixelColor(1250, 290) == COR  # onde ficava a placa: o quarto
    inteira = _pintar(t, mono=1.0)
    assert inteira.pixelColor(1200, 700) == COR and inteira.pixelColor(2300, 1300) != COR


def test_as_regioes_cobrem_tudo_o_que_se_ve_do_quarto():
    t = _tela()
    _pintar(t)
    coberto = np.zeros((1440, 2560), bool)
    for r in t.luz.regioes():
        coberto[r.y() : r.bottom() + 1, r.x() : r.right() + 1] = True
        assert gl.RECT.contains(r)
    mold = (
        santuario.no_dispositivo("molduras", QHD)
        .toImage()
        .convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    )
    visto = np.zeros_like(coberto)
    x, y, w, h = gpu.REC
    visto[y : y + h, x : x + w] = gl._alfa(mold)[y : y + h, x : x + w] < gl.TAMPADO
    assert not (visto & ~coberto).any()


def test_ritmo_de_10_quadros_e_so_com_a_tela_a_vista():
    t = _tela()
    mono = _ate(t, 0.0, 2.0)
    n = len(t.falso.desenhos)
    mono = _ate(t, mono, mono + 4.0)
    assert 38 <= len(t.falso.desenhos) - n <= 42
    n, t.a_vista = len(t.falso.desenhos), False
    mono = _ate(t, mono, mono + 3.0)
    assert len(t.falso.desenhos) == n
    t.a_vista, t.falso.lidas[:] = True, []
    t.scene_tick(mono, QHD)
    assert t.falso.lidas == ["direta"]  # voltou: a leitura pedida antes era velha


@pytest.mark.parametrize("erro", ["enviar", "desenhar", "receber"])
def test_qualquer_erro_desliga_com_o_ultimo_quadro_esmaecendo(erro):
    t = _tela()
    mono = _ate(t, 0.0, 1.5)
    assert t.luz.k == 1.0
    t.falso.erro = erro
    t.luz._sujar([t.quarto])
    ks = []
    while mono < 3.0:
        _, prazo = t.scene_tick(mono, QHD)
        ks.append(t.luz.k)
        mono = max(mono + 0.004, min(prazo, mono + 0.1))
    assert erro in t.luz.morta and t.falso.fechado == 1 and t.luz.motor is None
    assert ks[-1] == 0 and max(a - b for a, b in zip(ks, ks[1:], strict=False)) < 0.25
    n = len(t.falso.desenhos)
    _ate(t, mono, mono + 2)
    assert len(t.falso.desenhos) == n  # não tenta de novo nesta sessão


def test_motor_que_nem_abre_deixa_a_tela_de_sempre():
    def quebra(*_, **__):
        raise OSError("sem driver")

    t = _tela()
    t.luz._criar = quebra
    _ate(t, 0.0, 1.0)
    assert "sem driver" in t.luz.morta and t.luz.k == 0
    _pintar(t)


def test_placa_ocupada_nao_trava_descansa_e_volta_sozinha():
    t = _tela()
    mono = _ate(t, 0.0, 1.5)
    n, t.falso.pronta = len(t.falso.desenhos), False
    mono = _ate(t, mono, mono + 2.0)
    assert len(t.falso.desenhos) <= n + 1 and not t.luz.morta and t.luz.k == 1.0  # fica o último quadro
    mono = _ate(t, mono, mono + 2.0)
    assert t.luz.k == 0 and not t.luz.morta  # a pintura de sempre enquanto o jogo usa a placa
    n, t.falso.pronta = len(t.falso.desenhos), True
    _ate(t, mono, mono + gl.DESCANSO_S + 1.0)
    assert t.luz.k == 1.0 and len(t.falso.desenhos) > n


def _luz_cara(t):
    """A placa sempre acima do teto (4% de GPU)."""
    ns = [0.0]

    def ler():
        ns[0] += 0.2e9
        return ns[0], 80.0

    t.luz.vigia = vg.Vigia(ler)


@pytest.mark.parametrize("jogo", [False, True])
def test_medida_ruim_nunca_desliga_nem_baixa_a_luz(jogo):
    """(Pedro, 2026-12-29) O p95 do quadro acima de 12 ms matava a luz até o HUD reabrir."""
    t = _tela()
    _luz_cara(t)
    t.luz.jogo_aberto = lambda: jogo
    mono = _ate(t, 0.0, 60.0)
    assert not t.luz.apagada and t.luz.k == 1.0
    n = len(t.falso.desenhos)
    _ate(t, mono, mono + 3.0)
    assert 29 <= len(t.falso.desenhos) - n <= 32
    assert "raios" not in t.falso.desenhos[-1][6]  # os efeitos inteiros (o padrão do motor)


def test_erro_da_placa_com_jogo_ainda_desliga():
    t = _tela(erro="desenhar")
    t.luz.jogo_aberto = lambda: True
    _ate(t, 0.0, 1.0)
    assert "desenhar falhou" in t.luz.morta


def test_o_gato_desliga_liga_e_a_escolha_fica():
    t = _tela()
    mono = _ate(t, 0.0, 1.5)
    assert t.luz.k == 1.0
    assert t.gato_segurado(mono) is False and t.gato.vivo
    mono = _ate(t, mono, mono + 2.0)
    assert t.luz.k == 0 and t.luz.motor is None and t.falso.fechado == 1 and not t.gato.vivo
    assert not vg.marca_path().exists()  # uma saída limpa: o disjuntor não arma
    outra = _tela()  # o HUD reabriu
    _ate(outra, 0.0, 1.5)
    assert outra.luz.k == 0 and not outra.falso.desenhos
    assert outra.gato_segurado(1.5) is True
    _ate(outra, 1.5, 3.5)
    assert outra.luz.k == 1.0 and not vg.desligada()


def test_o_gato_passa_por_cima_do_disjuntor_e_do_erro():
    vg.marca_path().write_text("a última sessão caiu", encoding="utf-8")
    t = _tela()
    mono = _ate(t, 0.0, 1.0)
    assert t.luz.morta == "disjuntor"
    assert t.gato_segurado(mono) is True
    mono = _ate(t, mono, mono + 1.5)
    assert t.luz.k == 1.0
    t.falso.erro = "desenhar"
    mono = _ate(t, mono, mono + 2.0)
    assert t.luz.morta
    t.falso.erro = ""
    assert t.gato_segurado(mono) is True
    _ate(t, mono, mono + 1.5)
    assert t.luz.k == 1.0


def test_disjuntor_na_tela(tmp_path):
    marca = vg.marca_path()
    t = _tela()
    _ate(t, 0.0, 1.0)
    assert marca.exists()  # ligou e ainda não provou 30 s
    t2 = _tela()  # a "sessão seguinte", com a marca lá
    _ate(t2, 0.0, 1.0)
    assert t2.luz.morta == "disjuntor" and not t2.falso.desenhos and marca.exists()
    t.fechar_luz()
    assert not marca.exists() and t.falso.fechado == 1
    t.fechar_luz()


def test_outro_tamanho_tema_troca_e_jogo_ficam_na_cpu():
    t = _tela(jogo="cpu")
    assert t.luz.pode(QHD) and not t.luz.pode(QSize(1920, 1080))
    t.luz.jogo_aberto = lambda: True
    assert not t.luz.pode(QHD)
    t.luz.jogo_aberto = lambda: False
    t.troca = SimpleNamespace(aparece=True)
    assert not t.luz.pode(QHD)
    t.troca = SimpleNamespace(aparece=False)  # ainda carregando, ou só um degrau da hora
    assert t.luz.pode(QHD)
    t.troca = None
    from wired import santuario_pecas as pc

    antes = santuario.montagem()
    try:
        santuario.definir_montagem(pc.Montagem(luz="#ffaa55"))
        assert not t.luz.pode(QHD)
    finally:
        santuario.definir_montagem(antes)


def test_a_camera_anda_no_shader_e_o_clique_fica_no_lugar():
    t = _tela()
    t.camera_k = 1.0  # a chave ``[hud] camera`` religada (o padrão é parada)
    mono = _ate(t, 0.0, 1.5)
    t.ponteiro(QRect(2500, 1400, 1, 1).topLeft(), QHD, mono)
    mono = _ate(t, mono, mono + 3.0)
    assert santuario.deslocamento() == (0, 0)
    cam = t.falso.desenhos[-1][2]
    assert cam[0] < -0.9 and cam[1] < -0.8  # quase no extremo, contínuo
    antes = t.falso.desenhos[-2][2]
    assert abs(cam[0] - antes[0]) < 0.05
    t.falso.erro = "desenhar"  # caiu: a câmera da CPU volta
    _ate(t, mono, mono + 2.0)
    assert santuario.deslocamento() == t.camera.desl != (0, 0)


def test_so_o_que_mudou_sobe_para_a_placa():
    t = _tela()
    mono = _ate(t, 0.0, 1.0)
    cheio = gpu.TEX[2] * gpu.TEX[3]
    assert t.falso.envios[0][1].width() * t.falso.envios[0][1].height() == cheio
    t.falso.envios.clear()
    _ate(t, mono, mono + 4.0)
    ela = [r.width() * r.height() for n, r in t.falso.envios if n == "ela"]
    assert ela and np.median(ela) < cheio * 0.25


def test_fogo_aceso_e_a_setima_lanterna_e_a_chama_vai_na_camada_que_brilha():
    t = _tela()
    _ate(t, 0.0, 1.0)
    assert t.falso.desenhos[-1][4][3] == 0.0
    t.falso.envios.clear()
    b = next(e for e in t.palco.elementos if type(e).__name__ == "Braseiro")
    b.tick = lambda mono, sky: (False, mono + 9)
    b.nivel = 8
    b._ms = 0.0
    t.luz._sujar([t.quarto])
    _ate(t, 1.0, 1.3)
    assert b.nivel == 8 and t.falso.desenhos[-1][4][3] > 0.4
    assert any(n == "vivo" for n, _ in t.falso.envios)
    assert t.falso.desenhos[-1][6]["tem_vivo"]
    x, y = sp.BRASEIRO_CHAMA[0] - gpu.TEX[0], sp.BRASEIRO_CHAMA[1] - gpu.TEX[1]
    assert gl._alfa(t.luz._camadas["vivo"])[y - 40 : y, x - 20 : x + 20].any()
    assert not gl._alfa(t.luz._camadas["vivo"])[y + 30 :, x - 20 : x + 20].any()  # a bacia não brilha


def test_bandeiras_o_pano_recebe_a_luz_e_o_clarao_vai_na_camada_que_brilha(tmp_path, monkeypatch):
    """Equipe e arte inventadas: o pano vai na camada dela (a luz da hora o pega); o clarão e as estrelas, na
    que brilha, e só enquanto duram."""
    from wired import pokemon_save as ps
    from wired import santuario_bandeiras as sb

    monkeypatch.setenv("MAGI_SANTUARIO_DIR", str(tmp_path / "santuario"))
    t = _tela()
    mono = _ate(t, 0.0, 1.0)
    um = ps.Pokemon(1, 0, 10, "Teste", True, 4, False, False, 20, 20)
    t.definir_equipe(ps.Equipe("scarlet", (um,) + (None,) * 5))
    b = t.bandeiras.elementos[0]
    x, y = sb.X0 - gpu.TEX[0], sb.Y0 - gpu.TEX[1]
    caixa = (slice(y, y + sb.ALT), slice(x, x + sb.LARG + 2 * sb.MARGEM))
    clarao = False
    while mono < 8.0:
        mono = _ate(t, mono, mono + 0.1)
        if b._clarao is not None and b.passo == sb.ABERTA:
            clarao |= bool(gl._alfa(t.luz._camadas["vivo"])[caixa].any())
    assert clarao and b._clarao is None
    t.luz._sujar(b.rects())
    mono = _ate(t, mono, mono + 0.3)
    assert gl._alfa(t.luz._camadas["ela"])[caixa].any()
    assert not gl._alfa(t.luz._camadas["vivo"])[caixa].any()  # parada, nada brilha
    assert not t.luz.morta


def test_o_guarda_corpo_de_cima_nao_entra_na_camada_dela():
    """Quem tampa é a profundidade; e o recorte volta ao cache para a pintura de sempre."""
    from wired import condessa_pontos as cp

    t = _tela()
    a = t.palco.ator
    a._x, a._piso = a.geo.pontos["varanda"]
    _pintar(t)
    antes = dict(cp._FRENTES)
    assert any(v is not None for k, v in antes.items() if "frente-cima" in k[0].imagem)
    _ate(t, 0.0, 0.2)
    assert {k: v for k, v in cp._FRENTES.items() if k in antes} == antes
    y, h = sp.FRENTE_CIMA_XY[1], sp.FRENTE_CIMA_TAM[1]
    faixa = gl._alfa(t.luz._camadas["ela"])[y + 120 - gpu.TEX[1] : y + h - gpu.TEX[1]]
    assert not faixa[:, 1250 + 120 - gpu.TEX[0] :].any()


def test_o_enfeite_da_frente_leva_a_marca_que_o_corrimao_respeita(tmp_path, monkeypatch):
    """O plano "frente" pisa no corrimão, que na profundidade é mais perto: sem a marca no alfa, o shader
    tampava a base dele (a sela sumia atrás da madeira). O de trás continua sem marca."""
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
    import santuario_enfeites_check as ec
    from wired import santuario_enfeites as se

    ec.sintetico(tmp_path)
    t = _tela()
    t.palco.ator._x = 1700  # longe das duas peças
    t.enfeites = se.Gerente(tmp_path, sincrono=True)
    t.pedir_enfeites("party")
    _pintar(t)
    _ate(t, 0.0, 9.0)
    alfa = gl._alfa(t.luz._camadas["ela"])
    pecas = {e.d.plano: e for e in t.enfeites.elementos}
    marca = gl.ALFA_FRENTE

    def de(e) -> np.ndarray:
        x, y, w, h = e.caixa(9.0).getRect()
        return alfa[y - gpu.TEX[1] : y + h - gpu.TEX[1], x - gpu.TEX[0] : x + w - gpu.TEX[0]]

    assert (de(pecas["frente"]) == marca).mean() > 0.3 and de(pecas["frente"]).max() == marca
    assert (de(pecas["atras"]) == 255).any() and not (de(pecas["atras"]) == marca).any()
    assert f"e.a * 255.0 - {marca}.0" in sh.CENA and "|| na_frente" in sh.CENA


# ---------------------------------------------------------------- T5b: a sombra


def _silhueta(*pes: tuple[int, int, int]) -> np.ndarray:
    """Um corpo com pés em (x0, x1, y de baixo)."""
    a = np.zeros((100, 80), np.uint8)
    a[10:60, 20:60] = 255
    for x0, x1, y in pes:
        a[60:y, x0:x1] = 255
    return a


def test_solas():
    s = gl.solas(_silhueta((22, 32, 95), (45, 55, 91)))
    assert (s.baixa, s.alta, s.x0, s.x1, s.pe0, s.pe1) == (95, 91, 20, 60, 22, 55)
    assert gl.solas(_silhueta((22, 55, 95))).alta == 92  # um pé só: o degrau da bota
    assert gl.solas(_silhueta((22, 32, 95), (45, 55, 80))).alta == 92  # o outro pé está no ar
    assert gl.solas(np.zeros((9, 9), np.uint8)) is None


def test_chao_e_altura_sem_degrau():
    assert gl.chao_e_altura(0) == (0, 0) and gl.chao_e_altura(-3) == (-3, 0) and gl.chao_e_altura(2) == (2, 0)
    assert gl.chao_e_altura(-14) == (0, 14)
    v = [gl.chao_e_altura(-y / 4) for y in range(0, 80)]
    for (c0, h0), (c1, h1) in zip(v, v[1:], strict=False):
        assert abs(c1 - c0) <= 0.5 and 0 <= h1 - h0 <= 0.5


def test_inclinacao_muda_devagar_de_uma_lanterna_para_a_outra():
    v = [gl.inclinacao(x, 786.0, 2.1) for x in range(170, 1150)]
    assert max(abs(b - a) for a, b in zip(v, v[1:], strict=False)) < 0.06
    poste = sp.LANTERNAS["poste-meio"]["chama"][0] - gpu.REC[0]
    assert gl.inclinacao(poste - 60, 786, 2.1) < -0.5 and gl.inclinacao(poste + 60, 786, 2.1) > 0.5
    assert gl.inclinacao(786.0 + 45, 786.0, 0.0) == pytest.approx(1.0)  # de dia, o sol


def test_sombra_foge_do_braseiro_aceso():
    """(2026-12-10) sentada à direita do fogo, a sombra dela ia para o fogo (só os postes contavam)."""
    fogo = sp.BRASEIRO_CHAMA[0] - gpu.REC[0]
    ela = sp.LANTERNAS["poste-meio"]["chama"][0] - gpu.REC[0] - 200  # entre o fogo e o poste do meio
    assert gl.inclinacao(ela, 786.0, 2.1) < 0  # sem o fogo: longe do poste
    assert gl.inclinacao(ela, 786.0, 2.1, fogo=fogo) > 0.5  # com ele aceso: longe do fogo
    longe = fogo - 600
    sem = gl.inclinacao(longe, 786.0, 2.1)
    assert gl.inclinacao(longe, 786.0, 2.1, fogo=fogo) == pytest.approx(sem, abs=0.01)  # longe, nada muda


def test_sombra_dos_objetos_cai_como_a_dela():
    """A sombra das lanternas nos objetos parados segue a mesma regra da dela no meio de cada um (o vaso da
    esquerda fica à direita do poste dele: a sombra vai para a direita)."""
    for (x0, _y0, x1, _y1), _pe, _faixa, incl in gpu.OBJETOS:
        assert incl == pytest.approx(gl.inclinacao((x0 + x1) / 2 - gpu.REC[0], 0.0, 10.0), abs=0.01)
    assert "obj_i[j].w, k_lamp" in sh.QUARTO


def test_contato_la_em_cima_nao_pinta_o_que_tampa_ela():
    """No andar de cima os pés ficam atrás do guarda-corpo: o contato não pinta o guarda-corpo (a regra da
    cena: ela só aparece onde a profundidade é < 0,79 ou é piso)."""
    assert "if (d >= 0.79 && !piso) continue;" in sh.LUZ


def _sombra(t, tag: str, pos: int = 0):
    a = t.palco.ator
    player, a.player = a.player, SimpleNamespace(indice=a.folha.tags[tag].sequencia()[pos])
    try:
        return t.luz.atores(horas.misturar(horas.Alvo()))[0]
    finally:
        a.player = player


def test_no_pe_da_escada_com_os_pes_no_piso_a_sombra_fica_no_chao(monkeypatch):
    """(2026-12-10) Virando para subir, ``na_escada`` já liga com os pés no piso: a sombra deitada no chão
    fica (antes ia para o modo solto, só com a de contato); com a sola no alto, solta."""
    t = _tela()
    _ate(t, 0.0, 0.3)
    a = t.palco.ator
    piso = sp.PISO_BAIXO - gpu.REC[1]
    assert _sombra(t, "idle")[0][1] == piso
    monkeypatch.setattr(type(a), "na_escada", property(lambda self: True))
    ela = _sombra(t, "idle")
    assert len(ela) == 2 and ela[0][1] == piso  # a deitada no piso, sem o modo solto
    monkeypatch.setattr(t.luz, "_pe_no_chao", lambda *_: False)
    assert _sombra(t, "idle") != ela  # no ar: não é mais a do piso


def test_sombra_dela_por_quadro():
    t = _tela()
    _ate(t, 0.0, 0.3)
    piso = sp.PISO_BAIXO - gpu.REC[1]
    casa = sp.PONTOS["casa"][0] - gpu.REC[0]
    (x, y, meia, _), (alta, alto, pes, _) = _sombra(t, "idle")
    assert abs(x - casa) < 12 and abs(y - piso) <= 1 and 55 < meia < 80 and alto == 0
    assert 2 <= y - alta <= 8 and abs(pes - casa) < 15
    (_, y, _, _), (_, alto, _, _) = _sombra(t, "andar")
    assert y == piso and alto == 0  # (g7) andando, a sola fica no chão do idle: a sombra também, colada
    ys, altos = [], []
    for i in range(19):
        (_, y, _, _), (_, alto, _, _) = _sombra(t, "pulinho", i)
        ys.append(y)
        altos.append(alto)
    assert max(altos) == 14 and max(abs(y - piso) for y in ys) <= 4  # no pulo o chão fica


def test_sombra_do_assento_quando_ela_senta_e_dos_pets():
    t = _tela()
    a = t.palco.ator
    if a.assento is None or not a.assento.pedir(True):
        pytest.skip("sem o assento padrão")
    a._x, a._piso = a.geo.pontos["teclado"]
    mono = _ate(t, 0.0, 5.0)
    assert a.assento.pronto
    (_, _, _, _), (_, alto, _, _) = _sombra(t, "pcsentada:sentada")
    assert alto == 13  # ela está no alto: quem toca o chão é o assento
    lista = t.luz.atores(horas.misturar(horas.Alvo()))
    assert len(lista) == 3  # ela, o assento e a gata (os pets dos jogos não estão)
    (_, y, _, _), (_, alto, _, _) = lista[1]
    assert alto == 0 and abs(y - (sp.PISO_BAIXO - gpu.REC[1])) <= 12
    assert lista[2][1][1] <= 1 and mono
    a._x, a._piso = a.geo.pontos["varanda"]
    assert len(t.luz.atores(horas.misturar(horas.Alvo()))) == 2  # em cima o chão não aparece


def test_os_testes_nunca_abrem_a_placa():
    """Sem o motor injetado, na plataforma ``offscreen`` a luz se desliga sozinha."""
    if QGuiApplication.platformName() != "offscreen":
        pytest.skip("só na offscreen")
    t = ts.TelaSantuario()
    t.luz = gl.LuzGpu(t, gl.Config("gpu"))
    _ate(t, 0.0, 0.3)
    assert "offscreen" in t.luz.morta and not os.path.exists(vg.marca_path())


# ---------------------------------------------------------------- S5: a chuva


class _ClimaFalso:
    tem_lugar, falhou = True, False

    def __init__(self) -> None:
        self.v, self.inicios, self.fins, self.clarao = clima.SECO, 0, 0, False

    def agora(self):
        return self.v

    def tempo(self):
        return None

    def iniciar(self) -> None:
        self.inicios += 1

    def fechar(self) -> None:
        self.fins += 1


def test_chuva_do_clima_chega_ao_motor_devagar():
    t = _tela()
    t.luz.clima = c = _ClimaFalso()
    mono = _ate(t, 0.0, 3.0)
    assert c.inicios == 1 and t.falso.desenhos[-1][0]["chuva"] == 0.0
    c.v = clima.Chuva(True, 0.85)
    n = len(t.falso.desenhos)
    mono = _ate(t, mono, mono + 90.0)
    vem = [d[0]["chuva"] for d in t.falso.desenhos[n:]]
    assert vem[0] == 0.0 and vem[-1] == 0.85 and vem == sorted(vem)
    assert max(b - a for a, b in zip(vem, vem[1:], strict=False)) < 0.02
    t.luz.falhar("teste")
    assert c.fins == 1 and c.inicios == 1


def test_a_trovoada_chega_ao_motor_e_a_chave_desliga():
    for ligado in (True, False):
        t = _tela()
        t.luz.clima = c = _ClimaFalso()
        c.v, c.clarao = clima.Chuva(True, 0.95, True), ligado
        t.luz.clarao = horas.Clarao(random.Random(2))
        _ate(t, 0.0, 190.0)
        luzes = [d[0]["clarao"] for d in t.falso.desenhos]
        assert (max(luzes) > 0.5) is ligado
        assert max(abs(b - a) for a, b in zip(luzes, luzes[1:], strict=False)) < 0.15


def test_ligar_luz_cria_um_clima_so_para_a_tela_e_a_luz(tmp_path, monkeypatch):
    cfg = tmp_path / "config.toml"
    cfg.write_text("[hud]\nclima = { lat = 12.34, lon = -56.78 }\n", encoding="utf-8")
    t = _tela(gpu=False)
    t.ligar_luz(cfg)
    assert t.luz is None  # MAGI_HUD_LUZ=cpu nos testes: sem a luz, mas o clima do topo existe
    c = t.clima
    assert c._lugar == (12.34, -56.78) and c._thread is None  # a thread só nasce com a tela à vista
    monkeypatch.setenv("MAGI_HUD_LUZ", "gpu")
    t.ligar_luz(cfg)
    assert t.clima is c and t.luz.clima is c and not t.luz.clima_proprio  # um só, o da tela
    t.fechar_luz()
    assert c._parar.is_set()


def test_a_placa_caindo_nao_fecha_o_clima_do_topo():
    t = _tela()
    t.clima = t.luz.clima = c = _ClimaFalso()
    t.luz.clima_proprio = False
    _ate(t, 0.0, 3.0)
    t.luz.falhar("teste")
    assert c.fins == 0  # o topo continua lendo o tempo
    t.fechar_luz()
    assert c.fins == 1


# ---------------------------------------------------------------- temas de fundo

CORES = {"dia": (90, 160, 230), "tarde": (230, 120, 90), "noite": (20, 16, 60)}


@pytest.fixture
def fundos(tmp_path):
    """Temas de mentira, chapados: ``tres`` (três céus e mapa), ``um`` (só a noite), ``seco`` (sem chuva)."""
    from wired import santuario_pecas as pc

    def gravar(nome: str, ceus: dict, toml: str = "", mapa: bool = False):
        pasta = tmp_path / nome
        pasta.mkdir()
        conf = {}
        for peca, cor in {**ceus, **({pc.CEU_PROF: (0, 0, 0)} if mapa else {})}.items():
            img = QImage(*santuario.REF, QImage.Format.Format_RGB32)
            img.fill(QColor(*cor))
            if peca == pc.CEU_PROF:
                p = QPainter(img)
                p.fillRect(0, 800, 2560, 640, QColor(200, 200, 200))
                p.end()
            assert img.save(str(pasta / f"{peca}.png"))
            conf[peca] = {
                "resultado": "ok",
                "sha256": pc._sha256(pasta / f"{peca}.png"),
                "caixa": [0, 0, *santuario.REF],
            }
        (pasta / "tema.toml").write_text(f'nome = "{nome}"\n{toml}', encoding="utf-8")
        (pasta / "conferencia.json").write_text(json.dumps({"pecas": conf}), encoding="utf-8")

    tres = {"ceu": CORES["noite"], "ceu-dia": CORES["dia"], "ceu-tarde": CORES["tarde"]}
    gravar("tres", tres, "[fundo]\nsol = true\nlua = true\n", mapa=True)
    gravar("um", {"ceu": CORES["noite"]})
    gravar("seco", tres, "[fundo]\nchuva = false\nnuvens = false\nnevoa = false\n")
    antes = santuario.montagem()
    yield lambda nome: pc.resolver(pc.ConfigPecas(fundo=nome), [tmp_path])
    santuario.definir_montagem(antes)
    santuario.definir_hora(santuario_luz.Hora())
    santuario.limpar_cache()


def test_tema_toml_diz_o_que_o_shader_poe_no_ceu(fundos, caplog):
    from wired import santuario_pecas as pc

    assert fundos("tres").fundo == pc.Fundo(sol=True, lua=True) and fundos("tres").ceu_prof is not None
    assert fundos("um").fundo == pc.Fundo(True, True, True, False, False) and fundos("um").ceu_prof is None
    assert fundos("seco").fundo == pc.Fundo(False, False, False)
    assert pc.PADRAO.fundo is None and not any(pc.PADRAO.da_camada("fundo"))
    assert pc.ler_fundo({"chuva": "sim", "xis": True, "lua": True}) == pc.Fundo(lua=True)
    assert "xis" in caplog.text and "chuva" in caplog.text
    assert pc.ler_fundo(None) == pc.ler_fundo("x") == pc.Fundo()


def test_refazer_a_arte_nao_tira_as_chaves_do_fundo(tmp_path):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
    import santuario_pecas_tema as t1
    from wired import santuario_pecas as pc

    pasta = tmp_path / "x"
    t1.gravar(pasta, "x", {}, {}, pc.BASE, "", "")
    assert "[fundo]" not in (pasta / "tema.toml").read_text(encoding="utf-8")
    with (pasta / "tema.toml").open("a", encoding="utf-8") as f:
        f.write("[fundo]\nchuva = false\nlua = true\n")
    t1.gravar(pasta, "x", {}, {}, pc.BASE, "", "outra")
    assert pc.carregar_tema("x", [tmp_path]).fundo == pc.Fundo(chuva=False, lua=True)
    assert pc.carregar_tema("x", [tmp_path]).descricao == "outra"


def test_profundidade_do_fundo_do_mapa_ou_por_faixa():
    img = QImage(*santuario.REF, QImage.Format.Format_RGB32)
    img.fill(QColor(1, 2, 3))
    a = gpu._rgba(gpu.ceu_de_tema(img, None))
    assert (a[..., :3] == (1, 2, 3)).all()
    faixa = a[:, 0, 3].astype(int)
    assert (a[..., 3] == a[:, :1, 3]).all() and not faixa[: gpu.HORIZONTE - gpu.TEX[1] + 1].any()
    assert 0 <= np.diff(faixa).min() and np.diff(faixa).max() <= 1 and 80 < faixa.max() < 95
    assert faixa.max() / 255 * 0.28 * gpu.CAM[0] < 3.5  # o que entorta com a câmera no extremo, em px
    mapa = QImage(*santuario.REF, QImage.Format.Format_RGB32)
    mapa.fill(QColor(120, 120, 120))
    assert (gpu._rgba(gpu.ceu_de_tema(img, mapa))[..., 3] == 120).all()


def test_receita_com_tema():
    from wired import santuario_pecas as pc

    dia, noite = horas.alvo(_hora(12)), horas.alvo(_hora(22))
    chove = horas.cheio(0.85, True)
    r = horas.do_tema(horas.misturar(noite, chove), pc.Fundo(), noite.pesos, chove)
    assert r["nuvens"] == horas.misturar(noite, chove)["nuvens"] > 0 and r["chuva"] == 0.85
    assert r["raios"] == 0 and r["fecha"] == 1 and r["escuro"] > 0.9 and r["nevoa_ceu"] == 1
    r = horas.do_tema(horas.misturar(noite), pc.Fundo(lua=True), noite.pesos, horas.SEM_CHUVA)
    assert (r["tem_sol"], r["tem_lua"]) == (0, 1) and r["raios"] == horas.RECEITAS["noite"]["raios"]
    r = horas.do_tema(horas.misturar(dia), pc.Fundo(nuvens=False, sol=True), dia.pesos, horas.SEM_CHUVA)
    assert (r["tem_sol"], r["tem_lua"], r["nuvens"], r["pesos"]) == (1, 0, 0, (1, 0, 0))
    assert "pesos" not in horas.misturar(dia)  # sem tema, a receita de sempre


def test_tema_de_fundo_entra_com_os_tres_ceus_e_a_hora(fundos):
    t = _tela()
    t.luz.sincrona = True
    t.definir_montagem(fundos("tres"))
    mono = _ate(t, 0.0, 1.5)
    assert t.luz.k == 1.0 and len(t.falso.ceus) == 1 and set(t.falso.ceus[0]) == set(gpu.CEUS_TEMA)
    for n, img in t.falso.ceus[0].items():
        a = gpu._rgba(img)
        assert tuple(a[0, 0, :3]) == CORES[n] and a[0, 0, 3] == 0 and a[-1, 0, 3] == 200
    assert t.falso.desenhos[-1][0]["pesos"] == (0, 0, 1) and t.falso.desenhos[-1][0]["tem_lua"] == 1
    t.luz.hora = lambda: _hora(12)
    n = len(t.falso.desenhos)
    _ate(t, mono, mono + 3.0)
    dias = [d[0]["pesos"][0] for d in t.falso.desenhos[n:]]
    assert dias[-1] == 1 and max(b - a for a, b in zip([0, *dias], dias, strict=False)) < 0.12  # sem salto
    assert len(t.falso.ceus) == 1  # a hora não sobe textura


def test_um_ceu_so_e_noite_o_dia_todo_e_o_fundo_sem_chuva_fica_seco(fundos):
    t = _tela()
    t.luz.sincrona, t.luz.hora = True, lambda: _hora(12)
    t.luz.tempo = horas.cheio(1.0, True)
    t.definir_montagem(fundos("um"))
    _ate(t, 0.0, 1.0)
    r = t.falso.desenhos[-1][0]
    assert set(t.falso.ceus[0]) == {"noite"} and r["pesos"] == (0, 0, 1) and r["chuva"] == 1.0
    t.fechar_luz()  # a marca da primeira sessão não segura a segunda
    t = _tela()
    t.luz.sincrona, t.luz.tempo = True, horas.cheio(1.0, True)
    t.definir_montagem(fundos("seco"))
    _ate(t, 0.0, 1.0)
    r = t.falso.desenhos[-1][0]
    assert r["chuva"] == r["molhado"] == r["nuvens"] == r["fecha"] == r["clarao"] == r["nevoa_ceu"] == 0


def test_ceu_que_nao_abre_fica_o_de_sempre(fundos):
    t = _tela()
    t.luz.sincrona = True
    m = fundos("tres")
    m.ceus[0].caminho.write_bytes(b"nada")
    t.definir_montagem(m)
    _ate(t, 0.0, 1.0)
    assert t.falso.ceus == [None] and t.luz.k == 1.0 and "pesos" not in t.falso.desenhos[-1][0]


def test_trocar_de_tema_a_luz_sai_a_magia_corre_e_ela_volta_com_o_ceu_novo(fundos, tmp_path):
    from wired import santuario_pecas as pc

    t = _tela()
    t.luz.sincrona = True
    img = _pintar(t)
    mono = _ate(t, 0.0, 1.5, img)
    assert t.luz.k == 1.0 and not t.falso.ceus

    def trocar(nome: str, mono: float) -> float:
        """Uma troca inteira, do clique até a luz cheia de novo."""
        t.trocar_tema(pc.ConfigPecas(fundo=nome), QHD, [tmp_path], sincrona=True)
        n, ks, passos, lidas = len(t.falso.ceus), [t.luz.k], [], len(t.falso.lidas)
        fim, voltou = mono + 12.0, False
        while mono < fim and not (t.troca is None and t.luz.k >= 1):
            rects, prazo = t.scene_tick(mono, QHD)
            for r in rects:
                _pintar(t, r, img, mono)
            if t.troca is not None:
                passos.append((t.troca.passo, t.luz.k))
                assert len(t.falso.ceus) == n  # com a magia na tela a placa não troca nada
            elif not voltou and t.luz.k > 0:  # o primeiro quadro da volta: lido na hora, já com o céu novo
                voltou = True
                assert len(t.falso.ceus) == n + 1
                assert t.falso.lidas[lidas] == "direta" and len(t.falso.lidas) == lidas + 1
            if t.troca is not None:
                lidas = len(t.falso.lidas)
            ks.append(t.luz.k)
            mono = max(mono + 0.004, min(prazo, mono + 0.1))
        assert voltou and t.luz.k == 1 and t.troca is None
        assert all(k == 0 for p, k in passos if p >= 0)  # a magia inteira à vista
        assert max(p for p, _ in passos) > 20
        assert max(abs(b - a) for a, b in zip(ks, ks[1:], strict=False)) < 0.25  # nada seco
        return mono

    mono = trocar("tres", mono)
    assert set(t.falso.ceus[-1]) == set(gpu.CEUS_TEMA) and "pesos" in t.falso.desenhos[-1][0]
    mono = trocar("um", mono)
    assert set(t.falso.ceus[-1]) == {"noite"}
    trocar(pc.BASE, mono)
    assert t.falso.ceus[-1] is None and "pesos" not in t.falso.desenhos[-1][0]


def test_degrau_da_hora_com_tema_nao_desliga_a_luz(fundos):
    t = _tela()
    t.luz.sincrona = True
    t.definir_montagem(fundos("tres"))
    img = _pintar(t)
    mono = _ate(t, 0.0, 1.5, img)
    agora = santuario.hora()
    t._agora_luz = _hora(12 if agora != _hora(12) else 22)  # um salto: sem a luz seria a magia
    t._minuto = None
    t.set_time = lambda now: None
    fim = time.monotonic() + 20
    vistas = 0
    while santuario.hora() != t._agora_luz and time.monotonic() < fim:
        mono = _ate(t, mono, mono + 0.1)
        vistas += t.troca is not None and t.troca.suave
        assert t.luz.k == 1.0
        time.sleep(0.005)
    assert vistas and santuario.hora() == t._agora_luz and len(t.falso.ceus) == 1


def test_troca_com_o_hud_escondido_nao_deixa_o_quadro_velho(fundos, tmp_path):
    from wired import santuario_pecas as pc

    t = _tela()
    t.luz.sincrona = True
    _pintar(t)
    mono = _ate(t, 0.0, 1.5)
    t.a_vista = False
    t.trocar_tema(pc.ConfigPecas(fundo="tres"), QHD, [tmp_path], sincrona=True)
    mono = _ate(t, mono, mono + 6.0)
    assert t.troca is None and t.luz.k == 0
    t.a_vista = True
    t.falso.lidas.clear()
    t.scene_tick(mono, QHD)
    assert len(t.falso.ceus) == 1 and t.falso.lidas == ["direta"]


def test_os_ceus_abrem_fora_da_linha_do_desenho(fundos, monkeypatch):
    t = _tela()
    t.definir_montagem(fundos("tres"))
    solta = threading.Event()
    abrir = gl._Carga._abrir
    monkeypatch.setattr(gl._Carga, "_abrir", lambda self: (solta.wait(20), abrir(self)))
    mono = _ate(t, 0.0, 1.0)
    assert t.luz.k == 0 and not t.falso.desenhos and not t.luz.morta  # a pintura de sempre, sem travar
    solta.set()
    assert t.luz._carga.pronta.wait(20)
    _ate(t, mono, mono + 1.0)
    assert t.luz.k == 1.0 and len(t.falso.ceus) == 1


# ---------------------------------------------------------------- §10: a profundidade


def test_profundidade_e_camera_nascem_desligadas(tmp_path):
    cfg = tmp_path / "c.toml"
    cfg.write_text('[hud]\nluz = "gpu"\n', encoding="utf-8")
    assert gl.ler_config(cfg).profundidade is False and camera.ler_fator(cfg) == 0.0
    cfg.write_text("[hud]\nluz_profundidade = true\ncamera = 0.5\n", encoding="utf-8")
    assert gl.ler_config(cfg).profundidade is True and camera.ler_fator(cfg) == 0.5
    cfg.write_text('[hud]\nluz_profundidade = "sim"\ncamera = 3\n', encoding="utf-8")
    assert gl.ler_config(cfg).profundidade is False and camera.ler_fator(cfg) == 0.0
    cfg.write_text("[hud]\ncamera = true\n", encoding="utf-8")
    assert camera.ler_fator(cfg) == 1.0
    assert camera.ler_fator(tmp_path / "nao-existe.toml") == camera.FATOR_PADRAO == 0.0


def test_camera_parada_por_padrao_e_a_chave_religa():
    t = _tela(gpu=False)
    assert t.camera_k == 0.0
    t.ponteiro(QRect(2500, 1400, 1, 1).topLeft(), QHD, 1.0)
    mono = _ate(t, 1.0, 4.0)
    assert santuario.deslocamento() == (0, 0) == t.camera.desl and (t.camera.ax, t.camera.ay) == (0, 0)
    t.camera_k = 1.0  # o código do paralaxe ficou
    t.ponteiro(QRect(2500, 1400, 1, 1).topLeft(), QHD, mono)
    _ate(t, mono, mono + 4.0)
    assert santuario.deslocamento() != (0, 0)


def test_receitas_da_profundidade_nas_horas_e_na_chuva():
    for n, r in horas.RECEITAS.items():
        assert set(gpu.Q_QUARTO + gpu.Q_FUNDO) <= set(r), n
    dia, noite = horas.RECEITAS["dia"], horas.RECEITAS["noite"]
    assert dia["q_jan"] > noite["q_jan"] > horas.RECEITAS["chuva_noite"]["q_jan"]  # de dia a janela pesa mais
    assert dia["q_lamp"] == 0 and noite["q_lamp"] == 1
    r = horas.misturar(horas.Alvo((0.5, 0.0, 0.5)))
    assert r["q_jan"] == pytest.approx((dia["q_jan"] + noite["q_jan"]) / 2)
    c = horas.misturar(horas.Alvo((1.0, 0.0, 0.0)), horas.cheio(0.85))
    assert c["q_nevoa"] > dia["q_nevoa"] and c["q_somb"] < dia["q_somb"] and c["q_jan"] < dia["q_jan"]


def test_mapa_do_quarto_assado():
    m = _mapa("mapa-quarto.png")

    def y(v: int) -> int:
        return v - gpu.TEX[1]

    assert set(np.unique(m[..., 2])) == {0, 85, 170, 255}  # os quatro planos da cidade de hoje
    assert m[: y(600), :, 2].max() == 0  # acima dos prédios é só céu
    assert m[y(925) : y(1005), :, 0].max() > 200 and m[: y(900), :, 0].max() == 0  # a janela, só no piso
    assert m[y(900) : y(1030), :, 1].max() > 100 and m[: y(800), :, 1].max() == 0  # a sombra parada


def test_fundo_em_planos_no_tema_toml(caplog, tmp_path):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
    import santuario_pecas_tema as t1
    from wired import santuario_pecas as pc

    f = pc.ler_fundo({"longe": {"profundidade": 0.05, "foco": 3}, "perto": {"nevoa": 2.0}, "sol": True}, "x")
    assert f.longe == pc.Plano(0.05, 0.42, 3.0) and f.perto == pc.Fundo().perto and f.sol
    assert "nevoa = 2.0" in caplog.text
    pl = horas.planos_do_tema(f)
    assert pl[1][0] == pytest.approx(0.05 / 0.28 / 2) and pl[2][0] > 1  # um tema não tem o plano do meio
    assert pl[1][0] < pl[3][0] < 1 and pl[3][1:3] == (0.10, 0.6)
    pasta = tmp_path / "x"  # refazer a arte não tira os planos
    t1.gravar(pasta, "x", {}, {}, pc.BASE, "", "")
    with (pasta / "tema.toml").open("a", encoding="utf-8") as fh:
        fh.write("[fundo]\nlua = true\n[fundo.longe]\nprofundidade = 0.05\nnevoa = 0.6\nfoco = 2.2\n")
    t1.gravar(pasta, "x", {}, {}, pc.BASE, "", "outra")
    assert pc.carregar_tema("x", [tmp_path]).fundo == pc.Fundo(lua=True, longe=pc.Plano(0.05, 0.6, 2.2))


@pytest.fixture
def planos(tmp_path):
    """Um tema de mentira com o céu da noite, o longe (de y 700 para baixo) e o perto (de y 1000), este também
    de dia."""
    from wired import santuario_pecas as pc

    pasta = tmp_path / "planos"
    pasta.mkdir()
    conf = {}
    for peca, cor, y0 in (
        ("ceu", (10, 10, 40), 0),
        ("ceu-longe", (60, 60, 120), 700),
        ("ceu-perto", (20, 20, 30), 1000),
        ("ceu-perto-dia", (200, 220, 240), 1000),
    ):
        img = QImage(*santuario.REF, QImage.Format.Format_ARGB32)
        img.fill(0)
        p = QPainter(img)
        p.fillRect(0, y0, santuario.REF[0], santuario.REF[1] - y0, QColor(*cor))
        p.end()
        assert img.save(str(pasta / f"{peca}.png"))
        conf[peca] = {
            "resultado": "ok",
            "sha256": pc._sha256(pasta / f"{peca}.png"),
            "caixa": [0, 0, *santuario.REF],
        }
    (pasta / "tema.toml").write_text('nome = "planos"\n[fundo.longe]\nprofundidade = 0.1\n', encoding="utf-8")
    (pasta / "conferencia.json").write_text(json.dumps({"pecas": conf}), encoding="utf-8")
    antes = santuario.montagem()
    yield pc.resolver(pc.ConfigPecas(fundo="planos"), [tmp_path])
    santuario.definir_montagem(antes)
    santuario.definir_hora(santuario_luz.Hora())
    santuario.limpar_cache()


def test_fundo_em_planos_monta_na_cpu_e_na_luz(planos):
    m = planos
    assert len(m.planos) == 6 and m.plano("longe", 0) is m.planos[0]  # sem o longe do dia: o da noite
    assert m.plano("perto", 0).peca == "ceu-perto-dia" and m.plano("perto", 2).peca == "ceu-perto"
    noite = santuario._compor("ceu", m, santuario_luz.Hora())
    assert [noite.pixelColor(10, y).getRgb()[:3] for y in (100, 800, 1200)] == [
        (10, 10, 40),
        (60, 60, 120),
        (20, 20, 30),
    ]
    dia = santuario._compor("ceu", m, santuario_luz.hora_em(datetime(2026, 12, 3, 12, 0)))
    assert dia.pixelColor(10, 1200).getRgb()[:3] == (200, 220, 240) and dia.pixelColor(10, 800).getRgb()[
        :3
    ] == (60, 60, 120)
    c = gl._Carga((m.ceu, m.ceus, m.ceu_prof, m.planos, m.fundo), sincrona=True)
    a = gpu._rgba(c.imgs["noite"])  # um céu só: a luz usa a noite; o alfa é qual plano está ali
    assert list(c.imgs) == ["noite"]
    assert [int(a[y - gpu.TEX[1], 10, 3]) for y in (300, 800, 1040)] == [0, round(0.1 / 0.28 * 255), 255]
    assert tuple(a[800 - gpu.TEX[1], 10, :3]) == (60, 60, 120)


def test_fora_do_piso_de_baixo_so_com_a_profundidade():
    t = _tela(profundidade=True)
    _ate(t, 0.0, 0.3)
    a = t.palco.ator
    a._x, a._piso = a.geo.pontos["varanda"]
    lista = t.luz.atores(horas.misturar(horas.Alvo()))
    (x, y, _, _), (_, alto, _, _), modo = lista[0]
    assert modo[0] == 1.0 and math.hypot(modo[1], modo[2]) == pytest.approx(9.0, abs=0.2)
    assert alto == 0 and y < sp.PISO_BAIXO - gpu.REC[1] - 300  # o pé dela lá em cima, não o piso de baixo
    assert all(len(u) == 2 for u in lista[1:])  # a gata segue no piso de baixo, como sempre
    t.luz.cfg = gl.Config("gpu")
    assert len(t.luz.atores(horas.misturar(horas.Alvo()))) == len(lista) - 1  # sem a profundidade, só o piso


def test_sombra_na_parede_foge_da_luz():
    r = horas.misturar(horas.Alvo())  # a noite, lanternas acesas
    x, y = gpu.LAMPADAS[4]  # o poste da direita
    assert gl.sombra_na_parede(x + 60, y + 60, r)[1] > 0
    assert gl.sombra_na_parede(x - 60, y + 60, r)[1] < 0


def test_a_luz_pede_o_motor_com_a_profundidade_so_quando_ligada():
    for liga in (False, True):
        t = _tela(profundidade=liga)
        pedidos, criar = [], t.luz._criar
        t.luz._criar = lambda *a, _c=criar, _p=pedidos, **k: (_p.append(k), _c(*a, **k))[1]
        _ate(t, 0.0, 0.5)
        assert pedidos == [{"profundidade": True, "vento": True} if liga else {"vento": True}]
        assert t.falso.desenhos[-1][0]["q_jan"] > 0
        t.fechar_luz()


def test_os_passes_da_profundidade_no_glsl():
    from wired import santuario_gpu_shaders as glsl

    assert set(gpu.PASSES_PROFUNDIDADE) <= set(glsl.PASSES)
    assert "prof3d > 0.5 ? fundo_em(p)" in glsl.CENA and "uniform vec4 modo[6]" in glsl.LUZ
    for u in gpu.Q_QUARTO:
        assert u in glsl.QUARTO
    for u in gpu.Q_FUNDO:
        assert u in glsl.FUNDO


def test_tema_neon_nevoa_escura_e_so_no_que_nao_brilha():
    """(2026-12-10) ``[fundo] neon`` (o Night City): a névoa é um véu escuro na cor da cidade (na chuva, quase
    preto), a bruma quase some e os planos são lidos pixel a pixel no ``nitido``. Sem ele, nada muda."""
    from wired import santuario_pecas as pcs

    noite = horas.alvo(santuario_luz.hora_em(datetime(2026, 12, 3, 22, 0)), "noite")
    r = horas.misturar(noite)
    sem = horas.do_tema(r, pcs.Fundo(nitido=True), (0.0, 0.0, 1.0), horas.SEM_CHUVA)
    assert "neon" not in sem and sem["ncor"] == r["ncor"] and sem["nit_cel"] == horas.NITIDO["cel"]
    fundo = pcs.Fundo(nitido=True, neon=True)
    seco = horas.do_tema(r, fundo, (0.0, 0.0, 1.0), horas.SEM_CHUVA)
    assert seco["neon"] == 1.0 and seco["ncor"] == horas.NEON["ncor"] and seco["nit_cel"] == (1.0, 1.0)
    assert max(seco["ncor"]) < 0.5 * max(r["ncor"])   # bem mais escura que o lilás do quarto
    assert seco["q_bruma"] == pytest.approx(r["q_bruma"] * horas.NEON["bruma"])
    chuva = horas.do_tema(horas.misturar(noite, horas.cheio(0.9)), fundo, (0.0, 0.0, 1.0), horas.cheio(0.9))
    assert chuva["ncor"] == pytest.approx(horas.NEON["ncor_chuva"])
    assert pcs.ler_fundo({"neon": True, "nitido": True}).neon


def test_neon_chega_aos_passes_e_os_shaders_conhecem():
    """O ``neon`` vai nos passes que pintam o céu (a cena, o fundo, a luz e o brilho)."""
    from wired import santuario_gpu_shaders as sh

    assert "uniform float neon;" in sh.COMUM and "float propria(vec3 c)" in sh.COMUM
    for passe in (sh.CENA, sh.FUNDO, sh.LUZ, sh.BRILHO):
        assert "neon" in passe.split("void main")[-1] or "neon > 0.5" in passe


def test_vidro_molhado_so_no_tema_que_pede_e_no_passe_do_fim():
    """(2026-12-10) ``[fundo] vidro_molhado`` (o Night City): a receita leva ``vmolhado`` e o passe do fim
    pinta as gotas no vidro, só do lado de fora e só com chuva; sem a chave, nada."""
    from wired import santuario_gpu_shaders as sh
    from wired import santuario_pecas as pcs

    noite = horas.alvo(santuario_luz.hora_em(datetime(2026, 12, 3, 22, 0)), "noite")
    r = horas.misturar(noite, horas.cheio(0.9))
    assert "vmolhado" not in horas.do_tema(r, pcs.Fundo(), (0.0, 0.0, 1.0), horas.cheio(0.9))
    com = horas.do_tema(r, pcs.Fundo(vidro_molhado=True), (0.0, 0.0, 1.0), horas.cheio(0.9))
    assert com["vmolhado"] == 1.0
    assert pcs.ler_fundo({"vidro_molhado": True}).vidro_molhado
    corpo = sh.FIM.split("void main")[-1]
    assert "uniform float vmolhado;" in sh.FIM
    assert "vmolhado > 0.0 && chuva > 0.0 && s.a < 0.2" in corpo


def test_com_a_gpu_no_quarto_o_que_muda_fora_dela_ainda_repinta():
    """(2026-12-10) Com a GPU cobrindo o quarto, os sujos do palco viram o quadro dela; os de fora (o musgo
    das molduras, as flores do canto) continuam pedindo a repintura deles."""

    class Rajada:
        def forca(self, _t):
            return 2.0

    t = _tela()
    _ate(t, 0.0, 1.5)
    assert t.luz.cobre(gl.RECT)
    t.vento_musgo.vento = Rajada()
    rects, _ = t.scene_tick(1.5, QHD)
    s = t.scale(QHD)
    musgo = [ts.dev_rect(r, s) for r in t.vento_musgo.rects()]
    assert musgo
    for m in musgo:
        assert any(r.contains(m.adjusted(1, 1, -1, -1)) for r in rects), m


# ---------------------------------------------------------------- (2026-12-30) o trabalho que se repetia


class _RetContado:
    """Um retângulo sujo que conta quantas vezes a luz olhou para ele."""

    olhadas = 0

    def x(self):
        type(self).olhadas += 1
        return 900.0

    y = width = height = x


def test_com_a_luz_desligada_no_gato_os_sujos_nao_sao_somados():
    """Ninguém consome a lista com a luz desligada: tudo já está anotado, e somar de novo a cada passo do
    palco era 7% do HUD."""
    t = _tela()
    _ate(t, 100.0, 101.5)
    t.luz.alternar()
    mono = _ate(t, 101.5, 103.0)
    assert t.luz.motor is None and t.luz._sujos == [gl.TUDO]
    _RetContado.olhadas = 0
    t.luz.tick(mono, QHD, [_RetContado()] * 5)
    assert _RetContado.olhadas == 0 and t.luz._sujos == [gl.TUDO]


def test_a_luz_religada_no_gato_repinta_as_camadas_inteiras():
    """As camadas nascem vazias: quem está parado (a gata, o braseiro) também tem de entrar nelas."""
    t = _tela()
    _ate(t, 100.0, 101.5)
    t.luz.alternar()
    mono = _ate(t, 101.5, 103.0)
    t.falso.envios.clear()
    t.luz.alternar()
    _ate(t, mono, mono + 0.5)
    assert ("ela", gl.TUDO) in t.falso.envios


def test_com_algo_vivo_no_sujo_a_camada_inteira_nao_e_varrida(monkeypatch):
    t = _tela()
    _ate(t, 100.0, 101.0)
    vistas, ha = [], t.luz._ha
    monkeypatch.setattr(t.luz, "_ha", lambda n, r: vistas.append((n, QRect(r))) or ha(n, r))
    achou = 0
    for i in range(30):
        vistas.clear()
        t.luz._sujar([t.palco.ator.rects()[0]])
        t.luz._sujar([r for e in t.palco.elementos for r in e.rects()])
        t.luz._pintar_camadas(101.0 + i / 10)
        tem = any(ha("vivo", r) for n, r in vistas if n == "vivo" and r != gl.TUDO)
        achou += tem
        assert not tem or ("vivo", gl.TUDO) not in vistas
        assert t.luz._tem_vivo == ha("vivo", gl.TUDO)
        t.scene_tick(101.0 + i / 10, QHD)
    assert achou
