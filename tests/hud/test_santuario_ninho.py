"""O ninho dela e os guardiões (``santuario_ninho``): a escolha, a leitura, a subida e a descida sem pulo."""

from __future__ import annotations

import json
import random
import shutil
from datetime import datetime

import pytest
from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter

from hud.wired import condessa_ator as ca
from hud.wired import diretor as dr
from hud.wired import geometria as g
from hud.wired import santuario_ninho as sn

PASSO = 1 / 30
_app = QGuiApplication.instance() or QGuiApplication([])


def _folha(pasta, nome, tam, cor):
    img = QImage(*tam, QImage.Format.Format_ARGB32)
    img.fill(QColor(cor))
    img.save(str(pasta / f"{nome}.png"))
    (pasta / f"{nome}.json").write_text(json.dumps({
        "frames": [{"frame": {"x": 0, "y": 0, "w": tam[0], "h": tam[1]}, "duration": 200}],
        "meta": {"frameTags": [{"name": "laco", "from": 0, "to": 0}]}}))


def _ninho(raiz, id_="santuario", x=1400, sobe=62, piso="baixo", folha=True):
    p = raiz / "ninhos" / id_
    p.mkdir(parents=True, exist_ok=True)
    _folha(p, "ninho", (400, 220), "#8040c0")
    _folha(p, "fada", (60, 60), "#ffe080")
    corpo = f'folha = "ninho.png"\ncaixa = [{x - 200}, 780]\n' if folha else ""
    (p / "ninho.toml").write_text(
        f'[ninho]\n{corpo}ela = [{x}, {sobe}]\npiso = "{piso}"\n' + "".join(
            f'[[guardiao]]\nnome = "f{i}"\nfolha = "fada.png"\nx = {1250 + 120 * i}\ny = 620\n'
            'flutua = [6, 4]\nluz = "#ffd890"\n' for i in range(3)))
    return p


@pytest.fixture(autouse=True)
def raiz(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_SANTUARIO_DIR", str(tmp_path))
    monkeypatch.delenv("MAGI_NO_NINHO", raising=False)
    return tmp_path


class Mundo:
    """Ela com o diretor de verdade, num relógio de mentira; confere a cada quadro que nada pula."""

    def __init__(self, atividade="acordada", geo=g.SANTUARIO, seed=3):
        self.t, self.atividade, self.fim = 100.0, atividade, None
        base = ca.CondessaAtor(relogio=lambda: self.t, diretor=False, geo=geo)
        d = dr.Diretor(random.Random(seed), rotinas=base.rotinas_disponiveis(), geo=geo, hora=lambda: 23 * 60,
                       noite_espera=(0.5, 0.6), ficar_k=0.02)
        d.atividade = lambda: self.atividade
        self.a = ca.CondessaAtor(relogio=lambda: self.t, diretor=d, geo=geo)
        self.els = self.a.elementos()
        self.altos: list[int] = []

    @property
    def alto(self):
        return self.a.altura_ninho

    def passo(self, dt=PASSO, pula=False):
        self.t += dt
        antes, lugar = self.alto, self.a.posicao[1]
        self.a.tick(self.t)
        for e in self.els:
            e.tick(self.t, None)
        self.altos.append(self.alto)
        if not pula:
            assert abs(self.alto - antes) <= 6, f"ela pulou: {antes} {self.alto} {self.a.player.tag}"
        if self.alto and self.a.posicao[1] == lugar and not self.a.teleportando:
            assert self.a.player.tag in sn.SENTADAS, f"no ar em {self.a.player.tag}"
            n = self.a.cama.ninho
            assert n.folha is None or n.fase >= sn.ERGUE_EM - 0.01

    def ate(self, cond, s=90.0, **kw):
        for _ in range(int(s / PASSO)):
            if cond():
                return
            self.passo(**kw)
        raise AssertionError(f"não chegou: {self.a.player.tag} {self.alto} {self.a.diretor.rotina}")

    def dormir(self):
        if self.a._visto is None:
            self.passo()   # o HUD já estava aberto quando a hora chegou
        self.atividade = "dormindo"
        self.ate(lambda: self.a.player.tag in ("fogueira:dormindo-sentada", "fogueira:dormindo-deitada"))


def test_escolha_do_id(raiz):
    p = raiz / "ninhos"
    assert sn.escolher("rpg", ("lumiose",)) is None
    for i in ("santuario", "lumiose", "rpg"):
        _ninho(raiz, i)
    assert sn.escolher("rpg", ("lumiose",)) == "rpg"
    assert sn.escolher("outro", ("lumiose",)) == "lumiose"
    assert sn.escolher(None, ("x",)) == "santuario"
    assert sn.escolher("../rpg", ()) == "santuario"
    assert sn.escolher("rpg", ("lumiose",), inteiro=True) == "lumiose"   # as medidas dos outros são do quarto
    assert sn.escolher("rpg", ("x",), inteiro=True) is None
    assert p.is_dir()


@pytest.mark.parametrize("toml", [
    "", "[ninho", "[ninho]\nela = [1400]", '[ninho]\nela = [1400, 62]\nfolha = "nada.png"\ncaixa = [0, 0]',
    '[ninho]\nela = [1400, 62]\nfolha = "ninho.png"', "[ninho]\nela = [1400, -5]",
    '[ninho]\nela = [1400, 62]\nfolha = "../ninho.png"\ncaixa = [0, 0]', "[ninho]\nela = [90, 62]",
    '[ninho]\nela = [1400, 62]\npiso = "lua"', '[ninho]\nela = [1400, 62]\nluz = [{x = 1, y = 2, raio = 3}]'])
def test_toml_ruim_avisa_e_fica_como_hoje(raiz, toml, caplog):
    (_ninho(raiz) / "ninho.toml").write_text(toml)
    m = Mundo()
    m.passo()
    assert m.a.cama.ninho is None and m.a.geo is g.SANTUARIO
    assert "ninho" in caplog.text


def test_guardiao_ruim_so_tira_ele(raiz, caplog):
    p = _ninho(raiz)
    t = (p / "ninho.toml").read_text().replace('"fada.png"', '"sumiu.png"', 1)
    (p / "ninho.toml").write_text(t)
    assert len(sn.carregar("santuario").guardioes) == 2 and "f0" in caplog.text


def test_noite_inteira_sem_pulo(raiz):
    _ninho(raiz)
    m = Mundo()
    m.passo()
    assert m.a.geo == g.SANTUARIO and not m.a.geo.validar()
    m.dormir()
    assert m.a.lugar == "ninho" and m.alto == 62
    chegou = [x.fase for x in m.a.cama.ninho.guardioes]
    assert chegou == [1, 1, 1]
    m.atividade = "acordada"
    m.ate(lambda: m.a.player.tag == "idle" and m.a.lugar == "casa")
    m.ate(lambda: not m.a.cama.a_vista)
    subida = [b - a for a, b in zip(m.altos, m.altos[1:], strict=False)]
    assert max(subida) <= 4 and min(subida) >= -4 and {x % 2 for x in m.altos} == {0}


def test_guardioes_chegam_um_a_um(raiz):
    _ninho(raiz)
    m = Mundo()
    m.passo()
    m.atividade = "dormindo"
    m.ate(lambda: m.a.cama.ninho.guardioes[0].fase > 0)
    assert [x.fase > 0 for x in m.a.cama.ninho.guardioes] == [True, False, False]
    m.ate(lambda: m.a.cama.ninho.guardioes[1].fase > 0)
    assert m.a.cama.ninho.guardioes[2].fase == 0


def test_fala_no_meio_da_subida_volta_dali(raiz):
    _ninho(raiz)
    m = Mundo()
    m.passo()
    m.atividade = "dormindo"
    m.ate(lambda: m.alto >= 30)
    m.a.diretor.fala(True)
    m.a.diretor.boca(0.8)
    pico = m.alto
    m.ate(lambda: m.alto == 0, 6)
    assert max(m.altos) <= pico + 14
    m.ate(lambda: m.a.player.tag == "idle", 6)   # fala de pé e de frente, como hoje


def test_fala_dormindo_desce_antes_de_levantar(raiz):
    _ninho(raiz)
    m = Mundo()
    m.dormir()
    m.a.diretor.fala(True)
    m.ate(lambda: m.a.player.tag == "idle", 12)
    assert m.alto == 0


def test_descendo_e_a_noite_volta(raiz):
    a = sn.Altura()
    a.ir(62, 62)
    vistos = [0]
    for i in range(200):
        if i in (18, 30):
            a.ir(0 if i == 18 else 62, 62)
        a.passo(PASSO)
        vistos.append(a.px)
    assert vistos[-1] == 62 and max(abs(y - x) for x, y in zip(vistos, vistos[1:], strict=False)) <= 6
    assert 0 <= min(vistos) and max(vistos) <= 62


def test_hud_abre_de_noite_ja_no_ninho(raiz):
    _ninho(raiz)
    m = Mundo("dormindo")
    m.passo(pula=True)
    assert m.a.player.tag in dr.rv.LOOPS_SONO and m.a.lugar == "ninho" and m.alto == 62
    assert m.a.cama.ninho.fase == 1 and all(x.fase == 1 for x in m.a.cama.ninho.guardioes)
    m.atividade = "acordada"
    m.ate(lambda: m.a.player.tag == "idle" and m.a.lugar == "casa")
    assert m.alto == 0


def test_so_o_lugar_sem_folha_no_andar_de_cima(raiz):
    _ninho(raiz, x=1100, sobe=20, piso="cima", folha=False)
    m = Mundo()
    m.dormir()
    assert m.a.posicao[1] == "cima" and m.alto == 20 and m.a.cama.ninho.faixa is None


def test_troca_de_cenario_dormindo(raiz):
    from dataclasses import replace

    _ninho(raiz)
    _ninho(raiz, "vila", x=1300, sobe=40)
    m = Mundo()
    m.dormir()
    m.t += PASSO
    vila = replace(g.SANTUARIO, tema="vila", pisos={**g.SANTUARIO.pisos, "baixo": 720.0})
    assert m.a.trocar_geometria(vila, m.t) == "ninho"
    m.els = m.a.elementos()
    assert m.alto == 40 and m.a.cama.saindo and m.a.dormindo and m.a.geo == vila
    m.ate(lambda: not m.a.teleportando, 8)
    m.ate(lambda: not m.a.cama.saindo and m.a.cama.ninho.fase == 1, 8)
    m.t += PASSO
    m.a.trocar_geometria(replace(vila, tema="sem-ninho", pisos=g.SANTUARIO.pisos), m.t)
    assert m.alto == 0 and m.a.dormindo
    m.els = m.a.elementos()
    m.ate(lambda: m.a.lugar == "braseiro", 8)


def test_jogo_troca_o_ninho_com_ela_em_cima(raiz):
    _ninho(raiz)
    _ninho(raiz, "rpg", sobe=50)
    _ninho(raiz, "longe", x=1100)
    m = Mundo()
    m.dormir()
    m.a.cama.pedir("rpg")
    m.t += PASSO
    m.a.tick(m.t)
    assert m.a.cama.ninho.d.id == "rpg" and [n.d.id for n in m.a.cama.saindo] == ["santuario"]
    m.els = m.a.elementos()
    for _ in range(120):   # a de antes fica embaixo até a nova estar pronta
        m.t += PASSO
        antes = m.alto
        m.a.tick(m.t)
        assert abs(m.alto - antes) <= 6
        assert max(n.fase for n in (*m.a.cama.saindo, m.a.cama.ninho)) == 1
    assert m.alto == 50 and not m.a.cama.saindo
    m.a.cama.pedir("longe")
    m.passo()
    assert m.a.cama.ninho.d.id == "rpg"   # noutro lugar: só quando ela descer
    m.atividade = "acordada"
    m.ate(lambda: m.a.lugar == "casa" and m.a.cama.ninho.d.id == "longe")


def test_pets_saem_e_nao_param_no_ninho(raiz):
    _ninho(raiz)
    m = Mundo()
    m.passo()
    gata = next((e for e in m.els if getattr(e, "NOME", "") == "gata"), None)
    if gata is None:
        pytest.skip("sem a folha da gata")
    gata.x, gata.piso = g.sp.base(1420), "baixo"
    m.dormir()
    lo, hi = m.a.cama.ninho.faixa
    for _ in range(int(40 / PASSO)):
        m.passo()
    a, b = gata.geo.faixa("gata", gata.x)
    assert gata.geo is m.a.geo and (b <= g.sp.base(lo) or a >= g.sp.base(hi))
    for pet, tab in (("gata", m.a.geo.gata_pontos), ("pikachu", m.a.geo.pikachu_pontos),
                     *m.a.geo.pets_pontos.items()):
        assert not m.a.geo.conflita(pet, *tab["ninho"], "ninho"), pet
    assert not [e for e in m.a.geo.validar() if e.startswith("vaga ninho")]
    assert "ninho" in {n for n, *_ in m.a.geo.faixas_ocupadas("baixo")}


def test_guardioes_custam_pouco(raiz):
    _ninho(raiz)
    m = Mundo("dormindo")
    m.passo(pula=True)
    m.passo()
    jogo = [False]
    m.a.diretor.jogo = lambda: jogo[0]
    camada = m.a.cama.elementos()[1]

    def quadros(s=10):
        n = 0
        for _ in range(int(s * 60)):
            m.t += 1 / 60
            m.a.cama.passo(m.t)
            n += camada.tick(m.t, None)[0]
        return n / s

    assert 1 < quadros() <= 8
    jogo[0] = True
    assert quadros() <= 2.2
    m.a.quieto = lambda: True
    assert quadros() <= 0.2


def _tela(mono=0.0, ninho=False):
    from hud.wired import tela_santuario as ts

    tela = ts.TelaSantuario()
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=g.SANTUARIO)
    tela.palco.ator = a
    a._x, a._piso = a.geo.pontos["braseiro"]
    if ninho:
        a.cama._escolher()
        a.cama._geo(True)
        a._x, a._piso = a.geo.pontos["ninho"]
    a.player.tocar("fogueira:dormindo-sentada", mono, loop=True)
    if ninho:
        a.cama.ja()
        a.cama.passo(mono)
    for e in tela.palco.elementos:
        e.tick(mono, tela.sky)
    t = QSize(1280, 720)
    img = QImage(t, QImage.Format.Format_RGB32)
    p = QPainter(img)
    p.scale(1280 / 1920, 1280 / 1920)
    tela.draw_static(p, 1280 / 1920)
    tela.set_time(datetime(2026, 12, 30, 23))
    tela.paint_scene(p, None, mono, 1280 / 1920)
    p.end()
    return img, tela


def test_sem_pasta_os_pixels_sao_os_de_hoje(raiz, monkeypatch):
    monkeypatch.setenv("MAGI_NO_NINHO", "1")
    _ninho(raiz)
    com_trava = _tela()[0]
    monkeypatch.delenv("MAGI_NO_NINHO")
    shutil.rmtree(raiz / "ninhos")
    sem, tela = _tela()
    monkeypatch.setattr(ca.santuario_ninho.Cama, "elementos", lambda self: [])
    assert sem == com_trava == _tela()[0]
    assert tela.palco.ator.geo is g.SANTUARIO


def test_ninho_atras_dela_e_o_terminal_na_frente(raiz):
    _ninho(raiz, x=1500)   # a folha vai até x 1700, por cima do terminal (1630)
    _img, tela = _tela(ninho=True)
    a = tela.palco.ator
    ordem = tela.ordem_do_palco()
    ninho, fadas = a.cama.elementos()
    pets = [i for i, e in enumerate(ordem) if hasattr(e, "NOME")]
    assert ordem.index(ninho) < min([ordem.index(a), *pets]) and ordem.index(fadas) > ordem.index(a)
    assert tela._tem_luz_propria(fadas) and not tela._tem_luz_propria(ninho)   # na GPU: camadas vivo e ela
    n = a.cama.ninho
    im = ninho._cortado(n, 0)
    assert im.pixelColor(1680 - 1300, 860 - 780).alpha() == 0 and im.pixelColor(60, 100).alpha() == 255
