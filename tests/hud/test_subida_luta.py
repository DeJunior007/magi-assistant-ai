"""A subida de luta (``subidas.luta``) com arte de mentira: o gancho até a placa de K.O.."""
from __future__ import annotations

import json

import numpy as np
import pytest
from PySide6.QtGui import QImage
from wired import santuario_generos as sg
from wired.subida_carta import Corpo
from wired.subidas import base, luta

A, B = (500, 900), (320, 500)
PECAS = {"luvas": (86, 94, 1), "placa-ko": (136, 92, 5), "cinturao": (134, 60, 8)}


def _arte(pasta, nome: str, w: int, h: int, n: int) -> None:
    """``n`` quadros cheios, com cores variadas (as faíscas tiram as cores da peça)."""
    y, x = np.mgrid[:h, :w * n]
    px = np.zeros((h, w * n, 4), np.uint8)
    px[..., 0], px[..., 1], px[..., 2], px[..., 3] = 255 - y % 200, (x * 3) % 220, (x + y) % 90, 255
    QImage(px.tobytes(), w * n, h, 4 * w * n, QImage.Format.Format_RGBA8888).save(str(pasta / f"{nome}.png"))
    quadros = [{"frame": {"x": k * w, "y": 0, "w": w, "h": h}, "duration": 100} for k in range(n)]
    (pasta / f"{nome}.json").write_text(json.dumps({"frames": quadros}), encoding="utf-8")


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    monkeypatch.setattr(sg, "pasta_generos", lambda: tmp_path / "generos")
    d = tmp_path / "subidas" / "luta"
    d.mkdir(parents=True)
    for nome, medida in PECAS.items():
        _arte(d, nome, *medida)
    return d


def _ctx(sobe: bool = True) -> base.Ctx:
    px = np.zeros((258, 200, 4), np.uint8)
    px[28:, 60:140] = (180, 40, 90, 255)
    px[60:80, 80:120] = (240, 200, 170, 255)
    parada = Corpo(px, (100, 258))
    a, b = (A, B) if sobe else (B, A)
    return base.Ctx(a, b, parada, lambda tag, i: Corpo(px.copy(), (100, 258)), np.random.default_rng(3),
                    -1 if b[0] <= a[0] else 1, sobe)


def _iguais(cena, mono: float, pes) -> bool:
    """Só ela, inteira, com os pés em ``pes``."""
    q, c = cena.quadro(mono), cena.ctx.parada
    im = base.magia._np(q.imagem)
    x, y = pes[0] - c.ref[0] - q.x, pes[1] - c.ref[1] - q.y
    h, w = c.px.shape[:2]
    so_ela = int((im[..., 3] > 0).sum()) == int((c.px[..., 3] > 0).sum())
    return so_ela and (im[y:y + h, x:x + w] == c.px).all()


@pytest.mark.parametrize("falta", list(PECAS))
def test_sem_a_arte_vai_pela_escada(pasta, falta):
    (pasta / f"{falta}.png").unlink()
    assert luta.criar(_ctx(), 0.0) is None


def test_arte_de_outra_medida_nao_vale(pasta):
    nome = next(iter(PECAS))
    _arte(pasta, nome, 20, 20, PECAS[nome][2])
    assert luta.criar(_ctx(), 0.0) is None


@pytest.mark.parametrize("sobe", [True, False])
def test_comeca_aqui_e_termina_inteira_la(pasta, sobe):
    cena = luta.criar(_ctx(sobe), 10.0)
    assert 2.5 <= cena.duracao <= 5.0
    assert _iguais(cena, 10.0, cena.ctx.a)
    fim = 10.0 + cena.duracao
    assert not cena.acabou(fim - 0.1) and cena.acabou(fim + 0.01)
    assert _iguais(cena, fim, cena.ctx.b)


@pytest.mark.parametrize("sobe", [True, False])
def test_todo_quadro_monta_e_repinta_igual(pasta, sobe):
    um, outro = (luta.criar(_ctx(sobe), 0.0) for _ in range(2))
    for n in range(int(um.duracao * 10) + 1):
        a, b = um.quadro(n / 10), outro.quadro(n / 10)
        assert not a.imagem.isNull() and (a.x, a.y, a.imagem) == (b.x, b.y, b.imagem)
        assert um.cartas(n / 10) == outro.cartas(n / 10)


@pytest.mark.parametrize("sobe", [True, False])
def test_interrompida(pasta, sobe):
    cena = luta.criar(_ctx(sobe), 0.0)
    cedo = cena.volta_ate - 0.1
    cena.interromper(cedo)
    fim = cedo + cedo / base.PRESSA + 0.01
    assert cena.voltou and cena.acabou(fim) and _iguais(cena, fim, cena.ctx.a)
    cena = luta.criar(_ctx(sobe), 0.0)
    tarde = (cena.some + cena.entra) / 2
    cena.interromper(tarde)
    fim = tarde + (cena.duracao - tarde) / base.PRESSA + 0.01
    assert not cena.voltou and cena.acabou(fim) and _iguais(cena, fim, cena.ctx.b)
