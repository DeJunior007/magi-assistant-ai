"""As três camadas do santuário com tema: padrão igual, independência, recusa, troca animada, luz por hora,
T1."""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from PySide6.QtCore import QSize
from PySide6.QtGui import QImage, QPainter
from wired import condessa_ator as ca
from wired import geometria, santuario
from wired import santuario_luz as luz
from wired import santuario_pecas as pc
from wired import santuario_pontos as sp
from wired import santuario_textos as st
from wired import tela_santuario as ts

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_pecas_tema as t1  # noqa: E402
import santuario_tema_sintetico as sint  # noqa: E402

QHD = QSize(2560, 1440)
pytestmark = pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")
TEMA = sint.NOME


@pytest.fixture(scope="module")
def raiz(tmp_path_factory) -> Path:
    r = tmp_path_factory.mktemp("temas")
    sint.instalar(r)
    return r


@pytest.fixture(autouse=True)
def _limpo():
    santuario.definir_deslocamento(0, 0)
    yield
    santuario.definir_montagem(pc.PADRAO)
    santuario.definir_hora(luz.Hora())
    santuario.limpar_cache()
    from wired import condessa_pontos as cp

    cp._FRENTES.clear()


def _tela(ator=True):
    t = ts.TelaSantuario()
    t.palco.elementos = []
    if ator:
        t.palco.ator = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=geometria.SANTUARIO)
    t._camera_tick = lambda *a: False  # a câmera e ela paradas: só a troca mexe na tela
    t.palco.tick = lambda mono: (False, mono + 1)
    return t


def _snap(agora):
    d = st.dados_exemplo()
    d.pop("agora")
    return st.snapshot(d), agora


def _np(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format.Format_RGBA8888)
    return np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.width(), 4).copy()


def _pintar(t, hora="13:00", mono=0.0) -> np.ndarray:
    h, m = map(int, hora.split(":"))
    sn, agora = _snap(datetime(2026, 12, 2, h, m))
    img = QImage(QHD, QImage.Format.Format_RGB32)
    p = QPainter(img)
    t.paint(p, QHD, sn, agora, mono=mono)
    p.end()
    a = _np(img)
    # o clima do topo aparece no primeiro ``scene_tick`` (a tela nova ainda não o mostra): fora da comparação
    c = ts.dev_rect(ts.CAIXAS_RECT["clima"], QHD.width() / 1920)
    a[c.top():c.bottom() + 1, c.left():c.right() + 1] = 0
    return a


def _fundo(t) -> np.ndarray:
    return _np(t.static_pixmap(QHD).toImage())


# ---------------------------------------------------------------- o padrão


def test_sem_tema_o_fundo_sao_os_webp_em_qualquer_hora():
    pasta = pc.PASTA_IMAGENS
    esperado = QImage(QHD, QImage.Format.Format_RGB32)
    p = QPainter(esperado)
    for n in ("ceu", "ambiente"):
        p.drawImage(
            0, 0, QImage(str(pasta / f"{n}.webp")).convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        )
    p.end()
    t = _tela(ator=False)
    assert pc.resolver(pc.ConfigPecas()) is pc.PADRAO
    for hora in ("03:00", "13:00", "18:30"):
        _pintar(t, hora)
        assert (_fundo(t)[..., :3] == _np(esperado)[..., :3]).all(), hora
    assert santuario.frentes(pc.PADRAO, QHD) == {}


def test_sem_tema_a_hora_nao_refaz_o_fundo_nem_repinta_a_tela():
    t = _tela()
    _pintar(t, "13:00")
    chave = t.static_pixmap(QHD).cacheKey()
    sn, _ = _snap(None)
    for h, m in ((17, 30), (18, 30), (23, 0)):
        rs = t.dirty_regions(sn, datetime(2026, 12, 2, h, m), QHD)
        assert all(r.width() < 2560 for r in rs)
        assert t.static_pixmap(QHD).cacheKey() == chave


# ---------------------------------------------------------------- independência, recusa e reserva


@pytest.mark.parametrize("camada", pc.CAMADAS)
def test_cada_camada_troca_sozinha(raiz, camada):
    m = pc.resolver(pc.ConfigPecas(**{camada: TEMA}), [raiz])
    for c in pc.CAMADAS:
        assert (m.da_camada(c) == pc.PADRAO.da_camada(c)) == (c != camada)
    h = luz.hora_em(datetime(2026, 12, 2, 13))
    nomes = {"fundo": "ceu", "cenario": "ambiente", "graficos": "molduras"}
    for c, nome in nomes.items():
        a, b = (_np(santuario.imagens((nome,), x, QHD, h)[nome]) for x in (pc.PADRAO, m))
        assert a.shape == b.shape
        assert (a == b).all() == (c != camada)


def test_tema_com_a_placa_e_as_correntes_vale_sem_elas(raiz, tmp_path):
    import hashlib
    import json
    import shutil

    pasta = tmp_path / TEMA
    shutil.copytree(raiz / TEMA, pasta)
    caixa = pc.POR_NOME["placa"].caixa  # um tema feito antes de a placa sair do quarto: placa aprovada
    placa = QImage(caixa[2], caixa[3], QImage.Format.Format_ARGB32)
    placa.fill(0xFFFF0000)
    assert placa.save(str(pasta / "placa.png"))
    conf = json.loads((pasta / "conferencia.json").read_text())
    sha = hashlib.sha256((pasta / "placa.png").read_bytes()).hexdigest()
    conf["pecas"]["placa"] = {"resultado": "ok", "caixa": list(caixa), "sha256": sha}
    (pasta / "conferencia.json").write_text(json.dumps(conf))
    assert (pasta / "correntes.png").is_file()
    assert pc.escolher("placa", pc.ConfigPecas(TEMA), [tmp_path]).tema == TEMA  # é reconhecida...
    m = pc.resolver(pc.ConfigPecas(TEMA), [tmp_path])
    assert m.pilha and not {a.peca for a in (*m.pilha, *m.enfeites)} & set(pc.APOSENTADAS)  # e não pintada
    (pasta / "correntes.png").unlink()  # a falta das correntes não derruba o cenário
    assert len(pc.resolver(pc.ConfigPecas(TEMA), [tmp_path]).pilha) == len(m.pilha)


def test_dimensao_errada_e_recusada_com_aviso(raiz, tmp_path, caplog):
    import shutil

    shutil.copytree(raiz / TEMA, tmp_path / TEMA)
    Image.new("RGBA", (2560, 1439), (9, 9, 9, 255)).save(tmp_path / TEMA / "ceu.png")
    m = pc.resolver(pc.ConfigPecas(TEMA), [tmp_path])
    assert m.ceu is None and m.ceus == () and m.pilha is not None
    assert "recusada" in caplog.text


def test_pilha_sem_uma_peca_volta_ao_ambiente(raiz, tmp_path, caplog):
    import shutil

    shutil.copytree(raiz / TEMA, tmp_path / TEMA)
    (tmp_path / TEMA / "escada.png").unlink()
    m = pc.resolver(pc.ConfigPecas(cenario=TEMA), [tmp_path])
    assert m.pilha is None and m.luz == "" and "escada" in caplog.text


def test_frente_de_cima_sai_da_pilha(raiz):
    m = pc.resolver(pc.ConfigPecas(cenario=TEMA), [raiz])
    h = luz.hora_em(datetime(2026, 12, 2, 22))
    img, r = santuario.frentes(m, QHD, h=h)["frente-cima.png"]
    b = santuario.borda_ambiente(2560)
    amb = santuario.imagens(("ambiente",), m, QHD, h)["ambiente"]
    assert (r.x(), r.y()) == sp.FRENTE_CIMA_XY and (r.width(), r.height()) == sp.FRENTE_CIMA_TAM
    assert (_np(img) == _np(amb.copy(r.translated(b, 0)))).all()


def test_escolha_gravada_vale_e_o_menu_a_usa(raiz, tmp_path, monkeypatch):
    import importlib.util

    from PySide6.QtWidgets import QMenu

    monkeypatch.delenv(pc.ENV_TEMA, raising=False)
    monkeypatch.setenv(pc.ENV_ESCOLHA, str(tmp_path / "x" / "escolha.json"))
    monkeypatch.setenv("MAGI_CONFIG", str(tmp_path / "nao.toml"))
    monkeypatch.setattr(pc, "pastas_temas", lambda: [raiz])
    assert pc.temas_da_camada("fundo") == [pc.BASE, TEMA]
    spec = importlib.util.spec_from_file_location(
        "magi_tray_sant", Path(ts.__file__).parents[1] / "magi_tray.py"
    )
    tray = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tray)
    menu = QMenu()
    raiz_menu = tray.menu_santuario(menu, pc)
    subs = [a.menu() for a in raiz_menu.actions()]
    assert [a.text() for a in raiz_menu.actions()] == ["Fundo", "Cenário", "Gráficos"]
    subs[1].aboutToShow.emit()
    assert [(a.text(), a.isChecked()) for a in subs[1].actions()] == [("o de sempre", True), (TEMA, False)]
    subs[1].actions()[1].trigger()
    c = pc.ler_config()
    assert (c.da_camada("fundo"), c.da_camada("cenario")) == (pc.BASE, TEMA)
    with pytest.raises(ValueError):
        pc.gravar_escolha("cenario", "../x")


# ---------------------------------------------------------------- a troca


def _ate_o_fim(t, mono=100.0):
    cheias, passos = [], 0
    while t.troca is not None and passos < 200:
        rects, _ = t.scene_tick(mono, QHD)
        if t.troca is not None:
            cheias.append((t.troca.passo, rects))
        mono += 0.05
        passos += 1
    assert t.troca is None
    return cheias


def test_troca_animada_nasce_nela_e_acaba_igual_a_montagem(raiz):
    t = _tela()
    antes = _pintar(t)
    t.trocar_tema(pc.ConfigPecas(TEMA), QHD, [raiz], sincrona=True)
    tr = t.troca
    ox, oy = tr.origem
    r = t.MASCOT_RECT
    assert r.left() / ts.W < ox < r.right() / ts.W and r.top() / ts.H < oy < r.bottom() / ts.H
    perto = min(tr._quando, key=lambda b: abs(b[0] + 0.5 - ox * 64) + abs(b[1] + 0.5 - oy * 36))
    assert tr._quando[perto] < tr._quando[(0, 0)]  # sai dela e se espalha
    meio = None
    mono = 100.0
    while t.troca is not None:
        t.scene_tick(mono, QHD)
        mono += 0.05
        if t.troca is not None and t.troca.passo == 15:
            meio = _pintar(t, mono=mono)
    fim = _pintar(t, mono=mono)
    santuario.limpar_cache()
    novo = _tela()
    novo.definir_montagem(pc.resolver(pc.ConfigPecas(TEMA), [raiz]))
    novo.palco.elementos = t.palco.elementos
    limpo = _pintar(novo, mono=mono)
    assert meio is not None and (meio != antes).any() and (meio != fim).any()
    assert (np.abs(fim.astype(int) - limpo) <= 1).all()


def test_volta_ao_padrao_devolve_a_tela_de_antes(raiz):
    t = _tela()
    antes = _pintar(t)
    t.trocar_tema(pc.ConfigPecas(TEMA), QHD, [raiz], sincrona=True)
    _ate_o_fim(t)
    assert any(isinstance(e, luz.Chama) for e in t.palco.elementos)
    _pintar(t)
    t.trocar_tema(pc.ConfigPecas(), QHD, [raiz], sincrona=True)
    _ate_o_fim(t)
    assert not any(isinstance(e, luz.Chama) for e in t.palco.elementos)
    assert (_pintar(t) == antes).all()


def test_pedido_no_meio_espera_a_vez(raiz):
    t = _tela()
    _pintar(t)
    t.trocar_tema(pc.ConfigPecas(fundo=TEMA), QHD, [raiz], sincrona=True)
    t.scene_tick(1.0, QHD)
    t.trocar_tema(pc.ConfigPecas(), QHD, [raiz])
    for i in range(400):
        t.scene_tick(1.0 + i * 0.05, QHD)
        if t.troca is None:
            break
        t.troca.pronta.wait(10)
    assert santuario.montagem() == pc.PADRAO


# ---------------------------------------------------------------- a luz


def test_horas():
    def h(hh, mm=0):
        return luz.hora_em(datetime(2026, 12, 2, hh, mm))

    assert h(13).ceu == (luz.DIA, luz.DIA, 0) and h(13).veu[3] == 0 and set(h(13).lampadas) == {0}
    assert h(22).ceu[:2] == (luz.NOITE, luz.NOITE) and set(h(22).lampadas) == {8}
    assert set(h(3).lampadas) == {luz.MADRUGADA} and h(3).veu_ela[3] <= round(0.30 * 255)
    assert h(22).veu_ela[3] < h(22).veu[3] / 3  # nela é de leve
    acesas = [sum(n > 0 for n in h(18, m).lampadas) for m in (14, 22, 32, 42, 52)]
    assert acesas == sorted(acesas) and acesas[0] == 0 and 0 < acesas[1] < acesas[-1]  # uma a uma
    for m in range(24 * 60 - 1):  # nenhum minuto dá um salto seco
        assert not luz.salto(h(m // 60, m % 60), h((m + 1) // 60, (m + 1) % 60)), m


def test_o_ceu_mistura_e_a_lanterna_nao_vaza_para_o_vao(raiz):
    m = pc.resolver(pc.ConfigPecas(TEMA), [raiz])

    def img(nome, hh, mm=0):
        return _np(santuario.imagens((nome,), m, QHD, luz.hora_em(datetime(2026, 12, 2, hh, mm)))[nome])

    dia, meio, tarde = (img("ceu", *x)[300, 1300, :3].astype(int) for x in ((13,), (17, 37), (18, 15)))
    assert (abs(meio - (dia + tarde) / 2) < 12).all()
    b = santuario.borda_ambiente(2560)
    noite, madru = img("ambiente", 22)[:, b:-b], img("ambiente", 13)[:, b:-b]
    assert (noite[..., 3] == madru[..., 3]).all()  # o vão continua vão
    cx, _ = sp.LANTERNAS["poste-meio"]["chama"]
    piso = noite[955:965, cx - 20 : cx + 20, :3].mean((0, 1))
    longe = noite[955:965, 1180:1220, :3].mean((0, 1))
    assert piso[0] > longe[0] + 20 and piso[0] - longe[0] > piso[2] - longe[2]  # brilho quente no chão
    x, y, w, h = sp.LANTERNAS["poste-meio"]["vidro"]
    assert noite[y : y + h, x : x + w, :3].mean() > madru[y : y + h, x : x + w, :3].mean() + 40


def test_degrau_da_hora_entra_sem_magia_e_so_quando_muda(raiz):
    t = _tela()
    t.definir_montagem(pc.resolver(pc.ConfigPecas(TEMA), [raiz]))
    _pintar(t, "18:20")
    chave = t.static_pixmap(QHD).cacheKey()
    t.scene_tick(1.0, QHD)
    assert t.troca is None  # a mesma hora: nada a fazer
    t.set_time(datetime(2026, 12, 2, 18, 22))
    t.scene_tick(5.0, QHD)
    assert t.troca is not None and t.troca.suave
    assert t.troca.pronta.wait(20)
    rects, _ = t.scene_tick(6.0, QHD)
    assert t.troca is None and any(r.width() == 2560 for r in rects)
    assert santuario.hora() == luz.hora_em(datetime(2026, 12, 2, 18, 22)) and chave
    t.set_time(datetime(2026, 12, 3, 13, 0))  # o HUD ficou parado: vem com a magia
    t.scene_tick(9.0, QHD)
    assert t.troca is not None and not t.troca.suave
    t.troca.pronta.wait(20)


def test_degrau_da_hora_que_falha_espera_em_vez_de_repetir(raiz, monkeypatch):
    t = _tela()
    m = pc.resolver(pc.ConfigPecas(TEMA), [raiz])
    t.definir_montagem(m)
    _pintar(t, "18:20")
    velha, criadas, original = santuario.hora(), [], ts.santuario_troca.Troca

    def troca(*a, **k):
        tr = original(*a, **{**k, "sincrona": True})
        criadas.append(tr)
        return tr

    def quebra(*a, **k):
        raise OSError("arte ruim")

    monkeypatch.setattr(ts.santuario_troca, "Troca", troca)
    imagens = santuario.imagens
    monkeypatch.setattr(santuario, "imagens", quebra)
    t.set_time(datetime(2026, 12, 2, 18, 22))
    em = []
    for i in range(0, 3000):  # 5 min de ticks de 0,1 s
        n = len(criadas)
        t.scene_tick(10 + i / 10, QHD)
        em += [i / 10] * (len(criadas) - n)
    assert len(criadas) == 3 and all(c.erro for c in criadas)
    assert 55 < em[1] - em[0] < 65 and 115 < em[2] - em[1] < 125  # 1 min, 2 min…
    assert t.troca is None and santuario.hora() == velha and santuario.montagem() == m
    monkeypatch.setattr(santuario, "imagens", imagens)  # a arte voltou: a próxima tentativa entra
    for i in range(0, 3000):
        t.scene_tick(310 + i / 10, QHD)
    assert len(criadas) == 4 and santuario.hora() == luz.hora_em(datetime(2026, 12, 2, 18, 22))
    assert t._hora_falha is None


# ---------------------------------------------------------------- os protótipos do final da magia


def test_o_final_padrao_e_o_da_joia_com_o_despertar(raiz):
    from wired import santuario_finais

    t = _tela()
    _pintar(t)
    t.trocar_tema(pc.ConfigPecas(TEMA), QHD, [raiz], sincrona=True)
    assert t.final_magia == "ab" and isinstance(t.troca.final, santuario_finais.JoiaDespertar)
    assert t.troca.tcham == santuario_finais.JoiaDespertar.passos


def test_sem_final_fica_o_clarao(raiz):
    t = _tela()
    t.final_magia = None
    _pintar(t)
    t.trocar_tema(pc.ConfigPecas(TEMA), QHD, [raiz], sincrona=True)
    assert t.troca.final is None and t.troca.tcham == ts.santuario_troca.TCHAM


@pytest.mark.parametrize("final", ["a", "b", "ab", "c", "c:neon", "c:petalas", "c:folhas", "c:morcegos"])
def test_cada_final_acaba_na_montagem_limpa(raiz, final):
    t = _tela()
    t.final_magia = final
    _pintar(t, "21:00")
    t.trocar_tema(pc.ConfigPecas(TEMA), QHD, [raiz], sincrona=True)
    mono, ultimo = 100.0, ts.santuario_troca._N_VARREDURA + len(ts.santuario_troca.BRILHO) - 1
    vistos = set()
    while t.troca is not None:
        t.scene_tick(mono, QHD)
        mono += 0.05
        if t.troca is not None and t.troca.passo - ultimo in (6, 14, 24):
            vistos.add(_pintar(t, "21:00", mono)[::4, ::4].tobytes())
    assert len(vistos) == 3  # o final anda
    fim = _pintar(t, "21:00", mono)
    santuario.limpar_cache()
    novo = _tela()
    novo.definir_montagem(pc.resolver(pc.ConfigPecas(TEMA), [raiz]))
    novo.palco.elementos = t.palco.elementos
    assert (np.abs(fim.astype(int) - _pintar(novo, "21:00", mono)) <= 1).all()


def test_no_despertar_a_chama_antiga_so_some_quando_a_varredura_passa(raiz):
    t = _tela()
    t.final_magia = "b"
    _pintar(t, "21:00")
    t.trocar_tema(pc.ConfigPecas(TEMA), QHD, [raiz], sincrona=True)
    f, n = t.troca.final, range(len(sp.LANTERNAS))
    assert f.aceso is not None and not any(f.dorme(i) for i in n)  # carregou, mas a magia nem saiu dela
    ultimo = ts.santuario_troca._N_VARREDURA + len(ts.santuario_troca.BRILHO) - 1
    t.scene_tick(100.0, QHD)
    assert not any(f.dorme(i) for i in n)
    t.scene_tick(100.0 + (ultimo - 1) * 0.05 + 0.001, QHD)
    assert all(f.dorme(i) for i in n)


def test_no_despertar_um_quadro_atrasado_nao_apaga_a_lanterna_acesa(raiz):
    t = _tela()
    t.final_magia = "b"
    _pintar(t, "21:00")
    t.trocar_tema(pc.ConfigPecas(TEMA), QHD, [raiz], sincrona=True)
    f = t.troca.final
    ultimo = ts.santuario_troca._N_VARREDURA + len(ts.santuario_troca.BRILHO) - 1
    t.scene_tick(100.0, QHD)
    t.scene_tick(100.0 + (ultimo + f.ONDA) * 0.05 + 0.001, QHD)  # pulou a varredura inteira
    assert f._acesas == set(sp.LANTERNAS) and f.trechos
    b = santuario.borda_ambiente(QHD.width())
    img, r = f.trechos[f.ordem[-1]]  # a última: ninguém pinta por cima dela
    tem = santuario._EM_TROCA["ambiente"].copy(r.translated(b, 0)).toImage().convertToFormat(img.format())
    assert tem == img


@pytest.mark.parametrize(("comeca", "solta"), [(-7, 3), (0, 8), (6, 14), (12, 9), (None, 9)])
def test_o_final_do_tema_solta_com_os_bracos_em_cima(comeca, solta):
    from types import SimpleNamespace

    from wired import santuario_finais

    pl = SimpleNamespace(tag="idle", loop_atual="idle", ocupado=lambda: False, pedir=lambda *a, **k: None)
    tr = SimpleNamespace(tam=QHD, origem=(0.5, 0.6), cfg=None)
    f = santuario_finais.DoTema(tr, SimpleNamespace(player=pl), lambda: (1, (0, 0)), "petalas")
    soltou = None
    for k in range(-10, f.passos):
        if comeca is not None and k >= comeca:
            pl.tag = "pulinho"
        f.avancar(k)
        if soltou is None and k >= f.solta:
            soltou = k
    assert soltou == f.solta == solta  # e não muda depois de solto


@pytest.mark.parametrize(("comeca", "estoura"), [(3, 18), (12, 20), (17, 25), (30, 18), (None, 18)])
def test_a_joia_do_final_juntado_estoura_com_os_bracos_em_cima_e_acaba_na_pose_do_b(comeca, estoura):
    from types import SimpleNamespace

    from wired import santuario_finais

    pedidos = []
    pl = SimpleNamespace(tag="idle", loop_atual="idle", ocupado=lambda: False,
                         pedir=lambda nome, **k: pedidos.append(nome))
    tr = SimpleNamespace(tam=QHD, origem=(0.5, 0.6), cfg=None, frentes=None)
    f = santuario_finais.JoiaDespertar(tr, SimpleNamespace(player=pl), lambda: (1, (0, 0)))
    for k in range(f.passos):
        if comeca is not None and k >= comeca:
            pl.tag = "pulinho"
        f.avancar(k)
    assert f.joia.ESTOURA == estoura and f.joia.DESMANCHA == estoura + 7 and f.passos >= estoura + 20
    assert pedidos == (["pulinho"] if comeca is None else ["pulinho", "happy"])


def test_o_final_nao_tira_ela_de_outra_pose(raiz):
    t = _tela()
    t.final_magia = "a"
    pl = t.palco.ator.player
    pl.tocar("acenar", 0.0)
    pedidos = []
    pl.pedir = lambda *a, **k: pedidos.append(a)
    t.trocar_tema(pc.ConfigPecas(TEMA), QHD, [raiz], sincrona=True)
    _ate_o_fim(t)
    assert pedidos == []


def test_ela_escurece_de_leve_na_madrugada(raiz):
    t = _tela()
    t.definir_montagem(pc.resolver(pc.ConfigPecas(cenario=TEMA), [raiz]))
    r = t._mascot_no_plano()
    s = QHD.width() / 1920
    x0, x1 = round((r.x() + r.width() * 0.4) * s), round((r.x() + r.width() * 0.6) * s)
    y0, y1 = round((r.y() + r.height() * 0.35) * s), round((r.y() + r.height() * 0.6) * s)
    dia = _pintar(t, "13:00")[y0:y1, x0:x1, :3].mean()
    t._static = None
    noite = _pintar(t, "03:00")[y0:y1, x0:x1, :3].mean()
    assert dia * 0.6 < noite < dia


# ---------------------------------------------------------------- a ferramenta (T1)


@pytest.fixture
def arte(tmp_path) -> Path:
    return sint.gravar(tmp_path / "arte")


def test_t1_confere_e_instala(arte, tmp_path):
    destino = tmp_path / "temas"
    args = [str(arte), "--nome", TEMA, "--luz", sint.LUZ, "--destino", str(destino)]
    assert t1.main(args) == 0 and not destino.exists()  # sem --instalar não grava
    assert t1.main([*args, "--instalar"]) == 0
    m = pc.resolver(pc.ConfigPecas(TEMA), [destino])
    assert m.pilha and m.ceus and m.molduras and m.luz == sint.LUZ


def test_t1_recusa_tamanho_buraco_e_degrau_fora(arte, tmp_path):
    cen = arte / "cenario"
    Image.new("RGBA", (100, 100), (9, 9, 9, 255)).save(cen / "quiosque.png")
    _, res = t1.preparar(arte, None)
    assert res["quiosque"].resultado == "falha" and "tamanho" in res["quiosque"].motivos[0]
    sint.gravar(arte)
    est = np.asarray(Image.open(cen / "estrutura.png")).copy()
    est[950:980, 1200:1240] = 0  # um furo no piso
    est[220:260, 1300:1340] = (90, 90, 90, 255)  # um pedaço de parede no vão
    Image.fromarray(est).save(cen / "estrutura.png")
    assert t1.main([str(arte), "--nome", TEMA, "--destino", str(tmp_path / "t"), "--instalar"]) == 1
    conf = json.loads((tmp_path / "t" / TEMA / "conferencia.json").read_text())["pecas"]
    assert conf["estrutura-inteira"]["resultado"] == "falha"
    assert pc.resolver(pc.ConfigPecas(cenario=TEMA), [tmp_path / "t"]).pilha is None


def test_t1_alinha_as_travadas_pela_referencia(raiz):
    ref = np.asarray(Image.open(raiz / TEMA / "escada.png")).copy()
    ref[:8] = ref[-8:] = 0  # com margem em volta, como uma peça de verdade
    ref[:, :8] = ref[:, -8:] = 0
    torta = np.roll(ref, (3, -2), (0, 1))
    out = t1.travar(torta, ref)
    assert (out[..., 3] == ref[..., 3]).all()
    miolo = (slice(12, -12), slice(12, -12))
    assert (out[miolo] == ref[miolo]).mean() > 0.97
