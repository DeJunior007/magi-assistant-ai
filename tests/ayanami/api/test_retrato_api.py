"""``/v1/retrato*`` (M1.3; condessa-celular spec §9.3; CA-M27 parte retrato, CA-M29, CA-M31).

Arte sintética (a do ``tests/ayanami/test_retrato.py``); nunca a do Pedro.
"""

from __future__ import annotations

import hashlib
import json

import pytest
from procrastinate import testing

from ayanami import fila, retrato
from tests.ayanami.test_retrato import _info, arte, tar_zst

pytestmark = pytest.mark.pg


@pytest.fixture
def montar(fazer_app, db, tmp_path):
    def fazer():
        app = fazer_app(db)
        app.state.ctx.extras["dados"] = str(tmp_path)
        app.state.ctx.extras["fila"] = fila.montar(None, testing.InMemoryConnector(), periodicas=False)
        return app

    return fazer


def _cab(corpo: bytes, sha: str | None = None) -> dict[str, str]:
    return {"X-Sha256": sha or hashlib.sha256(corpo).hexdigest(), "Content-Type": "application/octet-stream"}


def _jobs(app):
    return [(j["task_name"], j["args"]) for j in app.state.ctx.extras["fila"].connector.jobs.values()]


def _arquivos(tmp_path):
    return sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file())


async def test_put_202_enfileira_e_409_mesma_versao(montar, cliente, novo_token, db, tmp_path):
    app = montar()
    corpo = tar_zst(arte(onnx=False))
    sha = hashlib.sha256(corpo).hexdigest()
    async with cliente(app, novo_token("pc1", "pc")) as c:
        r = await c.put("/v1/retrato", content=corpo, headers=_cab(corpo))
        assert r.status_code == 202, r.text
        assert r.json()["versao"] == sha and isinstance(r.json()["job"], int)
        r2 = await c.put("/v1/retrato", content=corpo, headers=_cab(corpo))
        assert r2.status_code == 409 and r2.json()["erro"] == "mesma_versao"
    assert _jobs(app) == [("retrato.gerar", {"versao": sha})]
    assert _arquivos(tmp_path) == [f"retrato/{sha}/original.tar.zst"]
    with db.connection() as conn:
        linhas = conn.execute("SELECT resumo, ok FROM auditoria WHERE tipo = 'retrato'").fetchall()
    assert linhas == [(f"recebido: {len(corpo)} bytes", True)]


async def test_put_sha_errado_400_e_apaga(montar, cliente, novo_token, tmp_path):
    app = montar()
    corpo = tar_zst(arte(onnx=False))
    async with cliente(app, novo_token("pc1", "pc")) as c:
        r = await c.put("/v1/retrato", content=corpo, headers=_cab(corpo, "0" * 64))
        assert r.status_code == 400 and r.json()["erro"] == "sha256_diferente"
        r = await c.put("/v1/retrato", content=corpo, headers=_cab(corpo, "xyz"))
        assert r.status_code == 400 and r.json()["erro"] == "cabecalho_invalido"
    assert _arquivos(tmp_path) == [] and _jobs(app) == []


@pytest.mark.parametrize("extra", [
    _info("../fora.txt"), _info("parts/l.png", b"2", "../../x"), _info("estranho.bin"),
])
async def test_put_tar_invalido_422_nada_fica(montar, cliente, novo_token, tmp_path, extra):
    app = montar()
    corpo = tar_zst({"portrait.toml": b"", "parts/back.png": b"p"}, [extra])
    async with cliente(app, novo_token("pc1", "pc")) as c:
        r = await c.put("/v1/retrato", content=corpo, headers=_cab(corpo))
    assert r.status_code == 422 and r.json()["erro"] == "tar_invalido"
    assert _arquivos(tmp_path) == [] and _jobs(app) == []


async def test_escopos_put_e_get(montar, cliente, novo_token, tmp_path):
    app = montar()
    corpo = tar_zst({"portrait.toml": b"", "parts/back.png": b"p"})
    async with cliente(app, novo_token("cel", "celular")) as c:
        r = await c.put("/v1/retrato", content=corpo, headers=_cab(corpo))
        assert r.status_code == 403 and r.json()["erro"] == "tipo_proibido"
    async with cliente(app, novo_token("cel-antigo", "celular", ["conversa"])) as c:
        assert (await c.get("/v1/retrato/versao")).status_code == 404  # autenticado, sem retrato
    async with cliente(app, novo_token("pc-antigo", "pc", ["backup"])) as c:
        assert (await c.put("/v1/retrato", content=corpo, headers=_cab(corpo))).status_code == 202


def _gerado(tmp_path) -> str:
    raiz = tmp_path / "retrato"
    corpo = tar_zst(arte())
    versao = hashlib.sha256(corpo).hexdigest()
    (raiz / versao).mkdir(parents=True)
    (raiz / versao / retrato.ORIGINAL).write_bytes(corpo)
    retrato.gerar_versao(raiz, versao)
    retrato.publicar(raiz, versao)
    return versao


async def test_versao_pacote_range_e_lado(montar, cliente, novo_token, tmp_path):
    app = montar()
    versao = _gerado(tmp_path)
    pacote = (tmp_path / "retrato" / versao / "pacote-512.zip").read_bytes()
    etag = f'"{hashlib.sha256(pacote).hexdigest()}"'
    async with cliente(app, novo_token("cel", "celular")) as c:
        r = await c.get("/v1/retrato/versao")
        assert r.status_code == 200
        v = r.json()
        assert v["versao"] == versao and v["lados"] == [512, 768] and v["gerando"] is False
        assert v["pacotes"]["512"] == {"sha256": etag.strip('"'), "bytes": len(pacote)}
        assert v["modelos"]["bytes"] > 0
        r = await c.get("/v1/retrato/pacote", params={"lado": "512"})
        assert r.status_code == 200 and r.content == pacote and r.headers["etag"] == etag
        assert r.headers["content-type"] == "application/zip"
        r = await c.get("/v1/retrato/pacote", params={"lado": "512"}, headers={"Range": "bytes=10-19"})
        assert r.status_code == 206 and r.content == pacote[10:20]
        assert r.headers["content-range"] == f"bytes 10-19/{len(pacote)}"
        r = await c.get("/v1/retrato/pacote", params={"lado": "1024"})
        assert r.status_code == 422 and r.json()["erro"] == "lado_invalido"
        r = await c.get("/v1/retrato/modelos")
        assert r.status_code == 200 and r.content[:2] == b"PK"
    saude = (tmp_path / "retrato" / "atual").read_text()
    assert saude == versao


async def test_pacote_409_gerando_e_404_sem_retrato(montar, cliente, novo_token, tmp_path):
    app = montar()
    async with cliente(app, novo_token("cel", "celular")) as c:
        r = await c.get("/v1/retrato/pacote", params={"lado": "768"})
        assert r.status_code == 404 and r.json()["erro"] == "sem_retrato"
        (tmp_path / "retrato" / ("a" * 64)).mkdir(parents=True)
        (tmp_path / "retrato" / ("a" * 64) / retrato.ORIGINAL).write_bytes(b"x")
        r = await c.get("/v1/retrato/pacote", params={"lado": "768"})
        assert r.status_code == 409 and r.json()["erro"] == "gerando"
        r = await c.get("/v1/retrato/modelos")
        assert r.status_code == 409
        assert (await c.get("/v1/retrato/versao")).status_code == 404


async def test_modelos_404_sem_onnx(montar, cliente, novo_token, tmp_path):
    app = montar()
    raiz = tmp_path / "retrato"
    corpo = tar_zst(arte(onnx=False))
    versao = hashlib.sha256(corpo).hexdigest()
    (raiz / versao).mkdir(parents=True)
    (raiz / versao / retrato.ORIGINAL).write_bytes(corpo)
    retrato.gerar_versao(raiz, versao)
    retrato.publicar(raiz, versao)
    async with cliente(app, novo_token("cel", "celular")) as c:
        assert (await c.get("/v1/retrato/versao")).json()["modelos"] is None
        r = await c.get("/v1/retrato/modelos")
        assert r.status_code == 404 and json.loads(r.content)["erro"] == "sem_arquivo"
