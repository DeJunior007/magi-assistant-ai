"""O chapéu que desce sobre os olhos no sono (``acessorio_vivo.Queda``, ``"alto"`` no ``acessorio.json``).

Peças sintéticas (retângulos); nada de arte de jogo.
"""
from __future__ import annotations

import json

import numpy as np
import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter
from wired import acessorio_camada as ac
from wired import acessorio_vivo as vv
from wired import condessa_ator as ca

ALTO = (2, -20)


@pytest.fixture(autouse=True)
def _sem_env(monkeypatch):
    for v in ("MAGI_ACESSORIO", "MAGI_NO_ACESSORIOS", "MAGI_NO_MAGIA"):
        monkeypatch.delenv(v, raising=False)


def _chapeu(base, alto=ALTO, esconde=True):
    (base / "chapeu").mkdir(parents=True)
    vistas = {}
    for v in ("frente", "virada", "sentada"):
        for nome in (v, f"{v}-dormindo"):
            im = QImage(100, 40, QImage.Format.Format_ARGB32)
            im.fill(QColor(0, 200, 255))
            im.save(str(base / "chapeu" / f"{nome}.png"))
        vistas[v] = {"pivo": [50, 20], "dormindo": {"pivo": [50, 0], "esconde": esconde,
                                                    **({"alto": list(alto)} if alto else {})}}
    (base / "chapeu" / "acessorio.json").write_text(json.dumps({"id": "chapeu", "vistas": vistas}))


def _ator(tmp_path, **kw):
    _chapeu(tmp_path, **kw)
    a = ca.CondessaAtor(diretor=False, relogio=lambda: 0.0, desenhos=ac.Desenhos([tmp_path]))
    a.definir_acessorio("chapeu")
    return a


def _y(a):
    [(_im, _x, y, _z)] = a.pecas_visiveis()
    return y - a.camada_acessorio.ancoras.do_indice(a.player.indice).cabeca[1]


def test_queda_tempo_quique_e_tcham():
    q = vv.Queda()
    q.alvo(False, 0.0)
    assert q.valor(0.0) == 0.0 and not q.ativo(0.0)
    q.alvo(True, 10.0)
    passos = [q.valor(10.0 + vv.DESCE_S * (i + 0.5) / 6) for i in range(6)]
    assert len(set(passos)) >= 5
    assert passos[3] == 1.0 and passos[4] < 1.0 and passos[5] == 1.0  # bate e quica
    assert q.valor(10.0) == 0.0 and q.valor(11.0) == 1.0
    assert q.tcham(10.4) == 0 and q.tcham(10.0 + vv.DESCE_S + 0.1) == 2 and q.tcham(11.0) == 0
    assert q.ativo(10.6) and not q.ativo(10.0 + vv.DESCE_S + vv.TCHAM_S + 0.01)
    q.alvo(False, 20.0)
    assert q.valor(20.0) == 1.0 and q.valor(20.0 + vv.SOBE_S) == 0.0 and vv.SOBE_S < vv.DESCE_S


def test_interrompida_nao_salta():
    q = vv.Queda()
    q.alvo(False, 0.0)
    q.alvo(True, 1.0)
    antes = q.valor(1.2)
    assert 0 < antes < 1
    q.alvo(False, 1.2)
    assert q.valor(1.2) == antes
    meio = q.valor(1.2 + vv.SOBE_S * 0.3)
    assert 0 < meio < antes
    q.alvo(True, 1.2 + vv.SOBE_S * 0.3)
    assert q.valor(1.2 + vv.SOBE_S * 0.3) == meio


def test_primeira_vez_assenta_sem_animar():
    q = vv.Queda()
    q.alvo(True, 5.0)
    assert q.valor(5.0) == 1.0 and not q.ativo(5.0)


def _quadro(a, pos, mono):
    """Põe o player no quadro ``pos`` da folha oficial e dá um tick."""
    tag = a.folha.tags["adormecer" if pos < 118 else "dormindo" if pos < 162 else "acordar"]
    assert a.player.tocar(tag.nome, mono * 1000, pos=pos - tag.de)
    return a.tick(mono)


def test_no_ator_desce_e_sobe(tmp_path):
    a = _ator(tmp_path)
    _quadro(a, 100, 0.0)
    assert _y(a) == -20                              # em cima: o pivô da peça normal
    _quadro(a, 130, 1.0)
    assert _y(a) == ALTO[1]                          # começa de onde estava, sem salto
    ys, rects = [], []
    for i in range(1, 60):
        t = 1.0 + i / 60
        _mudou, prazo = a.tick(t)
        ys.append(_y(a))
        rects.append(a.rects())
        if t < 1.0 + vv.DESCE_S:
            assert prazo <= t + vv.QUADROS_S + 1e-6
    assert min(ys) >= ALTO[1] and ys[-1] == 0 and len(set(ys)) >= 5
    # a união das posições: durante a descida o retângulo cobre o chapéu em cima e embaixo
    d = a.rect_dispositivo(*a.escala_atual)
    s = a.escala_atual[0]
    k = a.escala_inteira(s)
    cy = a.camada_acessorio.ancoras.do_indice(a.player.indice).cabeca[1]
    meio: QRectF = rects[10][-1]
    assert meio.top() * s <= d.y() + (cy + ALTO[1]) * k + s and meio.bottom() * s >= d.y() + (cy + 40) * k - s
    _quadro(a, 170, 3.0)                             # acordou: a peça normal parte de baixo
    assert _y(a) == -20 - ALTO[1]
    a.tick(3.0 + vv.SOBE_S + 0.01)
    assert _y(a) == -20


def test_sem_alto_troca_como_antes(tmp_path):
    a = _ator(tmp_path, alto=None)
    _quadro(a, 100, 0.0)
    _quadro(a, 130, 1.0)
    assert _y(a) == 0 and a._queda is None


def test_cabelo_some_dentro_da_copa(tmp_path):
    """Baixado, nada do corpo aparece acima da peça; o "z" (símbolo) e o resto do corpo ficam."""
    a = _ator(tmp_path)
    _quadro(a, 130, 0.0)
    d = a.rect_dispositivo(1.0)
    img = QImage(420, 520, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.translate(60 - d.x(), 60 - d.y())
    a.paint(p, 0.0)
    p.end()
    al = ac._alfa(img)[60:60 + 260, 60:60 + 158]
    [(im, x, y, _z)] = a.pecas_visiveis()
    an = a.camada_acessorio.ancoras.do_indice(a.player.indice)
    acima = al[:y, max(0, x):x + im.width()] > 0
    z = np.zeros((260, 158), bool)
    if an.simbolos:
        simbolos = ac._alfa(a.camada_acessorio.ancoras.frente.mascara(an.simbolos[0])) > 0
        ac._colar(z, simbolos, *an.simbolos[1:])
    assert np.array_equal(acima, z[:y, max(0, x):x + im.width()])
    corpo = ac._alfa(a._com_cabelo(a.quadros.imagem(a.player.indice)))
    assert (corpo[:y] > 0).sum() > 20 and (al[y + 45:] > 0).sum() == (corpo[y + 45:] > 0).sum()


def test_espelhado_leva_o_dx(tmp_path):
    a = _ator(tmp_path)
    c = a.camada_acessorio
    i = next(i for i, q in enumerate(a.folha.quadros) if q.espelho and (an := c.ancoras.do_indice(i))
             and an.vista in ("virada", "sentada") and an.escala == 1 and not an.sono)
    (_, x0, y0, _), (_, x1, y1, _) = c.pecas(i, "chapeu", 0.0)[0], c.pecas(i, "chapeu", 1.0)[0]
    assert (x1 - x0, y1 - y0) == (ALTO[0], -ALTO[1])       # no espelho o dx inverte (sem ele seria -ALTO[0])
