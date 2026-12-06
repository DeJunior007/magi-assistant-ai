"""I5 do SDD ``santuario-cenario-inteiro`` (§3, D1 e D2): a troca com geometria nova. Ela vira areia na cor
da magia (lilás; glitch só com a roupa do Cyberpunk) e se remonta no lugar novo; se o lugar existe no
mesmo canto, fica; dormindo, muda dormindo; os pets viram areia e se remontam na vaga deles (o que não tem
lugar só some). Relógio injetado; o loft SINTÉTICO (``santuario_inteiro_sintetico``) num ``tmp_path``."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QSize
from PySide6.QtGui import QImage, QPainter
from wired import acessorio_magia as mg
from wired import condessa_ator as ca
from wired import condessa_pontos as cp
from wired import geometria, santuario
from wired import geometria_tema as gt
from wired import glitch_areia as ga
from wired import palco as palco_mod
from wired import rotinas_vida as rv
from wired import santuario_luz as luz
from wired import santuario_mudanca as mu
from wired import santuario_pecas as pc
from wired import tela_santuario as ts

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_inteiro_sintetico as sint  # noqa: E402

QHD = QSize(2560, 1440)
K = 2560 / 1920
SANT = geometria.SANTUARIO
NOME = sint.NOME


@pytest.fixture(autouse=True)
def _limpo(monkeypatch, tmp_path):
    for v in ("MAGI_ACESSORIO", "MAGI_NO_ACESSORIOS", "MAGI_NO_TELEPORTE"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("MAGI_ACESSORIOS_DIR", str(tmp_path / "fora"))
    santuario.definir_deslocamento(0, 0)
    yield
    santuario.definir_montagem(pc.PADRAO)
    santuario.definir_hora(luz.Hora())
    santuario.limpar_cache()
    cp._FRENTES.clear()


@pytest.fixture
def raiz(tmp_path) -> Path:
    sint.instalar_a_mao(tmp_path)
    return tmp_path


def _geo(bruto=None, nome="loft-teste"):
    geo, erros = gt.ler(bruto or sint.GEOMETRIA, nome)
    assert erros == []
    return geo


def _ator(geo=SANT, ponto="casa", roupa=False) -> ca.CondessaAtor:
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=geo)
    a._escala, a._origem = K, (0.0, 0.0)
    a._x, a._piso = geo.pontos[ponto]
    if roupa:
        a.definir_acessorio("cyberpunk")
        a.definir_visual(lambda im: im.rgbSwapped().convertToFormat(im.format()))
    return a


def _ate_chegar(a, mono=0.0, limite=6.0) -> float:
    while a.teleportando and mono < limite:
        a.tick(mono)
        mono += 1 / 30
    return mono


def _pintar(a, mono) -> np.ndarray:
    img = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.scale(K, K)
    a.paint(p, mono)
    p.end()
    return mg._np(img)


# ---------------------------------------------------------------- a areia em qualquer cor


def _boneco(w=40, h=80) -> QImage:
    from PySide6.QtGui import QColor

    im = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    im.fill(0)
    p = QPainter(im)
    p.fillRect(8, 6, w - 16, h - 10, QColor("#c03070"))
    p.end()
    return im


def test_a_areia_lilas_nao_tem_cor_de_glitch():
    tp = ga.Teleporte(_boneco(), (100, 300), _boneco(), (400, 120), 0.0, semente=3, cores=ga.LILAS)
    glitch_cores = {tuple(c[:3]) for c in ga.GLITCH.tinge}
    tingidos = {tuple(c[:3]) for c in tp._cor_a if tuple(c[:3]) not in {tuple(x[:3]) for x in ga.LILAS.tinge}}
    assert not (tingidos & glitch_cores)
    assert {tuple(c[:3]) for c in tp._cor_a} & {tuple(x[:3]) for x in ga.LILAS.tinge}
    fim = tp.quadro(tp.duracao + 0.05)
    assert not fim.imagem.isNull()


def test_a_areia_de_um_desenho_qualquer_que_so_some():
    tp = ga.Teleporte(_boneco(30, 30), (50, 50), None, None, 0.0, cores=ga.LILAS)
    assert tp.some and 0.5 < tp.duracao < 2.5
    assert not tp.quadro(0.6).imagem.isNull()
    assert tp.quadro(tp.duracao + 0.05).imagem.isNull()   # nada fica no fim
    with pytest.raises(ValueError):
        vazio = QImage(10, 10, QImage.Format.Format_ARGB32_Premultiplied)
        vazio.fill(0)
        ga.Teleporte(vazio, (0, 0), None, None, 0.0)


# ---------------------------------------------------------------- ela


def test_o_lugar_nao_existe_no_mesmo_canto_ela_vai_em_areia_lilas():
    a, geo = _ator(), _geo()
    assert a.trocar_geometria(geo, 0.0) == "casa"
    assert a.geo is geo and a.teleportando and a.lugar is None and a.ocupado
    assert a._teleporte[0].cores is ga.LILAS
    assert a.rects()                                           # a caixa suja existe
    _ate_chegar(a)
    assert a.lugar == "casa" and a.posicao == geo.pontos["casa"] and not a.ocupado


def test_com_a_roupa_do_cyberpunk_a_areia_e_de_glitch():
    a = _ator(roupa=True)
    a.trocar_geometria(_geo(), 0.0)
    assert a._teleporte[0].cores is ga.GLITCH


def test_o_lugar_existe_no_mesmo_canto_ela_fica():
    bruto = {**sint.GEOMETRIA, "pisos": {"baixo": 975, "cima": 560}}
    geo = _geo(bruto)
    a = _ator()
    assert a.trocar_geometria(geo, 0.0) is None
    assert a.geo is geo and not a.teleportando and a.lugar == "casa"


def test_um_lugar_de_mesmo_nome_noutro_canto():
    a, geo = _ator(ponto="varanda"), _geo()
    assert a.trocar_geometria(geo, 0.0) == "varanda"
    _ate_chegar(a)
    assert a.posicao == geo.pontos["varanda"]


def test_um_lugar_que_nao_existe_vai_para_a_casa():
    a = _ator(ponto="terminal")
    assert a.trocar_geometria(_geo(), 0.0) == "casa"


def test_dormindo_ela_muda_dormindo_para_o_ponto_da_noite():
    a = _ator(ponto="braseiro")
    a.player.tocar(rv.DS, 0.0, loop=True)
    assert a.dormindo and a.pronta_para_mudar()
    geo = _geo()
    assert a.trocar_geometria(geo, 0.0) == "lareira"
    _ate_chegar(a)
    assert a.lugar == "lareira" and a.dormindo


def test_dormindo_sem_o_ponto_da_noite_dorme_na_casa():
    bruto = {**sint.GEOMETRIA, "rotinas": {"onigiri": "casa"}}
    a = _ator(ponto="braseiro")
    a.player.tocar(rv.DS, 0.0, loop=True)
    assert a.trocar_geometria(_geo(bruto), 0.0) == "casa"
    _ate_chegar(a)
    assert a.lugar == "casa" and a.dormindo


def test_no_meio_de_um_teletransporte_chega_primeiro():
    a = _ator(roupa=True)
    a.cenario_temas = lambda: ("night-city", "base")
    assert a.ir("varanda") and a.teleportando
    a.tick(0.3)
    geo = _geo()
    a.trocar_geometria(geo, 0.4)
    assert a._teleporte[1] == "varanda"     # de lá (a varanda do quarto) à varanda nova
    _ate_chegar(a, 0.4)
    assert a.posicao == geo.pontos["varanda"]


def test_andando_a_espera_e_depois_ela_vira_areia_de_pe():
    a = _ator()
    a.player.iniciar(0.0)
    assert a.ir("braseiro") and a.ocupado
    m = mu.Mudanca(palco_mod.Palco(elementos=[]), a, _geo(), 0.0)
    assert not m.pronta(1.0) and m.pronta(mu.ESPERA_S + 0.01)
    m.fazer(mu.ESPERA_S + 0.01)
    assert a.teleportando and a.player.loop_final == "idle" and not a._passo


def test_a_areia_pinta_dentro_da_caixa_suja():
    a = _ator()
    a.trocar_geometria(_geo(), 0.0)
    mono = 0.0
    while a.teleportando:
        a.tick(mono)
        if a.teleportando:
            tela = _pintar(a, mono)
            ys, xs = np.nonzero(tela[..., 3])
            r = a.rects()[-1]
            if len(xs):
                assert r.left() * K <= xs.min() + 0.5 and xs.max() + 1 <= r.right() * K + 0.5
                assert r.top() * K <= ys.min() + 0.5 and ys.max() + 1 <= r.bottom() * K + 0.5
        mono += 1 / 30


def test_o_pior_quadro_da_areia():
    """O custo da areia dela por quadro (desenho + pintura), medido; o teto do SDD para a troca é 40 ms."""
    a = _ator()
    a.trocar_geometria(_geo(), 0.0)
    pior, mono = 0.0, 0.0
    while a.teleportando:
        a.tick(mono)
        if a.teleportando:
            t = time.perf_counter()
            _pintar(a, mono)
            pior = max(pior, time.perf_counter() - t)
        mono += 1 / 30
    print(f"\npior quadro da areia dela: {pior * 1000:.1f} ms")
    assert pior < 0.2      # folgado: a suíte roda em paralelo; o número vai para o LEIA


def test_o_diretor_passa_para_a_geometria_nova():
    import random

    from wired.diretor import Diretor

    a = _ator()
    d = Diretor(rng=random.Random(1), rotinas=a.rotinas_disponiveis(), geo=SANT)
    a.diretor = d
    geo = _geo()
    a.trocar_geometria(geo, 0.0)
    assert d.casa == "casa" and d.do_tema and d.pontos_rotina.get("noite") == "lareira"


# ---------------------------------------------------------------- os pets


def _palco_com_gata(geo=SANT):
    a = _ator(geo)
    pc_ = palco_mod.Palco(elementos=[])
    pc_.ator = a
    gatas = [e for e in pc_.elementos if isinstance(e, cp.Gata)]
    if not gatas:
        pytest.skip("sem a folha da gata")
    return a, pc_, gatas[0]


def _rodar(pc_, mono, ate):
    while mono < ate:
        pc_.tick(mono)
        mono += 1 / 30
    return mono


def test_a_gata_vira_areia_e_se_remonta_na_vaga_nova():
    a, pc_, gata = _palco_com_gata()
    geo = _geo()
    m = mu.Mudanca(pc_, a, geo, 0.0)
    m.fazer(0.0)
    assert gata not in pc_.elementos and len(m.areias) == 1
    areia = m.areias[0]
    nova = areia.pet
    assert nova is not None and nova is not gata and nova.geo is geo and nova not in pc_.elementos
    assert (nova.x, nova.piso) == geo.gata_pontos["casa"]
    _rodar(pc_, 0.0, areia.tp.duracao + 0.2)
    assert nova in pc_.elementos and areia not in pc_.elementos


def test_o_pet_sem_lugar_no_cenario_novo_so_some():
    a, pc_, gata = _palco_com_gata()
    bruto = {k: v for k, v in sint.GEOMETRIA.items() if k != "pets"}
    m = mu.Mudanca(pc_, a, _geo(bruto), 0.0)
    m.fazer(0.0)
    assert len(m.areias) == 1 and m.areias[0].pet is None and m.areias[0].tp.some
    _rodar(pc_, 0.0, m.areias[0].tp.duracao + 0.2)
    assert not [e for e in pc_.elementos if isinstance(e, (cp.Gata, mu.AreiaPet))]


def test_uma_troca_nova_no_meio_da_areia_nao_traz_o_pet_velho():
    a, pc_, _ = _palco_com_gata()
    m = mu.Mudanca(pc_, a, _geo(), 0.0)
    m.fazer(0.0)
    areia = m.areias[0]
    a._teleporte = None
    a._plano = None
    mu.Mudanca(pc_, a, SANT, 0.5).fazer(0.5)          # de volta ao quarto antes de a areia chegar
    _rodar(pc_, 0.5, 4.0)
    assert areia.pet not in pc_.elementos
    assert len([e for e in pc_.elementos if isinstance(e, cp.Gata)]) == 1


def test_os_pets_de_um_tema_sao_so_os_da_tabela():
    geo = _geo({k: v for k, v in sint.GEOMETRIA.items() if k != "pets"})
    assert gt.pets_do_tema(geo) == frozenset()
    a = _ator(geo)
    assert not [e for e in a.elementos() if isinstance(e, cp.Gata)]


def test_os_poleiros_do_tema():
    from wired import corvo_poleiros as po

    geo = _geo({**sint.GEOMETRIA, "poleiro": [{"nome": "viga", "grupo": "corrimao", "x": 1300, "y": 470}]})
    assert [p.nome for p in po.da_geometria(geo)] == ["viga"]
    assert po.da_geometria(_geo()) == ()                       # do zero, sem tabela: nenhum
    assert po.da_geometria(SANT) == po.POLEIROS["santuario"]


# ---------------------------------------------------------------- na tela


def _tela(geo=SANT):
    t = ts.TelaSantuario()
    t.palco.elementos = []
    t.palco.ator = _ator(geo)
    t._camera_tick = lambda *a: False
    return t


def _troca_ate_o_fim(t, mono, passo=1 / 30, limite=30.0):
    viu = {"areia": False, "esperou": False}
    fim = mono + limite
    while (t.troca is not None or t.palco.ator.teleportando) and mono < fim:
        t._troca_tick(mono, QHD)
        t.palco.tick(mono)
        viu["areia"] |= t.palco.ator.teleportando
        viu["esperou"] |= t.troca is not None and t.troca.passo < 0 and t.mudanca is not None
        mono += passo
    return mono, viu


def test_a_troca_na_tela_leva_ela_ao_loft_e_de_volta(raiz):
    t = _tela()
    t.trocar_tema(pc.ConfigPecas(NOME), QHD, [raiz], sincrona=True)
    mono, viu = _troca_ate_o_fim(t, 100.0)
    m = santuario.montagem()
    assert m.inteiro and t.palco.ator.geo is m.geometria and viu["areia"]
    assert t.mudanca is None and t.palco.ator.lugar == "casa"
    t.trocar_tema(pc.ConfigPecas(), QHD, [raiz], sincrona=True)
    mono, viu = _troca_ate_o_fim(t, mono)
    assert t.palco.ator.geo == SANT and viu["areia"] and not santuario.montagem().inteiro


def test_a_magia_espera_ela_ficar_de_pe(raiz):
    t = _tela()
    a = t.palco.ator
    a.player.iniciar(0.0)
    assert a.ir("braseiro")
    t.trocar_tema(pc.ConfigPecas(NOME), QHD, [raiz], sincrona=True)
    t._troca_tick(100.0, QHD)
    assert t.mudanca is not None and t.troca.passo < 0          # ela andando: a magia espera
    mono, viu = _troca_ate_o_fim(t, 100.0)
    assert viu["esperou"] and santuario.montagem().inteiro and a.geo.tema == NOME


def test_o_jogo_fecha_no_meio(raiz):
    t = _tela()
    t.ir_para(pc.ConfigPecas(NOME), QHD)
    t._pastas = [raiz]
    t.troca = None
    t.trocar_tema(pc.ConfigPecas(NOME), QHD, [raiz], sincrona=True)
    for i in range(10):
        t._troca_tick(100.0 + i * 0.05, QHD)
        t.palco.tick(100.0 + i * 0.05)
    t.ir_para(pc.ConfigPecas(), QHD)                          # fechou: a volta vem numa segunda magia
    mono = 100.5
    for _ in range(2000):
        t._troca_tick(mono, QHD)
        t.palco.tick(mono)
        if t.troca is not None and not t.troca.pronta.is_set():
            t.troca.pronta.wait(10)
        mono += 1 / 30
        if t.troca is None and not t.palco.ator.teleportando and t._proxima is None:
            break
    assert not santuario.montagem().inteiro and t.palco.ator.geo == SANT


def test_a_geometria_que_nao_valida_nao_muda_nada(raiz):
    tom = raiz / NOME / "tema.toml"
    tom.write_text(tom.read_text(encoding="utf-8").replace('noite = "lareira"', 'noite = "cozinha"'),
                   encoding="utf-8")
    t = _tela()
    t.trocar_tema(pc.ConfigPecas(NOME), QHD, [raiz], sincrona=True)
    _troca_ate_o_fim(t, 100.0)
    assert not santuario.montagem().inteiro and t.palco.ator.geo is SANT


def test_a_pose_do_final_espera_a_areia():
    from wired import santuario_finais as sf

    class Tr:
        tam, origem = QHD, (0.5, 0.6)

    a = _ator()
    a.trocar_geometria(_geo(), 0.0)
    f = sf.Final(Tr(), a, lambda: (K, (0.0, 0.0)))
    f.pose = "pulinho"
    f.avancar(5)
    assert not f._pediu
    _ate_chegar(a)
    f.avancar(6)
    assert f._pediu


def test_as_bandeiras_enrolam_no_inteiro(raiz):
    t = _tela()
    t.bandeiras = type("B", (), {"definir": lambda self, e: setattr(self, "e", e)})()
    t._equipe = "equipe"
    santuario.definir_montagem(pc.resolver(pc.ConfigPecas(NOME), [raiz]))
    t._bandeiras_por_cenario()
    assert t.bandeiras.e is None
    santuario.definir_montagem(pc.PADRAO)
    t._bandeiras_por_cenario()
    assert t.bandeiras.e == "equipe"
