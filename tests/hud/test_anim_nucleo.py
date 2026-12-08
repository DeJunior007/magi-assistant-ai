"""O núcleo de animação (wired/anim_nucleo.py) e o conferidor (hud/tools/anim_check.py)."""

import json

from wired import anim_nucleo as an


def _regras(avisos):
    return {a.regra for a in avisos}


def test_batida_e_degraus():
    assert an.na_batida(60) == 80 and an.na_batida(10) == 40 and an.na_batida(150) == 160
    assert [an.em_degraus(t) for t in (0, 79, 80, 159, 161)] == [0, 0, 80, 80, 160]


def test_hitstop_por_peso_e_teto():
    assert an.hitstop_ms("leve") < an.hitstop_ms("pesado") < an.hitstop_ms("climax")
    assert an.hitstop_ms(an.Peso.CLIMAX, mult=5) == an.HITSTOP_TETO_MS
    assert an.hitstop_ms("leve", mult=1.5) % an.BATIDA_MS == 0


def test_tremor_alterna_decai_e_some():
    xs = [an.tremor(t, 160, 4)[0] for t in range(0, 160, 40)]
    assert xs == [4, -3, 2, -1]
    assert an.tremor(200, 160, 4) == (0, 0) and an.tremor(-1, 160, 4) == (0, 0)
    assert an.tremor(0, 160, 3, no_ar=True) == (0, 3)
    assert an.tremor_de_quem_bate(3) == 1


def test_clarao_no_maximo_duas_batidas():
    assert an.clarao_ativo(0) and not an.clarao_ativo(40)
    assert an.clarao_ativo(79, batidas=5) and not an.clarao_ativo(80, batidas=5)


def test_espacamento_inteiro():
    assert an.posicao_px(0, 10, 0) == 0 and an.posicao_px(0, 10, 1) == 10
    assert an.posicao_px(0, 10, 0.25, an.sair) > an.posicao_px(0, 10, 0.25, an.entrar)
    assert isinstance(an.posicao_px(0, 7, 0.5), int)


def test_tiro_bom_passa():
    durs = [160, 40, 80, 80, 120, 40]
    papeis = ["preparo", "smear", "impacto", "segue", "volta", "overshoot"]
    assert an.conferir(durs, papeis=papeis) == []


def test_tiro_com_tudo_igual_e_erro_mas_ciclo_nao():
    assert "A3" in _regras(an.erros(an.conferir([120] * 8)))
    assert an.conferir([120] * 8, ciclo=True) == []


def test_smear_longo_seguido_e_na_ponta():
    r = _regras(an.conferir([80, 120, 80], papeis=["preparo", "smear", "impacto"]))
    assert {"A6", "A9", "A10"} <= r
    r = _regras(an.conferir([80, 40, 40, 40, 80], papeis=["preparo", "smear", "smear", "smear", "impacto"]))
    assert "A7" in r
    assert "A8" in _regras(an.erros(an.conferir([120, 40], papeis=["segura", "smear"])))
    comeco = an.conferir([40, 160, 80, 80, 40], papeis=["smear", "impacto", "segue", "volta", "overshoot"])
    assert [a.regra for a in comeco] == ["A8"] and not an.erros(comeco)
    assert "A5" in _regras(an.conferir([40, 120], papeis=["smear"]))
    assert "A12" in _regras(an.conferir([40], papeis=["borrao"]))


def test_ferramenta_le_folha_com_papeis(tmp_path, capsys):
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location(
        "anim_check", Path(__file__).resolve().parents[2] / "hud/tools/anim_check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    folha = {
        "frames": [{"frame": {"x": 0, "y": 0, "w": 1, "h": 1}, "duration": d}
                   for d in (160, 120, 80, 100, 100, 100)],
        "meta": {"frameTags": [{"name": "golpe", "from": 0, "to": 2}, {"name": "andar", "from": 3, "to": 5}],
                 "magi": {"animacao": {"papeis": {"golpe": ["preparo", "smear", "impacto"]}}}},
    }
    f = tmp_path / "f.json"
    f.write_text(json.dumps(folha))
    assert mod.main([str(f)]) == 1
    assert "A6" in capsys.readouterr().out
    assert mod.main([str(f), "--tag", "andar"]) == 0
