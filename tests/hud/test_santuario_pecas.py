"""E0+E1 do santuário em peças: a tabela coerente, os temas, o fallback e a config (sem Qt)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from wired import santuario_pecas as pc
from wired import santuario_pecas_medidas as md
from wired import santuario_pontos as sp

W, H = sp.QHD


def _dentro(caixa, a) -> bool:
    x, y, w, h = caixa
    pts = {
        "ponto": lambda v: [v],
        "linha_y": lambda v: [(v[1], v[0]), (v[2], v[0])],
        "linha_x": lambda v: [(v[0], v[1]), (v[0], v[2])],
        "caixa": lambda v: [(v[0], v[1]), (v[0] + v[2] - 1, v[1] + v[3] - 1)],
    }[a.tipo](a.valor)
    return all(x <= px <= x + w and y <= py <= y + h for px, py in pts)


# ---------------------------------------------------------------- a tabela


def test_27_pecas_ordens_unicas_e_na_ordem():
    assert len(pc.PECAS) == 27
    assert [p.ordem for p in pc.PECAS] == list(range(1, 28))
    assert [p.ordem for p in pc.PECAS_MOLDURAS] == [1, 2]
    nomes = [p.nome for p in pc.PECAS + pc.PECAS_MOLDURAS]
    assert len(set(nomes)) == len(nomes)
    assert all(pc.nome_valido(n) for n in nomes)


def test_campos_validos():
    for p in pc.PECAS + pc.PECAS_MOLDURAS:
        assert p.plano in pc.PLANOS, p.nome
        assert p.modo in pc.MODOS, p.nome
    assert {p.nome for p in pc.PECAS if p.plano == "frente"} == {
        "viga-cima",
        "guarda-corpo-cima",
        "vasinhos",
        "braseiro",
    }
    assert all(p.plano == "molduras" for p in pc.PECAS_MOLDURAS)


def test_caixas_dentro_da_tela():
    for p in pc.PECAS + pc.PECAS_MOLDURAS:
        x, y, w, h = p.caixa
        assert w > 0 and h > 0, p.nome
        assert 0 <= x and 0 <= y and x + w <= W and y + h <= H, p.nome
        for parte in p.partes:
            assert _dentro(p.caixa, pc.Ancora("parte", "caixa", parte)), p.nome


def test_ancoras_dentro_das_caixas():
    for p in pc.PECAS + pc.PECAS_MOLDURAS:
        for a in p.ancoras:
            assert a.tipo in ("ponto", "linha_y", "linha_x", "caixa")
            assert a.tol >= 0
            assert _dentro(p.caixa, a), f"{p.nome}.{a.nome}"


def test_grupos_do_design():
    assert pc.GRUPOS["estrutura"] == ("paredes", "madeira", "escada-lateral")
    assert pc.GRUPOS["pisos"] == ("piso-baixo", "viga-cima")
    assert set(pc.GRUPOS["guarda-corpos"]) == {"guarda-corpo-baixo", "guarda-corpo-cima"}
    assert len(pc.GRUPOS["lanternas"]) == 6
    assert "vasinhos" in pc.GRUPOS["vasos"] and len(pc.GRUPOS["vasos"]) == 6
    assert set(pc.GRUPOS["decoracao"]) == {"correntes", "estandarte", "sakura", "trepadeiras", "flores"}
    assert pc.GRUPOS["molduras"] == ("placa", "musgo")
    assert not set(pc.GRUPOS) & set(pc.POR_NOME)  # grupo e peça não se confundem na config


def test_vivas_e_pilha_parada():
    vivas = {p.nome for p in pc.PECAS if p.viva}
    assert vivas == {
        *pc.GRUPOS["lanternas"],
        *(f"vaso-{n}" for n in sp.VASOS),
        "quiosque",
        "estandarte",
        "sakura",
        "flores",
    }
    assert "braseiro" not in pc.PILHA_PARADA and "escada" in pc.PILHA_PARADA
    for nome in pc.NA_FRENTE_CIMA:  # o recorte FRENTE_CIMA pega as peças da frente lá de cima
        x, y, w, h = pc.POR_NOME[nome].caixa
        fx, fy = sp.FRENTE_CIMA_XY
        fw, fh = sp.FRENTE_CIMA_TAM
        assert fx <= x and fy <= y and x + w <= fx + fw and y + h <= fy + fh, nome


def test_medidas_da_e0():
    d = md.ESCADA_DEGRAUS
    assert list(d) == sorted(d) and sp.ESCADA_TOPO < d[0] and d[-1] < sp.ESCADA_PE
    assert all(25 <= b - a <= 60 for a, b in zip(d, d[1:], strict=False))
    assert abs(md.QUIOSQUE_PE - 984) <= 2
    assert md.GUARDA_CIMA_TOPO < md.GUARDA_CIMA_BASE <= md.VIGA_CIMA[0] < md.VIGA_CIMA[1]
    for nome, (gx, gy) in md.LANTERNA_GANCHO.items():
        vx, vy, vw, _ = sp.LANTERNAS[nome]["vidro"]
        assert vx - 5 <= gx <= vx + vw + 5 and gy < vy, nome
    for nome, fundo in md.VASO_FUNDO.items():
        assert fundo >= sp.VASOS[nome]["pe"][1], nome
    qx, qy, qw, _ = sp.QUIOSQUE_TELA
    digitar = next(a for a in pc.POR_NOME["quiosque"].ancoras if a.nome == "digitar").valor
    assert digitar[1] > qy  # as mãos ficam abaixo do topo da tela
    assert max(c[1] + c[3] for c in md.CORRENTES) - md.PLACA_ANTIGA[1] >= 3  # sobreposição para o parallax


# ---------------------------------------------------------------- temas e fallback


def _tema(
    raiz: Path,
    nome: str,
    pecas: dict[str, str] | None = None,
    herda: str | None = None,
    conferencia: bool = True,
    resultado: str = "ok",
) -> Path:
    pasta = raiz / nome
    pasta.mkdir(parents=True)
    toml = f'nome = "{nome}"\n' + (f'herda = "{herda}"\n' if herda else "")
    (pasta / "tema.toml").write_text(toml, encoding="utf-8")
    conf = {}
    for peca, conteudo in (pecas or {}).items():
        (pasta / f"{peca}.png").write_bytes(conteudo.encode())
        conf[peca] = {
            "resultado": resultado,
            "caixa": list(pc.POR_NOME[peca].caixa),
            "sha256": hashlib.sha256(conteudo.encode()).hexdigest(),
        }
    if conferencia:
        (pasta / "conferencia.json").write_text(json.dumps({"tema": nome, "pecas": conf}), encoding="utf-8")
    return pasta


@pytest.fixture
def raiz(tmp_path: Path) -> Path:
    r = tmp_path / "temas"
    r.mkdir()
    return r


def test_sem_config_tudo_na_base(raiz):
    esc = pc.montar(pc.ConfigPecas(), [raiz])
    assert len(esc) == 29
    assert all(e.tema == pc.BASE and e.caminho == pc.PASTA_BASE / f"{n}.png" for n, e in esc.items())


def test_tema_troca_so_o_que_tem(raiz):
    _tema(raiz, "futurista", {"escada": "a", "quiosque": "b"})
    cfg = pc.ConfigPecas("futurista")
    assert pc.escolher("escada", cfg, [raiz]).tema == "futurista"
    assert pc.escolher("quiosque", cfg, [raiz]).caminho == raiz / "futurista" / "quiosque.png"
    assert pc.escolher("madeira", cfg, [raiz]).tema == pc.BASE


def test_cadeia_peca_grupo_tema_herda_base(raiz):
    _tema(raiz, "neon", {"lanterna-cima-esq": "n", "escada": "n"})
    _tema(raiz, "futurista", {"escada": "f", "vaso-cima-esq": "f"}, herda="neon")
    _tema(raiz, "outono", {"lanterna-cima-esq": "o", "sakura": "o"})
    cfg = pc.ConfigPecas("futurista", {"sakura": "outono", "lanternas": "outono", "escada": "base"})
    assert pc.cadeia_peca("lanterna-cima-esq", cfg, [raiz]) == ["outono", "futurista", "neon", "base"]
    assert pc.escolher("lanterna-cima-esq", cfg, [raiz]).tema == "outono"  # o grupo
    assert pc.escolher("lanterna-cima-dir", cfg, [raiz]).tema == pc.BASE  # ninguém tem
    assert pc.escolher("sakura", cfg, [raiz]).tema == "outono"  # a peça
    assert pc.escolher("vaso-cima-esq", cfg, [raiz]).tema == "futurista"  # o tema
    assert pc.escolher("escada", cfg, [raiz]).tema == pc.BASE  # troca para a base corta a cadeia
    cfg2 = pc.ConfigPecas("futurista")
    assert pc.escolher("lanterna-cima-esq", cfg2, [raiz]).tema == "neon"  # herda


def test_nome_desconhecido_cai_na_base(raiz):
    cfg = pc.ConfigPecas("nao-existe", {"escada": "tambem-nao"})
    assert pc.cadeia_peca("escada", cfg, [raiz]) == [pc.BASE]
    assert pc.escolher("escada", cfg, [raiz]).tema == pc.BASE
    assert pc.carregar_tema("../fora", [raiz]) is None


def test_tema_sem_conferencia_nao_entra(raiz):
    _tema(raiz, "cru", {"escada": "x"}, conferencia=False)
    assert pc.escolher("escada", pc.ConfigPecas("cru"), [raiz]).tema == pc.BASE


def test_conferencia_falha_hash_ou_caixa_cai_na_base(raiz):
    _tema(raiz, "ruim", {"escada": "x"}, resultado="falha")
    assert pc.escolher("escada", pc.ConfigPecas("ruim"), [raiz]).tema == pc.BASE
    pasta = _tema(raiz, "mexido", {"escada": "x", "quiosque": "y"})
    (pasta / "escada.png").write_bytes(b"outro")  # mudou depois da conferência
    conf = json.loads((pasta / "conferencia.json").read_text())
    conf["pecas"]["quiosque"]["caixa"] = [0, 0, 1, 1]
    (pasta / "conferencia.json").write_text(json.dumps(conf))
    cfg = pc.ConfigPecas("mexido")
    assert pc.escolher("escada", cfg, [raiz]).tema == pc.BASE
    assert pc.escolher("escada", cfg, [raiz], conferir_hash=False).tema == "mexido"
    assert pc.escolher("quiosque", cfg, [raiz]).tema == pc.BASE


def test_heranca_em_ciclo_termina(raiz):
    _tema(raiz, "a", {"escada": "a"}, herda="b")
    _tema(raiz, "b", {"madeira": "b"}, herda="a")
    assert pc.cadeia_temas("a", [raiz]) == ["a", "b", pc.BASE]
    assert pc.escolher("madeira", pc.ConfigPecas("a"), [raiz]).tema == "b"


def test_fora_do_repo_vem_antes(raiz, tmp_path, monkeypatch):
    monkeypatch.setenv(pc.ENV_DIR, str(tmp_path / "fora"))
    assert pc.pastas_temas() == [tmp_path / "fora" / "temas", pc.PASTA_TEMAS_REPO]
    fora = tmp_path / "fora" / "temas"
    fora.mkdir(parents=True)
    _tema(fora, "x", {"escada": "fora"})
    _tema(raiz, "x", {"escada": "repo"})
    assert pc.escolher("escada", pc.ConfigPecas("x"), [fora, raiz]).caminho == fora / "x" / "escada.png"


# ---------------------------------------------------------------- config


def test_config(tmp_path, monkeypatch):
    monkeypatch.delenv(pc.ENV_TEMA, raising=False)
    cfg = tmp_path / "config.toml"
    cfg.write_text(
        '[hud]\nsantuario_tema = "futurista"\n\n[hud.santuario_pecas]\nlanternas = "futurista"\n'
        'escada = "base"\nnao-e-peca = "x"\nquiosque = "../x"\n',
        encoding="utf-8",
    )
    c = pc.ler_config(cfg)
    assert c.tema == "futurista"
    assert c.trocas == {"lanternas": "futurista", "escada": "base"}
    monkeypatch.setenv(pc.ENV_TEMA, "neon")
    assert pc.ler_config(cfg).tema == "neon"


def test_config_ausente_ou_ruim(tmp_path, monkeypatch):
    monkeypatch.delenv(pc.ENV_TEMA, raising=False)
    assert pc.ler_config(tmp_path / "nao.toml") == pc.ConfigPecas()
    ruim = tmp_path / "ruim.toml"
    ruim.write_text("[hud\n", encoding="utf-8")
    assert pc.ler_config(ruim) == pc.ConfigPecas()
    inval = tmp_path / "inval.toml"
    inval.write_text('[hud]\nsantuario_tema = "Não Vale"\n', encoding="utf-8")
    assert pc.ler_config(inval).tema == pc.BASE
