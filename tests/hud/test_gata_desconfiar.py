"""A gata desconfiada do Pikachu (folha extra, fora do repositório): com ``meta.magi.desconfiar`` ela levanta
e senta pelos desenhos do meio da própria folha, sem dissolve; a folha extra antiga segue com o dissolve."""
import json
import random

import numpy as np
from PIL import Image
from wired import condessa_pontos as cp
from wired import geometria as gm
from wired.pet_vivo import ler_marcha

MARCHA = ler_marcha(cp.GATO_JSON, "gato")


def _extra(pasta, desconfiar: dict | None):
    """Folha extra inventada: 3 quadros de 96×84 (a célula da gata), ref (48, 80)."""
    a = np.zeros((84, 3 * 96, 4), np.uint8)
    for k in range(3):
        a[20:80, k * 96 + 20:k * 96 + 70] = (150 + 30 * k, 190, 220, 255)
    Image.fromarray(a).save(pasta / "gata-extra-sheet.png")
    frames = [{"frame": {"x": k * 96, "y": 0, "w": 96, "h": 84}, "duration": 120, "ref": [48, 80]}
              for k in (0, 1, 2, 1, 0)]
    meta = {"image": "gata-extra-sheet.png",
            "frameTags": [{"name": "gato-desconfiar", "from": 0, "to": len(frames) - 1}]}
    if desconfiar is not None:
        meta["magi"] = {"desconfiar": desconfiar}
    j = pasta / "gata-extra-sheet.json"
    j.write_text(json.dumps({"frames": frames, "meta": meta}))
    return j


def _seq(folha, tag):
    return [folha.quadros[i] for i in folha.tags[tag].sequencia()]


def test_desconfiar_com_os_desenhos_do_meio_dela(tmp_path):
    extra = _extra(tmp_path, {"antes": "gato-levantar", "depois": "gato-sentar"})
    folha, _r, _l = cp._folha_gato(cp.GATO_JSON, marcha=MARCHA, extra_json=extra)
    seq = _seq(folha, "gato:desconfiar")
    base, _r, _l = cp._folha_gato(cp.GATO_JSON, marcha=MARCHA, extra_json=tmp_path / "nao-existe.json")
    lev, sen = _seq(base, "gato:levantar"), _seq(base, "gato:sentar")
    assert all(q.mistura is None for q in seq)                       # nada de dissolve
    assert seq[:len(lev)] == lev and seq[-len(sen):] == sen          # levanta e senta pelos desenhos dela
    meio = seq[len(lev):-len(sen)]
    assert len(meio) == 5 and all(q.img.endswith("gata-extra-sheet.png") for q in meio)
    assert {q.ref for q in meio} == {(48, 80)}


def test_folha_extra_antiga_segue_com_o_dissolve(tmp_path):
    folha, _r, _l = cp._folha_gato(cp.GATO_JSON, marcha=MARCHA, extra_json=_extra(tmp_path, None))
    seq = _seq(folha, "gato:desconfiar")
    assert seq[0].mistura is not None and seq[-1].mistura is not None


def test_tag_que_nao_existe_cai_no_dissolve(tmp_path):
    extra = _extra(tmp_path, {"antes": "gato-pular", "depois": "gato-sentar"})
    folha, _r, _l = cp._folha_gato(cp.GATO_JSON, marcha=MARCHA, extra_json=extra)
    assert _seq(folha, "gato:desconfiar")[0].mistura is not None


def test_gata_desconfia_e_volta_a_sentar(tmp_path, monkeypatch):
    monkeypatch.setattr(cp, "GATO_EXTRA_JSON",
                        _extra(tmp_path, {"antes": "gato-levantar", "depois": "gato-sentar"}))

    class Ator:
        geo = gm.SANTUARIO
        posicao, lugar = gm.SANTUARIO.pontos["casa"], "casa"
        escala_atual = (2560 / 1920, (0.0, 0.0))
        diretor = None

        def escala_inteira(self, s):
            return 1

    g = cp.Gata(Ator(), rng=random.Random(1), geo=gm.SANTUARIO)
    g.x, g.piso = gm.SANTUARIO.gata_pontos["casa"]
    t, tags = 0.0, []
    while t < 1.0:
        g.tick(t, None)
        t += 0.02
    assert g.player.loop_final == "gato:sentado" and g.desconfiar()
    while t < 8.0:
        g.tick(t, None)
        tags.append(g.player.tag)
        t += 0.02
    assert "gato:desconfiar" in tags and tags[-1] == "gato:sentado"
