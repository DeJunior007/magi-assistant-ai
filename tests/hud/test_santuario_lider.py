"""O líder da equipe Pokémon no santuário (2026-12-08): o desenho animado da PokeAPI (``pokemon_animado``) e
o elemento na vaga ``lider`` do cenário inteiro (``santuario_lider``). Sem rede: o ``get`` é falso; as imagens
são sintéticas e os números das espécies, inventados."""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from PySide6.QtCore import QRect, QSize
from PySide6.QtGui import QColor, QImage, QPainter
from wired import geometria_tema as gt
from wired import pokemon_animado as pa
from wired import pokemon_save as ps
from wired import santuario
from wired import santuario_luz as luz
from wired import santuario_pecas as pc
from wired import santuario_pontos as sp
from wired.santuario_lider import (
    BRANCO,
    E_COR,
    E_FIM,
    E_SURGE,
    ESCALA,
    PASSO_S,
    PISO_PX,
    PX_POR_M,
    SOME,
    TETO_PX,
    V_ENCOLHE,
    V_FIM,
    VERMELHO_COR,
    Lider,
    Vaga,
    escala_para,
    vaga_do_tema,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_inteiro_sintetico as sint  # noqa: E402

VAGA = Vaga((900, 820, 148, 160))
AZUL, VERDE = (40, 90, 200), (40, 170, 60)


@pytest.fixture(autouse=True)
def _limpo(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_SANTUARIO_DIR", str(tmp_path / "santuario"))
    pa.esquecer()
    yield
    pa.esquecer()
    santuario.definir_montagem(pc.PADRAO)
    santuario.definir_hora(luz.Hora())
    santuario.limpar_cache()


# ---------------------------------------------------------------- imagens sintéticas


def _gif(n: int = 4, cor=AZUL, ms: int = 100, lado: int = 32) -> bytes:
    """Um gif de ``n`` quadros: um bloco que sobe 1 px a cada quadro, com a metade esquerda mais escura."""
    quadros = []
    for i in range(n):
        im = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
        for y in range(10 - i % 2, 26 - i % 2):
            for x in range(8, 20):
                im.putpixel((x, y), (*(c // 2 for c in cor), 255) if x < 14 else (*cor, 255))
        quadros.append(im)
    buf = io.BytesIO()
    quadros[0].save(buf, "GIF", save_all=True, append_images=quadros[1:], duration=ms, loop=0, disposal=2)
    return buf.getvalue()


def _png(lado: int = 18, cor=(200, 40, 40)) -> bytes:
    im = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    for y in range(3, lado - 3):
        for x in range(3, lado - 3):
            im.putpixel((x, y), (*cor, 255))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def poke(numero=7, brilhante=False, ovo=False, forma=0):
    return ps.Pokemon(numero, forma, 30, "Teste", True, 4, brilhante, ovo, 20, 20)


def equipe(*vagas):
    return ps.Equipe("scarlet", tuple(vagas) + (None,) * (6 - len(vagas)))


def _guardar(pasta: Path, n: int, cor=AZUL, frames: int = 4, ms: int = 100) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / f"{n}.gif").write_bytes(_gif(frames, cor, ms))
    (pasta / "bolas").mkdir(exist_ok=True)
    (pasta / "bolas" / "poke.png").write_bytes(_png())


def _rodar(e: Lider, t0: float, t1: float, passo: float = PASSO_S / 2) -> float:
    t = t0
    while t < t1:
        e.tick(t, None)
        t += passo
    return t


def _pintar(e: Lider, mono: float, brilho: bool = True, so_brilho: bool = False) -> np.ndarray:
    """O elemento numa tela QHD transparente (o painter na base 1920, como no palco)."""
    img = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.scale(1 / sp.BASE_K, 1 / sp.BASE_K)
    if so_brilho:
        e.paint_brilho(p, mono)
    else:
        e.paint(p, mono, None, brilho=brilho)
    p.end()
    img = img.convertToFormat(QImage.Format.Format_ARGB32)
    a = np.frombuffer(img.constBits(), np.uint8).reshape(1440, img.bytesPerLine() // 4, 4)[:, :2560]
    return a[..., [2, 1, 0, 3]].copy()  # RGBA


def _cores(a: np.ndarray) -> set[tuple[int, int, int]]:
    px = a[a[..., 3] == 255][:, :3]
    return {tuple(int(c) for c in v) for v in np.unique(px, axis=0)} if len(px) else set()


# ---------------------------------------------------------------- pokemon_animado: baixar


def test_a_ordem_das_fontes_brilhante_primeiro():
    u = [x for x, _ in pa.urls(7, True)]
    assert u[0].endswith("black-white/animated/shiny/7.gif") and "showdown/shiny/7.gif" in u[1]
    assert u[2].endswith("/shiny/7.png") and u[3].endswith("black-white/animated/7.gif")
    assert [x for x, _ in pa.urls(7, False)] == u[3:]


def test_baixa_o_pixel_animado_e_guarda(tmp_path):
    pedidos = []

    def get(url):
        pedidos.append(url)
        return _gif()

    arq = pa.baixar(7, 0, False, tmp_path, get)
    assert arq.name == "7.gif" and pedidos == [pa.RAW + "versions/generation-v/black-white/animated/7.gif"]
    assert pa.baixar(7, 0, False, tmp_path, get) == arq and len(pedidos) == 1  # uma vez só


def test_sem_o_pixel_vem_o_3d_e_sem_animacao_o_parado(tmp_path):
    def get_3d(url):
        if "black-white" in url:
            raise pa.NaoHa(url)
        return _gif()

    assert pa.baixar(900, 0, False, tmp_path, get_3d).name == "900.gif"

    def get_parado(url):
        if url.endswith(".gif"):
            raise pa.NaoHa(url)
        return _png(40)

    assert pa.baixar(901, 0, False, tmp_path, get_parado).name == "901.png"


def test_arquivo_estranho_passa_para_a_proxima_fonte(tmp_path):
    def get(url):
        return b"<html>404</html>" if "black-white" in url else _gif()

    assert pa.baixar(8, 0, False, tmp_path, get).name == "8.gif"


def test_brilhante_e_forma_pelo_id_da_api(tmp_path):
    pedidos = []

    def get(url):
        pedidos.append(url)
        if url.startswith(pa.pokemon_icones.API):
            return json.dumps({"varieties": [{"pokemon": {"url": "https://x/pokemon/9/"}},
                                             {"pokemon": {"url": "https://x/pokemon/10123/"}}]}).encode()
        return _gif()

    assert pa.baixar(9, 1, True, tmp_path, get).name == "9-1-brilhante.gif"
    assert pedidos[-1].endswith("animated/shiny/10123.gif")


def test_so_o_numero_vai_para_a_rede(tmp_path):
    pedidos = []
    pa.pedir(7, 0, False, "poke", tmp_path,
             lambda u: pedidos.append(u) or (_png() if "items" in u else _gif()), sincrono=True)
    assert pedidos and all("Teste" not in u for u in pedidos)
    hosts = ("https://raw.githubusercontent.com/PokeAPI/", "https://pokeapi.co/")
    assert all(u.startswith(hosts) for u in pedidos)


def test_pedir_uma_vez_falha_espera_e_nao_ha_para(tmp_path):
    n = []
    pa.pedir(7, 0, False, "poke", tmp_path, lambda u: n.append(u) or (_png() if "items" in u else _gif()),
             sincrono=True)
    pa.pedir(7, 0, False, "poke", tmp_path, lambda u: n.append(u) or _gif(), sincrono=True)
    assert pa.chegou(7, 0, False) and len([u for u in n if "sprites/pokemon/" in u]) == 1
    assert (tmp_path / "bolas" / "poke.png").exists()

    def sem_rede(u):
        raise OSError("sem rede")

    pa.pedir(8, 0, False, "poke", tmp_path, sem_rede, sincrono=True)
    chamou = []
    pa.pedir(8, 0, False, "poke", tmp_path, lambda u: chamou.append(u) or _gif(), sincrono=True)
    assert not pa.chegou(8, 0, False) and chamou == []  # dentro da espera

    def nao_ha(u):
        raise pa.NaoHa(u)

    pa.pedir(9, 0, False, "poke", tmp_path, nao_ha, sincrono=True)
    pa.pedir(9, 0, False, "poke", tmp_path, lambda u: chamou.append(u) or _gif(), sincrono=True)
    assert chamou == []


def test_desligado_nos_testes_sem_get(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_NO_ICONES", "1")
    pa.pedir(7, 0, False, "poke", tmp_path)   # o get de verdade: não faz nada
    assert not pa.chegou(7, 0, False) and not list(tmp_path.iterdir())


def test_a_bola_dele_ou_a_comum(tmp_path):
    def get(url):
        if "great-ball" in url:
            raise pa.NaoHa(url)
        return _png()

    assert pa.baixar_bola("great", tmp_path, get).name == "poke.png"
    assert pa.achar_bola("great", tmp_path).name == "poke.png"
    assert pa.baixar_bola("ultra", tmp_path, lambda u: _png()).name == "ultra.png"


# ---------------------------------------------------------------- pokemon_animado: quadros


def test_os_quadros_recortados_juntos_no_ritmo_do_gif(tmp_path):
    (tmp_path / "7.gif").write_bytes(_gif(4, ms=80))
    q = pa.carregar(tmp_path / "7.gif")
    assert len(q.imagens) == 4 and q.tamanho == (12, 17)  # a caixa de todos (o bloco sobe 1 px)
    assert q.duracoes == (0.08,) * 4 and abs(q.total - 0.32) < 1e-9
    assert [q.indice(t) for t in (0.0, 0.079, 0.081, 0.33)] == [0, 0, 1, 0]
    assert abs(q.ate_o_proximo(0.05) - 0.03) < 1e-9


def test_o_teto_de_memoria_pula_quadros(tmp_path, monkeypatch):
    (tmp_path / "7.gif").write_bytes(_gif(8))
    monkeypatch.setattr(pa, "LIMITE_BYTES", 12 * 17 * 4 * 4)
    q = pa.carregar(tmp_path / "7.gif")
    assert len(q.imagens) == 4 and q.bytes <= pa.LIMITE_BYTES and abs(q.total - 0.8) < 1e-9


def test_parado_e_um_quadro_so(tmp_path):
    (tmp_path / "7.png").write_bytes(_png(40))
    q = pa.carregar(tmp_path / "7.png")
    assert not q.animado and q.indice(5.0) == 0 and q.ate_o_proximo(0) == float("inf")


# ---------------------------------------------------------------- a vaga no tema


def _geo(vaga: dict):
    oc = {"lareira": [1640, 1760, ["baixo"]], "lider": [900, 1048, ["baixo"]]}
    bruto = dict(sint.GEOMETRIA, ocupados=oc)
    return gt.ler(bruto, sint.NOME, vagas=[vaga])


def test_escala_e_virar_da_vaga():
    geo, erros = _geo({"nome": "lider", "caixa": [900, 820, 148, 160], "escala": 3, "virar": False})
    assert not erros and dict(geo.vagas_opcoes["lider"]) == {"escala": 3, "virar": False}
    m = type("M", (), {"inteiro": True, "geometria": geo})()
    assert vaga_do_tema(m) == Vaga((900, 820, 148, 160), 3, False, "baixo")
    geo, _ = _geo({"nome": "lider", "caixa": [900, 820, 148, 160]})
    padrao = vaga_do_tema(type("M", (), {"inteiro": True, "geometria": geo})())
    assert padrao == Vaga((900, 820, 148, 160), None, True, "baixo")  # a escala pela altura
    assert vaga_do_tema(type("M", (), {"inteiro": False, "geometria": geo})()) is None
    for ruim in ({"escala": 0}, {"escala": 1.5}, {"escala": True}, {"virar": "sim"}):
        _g, erros = _geo({"nome": "lider", "caixa": [900, 820, 148, 160], **ruim})
        assert erros


def test_ela_e_os_pets_nao_param_em_cima_dele():
    geo, erros = _geo({"nome": "lider", "caixa": [900, 820, 148, 160]})
    assert not erros
    lo, hi = sp.base(900), sp.base(1048)
    assert ("lider", lo, hi) in geo.faixas_ocupadas("baixo")
    for pet in ("gata", "pikachu"):
        x = geo.vaga_livre(pet, (lo + hi) / 2, "baixo")
        b0, b1 = geo.faixa(pet, x)
        assert b1 <= lo + 1e-6 or b0 >= hi - 1e-6
    assert all(not lo < x < hi for x, piso in geo.pontos.values() if piso == "baixo")


# ---------------------------------------------------------------- o elemento


def _pronto(tmp_path, n=7, cor=AZUL, **kw) -> Lider:
    _guardar(tmp_path, n, cor, **kw)
    e = Lider(pasta=tmp_path)
    e.definir(poke(n), VAGA)
    return e


def test_entra_saindo_da_bola_com_clarao_pulinho_e_tcham(tmp_path):
    e = _pronto(tmp_path)
    m, prazo = e.tick(10.0, None)
    assert e.estado == "entra" and m and prazo <= 10.0 + PASSO_S + 1e-9
    a = _pintar(e, 10.0)
    assert (200, 40, 40) in _cores(a) and AZUL not in _cores(a)  # só a bola, lá no alto
    ys = np.nonzero(a[..., 3])[0]
    assert ys.max() < VAGA.chao - 40  # caindo
    vistos = {"clarao": False, "branco": False, "pulo": False}
    t = 10.0
    while e.estado == "entra":
        e.tick(t, None)
        if e.estado != "entra":
            break
        k = e._passo(t)
        c = e._cena(t)
        vistos["clarao"] |= "clarao" in c
        vistos["branco"] |= c.get("silhueta", ("", 0, 0))[0] == BRANCO
        vistos["pulo"] |= c.get("desenho", (0, 0))[1] < 0
        if k == E_SURGE:
            assert (255, 255, 255) in _cores(_pintar(e, t, so_brilho=True))
        t += PASSO_S
    assert all(vistos.values()) and e.estado == "fica" and t >= 10.0 + E_FIM * PASSO_S - 1e-6
    a = _pintar(e, t)
    assert AZUL in _cores(a) and (200, 40, 40) not in _cores(a)  # a bola já foi


def test_fica_em_laco_no_ritmo_do_gif_2x_sem_filtro_e_virado(tmp_path):
    e = _pronto(tmp_path, ms=120)
    t = _rodar(e, 0.0, E_FIM * PASSO_S + 0.2)
    assert e.estado == "fica"
    a = _pintar(e, t)
    ys, xs = np.nonzero(a[..., 3])
    assert (xs.max() - xs.min() + 1, ys.max() - ys.min() + 1) == (24, 32)  # um quadro 12 × 16, em 2×
    # o pé da caixa de todos no chão (o quadro que sobe fica 2 px acima)
    assert ys.max() + 1 in (VAGA.chao, VAGA.chao - 2)
    assert abs((xs.min() + xs.max() + 1) / 2 - VAGA.centro) <= 2
    bloco = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    assert (bloco[::2, ::2] == bloco[1::2, 1::2]).all()  # cada pixel do gif é um quadrado 2 × 2
    esq, dir_ = tuple(bloco[16, 1, :3]), tuple(bloco[16, -2, :3])
    assert dir_ == tuple(c // 2 for c in AZUL) and esq == AZUL  # virado: o lado escuro foi para a direita
    vistos = set()
    passos = []
    for _ in range(12):
        _mudou, prazo = e.tick(t, None)
        vistos.add(e._quadros.indice(t - e._laco0))
        passos.append(prazo - t)
        t = prazo
    assert vistos == {0, 1, 2, 3} and max(passos) <= 0.12 + 1e-6


def test_na_troca_o_antigo_volta_vermelho_e_o_novo_sai(tmp_path):
    e = _pronto(tmp_path)
    _guardar(tmp_path, 8, VERDE)
    t = _rodar(e, 0.0, E_FIM * PASSO_S + 0.1)
    e.definir(poke(8), VAGA)
    e.tick(t, None)
    assert e.estado == "volta"
    vermelho = False
    t0 = t
    while e.estado == "volta":
        if e._passo(t) == V_ENCOLHE - 1:
            cores = _cores(_pintar(e, t, so_brilho=True))
            vermelho |= QColor(VERMELHO_COR).getRgb()[:3] in cores
        t += PASSO_S / 2
        e.tick(t, None)
    assert vermelho and t - t0 >= V_FIM * PASSO_S - 1e-6
    assert e.estado == "entra" and e.atual.nacional == 8  # o novo já sai da bola
    t = _rodar(e, t, t + E_FIM * PASSO_S + 0.1)
    assert e.estado == "fica" and VERDE in _cores(_pintar(e, t))


def test_o_jogo_fechou_volta_para_a_bola_e_o_cenario_saiu_some(tmp_path):
    e = _pronto(tmp_path)
    t = _rodar(e, 0.0, E_FIM * PASSO_S + 0.1)
    e.definir(None, VAGA)
    t = _rodar(e, t, t + V_FIM * PASSO_S + 0.1)
    assert e.estado == "nada" and not _cores(_pintar(e, t))
    e.definir(poke(7), VAGA)
    t = _rodar(e, t, t + E_FIM * PASSO_S + 0.1)
    assert e.estado == "fica"
    e.definir(poke(7), None)
    e.tick(t, None)
    assert e.estado == "some"
    cheio = (_pintar(e, t)[..., 3] > 0).sum()
    meio = (_pintar(e, t + SOME * PASSO_S / 2)[..., 3] > 0).sum()
    assert 0 < meio < cheio  # o pontilhado
    t = _rodar(e, t, t + SOME * PASSO_S + 0.1)
    assert e.estado == "nada"
    e.tick(t, None)
    assert e.rects() == []


def test_sem_desenho_pede_espera_e_entra_quando_chega(tmp_path):
    pedidos = []

    def get(url):
        pedidos.append(url)
        return _png() if "items" in url else _gif()

    pa.esquecer()
    e = Lider(pasta=tmp_path, get=get)
    e.definir(poke(7), VAGA)
    monkey = []
    orig = pa.pedir

    def pedir_ja(*a, **kw):
        monkey.append(1)
        orig(*a, **kw, sincrono=True)

    pa.pedir = pedir_ja
    try:
        e.tick(0.0, None)
    finally:
        pa.pedir = orig
    assert monkey and pedidos and e.estado == "espera"
    e.tick(0.5, None)
    assert e.estado == "espera"  # só olha de novo depois de OLHAR_S
    e.tick(1.1, None)
    assert e.estado == "entra"


def test_ovo_e_vaga_vazia_nao_mostram_nada(tmp_path):
    _guardar(tmp_path, 7)
    e = Lider(pasta=tmp_path)
    e.definir(poke(7, ovo=True), VAGA)
    e.tick(0.0, None)
    assert e.estado == "nada" and e.rects() == []
    e.definir(poke(7), None)
    e.tick(0.1, None)
    assert e.estado == "nada"


def test_rects_cobrem_a_queda_da_bola_e_o_desenho(tmp_path):
    e = _pronto(tmp_path)
    e.tick(0.0, None)
    (r,) = e.rects()
    q = QRect(round(r.x() / sp.BASE_K), round(r.y() / sp.BASE_K), round(r.width() / sp.BASE_K),
              round(r.height() / sp.BASE_K))
    for t in (0.0, 0.2, 1.0, 1.5, 2.0):
        a = _pintar(e, t)
        ys, xs = np.nonzero(a[..., 3])
        if len(ys):
            assert q.contains(QRect(int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1),
                                    int(ys.max() - ys.min() + 1)))


def test_repr_nao_diz_quem_e(tmp_path):
    e = _pronto(tmp_path)
    e.tick(0.0, None)
    assert "7" not in repr(e) and "Teste" not in repr(e)


# ---------------------------------------------------------------- na tela


def _tema_com_vaga(raiz: Path) -> pc.Montagem:
    import tomllib

    pasta = sint.instalar_a_mao(raiz)
    toml = (pasta / "tema.toml").read_text(encoding="utf-8")
    toml = toml.replace("[geometria.ocupados]\n", '[geometria.ocupados]\nlider = [900, 1048, ["baixo"]]\n')
    toml += '\n[[vaga]]\nnome = "lider"\ncaixa = [900, 830, 148, 160]\n'
    (pasta / "tema.toml").write_text(toml, encoding="utf-8")
    bruto = tomllib.loads(toml)
    conf = json.loads((pasta / "conferencia.json").read_text(encoding="utf-8"))
    conf["cenario"]["geometria"] = gt.hash_normalizado(bruto["geometria"], bruto["vaga"])
    (pasta / "conferencia.json").write_text(json.dumps(conf), encoding="utf-8")
    m = pc.resolver(pc.ConfigPecas(sint.NOME), [raiz])
    assert m.inteiro and m.geometria is not None and "lider" in m.geometria.vagas
    return m


def test_a_tela_poe_o_lider_so_no_cenario_com_a_vaga(tmp_path):
    from wired import tela_santuario as ts

    m = _tema_com_vaga(tmp_path / "temas")
    t = ts.TelaSantuario()
    t.definir_equipe(equipe(poke(7)))
    assert t.lider is None  # o quarto padrão não tem a vaga
    t.definir_montagem(m)
    assert t.lider is not None and t.palco.elementos[-1] is t.lider
    assert t.lider.alvo.nacional == 7 and t.lider.vaga_alvo == Vaga((900, 830, 148, 160))
    t.definir_equipe(equipe(poke(9, ovo=True), poke(7)))
    assert t.lider.alvo is None  # o 1º é um ovo
    t.definir_equipe(None)
    assert t.lider.alvo is None and t.lider.vaga_alvo is not None  # o jogo fechou: volta para a bola
    t.definir_equipe(equipe(poke(7)))
    t.definir_montagem(pc.PADRAO)
    assert t.lider.vaga_alvo is None  # o cenário saiu: some


def test_na_tela_ele_recebe_a_luz_e_o_clarao_vem_por_cima(tmp_path, monkeypatch):
    """A luz por software: o desenho entra na camada iluminada, com ela e os pets (à noite mais escuro que de
    dia), e o clarão vem por cima dela (``paint_brilho``)."""
    from wired import santuario_textos as st
    from wired import tela_santuario as ts

    m = _tema_com_vaga(tmp_path / "temas")
    pasta = tmp_path / "santuario" / "jogos" / "pokemon" / "lider"
    _guardar(pasta, 7, (240, 240, 240))
    t = ts.TelaSantuario()
    t.definir_montagem(m)
    t.definir_equipe(equipe(poke(7)))
    # a camada iluminada da CPU (um tema com a cor das lâmpadas): o mesmo caminho dela e dos pets
    import dataclasses

    monkeypatch.setattr(santuario, "montagem", lambda: dataclasses.replace(m, luz="#ffcc88"))
    e = t.lider
    chamadas = []
    orig = e.paint_brilho
    monkeypatch.setattr(e, "paint_brilho", lambda p, mono: chamadas.append(mono) or orig(p, mono))
    d = st.dados_exemplo()
    agora = d.pop("agora")
    s = st.snapshot(d)
    vaga = QRect(900, 830 - 40, 148, 200)

    def quadro(mono, quando):
        t._static = None  # a primeira pintura já na hora certa (``set_time``)
        img = QImage(2560, 1440, QImage.Format.Format_RGB32)
        p = QPainter(img)
        t.paint(p, QSize(2560, 1440), s, quando, mono=mono, region=vaga)
        p.end()
        return img

    _rodar(e, 0.0, (E_SURGE + 1) * PASSO_S)
    quadro((E_SURGE + 1) * PASSO_S, agora)
    assert chamadas  # o clarão e a silhueta branca, por cima da luz
    fim = _rodar(e, (E_SURGE + 1) * PASSO_S, E_FIM * PASSO_S + 0.2)
    assert e.estado == "fica"
    r = e._rect_desenho()
    from datetime import datetime

    dia = quadro(fim, datetime(2026, 12, 8, 12, 30))
    noite = quadro(fim, datetime(2026, 12, 8, 22, 30))
    x, y = r.center().x() - 4, r.center().y()
    cd, cn = QColor(dia.pixel(x, y)), QColor(noite.pixel(x, y))
    assert cd.lightness() > cn.lightness(), (cd.name(), cn.name())


# ------------------------------------------------------------ o tamanho pela altura de verdade (2026-12-08)


def _json_pokemon(dm: int) -> bytes:
    return json.dumps({"height": dm, "moves": []}).encode()


def test_a_altura_vem_da_api_uma_vez_e_fica_guardada(tmp_path):
    pedidos = []

    def get(url):
        pedidos.append(url)
        return _json_pokemon(15) if url.startswith(pa.API_POKEMON) else _gif()

    assert pa.baixar_altura(7, 0, tmp_path, get) == 1.5
    assert pa.baixar_altura(7, 0, tmp_path, get) == 1.5 and len(pedidos) == 1
    assert pedidos == [pa.API_POKEMON + "7/"] and pa.altura(7, 0, tmp_path) == 1.5
    assert pa.altura(8, 0, tmp_path) is None
    for ruim in (b"{}", json.dumps({"height": 0}).encode(), json.dumps({"height": "x"}).encode()):
        with pytest.raises((KeyError, ValueError)):
            pa.baixar_altura(9, 0, tmp_path, lambda u, r=ruim: r)


def test_pedir_traz_a_altura_junto_e_sem_ela_segue(tmp_path):
    def get(url):
        if url.startswith(pa.API_POKEMON):
            return _json_pokemon(4)
        return _png() if "items" in url else _gif()

    pa.pedir(7, 0, False, "poke", tmp_path, get, sincrono=True)
    assert pa.chegou(7, 0, False) and pa.altura(7, 0, tmp_path) == 0.4

    def sem_altura(url):
        if url.startswith(pa.API_POKEMON):
            raise pa.NaoHa(url)
        return _png() if "items" in url else _gif()

    pa.pedir(8, 0, False, "poke", tmp_path, sem_altura, sincrono=True)
    assert pa.chegou(8, 0, False) and pa.altura(8, 0, tmp_path) is None


def test_a_regua_da_condessa_escolhe_a_escala_inteira_mais_perto():
    assert abs(PX_POR_M * 1.6 - 254) < 1                  # ela: 1,60 m
    assert escala_para(None, 60) == ESCALA                 # sem a altura: a de sempre
    assert escala_para(0.4, 40) == 2                        # 0,4 m → 64 px: 40 × 2 = 80 é o mais perto
    assert escala_para(0.2, 40) == 1                        # minúsculo: o piso (32 px) → 1×
    assert escala_para(1.5, 63) == 3                        # 1,5 m → 240 px: 63 × 3 = 189
    assert escala_para(20.0, 60) == 3 and escala_para(20.0, 96) == 3   # enorme: o teto (330)
    assert escala_para(20.0, 120) == 2                      # 3× passaria do teto
    assert escala_para(0.1, 200) == 1                       # nunca menos que 1×
    assert PISO_PX < TETO_PX


def _com_altura(tmp_path, n, dm):
    (tmp_path / pa.ALTURAS).write_text(json.dumps({**(json.loads((tmp_path / pa.ALTURAS).read_text())
                                                      if (tmp_path / pa.ALTURAS).exists() else {}),
                                                   str(n): dm}))


def _fica(e, t0=0.0):
    t = _rodar(e, t0, t0 + E_FIM * PASSO_S + 0.2)
    assert e.estado == "fica"
    return t


def test_pequeno_e_pequeno_grande_e_grande(tmp_path):
    _guardar(tmp_path, 7)   # o bloco tem 12 × 17 em 1×
    _guardar(tmp_path, 8, VERDE)
    _com_altura(tmp_path, 7, 1)     # 0,1 m: o piso (32 px)
    _com_altura(tmp_path, 8, 30)    # 3 m
    alturas = {}
    for n in (7, 8):
        e = Lider(pasta=tmp_path)
        e.definir(poke(n), VAGA)
        t = _fica(e)
        a = _pintar(e, t)
        ys, xs = np.nonzero(a[..., 3])
        alturas[n] = (ys.max() - ys.min() + 1, e._k)
        assert ys.max() + 1 in (VAGA.chao, VAGA.chao - e._k)  # os pés no chão em qualquer tamanho
    assert alturas[7] == (32, 2) and alturas[8] == (48, 3)  # o bloco tem 16 px num quadro


def test_a_vaga_com_escala_fixa_manda(tmp_path):
    _guardar(tmp_path, 7)
    _com_altura(tmp_path, 7, 30)
    e = Lider(pasta=tmp_path)
    e.definir(poke(7), Vaga(VAGA.caixa, 1))
    _fica(e)
    assert e._k == 1


def test_largo_demais_encosta_na_esquerda_da_vaga_e_cresce_para_a_direita(tmp_path):
    pasta = tmp_path
    pasta.mkdir(exist_ok=True)
    (pasta / "7.gif").write_bytes(_gif_largo())
    (pasta / "bolas").mkdir(exist_ok=True)
    (pasta / "bolas" / "poke.png").write_bytes(_png())
    _com_altura(pasta, 7, 40)
    e = Lider(pasta=pasta)
    e.definir(poke(7), VAGA)
    t = _fica(e)
    r = e._rect_desenho()
    assert r.width() > VAGA.caixa[2] and r.x() == VAGA.caixa[0] and r.bottom() + 1 == VAGA.chao
    a = _pintar(e, t)
    xs = np.nonzero(a[..., 3])[1]
    assert xs.min() >= VAGA.caixa[0]


def _gif_largo() -> bytes:
    im = Image.new("RGBA", (90, 40), (0, 0, 0, 0))
    for y in range(5, 40):
        for x in range(0, 90):
            im.putpixel((x, y), (*AZUL, 255))
    buf = io.BytesIO()
    im.save(buf, "GIF")
    return buf.getvalue()


def test_a_bola_o_pulo_e_o_clarao_crescem_junto(tmp_path):
    medidas = {}
    for n, dm in ((7, 1), (8, 30)):
        _guardar(tmp_path, n)
        _com_altura(tmp_path, n, dm)
        e = Lider(pasta=tmp_path)
        e.definir(poke(n), VAGA)
        e.tick(0.0, None)
        bola = e._rect_bola()
        raio = max(e._cena(t)["clarao"][0] for t in np.arange(0, E_FIM * PASSO_S, PASSO_S)
                   if "clarao" in e._cena(t))
        pulo = min(e._cena(t).get("desenho", (1, 0))[1] for t in np.arange(0, E_FIM * PASSO_S, PASSO_S))
        medidas[e._k] = (bola.width(), raio, pulo)
    assert sorted(medidas) == [2, 3]
    (b2, r2, p2), (b3, r3, p3) = medidas[2], medidas[3]
    assert 2 * b3 == 3 * b2 and r3 > r2 and p3 < p2 < 0


def test_a_sombra_da_gpu_le_o_mesmo_protocolo_dos_pets(tmp_path):
    from wired import santuario_gpu_luz as gl

    e = _pronto(tmp_path)
    e.tick(0.0, None)
    assert not e.visivel  # só a bola: sem sombra
    t = 0.0
    while e._passo(t) < E_COR:
        t += PASSO_S
    e.tick(t, None)
    assert e.visivel and e.piso == "baixo"
    s, o = 1 / sp.BASE_K, (-100.0, -50.0)
    d = e.disp(s, o)
    r = e._rect_desenho()
    assert (d.x(), d.y(), d.width(), d.height()) == (r.x() - 100, r.y() - 50, r.width(), r.height())
    i = e.player.indice
    so = gl.solas(gl._alfa(e.quadros.imagem(i)))
    assert so is not None and d.width() // e.folha.quadros[i].w == e._k
    assert d.y() + so.baixa * e._k in (VAGA.chao - 50, VAGA.chao - 50 - e._k)  # a sola no chão
    t = _rodar(e, t, t + E_FIM * PASSO_S)
    e.definir(None, VAGA)
    e.tick(t, None)
    t2 = t
    while e._passo(t2) < V_ENCOLHE:
        t2 += PASSO_S
    e.tick(t2, None)
    assert not e.visivel  # encolhendo para a bola: a sombra já foi


def test_na_gpu_ele_entra_nos_atores_da_sombra(tmp_path):
    """``LuzGpu.atores`` com um palco de mentira: ele vira um ator de sombra no chão do piso da vaga."""
    from types import SimpleNamespace

    from wired import santuario_gpu_luz as gl

    e = _pronto(tmp_path)
    _fica(e)
    geo = SimpleNamespace(pisos={"baixo": sp.base(VAGA.chao)})
    luz = gl.LuzGpu.__new__(gl.LuzGpu)
    luz._solas = {}
    luz._cenario = object()
    luz.cfg = SimpleNamespace(profundidade=False)
    luz.tela = SimpleNamespace(palco=SimpleNamespace(ator=None, elementos=[e]))
    import dataclasses

    m = dataclasses.replace(santuario.montagem(), geometria=geo, luzes=())
    orig = santuario.montagem
    santuario.montagem = lambda: m
    try:
        out = luz.atores({"lanternas": [1.0], "sol_em": (1000.0, 200.0)})
    finally:
        santuario.montagem = orig
    assert len(out) == 1
