"""Enfeites por gênero no quarto padrão (2026-12-08): o mapa de vagas, o ``enfeites.toml``, a escolha pelo
jogo, os enfeites no palco (entrar com tcham, laço, "às vezes", sair, o céu recortado, o brilho) e a tela.
Arte sintética (retângulos), relógio injetado."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from wired import santuario_enfeites as se
from wired import santuario_generos as sg
from wired.acessorio_regra import Info, Jogo

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_enfeites_check as ec  # noqa: E402

STEAM = Jogo("steam", "990001", "Jogo Inventado")


@pytest.fixture
def raiz(tmp_path, monkeypatch):
    """``MAGI_SANTUARIO_DIR`` de mentira, com os gêneros sintéticos em ``generos/``."""
    monkeypatch.setenv("MAGI_SANTUARIO_DIR", str(tmp_path))
    r = tmp_path / "generos"
    ec.sintetico(r)
    return r


class Palco:
    def __init__(self):
        self.elementos = []


def _toml(raiz: Path, id_: str, texto: str) -> None:
    (raiz / id_).mkdir(parents=True, exist_ok=True)
    (raiz / id_ / sg.ARQUIVO).write_text(texto, encoding="utf-8")


# ---------------------------------------------------------------- o mapa de vagas


def test_as_vagas_cabem_no_quarto_e_o_plano_cabe_nas_vagas():
    quarto = QRect(760, 160, 1340, 850)
    for v in sg.VAGAS.values():
        assert quarto.contains(QRect(*v.caixa)), v.nome
        assert v.apoio in ("chao", "pendurada", "parede", "livre") and v.plano in sg.PLANOS
    for g, itens in ec.PLANO.items():
        assert g in sg.IDS_GENERO
        quarto_n = [i for i in itens if i[1] != "ceu-alto"]
        assert len(quarto_n) <= sg.max_quarto(g) and len(itens) - len(quarto_n) <= sg.MAX_CEU
        for nome, vaga, w, h, _ex in itens:
            if vaga != "ceu-alto":
                assert sg.dentro(sg.caixa_na_vaga(sg.VAGAS[vaga], w, h), sg.VAGAS[vaga]), (g, nome)
        vagas = [i[1] for i in itens]
        assert len(vagas) == len(set(vagas)), f"{g}: duas peças na mesma vaga"


def test_os_extras_somam_aos_aprovados():
    """Tarde de 2026-12-08: os extras somam (nenhum aprovado sai) e o limite sobe só nesses gêneros."""
    extras = {g: [i[0] for i in ec.PLANO[g] if i[4].get("extra")] for g in ec.PLANO}
    assert {g: len(v) for g, v in extras.items() if v} == {"jrpg": 3, "cartas": 2, "narrativa": 1, "rpg": 1}
    for g in ec.PLANO:
        sem = [i for i in ec.PLANO[g] if i[1] != "ceu-alto" and not i[4].get("extra")]
        assert len(sem) <= sg.MAX_QUARTO, g
        assert ec.plano(g, extras=False) == [i for i in ec.PLANO[g] if not i[4].get("extra")]
    assert "grimorio" in [i[0] for i in ec.plano("rpg")]
    assert sg.max_quarto("luta") == sg.MAX_QUARTO and sg.max_quarto("jrpg") == 7


def test_as_vagas_de_baixo_ficam_acima_da_cabeca_dela_ou_de_pe_no_piso():
    """Pendurado na viga do meio acaba na altura do topo da cabeça dela (y ~748); o que vai no chão pisa na linha do
    braseiro (~986, no piso, e não em cima da grade) e deixa a escada (x 1850..1990) livre."""
    for nome in ("varal", "varal-curto"):
        x, y, w, h = sg.VAGAS[nome].caixa
        assert y + h <= 765
    for nome in ("chao-meio", "chao-esq", "parede"):
        x, y, w, h = sg.VAGAS[nome].caixa
        assert 980 <= y + h <= 995 and sg.VAGAS[nome].plano == "atras"
        assert x + w <= 1850 or x >= 1990


# ---------------------------------------------------------------- o toml


def test_ler_o_toml_sintetico_e_os_erros(raiz, caplog):
    enf = sg.ler("rpg", raiz)
    assert [d.nome for d in enf.defs] == ["espada-e-escudo", "mapa-do-mundo", "grimorio", "orbe", "dado-d20",
                                         "dragao"]
    dragao = enf.defs[-1]
    assert dragao.ceu and len(dragao.rota) == 3 and dragao.primeira == 20
    orbe = enf.defs[3]
    assert orbe.plano == "frente" and orbe.brilho is not None and orbe.luz.cor == "#b080ff"
    assert sg.ler("nao-existe", raiz) is None
    assert sg.ler("../fora", raiz) is None
    _toml(raiz, "luta", """
[[enfeite]]
nome = "a"
vaga = "nenhuma"
folha = "a.png"
[[enfeite]]
nome = "b"
vaga = "varal"
folha = "b.png"
caixa = [100, 100, 10, 10]
[[enfeite]]
nome = "c"
vaga = "varal"
folha = "../c.png"
[[enfeite]]
nome = "d"
vaga = "varal"
folha = "d.png"
[[enfeite.vez]]
tag = "laco"
""")
    assert sg.ler("luta", raiz).defs == ()
    assert "fora da vaga" in caplog.text
    um = '[[enfeite]]\nnome = "e{}"\nvaga = "varal"\nfolha = "e.png"\n'
    _toml(raiz, "luta", "".join(um.format(i) for i in range(6)))
    assert len(sg.ler("luta", raiz).defs) == sg.MAX_QUARTO
    _toml(raiz, "jrpg", "".join(um.format(i) for i in range(9)))
    assert len(sg.ler("jrpg", raiz).defs) == sg.max_quarto("jrpg") == 7
    _toml(raiz, "luta", "isto não é toml [")
    assert sg.ler("luta", raiz).defs == ()


# ---------------------------------------------------------------- a escolha


def test_escolher_pelo_genero_com_pasta():
    pastas = {"rpg", "sobrevivencia", "jrpg"}
    tem = pastas.__contains__
    assert sg.escolher(STEAM, Info(generos=("RPG",)), tem_pasta=tem) == "rpg"
    # Roguelike (cartas) sem pasta: desce para o próximo gênero (RPG)
    assert sg.escolher(STEAM, Info(generos=("RPG",), tags=("Roguelike",)), tem_pasta=tem) == "rpg"
    assert sg.escolher(STEAM, Info(generos=("Action",)), tem_pasta=tem) is None
    assert sg.escolher(Jogo("minecraft", None, "MINECRAFT"), tem_pasta=tem) == "sobrevivencia"
    assert sg.escolher(None, tem_pasta=tem) is None
    # a correção local manda
    assert sg.escolher(STEAM, Info(generos=("RPG",)), correcao="jrpg", tem_pasta=tem) == "jrpg"


def test_um_especifico_nao_ganha_os_enfeites_do_genero():
    """Witcher, Pokémon, LEGO…: os deles vêm depois; os do gênero não se misturam com o jogo."""
    tem = {"rpg", "jrpg", "aventura"}.__contains__
    witcher = Jogo("steam", "292030", "The Witcher 3: Wild Hunt")
    assert sg.escolher(witcher, Info(generos=("RPG",)), tem_pasta=tem) is None
    assert sg.escolher(Jogo("emulador", None, "Pokemon Inventado", pokemon=True), tem_pasta=tem) is None
    lego = Jogo("steam", "1", "LEGO Inventado")
    assert sg.escolher(lego, Info(generos=("Adventure",)), tem_pasta=tem) is None
    assert sg.escolher(Jogo("emulador", None, "Outro"), tem_pasta=tem) == "aventura"
    tem2 = {"witcher", "rpg"}.__contains__   # com a pasta dele, ele ganha os dele
    assert sg.escolher(witcher, Info(generos=("RPG",)), tem_pasta=tem2) == "witcher"


class Loja:
    def __init__(self, info):
        self._info, self.chamadas = info, 0

    def info(self, appid):
        self.chamadas += 1
        return self._info

    def correcao(self, appid):
        return None


def test_enfeites_do_jogo_entra_em_5_s_e_sai_em_2_5_s(raiz):
    loja = Loja(Info(generos=("RPG",)))
    ej = sg.EnfeitesDoJogo(loja, raiz=raiz)
    assert ej.atualizar([STEAM], 0.0) is None
    assert ej.atualizar([STEAM], 4.9) is None
    assert ej.atualizar([STEAM], 5.0) == "rpg"
    assert ej.atualizar([], 6.0) == "rpg"
    assert ej.atualizar([], 8.5) is None


def test_sem_pasta_nenhuma_a_loja_nem_e_consultada(tmp_path):
    loja = Loja(Info(generos=("RPG",)))
    ej = sg.EnfeitesDoJogo(loja, raiz=tmp_path / "generos")
    for t in range(30):
        assert ej.atualizar([STEAM], float(t)) is None
    assert loja.chamadas == 0


# ---------------------------------------------------------------- no palco


def _gerente(raiz, ambiente=None):
    return se.Gerente(raiz=raiz, ambiente=ambiente, sincrono=True)


def _alfa(img: QImage, x: int, y: int) -> int:
    return img.pixelColor(x, y).alpha()


def _bruto(img: QImage, x: int, y: int) -> tuple[int, int, int, int]:
    """(b, g, r, a) como estão na memória (pré-multiplicados): o ``pixelColor`` zera a cor sem alfa."""
    i = y * img.bytesPerLine() + 4 * x
    return tuple(bytes(img.constBits())[i:i + 4])


def _pintar(e, mono, brilho=True, so_brilho=False) -> QImage:
    img = QImage(QSize(2560, 1440), QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.scale(2560 / 1920, 2560 / 1920)   # a tela pinta na base 1920
    if so_brilho:
        e.paint_brilho(p, mono)
    else:
        e.paint(p, mono, None, brilho=brilho)
    p.end()
    return img


def test_entram_um_por_um_com_pontilhado_e_tcham_e_saem(raiz):
    palco, g = Palco(), _gerente(raiz)
    g.pedir("luta")
    assert g.passo(palco, True, 0.0) == 0.0
    els = g.elementos
    assert [e.d.nome for e in els] == ["saco-de-pancada", "cinturao", "placa-ko", "luvas"]
    assert all(e in palco.elementos for e in els)
    assert [round(e.inicio, 2) for e in els] == [0.0, 0.35, 0.7, 1.05]
    saco = els[0]
    cx, cy = saco.p.caixa[0] + 30, saco.p.caixa[1] + 80
    assert _alfa(_pintar(els[1], 0.1), els[1].p.caixa[0] + 20, els[1].p.caixa[1] + 20) == 0  # ainda não
    meio = _pintar(saco, 0.3)
    x0, y0, w, h = saco.p.caixa
    cheios = sum(_alfa(meio, x, y) > 0 for x in range(x0, x0 + w, 2) for y in range(y0, y0 + h, 2))
    assert 0 < cheios < (w // 2) * (h // 2)   # o pontilhado: uns pontos sim, outros não
    saco.tick(0.3, None)
    assert saco.tcham is None
    saco.tick(0.7, None)   # acabou o pontilhado e o entrar (2 × 0,16 s): tcham
    assert saco.tcham == pytest.approx(0.6)
    assert _alfa(_pintar(saco, 1.0), cx, cy) == 255
    assert saco.camada == "fundo" and els[2].camada == "fundo"
    # o jogo fechou: somem (sair + pontilhado) e saem do palco
    g.pedir(None)
    g.passo(palco, True, 5.0)
    assert g.elementos == [] and g.mostrando is None
    for t in (5.0, 5.5, 6.0, 6.5, 7.0, 8.0):
        for e in list(palco.elementos):
            e.tick(t, None)
    assert palco.elementos == []


def test_o_laco_de_todos_troca_no_mesmo_tick(raiz):
    """Com os 7 do JRPG parados no laço, os quadros trocam juntos: 5 prazos/s, não um por enfeite."""
    palco, g = Palco(), _gerente(raiz)
    g.pedir("jrpg")
    g.passo(palco, True, 0.0)
    els = g.elementos
    assert len(els) == 7
    for e in els:
        e._prox = {}   # sem "às vezes" nesta conta
    prazos = set()
    t = 10.0
    while t < 12.0:
        mudou = [e.tick(t, None) for e in els]
        assert all(m for m, _p in mudou) or not any(m for m, _p in mudou)
        prazos |= {round(p, 6) for _m, p in mudou}
        t = min(p for _m, p in mudou)
    assert len(prazos) <= 11 and all(abs(p / se.LACO_MIN_S - round(p / se.LACO_MIN_S)) < 1e-6 for p in prazos)


def test_quem_nao_apareceu_ainda_sai_sem_animacao(raiz):
    palco, g = Palco(), _gerente(raiz)
    g.pedir("luta")
    g.passo(palco, True, 0.0)
    g.pedir(None)
    g.passo(palco, True, 0.1)   # o jogo fechou antes de todos entrarem
    for e in list(palco.elementos):
        e.tick(0.1, None)
    assert [e.d.nome for e in palco.elementos] == ["saco-de-pancada"]


def test_o_frente_vai_depois_dela_e_pode_false_tira(raiz):
    palco, g = Palco(), _gerente(raiz)
    palco.elementos = ["pet"]
    g.pedir("party")
    g.passo(palco, True, 0.0)
    bolo = next(e for e in g.elementos if e.d.nome == "bolo")
    assert bolo.camada == "cima" and palco.elementos[-1] is bolo
    assert palco.elementos.index("pet") > palco.elementos.index(g.elementos[0])   # o de trás vem antes do pet
    g.passo(palco, False, 1.0)   # um tema de jogo ou um cenário inteiro entrou
    assert g.mostrando is None and all(e.saida is not None for e in palco.elementos if e != "pet")
    g.passo(palco, True, 10.0)   # voltou o quarto padrão: entram de novo (a pasta já está em memória)
    assert g.mostrando == "party"


def test_as_vezes_toca_a_tag_num_intervalo_sorteado(raiz):
    palco, g = Palco(), _gerente(raiz)
    g.pedir("jrpg")
    g.passo(palco, True, 0.0)
    slime = next(e for e in g.elementos if e.d.nome == "slime")
    pula = slime.p.folha.tags["pula"]
    laco = slime.p.folha.tags["laco"]
    quando = slime._prox["pula"]
    assert 30 <= quando - slime._laco_t0 <= 90
    assert slime._estado(quando - 1)[0] in laco
    assert slime._estado(quando + 0.01)[0] in pula
    depois = quando + 0.4
    assert slime._estado(depois)[0] in laco
    assert slime._prox["pula"] >= depois + 30 - 0.4   # a próxima, sorteada de novo
    _mudou, prazo = slime.tick(quando - 5, None)
    assert prazo <= quando - 5 + se.LACO_MIN_S + 1e-6


def _claro(c: QColor) -> bool:
    """O miolo do brilho sintético (``#fff6c0``), com o halo somado por cima."""
    return c.red() >= 250 and c.green() >= 240 and c.blue() >= 185


def test_o_brilho_vai_a_parte_e_a_luz_tambem(raiz):
    palco, g = Palco(), _gerente(raiz)
    g.pedir("luta")
    g.passo(palco, True, 0.0)
    placa = next(e for e in g.elementos if e.d.nome == "placa-ko")
    x, y, w, h = placa.p.caixa
    miolo = (x + w // 2, y + h // 2)
    so_desenho = _pintar(placa, 5.0, brilho=False)
    brilho = _pintar(placa, 5.0, so_brilho=True)
    assert not _claro(so_desenho.pixelColor(*miolo))
    assert _claro(brilho.pixelColor(*miolo))
    lx, ly = placa.d.luz.x + 60, placa.d.luz.y   # o halo passa da caixa
    assert sum(_bruto(brilho, lx, ly)[:3]) > 0 and _alfa(so_desenho, lx, ly) == 0
    # o halo só soma luz: sem alfa, a camada ``vivo`` da GPU (cor·(1−a) + rgb) não escurece o quadrado dele
    assert _bruto(brilho, lx, ly)[3] == 0
    canto = placa.p.luz[1].topLeft()
    assert _bruto(brilho, canto.x() + 1, canto.y() + 1) == (0, 0, 0, 0)
    # e liso: sem os anéis pontilhados (dois vizinhos no mesmo raio dão quase a mesma luz)
    cx, cy = placa.d.luz.x, placa.d.luz.y
    for dx in (10, 30, 50):
        a, b = _bruto(brilho, cx + dx, cy - 1), _bruto(brilho, cx + dx, cy + 1)
        assert all(abs(u - v) <= 3 for u, v in zip(a, b, strict=True))
    tudo = _pintar(placa, 5.0)   # na CPU vai tudo junto
    assert _claro(tudo.pixelColor(*miolo))


def test_o_ceu_passa_de_vez_em_quando_so_nas_aberturas(raiz):
    amb = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
    amb.fill(QColor("#402060"))
    p = QPainter(amb)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
    p.fillRect(QRect(800, 185, 700, 255), Qt.GlobalColor.transparent)   # só a metade esquerda é aberta
    p.end()
    palco, g = Palco(), _gerente(raiz, ambiente=lambda: amb)
    g.pedir("rpg")
    g.passo(palco, True, 0.0)
    drag = next(e for e in g.elementos if e.d.ceu)
    assert drag.caixa(10.0) is None and drag.rects() == []   # antes da primeira passagem
    assert _pintar(drag, 10.0).isNull() is False
    t = drag._prox_voo
    drag.tick(t, None)
    r = drag.caixa(t + 2.0)
    assert r is not None and r.x() % 2 == 0 and r.y() % 2 == 0   # anda em células inteiras
    img = _pintar(drag, t + 2.0)
    dentro = [(x, y) for x in range(r.x(), r.right(), 4) for y in range(r.y(), r.bottom(), 4)]
    assert any(_alfa(img, x, y) for x, y in dentro if x < 1500)
    assert not any(_alfa(img, x, y) for x, y in dentro if x >= 1500)   # o quarto tampa
    drag.tick(t + 2.0, None)
    drag.tick(t + 2.2, None)
    assert drag.rects()   # onde estava e onde está
    fim = t + drag._comp / drag.d.velocidade + 0.1
    drag.tick(fim, None)
    assert drag.caixa(fim) is None and drag._prox_voo >= fim + 120 - 0.2


def test_sem_a_pasta_nada_muda(tmp_path):
    palco, g = Palco(), _gerente(tmp_path / "generos")
    palco.elementos = ["x"]
    g.pedir("luta")
    g.passo(palco, True, 0.0)
    assert palco.elementos == ["x"] and g.elementos == []


def test_folha_ruim_so_tira_aquele(raiz, caplog):
    (raiz / "luta" / "luvas.json").write_text("{}", encoding="utf-8")
    palco, g = Palco(), _gerente(raiz)
    g.pedir("luta")
    g.passo(palco, True, 0.0)
    assert [e.d.nome for e in g.elementos] == ["saco-de-pancada", "cinturao", "placa-ko"]
    assert "luvas" in caplog.text


# ---------------------------------------------------------------- na tela


@pytest.fixture
def tela(raiz):
    from wired import tela_santuario as ts

    t = ts.TelaSantuario()
    t.enfeites = se.Gerente(raiz=raiz, sincrono=True)
    return t


def test_a_tela_poe_os_enfeites_no_quarto_padrao_e_tira_com_o_tema_do_jogo(tela):
    tam = QSize(2560, 1440)
    tela.pedir_enfeites("fazenda")
    tela.scene_tick(0.0, tam)
    nomes = {getattr(e, "d", None) and e.d.nome for e in tela.palco.elementos}
    assert {"horta", "galinha", "espantalho", "regador-e-caixa"} <= nomes
    tela.scene_tick(3.0, tam)
    horta = next(e for e in tela.enfeites.elementos if e.d.nome == "horta")
    x, y, w, h = horta.p.caixa
    com = _tela_pintada(tela, tam, 3.0)
    from wired import tela_santuario as ts

    sem = _tela_pintada(ts.TelaSantuario(), tam, 3.0)
    assert com.pixelColor(x + w // 2, y + h // 2) != sem.pixelColor(x + w // 2, y + h // 2)
    assert com.pixelColor(x - 40, y + h // 2) == sem.pixelColor(x - 40, y + h // 2)
    tela._jogo = {"cenario": "um-tema"}   # o tema de um jogo vale: os enfeites saem
    tela.scene_tick(4.0, tam)
    assert tela.enfeites.mostrando is None
    tela.troca = object()   # durante a magia de uma troca nada entra
    tela._jogo = None
    tela._enfeites_tick(10.0)
    assert tela.enfeites.mostrando is None
    tela.troca = None
    tela.scene_tick(11.0, tam)
    assert tela.enfeites.mostrando == "fazenda"


def _tela_pintada(tela, tam: QSize, mono: float) -> QImage:
    from wired.main_screen import Snapshot

    img = QImage(tam, QImage.Format.Format_RGB32)
    p = QPainter(img)
    tela.paint(p, tam, Snapshot(), mono=mono)
    p.end()
    return img


def test_o_hud_pede_os_enfeites_na_vez_das_bandeiras(raiz, monkeypatch):
    from wired.fila_jogo import ESPERA_S, FilaJogo
    from wired.integration import WiredUI

    monkeypatch.setenv("MAGI_HUD_TELA", "santuario")
    monkeypatch.setenv("MAGI_NO_CONDESSA", "1")
    ui = WiredUI()
    ui.fila = FilaJogo(folga={"cenario": 1.0, "roupa": 1.0, "bandeiras": 4.0, "pikachu": 0.0})
    pedidos = []
    ui.main.pedir_enfeites = pedidos.append
    mine = (None, "MINECRAFT")
    ui.set_jogo(mine, None, 0.0)
    ui.fila.abertura_acabou(0.0)
    for t in range(1, int(ESPERA_S) + 1):
        ui.set_jogo(mine, None, float(t))
    assert set(pedidos) == {None}   # o cenário saiu, a roupa ainda não
    for t in range(int(ESPERA_S) + 1, int(ESPERA_S) + 4):
        ui.set_jogo(mine, None, float(t))
    assert pedidos[-1] == "sobrevivencia" and "bandeiras" in ui._liberadas
    for t in (30.0, 31.0, 32.0, 32.6):   # fechou: sai em 2,5 s, sem esperar a fila
        ui.set_jogo(None, None, t)
    assert pedidos[-1] is None


def test_na_gpu_o_desenho_vai_na_camada_dela_e_o_brilho_no_vivo(raiz):
    """O ``LuzGpu._pintar`` escolhe pelo que o elemento tem: sem ``nivel_luz`` e sem "luz própria", com
    ``paint_brilho`` → ``paint(..., brilho=False)`` na camada dela (recebe a luz e a profundidade do shader) e
    ``paint_brilho`` na ``vivo`` (não escurece)."""
    from wired import tela_santuario as ts

    palco, g = Palco(), _gerente(raiz)
    g.pedir("rpg")
    g.passo(palco, True, 0.0)
    for e in g.elementos:
        assert not hasattr(e, "nivel_luz") and hasattr(e, "paint_brilho") and e.plano == "ambiente"
        assert not ts.TelaSantuario._tem_luz_propria(e)
