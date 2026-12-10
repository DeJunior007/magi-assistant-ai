"""As telas dos computadores do santuário (``santuario_telas``, fase 1): o vidro medido na arte, a rotina do
PC dela, as trocas em degraus, as capturas do jogo numa thread (capturas falsas em ``tmp_path``, com o
``MAGI_STEAM_DIR`` apontando para lá), o tom do gênero, o custo parado e a camada que brilha na GPU. Sem
placa, sem rede.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PySide6.QtCore import QRect, QRectF
from PySide6.QtGui import QColor, QImage, QPainter
from wired import santuario
from wired import santuario_animados as sa
from wired import santuario_pecas as pc
from wired import santuario_telas as st
from wired.acessorio_regra import Info, Jogo

QUARTO = SimpleNamespace(inteiro=False, pilha=None, pasta_cenario=None)
NIGHT = SimpleNamespace(inteiro=True, pilha=(), pasta_cenario=Path("/x/night-city"))
LUMIOSE = SimpleNamespace(inteiro=True, pilha=(), pasta_cenario=Path("/x/lumiose"))


@pytest.fixture(autouse=True)
def _limpo(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_SANTUARIO_DIR", str(tmp_path / "santuario"))
    monkeypatch.setenv("MAGI_STEAM_DIR", str(tmp_path / "steam"))
    yield


def _capturas(raiz: Path, appid: int, cores: list[str]) -> Path:
    pasta = raiz / "steam" / "userdata" / "999" / "760" / "remote" / str(appid) / "screenshots"
    pasta.mkdir(parents=True)
    for i, cor in enumerate(cores):
        img = QImage(320, 180, QImage.Format.Format_RGB32)
        img.fill(QColor(cor))
        p = QPainter(img)
        p.fillRect(0, 0, 160, 90, QColor("#ffffff"))  # um canto claro: dá para ver o recorte
        p.end()
        assert img.save(str(pasta / f"2026121{i}000000_1.jpg"), "JPG", 95)
    return pasta


def _ator(rotina=None, lugar=None, atividade=None, tag=None, ponto="terminal"):
    pose = SimpleNamespace(em=SimpleNamespace(tag=tag)) if tag else None
    return SimpleNamespace(diretor=SimpleNamespace(rotina=rotina), lugar=lugar, atividade_pc=atividade,
                           _pose=pose, geo=SimpleNamespace(rotinas={"pc": ponto}))


def _andar(e, mono: float, fim: float, passo: float = 0.05) -> tuple[float, list]:
    """Anda o elemento até ``fim``; devolve (mono, as chaves de cada tela a cada passo)."""
    chaves = []
    while mono < fim:
        e.tick(mono, None)
        chaves.append(tuple(t.chave for t in e.telas))
        mono += passo
    return mono, chaves


def _esperar(e, mono: float, cond, ate: float = 5.0) -> float:
    fim = time.monotonic() + ate
    while not cond():
        assert time.monotonic() < fim, "a thread das capturas não respondeu"
        e.tick(mono, None)
        time.sleep(0.01)
        mono += 0.05
    return mono


# ---------------------------------------------------------------- o vidro


def test_o_vidro_do_quiosque_e_o_roxo_da_arte_sem_a_moldura():
    t = st.Tela(st.QUARTO[0])
    amb = QImage(str(santuario.AMBIENTE_PATH)).convertToFormat(QImage.Format.Format_RGB888)
    c = t.caixa
    a = np.frombuffer(amb.constBits(), np.uint8).reshape(amb.height(), amb.bytesPerLine())
    a = a[:, : 3 * amb.width()].reshape(amb.height(), amb.width(), 3)
    a = a[c.y():c.y() + c.height(), c.x():c.x() + c.width()]
    vidro = a[t.mascara].astype(int)
    roxo = (vidro[:, 2] > 150) & (vidro[:, 2] > vidro[:, 1] + 60)  # o vidro e as linhas do gato
    assert roxo.mean() > 0.95
    assert c.contains(QRect(*st.GATO)) or c.intersects(QRect(*st.GATO))


@pytest.mark.parametrize("tema", ["night-city", "lumiose"])
def test_as_telas_dos_temas_ficam_no_vidro_da_arte(tema):
    real = Path.home() / ".local/share/magi/santuario/temas" / tema / "estrutura-inteira.png"
    if not real.is_file():
        pytest.skip("sem a arte do tema (fora do repo)")
    img = QImage(str(real)).convertToFormat(QImage.Format.Format_RGB888)
    a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())
    a = a[:, : 3 * img.width()].reshape(img.height(), img.width(), 3).astype(int)
    for d in st.TEMAS[tema]:
        t = st.Tela(d)
        c = t.caixa
        px = a[c.y():c.y() + c.height(), c.x():c.x() + c.width()][t.mascara]
        if tema == "night-city":  # o vidro azul-petróleo (e o texto dele), nunca o filete claro da moldura
            ok = (px[:, 0] < 100) & (px[:, 2] > 90)
        else:  # o vidro escuro azulado, sem o reflexo branco nem a madeira
            ok = (px[:, 2] >= px[:, 0]) & (px.max(1) < 90)
        assert ok.mean() > 0.95, d.nome


def test_poligono_vale_o_centro_dos_px():
    m = st.poligono([(0, 0), (4, 0), (4, 2), (0, 2)], 0, 0, 6, 4)
    assert m.sum() == 8 and m[:2, :4].all()


# ---------------------------------------------------------------- a rotina do PC dela


def test_estado_pc():
    assert st.estado_pc(None) is None
    assert st.estado_pc(_ator()) is None
    assert st.estado_pc(_ator("cha", lugar="terminal")) is None
    assert st.estado_pc(_ator("pc", lugar=None)) is None  # ainda andando até lá
    assert st.estado_pc(_ator("pc", lugar="terminal")) == "ativa"
    assert st.estado_pc(_ator("pc", lugar="teclado")) == "ativa"
    assert st.estado_pc(_ator("pc", lugar="teclado", atividade="teclando")) == "teclando"
    assert st.estado_pc(_ator("pc", lugar="teclado", atividade="lendo")) == "ativa"
    assert st.estado_pc(_ator("pc", lugar="canto", tag="deitada", ponto="canto")) == "ativa"
    assert st.estado_pc(_ator("pc", lugar="canto", tag="plugada", ponto="canto")) == "plugada"


# ---------------------------------------------------------------- as linhas de código


def test_linhas_digitam_e_sobem():
    lin = st.Linhas(12, 9, semente=4)
    i0, p0 = lin.onde(0)
    assert (i0, p0) == (0, 0)
    comp = lin.linhas[0][2]
    assert lin.onde(comp - 1) == (0, comp - 1)
    assert lin.onde(comp + st.Linhas.ENTER) == (1, 0)  # acabou a linha: a de baixo é a próxima
    tom = np.array([0.4, 0.9, 0.9], np.float32)
    a = np.zeros((9, 12, 4), np.float32)
    b = np.zeros((9, 12, 4), np.float32)
    lin.pintar(a, 0, 0, 3, tom, False)
    lin.pintar(b, 0, 0, 4, tom, False)
    assert not np.array_equal(a, b)  # uma célula a mais na linha de baixo
    assert np.array_equal(a[:8], b[:8])  # as de cima não mudam


# ---------------------------------------------------------------- trocas em degraus e custo


def test_abre_apagada_em_degraus_e_parada_repinta_no_maximo_2_vezes_por_segundo():
    e = st.Telas(lambda: None, montagem=lambda: QUARTO)
    mono, chaves = _andar(e, 100.0, 101.5)
    vistas = [c[0] for c in chaves]
    trans = {c for c in vistas if c[0] == "trans"}
    assert len(trans) >= st.ESMAECER_PASSOS  # acende em degraus, sem clarão (apagada não dá tcham)
    assert vistas[-1][0] == "apagada"
    assert [d.nome for d in (t.d for t in e.telas)] == ["quiosque"]
    # parada: só a caixa do quiosque, no ritmo da scanline
    repinta = 0
    while mono < 111.5:
        m, prazo = e.tick(mono, None)
        repinta += m
        assert e.rects() == [e.telas[0].rect_base()]
        mono = max(mono + 0.01, prazo)
    assert repinta <= 10 * st.APAGADA_FPS + 1


def test_a_rotina_do_pc_acende_com_tcham_e_apaga_em_degraus():
    ator = _ator()
    e = st.Telas(lambda: ator, montagem=lambda: QUARTO)
    mono, _ = _andar(e, 0.0, 2.0)
    ator.diretor.rotina, ator.lugar, ator.atividade_pc = "pc", "teclado", "teclando"
    mono, chaves = _andar(e, mono, 4.0)
    vistas = [c[0] for c in chaves]
    assert any(v[0] == "trans" and v[3] >= st.ESMAECER_PASSOS for v in vistas)  # o clarão
    assert vistas[-1][0] == "ativa"
    ks = [v[2] for v in vistas if v[0] == "ativa"]
    assert ks[-1] > ks[0]  # digitando
    img = e.telas[0].imagem()
    assert img is not None and img.size() == e.telas[0].caixa.size()
    ator.diretor.rotina = None
    mono, chaves = _andar(e, mono, 6.0)
    vistas = [c[0] for c in chaves]
    assert any(v[0] == "trans" for v in vistas) and vistas[-1][0] == "apagada"


def test_o_conteudo_fica_no_vidro_e_em_celulas_inteiras():
    ator = _ator("pc", lugar="terminal")
    e = st.Telas(lambda: ator, montagem=lambda: NIGHT)
    _andar(e, 0.0, 3.0)
    for t in e.telas:
        img = t.imagem()
        b = sa._np(img)
        assert not b[~t.mascara].any()  # nada fora do vidro
        dentro = t.mascara.copy()
        dentro[1:] &= t.mascara[:-1]
        dentro[:, 1:] &= t.mascara[:, :-1]
        # cada célula de 2×2 inteira (dentro do vidro) é de uma cor só: pixel art, sem borrar
        for y in range(0, b.shape[0] - 1, st.CEL):
            for x in range(0, b.shape[1] - 1, st.CEL):
                if t.mascara[y:y + 2, x:x + 2].all():
                    blk = b[y:y + 2, x:x + 2].reshape(-1, 4)
                    assert (blk == blk[0]).all()


def test_grafico_no_segundo_monitor_e_mais_rapido_plugada():
    ator = _ator("pc", lugar="canto", tag="deitada", ponto="canto")
    e = st.Telas(lambda: ator, montagem=lambda: NIGHT)
    mono, _ = _andar(e, 0.0, 2.0)
    g = e.telas[1]
    assert g.d.modo == "grafico"
    k0 = g._k
    mono, _ = _andar(e, mono, 4.0)
    devagar = g._k - k0
    ator._pose.em.tag = "plugada"
    k0 = g._k
    _andar(e, mono, 6.0)
    assert g._k - k0 > 1.5 * devagar


# ---------------------------------------------------------------- o jogo aberto


def test_capturas_do_jogo_se_revezam_sem_repetir_nas_duas_telas(tmp_path):
    _capturas(tmp_path, 4242, ["#ff0000", "#00ff00", "#0000ff", "#ffff00"])
    e = st.Telas(lambda: None, montagem=lambda: NIGHT)
    mono, _ = _andar(e, 0.0, 1.0)
    e.pedir_jogo("4242", "rpg", mono=mono)
    mono = _esperar(e, mono, lambda: all(t.cena[0] == "captura" for t in e.telas))
    a, b = (t.cena[1] for t in e.telas)
    assert a != b
    assert e.capturas._exe is not None
    img = sa._np(e.telas[0].imagem())
    assert img[..., 3].max() == 255  # opaca no vidro
    antes = e.telas[0].cena
    mono, chaves = _andar(e, mono, mono + st.TROCA_S + 1.0)
    mono = _esperar(e, mono, lambda: e.telas[0].cena != antes and e.telas[0].trans is None)
    # fechou: as telas voltam em degraus e a thread morre
    e.pedir_jogo(None, None, mono=mono)
    assert e.capturas._exe is None
    mono, chaves = _andar(e, mono, mono + 2.0)
    assert any(c[0][0] == "trans" for c in chaves) and e.telas[0].cena == ("apagada",)


@pytest.mark.parametrize(("cenario", "cena"), [(QUARTO, ("ativa", st.TONS["fps"])), (LUMIOSE, ("ativa", ""))])
def test_sem_captura_o_tom_do_genero_so_no_quarto_e_nada_do_jogo_fica_depois(tmp_path, cenario, cena):
    """O cenário inteiro é o do próprio jogo (o Lumiose só existe com o Pokémon): sem captura, a tela fica no
    jeito dela, nunca no tom de um gênero (o Pedro, 2026-12-10)."""
    e = st.Telas(lambda: None, montagem=lambda: cenario)
    mono, _ = _andar(e, 0.0, 1.0)
    e.pedir_jogo("777", "fps", mono=mono)
    mono = _esperar(e, mono, lambda: e.capturas.arquivos is not None)
    mono, _ = _andar(e, mono, mono + 2.0)
    assert e.telas[0].cena == cena
    e.pedir_jogo(None, None, mono=mono)
    _andar(e, mono, mono + 2.0)
    assert e.telas[0].cena == ("apagada",)


def test_jogo_de_emulador_usa_as_capturas_do_emulador(tmp_path, monkeypatch):
    pasta = tmp_path / "eden"
    pasta.mkdir()
    for i, cor in enumerate(["#ff0000", "#00ff00"]):
        img = QImage(320, 180, QImage.Format.Format_RGB32)
        img.fill(QColor(cor))
        assert img.save(str(pasta / f"0100f43008c44000_2026-12-0{i + 1}.png"))
    (pasta / "nota.txt").write_text("x")
    monkeypatch.setenv("MAGI_EMU_CAPTURAS", str(pasta))
    assert [f.suffix for f in st.capturas_emulador(5)] == [".png", ".png"]
    assert st.JogoDasTelas(None, entrar=0, sair=0).atualizar(
        [Jogo("emulador", None, "eden", pokemon=True)], 0.0)[0] == st.EMULADOR
    e = st.Telas(lambda: None, montagem=lambda: LUMIOSE)
    mono, _ = _andar(e, 0.0, 1.0)
    e.pedir_jogo(st.EMULADOR, "jrpg", mono=mono)
    _esperar(e, mono, lambda: e.telas[0].cena[0] == "captura")


def test_a_captura_vai_no_px_da_tela_e_a_escura_e_realcada(tmp_path):
    pasta = _capturas(tmp_path, 5151, ["#141018"])  # uma captura escura (o RDR2 à noite)
    arq = next(pasta.glob("*.jpg"))
    a = st.reduzir(arq, 60, 40)
    assert a.shape == (40, 60, 3)
    lum = a.astype(float).mean(2)
    assert lum.max() - lum.min() > 200  # o contraste esticado: o escuro vai ao preto, o canto claro ao branco
    t = st.Tela(st.TEMAS["night-city"][0])
    img = st.reduzir(arq, t.w, t.h)
    px = t._captura(img, 0)
    assert px.shape[:2] == (t.h, t.w)  # no px, sem os blocos de CEL
    assert not np.array_equal(px[0, :, :3], px[1, :, :3])  # as linhas de varredura


def test_a_folha_do_genero_entra_quando_existe(tmp_path):
    pasta = tmp_path / "santuario" / "telas"
    pasta.mkdir(parents=True)
    folha = QImage(64, 24, QImage.Format.Format_ARGB32)  # 2 quadros de 32×24
    folha.fill(QColor("#ff00ff"))
    folha.save(str(pasta / "rpg.png"))
    assert st.folha_genero("rpg") == pasta / "rpg.png" and st.folha_genero("../x") is None
    assert len(st.ler_folha(pasta / "rpg.png", 10, 8)) == 2
    e = st.Telas(lambda: None, montagem=lambda: QUARTO)
    mono, _ = _andar(e, 0.0, 1.0)
    e.pedir_jogo(None, "rpg", mono=mono)
    mono = _esperar(e, mono, lambda: e.telas[0].chave[0] == "folha")


def test_o_quiosque_anima_a_propria_arte():
    """Na rotina do PC o quiosque não ganha traços por cima: um brilho corre pelo traço do gato da arte, o
    vidro respira e o cursor pisca; fora do traço e do vidro, nada."""
    ator = _ator("pc", lugar="teclado", atividade="teclando")
    e = st.Telas(lambda: ator, montagem=lambda: QUARTO)
    mono, _ = _andar(e, 0.0, 2.0)
    t = e.telas[0]
    assert t._traco is not None and 150 < t._traco.sum() < 0.5 * t.mascara.sum()
    a = t._arte(t.tom, 0, False)
    b = t._arte(t.tom, st.GATO_VOLTA // 2, False)
    brilho_a, brilho_b = a[..., 3] * t._traco, b[..., 3] * t._traco
    assert brilho_a.max() > 0.5 and not np.array_equal(brilho_a, brilho_b)  # o brilho andou pelo traço
    assert not a[~t.mascara].any()
    assert len(np.unique(np.round(brilho_a[t._traco], 3))) <= 6  # em degraus (pixel art)
    _andar(e, mono, mono + 2.0)
    assert t.cena[0] == "ativa" and t.imagem() is not None


def test_o_gato_do_quiosque_pisca_so_com_a_folha(tmp_path):
    ator = _ator("pc", lugar="teclado")
    e = st.Telas(lambda: ator, montagem=lambda: QUARTO)
    _andar(e, 0.0, 1.0)
    assert e.telas[0].gato == []  # sem a arte (fase 2), nada muda
    pasta = tmp_path / "santuario" / "telas"
    pasta.mkdir(parents=True)
    w, h = st.GATO[2:]
    QImage(w * 3, h, QImage.Format.Format_ARGB32).save(str(pasta / st.GATO_FOLHA))
    e = st.Telas(lambda: ator, montagem=lambda: QUARTO)
    _, chaves = _andar(e, 0.0, 20.0)
    assert len(e.telas[0].gato) == 3
    assert {c[0][4] for c in chaves if c[0][0] == "ativa"} >= {0, 1}


def test_jogo_das_telas():
    class Loja:
        def info(self, appid):
            return Info(generos=("Action",), tags=("FPS",))

        def correcao(self, appid):
            return None

    j = st.JogoDasTelas(Loja(), entrar=1.0, sair=1.0)
    abertos = [Jogo("steam", "10", "Qualquer")]
    assert j.atualizar(abertos, 0.0) is None
    assert j.atualizar(abertos, 1.5) == ("10", "fps")
    assert st.JogoDasTelas(None, entrar=0, sair=0).atualizar([Jogo("minecraft", None, "MINECRAFT")], 0.0) == (
        None, "sobrevivencia")
    assert j.atualizar([], 2.0) == ("10", "fps") and j.atualizar([], 3.1) is None
    assert st.tom_do("cyberpunk") == "#00f0ff" and st.tom_do(None) is None


def test_quieto_nao_anda():
    ator = _ator("pc", lugar="terminal", atividade="teclando")
    e = st.Telas(lambda: ator, quieto=lambda: True, montagem=lambda: QUARTO)
    e.tick(0.0, None)
    c0 = e.telas[0].chave
    for mono in np.arange(0.1, 5.0, 0.1):
        m, prazo = e.tick(float(mono), None)
        assert prazo >= mono + 0.99 or not m
    assert e.telas[0].chave == c0 and c0[0] == "ativa"


def test_cenario_de_pecas_nao_tem_tela_e_a_troca_repinta_a_que_saiu():
    m = {"v": QUARTO}
    e = st.Telas(lambda: None, montagem=lambda: m["v"])
    e.tick(0.0, None)
    caixa = e.telas[0].rect_base()
    m["v"] = SimpleNamespace(inteiro=False, pilha=(1,), pasta_cenario=None)
    mudou, _ = e.tick(0.1, None)
    assert mudou and e.telas == [] and e.rects() == [caixa]
    e.tick(0.2, None)
    assert e.rects() == []


# ---------------------------------------------------------------- na tela do santuário


def test_na_tela_do_santuario_cpu_e_gpu():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_santuario_gpu import QHD, _ate, _tela  # noqa: PLC0415
    from wired import santuario_gpu as gpu
    from wired import santuario_gpu_luz as gl
    from wired import tela_santuario as ts

    santuario.definir_montagem(pc.PADRAO)
    t = ts.TelaSantuario()
    assert t.telas in t.palco.elementos and ts.TelaSantuario._tem_luz_propria(t.telas)
    t.pedir_telas(None, "rpg")
    assert t.telas.jogo == (None, "rpg")
    t.pedir_telas(None, None)
    rects, _ = t.scene_tick(0.0, QHD)
    t = _tela()
    _ate(t, 0.0, 1.5)
    q = st.Tela(st.QUARTO[0]).caixa
    x, y = q.x() - gpu.TEX[0], q.y() - gpu.TEX[1]
    caixa = (slice(y, y + q.height()), slice(x, x + q.width()))
    assert gl._alfa(t.luz._camadas["vivo"])[caixa].any()  # a tela brilha: camada vivo
    assert not t.luz.morta


def test_paint_gpu_fora_do_recorte_nao_pinta():
    e = st.Telas(lambda: None, montagem=lambda: QUARTO)
    _andar(e, 0.0, 1.5)
    img = QImage(100, 100, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.setClipRect(QRectF(0, 0, 10, 10))
    assert not e.paint_gpu(p)
    p.end()
