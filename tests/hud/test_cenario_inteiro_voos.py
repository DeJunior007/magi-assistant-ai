"""O que passa voando ao longe no céu de um cenário inteiro (``[[cenario.voo]]``, 2026-12-08): o tema.toml,
o recorte pelo céu, o desfoque e a névoa do plano longe, o sorteio dos grupos, o sentido, a onda, o bater de
asas, o balanço, o rastro de brilhos, o sumiço quando o tema sai e a T1. Tudo sintético: um bando de blocos
e um balão de blocos."""

from __future__ import annotations

import json
import random
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image
from PySide6.QtGui import QImage, QPainter
from wired import santuario
from wired import santuario_elementos as se
from wired import santuario_luz as luz
from wired import santuario_pecas as pc
from wired import santuario_pontos as sp
from wired import santuario_voos as sv

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_inteiro_check as ic  # noqa: E402
import santuario_inteiro_sintetico as sint  # noqa: E402
import santuario_pecas_tema as t1  # noqa: E402


@pytest.fixture(autouse=True)
def _limpo():
    yield
    santuario.definir_montagem(pc.PADRAO)
    santuario.definir_hora(luz.Hora())
    santuario.limpar_cache()


def _folha(pasta: Path, nome: str, w: int = 12, h: int = 8, n: int = 4, ms: int = 100) -> Path:
    """``n`` quadros: a metade da esquerda vermelha e a da direita azul (para ver o lado), opacos."""
    img = np.zeros((h, w * n, 4), np.uint8)
    for i in range(n):
        img[:, i * w:i * w + w // 2] = (220, 30, 30, 255)
        img[:, i * w + w // 2:(i + 1) * w] = (30, 30, 220, 255)
    Image.fromarray(img).save(pasta / f"{nome}.png")
    d = {"frames": [{"frame": {"x": i * w, "y": 0, "w": w, "h": h}, "duration": ms} for i in range(n)],
         "meta": {"frameTags": [{"name": "voo", "from": 0, "to": n - 1}]}}
    (pasta / f"{nome}.json").write_text(json.dumps(d), encoding="utf-8")
    return pasta / f"{nome}.png"


def _qimg(a: np.ndarray) -> QImage:
    a = np.ascontiguousarray(a)
    return QImage(a.data, a.shape[1], a.shape[0], a.shape[1] * 4, QImage.Format.Format_RGBA8888).copy()


def _voo(png: Path, nome: str = "bando", grupo: str = "ceu", altura=(20, 20), travessia=(10.0, 10.0),
         onda=(0.0, 0.0)) -> pc.VooTema:
    return pc.VooTema(nome, grupo, png, altura, travessia, onda)


def _ceu(w: int = 100, h: int = 40, aberto: np.ndarray | None = None, foco: float = 0.0,
         nevoa: float = 0.0) -> sv.Ceu:
    ab = np.full((h, w), 255, np.uint8) if aberto is None else aberto
    return sv.Ceu(ab, (None, None, None), foco, nevoa)


def _alfa(img: QImage) -> np.ndarray:
    return se._alfa(img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied))


# ---------------------------------------------------------------- o tema.toml


def test_os_voos_sao_lidos_e_os_estranhos_ficam_de_fora(tmp_path):
    base = {"nome": "bando", "grupo": "ceu", "folha": "elementos/bando.png", "altura": [200, 300],
            "travessia": [12, 18]}
    grupos = {"ceu": [120, 360], "sobra": [10, 20], "ruim": [0, 5]}
    voos, gs = pc.ler_voos([base, base | {"nome": "balao", "onda": [6, 4.5]}], grupos, tmp_path)
    assert [v.nome for v in voos] == ["bando", "balao"]
    assert voos[0].altura == (200, 300) and voos[0].travessia == (12.0, 18.0) and voos[0].onda == (0.0, 0.0)
    assert voos[1].onda == (6.0, 4.5)
    assert voos[0].folha == (tmp_path / "elementos" / "bando.png").absolute()
    assert gs == (("ceu", (120.0, 360.0)),)   # só os grupos usados; o de intervalo 0 sai
    for ruim in ({"grupo": "outro"}, {"grupo": "ruim"}, {"altura": [300, 200]}, {"altura": [1.5, 2]},
                 {"travessia": [0, 3]}, {"folha": "../fora.png"}, {"folha": "a/b/c.png"}, {"onda": [-1, 2]},
                 {"nome": ""}):
        assert pc.ler_voos([base | ruim], grupos, tmp_path)[0] == (), ruim
    assert pc.ler_voos(None, None, tmp_path) == ((), ())


def test_o_movimento_e_o_rastro_sao_lidos_e_os_exagerados_ficam_de_fora(tmp_path):
    base = {"nome": "grande", "grupo": "ceu", "folha": "elementos/grande.png", "altura": [200, 300],
            "travessia": [10, 14]}
    grupos = {"ceu": [120, 360]}
    voos, _ = pc.ler_voos([base | {"bate": 3, "balanco": [3, 6.5], "rastro": {"cor": "#D8F4FF", "vida": 0.8}},
                           base | {"nome": "liso", "rastro": {"cor": "#ffffff"}}], grupos, tmp_path)
    assert (voos[0].bate, voos[0].balanco, voos[0].rastro) == (3.0, (3.0, 6.5), ("#D8F4FF", 0.8))
    assert voos[1].rastro == ("#ffffff", 0.6) and voos[1].bate == 0.0 and voos[1].balanco == (0.0, 0.0)
    for ruim in ({"bate": 20}, {"bate": -1}, {"bate": True}, {"balanco": [30, 5]}, {"balanco": [3, 0]},
                 {"rastro": "#ffffff"}, {"rastro": {"cor": "azul"}},
                 {"rastro": {"cor": "#ffffff", "vida": 0}},
                 {"rastro": {"cor": "#ffffff", "vida": 9}}):
        assert pc.ler_voos([base | ruim], grupos, tmp_path)[0] == (), ruim


# ---------------------------------------------------------------- o céu


def test_abertura_multiplica_o_que_tampa():
    est = np.zeros((4, 6, 4), np.uint8)
    est[:, :2, 3] = 255                     # a estrutura tampa as 2 primeiras colunas
    perto = np.zeros((4, 6, 4), np.uint8)
    perto[2:, :, 3] = 128                   # o plano perto tampa meio, embaixo
    ab = sv.abertura((6, 4), _qimg(est), _qimg(perto), None)
    assert (ab[:, :2] == 0).all() and (ab[:2, 2:] == 255).all()
    assert abs(int(ab[3, 4]) - 127) <= 1


def test_a_cor_do_ceu_e_a_media_de_onde_ele_aparece():
    ceu = np.zeros((2, 4, 4), np.uint8)
    ceu[..., 3] = 255
    ceu[:, :2, :3] = (200, 100, 0)
    ceu[:, 2:, :3] = (0, 0, 0)
    ab = np.zeros((2, 4), np.uint8)
    ab[:, :2] = 255                         # só a metade colorida aparece
    cores = sv.cor_das_linhas(_qimg(ceu), ab)
    assert np.allclose(cores[0], (200, 100, 0), atol=1)
    c = sv.Ceu(ab, (cores, None, cores * 0), pesos=lambda: (0.5, 0.0, 0.5))
    assert np.allclose(c.cor(1), (100, 50, 0), atol=1)
    assert sv.cor_das_linhas(None, ab) is None


def test_desfocar_espalha_sem_perder_e_a_nevoa_nao_mexe_no_alfa():
    a = np.zeros((5, 5, 4), np.uint8)
    a[2, 2] = (0, 0, 255, 255)
    b = sv.desfocar(a, 1.0)
    assert b.shape[0] > 5 and b[..., 3].max() < 255 and abs(int(b[..., 3].sum()) - 255) < 12
    assert sv.desfocar(a, 0.0) is a
    n = sv.nevoar(a, np.array((0.0, 255.0, 0.0)), 0.5)      # RGB verde; a memória é BGRA
    assert tuple(n[2, 2]) == (0, 128, 128, 255) and (n[..., 3] == a[..., 3]).all()


# ---------------------------------------------------------------- as passagens


def test_passa_de_uma_borda_a_outra_e_depois_espera(tmp_path):
    png = _folha(tmp_path, "bando")
    rnd = random.Random(3)
    ps = sv.Passagens("ceu", (60.0, 120.0), [(_voo(png), se.Folha(png))], _ceu(), 0.0, rnd)
    assert 30.0 <= ps._prox <= 60.0                  # a primeira: metade de um intervalo
    mudou, prazo = ps.tick(1.0, None)
    assert ps.agora is None and ps.rects() == [] and prazo <= 6.0
    p = ps.passar(100.0, sentido=1)
    xs = [p.onde(100.0 + t)[0] for t in (0.0, 2.5, 5.0, 9.99)]
    assert xs == sorted(xs) and xs[0] == -12 and xs[-1] >= 98     # de fora da esquerda até a direita
    assert all(x % se.CEL == 0 for x in xs)
    ps.tick(105.0, None)
    assert len(ps.rects()) == 1
    ps.tick(111.0, None)                              # acabou: espera o próximo, de 60 a 120 s
    assert ps.agora is None and 171.0 <= ps._prox <= 231.0


def test_para_a_esquerda_vira_e_anda_ao_contrario(tmp_path):
    png = _folha(tmp_path, "bando")
    ps = sv.Passagens("ceu", (60.0, 60.0), [(_voo(png), se.Folha(png))], _ceu(), 0.0, random.Random(1))
    p = ps.passar(0.0, sentido=-1)
    assert p.onde(0.0)[0] > p.onde(5.0)[0]
    q = p.quadros[0]                                  # BGRA: virado, o azul fica à esquerda
    assert q[0, 0, 0] > q[0, 0, 2] and q[0, -1, 2] > q[0, -1, 0]
    d = ps.passar(0.0, sentido=1).quadros[0]
    assert d[0, 0, 2] > d[0, 0, 0]


def test_a_onda_sobe_e_desce(tmp_path):
    png = _folha(tmp_path, "par")
    v = _voo(png, onda=(6.0, 4.0))
    ps = sv.Passagens("ceu", (60.0, 60.0), [(v, se.Folha(png))], _ceu(), 0.0, random.Random(2))
    p = ps.passar(0.0, sentido=1, y=20)
    ys = {p.onde(t / 10)[1] for t in range(40)}
    assert max(ys) - min(ys) >= 10 and all(abs(y - (20 - 4)) <= 6 + se.CEL for y in ys)


def test_o_sorteio_nao_repete_o_mesmo_seguido(tmp_path):
    a, b = _folha(tmp_path, "a"), _folha(tmp_path, "b")
    voos = [(_voo(a, "a"), se.Folha(a)), (_voo(b, "b"), se.Folha(b))]
    ps = sv.Passagens("ceu", (1.0, 1.0), voos, _ceu(), 0.0, random.Random(5))
    nomes = [ps.passar(float(i)).voo.nome for i in range(12)]
    assert all(x != y for x, y in zip(nomes, nomes[1:], strict=False))
    assert ps.passar(20.0, nome="a").voo.nome == "a"


def test_so_aparece_onde_o_ceu_aparece(tmp_path):
    png = _folha(tmp_path, "bando", w=12, h=8)
    ab = np.full((40, 100), 255, np.uint8)
    ab[:, 50:] = 0                                    # da metade para a direita, a estrutura
    ps = sv.Passagens("ceu", (60.0, 60.0), [(_voo(png), se.Folha(png))], _ceu(aberto=ab), 0.0)
    p = ps.passar(0.0, sentido=1, y=20)
    assert p.x1 == 50                                 # a travessia acaba onde o céu acaba
    t_meio = next(t / 100 for t in range(1000) if p.onde(t / 100)[0] == 44)
    img, x, y = ps.imagem(t_meio)
    a = _alfa(img)
    assert x == 44 and (a[:, :6] == 255).all() and (a[:, 6:] == 0).all()
    ab[:] = 0
    assert ps.imagem(t_meio) is None                  # todo tampado: nada a pintar


def test_desfoca_e_poe_a_nevoa_na_cor_do_ceu(tmp_path):
    png = _folha(tmp_path, "bando")
    ceu = sv.Ceu(np.full((40, 100), 255, np.uint8), (np.full((40, 3), (0.0, 255.0, 0.0)), None, None),
                 foco=1.0, nevoa=1.0)
    ps = sv.Passagens("ceu", (60.0, 60.0), [(_voo(png), se.Folha(png))], ceu, 0.0)
    q = ps.passar(0.0, sentido=1, y=20).quadros[0]
    assert q.shape[0] > 8 and q.shape[1] > 12          # o desfoque espalha
    meio = q[q.shape[0] // 2, q.shape[1] // 4]
    assert meio[1] > 100                               # verde da névoa (NEVOA_K da névoa do plano)


def test_o_tema_sai_parado_some_ja_e_no_meio_some_em_pontilhado(tmp_path):
    png = _folha(tmp_path, "bando")
    palco = SimpleNamespace(elementos=[])
    ps = sv.Passagens("ceu", (60.0, 60.0), [(_voo(png), se.Folha(png))], _ceu(), 0.0)
    ps.palco = palco
    palco.elementos.append(ps)
    ps.sumir(5.0)
    ps.tick(5.0, None)
    assert ps.removido and ps not in palco.elementos
    ps2 = sv.Passagens("ceu", (60.0, 60.0), [(_voo(png), se.Folha(png))], _ceu(), 0.0)
    ps2.palco = palco
    palco.elementos.append(ps2)
    ps2.passar(0.0, sentido=1, y=20)
    ps2.tick(1.0, None)
    ps2.sumir(4.0)
    ps2.tick(4.0 + se.SURGE_S / 2, None)
    img = ps2.imagem(4.0 + se.SURGE_S / 2)
    assert not ps2.removido and img is not None
    a = _alfa(img[0])
    assert 0 < (a > 0).mean() < 1                       # metade em pontilhado
    ps2.tick(4.0 + se.SURGE_S + 0.01, None)
    assert ps2.removido and ps2 not in palco.elementos


def test_criar_faz_uma_passagem_por_grupo(tmp_path):
    a, b = _folha(tmp_path, "a"), _folha(tmp_path, "b")
    m = SimpleNamespace(voos=(_voo(a, "a", "ceu"), _voo(b, "b", "ceu"), _voo(a, "c", "raro")),
                        grupos_voo=(("ceu", (120.0, 360.0)), ("raro", (600.0, 1200.0))),
                        fundo=pc.Fundo())
    est = np.zeros((40, 100, 4), np.uint8)
    ps = sv.criar(m, _qimg(est), None, None, (None, None, None), lambda: (1.0, 0.0, 0.0), 0.0)
    assert [(p.grupo, len(p.voos)) for p in ps] == [("ceu", 2), ("raro", 1)]
    assert ps[0].ceu is ps[1].ceu and ps[0].ceu.foco == pc.Fundo().longe.foco
    assert ps[0].camada == "fundo" and hasattr(ps[0], "paint_brilho") and not hasattr(ps[0], "nivel_luz")
    assert sv.criar(SimpleNamespace(voos=()), None, None, None, (), None, 0.0) == []


def test_pesos_da_hora():
    assert sv.pesos_da_hora(luz.Hora(ceu=(0, 1, 4))) == (0.75, 0.25, 0.0)
    assert sv.pesos_da_hora(luz.Hora(ceu=(2, 2, 0))) == (0.0, 0.0, 1.0)


# ---------------------------------------------------------------- a T1 e a montagem


def _com_voo(origem: Path, altura=(300, 330)) -> None:
    """Põe um voo (e o grupo dele) na origem sintética: a folha em ``cenario/elementos`` e as tabelas no fim
    do ``tema.toml``."""
    _folha(origem / "cenario" / "elementos", "bando", 24, 12)
    with (origem / "tema.toml").open("a", encoding="utf-8") as f:
        f.write(f'\n[cenario.voos]\nceu = [120, 360]\n\n[[cenario.voo]]\nnome = "bando"\ngrupo = "ceu"\n'
                f'folha = "elementos/bando.png"\naltura = [{altura[0]}, {altura[1]}]\ntravessia = [12, 18]\n')


def test_a_t1_quer_a_faixa_num_vao(tmp_path):
    origem = sint.gravar(tmp_path / "o")
    _com_voo(origem)
    tab = tomllib.loads((origem / "tema.toml").read_text(encoding="utf-8"))
    est = sint._estrutura()
    x, y, w, h = sint.POR_CIMA
    pcs = {"cima": (est[y:y + h, x:x + w], x, y)}
    r, _geo = ic.conferir(sint.NOME, tab, est, {}, pcs, [], elementos=origem / "cenario")
    assert not any("voo" in m for m in r.motivos), r.motivos
    op = est[..., 3] >= 128
    cheia = next(int(yy) for yy in range(20, 1400) if op[yy - 10:yy + 10].all())
    tab["cenario"]["voo"][0]["altura"] = [cheia, cheia]
    r, _geo = ic.conferir(sint.NOME, tab, est, {}, pcs, [], elementos=origem / "cenario")
    assert any("nenhum vão" in m for m in r.motivos)
    del tab["cenario"]["voos"]
    r, _geo = ic.conferir(sint.NOME, tab, est, {}, pcs, [], elementos=origem / "cenario")
    assert any("voo bando" in m and "grupo" in m for m in r.motivos)


def test_a_t1_instala_o_voo_e_o_hud_monta(tmp_path):
    origem = sint.gravar(tmp_path / "o")
    _com_voo(origem)
    raiz = tmp_path / "temas"
    assert t1.main([str(origem), "--nome", sint.NOME, "--destino", str(raiz), "--instalar"]) == 0
    pasta = raiz / sint.NOME
    conf = json.loads((pasta / "conferencia.json").read_text(encoding="utf-8"))
    assert set(conf["cenario"]["voos"]) == {"bando"}
    m = pc.resolver(pc.ConfigPecas(sint.NOME), [raiz])
    assert [v.nome for v in m.voos] == ["bando"] and m.grupos_voo == (("ceu", (120.0, 360.0)),)
    (pasta / "elementos" / "bando.png").write_bytes(b"mudou")      # depois da conferência: fica de fora
    santuario.limpar_cache()
    assert pc.resolver(pc.ConfigPecas(sint.NOME), [raiz]).voos == ()


# ---------------------------------------------------------------- o movimento e o rastro


def test_o_corpo_sobe_e_desce_com_as_asas(tmp_path):
    png = _folha(tmp_path, "bando", n=4, ms=100)        # o laço das asas: 0,4 s
    v = _voo(png)._replace(bate=4.0)
    ps = sv.Passagens("ceu", (60.0, 60.0), [(v, se.Folha(png))], _ceu(), 0.0, random.Random(2))
    p = ps.passar(0.0, sentido=1, y=20)
    cima, baixo = p.onde(0.0), p.onde(0.2)               # asas em cima: o corpo desce; embaixo: sobe
    assert cima[1] - baixo[1] == 8 and (cima[2], baixo[2]) == (0, 2)
    assert {p.onde(t / 100)[1] for t in range(0, 400, 40)} == {cima[1]}   # no mesmo ponto do laço, a mesma
    reto = sv.Passagens("ceu", (60.0, 60.0), [(_voo(png), se.Folha(png))], _ceu(), 0.0)
    liso = reto.passar(0.0, sentido=1, y=20)
    assert liso.onde(0.0)[1] == liso.onde(0.2)[1]


def test_o_balao_balanca_devagar_em_versoes_giradas(tmp_path):
    png = _folha(tmp_path, "balao", w=16, h=24, n=2, ms=500)
    v = _voo(png, "balao")._replace(balanco=(3.0, 6.0))
    ps = sv.Passagens("ceu", (60.0, 60.0), [(v, se.Folha(png))], _ceu(), 0.0, random.Random(4))
    p = ps.passar(0.0, sentido=1, y=20)
    assert p.angulos == [-3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0]
    assert len(p._giros) == 2                            # as giradas só quando aparecem
    formas = {p.versao(g, q).shape for g in range(7) for q in range(2)}
    assert formas == {p.quadros[0].shape}                # todas do mesmo tamanho
    assert p.w > 16 and p.h > 24                         # com folga para girar
    gs = [p.giro(t / 10) for t in range(60)]
    assert min(gs) == 0 and max(gs) == 6                 # vai de um lado ao outro em 6 s
    assert all(abs(a - b) <= 1 for a, b in zip(gs, gs[1:], strict=False))   # de grau em grau
    assert not np.array_equal(p.versao(0, 0), p.versao(6, 0)) and p.versao(3, 0) is p.quadros[0]


def _passagem_com_rastro(tmp_path, noite: float = 0.0, vida: float = 0.5):
    png = _folha(tmp_path, "grande", w=20, h=12, n=4, ms=100)
    v = _voo(png, "grande", travessia=(4.0, 4.0))._replace(rastro=("#c0e0ff", vida))
    ceu = sv.Ceu(np.full((40, 100), 255, np.uint8), (None, None, None), 0.0, 0.0,
                 lambda: (1 - noite, 0.0, noite))
    ps = sv.Passagens("ceu", (60.0, 60.0), [(v, se.Folha(png))], ceu, 0.0, random.Random(7))
    return ps, ps.passar(0.0, sentido=1, y=20)


def test_o_rastro_fica_para_tras_e_some(tmp_path):
    ps, p = _passagem_com_rastro(tmp_path)
    x, _y, _q = p.onde(2.0)
    bs = p.brilhos(2.0)
    assert 4 <= len(bs) <= 10                            # 16 por s, vivos por 0,5 s
    assert all(b[0] < x + p.w * 0.5 for b in bs)          # atrás do corpo (indo para a direita)
    assert {b[3] for b in bs} == {0, 1, 2}                # em degraus até sumir
    assert p.brilhos(2.0) == bs                           # o mesmo instante, os mesmos brilhos
    assert p.brilhos(4.2) and not p.brilhos(4.6)          # depois da travessia, os últimos somem em 0,5 s
    ps.tick(4.2, None)
    assert ps.agora is p                                  # espera o rastro sumir
    ps.tick(4.6, None)
    assert ps.agora is None


def test_o_rastro_brilha_por_conta_propria_e_mais_a_noite(tmp_path):
    ps, p = _passagem_com_rastro(tmp_path)
    tela = QImage(100, 40, QImage.Format.Format_ARGB32_Premultiplied)

    def pintar(f) -> np.ndarray:
        tela.fill(0)
        q = QPainter(tela)
        q.scale(1 / sp.BASE_K, 1 / sp.BASE_K)           # o palco pinta na base; o voo, em px QHD
        f(q)
        q.end()
        return _alfa(tela)

    tudo = pintar(lambda q: ps.paint(q, 2.0, None))
    so_ele = pintar(lambda q: ps.paint(q, 2.0, None, com_luz=False, brilho=False))
    so_brilho = pintar(lambda q: ps.paint_brilho(q, 2.0))
    assert so_brilho.any() and (tudo >= so_ele).all() and (tudo > so_ele).any()
    x, y, _q = p.onde(2.0)
    assert not so_ele[:, :x].any() and so_brilho[:, :x].any()   # o rastro, atrás; o bicho, não
    dia = p.rastro_img(p.brilhos(2.0), 0.0)[0][..., 3].astype(int).sum()
    _ps, pn = _passagem_com_rastro(tmp_path, noite=1.0)
    noite = pn.rastro_img(pn.brilhos(2.0), 1.0)[0][..., 3].astype(int).sum()
    assert noite > dia                                    # à noite, mais forte e com halo
    assert len(p._carimbos) <= 2 * 3                     # cada brilho é um carimbo pronto, feito uma vez


def test_os_carimbos_somados_sao_o_desfoque_de_tudo_junto(tmp_path):
    png = _folha(tmp_path, "grande", w=20, h=12, n=4, ms=100)
    v = _voo(png, "grande", travessia=(4.0, 4.0))._replace(rastro=("#c0e0ff", 0.5))
    bs = ((40, 20, 0, 0), (60, 24, 1, 1))

    def rastro(foco: float):
        ps = sv.Passagens("ceu", (60.0, 60.0), [(v, se.Folha(png))], _ceu(foco=foco), 0.0, random.Random(7))
        return ps.passar(0.0, sentido=1, y=20).rastro_img(bs, 0.0)

    a, x0, y0 = rastro(2.0)                               # os carimbos já desfocados, somados
    nitido, nx, ny = rastro(0.0)                          # os mesmos brilhos, sem desfoque
    junto = np.zeros(a.shape, np.uint8)
    junto[ny - y0:ny - y0 + nitido.shape[0], nx - x0:nx - x0 + nitido.shape[1]] = nitido
    r = 5                                                 # o desfoque devolve a borda que espalha (2,5 σ)
    junto = (sv.desfocar(junto, 2.0)[r:-r, r:-r].astype(np.float32) * sv.RASTRO_GANHO).clip(0, 255)
    assert np.abs(junto - a).max() <= 6                   # o mesmo que desfocar tudo junto (só o arredondar)
