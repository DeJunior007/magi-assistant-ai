"""O tema do santuário pelo jogo aberto (``santuario_jogo`` + ``TelaSantuario.pedir_jogo``): entra ao abrir,
tudo junto numa magia só; volta ao fechar; a escolha à mão vence; o jogo que fecha no meio; sem arte; a luz
na GPU (com a profundidade ligada, como no PC); a vez do cenário na fila do jogo.

Só ids inventados e o tema SINTÉTICO (``santuario_tema_sintetico``), num ``tmp_path``.
"""

from __future__ import annotations

import json
import logging
import shutil
import sys
from datetime import datetime
from pathlib import Path

import pytest
from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QImage, QPainter
from wired import acessorio_regra as regra
from wired import condessa_ator as ca
from wired import geometria, santuario
from wired import santuario_gpu_luz as gl
from wired import santuario_gpu_vigia as vg
from wired import santuario_jogo as sj
from wired import santuario_luz as luz
from wired import santuario_pecas as pc
from wired import tela_santuario as ts
from wired.acessorio_regra import Jogo

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_tema_sintetico as sint  # noqa: E402

QHD = QSize(2560, 1440)
pytestmark = pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")
_PASTAS_TEMAS = pc.pastas_temas  # a de verdade (o fixture a troca)
_PASTA_JOGOS = sj.pasta_jogos  # idem
TEMA, OUTRO = sint.NOME, "outro-sintetico"
JOGO_A = Jogo("steam", "990001", "Jogo Inventado A")
JOGO_B = Jogo("steam", "990002", "Jogo Inventado B")
JOGO_C = Jogo("steam", "990003", "Jogo Inventado C")  # sem tema
TRES = {"fundo": TEMA, "cenario": TEMA, "graficos": TEMA}


# ---------------------------------------------------------------- arrumação


@pytest.fixture(scope="module")
def temas(tmp_path_factory) -> Path:
    """O tema sintético e uma cópia com outro nome (para ele escolher à mão)."""
    r = tmp_path_factory.mktemp("temas")
    sint.instalar(r)
    shutil.copytree(r / TEMA, r / OUTRO)
    return r


@pytest.fixture(autouse=True)
def _limpo(temas, tmp_path, monkeypatch):
    monkeypatch.delenv(pc.ENV_TEMA, raising=False)  # o conftest fixa a base: aqui o jogo tem de valer
    monkeypatch.setenv(pc.ENV_DIR, str(tmp_path / "magi"))
    monkeypatch.setenv(pc.ENV_ESCOLHA, str(tmp_path / "escolha.json"))
    monkeypatch.setenv("MAGI_CONFIG", str(tmp_path / "nao-existe.toml"))
    monkeypatch.setenv("MAGI_HUD_LUZ_MARCA", str(tmp_path / "luz.marca"))  # nunca a marca de verdade
    monkeypatch.setattr(pc, "pastas_temas", lambda: [temas])
    monkeypatch.setattr(sj, "pasta_jogos", lambda: tmp_path / "jogos")  # um por teste: nada vaza
    santuario.definir_deslocamento(0, 0)
    yield
    santuario.definir_montagem(pc.PADRAO)
    santuario.definir_hora(luz.Hora())
    santuario.limpar_cache()
    from wired import condessa_pontos as cp

    cp._FRENTES.clear()


def _declarar(raiz: Path, id_: str, texto: str) -> None:
    (raiz / id_).mkdir(parents=True, exist_ok=True)
    (raiz / id_ / sj.ARQUIVO).write_text(texto, encoding="utf-8")


def _tela(**kw) -> ts.TelaSantuario:
    t = ts.TelaSantuario()
    t.palco.elementos = []
    t.palco.ator = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=geometria.SANTUARIO)
    t._camera_tick = lambda *a: False
    t.palco.tick = lambda mono: (False, mono + 1)
    t.ligar_temas()
    return t


def _pintar(t, mono=0.0) -> None:
    from wired import santuario_textos as st

    d = st.dados_exemplo()
    d.pop("agora")
    img = QImage(QHD, QImage.Format.Format_RGB32)
    p = QPainter(img)
    t.paint(p, QHD, st.snapshot(d), datetime(2026, 12, 3, 13, 0), mono=mono)
    p.end()


class Diario:
    """Roda a tela e anota cada troca vista: (as camadas dela, até que passo chegou)."""

    def __init__(self, t: ts.TelaSantuario) -> None:
        self.t, self.trocas, self.mono = t, [], 100.0
        self._vista = None

    def tick(self) -> None:
        t = self.t
        if t.troca is not None and not t.troca.pronta.is_set():
            t.troca.pronta.wait(30)
        t.scene_tick(self.mono, QHD)
        tr = t.troca
        if tr is not None and tr.passo >= 0:
            if tr is not self._vista:
                self._vista = tr
                self.trocas.append([tr.camadas, tr.passo])
            self.trocas[-1][1] = tr.passo
        self.mono += 0.05

    def ate(self, cond, teto: int = 2000) -> None:
        for _ in range(teto):
            if cond():
                return
            self.tick()
        raise AssertionError("não chegou")

    def ate_o_fim(self) -> None:
        self.ate(lambda: self.t.troca is None and self.t._proxima is None)

    @property
    def camadas(self) -> list[tuple[str, ...]]:
        return [c for c, _ in self.trocas]


def _montagem(**camadas) -> pc.Montagem:
    return pc.resolver(pc.ConfigPecas(**camadas))


# ---------------------------------------------------------------- a declaração (sem Qt)


def test_ids_do_jogo_do_mais_especifico_ao_mais_geral(monkeypatch):
    assert sj.ids_do_jogo(None) == ()
    assert sj.ids_do_jogo(JOGO_A) == ("990001",)
    monkeypatch.setitem(regra.ESPECIFICOS_APPID, "990003", "inventado")
    assert sj.ids_do_jogo(Jogo("steam", "990003", "Qualquer")) == ("990003", "inventado")
    assert sj.ids_do_jogo(Jogo("minecraft", None, regra.MINECRAFT)) == ("minecraft",)
    assert sj.ids_do_jogo(Jogo("emulador", None, "emu", pokemon=True)) == ("pokemon",)
    assert sj.ids_do_jogo(Jogo("emulador", None, "emu")) == ()


def test_declaracao_tema_e_por_camada(tmp_path, caplog):
    raiz = tmp_path / "jogos"
    _declarar(raiz, "a", f'tema = "{TEMA}"\ngraficos = "{OUTRO}"\n')
    assert sj.ler_declaracao(raiz / "a" / sj.ARQUIVO) == {"fundo": TEMA, "cenario": TEMA, "graficos": OUTRO}
    _declarar(raiz, "b", 'fundo = "../fora"\n')
    with caplog.at_level(logging.WARNING):
        assert sj.ler_declaracao(raiz / "b" / sj.ARQUIVO) == {}
    assert "inválido" in caplog.text
    assert sj.ler_declaracao(raiz / "c" / sj.ARQUIVO) is None
    _declarar(raiz, "d", "isto não é toml = = =")
    assert sj.ler_declaracao(raiz / "d" / sj.ARQUIVO) == {}


def test_a_pasta_dos_jogos_e_irma_dos_temas(tmp_path, monkeypatch):
    monkeypatch.setattr(pc, "pastas_temas", _PASTAS_TEMAS)
    monkeypatch.setenv(pc.ENV_DIR, str(tmp_path / "fora"))
    assert _PASTA_JOGOS() == tmp_path / "fora" / "jogos"


def test_so_as_camadas_que_o_tema_monta(temas, tmp_path, caplog):
    raiz = tmp_path / "jogos"
    _declarar(raiz, "990009", 'tema = "so-fundo"\n')
    (temas / "so-fundo").mkdir(exist_ok=True)
    for f in ("tema.toml", "conferencia.json", "ceu.png"):
        shutil.copy(temas / TEMA / f, temas / "so-fundo" / f)
    with caplog.at_level(logging.WARNING):
        assert sj.pedido_do_jogo(["990009"], raiz) == {"fundo": "so-fundo"}
    assert not caplog.records  # um tema só de fundo não é "cenário incompleto"
    shutil.rmtree(temas / "so-fundo")
    _declarar(raiz, "990001", f'tema = "{TEMA}"\n')
    assert sj.pedido_do_jogo(["990001"], raiz) == TRES
    _declarar(raiz, "inventado", 'fundo = "base"\n')  # o primeiro id com declaração vale
    assert sj.pedido_do_jogo(["nada", "inventado", "990001"], raiz) == {"fundo": pc.BASE}


def test_sem_a_arte_nada_acontece_e_vai_um_aviso(tmp_path, caplog):
    raiz = tmp_path / "jogos"
    _declarar(raiz, "990001", 'tema = "nao-instalado"\n')
    with caplog.at_level(logging.WARNING):
        assert sj.pedido_do_jogo(["990001"], raiz) is None
    assert "sem arte instalada" in caplog.text
    tj = sj.TemaDoJogo(raiz=raiz)
    assert all(tj.atualizar([JOGO_A], m) is None for m in (0.0, 6.0, 20.0))


def test_entra_em_5s_sai_em_2_5s_e_com_dois_temas_vale_o_ultimo(tmp_path):
    raiz = tmp_path / "jogos"
    _declarar(raiz, "990001", f'tema = "{TEMA}"\n')
    _declarar(raiz, "990002", f'fundo = "{OUTRO}"\n')
    tj = sj.TemaDoJogo(raiz=raiz)
    assert tj.atualizar([JOGO_A], 0.0) is None
    assert tj.atualizar([JOGO_A], 4.9) is None
    assert tj.atualizar([JOGO_A], 5.0) == TRES
    assert tj.atualizar([JOGO_A, JOGO_B], 6.0) == TRES  # o B acabou de abrir: espera os 5 s
    assert tj.atualizar([JOGO_A, JOGO_B], 11.0) == {"fundo": OUTRO}
    assert tj.atualizar([JOGO_A], 12.0) == {"fundo": OUTRO}  # o B fechou: o A volta depois de 5 s
    assert tj.atualizar([JOGO_A], 17.0) == TRES
    assert tj.atualizar([], 18.0) == TRES
    assert tj.atualizar([], 20.4) == TRES
    assert tj.atualizar([], 20.5) is None


def test_o_jogo_sem_tema_por_cima_nao_tira_o_tema_do_outro(tmp_path):
    """Pedro, 2026-12-03: "fica o tema do A"."""
    raiz = tmp_path / "jogos"
    _declarar(raiz, "990001", f'tema = "{TEMA}"\n')
    tj = sj.TemaDoJogo(raiz=raiz)
    tj.atualizar([JOGO_A], 0.0)
    assert tj.atualizar([JOGO_A], 5.0) == TRES
    assert all(tj.atualizar([JOGO_A, JOGO_C], m) == TRES for m in (6.0, 12.0, 30.0))  # o C abriu depois
    assert tj.atualizar([JOGO_C], 31.0) == TRES  # o A fechou, o C segue: 2,5 s e volta à escolha
    assert tj.atualizar([JOGO_C], 33.5) is None
    assert tj.atualizar([JOGO_C, JOGO_A], 34.0) is None  # o A abriu de novo, depois do C: o tema dele volta
    assert tj.atualizar([JOGO_C, JOGO_A], 39.0) == TRES


# ---------------------------------------------------------------- a tela


def test_tudo_junto_e_uma_magia_so(temas):
    """Pedro, 2026-12-03 (``aprovacao/troca-jogo/05``, coluna A): as camadas trocam de uma vez, numa magia só,
    com o tcham."""
    t = _tela()
    _pintar(t)
    d = Diario(t)
    t.pedir_jogo(TRES, QHD)
    d.ate_o_fim()
    assert d.camadas == [("fundo", "cenario", "graficos")]
    assert d.trocas[0][1] >= 20  # a magia inteira
    assert santuario.montagem() == _montagem(**TRES)
    assert pc.ler_escolha() == {}  # o jogo nunca grava a escolha dele
    d.trocas.clear()
    t.pedir_jogo(TRES, QHD)  # o mesmo pedido de novo (a cada ciclo do chip): nada
    assert t.troca is None
    t.pedir_jogo(None, QHD)
    d.ate_o_fim()
    assert d.camadas == [("fundo", "cenario", "graficos")]
    assert santuario.montagem() == pc.PADRAO


def test_muda_tudo_pela_escolha_e_uma_magia_so(temas):
    """O "muda tudo" do menu ou da Condessa: as três gravações dentro dos 2 s da vigia viram uma troca só; as
    que chegam com uma magia em andamento vêm juntas numa segunda."""
    t = _tela()
    d = Diario(t)
    for c in pc.CAMADAS:
        pc.gravar_escolha(c, TEMA)
    d.ate(lambda: t.troca is not None)
    d.ate_o_fim()
    assert d.camadas == [("fundo", "cenario", "graficos")]
    assert santuario.montagem() == _montagem(**TRES)
    d.trocas.clear()
    pc.gravar_escolha("fundo", OUTRO)
    d.ate(lambda: t.troca is not None and t.troca.passo >= 0)  # a primeira magia já anda
    pc.gravar_escolha("cenario", OUTRO)
    pc.gravar_escolha("graficos", OUTRO)
    d.ate(lambda: t._proxima is not None)  # a vigia viu: espera a de agora acabar
    d.ate_o_fim()
    assert d.camadas == [("fundo",), ("cenario", "graficos")]
    assert santuario.montagem() == _montagem(fundo=OUTRO, cenario=OUTRO, graficos=OUTRO)


def test_volta_para_a_escolha_que_estava(temas):
    pc.gravar_escolha("cenario", OUTRO)
    t = _tela()
    assert santuario.montagem() == _montagem(cenario=OUTRO)
    d = Diario(t)
    t.pedir_jogo({"fundo": TEMA}, QHD)
    d.ate_o_fim()
    assert santuario.montagem() == _montagem(fundo=TEMA, cenario=OUTRO)
    t.pedir_jogo(None, QHD)
    d.ate_o_fim()
    assert santuario.montagem() == _montagem(cenario=OUTRO)


def test_com_o_tema_do_jogo_ativo_a_troca_a_mao_fica_travada(temas):
    """Pedro, 2026-12-03: "não é pra dar pra trocar uma camada só, por enquanto"."""
    t = _tela()
    d = Diario(t)
    assert sj.ativo() is None
    t.pedir_jogo({"fundo": TEMA, "cenario": TEMA}, QHD)
    assert sj.ativo() == {"fundo": TEMA, "cenario": TEMA}  # o menu e a Condessa leem isto
    d.ate_o_fim()
    pc.gravar_escolha("fundo", OUTRO)  # se a escolha mudar mesmo assim, ela espera o jogo fechar
    m0 = d.mono
    d.ate(lambda: d.mono > m0 + 4.5)  # a vigia já olhou
    assert t.troca is None and santuario.montagem() == _montagem(fundo=TEMA, cenario=TEMA)
    t.pedir_jogo(None, QHD)
    assert sj.ativo() is None
    d.ate_o_fim()
    assert santuario.montagem() == _montagem(fundo=OUTRO)


def test_tema_ativo_de_um_hud_que_morreu_nao_conta(temas):
    import subprocess

    morto = subprocess.Popen(["true"])
    morto.wait()
    sj.ativo_path().write_text(json.dumps({"pid": morto.pid, "camadas": {"fundo": TEMA}}), encoding="utf-8")
    assert sj.ativo() is None
    sj.ativo_path().write_text("{", encoding="utf-8")
    assert sj.ativo() is None
    _tela()  # o HUD que abre apaga o que sobrou
    assert not sj.ativo_path().exists()


def test_menu_da_bandeja_trava_as_camadas(temas):
    import importlib.util

    from PySide6.QtWidgets import QMenu

    caminho = Path(ts.__file__).parents[1] / "magi_tray.py"
    spec = importlib.util.spec_from_file_location("magi_tray_jogo", caminho)
    tray = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tray)
    menu = QMenu()
    raiz = tray.menu_santuario(menu, pc)
    acoes = raiz.actions()
    assert [a.isEnabled() for a in acoes] == [True] * 3
    sj.gravar_ativo({"fundo": TEMA})
    raiz.aboutToShow.emit()
    assert [(a.isEnabled(), a.toolTip()) for a in acoes] == [(False, tray.JOGO_ATIVO)] * 3
    assert acoes[0].text() == f"Fundo ({tray.JOGO_ATIVO})"
    acoes[0].menu().aboutToShow.emit()  # mesmo aberto, nada para escolher
    assert [(a.text(), a.isEnabled()) for a in acoes[0].menu().actions()] == [(tray.JOGO_ATIVO, False)]
    sj.gravar_ativo(None)
    raiz.aboutToShow.emit()
    assert [(a.isEnabled(), a.text()) for a in acoes] == [
        (True, "Fundo"), (True, "Cenário"), (True, "Gráficos")]


def test_jogo_fecha_no_meio_a_troca_termina_e_volta(temas):
    t = _tela()
    d = Diario(t)
    t.pedir_jogo(TRES, QHD)
    d.ate(lambda: len(d.trocas) == 1 and d.trocas[-1][1] >= 3)  # no meio da magia
    t.pedir_jogo(None, QHD)
    d.ate_o_fim()
    assert d.camadas == [("fundo", "cenario", "graficos")] * 2
    assert d.trocas[0][1] >= 20  # a do meio foi até o fim, com a magia
    assert santuario.montagem() == pc.PADRAO


def test_tema_fixo_por_env_ignora_o_jogo(temas, monkeypatch):
    t = _tela()
    monkeypatch.setenv(pc.ENV_TEMA, pc.BASE)
    t.pedir_jogo(TRES, QHD)
    assert t.troca is None and santuario.montagem() == pc.PADRAO


def test_set_jogo_do_hud_leva_ao_santuario(temas, tmp_path, monkeypatch):
    from wired.integration import WiredUI

    monkeypatch.setenv("MAGI_HUD_TELA", "santuario")
    monkeypatch.setenv("MAGI_NO_CONDESSA", "1")
    _declarar(sj.pasta_jogos(), "990001", f'fundo = "{TEMA}"\n')
    ui = WiredUI()
    pedidos = []
    ui.main.pedir_jogo = pedidos.append
    for mono in (0.0, 2.0, 5.0):
        ui.set_jogo(("990001", "Jogo Inventado A"), None, mono)
    ui.set_jogo(None, None, 6.0)
    ui.set_jogo(None, None, 8.5)
    assert pedidos == [None, None, {"fundo": TEMA}, {"fundo": TEMA}, None]


def test_o_tema_do_jogo_espera_a_vez_do_cenario_na_fila(temas, monkeypatch):
    """Início calmo (2026-12-04): o tema do jogo só troca na vez do ``cenario`` da fila (abertura + 10 s), a
    roupa espera a magia dele acabar, outro jogo por cima não mexe no cenário enquanto a fila recomeça e
    fechar o jogo volta à escolha sem esperar a fila."""
    from wired.fila_jogo import ESPERA_S, FilaJogo
    from wired.integration import WiredUI

    monkeypatch.setenv("MAGI_HUD_TELA", "santuario")
    monkeypatch.setenv("MAGI_NO_CONDESSA", "1")
    pedido = {"fundo": TEMA}
    _declarar(sj.pasta_jogos(), "990001", f'fundo = "{TEMA}"\n')
    ui = WiredUI()
    ui.fila = FilaJogo()
    agora = [0.0]
    trocas: list[tuple[float, dict | None]] = []  # (quando, o pedido que chegou na tela)

    def pedir_jogo(p):
        if p != (trocas[-1][1] if trocas else None):
            trocas.append((agora[0], p))
            ui.main.troca = "magia"  # a magia começa; o teste diz quando ela acaba

    ui.main.pedir_jogo = pedir_jogo

    class Emu:  # um segundo jogo, sem tema
        emulador, pokemon, letsgo = "Emulador Inventado", False, False

    def ciclo(t, steam=("990001", "Jogo Inventado A"), emulacao=None):
        agora[0] = t
        ui.set_jogo(steam, emulacao, t)

    ciclo(0.0)
    ui.fila.abertura_acabou(3.0)
    inicio = 3.0 + ESPERA_S
    for t in range(1, 13):  # o debounce do tema (5 s) já passou, mas a fila segura
        ciclo(float(t))
    assert trocas == [] and "cenario" not in ui._liberadas
    ciclo(inicio)
    assert trocas == [(inicio, pedido)]
    for t in range(14, 21):
        ciclo(float(t))
    assert "roupa" not in ui._liberadas  # a magia do tema ainda anda
    ui.main.troca = None
    ciclo(21.0)
    assert "roupa" in ui._liberadas
    for t in range(22, 40):
        ciclo(float(t))
    for t in range(40, 56):  # outro jogo abre por cima: a fila recomeça e o tema do A fica
        ciclo(float(t), emulacao=Emu())
        assert ui.main.troca is None
    assert trocas == [(inicio, pedido)]
    for t in (56.0, 57.0, 58.0, 58.5):  # fechou tudo: volta em 2,5 s, sem os 10 s da fila
        ciclo(t, steam=None)
    assert trocas == [(inicio, pedido), (58.5, None)]


# ---------------------------------------------------------------- a luz na GPU


class MotorFalso:
    """O contrato do ``santuario_gpu.Motor``, sem OpenGL (o mesmo do ``test_santuario_gpu``)."""

    placa = "falsa"

    def __init__(self, *_a, **_k) -> None:
        self.pendente, self.ceus, self.lidas = False, [], []

    def enviar(self, *_a):
        pass

    def por_ceus(self, imgs):
        self.ceus.append(imgs)

    def desenhar(self, *_a, **_k):
        pass

    def pedir(self):
        self.pendente = True

    def descartar(self):
        self.pendente = False

    def receber(self, img, espera_ms=0.0):
        self.pendente = False
        img.fill(QColor(10, 200, 30))
        return True

    def ler(self, img):
        img.fill(QColor(10, 200, 30))

    def soltar(self):
        pass

    def fechar(self):
        pass


@pytest.fixture
def com_planos(temas, tmp_path):
    """O sintético com o longe e o perto da noite (como os planos de um fundo de cidade) e as molduras."""
    pasta = tmp_path / "planos-teste"
    shutil.copytree(temas / TEMA, pasta)
    conf = json.loads((pasta / "conferencia.json").read_text(encoding="utf-8"))
    for peca, cor, y0 in (("ceu-longe", (60, 60, 120), 700), ("ceu-perto", (20, 20, 30), 1000)):
        img = QImage(*santuario.REF, QImage.Format.Format_ARGB32)
        img.fill(0)
        p = QPainter(img)
        p.fillRect(0, y0, santuario.REF[0], santuario.REF[1] - y0, QColor(*cor))
        p.end()
        assert img.save(str(pasta / f"{peca}.png"))
        conf["pecas"][peca] = {"resultado": "ok", "sha256": pc._sha256(pasta / f"{peca}.png"),
                               "caixa": [0, 0, *santuario.REF]}
    (pasta / "conferencia.json").write_text(json.dumps(conf), encoding="utf-8")
    return [tmp_path, temas]


def test_na_gpu_a_luz_sai_uma_vez_e_volta_com_os_planos(com_planos, monkeypatch):
    monkeypatch.setattr(pc, "pastas_temas", lambda: com_planos)
    t = _tela()
    motor = MotorFalso()
    t.luz = gl.LuzGpu(t, gl.Config("gpu", profundidade=True), motor=lambda *_a, **_k: motor,
                      vigia=vg.Vigia(lambda: (0.0, 80.0)))
    t.luz.hora = lambda: luz.hora_em(datetime(2026, 12, 3, 22, 0))
    t.luz.sincrona = True
    mono = 0.0
    while mono < 1.5:
        t.scene_tick(mono, QHD)
        mono += 0.05
    assert t.luz.k == 1.0 and not motor.ceus

    def rodar(pedido, mono):
        t.pedir_jogo(pedido, QHD)
        ks, trocas, fim = [], [], mono + 20
        while mono < fim and not (t.troca is None and t._proxima is None and t.luz.k >= 1):
            if t.troca is not None and not t.troca.pronta.is_set():
                t.troca.pronta.wait(30)
            t.scene_tick(mono, QHD)
            if t.troca is not None and t.troca.passo >= 0 and t.troca not in trocas:
                trocas.append(t.troca)
            if t.troca is not None and t.troca.passo >= 0:
                ks.append(t.luz.k)  # durante a magia: a luz fica fora
            mono += 0.05
        assert t.luz.k == 1.0 and t.troca is None
        assert ks and max(ks) == 0.0
        return [tr.camadas for tr in trocas], mono

    camadas, mono = rodar({"fundo": "planos-teste", "graficos": "planos-teste"}, mono)
    assert camadas == [("fundo", "graficos")]
    assert len(motor.ceus) == 1 and set(motor.ceus[-1]) == set(gl.gpu.CEUS_TEMA)  # o céu do tema
    alfa = QImage(motor.ceus[-1]["noite"]).pixelColor(10, 1040 - gl.gpu.TEX[1]).alpha()
    assert alfa == 255  # com os planos: o perto, no alfa
    camadas, mono = rodar(None, mono)
    assert camadas == [("fundo", "graficos")]
    assert motor.ceus[-1] is None and santuario.montagem() == pc.PADRAO


# ---------------------------------------------------------------- só com o jogo (Pedro, 2026-12-05)


def _filho(raiz: Path, nome: str, pai: str) -> None:
    (raiz / nome).mkdir(parents=True)
    (raiz / nome / "tema.toml").write_text(f'nome = "{nome}"\nherda = "{pai}"\n', encoding="utf-8")


def _tray():
    import importlib.util

    caminho = Path(ts.__file__).parents[1] / "magi_tray.py"
    spec = importlib.util.spec_from_file_location("magi_tray_so_jogo", caminho)
    tray = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tray)
    return tray


def test_temas_de_jogo_sao_os_declarados_e_os_que_herdam(temas, tmp_path):
    extra = tmp_path / "extra"
    _filho(extra, "filho-sintetico", TEMA)
    _filho(extra, "neto-sintetico", "filho-sintetico")
    raiz = tmp_path / "jogos-x"
    assert sj.temas_de_jogo(raiz, [temas, extra]) == frozenset()
    _declarar(raiz, "990001", f'fundo = "{TEMA}"\n')
    _declarar(raiz, "990002", 'tema = "base"\n')  # a base nunca é de jogo
    _declarar(raiz, "990003", "tema = \n")  # ilegível: nada
    assert sj.temas_de_jogo(raiz, [temas, extra]) == {TEMA, "filho-sintetico", "neto-sintetico"}


def test_escolha_a_mao_de_tema_de_jogo_cai_para_a_normal(tmp_path):
    cfg = tmp_path / "config.toml"
    cfg.write_text(f'[hud]\nsantuario_tema = "{TEMA}"\nsantuario_cenario = "{OUTRO}"\n'
                   f'[hud.santuario_pecas]\nplaca = "{TEMA}"\n', encoding="utf-8")
    pc.gravar_escolha("cenario", TEMA)
    pc.gravar_escolha("fundo", OUTRO)
    c = pc.ler_config(cfg, fora={TEMA})
    # a escolha gravada cai para o config.toml, e ele para a base
    assert [c.da_camada(x) for x in pc.CAMADAS] == [OUTRO, OUTRO, pc.BASE] and c.trocas == {}
    c = pc.ler_config(cfg)
    assert [c.da_camada(x) for x in pc.CAMADAS] == [OUTRO, TEMA, TEMA] and c.trocas == {"placa": TEMA}


def test_abrir_com_tema_de_jogo_escolhido_abre_na_escolha_normal(temas):
    _declarar(sj.pasta_jogos(), "990001", f'tema = "{TEMA}"\n')
    pc.gravar_escolha("fundo", TEMA)
    pc.gravar_escolha("cenario", OUTRO)
    t = _tela()
    assert santuario.montagem() == _montagem(cenario=OUTRO)  # sem o tema de jogo, nem por um quadro
    d = Diario(t)
    d.ate(lambda: d.mono > 105.0)
    assert d.trocas == [] and santuario.montagem() == _montagem(cenario=OUTRO)


def test_tema_de_jogo_escolhido_a_mao_sai_com_a_magia_e_so_volta_com_o_jogo(temas):
    pc.gravar_escolha("fundo", TEMA)
    pc.gravar_escolha("cenario", TEMA)
    t = _tela()
    assert santuario.montagem() == _montagem(fundo=TEMA, cenario=TEMA)  # ainda não era de jogo
    d = Diario(t)
    _declarar(sj.pasta_jogos(), "990001", f'tema = "{TEMA}"\n')  # o jogo ganhou o tema
    d.ate_o_fim()
    d.ate(lambda: t.troca is not None)  # a tela relê os temas de jogo (``JOGOS_S``)
    d.ate_o_fim()
    assert d.camadas == [("fundo", "cenario")] and d.trocas[0][1] >= 20  # com a magia, nada seco
    assert santuario.montagem() == pc.PADRAO
    assert pc.ler_escolha() == {"fundo": TEMA, "cenario": TEMA}  # a escolha dele fica gravada
    d.trocas.clear()
    pc.gravar_escolha("graficos", TEMA)  # escolher à mão de novo: nada
    m0 = d.mono
    d.ate(lambda: d.mono > m0 + 4.5)
    assert d.trocas == [] and santuario.montagem() == pc.PADRAO
    t.pedir_jogo(TRES, QHD)  # com o jogo ativo ele entra (no HUD, na vez do cenário da fila)
    d.ate_o_fim()
    assert santuario.montagem() == _montagem(**TRES)
    t.pedir_jogo(None, QHD)
    d.ate_o_fim()
    assert santuario.montagem() == pc.PADRAO


def test_menu_da_bandeja_nao_mostra_tema_de_jogo(temas):
    from PySide6.QtWidgets import QMenu

    tray = _tray()
    pc.gravar_escolha("fundo", TEMA)
    _declarar(sj.pasta_jogos(), "990001", f'fundo = "{TEMA}"\n')
    menu = QMenu()
    sub = tray.menu_santuario(menu, pc).actions()[0].menu()
    sub.aboutToShow.emit()
    esperado = [("o de sempre" if n == pc.BASE else n, n == pc.BASE) for n in pc.temas_da_camada("fundo")
                if n != TEMA]
    assert [(a.text(), a.isChecked()) for a in sub.actions()] == esperado
    assert TEMA in pc.temas_da_camada("fundo") and len(esperado) >= 2  # o OUTRO continua
