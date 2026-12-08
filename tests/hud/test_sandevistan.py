"""O rastro Sandevistan (``wired.sandevistan``, 2026-12-06): mapa de tons, tabela de cores, o ``Rastro``, o
cache
Indexed8 e o sorteio. Desenho sintético; nada de arte de jogo."""
from __future__ import annotations

import random

import numpy as np
import pytest
from PySide6.QtCore import QRect
from PySide6.QtGui import QImage, QPainter
from wired import sandevistan as sv


def boneco(w=40, h=60):
    """Um retângulo claro com contorno escuro, um traço escuro no meio e uma faixa escura grande (a meia)."""
    a = np.zeros((h, w, 4), np.uint8)
    a[5:55, 8:32] = (200, 190, 180, 255)  # corpo claro
    a[30:55, 8:32] = (30, 25, 35, 255)  # meia: escura e grande (não é traço)
    a[5:55, 8] = a[5:55, 31] = (5, 5, 5, 255)  # contorno
    a[5, 8:32] = a[54, 8:32] = (5, 5, 5, 255)
    a[15, 12:28] = (10, 10, 10, 255)  # traço escuro de dentro, cercado de claro
    return a


def tons(m):
    return m % sv.N_TONS


def test_indices_tons_e_transparente():
    a = boneco()
    t = tons(sv.indices(a))
    assert (t[a[..., 3] == 0] == sv.TRANSP).all()
    assert t[5, 20] == sv.LINHA and t[30, 8] == sv.LINHA  # contorno de fora
    assert t[15, 20] == sv.LINHA  # traço escuro de dentro vira o tom claro
    # a área escura grande fica sombra (não linha)
    assert t[40, 20] == sv.SOMBRA
    assert t[10, 20] == sv.LUZ


def test_indices_bayer_embutido():
    m = sv.indices(boneco())
    b = m // sv.N_TONS
    assert b.max() <= 15
    assert b[10, 20] == sv.BAYER4[10 % 4, 20 % 4]


def test_tabela_niveis():
    cheia = sv.tabela(186, 0)
    assert len(cheia) == sv.N_TONS * sv.N_NIVEIS
    assert all(cheia[sv.N_TONS * b] == 0 for b in range(16))  # o transparente continua transparente
    assert all(cheia[t] >> 24 == 0xFF for t in (sv.LINHA, sv.LUZ, sv.BASE, sv.SOMBRA))
    assert all(v == 0 for v in sv.tabela(186, 16))  # sumiu
    meio = sv.tabela(186, 8)
    assert meio[sv.LUZ + sv.N_TONS * 7] == 0 and meio[sv.LUZ + sv.N_TONS * 8] != 0
    # a linha é a mais clara da rampa
    lin, luz, base, som = sv.paleta(186)
    assert sum(lin) > sum(luz) > sum(base) > sum(som)


def test_matiz_gira_no_estilo_b():
    hs = {round(sv.matiz(sv.ESTILO_B, t)) for t in range(0, 1900, 100)}
    assert len(hs) > 8
    assert sv.matiz(sv.ESTILO_NEON, 0) == sv.matiz(sv.ESTILO_NEON, 777) == 186.0


def test_ativo_so_com_a_roupa_do_cyberpunk():
    assert sv.ativo("cyberpunk", object())
    assert not sv.ativo("cyberpunk", None)  # sem o visual vestido
    assert not sv.ativo("witcher", object())  # roupa de outro jogo
    assert not sv.ativo(None, None)


def test_sorteio_chance_e_ida_curta():
    rng = random.Random(7)
    assert not any(sv.sortear(99, 100, rng) for _ in range(500))  # menos de um ciclo: nunca
    n = sum(sv.sortear(-400, 100, rng) for _ in range(4000))  # a direção não importa
    assert 0.21 < n / 4000 < 0.29  # CHANCE = 1/4
    assert sv.CHANCE == 0.25
    assert not sv.sortear(500, 0, rng)
    assert all(sv.sortear(500, 100, rng, chance=1.0) for _ in range(20))


def test_rastro_limite_e_ordem():
    r = sv.Rastro(sv.ESTILO)
    a = boneco()
    for i in range(30):
        r.semear(i * 55.0, ("q", i % 4), lambda: a, 100 - i * 6, 10)
    assert len(r.copias) == sv.ESTILO.vida
    assert r.mapas.calculados == 4  # um mapa por quadro distinto
    vis = r.visiveis(30 * 55.0)
    niveis = [nv for _c, nv in vis]
    assert niveis[-1] == 0  # a mais nova inteira
    assert niveis == sorted(niveis, reverse=True)  # as mais velhas desbotando
    # da mais velha para a mais nova
    assert [c.x for c, _ in vis] == sorted([c.x for c, _ in vis], reverse=True)


def test_rastro_desliga_da_mais_velha_para_a_mais_nova():
    r = sv.Rastro(sv.ESTILO)
    a = boneco()
    for i in range(12):
        r.semear(i * 55.0, i, lambda: a, i * 6, 0)
    t0 = 12 * 55.0
    r.desligar(t0)
    r.semear(t0 + 10, 99, lambda: a, 0, 0)  # desligado: não nasce mais
    assert len(r.copias) == 12
    meio = r.visiveis(t0 + 200)
    assert meio and meio[0][0].chave != 0  # as mais velhas já foram
    fim = t0 + 12 * sv.SOME_MS + sv.SOME_DUR + 1
    assert r.acabou(fim) and not r.acabou(t0 + 100)


def test_tcham_fases():
    r = sv.Rastro(sv.ESTILO)
    assert r.tcham(0) == 0
    r.semear(1000, 0, boneco, 0, 0)
    assert [r.tcham(1000 + d) for d in (0, 40, 80, 120)] == [1, 2, 3, 0]
    n = sv.Rastro(sv.ESTILO_NEON)
    n.semear(0, 0, boneco, 0, 0)
    assert n.tcham(0) == 0
    a = boneco()
    assert (sv.clarao(a, 186, 1)[..., 3] > 0).sum() == (a[..., 3] > 0).sum()
    anel = sv.clarao(a, 186, 2)[..., 3] > 0
    assert anel.any() and not (anel & (a[..., 3] > 0)).any()


def test_cache_indexed8_lru_e_espelho():
    m = sv.Mapas(limite=3)
    a = boneco()
    im = m.pegar("a", lambda: a)
    assert im.format() == QImage.Format.Format_Indexed8 and im.sizeInBytes() == a.shape[0] * a.shape[1]
    m.pegar("a", lambda: pytest.fail("não recalcula"))
    e = m.pegar("a", lambda: a, espelho=True)
    assert e.pixelIndex(0, 30) == im.pixelIndex(a.shape[1] - 1, 30) and e.pixelIndex(8, 30) != 0
    for k in "bcd":
        m.pegar(k, lambda: a)
    assert len(m) == 3 and m.ja("a") is None
    # 24 quadros do tamanho da folha cabem em ~1 MB
    g = sv.Mapas()
    q = np.zeros((260, 158, 4), np.uint8)
    q[20:250, 30:120] = (120, 100, 90, 255)
    for i in range(24):
        g.pegar(i, lambda: q)
    assert g.bytes <= 24 * 160 * 260 < 1_100_000  # linhas de 158 alinhadas a 160 bytes


def test_cache_aceita_qimage():
    a = boneco()
    qi = QImage(a.tobytes(), a.shape[1], a.shape[0], a.shape[1] * 4, QImage.Format.Format_RGBA8888).copy()
    qi = qi.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    im = sv.Mapas().pegar(0, lambda: qi)
    bruto = np.frombuffer(im.constBits(), np.uint8, count=im.sizeInBytes()).reshape(im.height(), -1)
    assert (bruto[:, :a.shape[1]] == sv.indices(a)).all()


def test_pintar_no_qpainter():
    r = sv.Rastro(sv.ESTILO_NEON)
    a = boneco()
    r.semear(0, "q", lambda: a, 0, 0)
    tela = QImage(200, 200, QImage.Format.Format_ARGB32_Premultiplied)
    tela.fill(0)
    p = QPainter(tela)
    r.pintar(p, 0, lambda c, im: QRect(int(c.x) + 10, int(c.y) + 20, im.width() * 2, im.height() * 2))
    p.end()
    lin = sv.paleta(186)[0]
    c = tela.pixelColor(10 + 20 * 2, 20 + 5 * 2)  # o contorno de cima, escalado 2×
    assert (c.red(), c.green(), c.blue(), c.alpha()) == (*lin, 255)
    assert tela.pixelColor(5, 5).alpha() == 0  # fora: nada
    assert tela.pixelColor(10 + 2 * 2, 20 + 30 * 2).alpha() == 0  # o transparente do quadro: nada


# ------------------------------------------------------------------ F2a (2026-12-06 noite)


def test_estilo_f2a():
    e = sv.ESTILO
    assert (e.vida, e.passo_px, e.acelera, e.n_novas) == (20, 7, 3.0, 3)
    assert e.gradiente == (186.0, 215.0, 290.0, 318.0, 330.0) and e.brilho == (0.70, 1.0)
    assert e.anel and e.linha_forte and e.clarao_forte
    assert sv.ESTILO_NEON.acelera == 1.0 and not sv.ESTILO_NEON.anel and sv.ESTILO_NEON.gradiente is None


def test_mapa_com_anel():
    a = boneco()
    m = sv.indices(a, anel=True)
    t = m % sv.N_TONS_ANEL
    al = a[..., 3] > 0
    assert (t[al] != sv.ANEL).all() and (t[al] != sv.TRANSP).all()
    assert t[30, 7] == sv.ANEL and t[30, 32] == sv.ANEL and t[4, 20] == sv.ANEL  # 1 px por fora
    assert t[30, 6] == sv.TRANSP and t[0, 0] == sv.TRANSP  # só 1 px
    assert t[15, 20] == sv.LINHA and t[40, 20] == sv.SOMBRA  # os tons de antes
    assert m.max() < sv.N_TONS_ANEL * sv.N_NIVEIS
    b = np.zeros((10, 10, 4), np.uint8)
    b[:, 0] = (200, 200, 200, 255)  # na borda: sem dar a volta
    assert ((sv.indices(b, anel=True) % sv.N_TONS_ANEL)[:, 9] == 0).all()


def _rgb(v):
    return (v >> 16) & 255, (v >> 8) & 255, v & 255


def test_degrade_suave_pela_idade_e_em_cache():
    e = sv.ESTILO
    assert sv.cor_da_idade(e, 0) == (330.0, 1.0)  # a mais nova: rosa-choque
    h19, b19 = sv.cor_da_idade(e, 19)
    assert round(h19) == 186 and b19 == pytest.approx(0.70)  # a mais velha: ciano, 70 %
    hs = [sv.cor_da_idade(e, i)[0] for i in range(19, -1, -1)]
    passos = [b - a for a, b in zip(hs, hs[1:], strict=False)]
    assert all(0 < d < 20 for d in passos)  # sem degrau (o maior: ~16°)
    t = sv.tabela_copia(e, 5, 0)
    assert len(t) == sv.N_TONS_ANEL * sv.N_NIVEIS and t is sv.tabela_copia(e, 5, 0)  # em cache
    luz = sv.paleta(sv.cor_da_idade(e, 0)[0], True)[sv.LUZ - 1]
    lin = sv.paleta(sv.cor_da_idade(e, 5)[0], True, sv.cor_da_idade(e, 5)[1])[0]
    assert _rgb(sv.tabela_copia(e, 0, 0)[sv.ANEL]) == luz  # as novas: anel aceso
    assert _rgb(t[sv.ANEL]) == lin  # as outras: no tom de linha
    assert sum(_rgb(sv.tabela_copia(e, 19, 0)[sv.BASE])) < sum(_rgb(sv.tabela_copia(e, 0, 0)[sv.BASE]))
    assert all(v == 0 for v in sv.tabela_copia(e, 0, 16))


def test_copias_do_meio_do_passo():
    r = sv.Rastro(sv.ESTILO)
    a, b = boneco(), boneco()
    r.semear_caminho(0, (("q", 0), lambda: a, 100.0, 10.0), (("q", 1), lambda: b, 86.0, 10.0), 14)
    assert [(c.chave, c.x) for c in r.copias] == [(("q", 0), 100.0), (("q", 1), 93.0)]  # uma a cada 7 px
    r.semear_caminho(40, (("q", 1), lambda: b, 86.0, 10.0), (("q", 0), lambda: a, 65.0, 10.0), -21)
    assert [c.x for c in r.copias[2:]] == [86.0, 79.0, 72.0]
    n = sv.Rastro(sv.ESTILO_NEON)  # sem passo: só o quadro
    n.semear_caminho(0, (0, lambda: a, 0.0, 0.0), (1, lambda: b, 30.0, 0.0), 30)
    assert len(n.copias) == 1


def test_clarao_forte():
    a = boneco()
    al = a[..., 3] > 0
    f1 = sv.clarao(a, 330, 1, forte=True)
    assert (f1[al][:, :3] == 255).all() and (f1[..., 3] > 0)[~al].any()  # branca + o anel de 1 px
    f2 = sv.clarao(a, 330, 2, forte=True)
    lin = sv.paleta(330, True)[0]
    assert tuple(f2[20, 20, :3]) == lin and f2[30, 6, 3] > 0  # no tom de linha, anel de 2
    f3 = sv.clarao(a, 330, 3, forte=True)
    assert not (f3[..., 3] > 0)[al].any()  # só o anel, ela por baixo
    anel = (f3[..., 3] > 0)
    assert 0 < anel.sum() < (sv._cresce(al, 3) & ~al).sum()  # pontilhado
    assert not sv.clarao(a, 330, 0, forte=True).any()


def test_pintar_f2a_com_anel():
    r = sv.Rastro(sv.ESTILO)
    a = boneco()
    r.semear(0, "q", lambda: a, 0, 0)
    tela = QImage(200, 200, QImage.Format.Format_ARGB32_Premultiplied)
    tela.fill(0)
    p = QPainter(tela)
    r.pintar(p, 0, lambda c, im: QRect(10, 20, im.width() * 2, im.height() * 2))
    p.end()
    luz = sv.paleta(330, True)[sv.LUZ - 1]  # a única é a mais nova
    c = tela.pixelColor(10 + 7 * 2, 20 + 30 * 2)  # o anel, 1 px por fora
    assert (c.red(), c.green(), c.blue(), c.alpha()) == (*luz, 255)
    assert r.cor(0) == 330.0
