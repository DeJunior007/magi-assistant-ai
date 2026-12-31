"""A saída do overlay com magia (2026-12-05): a passagem (``wired.overlay_magia``) e o vigia que dá o tempo
dela."""

import importlib.util
import signal
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QSize
from PySide6.QtGui import QColor, QImage, QPainter
from wired import overlay_magia as om

HUD_DIR = Path(__file__).resolve().parents[2] / "hud"


def _ela(size):
    """Uma "Condessa" de teste: um retângulo opaco no meio de baixo."""
    img = QImage(size, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.fillRect(size.width() // 2 - 20, size.height() // 2 - 40, 40, 100, QColor(200, 120, 160))
    p.end()
    return img


def _quadro(pa, cartao, mono):
    img = QImage(pa.size, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    pa.pintar(p, cartao, mono)
    p.end()
    return img


def _opacos(img, limiar=200):
    return sum(img.pixelColor(x, y).alpha() > limiar for x in range(0, img.width(), 3)
               for y in range(0, img.height(), 3))


def test_saida_apaga_o_cartao_e_termina_no_tcham():
    size = QSize(300, 200)
    cartao = QImage(size, QImage.Format.Format_ARGB32_Premultiplied)
    cartao.fill(QColor(40, 30, 60))
    pa = om.Passagem(False, size, _ela(size), 10.0)
    assert pa.sil is not None and not pa.acabou(10.0)
    assert _opacos(_quadro(pa, cartao, 10.0)) == _opacos(cartao)  # começa igual ao cartão
    meio = _quadro(pa, cartao, 10.0 + om.SAI_AURA[1])
    c = meio.pixelColor(150, 140)  # o brilho lilás em volta dela
    assert c.alpha() > 0 and c.blue() > c.green()
    tcham = _quadro(pa, cartao, 10.0 + om.SAIDA_S * 0.93)
    assert 0 < _opacos(tcham, 10) < _opacos(cartao) / 4  # só o clarão e as estrelas
    assert pa.acabou(10.0 + om.SAIDA_S)
    assert _opacos(_quadro(pa, cartao, 10.0 + om.SAIDA_S), 1) == 0  # nada sobra na tela


def test_entrada_acende_e_termina_no_cartao():
    size = QSize(300, 200)
    cartao = QImage(size, QImage.Format.Format_ARGB32_Premultiplied)
    cartao.fill(QColor(40, 30, 60))
    pa = om.Passagem(True, size, _ela(size), 0.0)
    assert _opacos(_quadro(pa, cartao, 0.0), 1) == 0  # nasce vazia (nada aparece seco)
    assert _opacos(_quadro(pa, cartao, om.ENTRADA_S)) == _opacos(cartao)


def test_sem_ela_so_o_cartao_some():
    pa = om.Passagem(False, QSize(100, 60), None, 0.0)
    assert pa.sil is None
    img = QImage(100, 60, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(QColor(10, 10, 10))
    assert _opacos(_quadro(pa, img, om.SAIDA_S)) == 0


def test_virar_no_meio_sem_pulo():
    for entrando in (True, False):
        for k in (0.1, 0.5, 0.9):
            t = om.t_equivalente(entrando, k)
            assert abs(om.visivel_cartao(entrando, t) - k) < 0.01


def test_so_ela_cola_na_posicao():
    sprite = QImage(4, 4, QImage.Format.Format_ARGB32_Premultiplied)
    sprite.fill(QColor(255, 0, 0))
    img = om.so_ela(QSize(20, 20), sprite, QPoint(10, 5))
    assert img.pixelColor(11, 6).alpha() == 255 and img.pixelColor(0, 0).alpha() == 0
    assert om.so_ela(QSize(20, 20), None, QPoint()) is None


def test_duracoes_curtas():
    assert om.SAIDA_S <= 1.6 and om.prazo(False) < 2.5
    assert om.ENTRADA_S <= 1.5


# ---------------------------------------------------------------- o vigia
@pytest.fixture
def vigia(monkeypatch):
    spec = importlib.util.spec_from_file_location("gamerhud_watch_saida", HUD_DIR / "gamerhud-watch.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.sinais = []
    monkeypatch.setattr(mod.os, "kill", lambda pid, s: mod.sinais.append((pid, s)))
    return mod


def test_vigia_manda_sigterm_uma_vez_e_espera_o_prazo(vigia, monkeypatch):
    monkeypatch.setattr(vigia, "overlay_pids", lambda: [7])
    saindo = {}
    assert vigia.kill_overlay(saindo, agora=100.0) is True
    assert vigia.sinais == [(7, signal.SIGTERM)] and saindo == {7: 100.0 + vigia.OVERLAY_SAIDA_S}
    assert vigia.OVERLAY_SAIDA_S > om.prazo(False)  # o overlay sempre tem o tempo da magia
    vigia.kill_overlay(saindo, agora=100.0 + vigia.POLL_S)  # a volta seguinte: ainda saindo, nada
    assert vigia.sinais == [(7, signal.SIGTERM)]
    vigia.kill_overlay(saindo, agora=100.0 + vigia.OVERLAY_SAIDA_S)  # travou: SIGKILL
    assert vigia.sinais[-1] == (7, signal.SIGKILL)
    monkeypatch.setattr(vigia, "overlay_pids", lambda: [])
    assert vigia.kill_overlay(saindo, agora=200.0) is False and saindo == {}


def test_vigia_religa_so_depois_do_velho_sair(vigia, monkeypatch):
    vivos = [[9], [9], []]
    monkeypatch.setattr(vigia, "overlay_pids", lambda: vivos.pop(0) if len(vivos) > 1 else vivos[0])
    abertos = []
    monkeypatch.setattr(vigia.subprocess, "Popen", lambda args, **k: abertos.append(args))
    vigia.start_overlay()
    assert abertos == [["python3", vigia.OVERLAY]] and vivos == [[]]
    assert vigia.sinais == []  # saiu sozinho: sem SIGKILL


def test_vigia_espera_com_prazo(vigia, monkeypatch):
    monkeypatch.setattr(vigia, "overlay_pids", lambda: [9])
    relogio = [0.0]

    def dormir(s):
        relogio[0] += s

    assert vigia.wait_overlay_gone(1.0, 0.25, sleep=dormir, clock=lambda: relogio[0]) is False
    assert (9, signal.SIGKILL) in vigia.sinais and relogio[0] <= 1.5


class _Fim(Exception):
    pass


def test_vigia_derruba_o_overlay_e_abre_o_hud_na_mesma_volta(vigia, monkeypatch, tmp_path):
    eventos = []
    monkeypatch.setattr(vigia, "CACHE", str(tmp_path))
    monkeypatch.setattr(vigia, "ensure_plugin_patch", lambda: None)
    monkeypatch.setattr(vigia, "rescue_wallpaper", lambda: None)
    monkeypatch.setattr(vigia, "settings", lambda: {})
    monkeypatch.setattr(vigia, "hud_pid", lambda: None)
    monkeypatch.setattr(vigia, "steam_game", lambda: "steam:1")
    monkeypatch.setattr(vigia, "overlay_pids", lambda: [7])
    monkeypatch.setattr(vigia.os, "kill", lambda pid, s: eventos.append(("sinal", pid, s)))

    class Hud:
        def poll(self):
            return None

    def popen(args, **k):
        eventos.append(("abre", args[-1]))
        return Hud()

    monkeypatch.setattr(vigia.subprocess, "Popen", popen)
    voltas = []

    def dormir(s):
        voltas.append(s)
        if len(voltas) >= 2:
            raise _Fim

    monkeypatch.setattr(vigia.time, "sleep", dormir)
    antigo = signal.getsignal(signal.SIGTERM)
    try:
        with pytest.raises(_Fim):
            vigia.main()
    finally:
        signal.signal(signal.SIGTERM, antigo)
    # o SIGTERM vai antes do HUD abrir, sem espera entre os dois (a capa não atrasa); na 2ª volta nada de novo
    assert eventos == [("sinal", 7, signal.SIGTERM), ("abre", vigia.HUD)]
    assert voltas == [vigia.POLL_S, vigia.POLL_S]


# ---------------------------------------------------------------- o tcham e o brilho em qualquer fundo
def test_tcham_lilas_e_sem_depender_do_fundo():
    size = QSize(300, 200)
    pa = om.Passagem(False, size, _ela(size), 0.0)
    img = _quadro(pa, None, om.SAI_TCHAM[0] + 0.1)  # o clarão perto do pico, na janela transparente
    cx, cy = pa.sil[0].center().x(), pa.sil[0].center().y()
    anel = img.pixelColor(cx + 30, cy)
    assert anel.alpha() > 60 and anel.blue() > anel.green() + 30  # lilás, não um cinza ralo
    longe = img.pixelColor(2, 2)
    assert longe.alpha() == 0  # o degradê vai a alfa 0
    brilho = _quadro(pa, None, om.SAI_AURA[1])
    c = brilho.pixelColor(cx, cy)
    borda = brilho.pixelColor(cx - 19, cy)
    assert c.alpha() > 200 and c.blue() > c.green()
    assert (c.red(), c.green()) != (borda.red(), borda.green())  # a luz varia de dentro para a borda


# ---------------------------------------------------------------- a gata andando
@pytest.fixture
def cartao():
    from wired import overlay_gata, tela_base, tela_cartao
    if not tela_base.ok("cartao") or overlay_gata.folha() is None:
        pytest.skip("sem a arte do cartão ou da gata")
    viva = tela_cartao.criar_vivo(relogio=lambda: 100.0)
    viva.atualizar(mono=100.0)
    return viva


def test_a_folha_da_gata_bate_com_a_gata_do_cartao(cartao):
    from wired import overlay_gata as og
    f = og.folha()
    g = cartao.c.gata
    for tag in ("gato-deitado", "gato-sentado", "gato-dormindo"):
        g.definir(tag, g.kx, g.apoio, 100.0)
        img, off = g.folha.imagem(tag, 0, g.kx, g.ky)
        no_cartao = g.rect().topLeft() + off
        meu, off2 = f.quadro(f.tags[tag][0], g.kx, g.ky)
        assert g.apoio + off2 == no_cartao  # o mesmo ponto dos pés: entra 1:1 no lugar dela
        assert meu.convertToFormat(img.format()) == img


def test_gata_sai_andando_ate_ela(cartao):
    from wired import overlay_gata as og
    f = og.folha()
    pose, apoio, kx, ky = og.pose_do_cartao(cartao)
    g = og.da_saida(f, pose, apoio, kx, ky)
    assert g is not None and g.fim <= og.GATA_SAI_MAX + 1e-6
    assert g.passos[0].i == f.tags[og.LEVANTA[pose][0]][0]  # levanta primeiro
    xs = [p.x for p in g.passos]
    assert xs == sorted(xs, reverse=True) and xs[-1] < apoio.x() - 10  # anda para a esquerda, até ela
    assert any(p.i in f.tags["gato-andar"] for p in g.passos)


def test_gata_entra_de_tras_da_moldura_e_para_no_lugar(cartao):
    from wired import overlay_gata as og
    f = og.folha()
    pose, apoio, kx, ky = og.pose_do_cartao(cartao)
    quarto = og.quarto(cartao)
    g = og.da_entrada(f, pose, apoio, kx, ky, quarto)
    assert g.op(0.0) is None and g.op(og.GATA_ENTRA_T0 - 0.01) is None  # só depois que a Condessa surge
    op = g.op(og.GATA_ENTRA_T0)
    assert op.rect().isEmpty() or op.rect().left() > quarto.right() - 4  # começa fora do quarto
    xs = [p.x for p in g.passos]
    assert xs == sorted(xs, reverse=True) and xs[-1] == apoio.x()  # anda até o lugar dela
    assert g.passos[-1].i == f.tags[og.ACOMODA[pose][-1]][-1]  # e se acomoda como estava


def test_cartao_sem_a_gata(cartao):
    viva = cartao
    assert om.compor_cartao(viva, viva.c.gata.op()) == viva.imagem()
    sem = om.compor_cartao(viva, None)
    r = viva.c.gata.op().rect()
    assert sem.copy(r) != viva.imagem().copy(r) and "atores_ops" not in viva.c.__dict__


def test_passagem_com_a_gata(cartao):
    from wired import overlay_gata as og
    viva = cartao
    pose, apoio, kx, ky = og.pose_do_cartao(viva)
    op = viva.c.condessa.op()
    ela = om.so_ela(viva.size, op.img, op.pos)
    g = og.da_saida(og.folha(), pose, apoio, kx, ky)
    sai = om.Passagem(False, viva.size, ela, 0.0, viva=viva, gata=g)
    assert sai.dur == om.SAIDA_S and sai.prazo() < 2.5
    assert sai.sil[0].contains(sai.gata.op(sai.gata.fim).rect().center())  # o brilho envolve a gata também
    entra = om.Passagem(True, viva.size, ela, 0.0, viva=viva,
                        gata=og.da_entrada(og.folha(), pose, apoio, kx, ky, og.quarto(viva)))
    assert entra.dur > om.ENTRADA_S and entra.dur == entra.gata.fim
    assert _opacos(_quadro(entra, viva.imagem(), entra.dur)) == _opacos(viva.imagem())


def test_o_sigterm_acorda_o_laco_sem_timer():
    """O sinal chega ao Python com o laço do Qt parado e nenhum timer batendo."""
    import subprocess
    import sys
    codigo = f"""
import os, signal, sys, threading
sys.path.insert(0, {str(HUD_DIR)!r})
from PySide6.QtCore import QCoreApplication
import condessa_overlay as co
app = QCoreApplication([])
guarda = co.acordar_com_sinais()
signal.signal(signal.SIGTERM, lambda *_: app.exit(7))
threading.Timer(0.3, os.kill, args=(os.getpid(), signal.SIGTERM)).start()
sys.exit(app.exec())
"""
    r = subprocess.run([sys.executable, "-B", "-c", codigo], timeout=20, capture_output=True, text=True)
    assert r.returncode == 7, r.stderr[-500:]
