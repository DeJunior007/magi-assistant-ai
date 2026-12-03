"""A luz do santuário na GPU (SDD ``santuario-luz``, T1 a T5b), sem placa: mapas, horas, vigia, escada,
disjuntor, a tela com um motor de mentira e a sombra por quadro. O OpenGL de verdade é conferido à mão
(``hud/tools/santuario_gpu_check.py``).
"""

from __future__ import annotations

import os
import random
from datetime import datetime
from types import SimpleNamespace

import numpy as np
import pytest
from PySide6.QtCore import QRect, QSize
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter
from wired import condessa_ator as ca
from wired import geometria, pet_vivo, santuario, santuario_luz
from wired import santuario_clima as clima
from wired import santuario_gpu as gpu
from wired import santuario_gpu_horas as horas
from wired import santuario_gpu_luz as gl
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


def test_escada_desce_com_duas_ruins_e_sobe_com_histerese():
    e, t = vg.Escada(), 0.0
    assert not e.medir(RUIM, t) and e.i == 0  # uma só não basta
    assert not e.medir(BOA, t + 5) and not e.medir(RUIM, t + 10)
    assert e.medir(RUIM, t + 15) and e.degrau.fps == 10
    t = 20
    while e.i == 1 and t < 200:
        e.medir(BOA, t)
        t += 5
    assert e.i == 0 and 80 <= t - 5 <= 85  # 60 s bons
    for d in (0, 5):  # não se sustentou: da próxima vez espera o dobro
        e.medir(RUIM, t + d)
    assert e.i == 1
    t += 10
    t0 = t
    while e.i == 1 and t < 1000:
        e.medir(BOA, t)
        t += 5
    assert t - 5 - t0 == 120


def test_escada_vai_ate_a_cpu_em_rampa_e_nao_volta():
    e, t = vg.Escada(), 0.0
    vistos = [e.degrau]
    for _ in range(8):
        t += 5
        if e.medir(RUIM, t):
            vistos.append(e.degrau)
            f0, f1 = e.forcas(t), e.forcas(t + vg.RAMPA_S)
            assert f0 == pytest.approx(tuple(vistos[-2][1:])) and f1 == pytest.approx(tuple(vistos[-1][1:]))
            assert e.forcas(t + vg.RAMPA_S / 2) == pytest.approx(
                [(a + b) / 2 for a, b in zip(f0, f1, strict=True)]
            )
    assert vistos == list(vg.DEGRAUS) and e.cpu
    assert not e.medir(BOA, t + 1e4) and e.cpu


def test_escada_fixa_e_tetos():
    e = vg.Escada(fixa=True)
    assert not any(e.medir(RUIM, i * 5.0) for i in range(9)) and e.i == 0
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
        self.desenhos, self.envios, self.lidas = [], [], []

    def _talvez(self, nome: str) -> None:
        if self.erro == nome:
            raise gpu.Falhou(f"{nome} falhou")

    def enviar(self, camada, img, r):
        self._talvez("enviar")
        self.envios.append((camada, QRect(r)))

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
            t, gl.Config("gpu", **kw), motor=lambda *_: motor, vigia=vg.Vigia(lambda: (0.0, 80.0))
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
        x.palco.ator.player.tocar("idle", 0.0, loop=True)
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


def test_ritmo_de_15_quadros_e_so_com_a_tela_a_vista():
    t = _tela()
    mono = _ate(t, 0.0, 2.0)
    n = len(t.falso.desenhos)
    mono = _ate(t, mono, mono + 4.0)
    assert 57 <= len(t.falso.desenhos) - n <= 62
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
    def quebra(*_):
        raise OSError("sem driver")

    t = _tela()
    t.luz._criar = quebra
    _ate(t, 0.0, 1.0)
    assert "sem driver" in t.luz.morta and t.luz.k == 0
    _pintar(t)


def test_placa_ocupada_nao_trava_e_depois_de_um_tempo_desliga():
    t = _tela()
    mono = _ate(t, 0.0, 1.5)
    n, t.falso.pronta = len(t.falso.desenhos), False
    mono = _ate(t, mono, mono + 2.0)
    assert len(t.falso.desenhos) <= n + 1 and not t.luz.morta and t.luz.k == 1.0  # fica o último quadro
    _ate(t, mono, mono + 2.0)
    assert "não entrega" in t.luz.morta


def test_escada_da_tela_baixa_os_quadros():
    t = _tela()
    ns = [0.0]

    def ler():
        ns[0] += 0.2e9  # 4% em 5 s
        return ns[0], 80.0

    t.luz.vigia = vg.Vigia(ler)
    mono = _ate(t, 0.0, 10.4)
    assert t.luz.escada.i == 1
    n = len(t.falso.desenhos)
    mono = _ate(t, mono, mono + 3.0)
    assert 29 <= len(t.falso.desenhos) - n <= 32
    _ate(t, mono, 45.0)
    assert t.luz.escada.cpu and "teto" in t.luz.morta and t.luz.k == 0


def _luz_cara(t):
    """A placa sempre acima do teto (4% de GPU)."""
    ns = [0.0]

    def ler():
        ns[0] += 0.2e9
        return ns[0], 80.0

    t.luz.vigia = vg.Vigia(ler)


def test_com_jogo_o_padrao_mantem_os_quadros(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_HUD_LUZ", "gpu")
    assert gl.ler_config(tmp_path / "sem.toml").jogo == gl.Config().jogo == "igual"
    t = _tela()
    _luz_cara(t)
    t.luz.jogo_aberto = lambda: True
    mono = _ate(t, 0.0, 57.0)
    assert t.luz.escada.i == 0 and not t.luz.morta and t.luz.k == 1.0
    n = len(t.falso.desenhos)
    mono = _ate(t, mono, mono + 3.0)
    assert 44 <= len(t.falso.desenhos) - n <= 47
    t.luz.jogo_aberto = lambda: False  # o jogo fechou: os tetos voltam a valer, com a conta do zero
    mono = _ate(t, mono, mono + 4.8)
    assert t.luz.escada.i == 0
    _ate(t, mono, mono + 6.0)
    assert t.luz.escada.i == 1


def test_com_jogo_a_chave_baixa_liga_a_escada(tmp_path):
    cfg = tmp_path / "config.toml"
    cfg.write_text('[hud]\nluz_jogo = "baixa"\n', encoding="utf-8")
    assert gl.ler_config(cfg).jogo == "baixa"
    t = _tela(jogo="baixa")
    _luz_cara(t)
    t.luz.jogo_aberto = lambda: True
    _ate(t, 0.0, 10.4)
    assert t.luz.escada.i == 1


def test_com_jogo_e_quadros_mantidos_as_protecoes_valem():
    t = _tela()
    t.luz.jogo_aberto = lambda: True
    mono = _ate(t, 0.0, 1.5)
    assert vg.marca_path().exists()  # o disjuntor armou
    t.falso.pronta = False
    _ate(t, mono, mono + 4.0)
    assert "não entrega" in t.luz.morta and t.luz.k == 0
    t = _tela(erro="desenhar")
    vg.marca_path().unlink(missing_ok=True)
    t.luz.jogo_aberto = lambda: True
    _ate(t, 0.0, 1.0)
    assert "desenhar falhou" in t.luz.morta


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
    t.troca = object()
    assert not t.luz.pode(QHD)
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


def _sombra(t, tag: str, pos: int = 0):
    a = t.palco.ator
    player, a.player = a.player, SimpleNamespace(indice=a.folha.tags[tag].sequencia()[pos])
    try:
        return t.luz.atores(horas.misturar(horas.Alvo()))[0]
    finally:
        a.player = player


def test_sombra_dela_por_quadro():
    t = _tela()
    _ate(t, 0.0, 0.3)
    piso = sp.PISO_BAIXO - gpu.REC[1]
    casa = sp.PONTOS["casa"][0] - gpu.REC[0]
    (x, y, meia, _), (alta, alto, pes, _) = _sombra(t, "idle")
    assert abs(x - casa) < 12 and abs(y - piso) <= 1 and 55 < meia < 80 and alto == 0
    assert 2 <= y - alta <= 8 and abs(pes - casa) < 15
    (_, y, _, _), (_, alto, _, _) = _sombra(t, "andar")
    assert y == piso - 3 and alto == 0  # andando o desenho é 3 px mais alto: a sombra sobe junto, colada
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
    def __init__(self) -> None:
        self.v, self.inicios, self.fins, self.clarao = clima.SECO, 0, 0, False

    def agora(self):
        return self.v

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


def test_ligar_luz_cria_o_clima_so_na_gpu(tmp_path, monkeypatch):
    cfg = tmp_path / "config.toml"
    cfg.write_text("[hud]\nclima = { lat = 12.34, lon = -56.78 }\n", encoding="utf-8")
    t = _tela(gpu=False)
    t.ligar_luz(cfg)
    assert t.luz is None  # MAGI_HUD_LUZ=cpu nos testes: nem a luz, nem o clima
    monkeypatch.setenv("MAGI_HUD_LUZ", "gpu")
    t.ligar_luz(cfg)
    assert t.luz.clima._lugar == (12.34, -56.78)
    assert t.luz.clima._thread is None  # a thread só nasce com a placa ligada
    t.fechar_luz()
