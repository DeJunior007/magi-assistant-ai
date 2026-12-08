"""I4 do SDD ``santuario-cenario-inteiro`` (§5): a T1 de um cenário inteiro e a conferência dele
(``santuario_inteiro_check``). Uma regra por teste, com o loft SINTÉTICO (``santuario_inteiro_sintetico``) e
números inventados, num ``tmp_path``."""

from __future__ import annotations

import copy
import json
import sys
import tomllib
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from wired import geometria_tema as gt
from wired import santuario_pecas as pc

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_inteiro_check as ic  # noqa: E402
import santuario_inteiro_sintetico as sint  # noqa: E402
import santuario_pecas_tema as t1  # noqa: E402

NOME = sint.NOME


def _tabelas(**geo) -> dict:
    return tomllib.loads(sint.tema_toml()) | ({"geometria": sint.GEOMETRIA | geo} if geo else {})


def _est() -> np.ndarray:
    return sint._estrutura()


def _por_cima(est=None) -> dict:
    est = _est() if est is None else est
    x, y, w, h = sint.POR_CIMA
    cheio = np.pad(est[y:y + h, x:x + w], ((y, 1440 - y - h), (x, 2560 - x - w), (0, 0)))
    return {"cima": ic.recortar(cheio)}


def _conferir(tabelas=None, est=None, planos=None, por_cima=None, molduras=None, res=None):
    est = _est() if est is None else est
    return ic.conferir(NOME, tabelas or _tabelas(), est, planos or {}, _por_cima(est) if por_cima is None
                       else por_cima, molduras or [], res)


def _instalar(tmp_path, **kw) -> Path:
    assert sint.instalar(tmp_path / "temas", **kw) == 0
    return tmp_path / "temas"


# ---------------------------------------------------------------- a T1 inteira


def test_a_t1_instala_e_o_hud_monta(tmp_path):
    raiz = _instalar(tmp_path, previa=tmp_path / "previa.png")
    pasta = raiz / NOME
    assert {p.name for p in pasta.iterdir()} >= {"ceu.png", "estrutura-inteira.png", "por-cima-cima.png",
                                                  "tema.toml", "conferencia.json"}
    conf = json.loads((pasta / "conferencia.json").read_text(encoding="utf-8"))
    assert conf["cenario"]["resultado"] == "ok"
    assert conf["cenario"]["por_cima"]["cima"]["caixa"][:2] == [780, 470]
    m = pc.resolver(pc.ConfigPecas(NOME), [raiz])
    assert m.inteiro and m.geometria is not None and m.geometria.tema == NOME
    assert Image.open(tmp_path / "previa.png").size == pc.TELA


def test_a_t1_guarda_as_tabelas_numa_segunda_rodada(tmp_path):
    """Refazer só o céu não apaga o ``[cenario]``, a ``[geometria]`` nem o ``por-cima``; o hash continua o
    mesmo e o HUD continua montando."""
    raiz = _instalar(tmp_path)
    antes = tomllib.loads((raiz / NOME / "tema.toml").read_text(encoding="utf-8"))
    origem = tmp_path / "so-ceu"
    sint.gravar(origem)
    (origem / "tema.toml").unlink()
    (origem / "cenario" / "estrutura.png").unlink()
    (origem / "cenario" / "por-cima-cima.png").unlink()
    assert t1.main([str(origem), "--nome", NOME, "--destino", str(raiz), "--instalar"]) == 0
    depois = tomllib.loads((raiz / NOME / "tema.toml").read_text(encoding="utf-8"))
    tabelas = t1.TABELAS
    assert {k: depois[k] for k in tabelas if k in depois} == {k: antes[k] for k in tabelas if k in antes}
    assert pc.resolver(pc.ConfigPecas(NOME), [raiz]).inteiro


def test_o_toml_regravado_e_o_mesmo(tmp_path):
    t = _tabelas()
    t["vaga"] = [{"nome": "cartaz", "caixa": [1000, 700, 200, 150]}]
    t["cenario"]["elemento"] = [{"nome": "lareira", "folha": "lareira.png", "x": 1640, "y": 860}]
    texto = t1.tabela_toml("cenario", t["cenario"]) + t1.tabela_toml("geometria", t["geometria"]) + \
        t1._tabelas_toml("vaga", t["vaga"])
    volta = tomllib.loads(texto)
    assert volta == {k: t[k] for k in ("cenario", "geometria", "vaga")}
    h = gt.hash_normalizado(t["geometria"], t["vaga"])
    assert gt.hash_normalizado(volta["geometria"], volta["vaga"]) == h


def test_o_por_cima_recortado_com_o_canto_no_toml(tmp_path):
    origem = sint.gravar(tmp_path / "origem")
    por_cima, erros = t1.preparar_por_cima(origem, tomllib.loads((origem / "tema.toml").read_text("utf-8")))
    assert erros == [] and por_cima["cima"][1:] == (780, 470)
    sem_canto = tomllib.loads(sint.tema_toml())
    del sem_canto["cenario"]["por_cima"]
    _, erros = t1.preparar_por_cima(origem, sem_canto)
    assert erros and "sem x e y" in erros[0]


def test_o_por_cima_em_tela_inteira_e_recortado(tmp_path):
    origem = sint.gravar(tmp_path / "origem")
    est = _est()
    x, y, w, h = sint.POR_CIMA
    cheio = np.zeros_like(est)
    cheio[y:y + h, x:x + w] = est[y:y + h, x:x + w]
    Image.fromarray(cheio).save(origem / "cenario" / "por-cima-cima.png")
    por_cima, erros = t1.preparar_por_cima(origem, {})
    img, px, py = por_cima["cima"]
    assert erros == [] and (px, py) == (x, y) and img.shape[1] == w


def test_uma_falha_derruba_a_estrutura_e_o_hud_fica_no_quarto(tmp_path):
    origem = sint.gravar(tmp_path / "origem")
    t = (origem / "tema.toml").read_text(encoding="utf-8")
    (origem / "tema.toml").write_text(t.replace("cima = 560", "cima = 300"), encoding="utf-8")
    raiz = tmp_path / "temas"
    assert t1.main([str(origem), "--nome", NOME, "--destino", str(raiz), "--instalar"]) == 1
    conf = json.loads((raiz / NOME / "conferencia.json").read_text(encoding="utf-8"))
    assert conf["cenario"]["resultado"] == "falha"
    assert conf["pecas"][pc.ESTRUTURA]["resultado"] == "falha"
    assert not pc.resolver(pc.ConfigPecas(NOME), [raiz]).inteiro


def test_o_plano_do_inteiro_nao_precisa_da_borda_de_baixo():
    """No inteiro, um plano do fundo pode acabar acima da borda de baixo (o vão acaba antes)."""
    img = np.zeros((1440, 2560, 4), np.uint8)
    img[400:1100] = 255
    p = pc.POR_NOME["ceu-perto"]
    assert t1.conferir_absoluta(p, img).resultado == "falha"
    assert t1.conferir_absoluta(p, img, inteiro=True).resultado == "ok"


# ---------------------------------------------------------------- as regras do §5


def test_ok():
    r, geo = _conferir()
    assert r.resultado == "ok", r.motivos
    assert geo is not None and geo.tema == NOME


def test_sem_estrutura_ou_de_outro_tamanho():
    r, _ = ic.conferir(NOME, _tabelas(), None, {}, {}, [])
    assert r.resultado == "falha"
    r, _ = _conferir(est=np.zeros((1080, 1920, 4), np.uint8))
    assert r.resultado == "falha" and "2560" in r.motivos[0]


def test_estrutura_com_alfa_no_meio():
    est = _est()
    est[100:110, 100:110, 3] = 128
    r, _ = _conferir(est=est)
    assert r.resultado == "falha" and any("alfa entre" in m for m in r.motivos)


def test_o_plano_desce_ate_a_borda_dos_vaos():
    """Cada plano, onde aparece num vão, desce sem buraco até a borda de baixo dele (+ a folga da câmera)."""
    bom = np.zeros((1440, 2560, 4), np.uint8)
    bom[300:1100, :, 3] = 255                      # do meio da janela de cima até abaixo da de baixo
    r, _ = _conferir(planos={"ceu-perto": bom})
    assert r.resultado == "ok", r.motivos
    curto = bom.copy()
    curto[940:, :, 3] = 0                          # para 20 px antes da borda da janela de baixo (960)
    res = {"ceu-perto": __import__("santuario_pecas_check").Resultado()}
    r, _ = _conferir(planos={"ceu-perto": curto}, res=res)
    assert r.resultado == "falha" and res["ceu-perto"].resultado == "falha"
    sem_folga = bom.copy()
    sem_folga[960 + ic.FOLGA_CAMERA - 10:, :, 3] = 0   # até a borda, mas sem a folga da câmera
    r, _ = _conferir(planos={"ceu-perto": sem_folga})
    assert r.resultado == "falha"
    ceu_no_meio = bom.copy()
    ceu_no_meio[700:720, 400:403, 3] = 0           # (I10) o céu entre dois prédios, no meio do plano: é arte
    r, _ = _conferir(planos={"ceu-perto": ceu_no_meio})
    assert r.resultado == "ok", r.motivos


def test_o_plano_longe_aceita_ceu_nos_vaos():
    """O ``longe`` pode deixar o céu aparecer num vão (atrás dele só há o céu); o ``perto``, não."""
    com_ceu = np.zeros((1440, 2560, 4), np.uint8)
    com_ceu[300:1100, :, 3] = 255
    com_ceu[500:1100, 1600:1630, 3] = 0            # o vão entre as pontas da coroa, até abaixo da janela
    assert ic.PLANOS_COM_CEU == ("ceu-longe", "ceu-longe-dia", "ceu-longe-tarde")
    for peca in ic.PLANOS_COM_CEU:
        res = {peca: __import__("santuario_pecas_check").Resultado()}
        r, _ = _conferir(planos={peca: com_ceu}, res=res)
        assert r.resultado == "ok" and res[peca].resultado == "ok", (peca, r.motivos)
    curto = com_ceu.copy()
    curto[940:, :, 3] = 0                          # o longe que acaba antes da borda: também passa
    assert _conferir(planos={"ceu-longe": curto})[0].resultado == "ok"
    r, _ = _conferir(planos={"ceu-perto": com_ceu})
    assert r.resultado == "falha" and any(m.startswith("ceu-perto:") for m in r.motivos)


def test_o_por_cima_e_recorte_da_estrutura():
    est = _est()
    pcs = _por_cima(est)
    img, x, y = pcs["cima"]
    outra = img.copy()
    outra[..., :3] = 255 - outra[..., :3]
    r, _ = _conferir(por_cima={"cima": (outra, x, y)})
    assert r.resultado == "falha" and any("outra cor" in m for m in r.motivos)
    r, _ = _conferir(por_cima={"cima": (img, x, y - 300)})     # sobe para a janela: fora do alfa
    assert r.resultado == "falha" and any("fora do alfa" in m for m in r.motivos)
    r, _ = _conferir(por_cima={})
    assert r.resultado == "falha" and any("não veio o arquivo" in m for m in r.motivos)


def test_o_piso_pousa_na_estrutura():
    r, _ = _conferir(_tabelas(pisos={"baixo": 990, "cima": 300}))    # o piso de cima no meio da janela
    assert r.resultado == "falha" and any("piso cima" in m for m in r.motivos)


def test_a_geometria_invalida_falha():
    r, geo = _conferir(_tabelas(rotinas={"noite": "cozinha"}))
    assert geo is None and r.resultado == "falha" and any(m.startswith("geometria:") for m in r.motivos)


def test_a_borda_dos_pets_atras_das_molduras():
    mold = np.zeros((1440, 2560), np.uint8)
    mold[:, :800] = 255                              # a moldura cobre até x 800
    r, _ = _conferir(molduras=[mold])
    assert r.resultado == "ok", r.motivos
    mold[:, 600:] = 0                                # a moldura só até x 600: o pet em 690 aparece
    r, _ = _conferir(molduras=[mold])
    assert r.resultado == "aviso" and any("borda dos pets" in m for m in r.motivos)


def test_a_borda_do_quarto_passa_nas_molduras_de_hoje():
    from wired import geometria as G

    mold = t1._alfa_de(pc.PASTA_IMAGENS / "molduras.webp")
    for b in G.SANTUARIO.bordas.values():
        for piso in b.pisos:
            assert not ic.borda_aparece(round(b.x / 0.75), round(G.SANTUARIO.pisos[piso] / 0.75), [mold])


def test_vagas_poleiros_e_luzes_sobre_a_estrutura():
    t = _tabelas(poleiro=[{"nome": "viga", "grupo": "alto", "x": 1300, "y": 300}])    # no céu
    t["vaga"] = [{"nome": "cartaz", "caixa": [1000, 200, 200, 150]}]                    # na janela
    t["cenario"]["luz"] = [{"nome": "spot", "x": 3000, "y": 600}]                       # fora da tela
    r, _ = _conferir(t)
    assert r.resultado == "aviso"
    assert {m.split(" ")[0] for m in r.motivos} == {"poleiro", "vaga", "luz"}


def test_animado_na_frente_com_o_fundo_de_outro_tema():
    t = copy.deepcopy(_tabelas())
    t["fundo"] = {"animado": [{"nome": "letreiro", "plano": "frente"}]}
    assert _conferir(t)[0].resultado == "ok"
    t["cenario"]["fundo"] = "outro-ceu"
    r, _ = _conferir(t)
    assert r.resultado == "aviso" and "fundo.animado" in r.motivos[0]


@pytest.mark.parametrize("vao", [False, True])
def test_plano_nos_vaos(vao):
    v = np.zeros((100, 10), bool)
    if vao:
        v[20:50, 3] = True
    alfa = np.zeros((100, 10), np.uint8)
    alfa[30:90] = 255
    n, ruins = ic.plano_nos_vaos(alfa, v, folga=10)
    assert (n, ruins) == ((1, 0) if vao else (0, 0))
