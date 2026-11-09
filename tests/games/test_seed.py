"""Seed do que o Pedro já contou (IL6.2, spec §17.5, DSJ5, D28, CA-I51)."""

from __future__ import annotations

from pathlib import Path

import pytest

from magi.games import seed
from magi.games.tipos import Jogo, StatusJogo, chave_local
from magi.memory.game_status_repo import InMemoryStatusRepo


class BibliotecaFalsa:
    """``Biblioteca`` com notas fixas por nome (0..1)."""

    aproximada = True
    aviso = ""

    def __init__(self, notas: dict[str, tuple[Jogo, float]]) -> None:
        self._notas = notas
        self.pedidos: list[str] = []

    def jogos(self) -> list[Jogo]:
        return [j for j, _ in self._notas.values()]

    def achar(self, nome: str, limite: int = 3) -> list[tuple[Jogo, float]]:
        self.pedidos.append(nome)
        return [self._notas[nome]] if nome in self._notas else []


RDR2 = Jogo("steam:1174180", "Red Dead Redemption 2", appid=1174180)
QUASE = Jogo("steam:99", "Ghost Recon", appid=99)


def _toml(tmp_path: Path, texto: str) -> Path:
    p = tmp_path / "seed.toml"
    p.write_text(texto, encoding="utf-8")
    return p


async def test_seed_real_casa_e_cai_para_local():
    bib = BibliotecaFalsa({
        "Red Dead Redemption 2": (RDR2, 1.0),
        "Ghost of Tsushima": (QUASE, 0.84),     # abaixo de 0,85: não casa
        "Subnautica": (Jogo("steam:264710", "Subnautica", appid=264710), 0.85),
    })
    repo = InMemoryStatusRepo()
    n = await seed.aplicar_seed(repo, bib)
    assert n == 15
    rdr = await repo.get("steam:1174180")
    assert (rdr.nome, rdr.status, rdr.gosto, rdr.fonte) == ("Red Dead Redemption 2", "zerado", 2, "fala")
    assert (await repo.get("steam:264710")).status == "zerado"
    assert await repo.get("steam:99") is None
    got = await repo.get(chave_local("Ghost of Tsushima"))
    assert got.chave == "local:ghost-of-tsushima" and got.nome == "Ghost of Tsushima"
    und = await repo.get(chave_local("Undertale"))
    assert (und.status, und.gosto) == (None, 1)
    assert all(s.fonte == "fala" for s in await repo.todos())

    # 2ª chamada com a mesma versão: nada
    antes = await repo.todos()
    assert await seed.aplicar_seed(repo, bib) == 0
    assert await repo.todos() == antes
    # versão nova roda de novo
    assert await seed.aplicar_seed(repo, bib, versao=2) == 15


async def test_seed_nao_apaga_o_que_ja_tem_e_ignora_invalidos(tmp_path):
    p = _toml(tmp_path, '''
versao = 1
[[jogo]]
nome = "Jogo Bom"
gosto = 2
[[jogo]]
nome = "Jogo Ruim"
status = "platinado"
gosto = 9
[[jogo]]
status = "zerado"
''')
    bib = BibliotecaFalsa({"Jogo Bom": (Jogo("steam:5", "Jogo Bom", appid=5), 0.9)})
    repo = InMemoryStatusRepo()
    await repo.marcar(StatusJogo("steam:5", "Jogo Bom", status="zerado"))
    assert await seed.aplicar_seed(repo, bib, caminho=p) == 2  # o sem nome fica de fora
    bom = await repo.get("steam:5")
    assert (bom.status, bom.gosto) == ("zerado", 2)
    ruim = await repo.get("local:jogo-ruim")
    assert (ruim.status, ruim.gosto) == (None, None)


async def test_seed_arquivo_ausente(tmp_path):
    repo = InMemoryStatusRepo()
    assert await seed.aplicar_seed(repo, BibliotecaFalsa({}), caminho=tmp_path / "nao.toml") == 0
    assert seed.pesos_tag(tmp_path / "nao.toml") == {}


def test_pesos_tag():
    pesos = seed.pesos_tag()
    assert len(pesos) == 10
    assert pesos["RPG"] == pytest.approx(0.8) and pesos["Open World"] == pytest.approx(1.0)
    assert all(isinstance(v, float) for v in pesos.values())


def test_pesos_tag_invalido(tmp_path):
    p = _toml(tmp_path, '[tags]\n"A" = 1\n"B" = "muito"\n')
    assert seed.pesos_tag(p) == {"A": 1.0}
