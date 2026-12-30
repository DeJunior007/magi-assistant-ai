"""A identidade da Ayanami no HUD (frente D do ``specs/pc-leve-ayanami``): o telegrama com o ■, a estação
88.0, a prata-azulada, a última leitura com a hora dela, a página que nunca muda seca e as peças do cartaz."""

from __future__ import annotations

import colorsys
import json
import sys
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QImage, QPainter
from wired import ayanami_marca as AM
from wired import ayanami_pecas as AP
from wired import gym_hoje as G
from wired import radio_dial as RD
from wired import santuario_cartaz as SC
from wired import santuario_layout as L
from wired import santuario_molduras as SM
from wired import santuario_textos as T
from wired import tela_santuario as TS

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_check  # noqa: E402

TREINO = {"dia": "B", "titulo": "Superior", "feito": False, "semana": {"feitos": 2, "planejados": 4},
          "proximo": "Supino reto com barra", "sequencia": 3, "cicloSemana": 3}
LIDA = datetime(2026, 11, 26, 14, 32)
PAPEL = QRect(10, 20, 212, 191)


def _hoje(**k) -> G.Hoje:
    return G.interpretar(json.dumps({**TREINO, **k}).encode())


def _textos(dados: dict, largura: int = 2560) -> list[str]:
    return [r.texto for r in santuario_check.pintar(largura, largura * 9 // 16, dados, False)[1]
            if r.caixa == "radio" and r.tipo == "texto"]


@pytest.fixture(autouse=True)
def _cores_de_sempre():
    yield
    L.definir_cores(None)


# ------------------------------------------------------------------ o telegrama (D17)


def test_o_telegrama_termina_com_o_quadrado_e_nunca_passa_da_coluna():
    assert AM.quebrar("Kernel novo", 14, 5) == ["Kernel novo ■"]
    assert AM.quebrar("Kernel 7.3 sai", 14, 5) == ["Kernel 7.3", "sai ■"]
    assert AM.quebrar("Escalonadores2", 14, 5) == ["Escalonadores2", "■"]
    assert AM.quebrar("Kernel 7.3 sai", 14, 1) == ["Kernel 7.3 s…■"]
    for texto in ("a", "x" * 14, "x" * 90, "palavra " * 40, "Desenvolvedores anunciam continuação"):
        for linhas in (1, 3, 5):
            out = AM.quebrar(texto, 14, linhas)
            assert len(out) <= linhas and out[-1].endswith("■") and max(map(len, out)) <= 14, (texto, out)


def test_palavra_maior_que_a_coluna_parte_com_hifen_sem_perder_letra():
    out = AM.quebrar("Desenvolvedores anunciam", 14, 5)
    assert out == ["Desenvolvedor-", "es anunciam ■"]


@pytest.mark.parametrize("largura", [1920, 2560])
def test_a_noticia_inteira_sai_em_letra_de_maquina_com_a_estacao_no_card(largura):
    ttl = "Kernel 7.3 sai com escalonador novo para jogos"
    dados = {**T.dados_exemplo(), "news": [("16:41", ttl)]}
    textos = _textos(dados, largura)
    assert "88.0" in textos and "NOTÍCIAS 16:41" in textos
    i = textos.index("NOTÍCIAS 16:41")
    corpo = " ".join(textos[i + 1:textos.index("ESTUDOS")])
    assert corpo == ttl.upper() + " ■"  # a manchete como veio, sem nada inventado


@pytest.mark.parametrize("largura", [1920, 2560, 3840])
def test_acentos_e_cedilhas_de_uma_linha_nao_tocam_a_outra(largura):
    dados = {**T.dados_exemplo(), "news": [("16:41", "AÇÇÇÇÇÇÇÇÇÇÇ ÍÍÇÍÍÍÍÍÍÍÍÍ " * 3)]}
    assert santuario_check.conferir(largura, largura * 9 // 16, dados) == []


def test_sem_estacao_no_ar_tambem_e_telegrama():
    textos = _textos({**T.dados_exemplo(), "news": []})
    i = textos.index("NENHUMA")
    assert " ".join(textos[i:i + 3]) == "NENHUMA ESTAÇÃO NO AR ■"


# ------------------------------------------------------------------ a cor (D1)


def test_o_que_e_dela_e_prata_azulado_e_o_vermelho_nao_entra_no_texto():
    for k in L.AYANAMI:
        m, s, _ = colorsys.rgb_to_hsv(*(int(L.PALETA[k][i:i + 2], 16) / 255 for i in (1, 3, 5)))
        assert 0.53 < m < 0.64 and 0.03 < s < 0.25, k  # azul, quase prata
    dados = {**T.dados_exemplo(), "news": [("16:41", "Kernel novo")], "gym": None}
    regs = santuario_check.pintar(2560, 1440, dados, False)[1]
    dela = {L.PALETA[k] for k in L.AYANAMI}
    assert {r.cor for r in regs if r.caixa == "radio" and r.tipo == "texto"} <= dela


@pytest.mark.parametrize("tema", sorted(SM.CORES))
def test_no_tema_de_um_jogo_o_card_fica_nas_cores_do_tema(tema):
    L.definir_cores(SM.cores(tema))
    cx = L.CAIXAS["radio"]
    for dela, do_tema in L.AYANAMI.items():
        assert L.cor(dela, cx) == L.cor(do_tema, cx)


# ---------------------------------------------------------------- a última leitura com a hora (D11, sem rede)


def test_sem_rede_fica_a_ultima_leitura_com_a_hora_dela():
    agora, no_ar = [0.0], [True]

    def fonte(_cfg):
        if not no_ar[0]:
            raise OSError("sem rede")
        return _hoje()

    g = G.Gym(G.Config("agd_x"), fonte=fonte, relogio=lambda: agora[0], parede=lambda: LIDA)
    assert g.ultima() is None and g.consultar()
    assert g.ultima() == G.Leitura(_hoje(), LIDA, True)
    no_ar[0], agora[0] = False, G.VALIDADE_S * 3
    assert not g.consultar()
    assert g.hoje() is None and g.ultima() == G.Leitura(_hoje(), LIDA, False)
    pag = RD.paginas(g.ultima(), (), LIDA.date())["academia"]
    assert pag[0][0] == "ACADEMIA 14:32" and pag[1][0] == "TREINO B HOJE" and pag[-1][0] == "SEM SINAL"


def test_leitura_de_outro_dia_nao_diz_hoje():
    amanha = date(2026, 11, 27)
    assert RD.pagina_academia(_hoje(), LIDA, False, amanha)[1][0] == "TREINO B 26/11"
    assert RD.pagina_academia(_hoje(feito=True), LIDA, False, amanha)[1][0] == "B FEITO 26/11"
    assert RD.pagina_academia(_hoje(dia="R"), LIDA, False, amanha)[1][0] == "DESCANSO 26/11"


def test_visao_geral_que_falha_continua_com_a_antiga_e_guarda_a_hora():
    g = G.Gym(G.Config("agd_x"), fonte_visao=lambda _c: 1 / 0, parede=lambda: LIDA)
    g._visao, g.visao_em = object(), LIDA
    assert not g.consultar_visao()
    assert g.visao_falhou and g.visao() is not None and g.visao_em == LIDA


# ------------------------------------------------------------------ nada muda seco


def test_manchete_nova_na_estacao_no_ar_entra_pela_estatica():
    d = RD.Dial()
    velha, nova = RD.paginas(None, [("16:41", "Um")]), RD.paginas(None, [("16:50", "Dois")])
    d.tick(("noticias",), 0.0, pags=velha)
    d.tick(("noticias",), 5.0, pags=velha)
    sujo, prazo = d.tick(("noticias",), 6.0, pags=nova)
    v = d.mostra(6.1)
    assert sujo and prazo < 6.1 and v.sai == "noticias" and v.antiga == velha["noticias"]
    assert v.agulha == 2.0  # a mesma estação: o ponteiro não anda
    assert d.mostra(6.0 + RD.TROCA_DUR * 0.5).estatica == 1.0
    assert d.mostra(6.0 + RD.TROCA_DUR + 0.01).faiscas is not None
    _, prazo = d.tick(("noticias",), 8.0, pags=nova)
    assert d.mostra(8.0).estatica == 0.0 and prazo == float("inf")  # parou: não pede quadro
    d.tick(("noticias",), 9.0, quieto=True, pags=velha)
    assert d.mostra(9.0).estatica == 0.0  # com jogo aberto, direto


def test_a_ultima_estacao_sai_do_ar_pela_estatica():
    d = RD.Dial()
    pags = RD.paginas(None, [("16:41", "Um")])
    d.tick(("noticias",), 0.0, pags=pags)
    d.tick((), 5.0)
    v = d.mostra(5.1)
    assert v.atual is None and v.antiga == pags["noticias"] and 0 < v.alfa_sai < 1
    assert d.mostra(5.0 + RD.TROCA_DUR * 0.5).estatica == 1.0
    _, prazo = d.tick((), 7.0)
    assert d.mostra(7.0) == RD.parado(()) and prazo == float("inf")
    dados = {**T.dados_exemplo(), "radio_paginas": {}}
    for t in (5.1, 5.3, 5.5):
        assert santuario_check.conferir(2560, 1440, {**dados, "radio_vis": d.mostra(t)}) == []


# ------------------------------------------------------------------ as peças do cartaz (D14 a D16)


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_SANTUARIO_DIR", str(tmp_path))
    (tmp_path / "ayanami").mkdir()
    return tmp_path / "ayanami"


def _arte(pasta: Path, nome: str, cor: str = "#c02030") -> None:
    img = QImage(40, 40, QImage.Format.Format_ARGB32)
    img.fill(QColor(cor))
    assert img.save(str(pasta / f"{nome}.png"))


def _pintado(pecas: AP.Pecas) -> np.ndarray:
    img = QImage(260, 240, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    pecas.pintar(p, PAPEL, 1.0)
    p.end()
    return np.frombuffer(img.constBits(), np.uint8).reshape(240, 260, 4)[..., 3].copy() > 0


def test_sem_a_imagem_nada_muda(pasta):
    pecas = AP.Pecas()
    pecas.lacre, pecas.chaves, pecas.plantao = True, (False, True), True
    assert pecas.tick(0.0, PAPEL) == (False, float("inf"))
    assert not _pintado(pecas).any()


def test_so_com_a_imagem_e_sem_o_dado_nada_aparece(pasta):
    for nome in ("lacre", "chave", "chave-alerta", "lanterna", "lanterna-acesa"):
        _arte(pasta, nome)
    pecas = AP.Pecas()
    assert pecas.tick(0.0, PAPEL) == (False, float("inf")) and not _pintado(pecas).any()


def test_a_peca_entra_aos_poucos_no_lugar_dela_e_para(pasta):
    _arte(pasta, "lacre")
    pecas = AP.Pecas()
    pecas.lacre = True
    sujo, prazo = pecas.tick(0.0, PAPEL)
    lugar = AP.LACRE.translated(PAPEL.topLeft())
    assert sujo and prazo == pytest.approx(AP.PASSO_S)
    parcial = _pintado(pecas).sum()
    assert 0 < parcial < lugar.width() * lugar.height()
    pecas.tick(5.0, PAPEL)
    assert pecas.tick(5.1, PAPEL) == (False, float("inf"))
    a = _pintado(pecas)
    ys, xs = np.nonzero(a)
    assert QRect(xs.min(), ys.min(), np.ptp(xs) + 1, np.ptp(ys) + 1) == lugar
    pecas.lacre = False
    pecas.tick(6.0, PAPEL)
    pecas.tick(9.0, PAPEL)
    assert not _pintado(pecas).any()


def test_a_chave_do_alerta_usa_a_outra_imagem(pasta):
    _arte(pasta, "chave")
    _arte(pasta, "chave-alerta")
    pecas = AP.Pecas()
    pecas.chaves = (False, True)
    pecas.tick(0.0, PAPEL, quieto=True)
    assert [p[0] for p in pecas._postas] == ["chave", "chave-alerta"]


def test_todas_as_pecas_cabem_no_papel():
    papel = QRect(0, 0, 212, 191)
    ultima = AP.CHAVE.translated(AP.CHAVE_PASSO * (AP.MAX_CHAVES - 1), 0)
    assert all(papel.contains(r) for r in (AP.LACRE, AP.CHAVE, ultima, AP.LANTERNA))


def test_a_tela_assina_com_estacao_no_ar_e_nao_inventa_vigia_nem_plantao():
    t = TS.TelaSantuario()
    snap = T.snapshot({**T.dados_exemplo(), "news": []})
    t._radio_tick(snap, 0.0, True)
    assert isinstance(t.cartaz, SC.Cartaz) and t.cartaz.pecas.lacre is False
    snap.news = [("16:41", "Kernel novo")]
    t._radio_tick(snap, 1.0, True)
    assert t.cartaz.pecas.lacre is True
    assert t.cartaz.pecas.chaves is None and t.cartaz.pecas.plantao is None
