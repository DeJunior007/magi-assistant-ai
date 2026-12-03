"""SDD hud-graficos, P1 e P2: a capa viva do NOW PLAYING (``santuario_player``). Capas sintéticas, relógio
falso, sem rede."""

from __future__ import annotations

from datetime import datetime

import numpy as np
import pytest
from PySide6.QtCore import QRect, QSize
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from wired import main_screen as ms
from wired import santuario
from wired import santuario_player as sp
from wired import tela_santuario as ts

W = 2560
AGORA = datetime(2026, 12, 3, 16, 59, 52)


def capa(cor: str = "#c04060") -> QPixmap:
    pm = QPixmap(64, 64)
    pm.fill(QColor(cor))
    return pm


def snap(titulo: str | None = "Cidade de Vidro", pm=None, playing=True, gaming=False) -> ms.Snapshot:
    t = None if titulo is None else ms.Track(titulo, "Lua de Papel", position=10, length=200, playing=playing,
                                            cover=pm)
    return ms.Snapshot(track=t, gaming=gaming)


def novo(**kw) -> sp.Player:
    return sp.Player(threaded=False, **kw)


def rodar(pl: sp.Player, sn, t0: float, t1: float) -> tuple[float, int]:
    """Anda o relógio pelos prazos do player; (instante final, quantas vezes ele pediu repintura)."""
    n, t = 0, t0
    while t < t1:
        rects, prazo = pl.tick(sn, t, W)
        n += bool(rects)
        assert prazo > t
        t = prazo
    return t, n


def cores(a: np.ndarray) -> set:
    return {tuple(c) for c in a.reshape(-1, 3).tolist()}


def test_capa_na_paleta_e_na_grade():
    rng = np.random.default_rng(1)
    arte = sp.fazer_arte(rng.integers(0, 256, (88, 88, 3), np.uint8), 44, True)
    assert arte.capa.shape == (44, 44, 3) and arte.rotulos.shape == (sp.VOLTA, 22, 22, 3)
    paleta = cores(sp.PALETA)
    assert cores(arte.capa) <= paleta and cores(arte.rotulos) <= paleta


def test_sem_capa_desenho_proprio_e_capa_transparente():
    for nome in ("a", "b", "c", "d", "e", "f"):
        a = sp.desenho_proprio(nome, 44)
        assert a.shape == (88, 88, 3) and len(cores(a)) > 5
        assert (a == sp.desenho_proprio(nome, 44)).all()
    pm = QPixmap(64, 64)
    pm.fill(QColor(0, 0, 0, 0))
    assert cores(sp.da_imagem(pm, 44)) == {sp.NOITE}


@pytest.mark.parametrize("w", [1920, 2560, 3840])
def test_celula_inteira_e_dentro_do_quadro(w):
    r, cel = sp.Player.rect_arte(w), sp.Player.celula(w)
    assert r.width() == r.height() and r.width() % (2 * cel) == 0
    assert sp.Player.rect_painel(w).contains(r)
    assert r.width() >= .9 * sp.Player.rect_painel(w).width()


def test_reveza_os_tres_visuais_por_musica():
    pl, t, vistos = novo(), 0.0, []
    for i in range(7):
        t, _ = rodar(pl, snap(f"Faixa {i}", capa()), t, t + 3)
        vistos.append(pl.atual.visual)
    assert vistos == ["capa", "disco", "tubo", "capa", "disco", "tubo", "capa"]
    t, _ = rodar(pl, snap("Faixa 6", capa(), playing=False), t, t + 3)  # pausar não troca o visual
    assert pl.atual.visual == "capa"


def test_troca_animada_com_o_texto_antigo_ate_a_metade():
    pl, pm = novo(), capa()
    t, _ = rodar(pl, snap("Um", pm), 0.0, 2.0)
    antes = pl._compor()
    sn = snap("Dois", capa("#40c080"))
    assert pl.faixa_texto(sn.track).title == "Um"  # ainda não viu: nada muda seco
    rects, prazo = pl.tick(sn, t, W)
    assert pl.rect_painel(W).adjusted(-8, -8, 8, 8) in rects and prazo - t <= 1 / sp.QPS_TROCA + 1e-9
    assert pl.faixa_texto(sn.track).title == "Um" and pl.corte_texto(W) is None
    quadros = set()
    while t < prazo + sp.TROCA_S + sp.TCHAM_S and len(quadros) < 40:
        _, t = pl.tick(sn, t, W)
        quadros.add(pl._compor().tobytes())
        if pl.antes is None:
            assert pl.faixa_texto(sn.track).title == "Dois"
    assert len(quadros) >= 10 and antes.tobytes() not in quadros
    t, _ = rodar(pl, sn, t, t + 2)
    assert pl.antes is None and not pl.trocando(t) and pl.corte_texto(W) is None


def test_pausa_em_meio_segundo_e_para():
    for k in range(3):
        pl, t = novo(), 0.0
        for i in range(k + 1):
            t, _ = rodar(pl, snap(f"F{i}", capa()), t, t + 3)
        tocando = pl._compor()
        sn = snap(f"F{k}", capa(), playing=False)
        sn.track.cover = None
        t, n = rodar(pl, sn, t, t + .9)
        assert pl._toca == 0 and 2 <= n <= 8
        parado = pl._compor()
        assert parado.astype(int).sum() < .9 * tocando.astype(int).sum()  # visivelmente apagada
        t, n = rodar(pl, sn, t, t + 20)
        assert n == 0  # pausado, nada repinta


def test_jogo_ou_chave_desligada_nada_se_mexe():
    for pl, jogo in ((novo(), True), (novo(animado=False), False)):
        t, _ = rodar(pl, snap("Um", capa(), gaming=jogo), 0.0, 3.0)
        _, n = rodar(pl, snap("Um", capa(), gaming=jogo), t, t + 10)
        # ``capa()`` nova a cada chamada: só a troca da capa pinta, uma vez
        assert n <= 1
        sn = snap("Dois", capa("#40c080"), gaming=jogo)
        rects, _ = pl.tick(sn, t + 20, W)
        assert rects and not pl.trocando(t + 20) and pl.faixa_texto(sn.track).title == "Dois"
        _, n = rodar(pl, sn, t + 21, t + 40)
        assert n == 0


def test_jogo_abre_no_meio_da_troca():
    pl = novo()
    t, _ = rodar(pl, snap("Um", capa()), 0.0, 2.0)
    pl.tick(snap("Dois", capa()), t, W)
    assert pl.antes is not None
    pl.tick(snap("Dois", None, gaming=True), t + .2, W)
    assert pl.antes is None and not pl.trocando(t + .2)


def test_capa_que_chega_depois_entra_em_blocos_e_sem_capa_tem_desenho():
    pl = novo()
    t, _ = rodar(pl, snap("Um", capa()), 0.0, 2.0)
    t, _ = rodar(pl, snap("Dois"), t, t + 1.5)
    assert pl.atual.arte is None  # esperando o download
    pl.tick(snap("Dois", capa("#e0e0ff")), t, W)
    assert pl._velha is not None
    t, _ = rodar(pl, snap("Três"), t + 3, t + 8)
    assert pl.atual.arte is not None and pl.atual.capa is None


def test_nada_tocando():
    pl = novo()
    t, n = rodar(pl, snap(None), 0.0, 10.0)
    assert n <= 1 and pl._compor() is None
    t, _ = rodar(pl, snap("Um", capa()), t, t + 3)
    t, _ = rodar(pl, snap(None), t, t + 3)
    assert pl._compor() is None
    _, n = rodar(pl, snap(None), t, t + 10)
    assert n == 0


def test_chave_do_config(tmp_path):
    cfg = tmp_path / "config.toml"
    assert ts.graficos_animados(cfg) is True
    for texto, quer in (("[hud]\n", True), ("[hud]\ngraficos_animados = true\n", True),
                        ("[hud]\ngraficos_animados = false\n", False), ("isto não é toml", True)):
        cfg.write_text(texto, encoding="utf-8")
        assert ts.graficos_animados(cfg) is quer


@pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")
@pytest.mark.parametrize("w", [1920, 2560, 3840])
def test_quadros_parciais_iguais_a_tela_inteira(w):
    """Repintar só o que o ``scene_tick`` pede dá a mesma tela que pintar tudo, em três trocas."""
    tam = QSize(w, w * 9 // 16)
    t = ts.TelaSantuario()
    t.player.threaded = False

    def pintar(img, sn, r=None):
        p = QPainter(img)
        t.paint(p, tam, sn, AGORA, mono=0.0, region=r)
        p.end()

    img = QImage(tam, QImage.Format.Format_RGB32)
    zona = QRect(round(.8 * w), round(.13 * tam.height()), round(.2 * w), round(.27 * tam.height()))
    mono = 0.0
    pintar(img, snap(None))
    for i in range(4):
        sn = snap(f"Faixa {i}", capa(("#c04060", "#40c080", "#4060e0", "#e0c040")[i]))
        for passo in range(17):
            if passo == 14:
                sn = snap(f"Faixa {i}", sn.track.cover, playing=False)
            t._snap = sn
            rects = t.scene_tick(mono, tam)[0] + t.dirty_regions(sn, AGORA, tam)
            for r in rects:
                pintar(img, sn, r)
            if passo % 4 == 1 or passo in (10, 16):
                inteira = QImage(tam, QImage.Format.Format_RGB32)
                pintar(inteira, sn)
                assert img.copy(zona) == inteira.copy(zona), (i, passo)
            mono += .1
