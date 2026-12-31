"""O que os testes das subidas de magia têm em comum: a arte de mentira, o ``Ctx`` e a conferência da linha do
tempo. Nada daqui depende do PC (a arte de verdade fica fora do repo)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud"))

from PySide6.QtGui import QImage  # noqa: E402
from wired import acessorio_magia as magia  # noqa: E402
from wired.subida_carta import ALFA, Corpo  # noqa: E402
from wired.subidas import base  # noqa: E402

ELA = (201, 63, 121)
A, B = (900, 975), (760, 565)


def cheia(w: int, h: int, cor) -> np.ndarray:
    """Um quadro cheio, em degradê (as peças tiram as cores daqui)."""
    px = np.empty((h, w, 4), np.uint8)
    px[..., 3] = 255
    px[..., :3] = (np.array(cor) * np.linspace(0.5, 1.0, h)[:, None, None]).astype(np.uint8)
    return px


def gravar(raiz: Path, genero: str, nome: str, quadros: list[np.ndarray]) -> None:
    h, w = quadros[0].shape[:2]
    pasta = raiz / genero
    pasta.mkdir(parents=True, exist_ok=True)
    assert magia._qimage(np.concatenate(quadros, 1)).save(str(pasta / f"{nome}.png"))
    fr = [{"frame": {"x": i * w, "y": 0, "w": w, "h": h}} for i in range(len(quadros))]
    (pasta / f"{nome}.json").write_text(json.dumps({"frames": fr}), encoding="utf-8")


def corpo() -> Corpo:
    px = np.zeros((260, 158, 4), np.uint8)
    px[28:255, 20:138] = (*ELA, 255)
    return Corpo(px, (79, 255))


def ctx(sobe: bool = True, lado: int = -1, semente: int = 3, sem_folha: bool = False) -> base.Ctx:
    c = corpo()

    def da_tag(tag: str, i: int) -> Corpo:
        if sem_folha:
            raise KeyError(tag)
        return c

    a, b = (A, B) if sobe else (B, A)
    if lado > 0:
        a, b = (b[0], a[1]), (a[0], b[1])
    if not sobe:
        a, b = (b[0], a[1]), (a[0], b[1])
    return base.Ctx(a, b, c, da_tag, np.random.default_rng(semente), -1 if b[0] < a[0] else 1, sobe)


def _so_ela(cena: base.Cena, mono: float, pes: tuple[int, int]) -> None:
    """Ela inteira com os pés em ``pes``, e mais nada."""
    q, frente = cena.quadro(mono), magia._np(cena.cartas(mono))
    px, c = magia._np(q.imagem), corpo()
    assert not frente[..., 3].any()
    ys, xs = np.nonzero(px[..., 3])
    assert len(ys) == (c.px[..., 3] > 0).sum()
    assert (q.x + xs.min(), q.y + ys.min()) == (pes[0] - 79 + 20, pes[1] - 255 + 28)
    assert (px[ys, xs, :3] == ELA).all()


def conferir(cena: base.Cena, t0: float) -> None:
    """Começa em ``a``, termina inteira em ``b``, e todo quadro no meio monta, com o alfa certo na frente."""
    c = cena.ctx
    assert cena.por_tema and 2.5 <= cena.duracao <= 4.7
    _so_ela(cena, t0, c.a)
    vazios = 0
    for n in range(int(cena.duracao * 30)):
        mono = t0 + n / 30
        q, frente = cena.quadro(mono), cena.cartas(mono)
        if q.imagem.isNull():
            vazios += 1
            continue
        assert isinstance(q.imagem, QImage) and max(q.imagem.width(), q.imagem.height()) < 1500
        assert set(np.unique(magia._np(frente)[..., 3])) <= {0, ALFA}
    assert vazios <= 3  # sempre há o que ver
    _so_ela(cena, t0 + cena.duracao - 1 / 60, c.b)
    assert cena.acabou(t0 + cena.duracao + 1e-6) and not cena.voltou


def conferir_interrupcao(criar, t0: float) -> None:
    """Cedo, ela desfaz e fica; tarde, corre até chegar."""
    cena = criar()
    cedo = t0 + cena.volta_ate - 0.05
    cena.interromper(cedo)
    assert cena.voltou and not cena.acabou(cedo) and not cena.chegando(cedo + 1)
    fim = cedo + cena.volta_ate / base.PRESSA
    _so_ela(cena, fim, cena.ctx.a)
    assert cena.acabou(fim + 1e-6)
    cena = criar()
    tarde = t0 + cena.volta_ate + 0.05
    cena.interromper(tarde)
    assert not cena.voltou
    fim = tarde + (cena.duracao - cena.volta_ate) / base.PRESSA
    assert cena.acabou(fim + 1e-6) and cena.chegando(fim + 1e-6)
    _so_ela(cena, fim, cena.ctx.b)
