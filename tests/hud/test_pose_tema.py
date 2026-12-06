"""SDD ``netrunner``: a pose de um tema inteiro (``pose_tema``), com folhas SINTÉTICAS. A ordem das partes
(ponte, passos com laço sorteado, saída antecipada, ponte), a recolor das duas camadas juntas, o neon
(``sandevistan.Rastro``) só nas tags dele, o ator (só com a roupa do jogo, no ponto da rotina; ocupado e sem
trocar de cenário no meio), o diretor (a rotina ``pc`` vira a pose; sem a roupa, sai do sorteio) e a T1
(copia e confere as folhas; mudada depois, a pose fica de fora). Relógio injetado."""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from PySide6.QtGui import QImage, QPainter
from wired import condessa_ator as ca
from wired import geometria_tema as gt
from wired import pose_tema as pt
from wired import rotinas_vida as rv
from wired import santuario
from wired import santuario_luz as luz
from wired import santuario_pecas as pc

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_inteiro_check as ic  # noqa: E402
import santuario_inteiro_sintetico as sint  # noqa: E402

W, H = 40, 60
REF = (20, 58)
#: deitar 0–1, deitada 2–3 (laço), plugar 4, plugada 5–6 (laço), desplugar 7, levantar 8–9
TAGS = (("deitar", 0, 1), ("deitada", 2, 3), ("plugar", 4, 4), ("plugada", 5, 6), ("desplugar", 7, 7),
        ("levantar", 8, 9))
N = 10
DUR = 100
POSE = {"nome": "rede", "rotina": "pc", "folha": "rede/rede.json", "por_cima": "rede/rede-por-cima.png",
        "ela_cima": "rede/rede-ela-cima.png", "roupa": "jogo-x", "rastro": ["deitar", "levantar"],
        "passos": [["deitar", 0, 0], ["deitada", 1, 1], ["plugar", 0, 0], ["plugada", 2, 2],
                   ["desplugar", 0, 0], ["levantar", 0, 0]],
        "saida": {"deitada": "levantar", "plugada": "desplugar"}}


@pytest.fixture(autouse=True)
def _limpo():
    yield
    santuario.definir_montagem(pc.PADRAO)
    santuario.definir_hora(luz.Hora())
    santuario.limpar_cache()


def gravar_folhas(pasta: Path) -> Path:
    """As três folhas (10 quadros de 40×60 na horizontal) e o json: ela é um bloco vermelho que muda de altura
    por quadro; a ela-cima, uma mecha verde nos quadros da rede; o por-cima, a frente azul translúcida."""
    d = pasta / "rede"
    d.mkdir(parents=True, exist_ok=True)
    ela = np.zeros((H, W * N, 4), np.uint8)
    cima = np.zeros_like(ela)
    frente = np.zeros_like(ela)
    for i in range(N):
        x = i * W
        ela[REF[1] - 20 - 2 * i:REF[1], x + 10:x + 30] = (200, 40, 60, 255)
        if 2 <= i <= 7:
            cima[20:24, x + 12:x + 28] = (40, 200, 60, 255)
            frente[40:58, x + 5:x + 35] = (30, 40, 220, 120)
    for arq, a in (("rede.png", ela), ("rede-ela-cima.png", cima), ("rede-por-cima.png", frente)):
        Image.fromarray(a).save(d / arq)
    meta = {"image": "rede.png", "size": {"w": W * N, "h": H},
            "frameTags": [{"name": t, "from": a, "to": b, "direction": "forward"} for t, a, b in TAGS]}
    frames = [{"frame": {"x": i * W, "y": 0, "w": W, "h": H}, "duration": DUR, "ref": list(REF)}
              for i in range(N)]
    (d / "rede.json").write_text(json.dumps({"frames": frames, "meta": meta}), encoding="utf-8")
    return pasta


@pytest.fixture
def pose(tmp_path) -> pt.PoseTema:
    gravar_folhas(tmp_path)
    (p,) = pt.ler_poses([POSE], tmp_path)
    return p


# ---------------------------------------------------------------- o tema.toml


def test_le_a_pose(pose, tmp_path):
    assert pose.folha == (tmp_path / "rede" / "rede.json").absolute() and pose.roupa == "jogo-x"
    assert pose.passos[1] == ("deitada", 1.0, 1.0) and dict(pose.saida) == {"deitada": "levantar",
                                                                             "plugada": "desplugar"}
    assert [a.name for a in pt.arquivos(pose)] == ["rede.json", "rede.png", "rede-por-cima.png",
                                                    "rede-ela-cima.png"]
    assert pt.conferir(pose) == []


@pytest.mark.parametrize("ruim", [
    {"folha": "../fora.json"}, {"folha": "a/b/c.json"}, {"folha": "rede/rede.png"}, {"rotina": ""},
    {"passos": []}, {"passos": [["deitar", 2, 1]]}, {"passos": "deitar"}, {"por_cima": "x.json"},
    {"saida": ["deitada"]},
])
def test_pose_estranha_fica_de_fora(ruim, tmp_path):
    assert pt.ler_poses([POSE | ruim], tmp_path) == ()


def test_conferir_acha_tag_que_falta(tmp_path):
    gravar_folhas(tmp_path)
    ruim = POSE | {"passos": [["deitar", 0, 0], ["sonhar", 1, 2]], "rastro": ["voar"]}
    (p,) = pt.ler_poses([ruim], tmp_path)
    erros = pt.conferir(p)
    assert any("sonhar" in e for e in erros) and any("voar" in e for e in erros)
    Image.new("RGBA", (10, 10)).save(tmp_path / "rede" / "rede-por-cima.png")
    (p,) = pt.ler_poses([POSE], tmp_path)
    assert any("ilegível" in e for e in pt.conferir(p))


# ---------------------------------------------------------------- a ordem das partes


def _linha(em: pt.EmCurso, t0: float, t1: float, passo: float = 10.0) -> list:
    out, t = [], t0
    while t <= t1:
        q = em.quadro(t)
        k = None if q is None else (q[0], q[-1]) if q[0] == "pose" else ("ponte", round(q[1], 2), q[2])
        if not out or out[-1] != k:
            out.append(k)
        t += passo
    return out


def test_ponte_passos_lacos_e_ponte(pose):
    em = pt.EmCurso(pose, pt.FolhasPose(pose), 0.0, random.Random(1))
    ponte = pt.PONTE_N * pt.PONTE_MS
    linha = _linha(em, 0.0, 10_000.0)
    assert linha[:pt.PONTE_N] == [("ponte", round((k + 1) / (pt.PONTE_N + 1), 2), 0)
                                  for k in range(pt.PONTE_N)]
    poses = [q[1] for q in linha if q is not None and q[0] == "pose"]
    # deitar, deitada 1 s (5 voltas de 200 ms, a sequência repete), plugar, plugada 2 s, desplugar, levantar
    assert poses[:2] == [0, 1] and poses[2:12] == [2, 3] * 5 and poses[12] == 4
    assert poses[13:33] == [5, 6] * 10 and poses[33:] == [7, 8, 9]
    assert linha[-1] is None and em.acabou
    fim = 2 * ponte + DUR * (2 + 10 + 1 + 20 + 1 + 2)
    em2 = pt.EmCurso(pose, pt.FolhasPose(pose), 0.0, random.Random(1))   # o tempo só anda para a frente
    assert em2.quadro(fim - 1) is not None and em2.quadro(fim + 1) is None


def test_encerrar_no_laco_sai_pela_saida(pose):
    em = pt.EmCurso(pose, pt.FolhasPose(pose), 0.0, random.Random(1))
    ponte = pt.PONTE_N * pt.PONTE_MS
    t = ponte + 2 * DUR + 3 * 2 * DUR + DUR + 4 * DUR + 50   # deitar, 3 voltas de deitada, plugar, plugada
    assert em.quadro(t) == ("pose", 5) and em.tag == "plugada"
    em.encerrar(t)
    linha = _linha(em, t, t + 5000)
    poses = [q[1] for q in linha if q is not None and q[0] == "pose"]
    assert poses == [5, 6, 7, 8, 9]        # a volta acaba, desplugar e levantar (sem a 2ª deitada)
    assert linha[-1] is None


def test_encerrar_antes_de_deitar_volta_pela_ponte(pose):
    em = pt.EmCurso(pose, pt.FolhasPose(pose), 0.0, random.Random(1))
    em.encerrar(pt.PONTE_MS + 10)
    linha = _linha(em, pt.PONTE_MS + 10, 3000)
    assert all(q is None or q[0] == "ponte" for q in linha) and linha[-1] is None


def test_encerrar_deitando_levanta_sem_plugar(pose):
    em = pt.EmCurso(pose, pt.FolhasPose(pose), 0.0, random.Random(1))
    t = pt.PONTE_N * pt.PONTE_MS + 50
    em.encerrar(t)
    poses = [q[1] for q in _linha(em, t, t + 5000) if q is not None and q[0] == "pose"]
    assert poses == [0, 1, 8, 9]


def test_prazo_e_a_troca_de_quadro(pose):
    em = pt.EmCurso(pose, pt.FolhasPose(pose), 0.0, random.Random(1))
    assert em.prazo_ms(0.0) == pt.PONTE_MS
    t = pt.PONTE_N * pt.PONTE_MS + 30
    assert em.prazo_ms(t) == pytest.approx(t + DUR - 30)


# ---------------------------------------------------------------- a recolor e o neon


def _troca_vermelho(img: QImage) -> QImage:
    """Um visual de teste: o vermelho vira roxo e o verde vira amarelo (os dois só juntos fariam sentido)."""
    a = pt._qimage_np(img).copy()
    vermelho = (a[..., 2] > 150) & (a[..., 1] < 80)
    a[vermelho, 0] = 200
    verde = (a[..., 1] > 150) & (a[..., 2] < 80)
    a[verde, 2] = 220
    return pt._np_qimage(a)


def test_recolor_das_duas_camadas_juntas(pose):
    f = pt.FolhasPose(pose)
    ela, cima = f.juntas(3, _troca_vermelho)
    e, c = pt._qimage_np(ela), pt._qimage_np(cima)
    assert (c[..., 3] > 0).sum() == 4 * 16 and (c[c[..., 3] > 0][:, 2] == 220).all()
    so = (e[..., 3] > 0) & (c[..., 3] == 0)
    assert (e[so][:, 0] == 200).all()                        # BGRA: o azul do vermelho virou roxo
    assert f.juntas(3, _troca_vermelho)[0] is ela           # guardada
    assert f.juntas(3, None)[0] is f.ela.imagem(3)          # sem visual, as cores da folha


def test_o_neon_so_no_deitar_e_no_levantar(pose):
    at = pt.Atuacao(pose, pt.FolhasPose(pose), 0.0, random.Random(1))
    ponte = pt.PONTE_N * pt.PONTE_MS
    at.tick(ponte + 10)
    assert at.rastro is None                               # o primeiro quadro: nada antes dele
    at.tick(ponte + DUR + 10)
    assert at.rastro is not None and len(at.rastro.copias) == 1 and at.rastro.copias[0].chave[-1] == 0
    at.tick(ponte + 2 * DUR + 10)                           # deitada: o neon desliga e some sozinho
    assert at.rastro is not None and at.rastro.desligou is not None
    at.tick(ponte + 2 * DUR + 2000)
    assert at.rastro is None
    t = ponte + DUR * (2 + 10 + 1 + 20 + 1) + 10            # levantar
    for dt in (-DUR, 0, DUR, 2 * DUR):
        at.tick(t + dt)
    assert at.em.quadro(t + 2 * DUR) is not None and at.rastro is not None
    assert all(c.chave[-1] in (7, 8) for c in at.rastro.copias)


def test_pinta_as_tres_camadas(pose):
    at = pt.Atuacao(pose, pt.FolhasPose(pose), 0.0, random.Random(1))
    t = pt.PONTE_N * pt.PONTE_MS + 2 * DUR + 10      # deitada (quadro 2): as três camadas
    at.tick(t)
    img = QImage(200, 200, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    area = at.pintar(p, t, 100, 150, 1, _troca_vermelho, 1, None)
    p.end()
    a = pt._qimage_np(img)
    assert area.contains(100, 150) and area.width() == W
    assert tuple(a[150 - 58 + 21, 100 - 20 + 15, :3]) == (60, 200, 220)   # a mecha recolorida, por cima
    assert a[150 - 5, 100 - 20 + 20, 0] > 100                            # o azul do por-cima na frente


def test_ponte_e_pontilhado_preso_nos_pes():
    a = np.zeros((10, 4, 4), np.uint8)
    a[..., 3] = 255
    b = np.zeros((6, 8, 4), np.uint8)
    b[..., 2] = b[..., 3] = 255
    out, ref = pt.ponte(a, (2, 9), b, (4, 5), 0.5)
    assert out.shape[:2] == (10, 8) and ref == (4, 9)
    meio = out[4:9, 2:6]
    assert 0 < (meio[..., 2] == 255).sum() < meio[..., 2].size      # metade de cada, pixel inteiro


# ---------------------------------------------------------------- o ator e o diretor


GEO = gt.ler(sint.GEOMETRIA | {"pontos": {**sint.GEOMETRIA["pontos"], "canto": [1200, "baixo"]},
                               "rotinas": {**sint.GEOMETRIA["rotinas"], "pc": "canto"}}, "t")[0]


class Relogio:
    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


@pytest.fixture
def ator(pose):
    r = Relogio()
    a = ca.CondessaAtor(diretor=False, relogio=r, geo=GEO, ancora_json=None)
    a.poses_cenario = lambda: (pose,)
    a.relogio_teste = r
    return a


def _no_canto(a):
    a._x, a._piso = a.geo.pontos["canto"]


def test_a_pose_so_com_a_roupa_e_no_ponto(ator):
    assert ator.poses() == {"pc": False}
    assert not ator.pose_pedir("pc")                 # sem a roupa do jogo
    ator._acessorio, ator._visual = "jogo-x", _troca_vermelho
    assert ator.poses() == {"pc": True}
    assert not ator.pose_pedir("pc")                 # na casa, não no canto
    _no_canto(ator)
    assert ator.pose_pedir("pc") and ator.pose_ativa and ator.ocupado and not ator.pronta_para_mudar()
    assert not ator.pose_pedir("pc") and not ator.ir("casa")


def _tick_ate_acabar(a, mono0, passo=0.05, limite=60.0):
    t = mono0
    while a.pose_ativa and t < mono0 + limite:
        t += passo
        a.relogio_teste.t = t
        a.tick(t)
    return t


def test_o_ator_pinta_a_pose_e_volta_de_pe(ator):
    ator._acessorio, ator._visual = "jogo-x", _troca_vermelho
    _no_canto(ator)
    assert ator.pose_pedir("pc")
    img = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
    for t in (100.05, 100.4, 100.6):
        ator.relogio_teste.t = t
        ator.tick(t)
        img.fill(0)
        p = QPainter(img)
        p.scale(2560 / 1920, 2560 / 1920)
        ator.paint(p, t)
        p.end()
        assert ator._rect_sujo().contains(ator._x, GEO.pisos["baixo"] - 1)
    fim = _tick_ate_acabar(ator, 100.6)
    assert not ator.pose_ativa and fim < 110 and ator.player.loop_final == "idle"


def test_tirar_a_roupa_no_meio_levanta(ator):
    ator._acessorio, ator._visual = "jogo-x", _troca_vermelho
    _no_canto(ator)
    assert ator.pose_pedir("pc")
    ator.relogio_teste.t = 100.6
    ator.tick(100.6)
    ator._acessorio = None
    fim = _tick_ate_acabar(ator, 100.6)
    assert not ator.pose_ativa and fim < 104                 # sem esperar o laço de 2 s da plugada


def test_o_pedido_de_frente_encerra_a_pose(ator):
    ator._acessorio, ator._visual = "jogo-x", _troca_vermelho
    _no_canto(ator)
    assert ator.pose_pedir("pc")
    ator.aplicar([("loop", "idle")])
    assert ator._pose.em.encerrando


def _ctx(**kw):
    return rv.Contexto(random.Random(1), {"pc": "canto"}, "casa", frozenset({"pc", "andar"}),
                       frozenset({"canto", "casa"}), tema=True, **kw)


def test_a_rotina_pc_vira_a_pose():
    passos = rv.pc(_ctx(poses={"pc": True}))
    assert passos == [("ir", "canto"), ("bloco", "casa"), ("pose", "pc"), ("marca", "casa"), ("ir", "casa")]
    assert rv.pc(_ctx())[0] == ("ir", "canto") and ("pose", "pc") not in rv.pc(_ctx())
    pc_ = next(a for a in rv.ACOES if a.nome == "pc")
    assert pc_.cabe(_ctx(poses={"pc": True})) and pc_.cabe(_ctx())
    assert not pc_.cabe(_ctx(poses={"pc": False}))          # a pose do tema sem a roupa: sai do sorteio


def test_o_diretor_espera_a_pose_e_pede_o_fim(ator):
    from wired.diretor import Diretor

    ator._acessorio, ator._visual = "jogo-x", _troca_vermelho
    _no_canto(ator)
    d = Diretor(rng=random.Random(1), rotinas=ator.rotinas_disponiveis(), geo=GEO, hora=lambda: 12 * 60)
    d.corpo = ator
    d._rotina, d._rotina_nome = [("pose", "pc"), ("marca", "casa")], "pc"
    assert d._passo_rotina(100.0, False, "canto", frozenset()) == []
    assert ator.pose_ativa and d._rotina[0] == ("pose", "pc")
    assert d._passo_rotina(100.5, True, "canto", frozenset()) == []      # ocupado: espera
    d._sair_ja = True
    assert d._passo_rotina(101.0, True, "canto", frozenset()) == [("pose_fim",)]
    ator._pose = None
    d._passo_rotina(101.5, False, "canto", frozenset())
    assert not d._rotina or d._rotina[0][0] != "pose"


# ---------------------------------------------------------------- a T1 e a montagem


def _origem(tmp_path) -> Path:
    o = sint.gravar(tmp_path / "o")
    gravar_folhas(o / "cenario")
    t = (o / "tema.toml").read_text(encoding="utf-8").replace('pc = ""', 'pc = "casa"')

    def v(x):
        return json.dumps(x) if not isinstance(x, dict) else "{" + ", ".join(
            f"{k} = {v(i)}" for k, i in x.items()) + "}"

    pose = "\n[[cenario.pose]]\n" + "".join(f"{k} = {v(i)}\n" for k, i in POSE.items())
    t = t.replace("\n[geometria]", pose + "\n[geometria]", 1)
    (o / "tema.toml").write_text(t, encoding="utf-8")
    return o


def test_a_t1_copia_e_confere_a_pose(tmp_path):
    import santuario_pecas_tema as t1

    o = _origem(tmp_path)
    destino = tmp_path / "temas"
    assert t1.main([str(o), "--nome", sint.NOME, "--destino", str(destino), "--instalar"]) in (0, 1)
    pasta = destino / sint.NOME
    assert (pasta / "rede" / "rede-ela-cima.png").is_file()
    conf = json.loads((pasta / "conferencia.json").read_text(encoding="utf-8"))
    assert set(conf["cenario"]["poses"]["rede"]) == {"rede.json", "rede.png", "rede-por-cima.png",
                                                     "rede-ela-cima.png"}
    m = pc.resolver(pc.ConfigPecas(sint.NOME), [destino])
    assert m.inteiro and [p.nome for p in m.poses] == ["rede"] and m.poses[0].folha.is_file()
    f = pasta / "rede" / "rede-por-cima.png"
    f.write_bytes(f.read_bytes() + b"\0")
    santuario.limpar_cache()
    assert pc.resolver(pc.ConfigPecas(sint.NOME), [destino]).poses == ()


def test_a_conferencia_acha_a_pose_ruim(tmp_path):
    import tomllib

    o = _origem(tmp_path)
    tab = tomllib.loads((o / "tema.toml").read_text(encoding="utf-8"))
    est = sint._estrutura()
    x, y, w, h = sint.POR_CIMA
    pcima = {"cima": (est[y:y + h, x:x + w], x, y)}
    r, _ = ic.conferir(sint.NOME, tab, est, {}, pcima, [], elementos=o / "cenario")
    assert not any("pose" in m for m in r.motivos), r.motivos
    tab["cenario"]["pose"][0]["rotina"] = "petala"
    r, _ = ic.conferir(sint.NOME, tab, est, {}, pcima, [], elementos=o / "cenario")
    assert any("pose rede" in m and "rotina" in m for m in r.motivos)
