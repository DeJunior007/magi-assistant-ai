"""Recolor por material (``wired.visual_recolor``): o casaco azul do visual ``pokemon``."""
from __future__ import annotations

import numpy as np
import pytest
from PySide6.QtGui import QImage
from wired import visual_recolor as vr

H = vr._h


def _quadro() -> np.ndarray:
    a = np.zeros((20, 20, 4), np.uint8)
    a[2:12, 2:12] = (*H("123824"), 255)      # casaco: 100 px
    a[3, 3:6] = (*H("03200f"), 255)          # sombra do casaco (dentro dele)
    a[5, 5] = (*H("011213"), 255)            # contorno azul-petróleo
    a[15:17, 15:17] = (*H("0a3a1a"), 255)    # verde solto de 4 px (contorno do cabelo): fica
    a[14, 2:6] = (*H("d6b18d"), 255)         # pele: fica
    return a


def test_familia_e_rampa():
    assert vr.familia(H("123824")) == "verde"
    assert vr.familia(H("d95f25")) == "laranja"
    assert vr.na_rampa(H("072c1e"), vr.FONTE["casaco"]) == 2
    assert vr.na_rampa((19, 57, 37), vr.FONTE["casaco"]) == 3   # vizinho do 123824 em OKLab


def test_casaco_azul_e_contorno():
    a = _quadro()
    out = vr.recolorir(a, vr.VISUAIS["pokemon"])
    assert (out[2, 2, :3] == H("2f55c0")).all()
    assert (out[3, 3, :3] == H("0d1d5c")).all()
    assert (out[5, 5, :3] == H("06102e")).all()
    assert (out[15:17, 15:17] == a[15:17, 15:17]).all()      # pedaço < VERDE_MIN não é casaco
    assert (out[14, 2:6] == a[14, 2:6]).all()
    assert (out[..., 3] == a[..., 3]).all()


def test_rampa_desconhecida_recusa():
    with pytest.raises(ValueError):
        vr.recolorir(_quadro(), {"chapeu": ["000000"]})


def _folha_idle() -> np.ndarray:
    import json

    from wired import condessa_ator as ca
    base = ca.ANCORA_JSON.parent
    d = json.loads((base / "condessa-sheet.json").read_text())
    fr = d["frames"] if isinstance(d["frames"], list) else list(d["frames"].values())
    f = fr[0]["frame"]
    return vr._np(QImage(str(base / "condessa-sheet.png")).copy(f["x"], f["y"], f["w"], f["h"]))


def test_witcher_no_quadro_real():
    """W1: o verde do casaco vira couro marrom, o cabelo vira prata, a íris vira dourado de bruxo com a
    pupila vertical; pele e silhueta ficam."""
    a = _folha_idle()
    out = vr.recolorir(a, vr.VISUAIS["witcher"], "witcher")
    assert (out[..., 3] == a[..., 3]).all()
    m = vr.mascaras(a)
    assert m["verde"].sum() > 500 and m["cabelo"].sum() > 1500 and 20 < m["olho"].sum() < 200
    v = vr.VISUAIS["witcher"]
    assert {"{:02x}{:02x}{:02x}".format(*c) for c in out[m["verde"]][:, :3]} <= set(v["casaco"])
    cab = {"{:02x}{:02x}{:02x}".format(*c) for c in out[m["cabelo"]][:, :3]}
    assert cab <= set(v["cabelo"]) and len(cab) >= 3
    olho = {"{:02x}{:02x}{:02x}".format(*c) for c in out[m["olho"]][:, :3]}
    assert olho <= set(v["olho"]) | {vr.PUPILA["witcher"]} and vr.PUPILA["witcher"] in olho
    pele = (a[..., :3] == vr._h("d6b18d")).all(-1) & (a[..., 3] > 0)
    assert pele.any() and (out[pele] == a[pele]).all()


def test_corte_da_caixa_nao_muda_nada():
    """O recolor só da caixa opaca (com a origem par) dá o mesmo que no canvas inteiro com margem larga."""
    a = _folha_idle()
    largo = np.zeros((a.shape[0] + 40, a.shape[1] + 36, 4), np.uint8)   # deslocamento par (a pupila)
    largo[20:20 + a.shape[0], 18:18 + a.shape[1]] = a
    for nome in ("witcher", "rebecca", "pokemon"):
        o1 = vr.recolorir(a, vr.VISUAIS[nome], nome)
        o2 = vr.recolorir(largo, vr.VISUAIS[nome], nome)[20:20 + a.shape[0], 18:18 + a.shape[1]]
        assert (o1 == o2).all(), nome


def test_criar_e_compor_na_ordem():
    a = _quadro()
    img = QImage(a.tobytes(), 20, 20, 80, QImage.Format.Format_RGBA8888).copy()
    vistos = []

    def depois(im):
        vistos.append(vr._np(im)[2, 2, :3].tolist())
        return im

    out = vr.compor(vr.criar("pokemon"), depois)(img)
    assert vistos == [list(H("2f55c0"))]                     # o recolor vem antes
    assert out.format() == img.format()


# ---------------------------------------------------------------- RC1: cores coerentes em todas as animações


def _quadros_da_tag(tag: str, n: int = 3) -> list[np.ndarray]:
    from wired import condessa_ator as ca
    at = ca.CondessaAtor(diretor=False, relogio=lambda: 0.0)
    t = at.folha.tags[tag]
    passo = max(1, (t.ate - t.de) // n)
    return [vr._np(at.quadros.imagem(i)) for i in range(t.de, t.ate + 1, passo)][:n]


def _hex(a: np.ndarray, sel: np.ndarray) -> np.ndarray:
    c = a[..., :3].astype(np.int32)
    return ((c[..., 0] << 16) | (c[..., 1] << 8) | c[..., 2])[sel]


@pytest.mark.parametrize("tag", ["pulinho", "terreno:petala", "fogueira:sentada", "escada:chegar-topo",
                                 "comer:comer-onigiri"])
def test_witcher_sem_rosa_claro_em_nenhuma_animacao(tag):
    """O rosa claro do cabelo (``c02d81``) não sobra em nenhum quadro, nem nas mechas soltas por cima do
    casaco nem colado no olho; só no brilho do broche (compacto). A pele fica."""
    for a in _quadros_da_tag(tag):
        out = vr.recolorir(a, vr.VISUAIS["witcher"], "witcher")
        op = out[..., 3] > 0
        sobra = op & (out[..., :3] == vr._h("c02d81")).all(-1)
        if sobra.any():   # só no brilho do broche (pedaço compacto de tom de cabelo)
            idx, cores = vr._indice_cores(a)
            tom = vr._onde(idx, [vr.familia(c) == "cabelo" for c in cores])
            for ys, xs in vr._componentes(tom):
                if sobra[ys, xs].any():
                    assert vr._compacto(ys, xs), tag
        pele = op & ((a[..., :3] == vr._h("c89c76")).all(-1) | (a[..., :3] == vr._h("d6b18d")).all(-1))
        assert (out[pele] == a[pele]).all(), tag


def test_witcher_traco_da_mao_nao_vira_cabelo():
    """Na sentada, as linhas dos dedos (tom escuro do cabelo cercado de pele, longe do cabelo claro) ficam
    no traço vinho, não viram listras prata; a sombra do cabelo sob o queixo vira cabelo."""
    for a in _quadros_da_tag("fogueira:sentada", 1):
        m = vr.mascaras(a)
        idx, cores = vr._indice_cores(a)
        pele = vr._onde(idx, [vr.familia(c) in ("pele", "rubor") for c in cores])
        cercado = vr._erodir(vr._dilatar(pele, vr.TRACO_PELE), vr.TRACO_PELE) & ~pele
        escuro = vr._onde(idx, ["{:02x}{:02x}{:02x}".format(*c) in vr.TRACO for c in cores])
        claro = vr._dilatar(vr._onde(idx, ["{:02x}{:02x}{:02x}".format(*c) in (vr.MECHA_CLARA, vr.MECHA_MEDIA)
                                           for c in cores]), 1)
        livres = [(ys, xs) for ys, xs in vr._componentes(cercado & escuro) if not claro[ys, xs].any()]
        assert livres and not any(m["cabelo"][ys, xs].any() for ys, xs in livres)


def test_olho_entreaberto_vira_dourado():
    """Sem as sementes da íris (olho entreaberto, ao deitar), o vermelho da íris com a bochecha embaixo
    ainda é olho e vira o dourado do bruxo."""
    achou = False
    for a in _quadros_da_tag("fogueira:deitar", 8):
        m = vr.mascaras(a)
        idx, cores = vr._indice_cores(a)
        sem = vr._onde(idx, ["{:02x}{:02x}{:02x}".format(*c) in vr.OLHO_SEMENTES for c in cores])
        if sem.any() or not m["olho"].any():
            continue
        out = vr.recolorir(a, vr.VISUAIS["witcher"], "witcher")
        cores_olho = {"{:02x}{:02x}{:02x}".format(*c) for c in out[m["olho"]][:, :3]}
        assert cores_olho <= set(vr.VISUAIS["witcher"]["olho"]) | {vr.PUPILA["witcher"]}
        achou = True
    assert achou


def test_pokemon_luvas_sem_dedos_nas_maos_e_so_nelas():
    """Luvas do protótipo 74 (esquecidas até 2026-12-01): as duas mãos do idle ganham a luva cinza-escura
    com os dedos de fora; rosto e joelhos continuam pele."""
    a = _quadros_da_tag("idle", 1)[0]
    out = vr.recolorir(a, vr.VISUAIS["pokemon"], "pokemon")
    luva = {int(h, 16) for h in vr.VISUAIS["pokemon"]["luvas"]}
    pinta = np.isin(_hex(out, np.ones(a.shape[:2], bool)).reshape(a.shape[:2]), list(luva)) & \
        ~np.isin(_hex(a, np.ones(a.shape[:2], bool)).reshape(a.shape[:2]), list(luva))
    maos = vr.mascara_maos(a)
    assert len(maos) == 2
    for m in maos:
        assert 0.4 < (pinta & m).sum() / m.sum() < 0.85        # luva, e os dedos de fora
    assert not (pinta & ~np.any(maos, axis=0)).any()          # só nas mãos
    ys = np.nonzero(a[..., 3])[0]
    assert (out[:ys.min() + 100] == vr.recolorir(a, {k: v for k, v in vr.VISUAIS["pokemon"].items()
                                                     if k != "luvas"})[:ys.min() + 100]).all()   # rosto igual
    joelho = np.zeros(a.shape[:2], bool)
    joelho[184:200] = True
    assert not (pinta & joelho).any()


def test_maos_sem_bordado_orelha_nem_barra_da_saia():
    """A máscara das mãos não pega pele que não é mão: o bordado claro do casaco, o traço rosado da barra
    da saia e do cabelo de costas, a orelha na sombra. No máximo as duas mãos, cada uma clara e tocando o
    fundo ou grande."""
    for tag in ("costas2:digitando", "escada:chegar-topo", "comer:comer-mastigar", "comer:cha-segurar",
                "terreno:parapeito", "thinking"):
        for a in _quadros_da_tag(tag, 4):
            maos = vr.mascara_maos(a)
            assert len(maos) <= 2, tag
            for m in maos:
                assert (a[m][:, :3].max(-1) >= vr.MAO_CLARA[0] * 255).mean() >= vr.MAO_CLARA[1], tag


def test_mao_levantada_tambem_ganha_luva():
    """Pedro (01/12): no acenar de frente a mão que acena estava sem luva (acima da faixa das mãos)."""
    for tag in ("acenar", "pulinho", "expr2:piscadinha"):
        no_alto = False
        for a in _quadros_da_tag(tag, 4):
            maos = vr.mascara_maos(a)
            ys = np.nonzero(a[..., 3])[0]
            assert len(maos) == 2, tag
            no_alto |= any(np.nonzero(m)[0].mean() < ys.min() + 0.25 * (ys.max() - ys.min()) for m in maos)
        assert no_alto, tag


def _quadros_de(tag: str, offs: range) -> list[np.ndarray]:
    from wired import condessa_ator as ca
    at = ca.CondessaAtor(diretor=False, relogio=lambda: 0.0)
    t = at.folha.tags[tag]
    return [vr._np(at.quadros.imagem(t.de + k)) for k in offs if t.de + k <= t.ate]


def test_comer_novo_luva_nas_duas_maos_sem_piscar():
    """Pedro (03/12): no comer novo a luva piscava: as mãos que seguram o onigiri na frente da barriga eram
    tomadas por joelho, e a que leva o onigiri à boca encosta no queixo e virava rosto. Nos quadros em que
    ela segura com as duas mãos, as duas têm luva (achadas pela regra da frente)."""
    for offs in (range(24, 37, 3), range(73, 80), range(93, 113, 4)):    # segurar, morder, mãos na barriga
        for a in _quadros_de("comer2:comer-onigiri", offs):
            maos = vr._maos(a)
            assert len(maos) == 2
            assert all(nova for _, nova in maos)


def test_mao_na_boca_ganha_luva():
    """Rir, bocejar e o chá: a mão inteira na boca (perto do rosto, ≥ ``MAO_BOCA_MIN`` px) tem luva, como
    a outra mão no mesmo quadro."""
    for tag, k in (("expr2:rindo", 8), ("expr2:bocejo", 10), ("alert", 5), ("comer:tomar-cha", 8)):
        a = _quadros_de(tag, range(k, k + 1))[0]
        assert any(nova for _, nova in vr._maos(a)), tag


def test_regra_da_frente_nao_mexe_nas_maos_que_ja_tinham_luva():
    """Nas poses de sempre (idle, andar, acenar) as mãos e as luvas ficam iguais, pixel a pixel."""
    for tag in ("idle", "andar", "acenar", "comer:cha-segurar"):
        for a in _quadros_da_tag(tag, 2):
            assert not any(nova for _, nova in vr._maos(a)), tag


def test_pc_mao_de_tras_na_sombra_ganha_luva():
    """Sentada no PC, teclando: a 2ª mão, atrás e na sombra, aparece por cima da manga e ganha luva (só
    nesta folha; nas outras a mão na sombra segue sem luva, como o Pedro pediu em 02/12)."""
    for a0 in _quadros_de("pcsentada:teclar", range(4, 26, 3)):
        a, pc = vr._iguais(a0)
        assert pc
        maos = vr.mascara_maos(a, pc)
        assert len(maos) == 2
        out = vr.recolorir(a0, vr.VISUAIS["pokemon"], "pokemon")
        luva = {int(h, 16) for h in vr.VISUAIS["pokemon"]["luvas"]}
        for m in maos:
            assert np.isin(_hex(out, m), list(luva)).any()
