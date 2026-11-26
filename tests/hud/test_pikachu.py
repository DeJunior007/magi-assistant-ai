"""O Pikachu do palco (``wired/pikachu.py``), folha sintética: chega com o emulador, segue, vai embora."""
import json
import random

import numpy as np
import pytest
from PIL import Image
from wired import condessa_pontos as cp
from wired import pikachu
from wired.emulador import Emulacao

TAGS = {"pk-em-pe": 1, "pk-sentado": 1, "pk-deitado": 1, "pk-dormindo": 4, "pk-andar": 4, "pk-pulo": 4,
        "pk-faisca": 3}


@pytest.fixture
def folha(tmp_path):
    frames, tags, i = [], [], 0
    W = 12
    for nome, n in TAGS.items():
        tags.append({"name": nome, "from": i, "to": i + n - 1})
        for _ in range(n):
            frames.append({"frame": {"x": i * W, "y": 0, "w": W, "h": 10}, "duration": 100, "ref": [4, 10]})
            i += 1
    a = np.zeros((10, i * W, 4), np.uint8)
    for k in range(i):  # cada quadro de uma cor (o índice muda = a imagem muda)
        a[2:10, k * W + 1:k * W + 9] = (200, 180 + k % 50, 20, 255)
    Image.fromarray(a).save(tmp_path / "pk.png")
    j = tmp_path / "pk.json"
    j.write_text(json.dumps({"frames": frames, "meta": {"image": "pk.png", "frameTags": tags}}))
    return j


class Ator:
    def __init__(self):
        self.posicao = (cp.PONTOS["casa"][0], "ponte")
        self.lugar = "casa"
        self.escala_atual = (1.0, (0.0, 0.0))
        self.emulacao = None
        self.diretor = None

    def escala_inteira(self, s):
        return 2


class Gata:
    def __init__(self):
        self.n = 0

    def desconfiar(self):
        self.n += 1


def rodar(pk, t0, t1, dt=0.05):
    t = t0
    while t < t1:
        pk.tick(t, None)
        t += dt
    return t


def test_chega_com_o_emulador_e_vai_embora(folha):
    ator, gata = Ator(), Gata()
    pk = pikachu.Pikachu(ator, gata, json_path=folha, rng=random.Random(1))
    rodar(pk, 0.0, 2.0)
    assert not pk.visivel and pk.rects() == []
    ator.emulacao = Emulacao("ryujinx", True)
    pk.tick(2.0, None)
    assert pk.visivel and pk.x == pytest.approx(cp.BASTIDOR, abs=10) and pk.pose.startswith("andar")
    t = rodar(pk, 2.0, 40.0)
    alvo = pikachu.PIKACHU_PONTOS["casa"]
    assert (pk.x, pk.piso) == (alvo[0], alvo[1]) and not pk.andando
    assert gata.n == 1  # a gata desconfia uma vez, na chegada
    ator.emulacao = None
    rodar(pk, t, t + 40.0)
    assert not pk.visivel and pk.x == pytest.approx(cp.BASTIDOR)


def test_segue_a_condessa_para_o_outro_piso(folha):
    ator = Ator()
    ator.emulacao = Emulacao("cemu", False)
    pk = pikachu.Pikachu(ator, None, json_path=folha, rng=random.Random(2))
    t = rodar(pk, 0.0, 30.0)
    ator.posicao, ator.lugar = (cp.PONTOS["pc"][0], "deck"), "pc"
    rodar(pk, t, t + 60.0)
    assert (pk.x, pk.piso) == pikachu.PIKACHU_PONTOS["pc"]


def test_anda_espelhado_para_a_direita(folha):
    ator = Ator()
    ator.emulacao = Emulacao("cemu", False)
    pk = pikachu.Pikachu(ator, None, json_path=folha, rng=random.Random(3))
    t = rodar(pk, 0.0, 30.0)
    ator.posicao, ator.lugar = (cp.PONTOS["fogueira"][0], "ponte"), "fogueira"
    vistos = set()
    while t < 90.0:
        pk.tick(t, None)
        vistos.add(pk.pose)
        t += 0.05
    assert "andar-d" in vistos and (pk.x, pk.piso) == pikachu.PIKACHU_PONTOS["fogueira"]


def test_sem_folha_nao_cria(tmp_path, monkeypatch):
    monkeypatch.setattr(pikachu, "PIKACHU_JSON", tmp_path / "nada.json")
    assert pikachu.criar(Ator()) is None
