"""Cartão Noturno no overlay (``tela_cartao.CartaoVivo``, estilo ``cartao``): recomposto em 576×287
(2 × 2,5 px por célula), o
quarto pela hora o dia todo, ela sentada acordada e deitada dormindo com a gata, placa do estado real,
lanterna, galhos e pétalas vivos, e o remendo pixel-idêntico ao cartão refeito."""

from __future__ import annotations

import random
from datetime import datetime, timedelta

import numpy as np
import pytest
from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QImage, QPainter
from wired import tela_base as tb
from wired import tela_cartao

TARDE = datetime(2026, 11, 9, 15, 3)
MEIA_NOITE = datetime(2026, 11, 10, 0, 5)

pytestmark = pytest.mark.skipif(not tb.ok("cartao"), reason="sem a arte das telas")


class _Relogio(datetime):
    """O relógio do estado dela: a última hora pintada. A cena daqui não tem ``fonte_estado`` e usaria a hora
    do computador: o resultado mudaria conforme o horário em que o teste roda."""

    hora = MEIA_NOITE

    @classmethod
    def now(cls, tz=None):
        return cls.hora


@pytest.fixture(autouse=True)
def _relogio_parado(monkeypatch):
    monkeypatch.setattr(_Relogio, "hora", MEIA_NOITE)
    monkeypatch.setattr(tb, "datetime", _Relogio)


def criar(clk, when=MEIA_NOITE, estado="sleeping", largura=576):
    _Relogio.hora = when
    v = tela_cartao.criar_vivo(random.Random(11), relogio=lambda: clk[0], largura=largura)
    assert v is not None
    v.magui = estado
    v.atualizar(when, clk[0])
    return v


def _alfa(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format.Format_ARGB32)
    a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())
    return a[:, : img.width() * 4].reshape(img.height(), img.width(), 4)[..., 3].copy()


def test_tamanho_fixo_e_fundo_transparente_fora_da_arte():
    v = criar([1000.0])
    img = v.imagem()
    assert (img.width(), img.height()) == tela_cartao.TAMANHO_OVERLAY == (576, 287)
    a = _alfa(img)
    assert a[0, 0] == 0 and a[286, 0] == 0 and a[286, 575] == 0  # cantos fora da moldura
    assert a[150, 288] == 255  # o quarto é opaco


def test_celula_2_por_2_e_meio_sem_interpolar():
    """Colunas de 2 px e linhas alternando 2 e 3 px (a proporção 1 : 1,25 da arte), num padrão fixo."""
    g = criar([1000.0]).c.grade
    assert [g.x(i + 1) - g.x(i) for i in range(6)] == [2] * 6
    assert [g.y(j + 1) - g.y(j) for j in range(6)] == [2, 3, 2, 3, 2, 3]
    assert g.y(115) == 287


def test_recomposicao_moldura_e_placas():
    c = criar([1000.0]).c
    n = c.cam.np
    w, h = tela_cartao.OV_CELULAS
    assert all(a.shape[:2] == (h, w) for a in n.values())
    mo = n["moldura"][..., 3] > 0
    meio = w // 2
    assert mo[h - 4:, meio - 3:meio + 4].any()  # o losango de baixo no meio novo
    assert mo[:, 0:12].any() and mo[:, w - 12:].any()  # os dois cantos
    pt, pe = (c.cam.meta["textos"][k]["placa"] for k in ("placa_titulo", "placa_estado"))
    assert pt[2] < pe[0]  # título à esquerda, estado à direita, sem se cruzar
    assert (n["placa_titulo"][..., 3] > 0).any() and (n["placa_estado"][..., 3] > 0).any()


def test_estado_dela_atores_e_placa():
    clk = [1000.0]
    v = criar(clk, MEIA_NOITE, "listening")
    c = v.c
    assert (c.condessa.tag, c.gata.tag, c.texto_estado) == ("sentada", "gato-deitado", "OUVINDO")
    assert c.condessa.kx == 1 and c.condessa.folha.w > 150  # a folha original, em k = 1
    rs = v.estado("sleeping")  # à noite, dormindo de verdade: deita, a gata dorme junto
    assert (c.condessa.tag, c.gata.tag, c.texto_estado) == ("dormindo-deitada", "gato-dormindo", "DORMINDO")
    placa = c.cel(c.cam.meta["textos"]["placa_estado"]["placa"])
    assert rs and any(r.intersects(placa) for r in rs)
    assert all(r.width() < 576 for r in rs)  # nunca o cartão inteiro
    v2 = criar([1000.0], TARDE, "speaking")
    assert (v2.c.condessa.tag, v2.c.gata.tag, v2.c.texto_estado) == ("sentada", "gato-sentado", "FALANDO")


def test_parada_de_dia_fica_sentada_e_cochila_a_tarde():
    """O cochilo vem da rotina (``condessa_estado.cochilo_da_faixa``): neste dia há um às 15:26:14, 98 s."""
    clk = [1000.0]
    antes = datetime(2026, 11, 9, 15, 26, 5)
    v = criar(clk, antes, "sleeping")
    c = v.c
    assert (c.condessa.tag, c.texto_estado, c.zz_n) == ("sentada", "ACORDADA", 0)
    vistos, rects = [], []
    for k in range(600):
        clk[0] += 0.25
        _Relogio.hora = antes + timedelta(seconds=(k + 1) / 4)
        rs, _ = v.tick(clk[0])
        rects += rs
        vistos.append((c.condessa.tag, c.texto_estado))
    assert ("cochilar", "COCHILANDO") in vistos and vistos[-1] == ("sentada", "ACORDADA")
    assert "dormindo-deitada" not in {t for t, _ in vistos} and c.zz_n == 0
    placa = c.cel(c.cam.meta["textos"]["placa_estado"]["placa"])
    assert any(r.intersects(placa) for r in rects)


@pytest.mark.parametrize("tag", ["sentada", "dormindo-deitada"])
def test_atores_no_chao_e_fora_das_placas(tag):
    v = criar([1000.0], MEIA_NOITE, "sleeping" if tag != "sentada" else "listening")
    c = v.c
    placas = [c.cel(c.cam.meta["textos"][n]["placa"]) for n in ("placa_titulo", "placa_estado")]
    for ator in (c.condessa, c.gata):
        f, k = ator.folha, ator.kx
        for i in range(len(f.tags[ator.tag])):
            img, off = f.imagem(ator.tag, i, k, k)
            pos = ator.rect().topLeft() + off
            a = _alfa(img)
            ys, xs = np.nonzero(a)
            pts = {(int(x) + pos.x(), int(y) + pos.y()) for x, y in zip(xs, ys, strict=True)}
            for pl in placas:
                assert not any(pl.contains(*p) for p in pts), (ator.tag, i)
            assert max(y for _, y in pts) < c.grade.y(101)  # pés no chão, acima da moldura de baixo
            assert min(y for _, y in pts) >= c.grade.y(16)  # abaixo da borda de cima (cabe no teto)


def test_quarto_segue_a_hora_o_dia_todo():
    dia = criar([1000.0], TARDE).c
    noite = criar([1000.0], MEIA_NOITE).c
    imgs = {id(o.img) for o in dia.ops()}
    assert id(dia.dev["lanterna_apagada"][0]) in imgs and not dia.fase.lua
    imgs = {id(o.img) for o in noite.ops()}
    assert id(noite.dev["lanterna"][0]) in imgs and noite.fase.lua
    assert any(id(noite.dev[f"brilho{i}"][0]) in imgs for i in range(3))


def test_lanterna_respira_e_tremula_a_noite():
    clk = [1000.0]
    v = criar(clk)
    vistos = set()
    for _ in range(400):
        clk[0] += 0.05
        v.tick(clk[0])
        vistos.add((v.c.brilho, v.c.fraca))
    assert {b for b, _ in vistos} == {1, 2} and any(f for _, f in vistos)


@pytest.mark.parametrize("largura", [576, 900])
def test_rajada_mexe_galhos_e_petalas_e_o_remendo_e_identico(largura):
    clk = [1000.0]
    v = criar(clk, largura=largura)
    c = v.c
    c.vento.rajadas = [tb.Rajada(1002.0, 1.0, 1.2, 3.0, 2.2)]
    galhos, petalas = set(), set()
    prazo = clk[0]
    while clk[0] < 1060.0:
        clk[0] = prazo
        antes = v.imagem().copy()
        rects, prazo = v.tick(clk[0])
        assert prazo > clk[0]
        a = antes.copy()
        p = QPainter(a)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        for r in rects:
            p.drawImage(r, v.imagem(), r)
        p.end()
        assert a == v.imagem()  # nada mudou fora dos retângulos devolvidos
        galhos |= {b.niveis[0] for b in c.balancos.values()}
        petalas |= {tuple(x) for x in c.pet}
    assert galhos >= {-1, 1}  # ±1 célula
    assert len(petalas) > len(c.petalas)  # alguma pétala saiu do lugar
    remendada = v.imagem().copy()
    v._compor([v.imagem().rect()])
    assert remendada == v.imagem()


def test_zz_so_dormindo():
    clk = [1000.0]
    v = criar(clk)
    vistos = []
    for _ in range(40):
        clk[0] += 0.3
        v.tick(clk[0])
        vistos.append(v.c.zz_n)
    assert set(vistos) == {0, 1, 2, 3}
    v.estado("listening")
    assert v.c.zz_n == 0


def test_hora_nova_refaz_so_quando_o_degrau_muda():
    clk = [1000.0]
    v = criar(clk, TARDE)
    assert v.atualizar(TARDE.replace(minute=4), clk[0]) == []  # mesmo degrau
    assert v.atualizar(MEIA_NOITE, clk[0]) == [QRect(0, 0, 576, 287)]


@pytest.mark.parametrize("largura", [288, 360, 900, 1152])
def test_tamanho_livre_mantem_a_proporcao(largura):
    v = criar([1000.0], largura=largura)
    img = v.imagem()
    assert img.width() == largura and abs(img.height() - largura * 287 / 576) <= 1.0
    g = v.c.grade
    larg = {g.x(i + 1) - g.x(i) for i in range(288)}
    alt = {g.y(j + 1) - g.y(j) for j in range(115)}
    assert max(larg) - min(larg) <= 1 and max(alt) - min(alt) <= 1  # blocos inteiros arredondados
    assert abs(v.c.condessa.kx - largura / 576) < 1e-9  # os atores na mesma escala


def _cores(img: QImage, fora: list[QRect]) -> set[int]:
    img = img.convertToFormat(QImage.Format.Format_ARGB32)
    a = np.frombuffer(img.constBits(), np.uint32, count=img.width() * img.height()).reshape(
        img.height(), img.width()).copy()
    for r in fora:
        a[r.top():r.bottom() + 1, r.left():r.right() + 1] = 0
    return set(np.unique(a).tolist())


def test_outro_tamanho_nao_cria_cor_nova():
    """Ampliar/reduzir é só repetir/pular pixels: camada por camada (a luz já aplicada), nenhuma cor nova. O
    cartão pronto não serve de prova: em outro tamanho aparece um pedaço de parede que o ator tapava."""
    cores = []
    for largura in (576, 900, 360):
        v = criar([1000.0], largura=largura)
        cores.append([_cores(o.img, []) for o in v.c.ops()])
    assert len(cores[0]) == len(cores[1]) == len(cores[2])
    for base, maior, menor in zip(*cores, strict=True):
        assert maior <= base and menor <= base


def test_redimensionar_refaz_so_quando_muda():
    v = criar([1000.0])
    assert v.redimensionar(576) is False
    assert v.redimensionar(700) is True and v.imagem().width() == 700


# ---------------------------------------------------------------- trabalho repetido (contagem, não tempo)


def _andar(v, clk, seg):
    fim = clk[0] + seg
    while clk[0] < fim:
        _, prazo = v.tick(clk[0])
        clk[0] = max(prazo, clk[0] + 0.005) + 0.0002


def test_o_quadro_que_volta_nao_e_refeito(monkeypatch):
    """O laço dela dormindo × os níveis da chama não cabe no cache aberto: o que saiu volta do comprimido."""
    clk = [100.0]
    v = criar(clk)
    folha = v.c.condessa.folha
    monkeypatch.setattr(folha, "CACHE_MB", 1)  # aperta: quase tudo sai do cache aberto
    pedidos, feitos = set(), []
    pronta, montar = folha.pronta, folha._montar
    monkeypatch.setattr(folha, "_montar", lambda *a: feitos.append(1) or montar(*a))

    def conta(q, k, boca=0, cabelo=-1, luz=None, iluminar=None):
        pedidos.add((folha.chave(q), boca, cabelo, luz))
        return pronta(q, k, boca, cabelo, luz, iluminar)

    monkeypatch.setattr(folha, "pronta", conta)
    _andar(v, clk, 90)
    assert len(pedidos) > 60  # passou bem do que cabe aberto
    assert len(feitos) <= len(pedidos)  # cada quadro × luz é montado uma vez só


def test_quadro_reaberto_e_igual_ao_original(monkeypatch):
    clk = [100.0]
    v = criar(clk)
    a, folha = v.c.condessa, v.c.condessa.folha
    folha._prontos.clear()
    folha._guardados.clear()
    folha._bytes = folha._bytes_z = 0
    pede = (a.q, a.kx, 0, a.cabelo, a.luz, a.iluminar)
    img, pos = folha.pronta(*pede)
    monkeypatch.setattr(folha, "CACHE_MB", 0)
    folha.pronta(a.q, a.kx, 0, -1, a.luz, a.iluminar)  # empurra o primeiro para o comprimido
    monkeypatch.setattr(folha, "_montar", lambda *_: pytest.fail("refez o quadro"))
    de_novo, pos2 = folha.pronta(*pede)
    assert de_novo is not img and de_novo == img and pos2 == pos


def test_compor_do_cartao_e_o_da_base():
    clk = [100.0]
    v = criar(clk)
    _andar(v, clk, 5)
    outra = QImage(v.size, QImage.Format.Format_ARGB32_Premultiplied)
    outra.fill(0)
    p = QPainter(outra)
    tb.compor(p, outra.rect(), QColor(v.c.FUNDO), v.c.ops() + v._textos())
    p.end()
    assert outra == v.imagem()


def test_o_retangulo_de_cada_copia_e_calculado_uma_vez(monkeypatch):
    clk = [100.0]
    v = criar(clk)
    _andar(v, clk, 20)
    contas, rect = [], tb.Op.rect
    monkeypatch.setattr(tb.Op, "rect", lambda o: contas.append(1) or rect(o))
    monkeypatch.setattr(v, "_rects", tela_cartao.Rects())
    n = len(v._ops)
    _andar(v, clk, 10)
    assert len(contas) < 10 * n  # antes: todas as cópias, a cada retângulo repintado (~200 por 10 s)


def test_o_cabelo_nao_acorda_o_cartao_antes_da_hora():
    """Quem acorda no meio (a chama, uma pétala) não encurta o prazo do cabelo: ele muda na hora dele."""
    clk = [100.0]
    v = criar(clk)
    a = v.c.condessa
    _andar(v, clk, 3)
    mono = clk[0]
    for _ in range(200):  # até o cabelo mudar com o próximo passo a mais de 80 ms
        antes = a.cabelo
        _, prazo = a.tick(mono)
        if a.cabelo != antes and prazo - mono > 0.09:
            break
        mono = prazo + 0.0002
    else:
        pytest.fail("o cabelo não mudou")
    assert a.tick(mono + 0.03)[1] == pytest.approx(prazo, abs=1e-6)


def test_o_miudo_pega_carona_no_passo_dela():
    """Pétala, cisco e chama não acordam o cartão sozinhos se ela (ou a gata) anda logo depois; sem passo
    delas por perto, eles andam na hora."""
    clk = [100.0]
    v = criar(clk)
    c = v.c
    _andar(v, clk, 3)
    mono = clk[0]
    c._tick_overlay = lambda m: (m + 0.06, m + 0.02)
    assert c.tick(mono)[1] == pytest.approx(mono + 0.06)
    c._tick_overlay = lambda m: (m + 0.5, m + 0.005)
    assert c.tick(mono)[1] == pytest.approx(mono + 0.005)
