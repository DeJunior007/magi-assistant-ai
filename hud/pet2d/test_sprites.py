"""Testes do player de clipes (sem Qt): ``.venv/bin/python -m pytest hud/pet2d/test_sprites.py``."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sprites import Folha, Player, Quadro, Regra, Tag  # noqa: E402


def _folha() -> Folha:
    # idle 0..9 e idle-virada 14..23 (100 ms; o quadro 7 de cada um dura 600), piscada 10..11,
    # virar 12..13, desvirar 24..25 (50 ms)
    durs = [100] * 26
    durs[7] = durs[21] = 600
    for i in (10, 11, 12, 13, 24, 25):
        durs[i] = 50
    quadros = [Quadro(i * 10, 0, 10, 20, d) for i, d in enumerate(durs)]
    tags = {t.nome: t for t in (Tag("idle", 0, 9), Tag("piscada", 10, 11), Tag("virar", 12, 13),
                                Tag("idle-virada", 14, 23), Tag("desvirar", 24, 25))}
    return Folha(Path("x.png"), quadros, tags)


def _ate(p: Player, t0: float, t1: float, passo: float = 5) -> list[tuple[float, str, int]]:
    log, t = [], t0
    while t < t1:
        t += passo
        p.avancar(t)
        log.append((t, p.tag, p.pos_na_tag))
    return log


def test_loop_usa_duracoes_do_json():
    p = Player(_folha())
    p.iniciar(0)
    assert (p.tag, p.pos_na_tag) == ("idle", 0)
    p.avancar(99)
    assert p.pos_na_tag == 0
    p.avancar(100)
    assert p.pos_na_tag == 1
    p.avancar(700)  # 7 × 100 → quadro 7 (600 ms)
    assert p.pos_na_tag == 7
    p.avancar(1299)
    assert p.pos_na_tag == 7
    p.avancar(1300 + 200)  # 8, 9, volta ao 0
    assert p.pos_na_tag == 0


def test_transicao_so_entra_no_quadro_7_e_volta_no_7():
    p = Player(_folha())
    p.iniciar(0)
    p.avancar(150)  # quadro 1
    assert p.pedir("piscada")
    log = _ate(p, 150, 2000)
    entrada = next(i for i, (_, tag, _) in enumerate(log) if tag == "piscada")
    assert log[entrada - 1][1:] == ("idle", 6)  # vinha do 6: entrou no lugar do 7
    assert log[entrada][2] == 0
    saida = next(i for i in range(entrada, len(log)) if log[i][1] == "idle")
    assert log[saida][2] == 7


def test_pedido_durante_a_pose_7_entra_na_hora():
    p = Player(_folha())
    p.iniciar(0)
    p.avancar(800)  # parado no 7 (700..1300)
    assert p.pos_na_tag == 7
    p.pedir("virar")
    p.avancar(801)
    assert (p.tag, p.pos_na_tag) == ("virar", 0)
    p.avancar(801 + 100)
    assert (p.tag, p.pos_na_tag) == ("idle-virada", 7)


def test_ir_para_acha_a_transicao_e_regras_respeitam_origem():
    p = Player(_folha())
    p.iniciar(0)
    assert not p.pedir("desvirar")  # do idle não há desvirar
    assert p.ir_para("idle-virada")
    assert not p.pedir("piscada")  # depois da fila ela estará virada: sem piscada lá
    assert p.ir_para("idle")  # desvirar enfileirado depois do virar
    _ate(p, 0, 4000)
    assert p.loop_atual == "idle" and not p.ocupado()


def test_piscada_dupla_e_tag_nova_sem_regra():
    f = _folha()
    f.tags["pulinho"] = Tag("pulinho", 12, 13)
    p = Player(f, regras={"piscada": Regra(de={"idle": "idle"})})
    p.iniciar(0)
    assert p.pedir("piscada") and p.pedir("piscada")
    log = [(t, q) for _, t, q in _ate(p, 0, 3000)]
    # a 2ª emenda na 1ª (o último quadro da piscada já é a pose 7, de olho aberto)
    inicios = sum(1 for a, b in zip(log, log[1:], strict=False) if b == ("piscada", 0) and a != b)
    assert inicios == 2
    assert p.tocar("pulinho", 3000, loop=False)
    _ate(p, 3000, 3200)
    assert p.tag == "idle"  # tocou uma vez e voltou
    assert not p.tocar("nao-existe", 3200)


def test_folha_le_tamanho_do_json(tmp_path):
    d = {"frames": [{"frame": {"x": 0, "y": 0, "w": 150, "h": 260}, "duration": 120}],
         "meta": {"image": "s.png", "frameTags": [{"name": "idle", "from": 0, "to": 0, "direction": "forward"}]}}
    j = tmp_path / "s.json"
    j.write_text(json.dumps(d))
    f = Folha.carregar(j)
    assert f.tamanho == (150, 260) and f.imagem == tmp_path / "s.png" and "idle" in f.tags
