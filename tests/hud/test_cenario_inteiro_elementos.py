"""I7 do SDD ``santuario-cenario-inteiro``: os elementos (``[[cenario.elemento]]``) e as lâmpadas
(``[[cenario.luz]]``) de um cenário inteiro, na CPU. A lareira SINTÉTICA acende e apaga com a noite (com o
tcham), a luz fica recortada pelo alfa da estrutura, o tema sem luzes não muda com a hora, e as chaves novas
do Lumiose: ``quando = "rotina:<nome>"``, a tag ``parada`` e a luz ligada a um elemento. Relógio injetado."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QSize
from PySide6.QtGui import QImage
from wired import geometria_tema as gt
from wired import santuario
from wired import santuario_elementos as se
from wired import santuario_luz as luz
from wired import santuario_pecas as pc

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_inteiro_check as ic  # noqa: E402
import santuario_inteiro_sintetico as sint  # noqa: E402

NOME = sint.NOME
NOITE = luz.Hora()                                       # as lâmpadas cheias
DIA = luz.Hora(lampadas=(0,) * 6)


@pytest.fixture(autouse=True)
def _limpo():
    yield
    santuario.definir_montagem(pc.PADRAO)
    santuario.definir_hora(luz.Hora())
    santuario.limpar_cache()


@pytest.fixture
def raiz(tmp_path) -> Path:
    sint.instalar_a_mao(tmp_path)
    return tmp_path


def _m(raiz):
    return pc.resolver(pc.ConfigPecas(NOME), [raiz])


# ---------------------------------------------------------------- o tema.toml


def test_a_montagem_traz_os_elementos_e_as_luzes(raiz):
    m = _m(raiz)
    assert [e.nome for e in m.elementos] == ["lareira"] and m.elementos[0].quando == "noite"
    assert m.elementos[0].folha.is_absolute() and m.elementos[0].caixa == sint.LAREIRA
    assert [(v.nome, v.elemento) for v in m.luzes] == [("lareira", "lareira"), ("spot", "")]
    assert m.usa_hora


def test_um_elemento_mudado_depois_da_conferencia_fica_de_fora(raiz):
    f = raiz / NOME / "elementos" / "lareira.png"
    f.write_bytes(f.read_bytes() + b"\0")
    m = _m(raiz)
    assert m.inteiro and m.elementos == () and [v.nome for v in m.luzes] == ["spot"]   # a luz dele sai junto


@pytest.mark.parametrize("ruim", [
    {"folha": "../fora.png"}, {"folha": "a/b/c.png"}, {"quando": "domingo"}, {"plano": "meio"},
    {"caixa": [1, 2, 3]}, {"nome": "Lareira!"},
])
def test_elemento_estranho_fica_de_fora(ruim, tmp_path):
    assert pc.ler_elementos([sint.ELEMENTO | ruim], tmp_path) == ()


def test_quando_rotina_e_aceito(tmp_path):
    (e,) = pc.ler_elementos([sint.ELEMENTO | {"quando": "rotina:cha"}], tmp_path)
    assert e.quando == "rotina:cha"


def test_luz_estranha_fica_de_fora():
    assert pc.ler_luzes([{"x": 1, "y": 2, "cor": "laranja"}, {"x": 1.5, "y": 2}, {"x": 1, "y": 2}]) == (
        pc.LuzTema("", 1, 2),)


# ---------------------------------------------------------------- a luz na CPU


def test_a_luz_recortada_pelo_alfa_e_so_de_noite(raiz):
    m = _m(raiz)
    tam = QSize(2560, 1440)
    santuario.limpar_cache()
    noite = santuario.imagens(("ambiente",), m, tam, NOITE)["ambiente"]
    santuario.limpar_cache()
    dia = santuario.imagens(("ambiente",), m, tam, DIA)["ambiente"]
    b = santuario.borda_ambiente(2560)
    assert sint.JANELAS[1][1] < 660 < sint.JANELAS[1][3]
    assert noite.pixelColor(1300 + b, 660).alpha() == 0          # a lâmpada perto da janela: o vão fica vazio
    assert noite.pixelColor(1300 + b, 560).lightness() > dia.pixelColor(1300 + b, 560).lightness()
    assert noite.pixelColor(400 + b, 1200) == dia.pixelColor(400 + b, 1200)   # longe dela, igual
    assert santuario.chave_tema("ambiente", m, NOITE) != santuario.chave_tema("ambiente", m, DIA)


def test_o_tema_sem_luzes_nao_muda_com_a_hora(raiz):
    t = raiz / NOME / "tema.toml"
    texto = t.read_text(encoding="utf-8")
    cortado = texto.split("[[cenario.luz]]")[0] + "[geometria]" + texto.split("[geometria]", 1)[1]
    t.write_text(cortado, encoding="utf-8")
    m = pc.resolver(pc.ConfigPecas(NOME), [raiz], conferir_hash=False)
    assert m.inteiro and m.luzes == () and not m.usa_hora
    assert santuario.chave_tema("ambiente", m, NOITE) == santuario.chave_tema("ambiente", m, DIA)


def test_luz_recortada_nao_passa_para_o_ceu():
    amb = QImage(400, 400, QImage.Format.Format_ARGB32_Premultiplied)
    amb.fill(0)
    for y in range(200, 400):
        for x in range(400):
            amb.setPixelColor(x, y, amb.pixelColor(x, y).fromRgb(60, 60, 60, 255))
    img, r = luz.luz_recortada(amb, 200, 200, 140, "#ffb060")
    a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), -1, 4)
    topo = 200 - r.y() - 10
    assert a[:topo, :, :3].max() == 0 and a[topo + 20:, :, :3].max() > 0


# ---------------------------------------------------------------- o elemento


def _folha(raiz):
    return se.Folha(raiz / NOME / "elementos" / "lareira.png")


class Liga:
    def __init__(self, v=False):
        self.v = v

    def __call__(self):
        return self.v


def _rodar(e, t0, t1, passo=1 / 30):
    t = t0
    while t < t1:
        e.tick(t, None)
        t += passo
    return t


def test_a_lareira_acende_com_a_noite_com_o_tcham_e_apaga(raiz):
    m = _m(raiz)
    liga = Liga(False)
    e = se.Elemento(m.elementos[0], _folha(raiz), liga, (), 0.0, surgir=False)
    assert e.estado == "apagada" and e.camada == "fundo" and e._quadro(0.0) == (0, 0.0)
    liga.v = True
    e.tick(1.0, None)
    assert e.estado == "acender"
    _rodar(e, 1.0, 1.0 + 4 * 0.09 + 0.05)
    assert e.estado == "acesa" and e.tcham is not None            # o tcham no fim do acender
    q, nivel = e._quadro(2.0)
    assert q in range(5, 13) and nivel == 1.0
    _rodar(e, 2.0, 3.0)
    assert e.tcham is None
    liga.v = False
    e.tick(3.0, None)
    assert e.estado == "apagar"
    _rodar(e, 3.0, 3.4)
    assert e.estado == "apagada"


def test_tag_unica_parada(tmp_path):
    from PIL import Image

    Image.new("RGBA", (16, 8), (200, 100, 50, 255)).save(tmp_path / "cha.png")
    (tmp_path / "cha.json").write_text(json.dumps({
        "frames": [{"frame": {"x": 0, "y": 0, "w": 16, "h": 8}, "duration": 1000}],
        "meta": {"frameTags": [{"name": "parada", "from": 0, "to": 0}]}}), encoding="utf-8")
    d = pc.ElementoTema("cha", tmp_path / "cha.png", (10, 10, 16, 8))
    e = se.Elemento(d, se.Folha(d.folha), lambda: False, (), 0.0, surgir=False)
    assert e.estado == "parada" and e._quadro(5.0) == (0, 1.0)
    assert se.conferir_folha(d.folha, d.caixa) == []


def test_quando_rotina_liga_com_ela_no_ponto():
    class D:
        rotina = None

    class A:
        diretor, lugar = D(), "casa"
        geo = gt.ler(sint.GEOMETRIA | {"rotinas": {"cha": "lareira"}}, "t")[0]

    a = A()
    f = se.ligado_por("rotina:cha", lambda: False, a)
    assert not f()
    a.diretor.rotina = "cha"
    assert not f()                         # a caminho
    a.lugar = "lareira"
    assert f()


def test_surge_em_pontilhado_e_some_saindo_do_palco(raiz):
    m = _m(raiz)
    e = se.Elemento(m.elementos[0], _folha(raiz), lambda: True, (), 0.0, surgir=True)

    class P:
        elementos = [e]

    e.palco = P()
    assert e._fase_surge(0.1) is not None
    _rodar(e, 0.0, se.SURGE_S + 0.1)
    assert e.surge is None and e.tcham is not None
    e.sumir(2.0)
    _rodar(e, 2.0, 2.0 + se.SURGE_S + 0.1)
    assert e.removido and e not in P.elementos


def test_a_luz_ligada_ao_elemento_segue_o_nivel_dele(raiz):
    m = _m(raiz)
    amb = QImage(str(m.pilha[0].caminho)).convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    (el,) = se.criar(m, lambda: True, None, amb, 0.0, surgir=False)
    assert len(el.luzes) == 1 and el.estado == "acesa"
    r = el.rects()[0]
    assert r.width() * 4 / 3 >= 2 * 160 - 10                     # a caixa suja cobre a luz


# ---------------------------------------------------------------- na tela


def test_a_tela_poe_e_tira_os_elementos(raiz):
    from wired import santuario_luz as sl
    from wired import tela_santuario as ts

    t = ts.TelaSantuario()
    t.palco.elementos = []
    t.definir_montagem(_m(raiz))   # abrindo o HUD: já está lá
    els = [e for e in t.palco.elementos if isinstance(e, se.Elemento)]
    assert [e.nome for e in els] == ["lareira"] and els[0].surge is None
    t.palco.elementos = [e for e in t.palco.elementos if not isinstance(e, se.Elemento)]
    t._elementos_de = None
    t._static = object()   # numa troca, com a tela já à vista: surge com a animação
    t._por_chamas()
    els = [e for e in t.palco.elementos if isinstance(e, se.Elemento)]
    assert [e.nome for e in els] == ["lareira"] and els[0].surge is not None
    assert not [e for e in t.palco.elementos if isinstance(e, sl.Chama)]
    t.definir_montagem(pc.PADRAO)
    assert els[0].surge is not None and not els[0].surge[1]       # sumindo
    _rodar(els[0], els[0].surge[0], els[0].surge[0] + se.SURGE_S + 0.1)
    assert not [e for e in t.palco.elementos if isinstance(e, se.Elemento)]


# ---------------------------------------------------------------- a T1


def _conf(tabelas, pasta):
    est = sint._estrutura()
    x, y, w, h = sint.POR_CIMA
    return ic.conferir(NOME, tabelas, est, {}, {"cima": (est[y:y + h, x:x + w], x, y)}, [], elementos=pasta)


def test_a_t1_confere_os_elementos(tmp_path):
    import tomllib

    pasta = sint.gravar(tmp_path / "o") / "cenario"
    tab = tomllib.loads(sint.tema_toml())
    assert _conf(tab, pasta)[0].resultado == "ok"
    caixa = json.loads(json.dumps(tab))
    caixa["cenario"]["elemento"][0]["caixa"] = [1640, 860, 100, 130]
    assert any("caixa" in m for m in _conf(caixa, pasta)[0].motivos)
    rot = json.loads(json.dumps(tab))
    rot["cenario"]["elemento"][0]["quando"] = "rotina:petala"
    assert any("rotina" in m for m in _conf(rot, pasta)[0].motivos)
    luz_ = json.loads(json.dumps(tab))
    luz_["cenario"]["luz"][0]["elemento"] = "vela"
    assert any("vela" in m for m in _conf(luz_, pasta)[0].motivos)
    js = pasta / "elementos" / "lareira.json"
    d = json.loads(js.read_text(encoding="utf-8"))
    d["meta"]["frameTags"] = d["meta"]["frameTags"][:2]
    js.write_text(json.dumps(d), encoding="utf-8")
    assert any("tags" in m for m in _conf(tab, pasta)[0].motivos)


def test_quando_lista_noite_e_cha(tmp_path):
    """(I10) A lareira holo de Night City: acesa na noite **e** no chá (``quando`` em lista)."""
    (e,) = pc.ler_elementos([sint.ELEMENTO | {"quando": ["noite", "rotina:cha"]}], tmp_path)
    assert e.quando == "noite|rotina:cha"
    assert pc.ler_elementos([sint.ELEMENTO | {"quando": ["noite", "domingo"]}], tmp_path) == ()

    class D:
        rotina = None

    class A:
        diretor, lugar = D(), "lareira"
        geo = gt.ler(sint.GEOMETRIA | {"rotinas": {"cha": "lareira"}}, "t")[0]

    noite = [False]
    f = se.ligado_por(e.quando, lambda: noite[0], A())
    assert not f()
    A.diretor.rotina = "cha"
    assert f()
    A.diretor.rotina = None
    noite[0] = True
    assert f()
