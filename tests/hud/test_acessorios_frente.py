"""Braços na frente: a ``condessa-frente`` (``hud/tools/condessa_frente.py``) e o recorte na camada.

Peças sintéticas (retângulos); nada de arte de jogo.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from PySide6.QtGui import QColor, QImage
from wired import acessorio_camada as ac
from wired import acessorio_magia as magia
from wired import condessa_ator as ca
from wired.folhas import espelhar, misturar

ARQ = ca.ANCORA_JSON.with_name("condessa-frente.json")
DADOS = json.loads(ARQ.read_text())


def peca(base, id_="teste", w=12, h=8, pivo=(6, 8), z="frente", ponto="cabeca"):
    """Um acessório sintético: um retângulo cheio por vista."""
    (base / id_).mkdir(parents=True)
    meta = {}
    for v in ("frente", "virada", "costas", "sentada", "deitada"):
        im = QImage(w, h, QImage.Format.Format_ARGB32)
        im.fill(QColor(255, 0, 255))
        im.save(str(base / id_ / f"{v}.png"))
        meta[v] = {"pivo": list(pivo), "z": z}
    (base / id_ / "acessorio.json").write_text(json.dumps({"id": id_, "ponto": ponto, "vistas": meta}))


def ator(base) -> ca.CondessaAtor:
    return ca.CondessaAtor(diretor=False, relogio=lambda: 0.0, desenhos=ac.Desenhos([base]))


def tocar(a, tag, pos=0):
    assert a.player.tocar(tag, 0.0, pos=pos)


def _ferramenta():
    p = Path(__file__).resolve().parents[2] / "hud" / "tools" / "condessa_frente.py"
    spec = importlib.util.spec_from_file_location("condessa_frente", p)
    mod = sys.modules["condessa_frente"] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def frente():
    return _ferramenta()


def _tags(folha):
    a = json.loads(ca.ANCORA_JSON.read_text())
    return [(q or {}).get("tag") for q in (a if folha == "main" else a["temas"][folha])["quadros"]]


def alfa(im: QImage) -> np.ndarray:
    return magia._np(im)[..., 3]


def mascara(an, ponto, forma) -> np.ndarray:
    """O que fica na frente das peças do ``ponto``, em px do canvas, direto do png."""
    m = np.zeros(forma, bool)
    for k, x, y in an.mascaras(ponto):
        ax, ay, w, h = DADOS["mascaras"][k]
        atlas = np.asarray(Image.open(ARQ.with_suffix(".png")).convert("L"))[ay:ay + h, ax:ax + w] > 0
        m[y:y + h, x:x + w] |= atlas[:, ::-1] if an.espelho else atlas
    return m


def test_gravada_bate_com_as_folhas(frente):
    atlas, d = frente.gerar()
    assert d == DADOS, "rode hud/tools/condessa_frente.py"
    assert np.array_equal(atlas, np.asarray(Image.open(ARQ.with_suffix(".png")).convert("L")))


def test_cobertura_por_tag():
    """Quem cruza o peito tem máscara; idle, fala, costas e o braço erguido ao lado não têm."""
    com, sem = set(), set()
    for f, v in DADOS["folhas"].items():
        for t, q in zip(_tags(f), v["quadros"], strict=True):
            (sem if q is None else com).add(t)
    assert {"happy", "alert", "emburrada", "rindo", "bocejo", "pensando", "comer-onigiri", "comer-mastigar",
            "tomar-cha", "cha-segurar", "sentada", "dormindo-sentada"} <= com
    assert not com & {"idle", "idle-virada", "falar", "bocas", "piscada", "acenar", "pulinho", "orgulhosa",
                      "thinking", "listening", "costas", "digitando", "andar"}
    for f, t in (("comer", "comer-onigiri"), ("comer", "comer-mastigar"), ("comer", "tomar-cha"),
                 ("fogueira", "sentada"), ("fogueira", "dormindo-sentada")):
        assert all(q for tag, q in zip(_tags(f), DADOS["folhas"][f]["quadros"], strict=True) if tag == t)


def test_mascara_inteira_sem_fiapo():
    """Cada máscara é de pedaços grandes (braço, mão, onigiri), sem pixel solto."""
    from scipy import ndimage as nd
    atlas = np.asarray(Image.open(ARQ.with_suffix(".png")).convert("L")) > 0
    for x, y, w, h in DADOS["mascaras"]:
        m = atlas[y:y + h, x:x + w]
        lab, n = nd.label(m, np.ones((3, 3)))
        assert n <= 5, "muitos pedaços"
    for f, v in DADOS["folhas"].items():
        for canal in ("quadros", "maos"):
            for k in {q[0] for q in v[canal] if q}:
                x, y, w, h = DADOS["mascaras"][k]
                if w * h > 12000:      # com o vazio embaixo do parapeito e do chão
                    continue
                m = atlas[y:y + h, x:x + w]
                lab, n = nd.label(m, np.ones((3, 3)))
                assert min(nd.sum(m, lab, range(1, n + 1))) > 35, (f, canal, k)


def test_ajuste_sintetico(frente):
    """Polígono 1 px torto: a borda vai para o desenho (braço claro com traço escuro sobre fundo verde)."""
    q = np.zeros((60, 60, 4), np.uint8)
    q[..., 3] = 255
    q[..., :3] = (60, 120, 90)
    q[15:45, 15:45, :3] = 0
    q[16:44, 16:44, :3] = (220, 180, 150)
    m = frente.ajustar(q, [[(14, 16), (44, 16), (45, 43), (15, 43)]])
    certo = np.zeros((60, 60), bool)
    certo[15:45, 15:45] = True
    anel = np.zeros((60, 60), bool)
    anel[14:46, 14:46] = True                # ±1 px: o braço inteiro com o traço, no máximo um anel a mais
    assert m[certo].all() and not m[~anel].any()
    f, dx, dy = frente.casar(np.roll(q, (3, -2), (0, 1)), q, m)
    assert (round(f, 2), dx, dy) == (1.0, -2, 3)


@pytest.mark.parametrize("tag,pos", [("happy", 9), ("emburrada", 10), ("expr2:rindo", 8),
                                     ("comer:comer-mastigar", 4)])
def test_pescoco_furado_e_espelhado(tmp_path, tag, pos):
    peca(tmp_path, w=70, h=60, pivo=(27, 13), ponto="pescoco")
    a = ator(tmp_path)
    tocar(a, tag, pos)
    c = a.camada_acessorio
    i = a.player.indice
    q = a.folha.quadros[i]
    [(im, x, y, _z)] = c.pecas(i, "teste")
    an = c.ancoras.do_indice(i)
    m = mascara(an, "pescoco", (q.h + 80, q.w + 80))
    al = alfa(im)
    sub = m[y:y + al.shape[0], x:x + al.shape[1]]
    assert sub.any() and np.array_equal(al == 0, sub)
    assert c.pecas(i, "teste")[0][0].cacheKey() == im.cacheKey()      # cache
    # o espelhado: a mesma peça virada no canvas
    e = c.ancoras.ancora(espelhar(q))
    k, mx, _my = an.frente
    assert e.espelho and e.frente == (k, q.w - mx - DADOS["mascaras"][k][2], an.frente[2])
    base = c.desenhos.get("teste").pecas[("pescoco", an.vista)][0]
    img, (px, py) = c._pronta(base, True, e.escala, -an.inclina)
    ex, ey = e.pescoco[0] - px, e.pescoco[1] - py
    for m in e.mascaras("pescoco"):
        img = c._furar(img, ex, ey, e, m)
    assert np.array_equal(alfa(img), al[:, ::-1])


def test_mistura_desloca(tmp_path):
    a = ator(tmp_path)
    tocar(a, "happy", 9)
    an = a.camada_acessorio.ancoras
    q = a.folha.quadros[a.player.indice]
    outro = a.folha.quadros[a.folha.tags["comer:comer-onigiri"].de]
    mi = misturar(outro, q, 0.75, 40)
    k, x, y = an.ancora(q).frente
    assert an.ancora(mi).frente == (k, x + mi.ref[0] - q.ref[0], y + mi.ref[1] - q.ref[1])


def test_cabeca_atras_e_sem_mascara_iguais_a_antes(tmp_path, monkeypatch):
    """Chapéu (a Pokémon), peça ``atras`` e quadros sem máscara: a mesma imagem, no mesmo lugar."""
    peca(tmp_path, "bone", w=90, h=80, pivo=(45, 20))
    peca(tmp_path, "atras", w=70, h=60, pivo=(27, 13), z="atras", ponto="pescoco")
    peca(tmp_path, "lenco", w=70, h=60, pivo=(27, 13), ponto="pescoco")
    a = ator(tmp_path)
    nova = a.camada_acessorio
    with monkeypatch.context() as mp:
        mp.setattr(ac.Frente, "ao_lado", classmethod(lambda cls, p: None))
        velha = ac.CamadaAcessorio(ac.Ancoras(ca.ANCORA_JSON, a.folha.quadros), nova.desenhos)
    furados = 0
    for i in range(len(a.folha.quadros)):
        an = nova.ancoras.do_indice(i)
        for id_ in ("bone", "atras", "lenco"):
            n, v = nova.pecas(i, id_), velha.pecas(i, id_)
            assert [p[1:] for p in n] == [p[1:] for p in v]
            if id_ != "atras" and an is not None and an.mascaras("cabeca" if id_ == "bone" else "pescoco"):
                furados += 1
                continue
            assert all(x[0] == y[0] for x, y in zip(n, v, strict=True))
    assert furados > 200


def test_magia_pontilha_a_peca_furada(tmp_path):
    """Entrada/saída: o pontilhado parte da peça já furada, então o braço nunca é coberto por ela."""
    peca(tmp_path, w=70, h=60, pivo=(27, 13), ponto="pescoco")
    a = ator(tmp_path)
    tocar(a, "emburrada", 10)
    a.definir_acessorio("teste")
    [(im, x, y, _z)] = a.pecas_visiveis()
    buraco = alfa(im) == 0
    assert buraco.any()
    for nivel in (1, magia.NIVEIS // 2, magia.NIVEIS):
        assert not alfa(magia.pontilhar(im, nivel, None, (x, y)))[buraco].any()
    assert not alfa(magia.branco(im))[buraco].any()


def test_sem_arquivo_ou_folha_trocada(tmp_path):
    assert ac.Frente.ao_lado(tmp_path / "condessa-ancora.json") is None
    (tmp_path / "condessa-frente.json").write_text("{")
    assert ac.Frente.ao_lado(tmp_path / "condessa-ancora.json") is None
    f = ac.Frente(ARQ)
    assert f.quadros("condessa-sheet.json", 3) == [None] * 3 and f.quadros("outra.json", 2) == [None] * 2


def _canal(folha, canal, tag):
    return [q for t, q in zip(_tags(folha), DADOS["folhas"][folha][canal], strict=True) if t == tag]


def test_transicoes_tem_mascara():
    """As transições da fogueira e o parapeito (2026-12-02): joelho, bruços, braço apoiado, punhos."""
    f = DADOS["folhas"]["fogueira"]
    for i in [*range(3, 14), 92, 93, *range(96, 100), 144, 145, 146, 150, 151, 152, 156, 166, 167, 168, 169, 170, 171]:
        assert f["quadros"][i] is not None, i
    assert all(DADOS["folhas"]["terreno"]["quadros"][:22])


def test_maos_na_frente_do_chapeu(tmp_path):
    """Os punhos erguidos (pulinho, escada, espreguiçar) furam a peça da cabeça; no idle nada a fura."""
    assert sum(q is not None for q in _canal("main", "maos", "pulinho")) == 12
    assert all(_canal("escada", "maos", "descer-escada-ciclo")) and not any(_canal("main", "maos", "idle"))
    peca(tmp_path, w=150, h=90, pivo=(75, 40))
    a = ator(tmp_path)
    tocar(a, "pulinho", 8)
    an = a.camada_acessorio.ancoras.do_indice(a.player.indice)
    [(im, x, y, _z)] = a.camada_acessorio.pecas(a.player.indice, "teste")
    q = a.folha.quadros[a.player.indice]
    m = np.pad(mascara(an, "cabeca", (q.h, q.w)), 200)[y + 200:y + 290, x + 200:x + 350]
    assert an.maos and m.sum() > 300 and np.array_equal(alfa(im) == 0, m)


def test_simbolos_e_ofuda(frente):
    """O "z" e os pontinhos furam as duas peças; o brinco existe em todo quadro de frente/perfil em pé."""
    assert any(_canal("main", "simbolos", "thinking")) and any(_canal("main", "simbolos", "dormindo"))
    assert any(_canal("fogueira", "simbolos", "dormindo-sentada")) and not any(_canal("main", "simbolos", "idle"))
    for f in ("main", "expr2", "comer", "terreno"):
        assert all(DADOS["folhas"][f]["ofuda"]), f
    an = ac.Ancora("frente", (0, 0), (0, 0), "x", frente=(1, 0, 0), ofuda=(2, 0, 0), maos=(3, 0, 0), simbolos=(4, 0, 0))
    assert [m[0] for m in an.mascaras("pescoco")] == [1, 2, 4] and [m[0] for m in an.mascaras("cabeca")] == [3, 4]
    q = np.zeros((120, 80, 4), np.uint8)
    q[30:110, 20:60] = (90, 20, 40, 255)      # o corpo
    q[10:16, 50:56] = 255                     # um "z"
    q[2:6, 10:14] = (20, 20, 20, 255)         # escuro solto não é símbolo
    m = frente.simbolos(q)
    assert m[10:16, 50:56].all() and m.sum() == 36


def test_sono_por_quadro():
    """As pontas de olhos fechados do adormecer e do acordar já são sono; cochilar e idle não."""
    anc = json.loads(ca.ANCORA_JSON.read_text())
    s = ac._sonos(anc["temas"]["fogueira"]["quadros"])
    assert all(s[46:90]) and not any(s[:46]) and all(s[141:153]) and not any(s[153:])
    m = ac._sonos(anc["quadros"])
    assert m[116:165].count(True) == 49 and not any(m[:116]) and not any(m[165:])
