"""Molduras por tema (§12.7): a geometria das bordas (o gancho da quarta parede), a fita de LED (pulso, ligar,
desligar, custo), a peça ``molduras-led`` e a conferência da T1; e as cores do tema (§12.8) nos textos, nas
barras e nos gráficos, com a troca animada. Tudo com arte inventada."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from PySide6.QtCore import QRect, QSize
from PySide6.QtGui import QImage, QPainter
from scipy import ndimage
from wired import santuario
from wired import santuario_layout as L
from wired import santuario_molduras as sm
from wired import santuario_pecas as pc
from wired import santuario_textos as st
from wired import tela_santuario as ts

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_pecas_tema as t1  # noqa: E402

QHD = QSize(2560, 1440)
TEMA = "night-city"
pytestmark = pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")


# ---------------------------------------------------------------- arte inventada


def _arte(pasta: Path, led: bool = True, molduras: bool = True, vidro: int = 200) -> Path:
    """Molduras: o alfa das de hoje, cinza; o miolo das molduras de vidro translúcido. Fita: os canais."""
    g = pasta / "graficos"
    g.mkdir(parents=True, exist_ok=True)
    hoje = np.asarray(Image.open(pc.PASTA_IMAGENS / "molduras.webp").convert("RGBA")).copy()
    if molduras:
        out = np.zeros_like(hoje)
        out[hoje[..., 3] >= 230] = (60, 64, 80, 255)
        for m in sm.NIGHT_CITY:
            if m.material == sm.VIDRO:
                x0, y0, x1, y1 = m.miolo
                out[y0:y1, x0:x1] = (10, 14, 28, vidro)
        Image.fromarray(out).save(g / "molduras.png")
    if led:
        luz = np.zeros_like(hoje)
        for m in sm.NIGHT_CITY:
            if m.canal is not None:
                x0, y0, x1, y1 = m.canal
                luz[y0:y1, x0:x1] = (255, 94, 86, 255)
        Image.fromarray(luz).save(g / "molduras-led.png")
    return pasta


@pytest.fixture(scope="module")
def temas(tmp_path_factory) -> Path:
    raiz = tmp_path_factory.mktemp("temas")
    arte = _arte(tmp_path_factory.mktemp("arte"))
    assert t1.main([str(arte), "--nome", TEMA, "--destino", str(raiz), "--instalar"]) == 0
    return raiz


@pytest.fixture(autouse=True)
def _limpo():
    santuario.definir_deslocamento(0, 0)
    yield
    santuario.definir_montagem(pc.PADRAO)
    santuario.limpar_cache()
    L.definir_cores(None)


def _np(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format.Format_RGBA8888)
    return np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.width(), 4).copy()


def _tela(m: pc.Montagem | None = None):
    t = ts.TelaSantuario()
    t.palco.elementos = []
    t._camera_tick = lambda *a: False
    t.palco.tick = lambda mono: (False, mono + 1)
    if m is not None:
        t.definir_montagem(m)
    return t


def _snap(gaming=False):
    d = st.dados_exemplo()
    d.pop("agora")
    s = st.snapshot(d)
    s.gaming = gaming
    return s, datetime(2026, 12, 3, 21, 0)


# ---------------------------------------------------------------- geometria (o gancho da quarta parede)


def test_quatro_bordas_por_moldura_e_o_rodape_so_em_cima():
    b = sm.bordas(TEMA)
    assert len(b) == 4 * (len(sm.NIGHT_CITY) - 1) + 1
    rodape = [x for x in b if x.moldura == "rodape"]
    assert [x.lado for x in rodape] == ["cima"]
    cima = next(x for x in b if x.moldura == "melchior" and x.lado == "cima")
    assert (cima.uso, cima.linha, cima.y1 - cima.y0) == ("apoiar", 284, 10)
    baixo = next(x for x in b if x.moldura == "player" and x.lado == "baixo")
    assert (baixo.uso, baixo.linha, baixo.material) == ("pendurar", 560, sm.VIDRO)
    meia = sm.bordas(TEMA, 0.75)  # 1920: tudo na escala
    assert meia[0].x1 == pytest.approx(b[0].x1 * 0.75)


def test_tema_sem_tabela_nao_tem_bordas_nem_canais():
    assert sm.bordas(pc.BASE) == sm.bordas(None) == ()
    assert sm.canais("outro-tema") == ()


def test_metal_em_cima_embaixo_e_a_esquerda_e_vidro_so_no_spotify_e_na_radio():
    vidro = {m.nome for m in sm.NIGHT_CITY if m.material == sm.VIDRO}
    assert vidro == {"player", "radio"}
    assert all(m.espessura <= 10 for m in sm.NIGHT_CITY)  # "soft otimizado": bordas finas


def test_molduras_nao_se_tocam():
    ms = sm.NIGHT_CITY
    for i, a in enumerate(ms):
        for b in ms[i + 1:]:
            assert a.x1 <= b.x0 or b.x1 <= a.x0 or a.y1 <= b.y0 or b.y1 <= a.y0, (a.nome, b.nome)


def test_todo_texto_cabe_no_miolo_de_uma_moldura():
    img = QImage(QHD, QImage.Format.Format_RGB32)
    p = QPainter(img)
    regs = st.desenhar(p, 2560 / 1920, st.dados_extremos())
    p.end()
    miolos = [m.miolo for m in sm.NIGHT_CITY]
    for r in regs:
        q = r.rect
        assert any(x0 <= q.left() and y0 <= q.top() and q.right() < x1 and q.bottom() < y1
                   for x0, y0, x1, y1 in miolos), (r.caixa, r.texto, q)


def test_molduras_e_o_brilho_nao_tampam_as_aberturas_de_hoje():
    """O cenário da cobertura foi feito para o recorte das molduras de hoje: nada novo entra nas aberturas (o
    brilho da fita sobe 4 px; o do neon do vidro, 4 px em volta)."""
    ref = np.asarray(Image.open(pc.PASTA_IMAGENS / "molduras.webp").convert("RGBA"))[..., 3]
    fora = ndimage.binary_erosion(ref <= 25, np.ones((3, 3), bool), t1.FOLGA, border_value=1)
    for m in sm.NIGHT_CITY:
        g = 4 if m.material == sm.VIDRO else 0
        topo = 4 if m.fita or g else 0
        assert not fora[max(0, m.y0 - topo):m.y1 + g, max(0, m.x0 - g):m.x1 + g].any(), m.nome


def test_o_canal_da_fita_fica_em_cima_do_metal_da_borda_de_cima():
    for m in sm.NIGHT_CITY:
        if m.canal is None:
            assert not m.fita
            continue
        x0, y0, x1, y1 = m.canal
        assert m.material == sm.METAL and m.x0 <= x0 < x1 <= m.x1 and m.y0 < y0 < y1 <= m.y0 + m.espessura


def test_canais_na_tela_de_1080_arredondam_para_fora():
    for (x, y, w, h), m in zip(sm.canais(TEMA, 1920), [m for m in sm.NIGHT_CITY if m.fita], strict=True):
        c = m.canal
        assert x <= c[0] * 0.75 and y <= c[1] * 0.75 and x + w >= c[2] * 0.75 and y + h >= c[3] * 0.75


# ---------------------------------------------------------------- a fita no tempo


def test_pulso_leve_que_nunca_apaga():
    assert min(sm.PULSO) >= 0.75 and max(sm.PULSO) == 1.0
    assert all(abs(a - b) <= 0.1 for a, b in zip(sm.PULSO, sm.PULSO[1:] + sm.PULSO[:1], strict=True))


def test_ligar_engasga_acende_e_termina_no_tcham():
    f = sm.Fita()
    assert f.nivel(0.0) == 0.0 and not f.acesa
    f.ligar(10.0)
    niveis = [f.nivel(10.0 + i * sm.LIGAR_S + 1e-6) for i in range(len(sm.LIGAR))]
    acendeu = niveis.index(next(n for n in niveis if n > 0))
    assert 0.0 in niveis[acendeu:]  # engasga depois de acender
    assert max(niveis) > 1.0 and niveis[-1] == 1.0  # o clarão do "tcham", e fica cheia
    fim = 10.0 + len(sm.LIGAR) * sm.LIGAR_S + 0.01
    assert f.nivel_base(fim) == 1.0 and f.nivel(fim) in sm.PULSO


def test_desligar_pisca_e_apaga():
    f = sm.Fita()
    f.ligar(0.0)
    f.desligar(5.0)
    assert not f.acesa and f.nivel(5.0) > 0
    assert f.nivel(5.0 + len(sm.DESLIGAR) * sm.DESLIGAR_S + 0.01) == 0.0


def test_quieto_fica_cheia_e_nao_repinta():
    f = sm.Fita()
    f.ligar(0.0)
    depois = len(sm.LIGAR) * sm.LIGAR_S + 1
    f.tick(depois, quieto=True)
    for k in range(20):
        sujo, prazo = f.tick(depois + k * 0.37, quieto=True)
        assert sujo is None and prazo == float("inf")
    assert f.nivel(depois + 3, quieto=True) == 1.0


def test_no_pulso_so_os_canais_repintam_um_degrau_por_vez():
    f = sm.Fita()
    f.ligar(0.0)
    t = len(sm.LIGAR) * sm.LIGAR_S + 0.01
    assert f.tick(t)[0] == "tudo"  # o fim do ligar
    sujos = []
    while t < 13.0:
        sujo, prazo = f.tick(t)
        sujos.append(sujo)
        t = prazo + 1e-6
    assert set(sujos) <= {"canais", None} and sujos.count("canais") >= 10
    assert f.prazo(20.0) == pytest.approx(20.0 + sm.PULSO_S)


def test_faixas_cobrem_a_luz_e_ficam_justas():
    a = np.zeros((200, 400), np.uint8)
    a[10:14, 20:380] = 255
    a[100:160, 50:52] = 90
    rs = sm.faixas(a)
    cob = np.zeros_like(a, bool)
    for x, y, w, h in rs:
        cob[y:y + h, x:x + w] = True
    assert cob[a > 0].all()
    assert cob.sum() < 0.12 * a.size


# ---------------------------------------------------------------- a peça e a T1


def test_resolver_pega_a_fita_do_tema_das_molduras(temas):
    m = pc.resolver(pc.ConfigPecas(graficos=TEMA), [temas])
    assert m.molduras is not None and m.led is not None
    assert sm.tema_das_molduras(m) == TEMA
    assert pc.resolver(pc.ConfigPecas(), [temas]).led is None
    assert m.da_camada("graficos")[-1] == m.led  # trocar a fita é trocar a camada dos gráficos


def test_fita_de_outro_tema_que_nao_o_das_molduras_e_ignorada(temas, tmp_path):
    outro = tmp_path / "temas"
    import shutil

    shutil.copytree(temas / TEMA, outro / TEMA)
    shutil.copytree(temas / TEMA, outro / "outro")
    cfg = pc.ConfigPecas(graficos=TEMA, trocas={pc.LED: "outro"})
    assert pc.resolver(cfg, [outro]).led is None


def test_t1_guarda_o_vidro_translucido(tmp_path):
    arte = _arte(tmp_path / "arte", vidro=200)
    prontas, res = t1.preparar(arte, None)
    m = next(m for m in sm.NIGHT_CITY if m.nome == "player")
    x0, y0, x1, y1 = m.miolo
    assert prontas[pc.MOLDURAS][(y0 + y1) // 2, (x0 + x1) // 2, 3] == 200
    assert res[pc.MOLDURAS].resultado != "falha" and res[pc.LED].resultado != "falha"


def test_t1_recusa_texto_descoberto_e_fita_na_abertura(tmp_path):
    arte = _arte(tmp_path / "arte")
    g = arte / "graficos"
    mold = np.asarray(Image.open(g / "molduras.png")).copy()
    x0, y0, x1, y1 = L.caixa_tela(L.CAIXAS["historico"], 2560, 1440)
    mold[y0 + 20:y0 + 80, x0 + 20:x0 + 200] = 0  # um buraco embaixo do LOAD HISTORY
    Image.fromarray(mold).save(g / "molduras.png")
    prontas, res = t1.preparar(arte, None)
    avisos = t1.conferir_conjunto(TEMA, [tmp_path / "nada"], prontas, res)
    assert res[pc.MOLDURAS].resultado == "falha" and any("descoberta" in a for a in avisos)
    _arte(arte)
    luz = np.asarray(Image.open(g / "molduras-led.png")).copy()
    luz[600:640, 1200:1400] = (255, 0, 0, 255)  # luz no meio do quarto
    Image.fromarray(luz).save(g / "molduras-led.png")
    prontas, res = t1.preparar(arte, None)
    avisos = t1.conferir_conjunto(TEMA, [tmp_path / "nada"], prontas, res)
    assert res[pc.LED].resultado == "falha" and any("pela fita" in a for a in avisos)


def test_t1_recusa_fita_sem_molduras(tmp_path):
    arte = _arte(tmp_path / "arte", molduras=False)
    prontas, res = t1.preparar(arte, None)
    t1.conferir_conjunto(TEMA, [tmp_path / "nada"], prontas, res)
    assert res[pc.LED].resultado == "falha"


# ---------------------------------------------------------------- na tela


def _ligada(t, mono=5.0):
    t.scene_tick(0.0, QHD)
    t.scene_tick(mono, QHD)


def test_sem_fita_no_tema_nada_muda(temas):
    t = _tela()
    sn, agora = _snap()
    t._snap = sn
    assert t._fita_tick(0.0, QHD) == ([], float("inf"))


def test_abrir_com_o_tema_liga_a_fita_com_o_tcham(temas):
    t = _tela(pc.resolver(pc.ConfigPecas(graficos=TEMA), [temas]))
    t._snap = _snap()[0]
    rects, prazo = t._fita_tick(0.0, QHD)
    assert t.fita.acesa and prazo == pytest.approx(sm.LIGAR_S)
    assert any(r.contains(QRect(*sm.canais(TEMA)[0])) for r in santuario.led_no_dispositivo(QHD)[1])


def test_pulso_repinta_so_os_canais_e_o_jogo_para(temas):
    t = _tela(pc.resolver(pc.ConfigPecas(graficos=TEMA), [temas]))
    t._snap = _snap()[0]
    t._fita_tick(0.0, QHD)
    t._fita_tick(3.0, QHD)  # o fim do ligar
    rects, prazo = t._fita_tick(4.0 + 1e-6, QHD)
    assert rects == [QRect(*c) for c in sm.canais(TEMA)] and prazo == pytest.approx(5.0)
    t._snap = _snap(gaming=True)[0]
    t._fita_tick(5.0 + 1e-6, QHD)  # volta ao cheio uma vez
    assert t._fita_tick(6.0 + 1e-6, QHD) == ([], float("inf"))


def test_no_tema_do_proprio_jogo_o_pulso_segue_com_ele(temas):
    """(2026-12-10) O Night City só existe com o Cyberpunk aberto: no tema que o jogo pediu, a fita pulsa."""
    t = _tela(pc.resolver(pc.ConfigPecas(graficos=TEMA), [temas]))
    t._jogo = {"graficos": TEMA}
    t._snap = _snap(gaming=True)[0]
    t._fita_tick(0.0, QHD)
    t._fita_tick(3.0, QHD)  # o fim do ligar
    canais = [QRect(*c) for c in sm.canais(TEMA)]
    for n in (4, 5, 6):
        rects, prazo = t._fita_tick(n + 1e-6, QHD)
        assert rects == canais and prazo == pytest.approx(n + 1.0)


def test_o_caminho_curto_do_pulso_pinta_igual_ao_inteiro(temas):
    t = _tela(pc.resolver(pc.ConfigPecas(graficos=TEMA), [temas]))
    sn, agora = _snap()
    t._snap = sn
    _ligada(t)
    mono = 7.0 + 1e-6  # um degrau abaixo do cheio
    assert t.fita.nivel(mono) < 1.0
    inteira = QImage(QHD, QImage.Format.Format_RGB32)
    p = QPainter(inteira)
    t.paint(p, QHD, sn, agora, mono=mono)
    p.end()
    curta = inteira.copy()
    p = QPainter(curta)
    p.fillRect(curta.rect(), 0)
    p.end()
    canais = t._canais(2560)
    curtos = [c for c in canais if t._so_canal(c, 2560 / 1920)]
    assert len(curtos) >= len(canais) - 1  # só o do UNIT SPEC fica de fora (os cartões passam por cima dele)
    for c in canais:
        p = QPainter(curta)
        t.paint(p, QHD, sn, agora, mono=mono, region=c)
        p.end()
    a, b = _np(inteira), _np(curta)
    for c in canais:
        assert (a[c.top():c.bottom() + 1, c.left():c.right() + 1] == b[c.top():c.bottom() + 1,
                                                                        c.left():c.right() + 1]).all()
    x0, y0, x1, y1 = sm.NIGHT_CITY[0].canal  # e o pulso mudou mesmo o canal
    cheia = QImage(QHD, QImage.Format.Format_RGB32)
    p = QPainter(cheia)
    t.paint(p, QHD, sn, agora, mono=6.0 + 1e-6, region=QRect(x0, y0, x1 - x0, y1 - y0))
    p.end()
    assert (_np(cheia)[y0:y1, x0:x1] != a[y0:y1, x0:x1]).any()


def test_balao_por_cima_tira_do_caminho_curto(temas):
    t = _tela(pc.resolver(pc.ConfigPecas(graficos=TEMA), [temas]))
    t._snap = _snap()[0]
    _ligada(t)
    c = t._canais(2560)[0]
    t._balao_pintado = ts.QRectF(0, 0, 1920, 1080)
    assert not t._so_canal(c, 2560 / 1920)


def test_troca_para_o_tema_acende_no_fim_e_a_volta_apaga_antes(temas):
    t = _tela()
    sn, agora = _snap()
    t._snap = sn
    t.final_magia = None
    t.trocar_tema(pc.ConfigPecas(graficos=TEMA), QHD, [temas], sincrona=True)
    mono = 0.0
    while t.troca is not None and mono < 10:
        t.scene_tick(mono, QHD)
        assert t.fita.nivel_base(mono) == 0.0 or t.troca is None
        mono += 0.05
    assert t.fita.acesa and santuario.montagem().led is not None
    _ligada(t, mono + 3)
    t.trocar_tema(pc.ConfigPecas(), QHD, [temas], sincrona=True)
    t.scene_tick(mono + 4, QHD)
    assert not t.fita.acesa  # desliga piscando com a magia começando
    while t.troca is not None and mono < 30:
        mono += 0.05
        t.scene_tick(mono + 4, QHD)
    assert santuario.montagem().led is None and t.fita.nivel_base(mono + 10) == 0.0


# ------------------------------------------------- (§12.8) as cores do texto, das barras e dos gráficos


def _regs(dados: dict | None = None) -> tuple[list, np.ndarray]:
    img = QImage(QHD, QImage.Format.Format_RGB32)
    img.fill(0)
    p = QPainter(img)
    d = st.dados_exemplo() if dados is None else dados
    regs = st.desenhar(p, 2560 / 1920, d)
    p.end()
    return regs, _np(img)


def _cor_do(regs, texto: str) -> str:
    return next(r.cor for r in regs if r.texto == texto)


def _hex(px) -> str:
    return "#{:02x}{:02x}{:02x}".format(*px[:3])


def _barra(regs, img, caixa: str, i: int) -> str:
    r = [g.rect for g in regs if g.caixa == caixa and g.tipo == "barra"][i]
    return _hex(img[r.center().y(), r.left() + 1])


def test_os_outros_temas_ficam_com_a_paleta_de_hoje():
    assert sm.cores(None) is None and sm.cores("base") is None
    hoje = L.cores_do_tema()
    for papel in L.PAPEIS:
        assert hoje.tabelas[papel, False] == L.PALETA
        assert all(hoje.tabelas[papel, True][k] == L.PALETA[L.MADEIRA.get(k, k)] for k in L.PALETA)
    regs, img = _regs()
    assert _cor_do(regs, "MELCHIOR") == L.PALETA["vi"] and _cor_do(regs, "LOAD HISTORY") == L.PALETA["ti"]
    assert _barra(regs, img, "melchior", 0) == L.PALETA["vi"]


def test_night_city_pinta_como_o_jogo():
    L.definir_cores(sm.cores(TEMA))
    vermelho, ciano, amarelo, verde, apagado = "#ff5e56", "#5ef6ff", "#f2b636", "#1ed676", "#b5534e"
    assert (L.cor("ti"), L.cor("tx"), L.cor("mu"), L.cor("ok"), L.cor("alerta")) == \
        (vermelho, ciano, apagado, verde, amarelo)
    assert L.cor("tx", L.CAIXAS["radio"]) == ciano  # a rádio é de vidro: sem a troca da madeira
    linhas = {L.cor(k, papel="linha") for k in ("vi", "gr", "bl")}
    assert len(linhas) == 3 and ciano in linhas  # as três do LOAD HISTORY continuam diferentes
    regs, img = _regs()
    assert {_cor_do(regs, n) for n in ("MELCHIOR", "BALTHASAR", "CASPER")} == {vermelho}
    assert _cor_do(regs, "LOAD HISTORY") == vermelho and _cor_do(regs, "15%") == ciano
    assert _cor_do(regs, "■") == L.cor("vi", papel="linha")  # a legenda leva a cor da linha
    assert {_barra(regs, img, u, 0) for u in ("melchior", "balthasar", "casper")} == {ciano}
    r = [g.rect for g in regs if g.caixa == "melchior" and g.tipo == "barra"][0]
    assert _hex(img[r.center().y(), r.right() - 1]) == "#1e5a5e"  # o trilho


def test_a_leitura_quente_fica_amarela_so_no_tema_que_pede():
    d = st.dados_exemplo()
    d["cpu_temp"] = 85
    regs, img = _regs(d)
    assert _barra(regs, img, "melchior", 1) == L.PALETA["vi"]  # hoje: a barra fica na cor da unidade
    L.definir_cores(sm.cores(TEMA))
    regs, img = _regs(d)
    assert _barra(regs, img, "melchior", 1) == "#f2b636" and _barra(regs, img, "melchior", 0) == "#5ef6ff"
    d["cpu_temp"] = 50
    regs, img = _regs(d)
    assert _barra(regs, img, "melchior", 1) == "#5ef6ff"


def test_troca_anima_as_cores_em_degraus_e_volta(temas):
    t = _tela()
    t._snap = _snap()[0]
    t.final_magia = None
    caixas = {ts.dev_rect(r, 2560 / 1920).getRect() for r in ts.CAIXAS_RECT.values()}

    def trocar(cfg, mono):
        vistos, repintou = [], False
        t.trocar_tema(cfg, QHD, [temas], sincrona=True)
        while t.troca is not None and mono < 60:
            antes = L.cor("ti")
            rects, _ = t.scene_tick(mono, QHD)
            if L.cor("ti") != antes:
                repintou |= caixas <= {r.getRect() for r in rects}
                vistos.append(L.cor("ti"))
            mono += 0.05
        return vistos, repintou, mono

    vistos, repintou, mono = trocar(pc.ConfigPecas(graficos=TEMA), 0.0)
    assert len(vistos) >= ts.CORES_DEGRAUS - 1 and vistos[-1] == "#ff5e56" and repintou
    assert L.cores_definidas() == sm.cores(TEMA)
    vistos, repintou, _ = trocar(pc.ConfigPecas(), mono + 1)
    assert len(vistos) >= ts.CORES_DEGRAUS - 1 and vistos[-1] == L.PALETA["ti"] and repintou
    assert L.cores_definidas() is None


def test_abrir_com_o_tema_ja_vem_com_as_cores_dele(temas):
    _tela(pc.resolver(pc.ConfigPecas(graficos=TEMA), [temas]))
    assert L.cor("ti") == "#ff5e56"
    _tela(pc.PADRAO)
    assert L.cores_definidas() is None
