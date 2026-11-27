"""C5 do santuário: a gata e o Pikachu saem e entram pela esquerda (D9), o balão acompanha a cabeça (I5) e a
placa mostra o momento (I6). O Pikachu usa uma folha sintética (a arte dele é de terceiros, fora do repo)."""

from __future__ import annotations

import json
import random

import numpy as np
import pytest
from PIL import Image
from wired import condessa_ator as ca
from wired import condessa_pontos as cp
from wired import geometria as geo_mod
from wired import palco, pikachu
from wired.emulador import Emulacao
from wired.placa_momento import MOMENTO_PLACA, dados_placa, momento_placa

SANT = geo_mod.SANTUARIO
QHD = 2560 / 1920
BORDA = SANT.bordas["gata"].x


class Ator:
    """O mínimo da Condessa que os pets leem."""

    def __init__(self, ponto: str = "casa") -> None:
        self.ir(ponto)
        self.escala_atual = (QHD, (0.0, 0.0))
        self.emulacao = None
        self.diretor = None

    def ir(self, ponto: str) -> None:  # direto (a escada é dela, C4; aqui só importa onde ela para)
        self.posicao, self.lugar = SANT.pontos[ponto], ponto

    def escala_inteira(self, s):
        return 1


def _rodar(el, t0: float, t1: float, cada=None, dt: float = 0.05) -> float:
    t = t0
    while t < t1:
        el.tick(t, None)
        if cada is not None:
            cada(t)
        t += dt
    return t


# ---------------------------------------------------------------- a gata


def test_gata_troca_de_andar_pela_esquerda_sem_a_escada():
    ator = Ator("casa")
    g = cp.Gata(ator, rng=random.Random(1), geo=SANT)
    assert g.borda.tipo == "esquerda" and (g.x, g.piso) == SANT.gata_pontos["casa"]
    t = _rodar(g, 0.0, 5.0)
    ator.ir("varanda")
    vistos: list[tuple[float, str, str]] = []
    _rodar(g, t, t + 120.0, cada=lambda _t: vistos.append((round(g.x, 2), g.piso, g.player.tag)))
    assert (g.x, g.piso) == SANT.gata_pontos["varanda"] and g.estado == "gato:sentado"
    tags = [v[2] for v in vistos]
    assert {"gato:partir", "gato:andar", "gato:andar-d", "gato:chegar-d"} <= set(tags)
    # sai andando para a esquerda até a borda e some lá; o andar muda só invisível, na borda
    for (x0, p0, t0), (x1, p1, _t1) in zip(vistos, vistos[1:], strict=False):
        if p0 != p1:
            assert t0 == "gato:fora" and x0 == BORDA and abs(x1 - BORDA) < 5
        if t0 == "gato:andar":
            assert x1 <= x0 and p0 == "baixo"
        if t0 == "gato:andar-d":
            assert x1 >= x0 and p0 == "cima"
    # nunca passa pela escada: no andar de baixo não vai além do lugar dela em casa
    assert max(x for x, p, _ in vistos if p == "baixo") <= SANT.gata_pontos["casa"][0]
    assert min(x for x, _p, _t in vistos) == BORDA


def test_gata_no_mesmo_andar_continua_no_dissolve():
    ator = Ator("casa")
    g = cp.Gata(ator, rng=random.Random(2), geo=SANT)
    t = _rodar(g, 0.0, 5.0)
    ator.ir("parapeito")
    tags: set[str] = set()
    _rodar(g, t, t + 200.0, cada=lambda _t: tags.add(g.player.tag))
    assert (g.x, g.piso) == SANT.gata_pontos["parapeito"] and g.estado == "gato:sentado"
    assert "gato:sair" in tags and "gato:entrar" in tags and not tags & {"gato:andar", "gato:andar-d"}


def test_gata_no_palco_antigo_nao_anda():
    assert cp.GEO.bordas["gata"].tipo == "dissolve"
    ator = Ator("casa")
    ator.posicao, ator.lugar = cp.PONTOS["casa"], "casa"
    g = cp.Gata(ator, rng=random.Random(3))
    t = _rodar(g, 0.0, 5.0)
    ator.posicao, ator.lugar = cp.PONTOS["pc"], "pc"
    tags: set[str] = set()
    _rodar(g, t, t + 200.0, cada=lambda _t: tags.add(g.player.tag))
    assert (g.x, g.piso) == cp.GATA_PONTOS["pc"] and not tags & {"gato:andar", "gato:andar-d", "gato:partir"}


# ---------------------------------------------------------------- o Pikachu (folha sintética)

TAGS_PK = {"pk-em-pe": 1, "pk-sentado": 1, "pk-deitado": 1, "pk-dormindo": 4, "pk-andar": 4, "pk-pulo": 4,
           "pk-faisca": 3}


@pytest.fixture
def folha_pk(tmp_path):
    frames, tags, i = [], [], 0
    for nome, n in TAGS_PK.items():
        tags.append({"name": nome, "from": i, "to": i + n - 1})
        for _ in range(n):
            frames.append({"frame": {"x": i * 12, "y": 0, "w": 12, "h": 10}, "duration": 100, "ref": [4, 10]})
            i += 1
    a = np.zeros((10, i * 12, 4), np.uint8)
    for k in range(i):
        a[2:10, k * 12 + 1:k * 12 + 9] = (200, 180 + k % 50, 20, 255)
    Image.fromarray(a).save(tmp_path / "pk.png")
    j = tmp_path / "pk.json"
    j.write_text(json.dumps({"frames": frames, "meta": {"image": "pk.png", "frameTags": tags}}))
    return j


class Sorteio(random.Random):
    """``random()`` fixo (o sorteio da entrada); o resto, de verdade com semente."""

    def __init__(self, v: float) -> None:
        super().__init__(7)
        self.v = v

    def random(self) -> float:
        return self.v


def test_pikachu_entra_pela_esquerda_segue_pela_esquerda_e_sai_pela_esquerda(folha_pk):
    ator = Ator("casa")
    pk = pikachu.Pikachu(ator, None, json_path=folha_pk, rng=Sorteio(0.1), geo=SANT)
    ator.emulacao = Emulacao("ryujinx", True)
    pk.tick(0.0, None)
    assert pk.visivel and (pk.x, pk.piso) == (BORDA, "baixo")  # entra pela esquerda do andar dela
    t = _rodar(pk, 0.05, 30.0)
    assert (pk.x, pk.piso) == SANT.pikachu_pontos["casa"] and pk.eventos.count("chegou") == 1
    ator.ir("varanda")
    trocas: list[tuple] = []
    antes = [pk.piso, pk.x]

    def vigiar(_t):
        if pk.piso != antes[0]:
            trocas.append((antes[0], antes[1], pk.piso, pk.x))
        antes[:] = [pk.piso, pk.x]

    t = _rodar(pk, t, t + 60.0, cada=vigiar)
    assert (pk.x, pk.piso) == SANT.pikachu_pontos["varanda"]
    # pela borda esquerda, nunca pela escada
    assert [(a, b) for a, _x, b, _y in trocas] == [("baixo", "cima")]
    assert all(abs(x - BORDA) < 5 and y == BORDA for _a, x, _b, y in trocas)
    ator.emulacao = None
    _rodar(pk, t, t + 40.0)
    assert not pk.visivel and (pk.x, pk.piso) == (BORDA, "cima") and "saiu" in pk.eventos


def test_pikachu_pode_aparecer_no_andar_de_cima_e_descer_pela_esquerda(folha_pk):
    ator = Ator("casa")
    pk = pikachu.Pikachu(ator, None, json_path=folha_pk, rng=Sorteio(0.9), geo=SANT)
    ator.emulacao = Emulacao("cemu", False)
    pk.tick(0.0, None)
    assert pk.visivel and (pk.x, pk.piso) == (BORDA, "cima")
    espia = SANT.limites["cima"][0] + pikachu.ESPIA
    xs_cima: list[float] = []
    _rodar(pk, 0.05, 60.0, cada=lambda _t: xs_cima.append(pk.x) if pk.piso == "cima" else None)
    assert max(xs_cima) == pytest.approx(espia) and min(xs_cima) == BORDA
    assert (pk.x, pk.piso) == SANT.pikachu_pontos["casa"]
    assert pk.eventos.count("chegou") == 1  # a chegada (a gata, o rosto dela) só no andar dela


def test_pikachu_no_santuario_recebe_a_frente_de_cima(folha_pk, monkeypatch):
    chamadas = []
    monkeypatch.setattr(cp, "pintar_frente", lambda *a, **k: chamadas.append(a[2]))
    from PySide6.QtGui import QImage, QPainter

    ator = Ator("varanda")
    ator.rect_dispositivo = lambda s, o: ca.QRect(0, 0, 1, 1)
    pk = pikachu.Pikachu(ator, None, json_path=folha_pk, rng=Sorteio(0.1), geo=SANT)
    pk.visivel, (pk.x, pk.piso) = True, SANT.pikachu_pontos["varanda"]
    img = QImage(64, 64, QImage.Format.Format_ARGB32)
    p = QPainter(img)
    pk.paint(p, 0.0, None)
    p.end()
    assert chamadas == ["cima"]


# ---------------------------------------------------------------- o balão (I5)


def test_balao_rect_acima_da_cabeca_preso_a_area_e_ao_lado_sem_espaco():
    area, tam, folga = (600.0, 135.0, 1035.0, 600.0), (300.0, 100.0), 15.0
    # em casa: centrado na cabeça, base 15 acima do topo
    assert geo_mod.balao_rect((960.0, 600.0, 60.0, 50.0), tam, area, folga) == (840.0, 485.0, 300.0, 100.0)
    # perto da borda esquerda: preso à área
    assert geo_mod.balao_rect((600.0, 600.0, 60.0, 50.0), tam, area, folga)[0] == 600.0
    # no andar de cima, sem espaço acima: ao lado (direita), na altura da cabeça
    x, y, w, h = geo_mod.balao_rect((900.0, 200.0, 60.0, 50.0), tam, area, folga)
    assert (x, y) == (975.0, 175.0)
    # sem espaço à direita: à esquerda
    x, _y, _w, _h = geo_mod.balao_rect((1500.0, 200.0, 60.0, 50.0), tam, area, folga)
    assert x == 1500.0 - folga - w


def _ator(ponto: str) -> ca.CondessaAtor:
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=SANT)
    a._escala, a._origem = QHD, (0.0, 0.0)
    a._x, a._piso = SANT.pontos[ponto]
    a.player.tocar("idle", 0.0, loop=True)
    a.player.avancar(0.0)
    return a


def test_ator_balao_em_casa_sobre_a_cabeca_e_no_palco_antigo_fixo():
    a = _ator("casa")
    cx, cy, cw, ch = a.cabeca_rect()
    corpo = a._rect_base()
    assert corpo.left() <= cx and cx + cw <= corpo.right() and cy < corpo.top() + corpo.height() * 0.4
    x, y, w, h = a.balao_rect
    assert (w, h) == a.balao_tam and y + h == pytest.approx(cy - SANT.balao_folga)
    assert x + w / 2 == pytest.approx(cx + cw / 2, abs=1)
    velho = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False)
    b = palco.BALAO
    assert velho.balao_rect == (b.x(), b.y(), b.width(), b.height())


def test_ator_balao_na_varanda_vai_para_o_lado_e_fica_parado_na_escada():
    a = _ator("varanda")
    cx, cy, cw, ch = a.cabeca_rect()
    x, y, w, h = a.balao_rect
    ax, ay, aw, ah = SANT.balao
    assert cy - SANT.balao_folga - h < ay  # não cabe acima
    assert x >= cx + cw and ay <= y and y + h <= ay + ah
    # na escada: o último lugar fixo
    a = _ator("casa")
    ultimo = a.balao_rect
    assert a.ir("varanda")
    mono, vistos = 0.0, set()
    while (a.ocupado or a.andando) and mono < 60:
        mono += 0.05
        a.tick(mono)
        r = a.balao_rect
        if a.na_escada:
            vistos.add(r)
        elif not vistos:
            ultimo = r
    assert vistos == {ultimo}
    assert a.balao_rect != ultimo  # em cima, de novo com a cabeça


# ---------------------------------------------------------------- a placa (I6)


@pytest.mark.parametrize(("estado", "momento", "texto"), [
    ("speaking", "jogando", "FALANDO"), ("thinking", None, "PENSANDO"), ("listening", "a_toa", "OUVINDO"),
    ("dormindo", "jogando", "DORMINDO"), ("sleeping", "jogando", "PILOTANDO"), ("happy", "tedio", "TÉDIO"),
    (None, "a_toa", "À TOA"), ("sleeping", None, ""), (None, "coisa_nova", "COISA NOVA")])
def test_momento_placa(estado, momento, texto):
    assert momento_placa(estado, momento) == texto


def test_placa_igual_ao_medidor_e_dados_do_snapshot():
    from wired import main_screen as ms

    for m, nome in ms.MOMENTO_NOME.items():
        assert MOMENTO_PLACA[m] == nome.upper()
    snap = ms.Snapshot(magui_state="sleeping", momento="jogando")
    assert dados_placa(snap) == {"momento": "PILOTANDO"}
    assert dados_placa(snap, condessa="dormindo") == {"momento": "DORMINDO"}
    snap.chip = "speaking"
    assert dados_placa(snap, condessa="dormindo") == {"momento": "FALANDO"}
