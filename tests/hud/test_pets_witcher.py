"""W4: o corvo e o lobo do Witcher (``wired/pets_witcher.py``), folhas sintéticas: chegam andando com o
medalhão, o lobo depois do corvo (D9), só no andar de baixo (D7), a gata desconfia só do lobo (D6), e vão
embora andando quando o medalhão sai."""
import json
import random

import numpy as np
import pytest
from PIL import Image
from wired import condessa_pontos as cp
from wired import geometria as gm
from wired import pets_witcher as pw

TAGS = {
    "lb": {"lb-em-pe": 1, "lb-sentado": 1, "lb-deitado": 1, "lb-dormindo": 4, "lb-andar": 4, "lb-uivar": 3},
    "cv": {"cv-em-pe": 1, "cv-andar": 4, "cv-piscar": 2},
}


def _folha(tmp_path, pre):
    frames, tags, i = [], [], 0
    W = 12
    for nome, n in TAGS[pre].items():
        tags.append({"name": nome, "from": i, "to": i + n - 1})
        for _ in range(n):
            frames.append({"frame": {"x": i * W, "y": 0, "w": W, "h": 10}, "duration": 100, "ref": [4, 10]})
            i += 1
    a = np.zeros((10, i * W, 4), np.uint8)
    for k in range(i):
        a[2:10, k * W + 1:k * W + 9] = (200, 180 + k % 50, 20, 255)
    Image.fromarray(a).save(tmp_path / f"{pre}.png")
    j = tmp_path / f"{pre}.json"
    j.write_text(json.dumps({"frames": frames, "meta": {"image": f"{pre}.png", "frameTags": tags}}))
    return j


@pytest.fixture
def folhas(tmp_path):
    return _folha(tmp_path, "lb"), _folha(tmp_path, "cv")


class Ator:
    def __init__(self, geo):
        x, piso = geo.pontos[geo.casa]
        self.posicao = (x, piso)
        self.lugar = geo.casa
        self.escala_atual = (1.0, (0.0, 0.0))
        self.emulacao = None
        self.diretor = None
        self.acessorio = None
        self.vibrou: list[float] = []

    def vibrar(self, mono):
        self.vibrou.append(mono)

    def escala_inteira(self, s):
        return 2

    def rect_dispositivo(self, s, o):
        from PySide6.QtCore import QRect
        return QRect(0, 0, 1, 1)


class Gata:
    def __init__(self):
        self.n = 0

    def desconfiar(self):
        self.n += 1


def rodar(pets, t0, t1, dt=0.05):
    t = t0
    while t < t1:
        for p in pets:
            p.tick(t, None)
        t += dt
    return t


def _pets(folhas, geo, monkeypatch, atraso="30"):
    monkeypatch.setenv("MAGI_LOBO_ATRASO_S", atraso)
    ator, gata = Ator(geo), Gata()
    lobo = pw.Lobo(ator, gata, json_path=folhas[0], rng=random.Random(1), geo=geo)
    corvo = pw.Corvo(ator, gata, json_path=folhas[1], rng=random.Random(2), geo=geo)
    lobo.vizinho, corvo.vizinho = corvo, lobo
    return ator, gata, lobo, corvo


@pytest.mark.parametrize("geo", [gm.SANTUARIO, cp.GEO], ids=["santuario", "palco"])
def test_chegam_com_o_medalhao_o_lobo_depois_e_vao_embora(folhas, geo, monkeypatch):
    ator, gata, lobo, corvo = _pets(folhas, geo, monkeypatch)
    rodar([lobo, corvo], 0.0, 2.0)
    assert not lobo.visivel and not corvo.visivel
    ator.acessorio = "witcher"
    rodar([lobo, corvo], 2.0, 2.2)
    assert corvo.visivel and corvo.pose.startswith("andar") and not lobo.visivel   # o corvo chega andando
    t = rodar([lobo, corvo], 2.2, 31.0)
    assert not lobo.visivel                                                      # o lobo espera (D9)
    t = rodar([lobo, corvo], t, 33.0)
    assert lobo.visivel and lobo.pose.startswith("andar")
    assert len(ator.vibrou) == 1 and 31.0 <= ator.vibrou[0] <= 33.0      # o medalhão sente o lobo
    t = rodar([lobo, corvo], t, 80.0)
    for pet in (lobo, corvo):
        alvo = geo.pontos_do_pet(pet.NOME)[geo.casa]
        assert pet.piso == alvo[1] and not pet.andando
        assert pet.x == pytest.approx(alvo[0], abs=60)
    assert gata.n == 1                                                           # só o lobo (D6)
    ator.acessorio = None
    rodar([lobo, corvo], t, t + 60.0)
    assert not lobo.visivel and not corvo.visivel
    assert lobo.x == pytest.approx(lobo.borda.x) and corvo.x == pytest.approx(corvo.borda.x)


def test_lobo_so_no_andar_de_baixo(folhas, monkeypatch):
    geo = gm.SANTUARIO
    ator, _, lobo, corvo = _pets(folhas, geo, monkeypatch, atraso="0")
    ator.acessorio = "witcher"
    t = rodar([lobo, corvo], 0.0, 40.0)
    ator.posicao, ator.lugar = geo.pontos["varanda"], "varanda"
    rodar([lobo, corvo], t, t + 80.0)
    assert lobo.piso == "baixo" and not lobo.andando                             # D7: espera embaixo
    assert corvo.piso == "cima"                                                  # o corvo sobe com ela
    assert lobo.borda.pisos == ("baixo",)


def test_sem_o_acessorio_ou_desligado_nada(folhas, monkeypatch, tmp_path):
    monkeypatch.setattr(pw, "PETS_DIR", tmp_path / "nada")
    assert pw.criar(Ator(cp.GEO), None, cp.GEO) == []
    monkeypatch.setenv("MAGI_NO_ACESSORIOS", "1")
    assert pw.criar(Ator(cp.GEO), None, cp.GEO) == []


def test_criar_com_as_folhas(folhas, monkeypatch, tmp_path):
    for nome, js in (("lobo", folhas[0]), ("corvo", folhas[1])):
        d = tmp_path / "pets" / nome
        d.mkdir(parents=True)
        (d / f"{nome}-sheet.json").write_text(js.read_text())
        (d / js.with_suffix(".png").name).write_bytes(js.with_suffix(".png").read_bytes())
    monkeypatch.setattr(pw, "PETS_DIR", tmp_path / "pets")
    pets = pw.criar(Ator(gm.SANTUARIO), None, gm.SANTUARIO)
    assert [type(p).__name__ for p in pets] == ["Corvo", "Lobo"]
    assert pets[0].vizinho is pets[1] and pets[1].vizinho is pets[0]


def test_vagas_dos_pets_no_santuario():
    assert gm.SANTUARIO.validar() == []
    for pet in ("lobo", "corvo"):
        assert set(gm.SANTUARIO.pontos_do_pet(pet)) == set(gm.SANTUARIO.pontos)
    assert {p for _, p in gm.SANTUARIO.pontos_do_pet("lobo").values()} == {"baixo"}


def _quadro_lobo():
    """Cabeça cinza 12×8 com dois olhos amarelos de 2×2 (como os da folha) e um corpo amarelo grande."""
    a = np.zeros((14, 20, 4), np.uint8)
    a[2:10, 4:16] = (200, 200, 205, 255)
    a[4:6, 6:8] = (240, 215, 40, 255)
    a[4:6, 11:13] = (240, 215, 40, 255)
    a[11:14, 2:18] = (230, 200, 30, 255)          # amarelo grande: não é olho
    return a


def test_olhos_sao_os_pedacinhos_amarelos():
    m = pw.olhos(_quadro_lobo())
    assert m.sum() == 8 and m[4:6, 6:8].all() and m[4:6, 11:13].all() and not m[11:].any()


def test_acender_olho_aceso_e_halo_de_1px():
    a = _quadro_lobo()
    assert (pw.acender(a, 0.0) == a).all()
    b = pw.acender(a, 1.0)
    assert tuple(b[4, 6, :3]) == pw.OLHO_ACESO
    assert b[3, 6, 0] > a[3, 6, 0] - 1 and b[3, 6, 2] < a[3, 6, 2]   # o pelo em volta puxa para o âmbar
    assert (b[11:] == a[11:]).all() and (b[:, :3] == a[:, :3]).all()  # longe dos olhos nada muda
    olho_fechado = a.copy()
    olho_fechado[4:6, 6:8] = olho_fechado[4:6, 11:13] = (200, 200, 205, 255)
    assert (pw.acender(olho_fechado, 1.0) == olho_fechado).all()      # dormindo: nada acende


def test_olhos_acendem_a_noite_com_fade_de_1s(folhas, monkeypatch):
    geo = gm.SANTUARIO
    ator, gata, lobo, corvo = _pets(folhas, geo, monkeypatch, atraso="0")
    noite = {"v": 0.0}
    monkeypatch.setattr(pw, "_peso_noite", lambda sky: noite["v"])
    ator.acessorio = "witcher"
    t = rodar([lobo], 0.0, 3.0)
    assert lobo.visivel and lobo.brilho == 0.0
    noite["v"] = 0.8
    t = rodar([lobo], t, t + 0.5)
    assert 0.3 < lobo.brilho < 0.7                                     # no meio do fade
    t = rodar([lobo], t, t + 0.7)
    assert lobo.brilho == 1.0
    noite["v"] = 0.2
    rodar([lobo], t, t + 1.2)
    assert lobo.brilho == 0.0


def test_lobo_chega_logo_depois_do_corvo(folhas, monkeypatch):
    """D9 revista (Pedro, 01/12): sem ``MAGI_LOBO_ATRASO_S``, o lobo vem segundos depois do corvo."""
    monkeypatch.delenv("MAGI_LOBO_ATRASO_S", raising=False)
    geo = gm.SANTUARIO
    ator, gata = Ator(geo), Gata()
    lobo = pw.Lobo(ator, gata, json_path=folhas[0], rng=random.Random(1), geo=geo)
    corvo = pw.Corvo(ator, gata, json_path=folhas[1], rng=random.Random(2), geo=geo)
    ator.acessorio = "witcher"
    rodar([lobo, corvo], 0.0, 0.2)
    assert corvo.visivel and not lobo.visivel
    rodar([lobo, corvo], 0.2, pw.ATRASO_LOBO[1] + 0.5)
    assert lobo.visivel


def test_uivo_avisa_uma_vez_e_segura_a_pose_so_com_som(folhas, monkeypatch):
    def uivar(ate):
        ator, _, lobo, _ = _pets(folhas, gm.SANTUARIO, monkeypatch, atraso="0")
        ator.acessorio = "witcher"
        avisos: list[float] = []

        def ocioso(mono, ms):
            if lobo.pose == "sentado":
                lobo.player.tocar("lb:uivar", ms, loop=False, destino="lb:sentado")
                lobo._prox = 1e9
            else:
                lobo._para("sentado", ms)
                lobo._prox = mono + 2

        def avisar(mono):
            avisos.append(mono)
            if ate:
                lobo.uivo_com_som(mono + ate)

        lobo._ocioso, lobo.ao_uivar = ocioso, avisar
        t = 0.0
        while not avisos or lobo.player.tag == "lb:uivar":
            lobo.tick(t, None)
            t += 0.05
            assert t < 120
        rodar([lobo], t, t + 5)
        assert len(avisos) == 1
        return t - avisos[0]

    mudo = uivar(0)
    assert mudo < 1.5  # a folha de teste: o uivo de sempre
    assert 2.9 <= uivar(2.9) <= 2.9 + mudo + 0.1
