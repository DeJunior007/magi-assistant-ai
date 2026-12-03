"""O onigiri novo (folha ``comer2``): a rotina, a pressa, o de sempre sem a folha e, com ela instalada, o
encaixe, as âncoras, a máscara e as cores. A folha dos primeiros testes é sintética."""

from __future__ import annotations

import json
import random
import shutil

import numpy as np
import pytest
from PIL import Image
from wired import acessorio_camada as ac
from wired import condessa_ator as ca
from wired import rotinas_vida as rv
from wired import visual_pokebola as vp
from wired import visual_recolor as vr
from wired.diretor import Diretor
from wired.geometria import SANTUARIO

N, MS = 117, 90
REAL = ca.FOLHA_DIR / "comer2" / "comer2-sheet.json"
com_folha = pytest.mark.skipif(not REAL.exists(), reason="a folha comer2 não está instalada")


def _idle7() -> np.ndarray:
    d = json.loads(ca.FOLHA_JSON.read_text())
    t = next(t for t in d["meta"]["frameTags"] if t["name"] == "idle")
    r = d["frames"][t["from"] + 7]["frame"]
    im = np.array(Image.open(ca.FOLHA_DIR / d["meta"]["image"]).convert("RGBA"))
    return im[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]].copy()


@pytest.fixture(scope="module")
def sem(tmp_path_factory):
    """As folhas do repositório sem a ``comer2``."""
    d = tmp_path_factory.mktemp("sem") / "condessa"
    shutil.copytree(ca.FOLHA_DIR, d, ignore=shutil.ignore_patterns("comer2", "assentos"))
    return d / "condessa-sheet.json"


@pytest.fixture(scope="module")
def com(tmp_path_factory, sem):
    """As mesmas com uma ``comer2`` sintética: o 1º e o último quadro são o idle 7, nenhum outro se repete."""
    d = tmp_path_factory.mktemp("com") / "condessa"
    shutil.copytree(sem.parent, d)
    (d / "comer2").mkdir()
    q = _idle7()
    h, w = q.shape[:2]
    im, frames = np.zeros((h, w * N, 4), np.uint8), []
    for i in range(N):
        im[:, i * w:(i + 1) * w] = q
        if 0 < i < N - 1:
            im[130:140, i * w + 70:i * w + 80] = (255, i, 0, 255)
        frames.append({"frame": {"x": i * w, "y": 0, "w": w, "h": h}, "duration": MS, "ref": [79, 255]})
    Image.fromarray(im).save(d / "comer2" / "comer2-sheet.png")
    meta = {"image": "comer2-sheet.png", "frameTags": [{"name": "comer-onigiri", "from": 0, "to": N - 1}]}
    (d / "comer2" / "comer2-sheet.json").write_text(json.dumps({"frames": frames, "meta": meta}))
    return d / "condessa-sheet.json"


class Cena:
    def __init__(self, folha, semente=3):
        self.t = 0.0
        self.a = ca.CondessaAtor(folha, relogio=lambda: 0.0, diretor=False, geo=SANTUARIO, ancora_json=None)
        self.d = Diretor(rng=random.Random(semente), rotinas=self.a.rotinas_disponiveis(),
                         hora=lambda: 12 * 60, geo=SANTUARIO)
        self.d.atividade = lambda: "acordada"
        self.a.diretor = self.d
        self.quadros: list[tuple[str, int]] = []
        self.rodar(0.02)
        self.d._prox_rotina = self.d._prox_gesto = self.d._prox_piscada = 1e9

    def rodar(self, s, parar=None, dt=0.01) -> bool:
        fim = self.t + s
        while self.t < fim:
            self.a.tick(self.t)
            c = self.a.player._clipe
            if not self.quadros or self.quadros[-1] != (c.tag, c.pos):
                self.quadros.append((c.tag, c.pos))
            if parar is not None and parar(self):
                return True
            self.t += dt
        return False

    @property
    def tags(self) -> list[str]:
        return [t for i, (t, _) in enumerate(self.quadros) if i == 0 or self.quadros[i - 1][0] != t]


def test_rotina_do_idle_ao_idle(com):
    c = Cena(com)
    assert {"onigiri", rv.ONIGIRI} <= c.d.rotinas
    c.d.iniciar_rotina("onigiri")
    assert c.rodar(30, lambda c: c.d.rotina is None and not c.a.ocupado)
    assert c.tags == ["idle", rv.ONIGIRI, "idle"]
    pos = [p for t, p in c.quadros if t == rv.ONIGIRI]
    assert pos == list(range(N))                                   # inteira, sem pular quadro
    i = c.quadros.index((rv.ONIGIRI, 0))
    assert c.quadros[i - 1] == ("idle", 6) and c.quadros[i + N] == ("idle", 8)   # no lugar do idle 7
    assert c.a.lugar == "casa"


def test_sem_a_folha_o_onigiri_de_sempre(sem):
    c = Cena(sem)
    assert "onigiri" in c.d.rotinas and rv.ONIGIRI not in c.d.rotinas and rv.ONIGIRI not in c.a.player.regras
    c.d.iniciar_rotina("onigiri")
    assert c.rodar(40, lambda c: c.d.rotina is None and not c.a.ocupado)
    assert c.tags == ["idle", "virar", "idle-virada", "comer:onigiri", "idle-virada", "desvirar", "idle"]


def test_o_cha_continua_o_mesmo(com, sem):
    a, b = (ca.CondessaAtor(f, diretor=False, geo=SANTUARIO, ancora_json=None) for f in (com, sem))
    assert a.player.regras["comer:cha"] == b.player.regras["comer:cha"]
    assert len(a.folha.tags["comer:cha"].sequencia()) == len(b.folha.tags["comer:cha"].sequencia())


def test_a_tela_pixel_nao_muda(com, monkeypatch):
    monkeypatch.setattr(ca, "PONTES_DISSOLVE", False)
    r = ca.CondessaAtor(com, diretor=False, ancora_json=None).rotinas_disponiveis()
    assert not r & ca.ROTINAS_COM_DISSOLVE


@pytest.mark.parametrize("folha", ["sintetica", pytest.param("real", marks=com_folha)])
def test_conversa_no_meio_chega_ao_idle_em_3_s(com, folha):
    """(R6) A fala em qualquer quadro: ela corre para o lado mais curto, um quadro de cada vez."""
    c = Cena(com if folha == "sintetica" else ca.FOLHA_JSON)
    pior = 0.0
    for pos in range(0, N, 4):
        c.d.estado("sleeping")
        c.d.fala(False)
        c.d._iniciado, c.d._guarda_ate = True, c.t
        c.a.player.limpar_fila()
        c.a.player.tocar(rv.ONIGIRI, c.t * 1000, loop=False, pos=pos, destino="idle")
        c.d._rotina_nome, c.d._rotina, c.d._passo_ini = "onigiri", [("ficar", (1.0, 1.0), [])], None
        c.quadros.clear()
        t0 = c.t
        c.d.estado("speaking")
        c.d.fala(True)
        assert c.rodar(12, lambda c: c.a.player.tag == "idle"), pos
        pior = max(pior, c.t - t0)
        seq = [p for t, p in c.quadros if t == rv.ONIGIRI]
        assert seq == (list(range(pos, -1, -1)) if pos < N / 2 else list(range(pos, N))), pos
        c.rodar(0.5)
    assert pior <= 3.0, pior


def test_apressar_so_mexe_em_quem_corre(com):
    """Uma expressão (sem ``corre``) e o loop continuam no ritmo deles."""
    p = Cena(com).a.player
    for tag, loop in (("happy", False), ("idle", True)):
        p.tocar(tag, 0.0, loop=loop, destino="idle")
        antes = p.proximo_ms()
        p.apressar()
        assert p.proximo_ms() == antes, tag
    p.tocar(rv.ONIGIRI, 0.0, loop=False, pos=60, destino="idle")
    p.apressar()
    assert p.proximo_ms() == ca.CORRE_ACAO_MS
    p.tocar(rv.ONIGIRI, 0.0, loop=False, pos=60, destino="idle")   # a próxima vez, no tempo dela
    assert p.proximo_ms() == MS


# ------------------------------------------------------------------ a folha de verdade


@pytest.fixture(scope="module")
def real():
    d = json.loads(REAL.read_text())
    im = np.array(Image.open(REAL.parent / d["meta"]["image"]).convert("RGBA"))
    fr = [f["frame"] for f in d["frames"]]
    return d, [im[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]] for r in fr]


@pytest.fixture(scope="module")
def ancoras():
    return json.loads(ca.ANCORA_JSON.read_text())["temas"]["comer2"]["quadros"]


@com_folha
def test_comeca_e_acaba_no_idle_7_no_mesmo_lugar(real):
    d, qs = real
    assert len(qs) == N and d["frames"][0]["ref"] == d["frames"][-1]["ref"]
    a = ca.CondessaAtor(diretor=False, ancora_json=None)
    t = {n: tg.sequencia() for n, tg in a.folha.tags.items()}
    ref = a.folha.quadros[t["idle"][7]].ref
    for i in (t[rv.ONIGIRI][0], t[rv.ONIGIRI][-1]):
        assert a.quadros.chaves[i] == a.quadros.chaves[t["idle"][7]] and a.folha.quadros[i].ref == ref


@com_folha
def test_corpo_nao_pula_de_um_quadro_ao_outro(real):
    """Os pés não saem do lugar e o alto da cabeça anda no máximo 2 px por quadro."""
    _d, qs = real
    pes = {q[230:].tobytes() for q in qs}
    topo = [int(np.flatnonzero((q[..., 3] > 0).any(1))[0]) for q in qs]
    assert len(pes) == 1
    assert max(abs(a - b) for a, b in zip(topo, topo[1:], strict=False)) <= 2


@com_folha
def test_ancora_segue_o_roteiro(real, ancoras):
    """A cabeça anda com o ``dy`` e o pescoço com o ``dy_tronco``: o chapéu inclina e o lenço não."""
    rot = real[0]["meta"]["magi"]["roteiro"]
    cab, pes = ancoras[0]["cabeca"], ancoras[0]["pescoco"]
    for a, r in zip(ancoras, rot, strict=True):
        assert a["vista"] == "frente" and a["fonte"] == "roteiro"
        assert a["cabeca"] == [cab[0], cab[1] + r["dy"]] and a["pescoco"] == [pes[0], pes[1] + r["dy_tronco"]]
    assert {r["dy"] for r in rot} != {r["dy_tronco"] for r in rot}


@com_folha
def test_mascara_e_a_exportada_com_a_folha(real):
    d, qs = real
    f = json.loads(ca.ANCORA_JSON.with_name("condessa-frente.json").read_text())
    atlas = np.asarray(Image.open(ca.ANCORA_JSON.with_name("condessa-frente.png")).convert("L")) > 0
    px = np.array(Image.open(REAL.with_name("comer2-sheet-frente.png")).convert("RGBA"))
    for canal, amarelo in (("quadros", False), ("simbolos", True)):
        lista = f["folhas"]["comer2"][canal]
        assert any(lista) and lista[0] is None and lista[-1] is None
        for q, fr, m in zip(qs, d["frames"], lista, strict=True):
            r = fr["frame"]
            p = px[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]]
            certo = (p[..., 3] > 0) & ((p[..., 2] == 0) == amarelo) & (q[..., 3] > 0)
            tem = np.zeros_like(certo)
            if m:
                x, y, w, h = f["mascaras"][m[0]]
                tem[m[2]:m[2] + h, m[1]:m[1] + w] = atlas[y:y + h, x:x + w]
            assert np.array_equal(tem, certo)


@com_folha
def test_lenco_fica_atras_do_onigiri(tmp_path):
    """Uma peça no pescoço não cobre o onigiri nem as mãos; no começo ela está inteira."""
    (tmp_path / "pano").mkdir()
    Image.new("RGBA", (60, 60), (40, 200, 90, 255)).save(tmp_path / "pano" / "frente.png")
    (tmp_path / "pano" / "acessorio.json").write_text(json.dumps(
        {"id": "pano", "ponto": "pescoco", "vistas": {"frente": {"pivo": [30, 5]}}}))
    c = ca.CondessaAtor(diretor=False, desenhos=ac.Desenhos([tmp_path])).camada_acessorio
    t0 = ca._carregar(str(ca.FOLHA_JSON)).folha.tags[rv.ONIGIRI].de

    def area(i):
        return sum(int((ac._alfa(im) > 0).sum()) for im, *_ in c.pecas(t0 + i, "pano"))
    assert area(0) == 3600 and area(30) < 2600 and area(116) == 3600


@com_folha
@pytest.mark.parametrize("visual", sorted(vr.VISUAIS))
def test_recolorir_nao_mexe_no_onigiri_nem_no_alfa(real, visual):
    """O arroz branco e a alga do onigiri ficam das cores deles em todos os visuais."""
    _d, qs = real
    for i in (19, 30, 42, 66):
        a = qs[i]
        out = vr.recolorir(a, vr.VISUAIS[visual], visual)
        assert np.array_equal(out[..., 3], a[..., 3])
        arroz = np.zeros(a.shape[:2], bool)
        arroz[95:150, 40:100] = (a[95:150, 40:100, :3].min(-1) >= 225)
        assert arroz.sum() > 60 and (out[arroz] != a[arroz]).any(-1).mean() < 0.02, (visual, i)


@com_folha
def test_boca_aberta_e_olho_arregalado_nao_ganham_cor_de_cabelo(real):
    """No Witcher, a boca aberta fica da cor dela e a íris inteira vira a do bruxo (sem cinza nem vinho)."""
    _d, qs = real
    v = vr.VISUAIS["witcher"]
    prata = [vr._h(c) for c in v["cabelo"]]
    for i in (37, 42, 60, 72):
        a, out = qs[i], vr.recolorir(qs[i], v, "witcher")
        boca = np.zeros(a.shape[:2], bool)
        boca[84:94, 60:73] = (a[84:94, 60:73, :3] != vr._h("cba079")).any(-1)
        assert boca.sum() > 60 and (out[boca] == a[boca]).all(), i
    for i in (42, 84, 108):
        out = vr.recolorir(qs[i], v, "witcher")[72:79, 78:85, :3]
        assert not any((out == c).all(-1).any() for c in prata if c not in map(vr._h, v["olho"])), i


@com_folha
def test_pochita_vira_bola_em_todos_os_quadros(real):
    _d, qs = real
    areas = {int(r[0].sum()) if (r := vp.achar_pochita(q)) is not None else 0 for q in qs}
    assert len(areas) == 1 and areas != {0}
