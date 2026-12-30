"""M1/M2: a magia na troca de acessório (``wired.acessorio_magia`` e ``CondessaAtor.trocar_acessorio``).

Peças sintéticas (retângulos), nada de arte de jogo; a Condessa é a folha do repo.
"""
from __future__ import annotations

import json

import numpy as np
import pytest
from PySide6.QtGui import QColor, QImage, QPainter
from wired import acessorio_camada as ac
from wired import acessorio_magia as mg
from wired import condessa_ator as ca

COR = (255, 0, 255)


@pytest.fixture(autouse=True)
def _sem_env(monkeypatch):
    for v in ("MAGI_ACESSORIO", "MAGI_NO_ACESSORIOS", "MAGI_NO_MAGIA"):
        monkeypatch.delenv(v, raising=False)


def _np(im: QImage) -> np.ndarray:
    return mg._np(im)


def _peca(base, id_="teste", w=12, h=8):
    pasta = base / id_
    pasta.mkdir(parents=True, exist_ok=True)
    meta = {}
    for v in ("frente", "virada", "costas", "sentada", "deitada"):
        im = QImage(w, h, QImage.Format.Format_ARGB32)
        im.fill(QColor(*COR))
        im.save(str(pasta / f"{v}.png"))
        meta[v] = {"pivo": [w // 2, h], "z": "frente"}
    (pasta / "acessorio.json").write_text(json.dumps({"id": id_, "ponto": "cabeca", "vistas": meta}))
    return base


def _ator(base) -> ca.CondessaAtor:
    return ca.CondessaAtor(diretor=False, relogio=lambda: 0.0, desenhos=ac.Desenhos([base]))


def _pintar(at: ca.CondessaAtor, mono: float) -> np.ndarray:
    d = at.rect_dispositivo(1.0)
    img = QImage(d.width() + 80, d.height() + 80, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.translate(40 - d.x(), 40 - d.y())
    at.paint(p, mono)
    p.end()
    return _np(img)


def _magenta(a: np.ndarray) -> int:
    return int(((a[..., 0] > 200) & (a[..., 1] < 60) & (a[..., 2] > 200) & (a[..., 3] > 0)).sum())


# ---------------------------------------------------------------- a linha do tempo


def test_entrar_pontilhado_e_fases():
    m = mg.Magia(True, ("#e3350d", "#fff8e0"), 10.0)
    assert mg.ENTRAR_S == 3.0 and mg.SAIR_S == 2.0 and mg.NIVEIS == 64   # Pedro: "uns 3 segundos"
    assert m.nivel(10.0) == 0 and m.nivel(10.99) == 0
    assert 0 < m.nivel(11.6) < mg.NIVEIS
    assert m.nivel(12.25) == mg.NIVEIS and m.nivel(13.0) == mg.NIVEIS
    assert m.nivel_roupa(10.6) == 0 and 0 < m.nivel_roupa(11.1) < mg.NIVEIS
    assert m.nivel_roupa(11.7) == mg.NIVEIS
    assert m.estrela(10.3) is not None and m.estrela(10.65) is None
    assert m.estrela(10.0)[0] == 0 and m.estrela(10.6)[0] == 4      # 1 px → 9 px (braço 4)
    assert not m.estrela(10.1)[1] and m.estrela(10.5)[1]            # + e depois × (girou 45°)
    assert m.contorno(11.5) is not None and m.contorno(12.2) is None
    assert not m.acabou(12.99) and m.acabou(13.0)
    for f in (m.nivel, m.nivel_roupa):
        niveis = [f(10.0 + i * 0.01) for i in range(301)]
        assert niveis == sorted(niveis)                              # só cresce


def test_sair_e_o_contrario_e_mais_curto():
    m = mg.Magia(False, ("#e3350d", "#fff8e0"), 0.0)
    assert m.nivel(0.0) == mg.NIVEIS and m.nivel(mg.SAIR_S) == 0
    assert m.nivel_roupa(0.0) == mg.NIVEIS and m.nivel_roupa(mg.SAIR_S) == 0
    assert m.acabou(mg.SAIR_S) and not m.acabou(mg.SAIR_S - 0.01)
    niveis = [m.nivel(i * 0.01) for i in range(201)]
    assert niveis == sorted(niveis, reverse=True)
    assert not any(m.clarao(i * 0.01) or m.estouro(i * 0.01, (0, 0)) or m.piscadas(i * 0.01, [(0, 0)])
                   for i in range(201))                              # o tcham é só da entrada


def test_tcham_clarao_estouro_e_piscadas():
    m = mg.Magia(True, ("#e3350d", "#fff8e0"), 0.0, as_vezes="#ffd400")
    claro = [i for i in range(91) if m.clarao(i * mg.QUADROS_S + 1e-6)]
    assert claro == [68, 69, 70]                                     # 3 quadros a partir de 2,25 s
    assert m.estouro(2.2, (50, 20)) == [] and m.estouro(2.8, (50, 20)) == []
    perto, longe = m.estouro(2.33, (50, 20)), m.estouro(2.7, (50, 20))
    assert len(longe) == 2 * mg.N_ESTOURO and len(perto) >= mg.N_ESTOURO   # com rastro
    d = lambda ps: max(abs(x - 50) + abs(y - 20) for x, y, _ in ps)  # noqa: E731
    assert d(perto) < d(longe) <= 2 * (mg.ESTOURO_PX + 1)            # sai em raio
    assert longe[0][2].alpha() < perto[0][2].alpha()                 # perdendo o brilho
    assert QColor("#ffd400").rgb() in {c.rgb() for _, _, c in perto}
    pts = [(10, 10), (30, 40)]
    assert [(x, y) for x, y, _, _ in m.piscadas(2.5, pts)] == [(10, 10), (30, 40)]
    assert [(x, y) for x, y, _, _ in m.piscadas(2.42, pts)] == [(10, 10)]   # um depois do outro
    assert m.piscadas(2.95, pts) == []
    assert max(b for _, _, b, _ in m.piscadas(2.55, pts)) == 2


def test_faiscas_sobem_nas_cores_e_cabem_na_caixa():
    centro, raio = (60.0, 60.0), 30.0
    m = mg.Magia(True, ("#e3350d", "#fff8e0"), 0.0, as_vezes="#ffd400", semente=7)
    cores = {QColor(c).rgb() for c in ("#e3350d", "#fff8e0", "#ffd400")}
    assert {QColor(f.cor).rgb() for f in m.faiscas} == cores
    assert sum(f.cor == "#ffd400" for f in m.faiscas) == mg.N_FAISCAS // 4
    assert m.particulas(0.2, centro, raio) == [] and m.particulas(2.05, centro, raio) == []
    x0, y0, x1, y1 = m.caixa(centro, raio)
    alturas = []
    for i in range(1, 175):
        t = 0.25 + i * 0.01
        ps = m.particulas(t, centro, raio)
        assert len(ps) <= mg.N_FAISCAS
        for x, y, tam, cor in ps:
            assert x0 <= x and x + tam - 1 <= x1 and y0 <= y and y + tam - 1 <= y1
            assert cor.rgb() in cores
        if ps:
            alturas.append(np.mean([y for _, y, _, _ in ps]))
    assert alturas[-1] < alturas[0] - raio * 0.5                    # sobem
    # a mesma semente repinta igual; outra, diferente
    m2 = mg.Magia(True, ("#e3350d", "#fff8e0"), 0.0, as_vezes="#ffd400", semente=7)
    assert m2.particulas(0.4, centro, raio) == m.particulas(0.4, centro, raio)
    # ao sair, também sobem
    s = mg.Magia(False, ("#e3350d", "#fff8e0"), 0.0, semente=3)
    ys = [np.mean([y for _, y, _, _ in ps]) for t in np.arange(0.7, 1.8, 0.05)
          if (ps := s.particulas(float(t), centro, raio))]
    assert len(ys) >= 3 and ys[-1] < ys[0]


def test_cores_do_pokemon_e_do_witcher():
    assert mg.cores_de("pokemon") == (("#e3350d", "#fff8e0"), "#ffd400")
    assert mg.cores_de("witcher")[1] == "#e0402a"
    assert mg.cores_de("narrativa")[0][1] == "#ffd36b"               # humor vira dourado por ora
    assert mg.cores_de("nao-existe") == (("#ffd36b", "#fff8e0"), None)


def test_estrela_px():
    assert mg.estrela_px(0, False) == [(0, 0)]
    mais = mg.estrela_px(4, False)
    assert (4, 0) in mais and (0, -4) in mais and (4, 4) not in mais
    x = mg.estrela_px(4, True)
    assert (4, 4) in x and (-4, -4) in x and (4, 0) not in x


# ---------------------------------------------------------------- o pontilhado


def test_pontilhar_niveis_e_contorno():
    im = QImage(8, 8, QImage.Format.Format_ARGB32)
    im.fill(QColor(*COR))
    assert (_np(mg.pontilhar(im, 0))[..., 3] == 0).all()
    cheio = _np(mg.pontilhar(im, mg.NIVEIS))
    assert (cheio[..., 3] == 255).all()
    meio = _np(mg.pontilhar(im, 32))
    assert (meio[..., 3] > 0).sum() == 32                            # Bayer: metade dos 64
    assert set(np.unique(meio[..., 3])) == {0, round(255 * 0.75)}
    # a grade é a do quadro: deslocar a origem em 8 dá o mesmo desenho; em 1, outro
    assert (_np(mg.pontilhar(im, 5, origem=(8, 16)))[..., 3] == _np(mg.pontilhar(im, 5))[..., 3]).all()
    assert not (_np(mg.pontilhar(im, 5, origem=(1, 0)))[..., 3] == _np(mg.pontilhar(im, 5))[..., 3]).all()
    c = _np(mg.pontilhar(im, 0, QColor("#e3350d")))
    assert c.shape[:2] == (10, 10)
    anel = c[..., 3] > 0
    assert anel[0, 1:9].all() and anel[9, 1:9].all() and anel[1:9, 0].all() and anel[1:9, 9].all()
    assert not anel[1:9, 1:9].any() and not anel[0, 0]               # só a borda, 4 vizinhos
    assert (_np(mg.branco(im))[..., :3] == 255).all()                # o clarão


def _par(w=16, h=16):
    antes = QImage(w, h, QImage.Format.Format_ARGB32)
    antes.fill(QColor(0, 120, 0))
    depois = antes.copy()
    p = QPainter(depois)
    p.fillRect(0, 0, w // 2, h, QColor(0, 0, 200))                  # metade muda (o casaco)
    p.end()
    return antes, depois


def test_pontilhar_visual():
    antes, depois = _par()
    a, d = _np(antes), _np(depois)
    assert (_np(mg.pontilhar_visual(antes, depois, 0)) == a).all()
    assert (_np(mg.pontilhar_visual(antes, depois, mg.NIVEIS)) == d).all()
    meio = _np(mg.pontilhar_visual(antes, depois, 32))
    assert (meio[:, 8:] == a[:, 8:]).all()                           # o que não muda fica
    assert (meio[:, :8] == d[:, :8]).all(-1).sum() == 64             # metade dos 128 que mudam
    f = _np(mg.pontilhar_visual(antes, depois, 32, QColor("#ffffff")))
    assert ((f[:, :8, 0] > 100) & (f[:, :8, 2] > 200)).sum() == 8 * 2   # a frente (8 passos) brilha
    c = _np(mg.pontilhar_visual(antes, depois, 10, clarao=True))
    assert (c[:, :8, :3] == 255).all() and (c[:, 8:] == d[:, 8:]).all()
    escuro = antes.copy()
    p = QPainter(escuro)
    p.fillRect(0, 0, 4, 16, QColor(10, 20, 10))                     # o traço que o recolor tinge
    p.end()
    tingido = escuro.copy()
    p = QPainter(tingido)
    p.fillRect(0, 0, 4, 16, QColor(10, 10, 40))
    p.end()
    c = _np(mg.pontilhar_visual(escuro, tingido, 10, clarao=True))
    assert (c[:, :4] == _np(tingido)[:, :4]).all()                   # o traço não pisca branco


# ---------------------------------------------------------------- no ator


def test_ator_entrada_pontilha_e_termina(tmp_path):
    at = _ator(_peca(tmp_path))
    vazio = _magenta(_pintar(at, 0.0))
    at.trocar_acessorio("teste", None, 0.0)
    assert at.acessorio == "teste" and at.magia is not None and at.magia.entrando
    at.tick(0.3)
    assert _magenta(_pintar(at, 0.3)) == vazio                      # brilho: a peça ainda não
    at.tick(1.6)
    meio = _magenta(_pintar(at, 1.6))
    at.tick(2.28)
    assert _magenta(_pintar(at, 2.28)) == vazio                     # o clarão: a peça branca
    at.tick(3.05)
    assert at.magia is None
    cheia = _magenta(_pintar(at, 3.05))
    assert vazio < meio < cheia and cheia - vazio == 12 * 8


def test_ator_prazo_e_desenho_mudam_durante_a_magia(tmp_path):
    at = _ator(_peca(tmp_path))
    at.trocar_acessorio("teste", None, 0.0)
    _, prazo = at.tick(0.2)
    assert prazo <= 0.2 + mg.QUADROS_S + 1e-9
    mudou, _ = at.tick(0.2 + mg.QUADROS_S)
    assert mudou
    at.tick(mg.ENTRAR_S + 0.1)
    assert at.magia is None


def test_ator_saida_espera_e_troca(tmp_path):
    base = _peca(_peca(tmp_path), "outro")
    at = _ator(base)
    at.trocar_acessorio("teste", None, 0.0)
    at.tick(3.5)
    fn = lambda im: im  # noqa: E731
    at.trocar_acessorio("outro", fn, 4.0)
    assert at.acessorio == "teste" and not at.magia.entrando         # o velho se desfaz primeiro
    at.tick(4.0 + mg.SAIR_S / 2)
    assert at.acessorio == "teste"
    at.tick(4.0 + mg.SAIR_S + 0.01)
    assert at.acessorio == "outro" and at.magia.entrando and at._visual is fn
    at.tick(10.0)
    assert at.magia is None


def test_ator_sair_para_nada(tmp_path):
    at = _ator(_peca(tmp_path))
    at.trocar_acessorio("teste", None, 0.0)
    at.tick(3.5)
    at.trocar_acessorio(None, None, 4.0)
    assert at.acessorio == "teste"
    at.tick(4.0 + mg.SAIR_S + 0.01)
    assert at.acessorio is None and at.magia is None


def _verde_para_azul(im: QImage) -> QImage:
    a = mg._np(im)   # (o "recolor" do teste: troca o vermelho pelo azul)
    a[..., [0, 2]] = a[..., [2, 0]]
    return mg._qimage(a)


def _verde_para_azul_com_ponto(im):
    return _verde_para_azul(im)


_verde_para_azul_com_ponto.pontos = lambda im: [(5, 7)]


def test_ator_roupa_surge_e_se_desfaz_em_pontilhado(tmp_path):
    """R8.1: o visual (o casaco verde → azul) não muda seco: surge por pontilhado na entrada e se desfaz
    na saída, que termina nas cores dela."""
    at = _ator(_peca(tmp_path))

    def par():   # o quadro de agora (o idle anda, e o cabelo dele também) sem e com o visual
        im = at._com_cabelo(at.quadros.imagem(at.player.indice))
        bruto, azul = _np(im), _np(_verde_para_azul(im))
        return bruto, azul, (bruto != azul).any(-1)

    assert par()[2].sum() > 50
    at.trocar_acessorio("teste", _verde_para_azul, 0.0)
    for t in (0.3, 0.6):
        at.tick(t)
        assert (_np(at.imagem_atual(t)) == par()[0]).all()          # ainda as cores dela
    at.tick(1.15)
    _, azul, muda = par()
    iguais = (_np(at.imagem_atual(1.15)) == azul).all(-1) & muda
    assert 0.2 * muda.sum() < iguais.sum() < 0.8 * muda.sum()
    at.tick(3.1)
    assert at.magia is None and (_np(at.imagem_atual(3.1)) == par()[1]).all()
    at.trocar_acessorio(None, None, 4.0)
    at.tick(4.0)
    assert (_np(at.imagem_atual(4.0)) == par()[1]).all()            # a saída começa no azul
    at.tick(5.0)
    bruto, _, muda = par()
    assert 0 < ((_np(at.imagem_atual(5.0)) == bruto).all(-1) & muda).sum() < muda.sum()
    at.tick(4.0 + mg.SAIR_S + 0.01)
    assert at.magia is None and at._visual is None
    assert (_np(at.imagem_atual(6.1)) == par()[0]).all()


def test_ator_itens_do_tcham(tmp_path):
    at = _ator(_peca(tmp_path))
    at.trocar_acessorio("teste", _verde_para_azul_com_ponto, 0.0)
    itens = at._itens_novos()
    (_, x, y, _), = at.pecas_visiveis()
    assert itens == [(x + 6, y - 1), (5, 7)]                         # o alto da peça e o ponto do visual
    at.tick(2.5)
    a = _pintar(at, 2.5)
    assert (a[..., 3] > 0).any()


def test_ator_sem_magia_e_seca(tmp_path, monkeypatch):
    at = _ator(_peca(tmp_path))
    at.trocar_acessorio("teste", None, None)
    assert at.acessorio == "teste" and at.magia is None
    monkeypatch.setenv("MAGI_NO_MAGIA", "1")
    at.trocar_acessorio(None, None, 5.0)
    assert at.acessorio is None and at.magia is None


def test_ator_caixa_suja_inclui_as_faiscas(tmp_path):
    at = _ator(_peca(tmp_path))
    _pintar(at, 0.0)
    sem = at.rects()[0]
    at.trocar_acessorio("teste", None, 0.0)
    at.tick(0.3)
    _pintar(at, 0.3)
    at.tick(0.3 + mg.QUADROS_S)
    com = at.rects()[-1]
    assert com.contains(sem) and com.height() > sem.height() - 1
    pint = _pintar(at, 0.4)
    assert (pint[..., 3] > 0).any()
