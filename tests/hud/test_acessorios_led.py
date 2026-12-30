"""O LED da narrativa segue o humor dela (``acessorio_vivo.Led``, ``CamadaAcessorio.led_tick``)."""
from __future__ import annotations

import json
from types import SimpleNamespace

import numpy as np
import pytest
from PySide6.QtGui import QColor, QImage
from wired import acessorio_camada as ac
from wired import acessorio_magia as mg
from wired import acessorio_vivo as vv
from wired import condessa_ator as ca

ARO = (30, 34, 42, 255)


class Ator(ca.CondessaAtor):
    """O ator com o gancho do LED no ``_vivo_tick`` (o mesmo do patch entregue)."""

    def _vivo_tick(self, mono):
        c = self.camada_acessorio
        if c is not None and self._magia is None:
            c.led_tick(self._acessorio, self, mono)
        super()._vivo_tick(mono)


@pytest.fixture(autouse=True)
def _sem_env(monkeypatch):
    for v in ("MAGI_ACESSORIO", "MAGI_NO_ACESSORIOS", "MAGI_NO_MAGIA"):
        monkeypatch.delenv(v, raising=False)


def _img() -> QImage:
    im = QImage(8, 8, QImage.Format.Format_ARGB32)
    im.fill(QColor(*ARO))
    for x in range(2, 6):
        im.setPixelColor(x, 3, QColor(*vv.LED_ARTE))
    im.setPixelColor(0, 0, QColor(0, 0, 0, 0))
    return im


def _ator(tmp_path, vivo="led") -> Ator:
    pasta = tmp_path / "narrativa"
    pasta.mkdir()
    meta = {}
    for v in ("frente", "virada", "sentada", "deitada"):
        _img().save(str(pasta / f"{v}.png"))
        meta[v] = {"pivo": [4, 0], "z": "frente"}
    d = {"id": "narrativa", "ponto": "cabeca", "vistas": meta} | ({"vivo": vivo} if vivo else {})
    (pasta / "acessorio.json").write_text(json.dumps(d))
    at = Ator(diretor=False, relogio=lambda: 0.0, desenhos=ac.Desenhos([tmp_path]))
    at.definir_acessorio("narrativa")
    return at


def _hex(cor) -> str:
    return "#" + "".join(f"{c:02x}" for c in cor)


# ---------------------------------------------------------------- o humor


@pytest.mark.parametrize(("args", "humor"), [
    ((True, "happy", "thinking", 4), "dormindo"),
    ((False, "expr2:brava", "thinking", 4), "brava"),
    ((False, "expr2:triste", "", 4), "triste"),
    ((False, "pulinho", "", 0), "feliz"),
    ((False, "idle", "thinking", 0), "pensando"),
    ((False, "idle", "", 0), "triste"),
    ((False, "idle", "", 1), "brava"),
    ((False, "idle", "", 2), "calma"),
    ((False, "idle", "", 3), "calma"),
    ((False, "idle", "", 4), "feliz"),
    ((False, "idle", "", None), "calma"),
])
def test_quem_manda_no_humor(args, humor):
    assert vv.humor_led(*args) == humor


def test_as_expressoes_existem_no_diretor():
    from wired import diretor as dr
    tags = {"emburrada", "orgulhosa", *dr.REACOES, *dr.REACOES_EXPR2, *dr.REACOES_EXPR2.values(),
            *dr.GESTOS_EXPR2, "expr2:triste"}
    assert set(vv.EXPRESSOES_LED) <= tags


# ---------------------------------------------------------------- a cor


@pytest.mark.parametrize("humor", list(vv.HUMORES))
def test_cada_humor_tem_a_cor_dele_e_so_o_led_muda(humor):
    led = vv.Led()
    led.alvo(humor, 0.0)
    led.alvo(humor, vv.TROCA_S + 0.1)
    cor, nivel = led.estado()
    assert _hex(cor) == vv.HUMORES[humor].cor
    antes, depois = mg._np(_img()), mg._np(vv.acender(_img(), cor, nivel))
    mudou = np.abs(antes.astype(int) - depois).sum(-1) > 0
    fora = np.ones((8, 8), bool)
    fora[3, 2:6] = False
    assert not mudou[fora].any()
    assert tuple(mg._np(vv.acender(_img(), cor))[3, 3][:3]) == cor


def test_calma_no_alto_e_a_arte_de_sempre():
    assert (mg._np(vv.acender(_img(), vv.LED_ARTE)) == mg._np(_img())).all()


def test_no_meio_da_troca_ha_meio_termo_sem_salto():
    led = vv.Led()
    led.alvo("calma", 0.0)
    led.alvo("calma", 5.0)
    cores = []
    for i in range(41):
        led.alvo("brava", 5.0 + i * 0.05)
        cores.append(led.estado()[0])
    assert _hex(cores[0]) != vv.HUMORES["brava"].cor and _hex(cores[-1]) == vv.HUMORES["brava"].cor
    a = np.array(cores)
    assert np.abs(np.diff(a, axis=0)).max() <= 24
    de, para = vv._rgb(vv.HUMORES["calma"].cor), vv._rgb(vv.HUMORES["brava"].cor)
    assert all(abs(c - (a + b) / 2) <= vv.PASSO_COR for c, a, b in zip(cores[16], de, para, strict=True))


def test_mudar_no_meio_parte_da_cor_de_agora():
    led = vv.Led()
    led.alvo("brava", 0.0)
    led.alvo("brava", 0.8)
    antes = led.estado()[0]
    led.alvo("triste", 0.8)
    assert led.estado()[0] == antes


def test_expressao_curta_segura_e_o_sono_nao_espera():
    led = vv.Led()
    led.alvo("feliz", 0.0, curta=True)
    led.alvo("calma", 1.0)
    assert led.humor == "feliz"
    led.alvo("dormindo", 1.1)
    assert led.humor == "dormindo"
    led.alvo("calma", vv.SEGURA_S + 0.1)
    assert led.humor == "calma"


@pytest.mark.parametrize("humor", list(vv.HUMORES))
def test_o_led_respira_e_nunca_pisca(humor):
    led = vv.Led()
    led.alvo(humor, 0.0)
    niveis = []
    for i in range(1, 100):          # a cada tick do ator (0,25 s)
        led.alvo(humor, i * 0.25)
        niveis.append(led.estado()[1])
    assert max(niveis) == vv.NIVEIS_LED and len(set(niveis)) >= 3
    assert min(niveis) >= vv.NIVEIS_LED * (1 - vv.HUMORES[humor].fundo) - 0.5   # não apaga
    assert max(abs(a - b) for a, b in zip(niveis, niveis[1:], strict=False)) <= 2


# ---------------------------------------------------------------- na camada e no ator


def _led_px(at) -> tuple:
    im = at.pecas_visiveis()[0][0]
    a = mg._np(im)
    m = np.abs(a[..., :3].astype(int) - ARO[:3]).sum(-1) > 20
    return tuple(int(v) for v in np.median(a[m & (a[..., 3] > 0)][:, :3], axis=0))


def test_no_ator_o_led_segue_o_termometro_e_repinta(tmp_path):
    at = _ator(tmp_path)
    at.diretor = None
    at.tick(0.0)
    assert np.abs(np.subtract(_led_px(at), vv.LED_ARTE)).max() <= 8      # chega na cor da arte
    at.diretor = SimpleNamespace(tick=lambda *_a, **_k: [], estado_atual="sleeping", _humor=0)
    at._pedidos = lambda _m: []
    mudancas = sum(at.tick(0.25 * i)[0] for i in range(1, 13))
    r, g, b = _led_px(at)
    assert mudancas >= 4 and b > g > r > 60                          # o azul da tristeza
    im = at.pecas_visiveis()[0][0]
    assert im.cacheKey() == at.pecas_visiveis()[0][0].cacheKey()     # parado não repinta à toa


def test_sem_o_vivo_a_peca_e_a_de_sempre(tmp_path):
    at = _ator(tmp_path, vivo=None)
    at.tick(0.0)
    assert at.camada_acessorio.led is None and _led_px(at) == vv.LED_ARTE


def test_trocar_de_acessorio_desfaz_o_led(tmp_path):
    at = _ator(tmp_path)
    at.tick(0.0)
    assert at.camada_acessorio.led is not None
    at.definir_acessorio(None)
    at.tick(0.3)
    assert at.camada_acessorio.led is None
