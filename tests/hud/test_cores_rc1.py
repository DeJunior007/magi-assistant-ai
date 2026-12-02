"""RC1 (Pedro, 2026-12-02): as cores das folhas da onda 2 batem com as do idle.

``condessa_temas.CORES`` corrige na importação; aqui, as folhas gravadas já estão corrigidas (aplicar de novo
não muda nada) e as funções fazem o que dizem em quadros sintéticos, sem mexer no alfa."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

RAIZ = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("condessa_temas_c", RAIZ / "hud/tools/condessa_temas.py")
ct = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ct)

TEMAS = ("fogueira", "costas2", "terreno", "comer", "escada")


def _tela(h=266, w=226) -> np.ndarray:
    return np.zeros((h, w, 4), np.uint8)


def _pinta(q, x0, x1, y0, y1, cor) -> None:
    q[y0:y1 + 1, x0:x1 + 1] = (*ct._h(cor), 255)


def _e(q, x0, x1, y0, y1, cor) -> bool:
    return bool((q[y0:y1 + 1, x0:x1 + 1, :3] == ct._h(cor)).all())


def _confere(f, nome, k, q) -> np.ndarray:
    out = f(nome, k, q)
    assert (out[..., 3] == q[..., 3]).all()
    assert (f(nome, k, out) == out).all()
    return out


def test_sombra_azul_do_vestido_sai_e_a_serra_fica():
    q = _tela()
    _pinta(q, 40, 120, 100, 160, "d3c4bd")
    _pinta(q, 50, 54, 110, 130, "8e99aa")
    _pinta(q, 90, 99, 120, 126, "d95f25")          # o Pochita
    _pinta(q, 88, 89, 122, 123, "8e99aa")          # a lâmina da serra
    out = _confere(ct.saia_azul, "fogueira:sentada", 0, q)
    assert _e(out, 50, 54, 110, 130, "968985") and _e(out, 88, 89, 122, 123, "8e99aa")
    assert (ct.saia_azul("terreno:petala", 0, q) == q).all()


def test_cadarco_claro_na_bota_e_nao_na_escada():
    q = _tela()
    _pinta(q, 60, 100, 200, 255, "1c1923")
    for x in (70, 72, 74):
        _pinta(q, x, x, 240, 240, "87504f")        # traço fino
    _pinta(q, 80, 83, 235, 238, "ae624c")          # bloco cheio: sombra
    _pinta(q, 90, 90, 240, 240, "c89c76")
    out = _confere(ct.cadarco, "comer:comer-onigiri", 0, q)
    assert _e(out, 70, 70, 240, 240, "d3c4bd") and _e(out, 80, 83, 235, 238, "968985")
    assert _e(out, 90, 90, 240, 240, "e8e8cc")
    for t, n in (("chegar-topo", 15), ("descer-escada", 15), ("subir-escada", 7), ("sair-escada", 8)):
        assert all((ct.cadarco(f"escada:{t}", k, q) == q).all() for k in range(n))


def test_pele_na_beira_da_bota_nao_vira_cadarco():
    q = _tela()
    _pinta(q, 60, 100, 225, 255, "1c1923")
    _pinta(q, 60, 70, 215, 230, "cba079")          # começa acima da caixa da bota
    assert (ct.cadarco("comer:comer-onigiri", 0, q) == q).all()


def test_meia_marrom_so_na_caixa_da_perna():
    q = _tela()
    _pinta(q, 84, 110, 218, 255, ct.BOTA_HEX)
    out = _confere(ct.meia_marrom, "fogueira:sentada", 3, q)
    assert (out[218:238, 84:111, :3] == ct.MEIA_TOM).all() and _e(out, 84, 110, 238, 255, ct.BOTA_HEX)


def test_volta_do_virar_dormindo_recebe_o_mesmo_que_a_ida():
    q = _tela()
    _pinta(q, 60, 200, 200, 260, ct.BOTA_HEX)
    for k in range(9):
        assert (ct.corrigir_cores("fogueira:virar-dormindo", k, q)
                == ct.corrigir_cores("fogueira:virar-dormindo", 8 - k, q)).all()


def test_verde_desce_um_tom_so_onde_o_claro_domina():
    q = _tela()
    _pinta(q, 50, 90, 100, 119, "123824")
    _pinta(q, 50, 90, 120, 139, "072c1e")
    out = _confere(ct.verde_casaco, "comer:tomar-cha", 0, q)
    assert _e(out, 50, 90, 100, 119, "072c1e") and _e(out, 50, 90, 120, 139, "052717")
    _pinta(q, 50, 90, 104, 139, "072c1e")          # 10 %: como o idle
    assert (ct.verde_casaco("comer:tomar-cha", 0, q) == q).all()


def test_debrum_esticado_do_ciclo_fica_com_duas_linhas():
    q = _tela()
    _pinta(q, 50, 90, 20, 180, "d3c4bd")
    _pinta(q, 50, 90, 181, 185, "ac946f")
    _pinta(q, 50, 90, 186, 250, "0f0106")
    out = _confere(ct.coxa_dourada, "escada:subir-escada-ciclo", 0, q)
    assert _e(out, 50, 90, 181, 182, "ac946f") and _e(out, 50, 90, 183, 185, "011213")


def test_pochita_desbotado_vira_laranja():
    q = _tela()
    _pinta(q, 40, 110, 100, 200, "d3c4bd")
    _pinta(q, 72, 83, 160, 169, "a98968")
    out = _confere(ct.pochita_laranja, "comer:comer-mastigar", 0, q)
    assert _e(out, 72, 83, 160, 167, "d95f25") and _e(out, 72, 83, 169, 169, "a23e30")


def test_costas2_so_muda_de_costas():
    q = _tela()
    _pinta(q, 60, 80, 150, 255, ct.BOTA_HEX)
    assert (ct.meia_costas("costas2:virar-costas", 6, q) == q).all()
    assert (ct.meia_costas("costas2:desvirar-costas", 2, q) == q).all()
    assert (_confere(ct.meia_costas, "costas2:costas", 0, q) != q).any()


def test_mesmo_desenho_em_duas_tags_tem_de_sair_igual():
    """O caso que já aconteceu: a correção por tag desfeita num quadro repetido em outra tag."""
    q = _tela()
    _pinta(q, 84, 110, 218, 255, ct.BOTA_HEX)
    with pytest.raises(ValueError, match="mesmo desenho"):
        ct.cores("fogueira", [q, q.copy()], {"sentada": (0, 0), "dormindo-sentada": (1, 1)})


def _folha(tema: str):
    pasta = RAIZ / "hud/images/condessa" / tema
    d = json.loads((pasta / f"{tema}-sheet.json").read_text())
    im = np.array(Image.open(pasta / f"{tema}-sheet.png").convert("RGBA"))
    qs = []
    for f in d["frames"]:
        r = f["frame"]
        qs.append(im[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]])
    return qs, {t["name"]: (t["from"], t["to"]) for t in d["meta"]["frameTags"]}


@pytest.mark.parametrize("tema", TEMAS)
def test_folhas_gravadas_ja_corrigidas(tema):
    qs, tags = _folha(tema)
    de_novo = list(qs)
    ct.cores(tema, de_novo, tags)
    assert [i for i, (a, b) in enumerate(zip(qs, de_novo, strict=True)) if (a != b).any()] == []


def test_do_costas2_para_a_escada_sem_salto():
    """O 1º do subir-escada é um quadro do loop costas: idênticos (a calibração da escada depende disso)."""
    cos, _ = _folha("costas2")
    esc, te = _folha("escada")
    achou = 0
    for q in cos:
        try:
            ct._desloc_identico(q, esc[te["subir-escada"][0]])
            achou += 1
        except ValueError:
            continue
    assert achou
