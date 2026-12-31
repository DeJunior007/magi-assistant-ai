"""O tema de molduras ``capa-laranja`` (§12.7/§12.8): o celular de capa laranja, as barras de vida e o detalhe
vivo da cara (a piscada e o raio, também com jogo aberto), com a entrada "o celular liga". Tudo com arte
inventada."""

from __future__ import annotations

import random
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
TEMA = "capa-laranja"
CARA, *BRACOS = sm.VIVOS[TEMA].canais
pytestmark = pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")


# ---------------------------------------------------------------- arte inventada


def _arte(pasta: Path, luz_solta: bool = False, meio: bool = False) -> Path:
    """Molduras: o alfa das de hoje, laranja; a cara opaca com os olhos fechados; os bracinhos em escada.
    Luz: os olhos abertos (a cara inteira), o fio da tela e os bracinhos."""
    g = pasta / "graficos"
    g.mkdir(parents=True, exist_ok=True)
    hoje = np.asarray(Image.open(pc.PASTA_IMAGENS / "molduras.webp").convert("RGBA")).copy()
    mold = np.zeros_like(hoje)
    mold[hoje[..., 3] >= 230] = (232, 104, 42, 255)
    luz = np.zeros_like(hoje)
    x0, y0, x1, y1 = CARA
    mold[y0:y1, x0:x1] = (232, 104, 42, 255)
    mold[y0 + 18:y0 + 20, x0 + 22:x0 + 44] = (74, 26, 8, 255)  # os olhos fechados
    mold[y0 + 18:y0 + 20, x0 + 52:x0 + 74] = (74, 26, 8, 255)
    luz[y0:y1, x0:x1] = mold[y0:y1, x0:x1]
    luz[y0 + 10:y0 + 26, x0 + 22:x0 + 44] = (111, 214, 255, 255)  # os olhos abertos
    luz[y0 + 10:y0 + 26, x0 + 52:x0 + 74] = (111, 214, 255, 255)
    for bx0, by0, bx1, by1 in BRACOS:  # um raio em escada: opaco onde há raio, vazio em volta
        mold[by0:by1, bx0:bx1] = 0
        for k, y in enumerate(range(by0, by1, 6)):
            xa = bx0 + (k % 3) * (bx1 - bx0) // 4
            mold[y:y + 6, xa:xa + (bx1 - bx0) // 2] = (255, 216, 74, 255)
            luz[y:y + 6, xa:xa + (bx1 - bx0) // 2] = (255, 240, 160, 255)
    for m in sm.CAPA_LARANJA:  # o fio de luz da tela, por dentro do celular
        if m.material == sm.CELULAR:
            a, b, c, d = m.miolo
            luz[b:b + 2, a + 4:c - 4] = (111, 214, 255, 160)
    if luz_solta:  # luz em cima do cenário, dentro do canal do bracinho
        bx0, by0, bx1, by1 = BRACOS[0]
        vazio = mold[by0:by1, bx0:bx1, 3] == 0
        luz[by0:by1, bx0:bx1][vazio] = (255, 240, 160, 120)
    if meio:
        mold[y0 + 2:y0 + 6, x0 + 4:x0 + 20, 3] = 180
    Image.fromarray(mold).save(g / "molduras.png")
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


def _fim_do_ligar(t0: float = 0.0) -> float:
    return t0 + len(sm.LIGAR) * sm.LIGAR_S + 0.01


# ---------------------------------------------------------------- geometria


def test_as_caixas_sao_as_do_night_city_sem_a_fita_no_topo():
    assert [(m.nome, m.x0, m.y0, m.x1, m.y1) for m in sm.CAPA_LARANJA] == \
        [(m.nome, m.x0, m.y0, m.x1, m.y1) for m in sm.NIGHT_CITY]
    assert not any(m.fita for m in sm.CAPA_LARANJA)
    assert {m.nome for m in sm.CAPA_LARANJA if m.material == sm.CELULAR} == {"player", "radio"}
    assert sm.canais(TEMA) == tuple((x0, y0, x1 - x0, y1 - y0) for x0, y0, x1, y1 in sm.VIVOS[TEMA].canais)


def test_todo_texto_cabe_no_miolo_do_celular_e_da_capa():
    img = QImage(QHD, QImage.Format.Format_RGB32)
    p = QPainter(img)
    regs = st.desenhar(p, 2560 / 1920, st.dados_extremos())
    p.end()
    miolos = [m.miolo for m in sm.CAPA_LARANJA]
    for r in regs:
        q = r.rect
        assert any(x0 <= q.left() and y0 <= q.top() and q.right() < x1 and q.bottom() < y1
                   for x0, y0, x1, y1 in miolos), (r.caixa, r.texto, q)


def test_a_cara_e_os_bracinhos_ficam_no_recorte_de_hoje_e_fora_dos_textos():
    ref = np.asarray(Image.open(pc.PASTA_IMAGENS / "molduras.webp").convert("RGBA"))[..., 3]
    fora = ndimage.binary_erosion(ref <= 25, np.ones((3, 3), bool), t1.FOLGA, border_value=1)
    for x0, y0, x1, y1 in sm.VIVOS[TEMA].canais:
        assert not fora[y0:y1, x0:x1].any(), (x0, y0)
        c = QRect(x0, y0, x1 - x0, y1 - y0)
        img = QImage(QHD, QImage.Format.Format_RGB32)
        p = QPainter(img)
        regs = st.desenhar(p, 2560 / 1920, st.dados_extremos())
        p.end()
        assert not any(r.rect.intersects(c) for r in regs if r.texto), (x0, y0)


# ---------------------------------------------------------------- a piscada e o raio no tempo


def _agenda(segundos: float = 900.0, semente: int = 7):
    f = sm.Fita()
    f.definir_vivo(sm.vivo(TEMA), random.Random(semente))
    f.ligar(0.0)
    t = _fim_do_ligar()
    f.tick(t)
    eventos, repinturas = [], 0
    antes = f.nivel(t)
    while t < segundos:
        sujo, prazo = f.tick(t)
        n = f.nivel(t)
        assert f.nivel(t) == n and f.prazo(t) == prazo  # perguntar de novo dá o mesmo
        if sujo == "canais":
            repinturas += 1
            if antes == 1.0 and not (eventos and t - eventos[-1][0] < 0.5):  # a dupla é uma piscada só
                eventos.append((t, "raio" if n > 1 else "pisca"))
        elif sujo is not None:
            pytest.fail(f"o detalhe vivo repintou {sujo!r}")
        antes = n
        assert prazo > t
        t = prazo + 1e-6
    return eventos, repinturas


def test_pisca_a_cada_5_a_9_s_e_o_raio_a_cada_40_a_90_s():
    eventos, _ = _agenda()
    piscas = [t for t, e in eventos if e == "pisca"]
    raios = [t for t, e in eventos if e == "raio"]
    assert len(raios) >= 900 // 90 - 1
    vao = np.diff(piscas)
    # entre duas piscadas: 5 a 9 s (mais a duração dela, e o raio pode empurrar)
    assert vao.min() >= 5.0 and np.median(vao) <= 9.5
    assert all(40.0 <= d <= 91.0 for d in np.diff(raios))


def test_niveis_da_piscada_e_do_raio():
    assert min(n for n, _ in sm.PISCA + sm.PISCA_DUPLA) == 0.0
    assert max(n for n, _ in sm.RAIO) > 1.0 and all(n >= 1.0 for n, _ in sm.RAIO)  # o clarão do "tcham"
    assert all(d <= 0.15 for _, d in sm.PISCA + sm.PISCA_DUPLA + sm.RAIO)


def test_repinta_pouco():
    _, repinturas = _agenda(600.0)
    assert repinturas / 600.0 < 0.6  # menos de uma repintura dos canais a cada 1,6 s (o pulso da NC: 1/s)


def test_sem_vivo_continua_o_pulso():
    f = sm.Fita()
    f.definir_vivo(None)
    f.ligar(0.0)
    assert f.nivel(_fim_do_ligar() + 3) in sm.PULSO


# ---------------------------------------------------------------- na tela


def _montagem(temas):
    return pc.resolver(pc.ConfigPecas(graficos=TEMA), [temas])


def test_entrada_o_celular_liga_com_o_tcham(temas):
    m = _montagem(temas)
    assert m.led is not None and sm.tema_das_molduras(m) == TEMA
    t = _tela(m)
    t._snap = _snap(gaming=True)[0]
    rects, prazo = t._fita_tick(0.0, QHD)
    assert t.fita.acesa and prazo == pytest.approx(sm.LIGAR_S) and t.fita.vivo == sm.vivo(TEMA)
    niveis = [t.fita.nivel(i * sm.LIGAR_S + 1e-6) for i in range(len(sm.LIGAR))]
    assert niveis[0] == 0.0 and max(niveis) > 1.0  # olhos fechados, engasga, abre e o clarão


def test_pisca_com_jogo_aberto_e_para_sem_graficos_animados(temas):
    t = _tela(_montagem(temas))
    t._snap = _snap(gaming=True)[0]
    t.fita.definir_vivo(sm.vivo(TEMA), random.Random(3))
    t._fita_tick(0.0, QHD)
    mono, sujos = _fim_do_ligar(), []
    t._fita_tick(mono, QHD)
    while mono < 30.0:
        rects, prazo = t._fita_tick(mono, QHD)
        sujos += rects
        mono = prazo + 1e-6
    assert sujos and {r.getRect() for r in sujos} <= set(sm.canais(TEMA))
    t.player.animado = False
    t._fita_tick(mono, QHD)
    assert t._fita_tick(mono + 1, QHD) == ([], float("inf"))


def test_o_caminho_curto_da_piscada_pinta_igual_ao_inteiro(temas):
    t = _tela(_montagem(temas))
    sn, agora = _snap(gaming=True)
    t._snap = sn
    t.fita.definir_vivo(sm.vivo(TEMA), random.Random(1))
    t.scene_tick(0.0, QHD)
    t.scene_tick(5.0, QHD)
    mono = t.fita.prazo(5.0)  # a primeira piscada
    while t.fita.nivel(mono + 1e-6) != 0.0:
        mono = t.fita.prazo(mono + 1e-6)
    mono += 1e-6
    inteira = QImage(QHD, QImage.Format.Format_RGB32)
    p = QPainter(inteira)
    t.paint(p, QHD, sn, agora, mono=mono)
    p.end()
    canais = t._canais(2560)
    curta = QImage(QHD, QImage.Format.Format_RGB32)
    p = QPainter(curta)
    t.paint(p, QHD, sn, agora, mono=5.0)  # a tela de antes, de olhos abertos
    p.end()
    assert all(t._so_canal(c, 2560 / 1920) for c in canais)
    for c in canais:
        p = QPainter(curta)
        t.paint(p, QHD, sn, agora, mono=mono, region=c)
        p.end()
    a, b = _np(inteira), _np(curta)
    for c in canais:
        assert (a[c.top():c.bottom() + 1, c.left():c.right() + 1] ==
                b[c.top():c.bottom() + 1, c.left():c.right() + 1]).all()
    x0, y0, x1, y1 = CARA  # e a piscada fechou os olhos mesmo
    aberta = QImage(QHD, QImage.Format.Format_RGB32)
    p = QPainter(aberta)
    t.paint(p, QHD, sn, agora, mono=5.0)
    p.end()
    assert (_np(aberta)[y0:y1, x0:x1] != a[y0:y1, x0:x1]).any()


def test_t1_recusa_luz_solta_e_moldura_meio_transparente_no_canal(tmp_path):
    for kw, palavra in (({"luz_solta": True}, "luz fora"), ({"meio": True}, "meio transparente")):
        arte = _arte(tmp_path / palavra.replace(" ", "-"), **kw)
        prontas, res = t1.preparar(arte, None)
        avisos = t1.conferir_conjunto(TEMA, [tmp_path / "nada"], prontas, res)
        assert res[pc.MOLDURAS].resultado == "falha" and any(palavra in a for a in avisos), avisos


def test_t1_deixa_o_personagem_subir_da_borda_so_na_caixa_dele(tmp_path):
    x0, y0, x1, y1 = sm.VIVOS[TEMA].sobe
    for dx, passa in ((0, True), (-120, False)):
        arte = _arte(tmp_path / str(passa))
        arq = arte / "graficos" / "molduras.png"
        mold = np.asarray(Image.open(arq)).copy()
        mold[y0 + 20:y1, x0 + 20 + dx:x1 - 20 + dx] = (158, 220, 184, 255)
        Image.fromarray(mold).save(arq)
        prontas, res = t1.preparar(arte, None)
        avisos = t1.conferir_conjunto(TEMA, [tmp_path / "nada"], prontas, res)
        assert (res[pc.MOLDURAS].resultado != "falha") is passa, avisos


# ---------------------------------------------------------------- as cores: a capa e as barras de vida


def _regs(dados):
    img = QImage(QHD, QImage.Format.Format_RGB32)
    img.fill(0)
    p = QPainter(img)
    regs = st.desenhar(p, 2560 / 1920, dados)
    p.end()
    return regs, _np(img)


def _barra(regs, img, caixa, i):
    r = [g.rect for g in regs if g.caixa == caixa and g.tipo == "barra"][i]
    return "#{:02x}{:02x}{:02x}".format(*img[r.center().y(), r.left() + 1][:3])


def test_titulo_na_cor_da_capa_e_valor_no_azul():
    L.definir_cores(sm.cores(TEMA))
    regs, _ = _regs(st.dados_exemplo())
    cor = {r.texto: r.cor for r in regs if r.texto}
    assert cor["MELCHIOR"] == cor["LOAD HISTORY"] == "#ff8a40" and cor["15%"] == "#8ae4ff"
    assert L.cor("tx", L.CAIXAS["radio"]) == "#8ae4ff"  # a rádio é o celular: sem madeira
    assert len({L.cor(k, papel="linha") for k in ("vi", "gr", "bl")}) == 3


def test_barra_de_vida_verde_amarela_e_vermelha():
    L.definir_cores(sm.cores(TEMA))
    d = st.dados_exemplo()
    for temp, cor in ((50, "#60d868"), (85, "#f8c030"), (95, "#f85838")):
        d["cpu_temp"] = temp
        regs, img = _regs(d)
        assert _barra(regs, img, "melchior", 1) == cor, temp
        assert _barra(regs, img, "melchior", 0) == "#60d868"  # o LOAD fica verde
    d["cpu_temp"] = 95
    regs, _ = _regs(d)
    assert next(r.cor for r in regs if r.texto == "90°+") == "#f8c030"  # o texto do estado fica amarelo
