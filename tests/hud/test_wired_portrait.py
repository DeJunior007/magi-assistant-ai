"""Retrato em camadas da Condessa: arte sintética (quadrados coloridos) num diretório temporário."""

from __future__ import annotations

import random
from pathlib import Path

import pytest
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from wired.mascot import BLINK_LEN, Mascot
from wired.portrait import Portrait, PortraitAssets, make_mascot, missing

SIZE = 64
# camada -> (cor, retângulo x, y, w, h no canvas 64×64)
LAYERS = {
    "base.png": ("#404040", (0, 0, 64, 64)),
    "eyes/open.png": ("#00ff00", (16, 16, 32, 8)),
    "eyes/half.png": ("#008800", (16, 16, 32, 8)),
    "eyes/closed.png": ("#0000ff", (16, 16, 32, 8)),
    "mouth/closed.png": ("#ff0000", (24, 44, 16, 6)),
    "mouth/small.png": ("#ff8800", (24, 44, 16, 6)),
    "mouth/open.png": ("#ffff00", (24, 44, 16, 6)),
    "mouth/happy.png": ("#ff00ff", (24, 44, 16, 6)),
    "extra/sleeping.png": ("#ffffff", (52, 2, 8, 8)),
}


def write(folder: Path, layers=LAYERS, toml: str = "breath_px = 0\n") -> Path:
    for rel, (c, (x, y, w, h)) in layers.items():
        img = QImage(SIZE, SIZE, QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.fillRect(x, y, w, h, QColor(c))
        p.end()
        (folder / rel).parent.mkdir(parents=True, exist_ok=True)
        assert img.save(str(folder / rel))
    (folder / "portrait.toml").write_text(toml)
    return folder


def render(m: Mascot, now: float) -> QImage:
    img = QImage(SIZE, SIZE, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.black)
    p = QPainter(img)
    m.paint(p, QRectF(0, 0, SIZE, SIZE), "#b392f0", now)
    p.end()
    return img


def at(img: QImage, x: int, y: int) -> str:
    return QColor(img.pixel(x, y)).name()


def test_faltando_cai_no_mascote_vetorial(tmp_path):
    assert set(missing(tmp_path)) == {"base.png", "eyes/open.png", "eyes/closed.png", "mouth/closed.png",
                                      "mouth/open.png"}
    m = make_mascot("sleeping", tmp_path)
    assert type(m) is Mascot


def test_camadas_por_estado(tmp_path):
    m = make_mascot("listening", write(tmp_path))
    assert isinstance(m, Portrait)
    m._blink_at = 100.0
    img = render(m, 1.0)
    assert at(img, 32, 20) == "#00ff00" and at(img, 32, 47) == "#ff0000" and at(img, 4, 4) == "#404040"
    # piscada: meio, fechado, meio
    assert m.eye_frame(100.0 + BLINK_LEN * 0.1) == "half"
    assert at(render(m, 100.0 + BLINK_LEN * 0.5), 32, 20) == "#0000ff"
    # fala: boca pelo nível
    m.set_expression("speaking")
    for level, c in ((0.0, "#ff0000"), (0.3, "#ff8800"), (0.9, "#ffff00")):
        m.set_level(level)
        assert at(render(m, 1.0), 32, 47) == c
    # boca parada da expressão
    m.set_expression("happy")
    assert at(render(m, 1.0), 32, 47) == "#ff00ff"
    # dormindo: olhos fechados e o "zz" por cima
    m.set_expression("sleeping")
    img = render(m, 1.0)
    assert at(img, 32, 20) == "#0000ff" and at(img, 55, 5) == "#ffffff"


def test_meio_fechado_opcional_e_olhar(tmp_path):
    layers = {k: v for k, v in LAYERS.items() if k != "eyes/half.png"}
    assets = PortraitAssets(write(tmp_path, layers, "breath_px = 0\ngaze_px = 8\n"))
    m = Portrait(assets, "listening", rng=random.Random(1), now=0.0)
    assert assets.eyes("listening", "half") is assets.layer("eyes/closed.png")
    m._glance_end, m._glance_dir = 1e9, 1
    img = render(m, 1.0)
    assert at(img, 18, 20) == "#404040" and at(img, 52, 20) == "#00ff00"  # olhos 8 px à direita


def test_respira_acordada_e_para_dormindo(tmp_path):
    m = Portrait(PortraitAssets(write(tmp_path, toml="breath_px = 3\nbreath_period = 4\n")), "listening",
                 rng=random.Random(2), now=0.0)
    assert {m.breath(t / 10) for t in range(40)} >= {-3, 3}
    redraw, nxt = m.tick(0.5)
    assert redraw and nxt <= 0.5 + 1 / 8 + 1e-6
    m.set_expression("sleeping")
    assert m.breath(1.0) == 0
    m.tick(10.0)
    assert m.tick(10.5) == (False, 14.0)  # dormindo: 1 redesenho a cada 4 s (R17.4)


@pytest.mark.parametrize("fit", ["contain", "cover"])
def test_encaixe(tmp_path, fit):
    m = Portrait(PortraitAssets(write(tmp_path, toml=f'fit = "{fit}"\nbreath_px = 0\n')), "listening")
    r = m.target(QRectF(0, 18, 64, 28))
    if fit == "contain":  # inteiro e centrado
        assert (r.left(), r.top(), r.width(), r.height()) == (18.0, 18.0, 28.0, 28.0)
    else:  # preenche a largura e corta em cima/embaixo
        assert (r.left(), r.width(), r.height()) == (0.0, 64.0, 64.0)


def write_frames(folder: Path, n: int = 16) -> Path:
    from wired.portrait import FrameAssets  # noqa: F401 - garante o import do módulo

    (folder / "frames").mkdir(parents=True)
    for k in range(1, n + 1):
        img = QImage(32, 32, QImage.Format.Format_ARGB32)
        img.fill(QColor(k * 10, 0, 0))
        assert img.save(str(folder / "frames" / f"{k:02d}.png"))
    (folder / "portrait.toml").write_text(
        'mode = "frames"\n[frames]\nsleeping = 12\nlistening = 1\nthinking = 15\nhappy = 3\n'
        "[speaking]\nclosed = 2\nopen = 3\n[idle]\nglances = [5, 6]\n"
    )
    return folder


def test_quadros_por_estado_fala_e_noite(tmp_path):
    from wired.portrait import FramePortrait

    hour = [14]
    m = make_mascot("listening", write_frames(tmp_path))
    assert isinstance(m, FramePortrait) and m.TALL
    m.hour = lambda: hour[0]
    m._idle_at = 1e9
    assert m.frame_number(1.0) == 1
    m.set_expression("thinking")
    assert m.frame_number(1.0) == 15
    m.set_expression("alert")  # sem quadro próprio: neutra
    assert m.frame_number(1.0) == 1
    m.set_expression("speaking")
    m.set_level(0.05)
    assert m.frame_number(1.0) == 2
    m.set_level(0.8)
    assert m.frame_number(1.0) == 3
    m.set_expression("sleeping")
    assert m.frame_number(1.0) == 1  # de dia, dormindo = neutra
    hour[0] = 23
    assert m.frame_number(1.0) == 12  # à noite, cara de sono
    img = render(m, 1.0)
    assert QColor(img.pixel(32, 32)).red() == 120  # quadro 12 desenhado


def test_olhares_quando_parada(tmp_path):
    m = make_mascot("listening", write_frames(tmp_path))
    m._idle_at = 10.0
    assert m.frame_number(5.0) == 1
    assert m.frame_number(10.5) in (5, 6)  # olhando para um lado
    assert m.frame_number(m._idle_end + 0.01) == 1  # volta
    m.set_expression("speaking")
    assert m.frame_number(m._idle_at + 0.1) in (2, 3)  # falando não olha para os lados


def write_parts(folder: Path) -> Path:
    files = ["parts/head.png", "parts/body.png", "parts/back.png", "eyes/B1.png", "eyes/B2.png",
             "eyes/B3.png",
             "eyes/B4.png", "eyes/B14.png", "eyes/F1.png", "mouth/C1.png", "mouth/C2.png", "mouth/C3.png",
             "mouth/C6.png"]
    for rel in files:
        (folder / rel).parent.mkdir(parents=True, exist_ok=True)
        img = QImage(16, 16, QImage.Format.Format_ARGB32)
        img.fill(QColor(200, 100, 100))
        assert img.save(str(folder / rel))
    (folder / "portrait.toml").write_text(
        'mode = "parts"\n[states]\n'
        'listening = { eyes = "B1", mouth = "C1", blink = ["B2", "B3"] }\n'
        'happy = { eyes = "B4", mouth = "C6", blink = ["B4", "B4"] }\n'
        'sleeping = { eyes = "B14", mouth = "C1", blink = ["B15", "B15"] }\n'
        '[speech]\nmouths = ["C1", "C2", "C3"]\n[gaze]\nleft = { eyes = "F1", dx = -6, dy = 0 }\n'
    )
    return folder


def test_partes_olhos_boca_e_noite(tmp_path):
    from wired.portrait import PartsPortrait

    hour = [12]
    m = make_mascot("listening", write_parts(tmp_path))
    assert isinstance(m, PartsPortrait) and m.TALL
    m.hour = lambda: hour[0]
    m._blink_at, m._gaze_at = 100.0, 1e9
    assert (m.eyes_id(1.0), m.mouth_id()) == ("B1", "C1")
    assert m.eyes_id(100.0 + BLINK_LEN * 0.1) == "B2" and m.eyes_id(100.0 + BLINK_LEN * 0.5) == "B3"
    m.set_expression("speaking")
    m.set_level(0.3)
    assert m.mouth_id(10.0) == "C2"  # fala normal: entreaberta
    m.set_level(0.9)
    assert m.mouth_id(10.03) == "C2"  # segura a boca por 70 ms (sem piscar)
    assert m.mouth_id(10.1) == "C3"  # aberta só no pico
    m.set_expression("sleeping")
    assert m.eyes_id(1.0) == "B1"  # de dia, dormindo = parada e respirando
    hour[0] = 23
    assert m.eyes_id(1.0) == "B14"  # à noite; sem B15 ainda, usa a sonolenta
    assert m.tick(5.0)[0] and render(m, 5.0) is not None


def test_partes_olhar_move_a_cabeca(tmp_path):
    m = make_mascot("sleeping", write_parts(tmp_path))  # parada de dia (ouvindo, o olhar fica fixo)
    m.hour = lambda: 12
    m._blink_at, m._gaze_at = 1e9, 0.0
    for i in range(40):
        m.tick(1.0 + i)
        m._gaze_end = 1e9
    assert m.eyes_id(50.0) == "F1" and m._head[0] < -5  # olhou para a esquerda e a cabeça foi junto


def test_partes_ritmo_adaptativo(tmp_path):
    from wired.portrait import PARTS_FPS, PARTS_FPS_IDLE, PARTS_FPS_SLEEP, PartsAssets, PartsPortrait
    write_parts(tmp_path)
    m = PartsPortrait(PartsAssets(tmp_path), "sleeping")
    m.hour = lambda: 14
    m._blink_at = 1e9
    _, nxt = m.tick(100.0)
    assert nxt - 100.0 == pytest.approx(1 / PARTS_FPS_IDLE)  # parada de dia: 40 fps, nada de 6
    m.set_expression("speaking")
    m._last_tick = -1e9
    _, nxt = m.tick(150.0)
    assert nxt - 150.0 == pytest.approx(1 / PARTS_FPS)  # falando: 60
    m.set_expression("sleeping")
    m.hour = lambda: 2
    m._last_tick = -1e9
    _, nxt = m.tick(200.0)
    assert nxt - 200.0 == pytest.approx(1 / PARTS_FPS_SLEEP)  # dormindo à noite: 6


def test_partes_reacao_olha_e_muda_o_fundo(tmp_path):
    from wired.portrait import MOOD_COLORS, PartsAssets, PartsPortrait
    from wired.reactions import REACTIONS

    write_parts(tmp_path)
    m = PartsPortrait(PartsAssets(tmp_path), "sleeping", now=0.0)  # parada de dia
    m.hour = lambda: 14
    m.react(REACTIONS["hot"], 5.0)
    assert m.eyes_id(1.0) == "F1"  # olha para o MAGI system (à esquerda)
    assert m.mood(1.0) == "stress"
    for k in range(120):
        m.tick(1.0 + k / 60)
    assert m.tint().red() > 200  # o fundo foi para o vermelho
    assert m.mood(6.0) == "calm"  # acabou a reação
    m.set_expression("speaking")
    m.set_level(1.0)
    for k in range(30):
        m.tick(10.0 + k / 60)
    assert m._env > 0.9  # a voz expande o fundo
    assert MOOD_COLORS["calm"] is None


def test_partes_pensando_e_pausa_na_fala(tmp_path):
    from wired.portrait import PONDER_AFTER, PartsAssets, PartsPortrait

    write_parts(tmp_path)
    for extra in ("eyes/B13.png", "eyes/F6.png"):
        img = QImage(16, 16, QImage.Format.Format_ARGB32)
        img.fill(QColor(200, 100, 100))
        assert img.save(str(tmp_path / extra))
    m = PartsPortrait(PartsAssets(tmp_path), "thinking", now=0.0)
    m.hour = lambda: 14
    m._blink_at = 1e9  # sem piscada no meio do teste
    seen = {m.eyes_id(t / 10) for t in range(0, 120)}
    assert {"B13", "F6", "F1"} <= seen  # o olhar vaga (só entre os olhares com arte)
    assert m.mood(1.0) == "focus"
    m.set_expression("speaking")
    m.set_level(0.6)
    m.tick(10.0)
    assert not m.thinking(10.0) and m.mouth_id(10.0) != "C1"
    m.set_level(0.0)
    assert not m.thinking(10.0 + PONDER_AFTER / 2)  # pausa curta entre frases: segue falando
    assert m.thinking(10.0 + PONDER_AFTER + 0.1)  # silêncio longo: esperando a ferramenta
    assert m.mouth_id(10.0 + PONDER_AFTER + 0.1) == "C1"


def test_partes_olhar_livre_e_boca_por_silaba(tmp_path):
    from wired.portrait import PartsAssets, PartsPortrait

    write_parts(tmp_path)
    for rel in ("parts/iris.png", "parts/eye_open.png", "eyes/O1.png", "mouth/V1.png", "mouth/V3.png"):
        img = QImage(16, 16, QImage.Format.Format_ARGB32)
        img.fill(QColor(200, 100, 100))
        assert img.save(str(tmp_path / rel))
    a = PartsAssets(tmp_path)
    assert a.live_eyes and a.shapes  # com O1 e V*, o motor liga o olhar livre e as bocas novas
    m = PartsPortrait(a, "listening", now=0.0)
    m.hour = lambda: 14
    m._blink_at = 1e9
    m._eye_target = lambda now: "F1"
    for k in range(60):
        m.tick(k / 60)
    eyes = m.eyes_id(1.0)
    assert eyes.startswith("live:") and int(eyes.split(":")[1]) < -4  # íris foi para a esquerda
    m.set_expression("speaking")
    shapes = set()
    for k in range(240):  # volume subindo e descendo: cada sílaba troca o formato da boca
        t = 2.0 + k / 60
        m.set_level(0.85 if (k // 8) % 2 else 0.05)
        m.tick(t)
        shapes.add(m.mouth_id(t))
    assert {"V1", "V3"} & shapes and "C3" in shapes


def test_partes_na_gpu_ou_cai_para_cpu(tmp_path, monkeypatch):
    from PySide6.QtCore import QRectF
    from wired.portrait import PartsAssets, PartsPortrait

    write_parts(tmp_path)
    monkeypatch.setenv("MAGI_PORTRAIT_RENDERER", "gl")
    m = PartsPortrait(PartsAssets(tmp_path), "listening", now=0.0)
    m.hour = lambda: 14
    assert m._gl is not None
    img = QImage(200, 200, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(QColor("black"))
    for k in range(3):
        m.tick(k / 60)
        p = QPainter(img)
        m.paint(p, QRectF(0, 0, 200, 200), "#b4a0e6", k / 60)
        p.end()
    # com OpenGL o retrato sai da GPU; sem (testes sem tela), cai para a CPU sem quebrar
    if m._gl is None:
        pytest.skip("OpenGL indisponível aqui: caiu para a CPU, como deveria")
    assert m._gl.ok


def test_partes_ouvindo_acorda_e_fica_atenta(tmp_path):
    from wired.portrait import LISTEN_LEAN, PARTS_FPS, PartsAssets, PartsPortrait
    from wired.reactions import REACTIONS

    write_parts(tmp_path)
    m = PartsPortrait(PartsAssets(tmp_path), "sleeping", now=0.0)
    m.hour = lambda: 14
    m._blink_at, m._gaze_at = 1e9, 0.0
    m.tick(1.0)
    m.set_expression("listening")  # ativou: pisca já
    assert m.blinking(1.0 + 0.05) and m.eyes_id(1.0 + 0.05) in ("B2", "B3")
    m.react(REACTIONS["hot"], 50.0)  # reação do HUD por cima: ignorada enquanto ouve
    for k in range(240):
        m.tick(1.0 + k / 60)
        m._gaze_at = 0.0  # mesmo "vencido", o olhar aleatório não sai ouvindo
        if k > 30:
            m._blink_at = 1e9  # o piscar seguinte é sorteado e às vezes caía bem no instante conferido
    assert m._gaze is None and m._reacting(5.0) is None
    assert m.eyes_id(5.0) == "B1"  # olhar fixo no centro
    assert abs(m._head[0]) < 0.5 and m._head[1] == pytest.approx(LISTEN_LEAN, abs=0.5)  # para a frente
    assert m.listen_k > 0.95 and m.mood(5.0) == "focus"
    m._last_tick = -1e9
    _, nxt = m.tick(6.0)
    assert nxt - 6.0 == pytest.approx(1 / PARTS_FPS)  # ouvindo: 60 fps
    m.set_expression("thinking")
    for k in range(60):
        m.tick(7.0 + k / 60)
    assert m.listen_k < 0.05  # saiu da escuta: a pose some


def test_partes_ouvindo_desenha_aneis_e_barras(tmp_path):
    from PySide6.QtCore import QRectF
    from wired.portrait import PartsAssets, PartsPortrait

    write_parts(tmp_path)
    head = QImage(1024, 1024, QImage.Format.Format_ARGB32)  # quadro de 1024 de verdade (efeitos no lugar)
    head.fill(QColor(0, 0, 0, 0))
    assert head.save(str(tmp_path / "parts/head.png"))

    rings: list[str] = []

    def shot(state: str) -> QImage:
        m = PartsPortrait(PartsAssets(tmp_path), "sleeping", now=0.0)
        m._listen_rings = lambda p, now, k: rings.append(m.state)
        m.hour = lambda: 14
        m._blink_at, m._gaze_at = 1e9, 1e9
        m.tick(0.0)
        m.set_expression(state)
        for k in range(60):
            m.tick(k / 60)
        img = QImage(256, 256, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(QColor("black"))
        p = QPainter(img)
        m.paint(p, QRectF(0, 0, 256, 256), "#b4a0e6", 1.0)
        p.end()
        return img

    def cyan(img: QImage, x0: int, x1: int, y0: int, y1: int) -> int:
        n = 0
        for y in range(y0, y1):
            for x in range(x0, x1):
                c = img.pixelColor(x, y)
                n += c.blue() > c.red() + 40  # ciano por cima do vermelho das peças de teste
        return n

    idle, heard = shot("sleeping"), shot("listening")
    # barras de áudio ao lado da cabeça (x ~ 790..900 do quadro de 1024 = ~197..225 em 256)
    assert cyan(heard, 190, 235, 40, 90) > 10 and cyan(idle, 0, 256, 0, 256) == 0
    assert rings == ["listening"]  # e os anéis no fundo (atrás das peças), só ouvindo


def test_partes_reacao_noturna_ca06(tmp_path):
    """CA-06: reação NOTURNA aparece às 23h com ela dormindo; no fim, a pose de dormir volta."""
    from wired.portrait import PartsAssets, PartsPortrait
    from wired.reactions import REACTIONS, Reaction

    write_parts(tmp_path)
    m = PartsPortrait(PartsAssets(tmp_path), "sleeping", now=0.0)
    m.hour = lambda: 23
    m._blink_at = 1e9
    m.react(REACTIONS["hot"], 5.0)
    assert m._reacting(1.0) is None and m.eyes_id(1.0) == "B14"  # comum: dormindo de noite, nada
    noite = Reaction("coruja", "B4", "C6", None, "love", "zz", 5.0, noturna=True, efeitos=("zz", "D9"))
    m.react(noite, 5.0)
    assert m._reacting(1.0) is noite
    assert (m.eyes_id(1.0), m.mouth_id(1.0), m.mood(1.0)) == ("B4", "C6", "love")
    assert render(m, 1.0) is not None
    assert m.eyes_id(6.0) == "B14" and m.mood(6.0) == "sleepy"  # acabou: volta a dormir
    m.set_expression("speaking")
    assert m._reacting(1.0) is None  # acordada falando, a fala manda


@pytest.mark.parametrize("with_assets", [False, True])
def test_partes_efeitos_e_corpo_novos(tmp_path, with_assets):
    from wired.portrait import PartsAssets, PartsPortrait, _effects_of
    from wired.reactions import Reaction

    write_parts(tmp_path)
    if with_assets:  # extras da checklist (fone E2/E3, braço P9) e partes opcionais
        for rel in ("extra/E2.png", "extra/E3.png", "extra/P9.png", "parts/arm_l.png", "parts/tail_l.png",
                    "parts/tail_r.png", "parts/iris.png", "parts/eye_open.png", "eyes/O1.png"):
            (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
            img = QImage(16, 16, QImage.Format.Format_ARGB32)
            img.fill(QColor(100, 200, 100))
            assert img.save(str(tmp_path / rel))
    m = PartsPortrait(PartsAssets(tmp_path), "sleeping", now=0.0)
    m.hour = lambda: 14
    assert _effects_of(Reaction("x", efeitos=("D3", "tear", "vein", "sparkle"))) == ("zz", "tear", "vein")
    assert _effects_of(Reaction("x", effect="sweat")) == ("sweat",)
    for kinds, corpo in ((("zz", "tear", "vein"), ("sway", "tails", "fone_on", "braco:P9")),
                         (("sparkle",), ("bob", "fone_off", "braco:P13", "iris:left")),
                         (("blush", "notes", "D5"), ("iris:nada",))):
        m.react(Reaction("efx", "B4", "C6", None, "happy", kinds[0], 5.0, efeitos=kinds, corpo=corpo), 5.0)
        for k in range(5):
            m.tick(1.0 + k / 30)
        assert render(m, 1.2) is not None
    m.react(Reaction("e", corpo=("braco:P9",)), 5.0)
    assert m._extra(m.reaction, "braco") == "P9" and m._extra(m.reaction, "sway") is None
    m.react(Reaction("olha", "B4", corpo=("iris:left",)), 9.0)
    want = (-8.0, 0.0) if with_assets else None  # sem íris solta (O1), o extra é ignorado
    assert m._iris_extra(m._reacting(6.0)) == want
    assert m.eyes_id(6.0).startswith("live:") == with_assets


@pytest.mark.parametrize("arte", [False, True])
def test_braco_da_reacao_substitui_o_da_base(tmp_path, monkeypatch, arte):
    """P9–P12 trocam o braço da direita da imagem; P13 os dois. Sem a arte, fica o braço da base."""
    from wired import portrait
    from wired.reactions import Reaction

    assert portrait.arms_replaced("P9") == ("arm_r",) and portrait.arms_replaced("P12") == ("arm_r",)
    assert portrait.arms_replaced("P13") == ("arm_l", "arm_r") and portrait.arms_replaced(None) == ()
    write_parts(tmp_path)
    rels = ["parts/arm_l.png", "parts/arm_r.png"] + (["extra/P13.png"] if arte else [])
    for rel in rels:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        img = QImage(16, 16, QImage.Format.Format_ARGB32)
        img.fill(QColor(100, 200, 100))
        assert img.save(str(tmp_path / rel))
    pedidos = []
    real = portrait._torso_group

    def espia(a, side, skip=()):
        pedidos.append(skip)
        return real(a, side, skip)

    monkeypatch.setattr(portrait, "_torso_group", espia)
    m = portrait.PartsPortrait(portrait.PartsAssets(tmp_path), "sleeping", now=0.0)
    m.hour = lambda: 14
    m.react(Reaction("cruzados", "B7", "C9", corpo=("braco:P13",)), 5.0)
    m.tick(1.0)
    assert render(m, 1.2) is not None
    assert pedidos and pedidos[-1] == (("arm_l", "arm_r") if arte else ())


# ── espera viva (E1.2): pose de pensar pelo ``pensando.pose`` ─────────────────────────────────

def _thinker(tmp_path, extra=("eyes/F4.png", "eyes/B13.png", "eyes/F6.png", "eyes/F7.png", "eyes/B18.png")):
    from wired.portrait import PartsAssets, PartsPortrait

    write_parts(tmp_path)
    for rel in extra:
        img = QImage(16, 16, QImage.Format.Format_ARGB32)
        img.fill(QColor(200, 100, 100))
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        assert img.save(str(tmp_path / rel))
    m = PartsPortrait(PartsAssets(tmp_path), "listening", now=0.0)
    m.hour = lambda: 14
    m._blink_at = 1e9
    return m


def test_pensando_etapas_pelo_relogio_e_zera_no_turno(tmp_path):
    m = _thinker(tmp_path)
    m.set_expression("thinking")
    m.tick(10.0)  # 1º "pensando" do turno
    assert m.think_pose(10.5).etapa == "hm" and m.eyes_id(10.5) == "F4"  # olhar para cima, fixo
    assert m.think_pose(12.0).etapa == "pensando"
    assert m.think_pose(14.0).etapa == "concentrada" and m.eyes_id(14.0) in ("B18", "B13")
    render(m, 14.0)
    assert m._think_tilt == pytest.approx(1.5) and m._dots_period == pytest.approx(0.6)
    m.set_expression("listening")  # turno novo: recomeça do "hm"
    m.set_expression("thinking")
    m.tick(20.0)
    assert m.think_pose(20.5).etapa == "hm"
    m.set_think("lote", None, 30.0, n=1)  # lote fechou: volta à "pensando", sem "hm"
    assert m.think_pose(30.1).etapa == "pensando"


def test_pensando_ferramenta_olha_o_painel_por_1_5s(tmp_path):
    from wired import pensando

    m = _thinker(tmp_path)
    m.set_expression("thinking")
    m.tick(10.0)
    assert m.eyes_id(11.6) == "B13"  # ciclo da etapa
    m.set_think("tool", "rgb", 11.5)  # rgb -> painel "led" -> gaze "left" (F1)
    assert m._think_look(11.6) == ("F1", -6.0, 0.0)
    assert m.think_pose(11.5 + pensando.OLHAR_PAINEL_S - 0.1).look == "led"
    assert m.think_pose(11.5 + pensando.OLHAR_PAINEL_S + 0.1).look is None  # volta ao ciclo
    m.set_think("tool", "search", 12.0)  # sem painel: segue o ciclo
    assert m.think_pose(12.1).look is None


def test_pensando_voz_comeca_e_a_pose_sai(tmp_path):
    m = _thinker(tmp_path)
    m.set_expression("thinking")
    m.tick(10.0)
    assert m.think_pose(12.0) is not None
    m.set_expression("speaking")
    m.set_level(0.6)
    m.tick(12.0)
    assert m.think_pose(12.0) is None and m._think_look(12.0) is None  # R1.3


@pytest.mark.parametrize("arte", [False, True])
def test_pensando_dots_com_e_sem_d10(tmp_path, arte):
    extra = ("eyes/F4.png", "eyes/B13.png") + (("extra/D10.png",) if arte else ())
    m = _thinker(tmp_path, extra)
    chamadas = []
    m._dots = lambda p, now, hx, hy, period=0.9: chamadas.append(period)
    m.set_expression("thinking")
    m.tick(10.0)
    render(m, 10.5)  # "hm": sem reticências
    assert not chamadas
    m.tick(12.0)
    assert render(m, 12.0) is not None  # "pensando": dots (código ou D10.png)
    assert chamadas == ([] if arte else [0.9])
    m.set_expression("listening")
    m.tick(12.1)
    n = len(chamadas)
    render(m, 12.1)  # esmaecendo (0,2 s)
    render(m, 12.5)  # já sumiu
    assert len(chamadas) == (n if arte else n + 1)
