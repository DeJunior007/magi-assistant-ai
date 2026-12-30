"""Vagas do santuário (``specs/santuario/VAGAS.md``, Q1–Q4): cada um no seu lugar. Nenhum ponto põe ela, a
gata, o Pikachu e os itens do chão um em cima do outro (``Geometria.validar``), e os pets só param em vaga
livre, inclusive quando espiam no outro andar ou entram pela borda."""

from __future__ import annotations

import dataclasses
import importlib.util
import json
import random
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from wired import condessa_pontos as cp
from wired import geometria as geo_mod
from wired import pikachu
from wired import santuario_pontos as sp
from wired.emulador import Emulacao

SANT = geo_mod.SANTUARIO
QHD = 2560 / 1920
RAIZ = Path(__file__).resolve().parents[2]


class Ator:
    """O mínimo da Condessa que os pets leem."""

    def __init__(self, ponto: str = "casa") -> None:
        self.ir(ponto)
        self.escala_atual = (QHD, (0.0, 0.0))
        self.emulacao = None
        self.diretor = None

    def ir(self, ponto: str) -> None:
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


def _em_item(geo, pet: str, x: float, piso: str) -> list[str]:
    lo, hi = geo.faixa(pet, x)
    return [n for n, a, b in geo.faixas_ocupadas(piso) if lo < b and a < hi]


# ---------------------------------------------------------------- Q1: a geometria


def test_santuario_valida_com_as_vagas():
    assert SANT.validar() == []
    assert set(SANT.ocupados) == {"braseiro", "quiosque", "escada"}
    assert SANT.folga == pytest.approx(sp.base(8))
    assert {("terminal", "ela", "quiosque"), ("teclado", "ela", "quiosque")} <= SANT.sobreposicoes_ok
    # a tabela aprovada (V1–V3, px QHD; os pets acertados à folga das poses deitadas)
    assert SANT.pontos["casa"] == (sp.base(1450), "baixo")
    assert SANT.pontos["parapeito"] == (sp.base(1000), "baixo")
    assert SANT.gata_pontos["parapeito"] == (sp.base(890), "baixo")
    assert SANT.pikachu_pontos["escada-pe"] == (sp.base(1560), "baixo")


def test_pikachu_em_cima_do_braseiro_da_erro():
    pk = dict(SANT.pikachu_pontos)
    pk["casa"] = (sp.base(1160), "baixo")
    erros = dataclasses.replace(SANT, pikachu_pontos=pk).validar()
    assert any("casa: pikachu × braseiro" in e for e in erros)


def test_folga_menor_que_a_minima_da_erro_e_a_excecao_nao():
    x, piso = SANT.pontos["parapeito"]
    _, hi_bacia, _ = SANT.ocupados["braseiro"]
    _, d = SANT.larguras["ela"]["parapeito"]
    pontos = dict(SANT.pontos)
    pontos["parapeito"] = (hi_bacia - d - sp.base(8) + sp.base(3), piso)  # encosta na bacia (vão 5 px)
    erros = dataclasses.replace(SANT, pontos=pontos).validar()
    assert any("parapeito: ela × braseiro" in e for e in erros)
    assert not any("terminal" in e for e in erros)  # ela × quiosque no terminal é de propósito


def test_vaga_livre_vai_para_a_borda_mais_perto():
    lo, hi, _ = SANT.ocupados["braseiro"]
    e, d = SANT.larguras["pikachu"]["*"]
    f = SANT.folga
    assert SANT.vaga_livre("pikachu", lo + 5, "baixo") == pytest.approx(lo - f - d)
    assert SANT.vaga_livre("pikachu", hi - 5, "baixo") == pytest.approx(hi + f + e)
    livre = sp.base(1450)
    assert SANT.vaga_livre("pikachu", livre, "cima") == livre
    # em cima de quem já está parado ali: sai para o lado mais perto
    ela = SANT.faixa("ela", livre, "casa")
    x = SANT.vaga_livre("pikachu", livre + 1, "baixo", (ela,))
    assert x == pytest.approx(ela[1] + f + e)


def test_palco_antigo_sem_larguras_nao_muda():
    g = dataclasses.replace(SANT, larguras={})
    assert g.vaga_livre("pikachu", sp.base(1160), "baixo") == sp.base(1160)


# ---------------------------------------------------------------- Q3: os pets param em vaga livre

TAGS_PK = {"pk-em-pe": 2, "pk-sentado": 2, "pk-deitado": 2, "pk-dormindo": 2, "pk-andar": 4, "pk-pulo": 3,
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
    def __init__(self, v: float, semente: int = 7) -> None:
        super().__init__(semente)
        self.v = v

    def random(self) -> float:
        return self.v


@pytest.mark.parametrize("v,semente", [(0.1, 1), (0.9, 2), (0.1, 3), (0.9, 4)])
def test_pikachu_e_gata_nunca_param_num_item(folha_pk, v, semente):
    ator = Ator("casa")
    g = cp.Gata(ator, rng=random.Random(semente), geo=SANT)
    pk = pikachu.Pikachu(ator, g, json_path=folha_pk, rng=Sorteio(v, semente), geo=SANT)
    ator.emulacao = Emulacao("ryujinx", True)
    ruins: list[str] = []

    def vigiar(_t):
        if pk.visivel and not pk.andando and pk.x != SANT.bordas["pikachu"].x:
            ruins.extend(f"pikachu {i}" for i in _em_item(SANT, "pikachu", pk.x, pk.piso))
        if not g.andando and g.estado != "gato:fora":
            ruins.extend(f"gata {i}" for i in _em_item(SANT, "gata", g.x, g.piso))

    t = 0.0
    for ponto in ("casa", "braseiro", "parapeito", "terminal", "teclado", "escada-pe", "varanda",
                  "escada-topo", "casa"):
        ator.ir(ponto)
        t = _rodar(pk, t, t + 25.0, cada=lambda _t: (g.tick(_t, None), vigiar(_t)))
    assert ruins == []


def test_pikachu_espiando_num_item_para_na_borda_livre(folha_pk):
    espia = SANT.limites["cima"][0] + pikachu.ESPIA
    item = (espia - 20.0, espia + 20.0, ("cima",))
    geo = dataclasses.replace(SANT, ocupados={**SANT.ocupados, "vaso-falso": item})
    ator = Ator("casa")
    pk = pikachu.Pikachu(ator, None, json_path=folha_pk, rng=Sorteio(0.9), geo=geo)
    ator.emulacao = Emulacao("cemu", False)
    pk.tick(0.0, None)
    assert pk.piso == "cima"
    xs: list[float] = []
    _rodar(pk, 0.05, 60.0, cada=lambda _t: xs.append(pk.x) if pk.piso == "cima" else None)
    e, _d = geo.larguras["pikachu"]["*"]
    assert max(xs) == pytest.approx(item[1] + geo.folga + e)  # a borda livre mais perto (a da direita)
    assert not _em_item(geo, "pikachu", max(xs), "cima")
    assert (pk.x, pk.piso) == geo.pikachu_pontos["casa"]


def test_gata_com_o_ponto_num_item_para_na_borda_livre():
    lo, hi, _ = SANT.ocupados["braseiro"]
    gp = dict(SANT.gata_pontos)
    gp["varanda"] = (lo + 10.0, "baixo")  # de propósito: em cima do braseiro (ela fica lá em cima)
    geo = dataclasses.replace(SANT, gata_pontos=gp)
    ator = Ator("casa")
    g = cp.Gata(ator, rng=random.Random(1), geo=geo)
    t = _rodar(g, 0.0, 5.0)
    ator.ir("varanda")
    _rodar(g, t, t + 120.0)
    assert g.piso == "baixo" and not _em_item(geo, "gata", g.x, "baixo")
    assert g.x == pytest.approx(lo - geo.folga - geo.larguras["gata"]["*"][1])


# ---------------------------------------------------------------- Q4: as folhas cabem nas larguras


def _check():
    spec = importlib.util.spec_from_file_location("santuario_condessa_check",
                                                  RAIZ / "hud" / "tools" / "santuario_condessa_check.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(spec.name, mod)
    spec.loader.exec_module(mod)
    return mod


def test_faixas_medidas_nas_folhas_cabem_nas_larguras():
    """Ela e a gata (as folhas do repo; o Pikachu só no PC, pelo ``--vagas``) em cada ponto."""
    k = _check()
    c = k.Cena()
    if c.gata is None:
        pytest.skip("sem a folha da gata")
    s = c.tam.width() / 1920
    c.ator._escala, c.ator._origem = s, (0.0, 0.0)
    # a faixa é a do corpo; a ponta do cabelo solto balança dentro da folga (o quanto: ``test_cabelo_solto``)
    c.ator._com_cabelo = lambda im: im
    medidas = k.medir_vagas(c, None)
    for ponto, m in medidas.items():
        centros = {"ela": SANT.pontos[ponto][0], "gata": SANT.gata_pontos[ponto][0]}
        assert set(m) == {"ela", "gata"}
        for n, (x0, x1) in m.items():
            lo, hi = SANT.faixa(n, centros[n], ponto)
            assert lo * s - 2 <= x0 and x1 <= hi * s + 2, (ponto, n, (x0, x1), (lo * s, hi * s))
        assert k.sobreposicoes(SANT, ponto, m, s) == []
