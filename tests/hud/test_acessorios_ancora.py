"""K1 (condessa-acessorios): a âncora da cabeça em cada quadro das folhas da Condessa.

Confere o ``hud/images/condessa/condessa-ancora.json`` (gerado por ``hud/tools/condessa_ancora.py``)
contra as folhas: todo quadro tem âncora ou ``null`` com motivo; o ponto cai na faixa de cima da
silhueta; vizinhos do mesmo loop não pulam; a vista combina com a tag.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from scipy import ndimage

PASTA = Path(__file__).resolve().parents[2] / "hud" / "images" / "condessa"
VISTAS = {"frente", "virada", "costas", "sentada", "deitada"}
CABECA_FRACAO = 0.24        # o mesmo de condessa_ator (a faixa de cima da silhueta)
PULO_MAX = 3                # px entre quadros vizinhos de um loop
PULO_TAG = {"cochilar": 5}  # o cabeceio do cochilo: a cabeça cai 4 px de um quadro para o outro (roteiro)
LOOPS = {
    "main": ["idle", "idle-virada", "andar", "dormindo"],
    "costas2": ["costas", "digitando"],
    "comer": ["comer-mastigar", "cha-segurar"],
    "fogueira": ["sentada", "cochilar", "dormindo-sentada", "dormindo-deitada"],
    "terreno": ["parapeito"],
    "pcsentada": ["em-pe", "sentada", "teclar"],
}
# vistas aceitas por tag (tags fora daqui, na folha oficial e nas expressões: frente ou virada)
VISTA_DA_TAG = {
    "costas": {"costas"}, "digitando": {"costas"}, "subir-escada-ciclo": {"costas"},
    "descer-escada-ciclo": {"costas"},
    "sentada": {"sentada"}, "cochilar": {"sentada"}, "dormindo-sentada": {"sentada"}, "tomar-cha": {"sentada"},
    "cha-segurar": {"sentada"}, "dormindo-deitada": {"deitada"},
    "idle": {"frente"}, "idle-virada": {"virada"}, "dormindo": {"frente"},
}
# a Condessa sentada no PC está de costas (a ``sentada`` de cima é a da fogueira, de frente); só o giro de entrar e
# de sair, que é o da ``costas2``, passa pela frente e pela virada
VISTA_DO_TEMA = {"pcsentada": {t: {"costas"} for t in ("em-pe", "sentar", "sentada", "levantar", "teclar",
                                                       "espreguicar")}}


@pytest.fixture(scope="module")
def ancora() -> dict:
    return json.loads((PASTA / "condessa-ancora.json").read_text())


def _folha(rel: str):
    dados = json.loads((PASTA / rel).read_text())
    img = np.asarray(Image.open((PASTA / rel).parent / dados["meta"]["image"]).convert("RGBA"))
    quadros = [img[f["frame"]["y"]:f["frame"]["y"] + f["frame"]["h"], f["frame"]["x"]:f["frame"]["x"] + f["frame"]["w"]]
               for f in dados["frames"]]
    return quadros, dados["meta"]["frameTags"]


def _todas(ancora):
    yield "main", "condessa-sheet.json", ancora["quadros"]
    for nome, t in ancora["temas"].items():
        yield nome, t["folha"], t["quadros"]


def test_todo_quadro_tem_ancora_ou_null_justificado(ancora):
    temas = {"comer", "costas2", "escada", "expr2", "fogueira", "terreno"}
    novas = ("comer2", "pcsentada", "andar3")
    assert set(ancora["temas"]) == temas | {t for t in novas if (PASTA / t).exists()}
    for nome, rel, qs in _todas(ancora):
        quadros, tags = _folha(rel)
        assert len(qs) == len(quadros), nome
        for t in tags:
            for i in range(t["from"], t["to"] + 1):
                assert qs[i]["tag"] == t["name"], (nome, i)
        for i, a in enumerate(qs):
            if a["vista"] is None:
                assert a["motivo"], (nome, i)
                continue
            assert a["vista"] in VISTAS, (nome, i)
            h, w = quadros[i].shape[:2]
            for p in ("cabeca", "pescoco"):
                x, y = a[p]
                assert 0 <= x < w and 0 <= y < h, (nome, i, p)
            # a cabeça inclinada (escada, deitar) gira a peça; de 45° para lá é a vista deitada
            assert isinstance(a["inclina"], int) and -90 <= a["inclina"] <= 90, (nome, i)
            assert abs(a["inclina"]) < 45 or a["vista"] == "deitada", (nome, i, a)


def test_nenhum_quadro_fica_sem_ancora(ancora):
    """RQ1: o boné não some em quadro nenhum — o completar (escalas, escada, interpolação, giro) não
    deixa ``null``."""
    for nome, _, qs in _todas(ancora):
        assert [i for i, a in enumerate(qs) if a["vista"] is None] == [], nome


def test_loops_tem_ancora_em_todo_quadro(ancora):
    por_nome = {n: qs for n, _, qs in _todas(ancora)}
    for nome, tags in LOOPS.items():
        for a in por_nome[nome]:
            if a["tag"] in tags:
                assert a["vista"] is not None, (nome, a)


def test_cabeca_na_faixa_de_cima_da_silhueta(ancora):
    idle = _folha("condessa-sheet.json")[0][0]
    linhas = np.flatnonzero((idle[..., 3] > 0).any(axis=1))
    banda = round((linhas[-1] - linhas[0] + 1) * CABECA_FRACAO)
    for nome, rel, qs in _todas(ancora):
        quadros, _ = _folha(rel)
        for i, a in enumerate(qs):
            if a["vista"] in (None, "deitada"):
                continue
            op = quadros[i][..., 3] > 0
            x, y = a["cabeca"]
            # o topo opaco da coluna da âncora (± 3 px): um braço erguido não conta como topo da cabeça
            cols = op[:, max(0, x - 3):x + 4].any(axis=1)
            topo = int(np.flatnonzero(cols)[0])
            assert topo - 2 <= y <= topo + banda, (nome, i, a["tag"], y, topo)
            assert op[y:y + banda, max(0, x - 3):x + 4].any(), (nome, i)


def test_vizinhos_do_loop_nao_pulam(ancora):
    por_nome = {n: qs for n, _, qs in _todas(ancora)}
    for nome, tags in LOOPS.items():
        qs = por_nome[nome]
        for a, b in zip(qs, qs[1:]):
            if a["tag"] != b["tag"] or a["tag"] not in tags or None in (a["vista"], b["vista"]):
                continue
            if a["vista"] != b["vista"]:
                continue
            d = max(abs(a["cabeca"][0] - b["cabeca"][0]), abs(a["cabeca"][1] - b["cabeca"][1]))
            assert d <= PULO_TAG.get(a["tag"], PULO_MAX), (nome, a, b)


def test_vista_coerente_com_a_tag(ancora):
    for nome, _, qs in _todas(ancora):
        for a in qs:
            if a["vista"] is None:
                continue
            aceitas = VISTA_DO_TEMA.get(nome, VISTA_DA_TAG).get(a["tag"])
            if aceitas is None:
                aceitas = {"frente", "virada"} if nome in ("main", "expr2", "terreno") else VISTAS
            assert a["vista"] in aceitas, (nome, a)


def test_roteiro_bate_com_a_condessa_cabeca(ancora):
    cab = json.loads((PASTA / "condessa-cabeca.json").read_text())["quadros"]
    for a, c in zip(ancora["quadros"], cab):
        if c["cabeca"] in ("frente", "virada"):
            assert a["vista"] == c["cabeca"] and a["fonte"] == "roteiro"
    e = ancora["meta"]["erro_px"]
    assert e["quadros"] > 100 and e["max"] <= 2


# ---------------------------------------------------------------- as presilhas pretas (RQ1, 2026-12-02)
# onde o meio das duas presilhas cai em relação à âncora, no quadro de referência de cada molde (px, sem giro
# além do do molde); é o mesmo desenho de cabeça, então vale para todo quadro daquele molde
PRESILHA_DO_MOLDE = {
    "frente": (18.5, 33.7), "frente-dormindo": (18.5, 33.7), "virada": (4.3, 31.8),
    "frente-comer": (21.5, 40.4), "frente-mastigar": (21.5, 40.4),
    "sentada-dormindo": (9.3, 25.8), "deitada": (32.0, 1.8),
}
INCLINA_DO_MOLDE = {"deitada": -45}
# as duas presilhas juntas têm uns 14 × 11 px: até 6 px (meia presilha) uma peça do tamanho da de brinquedo
# (22 × 20 px) ainda as cobre e o boné ainda assenta; os erros que o Pedro viu passavam disso (8 a 60 px)
PRESILHA_MAX = 6.0
# quadros em que o detector não as acha, com o meio delas lido a olho no quadro ampliado 5× (o limite vale igual)
PRESILHA_A_OLHO = {
    **{("costas2", i): (79.5, 67.0) for i in (6, 49)},                       # giro para as costas: o cinza é pouco
    **{("pcsentada", i): (157 - 79.5, 67.0) for i in (7, 58)},               # os mesmos dois, espelhados (158 px)
    **{("escada", i): (112.5, 113.0) for i in (17, 18, 19, 36, 37, 38)},     # topo da escada: só uma, meio apagada
    **{("expr2", i): (92.5, 59.7) for i in (4, 5, 6)},                       # surpresa: a gota de suor ao lado
    # (g7) o andar da IA: as presilhas são menores (~20 px); o meio dos 3 cinzas delas (483c3f, 65575f,
    # 747174) na faixa da franja, conferido no quadro ampliado
    ("andar3", 2): (78.2, 64.4), ("andar3", 3): (79.2, 64.6), ("andar3", 4): (78.9, 64.2),
    ("andar3", 7): (79.3, 66.6), ("andar3", 10): (75.7, 64.8), ("andar3", 12): (76.7, 65.3),
    ("andar3", 13): (78.0, 66.1), ("andar3", 14): (76.6, 67.1), ("andar3", 15): (79.9, 67.0),
}
# quadros em que o detector acha OUTRO cinza maior (o brinco, a sombra do olho da IA): vale o lido acima
PRESILHA_OUTRA = {("andar3", 2), ("andar3", 10), ("andar3", 12)}


def _presilhas(q: np.ndarray):
    """O meio do maior grupo cinza cercado de cabelo (``None`` se não há): independe da âncora."""
    rgb = q[..., :3].astype(int)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx, mn = rgb.max(-1), rgb.min(-1)
    opaco = q[..., 3] > 0
    cinza = opaco & (mx - mn <= 26) & (mx >= 60) & (mx <= 135)
    cabelo = opaco & (r > g + 45) & (b > g + 4) & (r > b)
    grupos, n = ndimage.label(ndimage.binary_dilation(cinza, iterations=4))
    melhor = None
    for k in range(1, n + 1):
        m = (grupos == k) & cinza
        area = int(m.sum())
        if area < 7 or (melhor and area <= melhor[0]):
            continue
        anel = ndimage.binary_dilation(m, iterations=7) & ~ndimage.binary_dilation(m, iterations=2)
        if (anel & cabelo).sum() >= 0.6 * anel.sum():
            ys, xs = np.nonzero(m)
            melhor = (area, float(xs.mean()), float(ys.mean()))
    return melhor and melhor[1:]


def _presilha_esperada(a: dict) -> tuple[float, float]:
    x, y = (v * (a.get("escala") or 1.0) for v in PRESILHA_DO_MOLDE[a["molde"]])
    s = -1 if a.get("espelho") else 1        # o quadro espelhado na própria folha (o giro da ``pcsentada``)
    x, t = s * x, np.radians(a["inclina"] - s * INCLINA_DO_MOLDE.get(a["molde"], 0))
    return a["cabeca"][0] + x * np.cos(t) - y * np.sin(t), a["cabeca"][1] + x * np.sin(t) + y * np.cos(t)


def test_presilhas_pretas_caem_onde_a_ancora_diz(ancora):
    a_olho, ruins, medidos = set(), {}, 0
    for nome, rel, qs in _todas(ancora):
        quadros, _ = _folha(rel)
        for i, a in enumerate(qs):
            if a["vista"] == "costas":
                continue
            p = _presilhas(quadros[i])
            if p is None or (nome, i) in PRESILHA_OUTRA:
                a_olho.add((nome, i))
                p = PRESILHA_A_OLHO[nome, i]
            medidos += 1
            e = _presilha_esperada(a)
            d = float(np.hypot(p[0] - e[0], p[1] - e[1]))
            if d > PRESILHA_MAX:
                ruins[nome, i, a["tag"]] = round(d, 1)
    assert not ruins
    assert a_olho == set(PRESILHA_A_OLHO)
    assert medidos > 900


def test_quadros_chave_estao_no_json(ancora):
    """O json gravado é o que o gerador dá: reaplicar ``QUADROS_CHAVE`` não muda nada."""
    import sys
    sys.path.insert(0, str(PASTA.parents[1] / "tools"))
    import condessa_ancora as gerador
    assert set(gerador.QUADROS_CHAVE) <= set(ancora["temas"])
    for nome, t in ancora["temas"].items():
        novo = [dict(a) for a in t["quadros"]]
        n = gerador.quadros_chave(nome, [a["tag"] for a in novo], novo)
        assert novo == t["quadros"], nome
        assert n == sum(a["fonte"] == "chave" for a in t["quadros"]), nome


def test_cabeca_torta_so_no_pc_e_medida(ancora):
    """``inclina_cabeca`` (a cabeça torta sobre o corpo reto): só na Condessa sentada no PC, −6°, e é o que
    se mede girando o molde de costas; a cabeça em pé do PC e as de outras folhas medem reta."""
    import sys
    sys.path.insert(0, str(PASTA.parents[1] / "tools"))
    import condessa_ancora as gerador
    tortas = {(nome, i): a["inclina_cabeca"] for nome, _rel, qs in _todas(ancora)
              for i, a in enumerate(qs) if a.get("inclina_cabeca")}
    assert {n for n, _i in tortas} == {"pcsentada"} and set(tortas.values()) == {-6}
    assert len(tortas) == 86
    folhas = {n: gerador.ler_folha(r) for n, r in (("main", "condessa-sheet.json"), *gerador.TEMAS.items(),
                                                     ("pcsentada", ancora["temas"]["pcsentada"]["folha"]))}
    moldes = gerador.preparar_moldes(folhas)

    def mede(nome, i):
        qs = ancora["quadros"] if nome == "main" else ancora["temas"][nome]["quadros"]
        return gerador.medir_inclinacao(folhas[nome][0][i], qs[i], moldes, graus=range(-9, 4, 1))[0]

    for i in (35, 70, 130):                       # sentada, teclar, espreguiçar
        assert abs(mede("pcsentada", i) - tortas["pcsentada", i]) <= 2, i
    for nome, i in (("pcsentada", 12), ("pcsentada", 26), ("costas2", 20)):   # em pé, sentando, costas2
        assert abs(mede(nome, i)) < 4, (nome, i)       # reta: até 3° é o ruído do giro sem filtro
