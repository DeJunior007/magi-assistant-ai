"""Camadas animadas do fundo (``santuario_animados``): a leitura do ``tema.toml``, a conferência, cada tipo
(nadar, voo, telão), o relógio, os sujos, a pintura entre o céu e o quarto e a ligação na tela. Arte
inventada, gerada aqui."""

from __future__ import annotations

import dataclasses
import json
import math
import tomllib
from types import SimpleNamespace

import numpy as np
import pytest
from PySide6.QtCore import QRect, QSize
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPixmap
from wired import santuario
from wired import santuario_animados as sa
from wired import santuario_pecas as pc
from wired import santuario_pontos as sp

C = 3


@pytest.fixture(scope="module", autouse=True)
def _app():
    return QGuiApplication.instance() or QGuiApplication([])


def _png(caminho, w_cel, h_cel, cor=(200, 40, 220), quadros=1, opaco=False):
    """Um sprite inventado na grade de 3 px: um retângulo de cor com uma faixa clara (cada quadro com a faixa
    noutro lugar)."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    g = np.zeros((h_cel, w_cel * quadros, 4), np.uint8)
    for q in range(quadros):
        x0 = q * w_cel
        g[1:-1, x0 + 1:x0 + w_cel - 1] = (*cor, 255)
        g[1 + q % max(1, h_cel - 2), x0 + 1:x0 + w_cel - 1] = (255, 255, 255, 255)
        if opaco:
            g[:, x0:x0 + w_cel, 3] = 255
    a = np.ascontiguousarray(np.repeat(np.repeat(g, C, 0), C, 1))
    img = QImage(a.data, a.shape[1], a.shape[0], a.shape[1] * 4, QImage.Format.Format_RGBA8888)
    assert img.save(str(caminho))


TOML = """
[fundo]
nuvens = false
[[fundo.animado]]
nome = "peixe"
tipo = "nadar"
x = 300
y = 300
glitch = 3.0
fps = 10.0
[[fundo.animado]]
nome = "nave"
tipo = "voo"
plano = "vidro"
rota = [[900, 90], [450, 90], [-200, 60]]
velocidade = 300.0
pausa_em = 1
pausa = 2.0
intervalo = [5.0, 5.0]
primeira = 1.0
[[fundo.animado]]
nome = "tela"
tipo = "telao"
x = 600
y = 600
w = 60
h = 36
troca = 4.0
[[fundo.animado.anuncio]]
arquivo = "ad-a"
quadros = 2
fps = 4.0
[[fundo.animado.anuncio]]
arquivo = "ad-b"
[[fundo.animado]]
nome = "longe-x"
tipo = "voo"
plano = "longe"
rota = [[0, 0], [100, 0]]
ligado = false
[[fundo.animado]]
nome = "ruim"
tipo = "girar"
[[fundo.animado]]
nome = "sem-rota"
tipo = "voo"
"""


@pytest.fixture
def tema(tmp_path):
    pasta = tmp_path / "temas" / "cidade"
    _png(pasta / "animados/peixe.png", 20, 8)
    _png(pasta / "animados/nave.png", 30, 10, cor=(220, 220, 230))
    _png(pasta / "animados/ad-a.png", 20, 12, cor=(250, 60, 40), quadros=2, opaco=True)
    _png(pasta / "animados/ad-b.png", 20, 12, cor=(40, 60, 250), opaco=True)
    (pasta / "tema.toml").write_text(TOML, encoding="utf-8")
    return pasta


def _lidos(pasta):
    return pc.ler_fundo(tomllib.loads((pasta / "tema.toml").read_text())["fundo"], "cidade").animados


# ---------------------------------------------------------------- leitura e conferência


def test_le_os_animados_do_fundo_e_ignora_os_ruins(tema, caplog):
    fundo = pc.ler_fundo(tomllib.loads((tema / "tema.toml").read_text())["fundo"], "cidade")
    assert fundo.nuvens is False  # o resto do [fundo] continua valendo
    nomes = [a.nome for a in fundo.animados]
    assert nomes == ["peixe", "nave", "tela", "longe-x"]
    nave = fundo.animados[1]
    assert nave.rota == ((900, 90), (450, 90), (-200, 60)) and nave.plano == "vidro" and nave.pausa == 2.0
    tela = fundo.animados[2]
    assert [a.arquivo for a in tela.anuncios] == ["ad-a", "ad-b"] and tela.anuncios[0].quadros == 2
    assert "girar" not in caplog.text or "fica de fora" in caplog.text
    assert "sem-rota" in caplog.text


def test_chave_com_valor_errado_e_ignorada(caplog):
    lidos = sa.ler({"animado": [{"nome": "p", "tipo": "nadar", "plano": "teto", "x": 1.5, "fps": "rapido"}]})
    assert lidos[0].plano == "perto" and lidos[0].x == 0 and lidos[0].fps == 10.0
    assert caplog.text.count("ignorado") == 3


def test_conferencia_exige_pixel_art_na_grade(tema):
    feitas = sa.gravar_conferencia(tema, _lidos(tema))
    assert set(feitas) == {f"animados/{n}" for n in ("peixe", "nave", "ad-a", "ad-b", "longe-x")}
    assert all(v["resultado"] == "ok" for k, v in feitas.items() if k != "animados/longe-x"), feitas
    assert feitas["animados/longe-x"]["resultado"] == "falha"  # o arquivo não existe
    borrada = tema / "animados/borrada.png"
    img = QImage(9, 9, QImage.Format.Format_ARGB32)
    for x in range(9):
        for y in range(9):
            img.setPixelColor(x, y, QColor(x * 20, y * 20, 100))
    img.save(str(borrada))
    assert sa.conferir_imagem(borrada, 3) and not sa.conferir_imagem(tema / "animados/peixe.png", 3)
    assert sa.conferir_imagem(tema / "animados/peixe.png", 7)  # não é múltiplo


def test_so_entra_com_a_conferencia_e_o_mesmo_hash(tema, caplog):
    lidos = _lidos(tema)
    assert sa.aprovados(lidos, tema, None) == ()
    sa.gravar_conferencia(tema, lidos)
    conf = pc.ler_conferencia(tema)
    ok = sa.aprovados(lidos, tema, conf)
    assert [a.nome for a in ok] == ["peixe", "nave", "tela"]  # o desligado fica de fora
    _png(tema / "animados/peixe.png", 20, 8, cor=(10, 200, 10))  # mudou depois da conferência
    assert [a.nome for a in sa.aprovados(lidos, tema, conf)] == ["nave", "tela"]
    assert "mudou depois da conferência" in caplog.text


# ---------------------------------------------------------------- os tipos


def _camada(tema, nome):
    cfg = next(a for a in _lidos(tema) if a.nome == nome)
    return sa.CLASSES[cfg.tipo](cfg, tema)


def test_nadar_se_materializa_e_nada_em_celulas_inteiras(tema):
    n = _camada(tema, "peixe")
    assert n.pose(0.3).chave[3][0] == "entra" and n.pose(sa.ENTRADA_S + 0.05).chave[3] == ("clarao",)
    xs, quadros, falhas = set(), set(), 0
    for i in range(400):
        p = n.pose(2 + i * 0.05)
        img, x, y, op = p.desenhos[0]
        assert (x - 300) % C == 0 and (y - 300) % C == 0 and 0 < op <= 1
        xs.add(x)
        quadros.add(p.chave[1])
        falhas += p.chave[3][:1] == ("falha",)
    assert len(quadros) == n.cfg.quadros and len(xs) > 1 and falhas > 0
    # a onda: o rabo (esquerda, com a cabeça à direita) sobe e desce; a cabeça não
    a, b = n.px[0][..., 3], n.px[n.cfg.quadros // 2][..., 3]  # a silhueta (a varredura muda a cor)
    rabo, cabeca = slice(C, 2 * C), slice(-2 * C, -C)
    assert not np.array_equal(a[:, rabo], b[:, rabo]) and np.array_equal(a[:, cabeca], b[:, cabeca])


def test_falha_desloca_em_celulas(tema):
    n = _camada(tema, "peixe")
    f = sa.falhar(n.px[0], C, 0.42)
    assert f.shape == n.px[0].shape and not np.array_equal(f, n.px[0])
    assert (f[..., :3] <= f[..., 3:4]).all()  # premultiplicado coerente
    g = f[::C, ::C]
    assert np.array_equal(np.repeat(np.repeat(g, C, 0), C, 1), f)  # continua na grade


def test_voo_passa_para_paira_e_volta_depois(tema):
    v = _camada(tema, "nave")
    assert v.pose(0.5) is sa.VAZIA and v.prazo(0.5) == pytest.approx(1.0)
    assert v.pose(1.1).desenhos[0][1] > 450  # entrando pela direita
    lado = v.pose(1.1).chave[4]
    assert lado == "esquerda"
    chega = 1.0 + 450 / 300
    parado = [v.pose(chega + k * 0.1) for k in range(1, 19)]
    assert {p.desenhos[0][1] for p in parado} == {450}  # para no ponto da pausa
    assert len({p.desenhos[0][2] for p in parado}) > 1  # e paira (o balanço sobe e desce)
    fim = 1.0 + v.duracao
    assert v.pose(fim + 0.1) is v.pose(fim + 4.0) is sa.VAZIA
    assert v.pose(fim + 5.05) is not sa.VAZIA  # a próxima passagem (intervalo de 5 s)
    assert v.pose(0.5) is sa.VAZIA  # o relógio voltou: recomeça


def _voos(n, intervalos, primeiras, folga=4.0, agenda="ceu"):
    """``n`` voos inventados de 2 s cada (rota de 600 px a 300 px/s) na mesma agenda."""
    vs = []
    for j in range(n):
        cfg = sa.Animado(f"v{j}", "voo", rota=((0, 0), (600, 0)), velocidade=300.0, intervalo=intervalos[j],
                         primeira=primeiras[j], agenda=agenda, folga=folga)
        v = sa.Voo.__new__(sa.Voo)
        sa.Camada.__init__(v, cfg, None)
        v.tempos, v.para, v.duracao = [2.0], 0.0, 2.0
        v._k, v._inicio, v.agenda, v._j = 0, cfg.primeira, None, 0
        vs.append(v)
    return vs


def test_agenda_um_de_cada_vez_com_folga_e_sempre_igual():
    ints, prim = [(3.0, 9.0), (1.0, 4.0), (5.0, 6.0)], [1.0, 1.5, 2.0]  # querem passar em cima um do outro
    vs = _voos(3, ints, prim)
    ag = sa.Agenda(vs)
    t, juntos, visto = 0.0, 0, [set() for _ in vs]
    while t < 1200:
        no_ceu = [j for j, v in enumerate(vs) if v.passagem(t) is not None]
        juntos += len(no_ceu) > 1
        for j in no_ceu:
            visto[j].add(vs[j].passagem(t)[0])
        t += 0.05
    assert juntos == 0 and all(len(v) > 20 for v in visto)  # nunca dois juntos, e ninguém fica sem passar
    todas = sorted(p for lista in ag.passagens for p in lista)
    folgas = [b[0] - a[1] for a, b in zip(todas, todas[1:], strict=False)]
    assert min(folgas) >= 4.0 - 1e-9  # a folga entre um e o próximo
    outra = sa.Agenda(_voos(3, ints, prim))  # determinística: o mesmo tema, a mesma agenda
    outra.passagem(0, 1200.0)
    assert outra.passagens == [lista[: len(outra.passagens[j])] for j, lista in enumerate(ag.passagens)]
    assert vs[0].passagem(2.0) is not None and vs[0].prazo(2.5) == pytest.approx(2.5 + 0.1)
    fora = next(t for t in np.arange(0, 60, 0.05) if all(v.passagem(t) is None for v in vs))
    assert vs[1].prazo(fora) == pytest.approx(ag.proxima(fora)) and ag.proxima(fora) > fora


def test_agenda_do_tema_liga_os_voos_da_mesma_agenda(tema):
    t = tomllib.loads((tema / "tema.toml").read_text())
    t["fundo"]["animado"][1]["agenda"] = "ceu"
    t["fundo"]["animado"][3].update(ligado=True, arquivo="nave", agenda="ceu", intervalo=[1.0, 2.0])
    lidos = pc.ler_fundo(t["fundo"], "cidade").animados
    assert lidos[1].agenda == "ceu" and lidos[1].folga == 8.0
    sa.gravar_conferencia(tema, lidos)
    a = sa.Animados.do_tema(lidos, tema, pc.ler_conferencia(tema))
    nave, outra = (c for c in a.camadas if isinstance(c, sa.Voo))
    assert nave.agenda is outra.agenda is not None
    for t in np.arange(0, 400, 0.1):
        assert nave.passagem(t) is None or outra.passagem(t) is None


def test_voo_freia_na_chegada_e_acelera_na_saida(tema):
    v = _camada(tema, "nave")
    x = [v.onde(s)[0] for s in np.linspace(0, v.tempos[0], 11)]
    passos = np.diff(x)
    assert abs(passos[0]) > abs(passos[-1])  # chega freando
    depois = [v.onde(v.tempos[0] + v.para + s)[0] for s in np.linspace(0, v.tempos[1] * 0.99, 11)]
    passos = np.diff(depois)
    assert abs(passos[0]) < abs(passos[-1])  # sai acelerando


def test_telao_liga_alterna_com_chiado_e_clarao(tema):
    t = _camada(tema, "tela")
    assert t.pose(0.2).chave[1] == "liga"
    assert t.pose(2.0).chave[1] == 0 and t.pose(2.1).chave != t.pose(2.4).chave  # 2 quadros a 4 fps
    troca = [t.pose(4.0 + k * 0.1).chave for k in range(6)]
    assert troca[0][2:] == ("troca", 0) and troca[-1][2] == "troca" and troca[-1][3] >= 4
    assert t.pose(4.7).chave[1] == 1
    assert t.pose(8.05).chave[1:3] == (0, "troca")  # o ciclo volta para o primeiro, com a troca
    img = t.pose(2.0).desenhos[0][0]
    assert (img.width(), img.height()) == (60, 36)


# ---------------------------------------------------------------- o conjunto


def _animados(tema, quarto_cor=None):
    sa.gravar_conferencia(tema, _lidos(tema))
    a = sa.Animados.do_tema(_lidos(tema), tema, pc.ler_conferencia(tema))
    ceu = QImage(1000, 1000, sa.ARGB)
    ceu.fill(QColor(10, 10, 40))
    quarto = QImage(1000, 1000, sa.ARGB)
    quarto.fill(0)
    if quarto_cor is not None:  # uma parede tampando a metade de baixo
        p = QPainter(quarto)
        p.fillRect(0, 500, 1000, 500, quarto_cor)
        p.end()
    a.fundo_px = lambda tam: QPixmap.fromImage(ceu)
    a.quarto_px = lambda tam: (QPixmap.fromImage(quarto), 0)
    return a


def test_tick_suja_o_velho_e_o_novo_e_para_quieto(tema):
    a = _animados(tema)
    assert len(a.camadas) == 3 and a.bytes > 0
    sujos, prazo = a.tick(0.0)
    assert sujos and prazo == pytest.approx(0.1)
    a.tick(3.0)
    x0 = a.pintadas[0]
    sujos, _ = a.tick(3.05)
    rel = a.relogio
    sujos, prazo = a.tick(10.0, quieto=True)
    assert sujos == [] and prazo == float("inf") and a.relogio == rel  # parado: o relógio não anda
    a.tick(10.5)
    assert a.relogio == pytest.approx(rel + 0.5)
    assert x0.isValid()


def test_soluco_nao_pula_a_animacao(tema):
    a = _animados(tema)
    a.tick(0.0)
    a.tick(30.0)
    assert a.relogio == pytest.approx(0.5)


def test_pinta_entre_o_ceu_e_o_quarto(tema):
    a = _animados(tema, quarto_cor=QColor(90, 90, 90))
    a.tick(0.0)
    a.relogio = 5.0
    a.tick(0.01)
    img = QImage(1000, 1000, sa.ARGB)
    img.fill(0)
    p = QPainter(img)
    assert a.pintar(p, QRect(0, 0, 1000, 1000), QSize(1000, 1000))
    p.end()
    x, y = a.poses[2].desenhos[0][1:3]  # o telão, metade de cima
    assert QColor(img.pixel(x + 10, y + 10)) != QColor(10, 10, 40)
    assert QColor(img.pixel(x + 10, 520)).getRgb()[:3] == (90, 90, 90)  # o quarto por cima
    p = QPainter(img)
    assert not a.pintar(p, QRect(0, 950, 10, 10), QSize(1000, 1000))
    p.end()


def test_escala_e_deslocamento_do_ceu(tema):
    a = _animados(tema)
    a.k = 0.75
    a.desl = lambda: (2, -1)
    a.tick(0.0)
    a.relogio = 5.0
    a.tick(0.01)
    r = a.pintadas[2]
    assert r.x() == round(600 * 0.75) + round(2 * a.fracao) and r.width() == 45


def test_teto_de_memoria(tema, monkeypatch, caplog):
    monkeypatch.setattr(sa, "MAX_BYTES", 10)
    sa.gravar_conferencia(tema, _lidos(tema))
    a = sa.Animados.do_tema(_lidos(tema), tema, pc.ler_conferencia(tema))
    assert not a and "teto" in caplog.text


def test_arte_ilegivel_fica_de_fora(tema, caplog):
    cfg = sa.Animado("x", "nadar", arquivo="nao-existe")
    assert sa.carregar(cfg, tema) is None and "não carregou" in caplog.text


# ---------------------------------------------------------------- na tela


def test_tela_carrega_os_do_tema_e_pinta(tema, monkeypatch):
    from wired import tela_santuario as ts

    sa.gravar_conferencia(tema, _lidos(tema))
    fundo = pc.ler_fundo(tomllib.loads((tema / "tema.toml").read_text())["fundo"], "cidade")
    m = pc.Montagem(fundo=fundo, pasta_fundo=tema)
    monkeypatch.setattr(santuario, "_montagem", m)
    t = ts.TelaSantuario()
    t._snap = SimpleNamespace(gaming=False)
    tam = QSize(2560, 1440)
    rects, prazo = t._animados_tick(0.0, tam)
    assert len(t.animados.camadas) == 3 and rects and prazo < 1.0
    t._snap = SimpleNamespace(gaming=True)  # jogo aberto: seguem (2026-12-10), até 10 quadros por segundo
    rects, prazo = t._animados_tick(0.5, tam)
    assert prazo >= 0.5 + 1 / sa.FPS_TETO - 1e-9 and prazo < math.inf
    t._snap = SimpleNamespace(gaming=False)
    t.player.animado = False  # graficos_animados = false: param
    assert t._animados_tick(0.6, tam) == ([], float("inf"))
    t.player.animado = True
    t.troca = object()  # durante a magia da troca não andam
    assert t._animados_tick(1.0, tam) == ([], float("inf"))
    t.troca = None
    monkeypatch.setattr(santuario, "_montagem", pc.PADRAO)  # o tema saiu: o lugar deles é repintado
    velhos, _ = t._animados_tick(1.1, tam)
    assert velhos and not t.animados


def test_conferencia_json_guarda_as_outras_pecas(tema):
    antes = {"tema": "cidade", "pecas": {"ceu": {"resultado": "ok"}}}
    (tema / "conferencia.json").write_text(json.dumps(antes))
    sa.gravar_conferencia(tema, _lidos(tema))
    bruto = json.loads((tema / "conferencia.json").read_text())
    assert bruto["tema"] == "cidade" and bruto["pecas"]["ceu"] == {"resultado": "ok"}
    assert "animados/peixe" in bruto["pecas"]


# ---------------------------------------------------------------- a coluna


def test_coluna_da_arte_fura_o_ceu_e_troca_subindo(tema):
    _png(tema / "animados/v1.png", 10, 40, cor=(30, 230, 90), opaco=True)
    _png(tema / "animados/v2.png", 10, 40, cor=(250, 150, 20), opaco=True)
    cfg = sa.ler({"animado": [{"nome": "col", "tipo": "coluna", "plano": "longe", "x": 30, "y": 30, "w": 30,
                               "h": 120, "troca": 5.0, "fps": 6.0,
                               "anuncio": [{"arquivo": "v1"}, {"arquivo": "v2"}]}]})[0]
    assert cfg.arquivos() == ["v1", "v2"]
    col = sa.Coluna(cfg, tema)
    p = col.pose(2.0)
    img = p.desenhos[0][0]
    assert (img.width(), img.height()) == (30, 120) and 0 < p.desenhos[0][3] < 1
    al = sa._np(img)[::3, ::3, 3].astype(int)
    assert np.median(al[3:-3:3]) < np.median(al[4:-3:3])  # as linhas de varredura
    assert col.pose(2.0).chave != col.pose(2.5).chave  # a varredura sobe
    t0 = 5.0 + col.atraso  # cada coluna troca na sua hora
    assert col.pose(t0 - 0.05).chave[1] == 0
    troca = {col.pose(t0 + k * 0.05).chave[2] for k in range(18)}
    assert "troca" in troca and "clarao" in troca
    assert col.pose(t0 + 0.95).chave[1] == 1
    outra = sa.Coluna(dataclasses.replace(cfg, nome="outra", semente=1), tema)
    assert outra.pose(2.0).desenhos[0][0] != img  # a semente começa noutra arte


def test_capturas_descobertas_na_hora_sem_guardar_o_caminho(tmp_path, monkeypatch, caplog):
    import logging

    caplog.set_level(logging.INFO)
    raiz = tmp_path / "steam"
    pasta = raiz / "userdata/11111111/760/remote/4242/screenshots"
    pasta.mkdir(parents=True)
    vazia = raiz / "userdata/22222222/760/remote/4242/screenshots"
    vazia.mkdir(parents=True)
    for k in range(3):
        img = QImage(320, 180, QImage.Format.Format_RGB32)
        img.fill(QColor(20, 20, 30))
        p = QPainter(img)
        p.fillRect(200 + k, 20, 40, 140, QColor(250, 40 + 60 * k, 200))  # o lugar vivo, à direita
        p.end()
        assert img.save(str(pasta / f"2026010{k}120000_1.jpg"))
    monkeypatch.setenv("MAGI_STEAM_DIR", str(raiz))
    assert sa.pasta_capturas(4242) == pasta and sa.pasta_capturas(9999) is None
    assert [c.name for c in sa.listar_capturas(pasta, 2)] == ["20260102120000_1.jpg", "20260101120000_1.jpg"]
    a = sa.recorte_retrato(pasta / "20260100120000_1.jpg", 6, 30, 3)
    assert a.shape == (90, 18, 4) and a[45, 9, 2] > 150  # o recorte foi para a faixa viva
    (pasta / "20251231120000_1.jpg").write_bytes(b"isto nao e um jpeg")  # a mais velha: não abre
    cfg = sa.ler({"animado": [{"nome": "col", "tipo": "coluna", "fonte": "capturas", "jogo": 4242, "w": 18,
                               "h": 90, "troca": 3.0, "capturas": 4}]})[0]
    assert cfg.arquivos() == []
    col = sa.Coluna(cfg, tmp_path)
    try:
        assert col.n == 3  # a que não abre nem entra na roda
        assert col.pose(2.0).desenhos[0][0].height() == 90
        col._exe.submit(lambda: None).result()  # a próxima já chegou
        col.pose(3.5)
        assert len(col._prontas) <= 2 and col.bytes < 64 * 1024
        for k in range(40):  # a roda inteira, várias vezes: nunca fica sem imagem nem pede de novo
            col.pose(3.5 + k * 1.5)
            col._exe.submit(lambda: None).result()
            assert col._prontas and len(col._prontas) <= 2 and len(col._pedidos) <= 1
        assert set(col._da_vez(col._atual)) <= set(col._prontas) and not col._ruins
    finally:
        col.fechar()
    assert "11111111" not in caplog.text and str(tmp_path) not in caplog.text
    monkeypatch.setenv("MAGI_STEAM_DIR", str(tmp_path / "sem-steam"))
    assert sa.carregar(cfg, tmp_path) is None  # sem capturas: a coluna fica de fora


def test_capturas_empilhadas_numa_coluna_alta(tmp_path, monkeypatch):
    raiz = tmp_path / "steam"
    pasta = raiz / "userdata/33333333/760/remote/4242/screenshots"
    pasta.mkdir(parents=True)
    for k in range(5):
        img = QImage(320, 180, QImage.Format.Format_RGB32)
        img.fill(QColor(40 * k, 200, 250 - 40 * k))
        assert img.save(str(pasta / f"2026020{k}120000_1.jpg"))
    monkeypatch.setenv("MAGI_STEAM_DIR", str(raiz))
    cfg = sa.ler({"animado": [{"nome": "alta", "tipo": "coluna", "fonte": "capturas", "jogo": 4242, "w": 18,
                               "h": 300, "troca": 3.0, "pilha": 3}]})[0]
    assert cfg.pilha == 3
    col = sa.Coluna(cfg, tmp_path)
    try:
        seg, passo = col._alturas()
        assert seg == (100 - 2 * col.VAO) // 3 and passo == seg + col.VAO
        assert len(col._da_vez(col._atual)) == 3
        a = col.imagem(col._atual)
        assert a.shape == (300, 18, 4)
        assert a[seg * 3 + 1, 9, 3] == 0 and a[seg * 3 // 2, 9, 3] > 0  # o vão entre duas, vazio
        cores = [tuple(a[(k * passo + seg // 2) * 3 + 1, 9, :3]) for k in range(3)]
        assert len(set(col._da_vez(col._atual))) == 3 and len(set(cores)) > 1  # três capturas diferentes
        for k in range(12):  # cada troca anda uma; na memória, só as da tela e as da próxima
            col._exe.submit(lambda: None).result()  # a próxima já chegou
            col.pose(3.5 + k * 3.0)
            col._exe.submit(lambda: None).result()
            assert col._atual == k + 1
            assert len(col._prontas) <= 4 and set(col._da_vez(col._atual)) <= set(col._prontas)
            vis = col._da_vez(col._atual)
            assert vis[:2] == col._da_vez(col._atual - 1)[1:] if col._atual else True  # a pilha sobe
        for k in range(400):  # a varredura inteira, várias vezes: os quadros prontos não passam do teto
            col.pose(3.5 + 40.0 + k * 0.1)
        assert len(col.prontos) <= col.max_prontos and col.max_prontos * 18 * 300 * 4 <= max(
            8 * 18 * 300 * 4, col.PRONTOS_BYTES)
    finally:
        col.fechar()


def test_frente_fica_por_cima_do_quarto_e_anda_com_ele(tema):
    t = tomllib.loads((tema / "tema.toml").read_text())
    t["fundo"]["animado"][0]["plano"] = "frente"  # o peixe, dentro do apartamento
    t["fundo"]["animado"][0]["y"] = 540  # na frente da parede do quarto (a metade de baixo)
    lidos = pc.ler_fundo(t["fundo"], "cidade").animados
    sa.gravar_conferencia(tema, lidos)
    a = _animados(tema, quarto_cor=QColor(90, 90, 90))
    a2 = sa.Animados.do_tema(lidos, tema, pc.ler_conferencia(tema))
    a2.fundo_px, a2.quarto_px = a.fundo_px, a.quarto_px
    a2.desl = lambda: (2, -1)
    a2.tick(0.0)
    a2.relogio = 5.0
    a2.tick(0.01)
    img, x, y, _ = a2.poses[0].desenhos[0]
    assert a2.pintadas[0].x() == x + 2 and a2.pintadas[0].y() == y - 1  # anda com o quarto, sem o parallax
    tela = QImage(1000, 1000, sa.ARGB)
    tela.fill(0)
    p = QPainter(tela)
    assert a2.pintar(p, QRect(0, 0, 1000, 1000), QSize(1000, 1000))
    p.end()
    al = sa._np(img)[..., 3]
    ys, xs = np.nonzero(al == al.max())
    px = QColor(tela.pixel(x + 2 + int(xs[len(xs) // 2]), y - 1 + int(ys[len(ys) // 2])))
    assert px.getRgb()[:3] != (90, 90, 90)  # o quarto não tampa


def _steam(tmp_path, monkeypatch, n):
    """Uma Steam inventada com ``n`` capturas do jogo 4242, cada uma de uma cor."""
    raiz = tmp_path / "steam"
    pasta = raiz / "userdata/44444444/760/remote/4242/screenshots"
    pasta.mkdir(parents=True)
    for k in range(n):
        img = QImage(160, 90, QImage.Format.Format_RGB32)
        img.fill(QColor((37 * k) % 256, (91 * k + 40) % 256, (53 * k + 90) % 256))
        assert img.save(str(pasta / f"2026030{k // 10}{k % 10}0000_1.jpg"))
    monkeypatch.setenv("MAGI_STEAM_DIR", str(raiz))
    return pasta


def _colunas_de_capturas(tmp_path, n_colunas=3, pilha=3, troca=26.0, capturas=12):
    cfgs = sa.ler({"animado": [{"nome": f"col-{j}", "tipo": "coluna", "fonte": "capturas", "jogo": 4242,
                                "w": 18, "h": 300, "troca": troca, "pilha": pilha, "capturas": capturas,
                                "semente": j} for j in range(n_colunas)]})
    cols = [sa.Coluna(c, tmp_path) for c in cfgs]
    sa.ligar_grupos(cols)
    return cols


def test_roda_nunca_a_mesma_captura_em_duas_colunas_e_trocas_defasadas(tmp_path, monkeypatch):
    _steam(tmp_path, monkeypatch, 12)
    cols = _colunas_de_capturas(tmp_path)
    try:
        roda = cols[0].roda
        assert roda is not None and all(c.roda is roda for c in cols)
        assert len({tuple(o) for o in roda.ordens}) == 3  # cada coluna na sua ordem
        for t in np.arange(0, 3 * 3600, 1.0):  # três horas, segundo a segundo
            vistas = [roda.vis(j, roda.qual(j, t)[0]) for j in range(3)]
            todas = [i for v in vistas for i in v]
            assert len(todas) == len(set(todas)) == 9, (t, vistas)  # nenhuma repetida, pilhas cheias
        trocas = roda.trocas(3 * 3600)
        horas = [t for t, _ in trocas]
        assert min(np.diff(horas)) >= roda.SEPARA_S  # nunca duas no mesmo segundo
        assert len({int(t) for t in horas}) == len(horas)
        assert [j for _, j in trocas[:6]] == [0, 1, 2, 0, 1, 2]  # uma de cada vez, em rodízio
        mudou = [set(roda.vis(0, k + 1)) - set(roda.vis(0, k)) for k in range(30)]
        assert all(len(m) == 1 for m in mudou)  # cada troca entra uma por baixo
        outra = _colunas_de_capturas(tmp_path)  # determinística
        try:
            assert outra[0].roda.trocas(3600) == roda.trocas(3600)
            assert [outra[0].roda.vis(1, k) for k in range(20)] == [roda.vis(1, k) for k in range(20)]
        finally:
            for c in outra:
                c.fechar()
        for c in cols:  # e na tela: o que está pintado também não repete
            c.pose(400.0)
            c._exe.submit(lambda: None).result()
        na_tela = [i for c in cols for i in c._da_vez(c._atual)]
        assert len(na_tela) == len(set(na_tela))
    finally:
        for c in cols:
            c.fechar()


def test_roda_com_poucas_capturas_deixa_vaga_em_vez_de_repetir(tmp_path, monkeypatch):
    _steam(tmp_path, monkeypatch, 5)
    cols = _colunas_de_capturas(tmp_path)
    try:
        roda = cols[0].roda
        for t in np.arange(0, 1200, 2.0):
            todas = [i for j in range(3) for i in roda.vis(j, roda.qual(j, t)[0])]
            assert len(todas) == len(set(todas)) and len(todas) <= 5
    finally:
        for c in cols:
            c.fechar()


def test_coluna_sem_capturas_volta_para_os_anuncios(tema, tmp_path, monkeypatch, caplog):
    import logging

    caplog.set_level(logging.INFO)
    monkeypatch.setenv("MAGI_STEAM_DIR", str(tmp_path / "sem-steam"))
    _png(tema / "animados/v1.png", 10, 40, cor=(30, 230, 90), opaco=True)
    cfg = sa.ler({"animado": [{"nome": "col", "tipo": "coluna", "fonte": "capturas", "jogo": 4242, "w": 30,
                               "h": 120, "troca": 5.0, "anuncio": [{"arquivo": "v1"}]}]})[0]
    assert cfg.arquivos() == ["v1"]  # a arte da volta entra na conferência
    col = sa.carregar(cfg, tema)
    assert col is not None and not col.arquivos_capturas and col.imgs
    assert col.pose(2.0).desenhos[0][0].height() == 120 and "volta para os anúncios" in caplog.text
    sa.ligar_grupos([col])
    assert col.roda is None


# ---------------------------------------------------------------- a T1 regrava o tema.toml


def test_t1_regravar_o_tema_guarda_os_animados(tmp_path):
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
    import santuario_pecas_tema as t1

    pasta = tmp_path / "x"
    t1.gravar(pasta, "x", {}, {}, pc.BASE, "", "")
    with (pasta / "tema.toml").open("a", encoding="utf-8") as f:
        f.write('[fundo]\nlua = true\n[fundo.longe]\nprofundidade = 0.05\n'
                '[[fundo.animado]]\nnome = "nave"\ntipo = "voo"\nplano = "vidro"\n'
                'rota = [[0, 10], [300, 12]]\n'
                'agenda = "ceu"\nfolga = 6.0\nintervalo = [5.0, 9.0]\n'
                '[[fundo.animado]]\nnome = "tela"\ntipo = "telao"\nx = 30\ny = 60\nw = 30\nh = 18\n'
                '[[fundo.animado.anuncio]]\narquivo = "ad-a"\nquadros = 2\nfps = 4.0\n'
                '[[fundo.animado.anuncio]]\narquivo = "ad-b"\nduracao = 3.0\n')
    antes = pc.carregar_tema("x", [tmp_path]).fundo
    assert len(antes.animados) == 2
    t1.gravar(pasta, "x", {}, {}, pc.BASE, "", "outra")
    depois = pc.carregar_tema("x", [tmp_path])
    assert depois.fundo == antes and depois.descricao == "outra"
    assert depois.fundo.animados[1].anuncios[1].duracao == 3.0
    t1.gravar(pasta, "x", {}, {}, pc.BASE, "", "de novo")  # e de novo, igual
    assert pc.carregar_tema("x", [tmp_path]).fundo == antes
    _png(pasta / "animados/ad-a.png", 20, 12, quadros=2, opaco=True)
    _png(pasta / "animados/ad-b.png", 20, 12, opaco=True)
    sa.gravar_conferencia(pasta, antes.animados)
    t1.gravar(pasta, "x", {}, {}, pc.BASE, "", "e a conferência")  # a dos animados fica
    pecas = json.loads((pasta / "conferencia.json").read_text())["pecas"]
    assert pecas["animados/ad-a"]["resultado"] == "ok" and "animados/ad-b" in pecas


def test_na_gpu_os_animados_vao_na_camada_vivo_recortados(tema, monkeypatch):
    """(2026-12-10) Com a luz na GPU, a tela não pinta os animados (o shader pinta o céu): o ``NaGpu`` do
    palco os pinta na camada vivo, recortados pela estrutura; sem a luz, não pinta nada."""
    from PySide6.QtGui import QImage, QPainter
    from wired import tela_santuario as ts

    sa.gravar_conferencia(tema, _lidos(tema))
    fundo = pc.ler_fundo(tomllib.loads((tema / "tema.toml").read_text())["fundo"], "cidade")
    m = pc.Montagem(fundo=fundo, pasta_fundo=tema)
    monkeypatch.setattr(santuario, "_montagem", m)
    t = ts.TelaSantuario()
    t._snap = SimpleNamespace(gaming=True)
    tam = QSize(2560, 1440)
    t._animados_tick(0.0, tam)
    el = next(e for e in t.palco.elementos if isinstance(e, sa.NaGpu))
    el.tick(0.0, None)
    assert not el.rects()   # sem a luz: nada
    t.luz = SimpleNamespace(manda=True)
    assert t._animados_tick(0.4, tam)[0] == []   # os retângulos da tela ficam de fora
    mudou, _ = el.tick(0.4, None)
    assert mudou and el.rects()
    caixa = t.animados.poses[0].caixa()
    est = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
    est.fill(0)
    q = QPainter(est)   # a estrutura tampa a metade de cima da primeira camada
    q.fillRect(caixa.x(), caixa.y(), caixa.width(), caixa.height() // 2, 0xFF000000)
    q.end()
    monkeypatch.setattr(t, "_frentes_dos_animados", lambda: (est, None))
    el.frentes = t._frentes_dos_animados
    img = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.scale(1 / sp.BASE_K, 1 / sp.BASE_K)   # como a luz: base 1920 → px QHD
    assert el.paint_gpu(p)
    p.end()
    al = sa._np(img)[..., 3]
    meio = caixa.y() + caixa.height() // 2
    assert not al[caixa.y():meio, caixa.x():caixa.x() + caixa.width()].any()   # tampado
    assert al.any()   # o resto aparece


def test_na_gpu_a_ordem_e_a_da_profundidade(tema, monkeypatch):
    """(2026-12-10) O longe por baixo do perto e do vidro, seja qual for a ordem do ``tema.toml``: o AV e o
    táxi passam na frente das colunas."""
    from PySide6.QtGui import QImage, QPainter

    ordem = []

    def cam(plano):
        return SimpleNamespace(cfg=SimpleNamespace(plano=plano))

    img = QImage(4, 4, sa.ARGB)
    img.fill(0xFFFFFFFF)
    poses = [(cam(pl), sa.Pose((pl,), [(img, 10 * i, 0, 1.0)]))
             for i, pl in enumerate(("vidro", "longe", "perto"))]
    el = sa.NaGpu(lambda: None, lambda: True, lambda: (None, None))
    monkeypatch.setattr(el, "_poses", lambda: poses)
    monkeypatch.setattr(sa.NaGpu, "_recortada", staticmethod(
        lambda c, pose, caixa, est, perto, *_: (ordem.append(c.cfg.plano), img)[1]))
    alvo = QImage(64, 16, sa.ARGB)
    p = QPainter(alvo)
    assert el.paint_gpu(p)
    p.end()
    assert ordem == ["longe", "perto", "vidro"]


def test_na_gpu_anda_com_a_camera_de_cada_plano(monkeypatch):
    """(2026-12-10) Na GPU o céu de cada plano anda com a câmera na profundidade dele: o holograma do longe
    anda junto (mais que o do perto) e o plano perto, que o tampa, anda o dele; mudar a câmera repinta."""
    from PySide6.QtGui import QImage, QPainter

    from hud.wired import santuario_gpu as gpu

    def camada(plano):
        return SimpleNamespace(cfg=SimpleNamespace(plano=plano))

    img = QImage(8, 8, sa.ARGB)
    img.fill(0xFFFFFFFF)
    c = camada("longe")
    poses = [(c, sa.Pose(("x",), [(img, 100, 100, 1.0)]))]
    perto = QImage(300, 300, sa.ARGB)
    perto.fill(0)
    q = QPainter(perto)
    q.fillRect(97, 98, 8, 4, 0xFF000000)   # andando (−9, −4), tampa a metade de cima dele
    q.end()
    desl = {"v": (0.0, 0.0)}

    def camera(mono):
        d = desl["v"]
        return {} if d == (0.0, 0.0) else {"longe": gpu.no_plano(d, 0.10), "perto": gpu.no_plano(d, 0.28)}

    el = sa.NaGpu(lambda: None, lambda: True, lambda: (None, perto), camera)
    monkeypatch.setattr(el, "_poses", lambda: poses)
    assert el.tick(0.0, None)[0]
    assert not el.tick(0.1, None)[0]
    desl["v"] = (20.0, 10.0)
    assert el.tick(0.2, None)[0]   # a câmera andou: repinta
    s = camera(0)
    assert s["longe"] == (-12, -6) and s["perto"] == (-9, -4)   # o longe anda mais
    assert el._caixas[0].topLeft().toTuple() == (88, 94)
    alvo = QImage(300, 300, sa.ARGB)
    alvo.fill(0)
    p = QPainter(alvo)
    p.scale(1 / sp.BASE_K, 1 / sp.BASE_K)
    assert el.paint_gpu(p)
    p.end()
    al = sa._np(alvo)[..., 3]
    assert not al[94:98, 88:96].any()   # o perto (andando o dele) tampa a metade de cima
    assert al[98:102, 88:96].all()
    assert not al[100:108, 100:108][4:, 8:].any()   # nada no lugar parado


def test_no_plano_e_o_mesmo_sinal_do_shader():
    """O shader lê ``p + cam·(PIVO − d)``: o que está no céu aparece do outro lado; no pivô, parado."""
    from hud.wired import santuario_gpu as gpu

    assert gpu.no_plano((10.0, 4.0), gpu.PIVO) == (0, 0)
    dx, dy = gpu.no_plano((10.0, 4.0), 0.0)
    assert dx < 0 and dy < 0
    assert gpu.desl_da_camera((1.0, -1.0)) == (-34.0, 10.0)
    assert gpu.desl_da_camera((0.5, 0.15), pixel=True) == (-16.0, -2.0)   # de 2 em 2 px
