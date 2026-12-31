"""O comum dos testes das ``wired/subidas``: ela de mentira, a arte de mentira em ``tmp_path`` e o que
toda cena tem de cumprir. O alfa é o que importa: a arte de verdade fica no PC."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("PySide6")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud"))

from PySide6.QtGui import QImage  # noqa: E402
from wired import acessorio_magia as magia  # noqa: E402
from wired import santuario_generos as sg  # noqa: E402
from wired.subida_carta import ALFA, PASSO_S, PRESSA, Corpo  # noqa: E402
from wired.subidas import Ctx  # noqa: E402

BAIXO, CIMA = (1450, 970), (1250, 543)
ELA = (180, 40, 120)  # a cor dela: nenhuma peça de mentira tem


def _corpo(tom: int) -> Corpo:
    px = np.zeros((240, 150, 4), np.uint8)
    px[8:236, 40:110] = (*ELA[:2], ELA[2] + tom, 255)
    return Corpo(px, (75, 236))


def ctx(sobe: bool, semente: int = 0, corpo=None) -> Ctx:
    a, b = (BAIXO, CIMA) if sobe else (CIMA, BAIXO)
    return Ctx(a, b, _corpo(0), corpo or (lambda _t, i: _corpo(1 + i % 9)), np.random.default_rng(semente),
               -1 if sobe else 1, sobe)


def por_arte(raiz: Path, monkeypatch, genero: str, **pecas: tuple[int, int, int]) -> None:
    """``nome=(quadros, h, w)``: uma folha cheia de cada, com um degradê (as cores saem daí)."""
    monkeypatch.setattr(sg, "pasta_generos", lambda: raiz)
    (raiz / genero).mkdir(parents=True, exist_ok=True)
    for nome, (n, h, w) in pecas.items():
        a = np.zeros((h, w * n, 4), np.uint8)
        a[..., 0] = np.linspace(20, 90, h)[:, None]
        a[..., 1] = np.linspace(200, 250, w * n)[None]
        a[..., 3] = 255
        arq = raiz / genero / f"{nome.replace('_', '-')}.png"
        assert magia._qimage(a).convertToFormat(QImage.Format.Format_RGBA8888).save(str(arq))
        arq.with_suffix(".json").write_text(json.dumps(
            {"frames": [{"frame": {"x": i * w, "y": 0, "w": w, "h": h}} for i in range(n)]}))


def dela(cena, t: float) -> np.ndarray:
    """Onde ela aparece em ``t``: máscara de uma tela de 2560x1440."""
    out = np.zeros((1440, 2560), bool)
    n = round(t / PASSO_S)
    qd, frente = cena._montar(n)
    for im in (qd.imagem, frente):
        if not im.isNull():
            a = magia._np(im)
            m = (a[..., 3] > 0) & (a[..., 0] == ELA[0]) & (a[..., 1] == ELA[1])
            out[qd.y:qd.y + m.shape[0], qd.x:qd.x + m.shape[1]] |= m
    return out


def inteira(pes: tuple[int, int]) -> np.ndarray:
    out = np.zeros((1440, 2560), bool)
    out[pes[1] - 228:pes[1], pes[0] - 35:pes[0] + 35] = True
    return out


def confere(cena, c: Ctx) -> None:
    """Tempos, começo, fim, camadas e o mesmo instante sempre igual."""
    assert 2.5 <= cena.duracao <= 4.5
    assert 0 < cena.volta_ate <= cena.some <= cena.entra < cena.duracao
    assert (dela(cena, 0) == inteira(c.a)).all()
    assert (dela(cena, cena.duracao) == inteira(c.b)).all()
    for n in range(0, int(cena.duracao / PASSO_S) + 1, 4):
        qd, frente = cena._montar(n)
        assert not qd.imagem.isNull()
        fr, co = magia._np(frente)[..., 3], magia._np(qd.imagem)[..., 3]
        assert set(np.unique(fr)) <= {0, ALFA} and not (co[fr > 0] > 0).any()
        assert qd.x >= 0 and qd.y >= 0 and qd.x + frente.width() <= 2560 and qd.y + frente.height() <= 1440
        assert magia._qimage(magia._np(frente)) == magia._qimage(magia._np(cena._montar(n)[1]))


def interrompe(criar, c: Ctx) -> None:
    """Cedo, desfaz e ela fica inteira onde estava; tarde, corre até chegar."""
    cena = criar(c, 100.0)
    t = 100.0 + cena.volta_ate - 0.05
    cena.interromper(t)
    assert cena.voltou
    fim = t + cena.volta_ate / PRESSA + 0.05
    assert cena.acabou(fim) and not cena.chegando(fim) and cena.quadro_n(fim) == 0
    cena = criar(c, 100.0)
    t = 100.0 + cena.volta_ate + 0.05
    cena.interromper(t)
    fim = t + cena.duracao / PRESSA + 0.05
    assert not cena.voltou and cena.acabou(fim) and cena.chegando(fim)
