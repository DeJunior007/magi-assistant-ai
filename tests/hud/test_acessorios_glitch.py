"""A3: o glitch do Cyberpunk (``wired.acessorio_glitch``) na troca e, de vez em quando, com o visual vestido.

Desenho sintético e a folha do repo; nada de arte de jogo.
"""
from __future__ import annotations

import numpy as np
import pytest
from PySide6.QtGui import QColor, QImage, QPainter
from wired import acessorio_camada as ac
from wired import acessorio_glitch as gl
from wired import acessorio_hud as ah
from wired import acessorio_magia as mg
from wired import condessa_ator as ca

FOLGA = 60


@pytest.fixture(autouse=True)
def _sem_env(monkeypatch, tmp_path):
    for v in ("MAGI_ACESSORIO", "MAGI_NO_ACESSORIOS", "MAGI_NO_MAGIA"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("MAGI_ACESSORIOS_DIR", str(tmp_path / "fora"))


def _troca_rb(im: QImage) -> QImage:
    return im.rgbSwapped().convertToFormat(im.format())


def _ator(tmp_path) -> ca.CondessaAtor:
    return ca.CondessaAtor(diretor=False, relogio=lambda: 0.0, desenhos=ac.Desenhos([tmp_path / "nada"]))


def _pintar(at, mono: float) -> np.ndarray:
    d = at.rect_dispositivo(1.0)
    img = QImage(d.width() + 2 * FOLGA, d.height() + 2 * FOLGA, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.translate(FOLGA - d.x(), FOLGA - d.y())
    at.paint(p, mono)
    p.end()
    return mg._np(img)


def _boneco(cor: str) -> QImage:
    im = QImage(60, 120, QImage.Format.Format_ARGB32_Premultiplied)
    im.fill(0)
    p = QPainter(im)
    p.fillRect(15, 10, 30, 100, QColor(cor))
    p.end()
    return im


def _conta(a: np.ndarray, cor: str) -> int:
    c = QColor(cor)
    return int(((a[..., :3] == (c.red(), c.green(), c.blue())).all(-1) & (a[..., 3] > 0)).sum())


# ---------------------------------------------------------------- a linha do tempo


def test_tempo_entrar_sair_e_tcham():
    m = gl.MagiaGlitch(True, gl.CORES, 10.0, semente=5)
    assert m.duracao == 3.0 and not m.acabou(12.99) and m.acabou(13.0)
    e0, meio, fim = m.estado(10.0), m.estado(11.2), m.estado(12.95)
    assert e0.troca == 0 and e0.cacos == 0 and e0.forca < 0.05          # começa do que estava na tela
    assert 0 < meio.troca < 1 and meio.forca == 1 and meio.cacos == 1
    assert fim.parado                                                   # e acaba no visual limpo
    assert m.estado(12.3).clarao and m.estado(12.38).cacos > 1
    assert m.estrela(10.3) is None and m.particulas(11.0, (0, 0), 20) == []
    trocas = [m.estado(10 + i / 30).troca for i in range(90)]
    assert trocas == sorted(trocas)
    s = gl.MagiaGlitch(False, gl.CORES, 0.0, semente=5)
    assert s.duracao == 2.0
    assert s.estado(0.0).troca == 1 and s.estado(0.0).forca < 0.05
    assert s.estado(1.0).forca == 1 and s.estado(1.97).troca == 0 and s.estado(1.97).forca < 0.2
    assert not any(s.clarao(i / 30) for i in range(61))


def test_pulso_agenda_dura_e_reagenda():
    p = gl.Pulso(0.0, semente=3)
    for _ in range(5):
        ini = p.proximo
        p.tick(ini - 0.01)
        assert not p.ativo(ini - 0.01) and p.estado(ini - 0.01) is None and p.prazo(ini - 0.01) == ini
        p.tick(ini)
        assert p.ativo(ini) and 0.3 <= p.dura <= 0.5 and p.prazo(ini) == pytest.approx(ini + 1 / 30)
        e = p.estado(ini + 0.1)
        assert 0 < e.forca <= gl.PULSO_FORCA and e.cacos < e.forca and e.troca == 1 and not e.clarao
        assert e.nivel == gl.PULSO_NIVEL
        fim = ini + p.dura + 0.001
        p.tick(fim)
        assert not p.ativo(fim) and 40.0 <= p.proximo - fim <= 120.0


# ---------------------------------------------------------------- o desenho


def test_compor_deterministico_com_lascas_e_linhas():
    a, d = _boneco("#804020"), _boneco("#208040")
    e = gl.Estado(30, 1.0, 1.0, 0.5)
    x, y = mg._np(gl.compor(a, d, e, 7)), mg._np(gl.compor(a, d, e, 7))
    assert (x == y).all()
    assert (x != mg._np(gl.compor(a, d, e, 8))).any()
    assert (x != mg._np(gl.compor(a, d, gl.Estado(32, 1.0, 1.0, 0.5), 7))).any()
    me, mc, md, mb = gl.MARGEM
    assert x.shape == (120 + mc + mb, 60 + me + md, 4)
    for cor in (gl.VERM, gl.VERDE, gl.ROSA, "#804020", "#208040"):
        assert _conta(x, cor) > 0, cor


def test_compor_nas_pontas_e_o_corpo_intacto():
    a, d = _boneco("#804020"), _boneco("#208040")
    me, mc, md, mb = gl.MARGEM
    for troca, alvo in ((0.0, a), (1.0, d)):
        r = mg._np(gl.compor(a, d, gl.Estado(3, 0.0, 0.0, troca), 7))
        assert (r[mc:mc + 120, me:me + 60] == mg._np(alvo)).all()
        assert r[..., 3].sum() == mg._np(alvo)[..., 3].sum()          # nada na margem
    # as lasquinhas pulam da borda para fora: o corpo fica intacto
    r = mg._np(gl.compor(a, d, gl.Estado(3, 0.0, 1.0, 1.0), 7))
    op = mg._np(d)[..., 3] > 0
    assert (r[mc:mc + 120, me:me + 60][op] == mg._np(d)[op]).all()
    assert r[..., 3].sum() > mg._np(d)[..., 3].sum()


def test_lasquinhas_pequenas_e_no_canvas():
    for caixa in ((53, 51, 184, 278), (62, 185, 223, 286)):           # em pé e deitada
        for passo in range(20):
            ls = gl.lascas(caixa, 1.1, 4, passo, 16, 306, 300)
            assert 0 < len(ls) <= 20
            for cor, x, y, lado in ls:
                assert lado in (1, 2) and cor in (gl._VERM, gl._VERDE, gl._CIANO)
                assert 0 <= x <= 306 - 2 and 0 <= y <= 300 - 2
    assert gl.lascas((53, 51, 184, 278), 0.0, 4, 0, 16, 306, 300) == []


def _corrompido(nivel: int, quadros=range(0, 40, 2)) -> tuple[float, float]:
    """(fração de pixels do canvas que mudam, fração das linhas do corpo que mudam), na média."""
    d = _boneco("#208040")
    me, mc, md, mb = gl.MARGEM
    limpo = mg._np(gl.compor(d, d, gl.Estado(0, 0.0), 1))
    px, ln = [], []
    for semente in range(4):
        for q in quadros:
            r = mg._np(gl.compor(d, d, gl.Estado(q, 1.0, nivel=nivel), semente))
            muda = (r != limpo).any(-1)
            px.append(muda.mean())
            ln.append(muda[mc + 10:mc + 110].any(1).mean())
    return float(np.mean(px)), float(np.mean(ln))


def test_o_corpo_todo_glitcha_e_o_nivel_2_mais_que_o_1():
    p1, l1 = _corrompido(1)
    p2, l2 = _corrompido(2)
    assert l1 > 0.5 and l2 > 0.6            # não só as pontas: a maior parte das linhas do corpo falha
    assert p2 > 1.3 * p1                     # o nível 2 é mais forte
    assert set(gl.NIVEIS) == {1, 2} and gl.NIVEL in gl.NIVEIS and gl.PULSO_NIVEL in gl.NIVEIS


def test_separar_canais_vermelho_para_a_esquerda_azul_para_a_direita():
    a = np.zeros((1, 9, 4), np.uint8)
    a[0, 4] = (200, 100, 50, 255)
    r = gl.separar(a, 2)
    assert tuple(r[0, 2]) == (200, 0, 0, 255) and tuple(r[0, 6]) == (0, 0, 50, 255)
    assert tuple(r[0, 4]) == (0, 100, 0, 255)
    assert (gl.separar(a, 0) == a).all()


def test_passo_trava_e_volta_mas_sem_pular_para_frente():
    ps = [gl.passo(q, 9, 0.25) for q in range(400)]
    assert all(q // gl.PASSO_Q - 3 <= p <= q // gl.PASSO_Q for q, p in enumerate(ps))
    assert sum(p < q // gl.PASSO_Q for q, p in enumerate(ps)) > 20      # congela às vezes
    assert [gl.passo(q, 9, 0.0) for q in range(40)] == [q // gl.PASSO_Q for q in range(40)]


# ---------------------------------------------------------------- no ator


def test_visual_do_cyberpunk_e_a_rebecca():
    disponivel, criar = ah.VISUAIS["cyberpunk"]
    assert disponivel() and criar().visual == "rebecca"


def test_ator_troca_em_glitch_dentro_da_caixa_suja(tmp_path):
    at = _ator(tmp_path)
    antes = _pintar(at, 0.0)
    at.trocar_acessorio("cyberpunk", _troca_rb, 0.0)
    assert isinstance(at.magia, gl.MagiaGlitch)
    d = at.rect_dispositivo(1.0)
    viu_lasca = 0
    for i in range(0, 91, 3):
        t = i / 30
        _, prazo = at.tick(t)
        a = _pintar(at, t)
        assert (a == _pintar(at, t)).all()
        viu_lasca = max(viu_lasca, _conta(a, gl.VERM) + _conta(a, gl.VERDE))
        if at.magia is not None:
            assert prazo <= t + mg.QUADROS_S + 1e-6
        r = at.rects()[-1]                                            # base = dispositivo (escala 1)
        ys, xs = np.nonzero(a[..., 3])
        x0, y0 = d.x() - FOLGA, d.y() - FOLGA
        assert r.left() <= xs.min() + x0 and xs.max() + 1 + x0 <= r.right()
        assert r.top() <= ys.min() + y0 and ys.max() + 1 + y0 <= r.bottom()
        if i == 0:
            assert (a == antes).mean() > 0.99                         # não troca seco
    assert viu_lasca > 300
    assert at.magia is None
    fim = _pintar(at, 3.0)
    assert len(at.rects()) == 2 and at.rects()[0].contains(at.rects()[1])   # apaga o que ficou na margem
    at.tick(3.1)
    at.trocar_acessorio(None, None, 4.0)
    assert isinstance(at.magia, gl.MagiaGlitch) and not at.magia.entrando
    assert (_pintar(at, 4.0) == fim).mean() > 0.99
    at.tick(6.0)
    assert at.magia is None and at.acessorio is None
    assert (_pintar(at, 6.0) == antes).all()


def test_ator_glitch_curto_volta_ao_normal_sem_mexer_na_rotina(tmp_path):
    at = _ator(tmp_path)
    assert not at.glitchar(0.0)                                       # sem o visual não há glitch
    at.definir_acessorio("cyberpunk")
    at.definir_visual(_troca_rb)
    at.tick(0.0)
    normal, indice = _pintar(at, 0.0), at.player.indice
    assert at._pulso.proximo >= 40.0
    assert at.glitchar(0.01)
    mudou, prazo = at.tick(0.05)
    assert mudou and prazo <= 0.05 + mg.QUADROS_S + 1e-6
    assert at.player.indice == indice and (_pintar(at, 0.05) != normal).any()
    at.player.tocar("idle", 600.0, pos=0)
    at.tick(0.6)
    assert (_pintar(at, 0.6) == normal).all() and not at._pulso.ativo(0.6)


def test_ator_outros_acessorios_seguem_no_pontilhado(tmp_path):
    for id_ in ("pokemon", "witcher"):
        at = _ator(tmp_path)
        at.trocar_acessorio(id_, _troca_rb, 0.0)
        at.tick(1.0)
        assert type(at.magia) is mg.Magia and at._pulso is None and at._corpo_glitch(1.0) is None
        assert not at.glitchar(1.0)


def test_ator_boca_da_fala_vai_junto_no_glitch(tmp_path, monkeypatch):
    at = _ator(tmp_path)
    boca = QImage(6, 4, QImage.Format.Format_ARGB32_Premultiplied)
    boca.fill(QColor("#0000ff"))
    monkeypatch.setattr(at, "boca_visivel", lambda: (boca, 70, 90))
    at.trocar_acessorio("cyberpunk", _troca_rb, 0.0)
    at.tick(2.9 - 1 / 30)
    assert _conta(_pintar(at, 2.9), "#ff0000") == 24                  # parado: a pintura normal
    a = mg._np(at._corpo_glitch(0.0))
    assert _conta(a, "#0000ff") >= 12                                 # antes da troca, a boca de antes


def test_itens_do_tcham_no_quadro_real(tmp_path):
    at = _ator(tmp_path)
    at.definir_visual(ah.VISUAIS["cyberpunk"][1]())
    at.player.tocar("idle", 0.0, pos=0)
    pts = gl.itens(at.imagem_atual())
    assert len(pts) == 3 and pts[0][0] < pts[1][0] and pts[2][1] > pts[0][1]   # olhos e caveira
    assert gl.itens(_boneco("#808080")) == []
