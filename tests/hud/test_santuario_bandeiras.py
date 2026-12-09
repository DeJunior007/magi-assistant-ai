"""As bandeiras da equipe e a chave ``[hud] pokemon_equipe``: equipe, save e arte inventados aqui."""
import logging
import random
import socket
import subprocess

import pytest
from PySide6.QtCore import QRectF, QSize
from PySide6.QtGui import QColor, QImage, QPainter
from wired import pokemon_save as ps
from wired import pokemon_vigia as pv
from wired import santuario_bandeiras as sb
from wired import santuario_pontos as sp
from wired import tela_santuario as ts
from wired.emulador import Emulacao
from wired.integration import WiredUI

JOGO = "scarlet"


def poke(numero=1, nivel=10, forma=0, apelido="Teste", brilhante=False, ovo=False, vida=20):
    return ps.Pokemon(numero, forma, nivel, apelido, True, 4, brilhante, ovo, vida, 20)


def equipe(*vagas):
    return ps.Equipe(JOGO, tuple(vagas) + (None,) * (6 - len(vagas)))


@pytest.fixture(autouse=True)
def _sem_arte_real(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_SANTUARIO_DIR", str(tmp_path / "santuario"))
    monkeypatch.setattr(sb, "_avisou", False)


def andar(bs, t0, s, passo=0.1):
    """Avança e devolve (quantas repinturas, o relógio)."""
    n, k = 0, round(s / passo)
    for j in range(1, k + 1):
        n += sum(b.tick(t0 + j * passo, None)[0] for b in bs.elementos)
    return n, t0 + s


def aberta(v, t=0.0):
    bs = sb.Bandeiras(rng=random.Random(1))
    bs.definir(equipe(v))
    _, t = andar(bs, t, 8.0)
    return bs, bs.elementos[0], t


# ---------------------------------------------------------------- a chave


@pytest.mark.parametrize(("texto", "quer"), [
    ("", True), ("[hud]\npokemon_equipe = true\n", True), ("[hud]\npokemon_equipe = false\n", False),
    ('[hud]\npokemon_equipe = "sim"\n', True), ("[hud]\npokemon_equipe = 0\n", True), ("hud = 3\n", True),
    ("[hud\n", True),
])
def test_chave_ligada_por_padrao_so_false_desliga(tmp_path, texto, quer):
    arq = tmp_path / "c.toml"
    arq.write_text(texto)
    assert ts.pokemon_equipe(arq) is quer
    assert ts.pokemon_equipe(tmp_path / "nao.toml") is True


def interface(tmp_path, monkeypatch, ligada, tela="santuario"):
    arq = tmp_path / "config.toml"
    arq.write_text(f"[hud]\npokemon_equipe = {str(ligada).lower()}\n")
    monkeypatch.setenv("MAGI_CONFIG", str(arq))
    monkeypatch.setenv("MAGI_NO_CONDESSA", "1")
    return WiredUI(tela=tela)


@pytest.mark.parametrize(("ligada", "tela"), [(False, "santuario"), (True, "pixel")])
def test_desligada_nao_le_nem_cria_thread(tmp_path, monkeypatch, ligada, tela):
    monkeypatch.setattr(pv.Olheiro, "passo", lambda *a: pytest.fail("leu o save"))
    monkeypatch.setattr(pv.threading, "Thread", lambda *a, **k: pytest.fail("criou thread"))
    ui = interface(tmp_path, monkeypatch, ligada, tela)
    ui.set_emulacao(Emulacao("ryujinx", True, jogo=JOGO), mono=1.0)
    assert ui.pokemon_vigia.equipe is None and getattr(ui.main, "bandeiras", None) is None
    ui.stop_readers()


def test_ligada_leva_a_equipe_a_tela_e_tira(tmp_path, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    monkeypatch.setattr(socket, "socket", lambda *a, **k: pytest.fail("rede"))
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: pytest.fail("subprocesso"))
    ui = interface(tmp_path, monkeypatch, True)
    v = ui.pokemon_vigia
    assert v.ligado
    abertos = []
    monkeypatch.setattr(v, "ver", abertos.append)  # a leitura tem os testes dela (test_pokemon_save)
    e = Emulacao("ryujinx", True, jogo=JOGO)
    ui.set_emulacao(e, mono=1.0)
    assert abertos == [e] and ui.main.bandeiras is None
    v._publicar(equipe(poke(apelido="Fulana")), None)
    ui.set_emulacao(e, mono=2.0)
    bs = ui.main.bandeiras
    assert ui.main.palco.elementos[:6] == bs.elementos  # atrás de tudo
    assert [b.alvo if b.alvo is sb.VAZIA else b.alvo.nivel for b in bs.elementos] == [10] + [sb.VAZIA] * 5
    rects, _ = ui.main.scene_tick(3.0, QSize(2560, 1440))
    for j in range(40):
        rects += ui.main.scene_tick(3.1 + j / 10, QSize(2560, 1440))[0]
    quer = sp.base(sb.X0 + 10), sp.base(sb.Y0 + 10)
    assert any(r.contains(round(quer[0] / sp.BASE_K), round(quer[1] / sp.BASE_K)) for r in rects)
    v._publicar(None, None)
    ui.set_emulacao(None, mono=8.0)
    assert all(b.alvo is None for b in bs.elementos) and ui.main.bandeiras is bs
    ui.stop_readers()
    assert abertos[-1] is None
    assert "Fulana" not in caplog.text and "Pokemon(" not in caplog.text


# ---------------------------------------------------------------- a animação


def test_sem_equipe_nada_e_desenrolam_uma_a_uma():
    bs = sb.Bandeiras()
    assert andar(bs, 0.0, 5.0)[0] == 0 and not any(b.rects() for b in bs.elementos)
    bs.definir(equipe(*(poke(k) for k in range(1, 7))))
    vistos = []
    for j in range(60):
        for b in bs.elementos:
            b.tick(10 + j / 10, None)
        vistos.append([b.passo for b in bs.elementos])
    assert all(abs(b - a) <= 1 for x, y in zip(vistos, vistos[1:], strict=False)
               for a, b in zip(x, y, strict=True))  # nada aparece de uma vez
    assert all(x == sorted(x, reverse=True) for x in vistos) and len(set(vistos[8])) > 3
    assert vistos[-1] == [sb.ABERTA] * 6


def test_vaga_vazia_fica_na_vara_e_fechar_recolhe():
    bs, b, t = aberta(poke())
    assert [x.passo for x in bs.elementos] == [sb.ABERTA] + [sb.VARA] * 5
    bs.definir(None)
    _, t = andar(bs, t, 4.0)
    assert all(x.passo == 0 and x.atual is None and not x.rects() for x in bs.elementos)
    assert andar(bs, t, 3.0)[0] == 0


def test_trocada_sobe_e_a_nova_desce():
    bs, b, t = aberta(poke(1))
    bs.definir(equipe(poke(2)))
    passos = []
    for j in range(40):
        b.tick(t + j / 10, None)
        passos.append((b.passo, b.atual.nacional))
    assert (sb.VARA, 2) in passos and passos[-1] == (sb.ABERTA, 2)
    assert all(p <= sb.VARA or n == 1 for p, n in passos[:passos.index((sb.VARA, 2))])


def test_subir_de_nivel_brilha_sem_enrolar():
    bs, b, t = aberta(poke(nivel=10))
    bs.definir(equipe(poke(nivel=11)))
    ouro, niveis = False, []
    for j in range(30):
        b.tick(t + j / 10, None)
        ouro |= b._clarao is not None and b._clarao[1]
        niveis.append(b._nivel)
        assert b.passo == sb.ABERTA
    assert ouro and niveis[2] == 10 and niveis[-1] == 11 and b._clarao is None


def test_desmaiado_cai_aos_poucos_e_levanta():
    bs, b, t = aberta(poke())
    viva = b.imagem()
    bs.definir(equipe(poke(vida=0)))
    quedas = []
    for j in range(15):
        b.tick(t + j / 10, None)
        quedas.append(b.queda)
    assert quedas[-1] == sb.QUEDA and {1, 2} <= set(quedas)
    assert b.imagem() != viva
    bs.definir(equipe(poke()))
    andar(bs, t + 1.5, 2.0)
    assert b.queda == 0


def test_brilhante_pisca_e_parada_custa_pouco():
    bs, b, t = aberta(poke(brilhante=True))
    vista = False
    for j in range(450):
        b.tick(t + j / 10, None)
        vista |= b._estrela is not None
    assert vista
    bs, b, t = aberta(poke())
    n, _ = andar(bs, t, 60.0)
    assert 0 < n <= 60  # só o balanço: no máximo uma por segundo


# ---------------------------------------------------------------- a arte


def desenho(pasta, nome, w=40, h=30, cor="#00ff00"):
    pasta.mkdir(parents=True, exist_ok=True)
    img = QImage(96, 96, QImage.Format.Format_ARGB32)
    img.fill(0)
    p = QPainter(img)
    p.fillRect(10, 20, w, h, QColor(cor))
    p.end()
    assert img.save(str(pasta / f"{nome}.png"))


def verdes(img):
    return sum(img.pixelColor(x, y) == QColor("#00ff00") for y in range(img.height())
               for x in range(img.width()))


def test_desenho_de_fora_1_para_1_ou_a_bola():
    pasta = sb.pasta_desenhos()
    assert verdes(sb.pintar_pano(poke(1), sb.carregar_desenho(poke(1)))) == 0
    desenho(pasta, "1")
    d = sb.carregar_desenho(poke(1))
    assert (d.width(), d.height()) == (40, 30)
    assert verdes(sb.pintar_pano(poke(1), d)) == 1200  # nenhum pixel reamostrado nem coberto
    assert sb.carregar_desenho(poke(1, brilhante=True)) is not None  # sem o brilhante, o comum
    assert sb.carregar_desenho(poke(1, forma=1)) is None  # outra forma: nunca o desenho errado
    desenho(pasta, "2", w=70)
    assert sb.carregar_desenho(poke(2)) is None  # não cabe 1:1
    assert sb.carregar_desenho(poke(1, ovo=True)) is None


def test_avisa_a_falta_uma_vez_sem_dizer_quem(caplog):
    caplog.set_level(logging.INFO)
    aberta(poke(77, apelido="Fulana"))
    aberta(poke(78, apelido="Fulana"))
    msgs = [r.getMessage() for r in caplog.records if r.name == sb.__name__]
    assert len(msgs) == 1 and "Fulana" not in msgs[0] and not any(c.isdigit() for c in msgs[0])


@pytest.mark.parametrize("v", [poke(nivel=100), poke(ovo=True), poke(vida=0), poke(133, forma=99)])
def test_pinta_dentro_da_caixa(v):
    _, b, _ = aberta(v)
    tela = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
    tela.fill(0)
    p = QPainter(tela)
    p.scale(1 / sp.BASE_K, 1 / sp.BASE_K)
    b.paint(p, 0.0, None)
    p.end()
    r = QRectF(b.rects()[0])
    caixa = QRectF(r.x() / sp.BASE_K, r.y() / sp.BASE_K, r.width() / sp.BASE_K, r.height() / sp.BASE_K)
    assert caixa.width() == pytest.approx(sb.LARG + 2 * sb.MARGEM) and caixa.y() == pytest.approx(sb.Y0)
    x, y = round(caixa.x()), round(caixa.y())
    assert tela.copy(x, y, round(caixa.width()), round(caixa.height())) == b.imagem()  # 1:1 na QHD
    assert caixa.bottom() <= sb.Y0 + 90 and "Teste" not in repr(b)


# ---------------------------------------------------------------- o capricho


def test_desenho_na_escala_do_molde(tmp_path):
    pasta = sb.pasta_desenhos()
    desenho(pasta, "1", w=30, h=26)
    desenho(pasta / "batalha", "1", w=70, h=76, cor="#0000ff")
    assert sb.carregar_desenho(poke(1)).size().toTuple() == (30, 26)  # a de hoje: o ícone, 1:1
    d = sb.carregar_desenho(poke(1), molde=sb.BATALHA)
    assert d.size().toTuple() == (70, 76) and d.pixelColor(5, 5) == QColor("#0000ff")
    d = sb.carregar_desenho(poke(1), molde=sb.ICONE_2X)
    assert d.size().toTuple() == (60, 52)  # cada pixel vira 2 × 2, sem filtro
    assert {d.pixelColor(x, y).name() for x in range(60) for y in range(52)} == {"#00ff00"}
    (pasta / "batalha" / "1.png").unlink()
    assert sb.carregar_desenho(poke(1), molde=sb.BATALHA).size().toTuple() == (60, 52)  # sem o de batalha
    desenho(pasta, "3", w=44, h=30)
    assert sb.carregar_desenho(poke(3), molde=sb.ICONE_2X).size().toTuple() == (44, 30)  # 2× não cabe: 1:1


@pytest.mark.parametrize("m", list(sb.MOLDES.values()))
def test_moldes_cabem_no_vao_e_acima_dela(m):
    xs = [m.x0 + i * m.passo_x for i in range(sb.N)]
    caixas = [(x - sb.MARGEM, x + m.larg + sb.MARGEM) for x in xs]
    assert caixas[0][0] >= 870 and caixas[-1][1] <= 1480  # o vão grande da viga (E1)
    assert all(a[1] <= b[0] for a, b in zip(caixas, caixas[1:], strict=False))  # nenhuma toca a vizinha
    assert sb.Y0 >= 616  # abaixo da viga da frente: na GPU ela tampa o que pende mais acima
    assert sb.Y0 + m.alt <= 746 - 6  # a bola da ponta acaba em ``alt``; a cabeça dela chega a y ≈ 746
    assert m.nivel.bottom() < m.alt
    assert m.desenho.right() < m.larg and m.nivel.y() >= m.desenho.bottom() - 2
    bs = sb.Bandeiras(rng=random.Random(1), molde=m)
    bs.definir(equipe(poke(nivel=100), poke(vida=0), poke(ovo=True)))
    andar(bs, 0.0, 8.0)
    for b in bs.elementos:
        r = b.rects()[0]
        assert r.width() == pytest.approx(sp.base(m.larg + 2 * sb.MARGEM))
        assert b.imagem().size().toTuple() == (m.larg + 2 * sb.MARGEM, m.alt + sb.QUEDA * sb.CEL)


def test_pano_em_celulas_de_2_px():
    img = sb.pintar_pano(poke(1), None, molde=sb.BATALHA, numero=False)
    for y in range(0, img.height(), 2):
        for x in range(0, img.width(), 2):
            c = img.pixel(x, y)
            assert img.pixel(x + 1, y) == c and img.pixel(x, y + 1) == c and img.pixel(x + 1, y + 1) == c


def test_vara_com_ponteiras_e_o_rolo_desce_acelerando():
    bs = sb.Bandeiras(rng=random.Random(1))
    bs.definir(equipe(poke()))
    b, alturas = bs.elementos[0], []
    for j in range(1, 40):
        b.tick(j / 10, None)
        if sb.VARA < b.passo < sb.ABERTA:
            img = b.imagem()
            alturas.append(max(y for y in range(img.height()) if img.pixelColor(sb.MARGEM + 32, y).alpha()))
    passos = [b - a for a, b in zip(alturas, alturas[1:], strict=False)]
    assert passos == sorted(passos) and passos[0] < passos[-1]  # acelera
    img = b.imagem()
    assert img.pixelColor(sb.MARGEM - 4, 4).alpha() and img.pixelColor(sb.MARGEM + sb.LARG + 2, 4).alpha()


class VentoFalso:
    """Calma até ``ini``; depois uma rajada de ``dura`` s."""

    def __init__(self, ini, dura=4.0):
        self.ini, self.dura, self.pedidos = ini, dura, []

    def forca(self, t):
        self.pedidos.append(t)
        return 1.9 if self.ini <= t < self.ini + self.dura else 1.0


def test_rajada_desce_pelo_pano_e_passa_da_esquerda_para_a_direita():
    vento = VentoFalso(20.0)
    bs = sb.Bandeiras(vento, rng=random.Random(1))
    bs.definir(equipe(*(poke(k) for k in range(1, 7))))
    calma, t = andar(bs, 0.0, 19.0)
    b = bs.elementos[0]
    assert b.onda[1] == 0
    ondas, n = set(), 0
    for j in range(1, 31):
        n += sum(x.tick(t + j / 10, None)[0] for x in bs.elementos)
        ondas.add(b.onda)
        if b.onda[1]:
            assert b._deslocamento(4) == 0 and b._deslocamento(sb.ALT - 4) != 0  # a vara fica, a ponta vai
    assert len({o[2] for o in ondas if o[1]}) >= 4  # a onda anda
    assert n <= 6 * 3 * 5 + 6  # até 5 quadros por segundo, só na rajada
    lag = [x._vento(20.05)[0] for x in bs.elementos]
    assert lag[0][1] and not lag[-1][1]  # chega primeiro à da esquerda
    _, t = andar(bs, t + 3.0, 6.0)
    assert all(x.onda[1] == 0 for x in bs.elementos)


def test_desmaiada_pende_e_a_corda_estica():
    bs, b, t = aberta(poke())
    bs.definir(equipe(poke(vida=0)))
    andar(bs, t, 2.0)
    img = b.imagem()
    assert b.queda == sb.QUEDA and b.onda == sb.NEUTRA
    esq = min(y for y in range(img.height()) if img.pixelColor(sb.MARGEM + 2, y).alpha())
    dir_ = min(y for y in range(img.height()) if img.pixelColor(sb.MARGEM + sb.LARG - 2, y).alpha())
    assert dir_ - esq >= 4  # a vara caiu do lado direito
    x = sb.MARGEM + sb.LARG - 8
    assert all(img.pixelColor(x, y).alpha() for y in range(0, 6))  # a corda esticada


def test_clarao_tem_luz_propria_e_some():
    bs = sb.Bandeiras(rng=random.Random(1))
    bs.definir(equipe(poke()))
    b, vistos = bs.elementos[0], 0
    for j in range(1, 60):
        b.tick(j / 10, None)
        base, brilho = b._imagens()
        if b._clarao is not None:
            vistos += brilho is not None
            assert b.imagem() != base
    assert vistos >= sb.CLARAO - 1
    assert b._clarao is None and b._imagens()[1] is None  # parada, nada brilha
    tela = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
    tela.fill(0)
    p = QPainter(tela)
    p.scale(1 / sp.BASE_K, 1 / sp.BASE_K)
    b.paint_brilho(p, 0.0)  # sem clarão: não pinta nada
    p.end()
    assert tela.copy(800, 580, 200, 100).allGray() and not tela.pixelColor(900, 620).alpha()


def test_o_numero_vira_dourado_quando_sobe():
    bs, b, t = aberta(poke(nivel=10))
    bs.definir(equipe(poke(nivel=11)))
    imgs = []
    for j in range(1, 14):
        b.tick(t + j / 10, None)
        imgs.append(b._imagens()[0].copy(sb.MARGEM, sb.NIVEL.y(), sb.LARG, sb.NIVEL.height()))
    ouro = QColor(sb.OURO)
    assert any(img.pixelColor(x, y) == ouro for img in imgs
               for x in range(img.width()) for y in range(img.height()))
    assert len({img.cacheKey() for img in imgs}) > 3


def test_tema_com_luz_sem_gpu_o_clarao_vai_por_cima(monkeypatch):
    """O caminho da luz por software (tema com lâmpadas, sem a GPU): o pano entra na camada iluminada e o
    clarão vem por cima dela, sem erro."""
    import dataclasses

    from PySide6.QtCore import QRect
    from wired import santuario
    from wired import santuario_textos as st

    if not santuario.camadas_ok():
        pytest.skip("sem as camadas do santuário")
    m = santuario.montagem()
    monkeypatch.setattr(santuario, "montagem", lambda: dataclasses.replace(m, luz="#ffcc88"))
    from PySide6.QtCore import QSize

    t = ts.TelaSantuario()
    t.definir_equipe(equipe(poke()))
    b = t.bandeiras.elementos[0]
    chamadas = []
    orig = b.paint_brilho
    monkeypatch.setattr(b, "paint_brilho", lambda p, mono: chamadas.append(mono) or orig(p, mono))
    d = st.dados_exemplo()
    agora = d.pop("agora")
    s = st.snapshot(d)
    quadros = {}
    for j in range(1, 80):
        b.tick(j / 10, None)
        if b.passo == sb.ABERTA and b._clarao is not None and b._clarao[0] in (2, 3) or j == 79:
            img = QImage(2560, 1440, QImage.Format.Format_RGB32)
            p = QPainter(img)
            t.paint(p, QSize(2560, 1440), s, agora, mono=j / 10, region=QRect(860, 600, 220, 120))
            p.end()
            quadros[j == 79] = img.copy(sb.X0, sb.Y0 + 10, sb.LARG, sb.ALT - 20)
    assert set(quadros) == {False, True} and quadros[False] != quadros[True] and chamadas


def test_varal_de_cenario_inteiro_desloca_as_seis():
    """A vaga ``varal`` (base 1920) vira deslocamento na grade de 2 px, medido do vão da viga do quarto."""
    k = sp.BASE_K
    assert sb.desloc_do_varal((870 * k, 616 * k, 600 * k, 84 * k)) == (0, 0)
    assert sb.desloc_do_varal((870 * k, 618 * k, 600 * k, 84 * k)) == (0, 2)
    assert sb.desloc_do_varal((900 * k, 700 * k, 600 * k, 84 * k)) == (30, 84)


def test_desloc_so_muda_enrolada_e_vai_para_os_rects():
    bs = sb.Bandeiras(rng=random.Random(1))
    bs.definir(equipe(poke()), (10, 20))
    b = bs.elementos[0]
    assert b.desloc == (10, 20)
    r = b.rects()[0]
    assert r.x() == pytest.approx(sp.base(sb.ICONE.x0 + 10 - sb.MARGEM))
    assert r.y() == pytest.approx(sp.base(sb.Y0 + 20))
    andar(bs, 0.0, 30)
    assert b.passo > 0
    bs.definir(equipe(poke()), (0, 0))  # à vista: fica onde está até enrolar
    assert b.desloc == (10, 20)
