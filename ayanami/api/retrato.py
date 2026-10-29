"""``/v1/retrato*`` (dono: M1.3; condessa-celular spec §9.3, §4.1).

- ``PUT /v1/retrato`` (token ``pc``, ``retrato-enviar``/``backup``): ``.tar.zst`` em fluxo para
  ``<dados>/retrato/entrada/`` com sha256 calculado; ``X-Sha256`` diferente → ``400`` (apaga);
  > 200 MiB → ``413``; tar fora da regra → ``422 tar_invalido`` (apaga); mesma versão já
  recebida → ``409 mesma_versao``. Certo → ``<dados>/retrato/<versao>/original.tar.zst``,
  auditoria ``tipo="retrato"`` e job ``retrato.gerar`` → ``202 {"versao","job"}``.
- ``GET /v1/retrato/versao``: o ``ok`` da versão atual + ``gerando``; ``404 sem_retrato``.
- ``GET /v1/retrato/pacote?lado=512|768`` e ``GET /v1/retrato/modelos``: ``200``/``206``/``416``
  com ``ETag`` = sha256 (:func:`ayanami.api.app_android.servir_arquivo`), limite de downloads;
  ``409 gerando`` sem versão pronta e com uma na fila; ``404``; ``422 lado_invalido``.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from pathlib import Path
from typing import Annotated, Any
from uuid import uuid4

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from starlette.requests import ClientDisconnect

from ayanami import fila, retrato
from ayanami.api import auditoria
from ayanami.api.app_android import servir_arquivo
from ayanami.api.auth import Dispositivo, ErroApi, exigir_rota
from ayanami.api.limites import MIB
from ayanami.deps import DADOS_PADRAO

log = logging.getLogger("ayanami.api.retrato")
router = APIRouter()

MAX_BYTES = 200 * MIB
MIME_ZIP = "application/zip"
_SHA = re.compile(r"^[0-9a-f]{64}$")


def raiz_de(ctx: Any) -> Path:
    return Path(ctx.extras.get("dados") or DADOS_PADRAO) / "retrato"


def _apagar(caminho: Path) -> None:
    caminho.unlink(missing_ok=True)


async def _receber(request: Request, pasta: Path) -> tuple[Path, str, int]:
    """Corpo para ``pasta/.parcial-<uuid>`` em fluxo; devolve (parcial, sha256, bytes)."""
    await asyncio.to_thread(pasta.mkdir, parents=True, exist_ok=True)
    parcial = pasta / f".parcial-{uuid4().hex}"
    h = hashlib.sha256()
    n = 0
    fh = await asyncio.to_thread(open, parcial, "xb")
    try:
        async for pedaco in request.stream():
            if not pedaco:
                continue
            n += len(pedaco)
            if n > MAX_BYTES:
                raise ErroApi(413, "corpo_grande", "corpo maior que 200 MiB")
            h.update(pedaco)
            await asyncio.to_thread(fh.write, pedaco)
    except BaseException:
        await asyncio.to_thread(fh.close)
        await asyncio.to_thread(_apagar, parcial)
        raise
    await asyncio.to_thread(fh.close)
    return parcial, h.hexdigest(), n


def _auditar(ctx: Any, disp: Dispositivo, resumo: str, ok: bool, versao: str) -> None:
    auditoria.registrar(ctx.db, tipo="retrato", resumo=resumo, ok=ok, dispositivo=disp.id, alvo=versao[:12])


@router.put("/v1/retrato", status_code=202)
async def enviar(
    request: Request,
    disp: Annotated[Dispositivo, Depends(exigir_rota("PUT", "/v1/retrato"))],
) -> Any:
    ctx = request.app.state.ctx
    sha = (request.headers.get("x-sha256") or "").strip().lower()
    if not _SHA.match(sha):
        raise ErroApi(400, "cabecalho_invalido", "X-Sha256: 64 dígitos hexadecimais")
    raiz = raiz_de(ctx)
    if await asyncio.to_thread(retrato.ja_existe, raiz, sha):
        raise ErroApi(409, "mesma_versao", "esta versão do retrato já foi recebida")
    try:
        parcial, calculado, n = await _receber(request, raiz / retrato.ENTRADA)
    except ClientDisconnect:
        return JSONResponse({"erro": "corpo_cortado", "msg": "corpo incompleto"}, status_code=400)
    if calculado != sha:
        await asyncio.to_thread(_apagar, parcial)
        await asyncio.to_thread(_auditar, ctx, disp, f"sha256 não confere ({n} bytes)", False, sha)
        raise ErroApi(400, "sha256_diferente", "sha256 não confere; arquivo apagado")
    try:
        await asyncio.to_thread(retrato.validar_tar, parcial)
    except retrato.TarInvalido as e:
        await asyncio.to_thread(_apagar, parcial)
        await asyncio.to_thread(_auditar, ctx, disp, f"tar inválido: {e}", False, sha)
        raise ErroApi(422, "tar_invalido", str(e)) from None

    def guardar() -> None:
        pasta = raiz / sha
        pasta.mkdir(parents=True, exist_ok=True)
        parcial.replace(pasta / retrato.ORIGINAL)

    try:
        await asyncio.to_thread(guardar)
    except BaseException:
        await asyncio.to_thread(_apagar, parcial)
        raise
    try:
        app = await fila.app_aberto(ctx.extras.get("fila"))
        job = await app.configure_task("retrato.gerar", **fila.defer_opcoes("retrato.gerar")).defer_async(
            versao=sha)
    except Exception as e:  # noqa: BLE001 - sem fila a versão não ficaria "gerando" para sempre
        log.warning("retrato.gerar não deferido (%s)", type(e).__name__)
        await asyncio.to_thread(retrato.descartar, raiz, sha)
        raise ErroApi(503, "fila_indisponivel", "fila fora do ar; reenvie depois") from None
    await asyncio.to_thread(_auditar, ctx, disp, f"recebido: {n} bytes", True, sha)
    return {"versao": sha, "job": job}


def _estado(ctx: Any) -> dict[str, Any]:
    raiz = raiz_de(ctx)
    est = retrato.estado(raiz)
    if est is None:
        if retrato.gerando(raiz):
            raise ErroApi(409, "gerando", "retrato sendo gerado; tente daqui a pouco")
        raise ErroApi(404, "sem_retrato", "nenhum retrato publicado")
    return est


@router.get("/v1/retrato/versao")
def versao(
    request: Request,
    disp: Annotated[Dispositivo, Depends(exigir_rota("GET", "/v1/retrato/versao"))],
) -> JSONResponse:
    raiz = raiz_de(request.app.state.ctx)
    est = retrato.estado(raiz)
    if est is None:
        raise ErroApi(404, "sem_retrato", "nenhum retrato publicado")
    return JSONResponse(est, headers={"Cache-Control": "no-cache"})


def _servir(request: Request, disp: Dispositivo, est: dict[str, Any], arquivo: str,
            info: dict[str, Any] | None) -> Response:
    ctx = request.app.state.ctx
    if info is None:
        raise ErroApi(404, "sem_arquivo", "arquivo não gerado nesta versão")
    etag = f'"{info["sha256"]}"'
    ctx.limites.por_download(request, disp, etag)
    caminho = raiz_de(ctx) / est["versao"] / arquivo
    if not caminho.is_file():
        raise ErroApi(404, "sem_arquivo", "arquivo não encontrado")
    return servir_arquivo(request, caminho, etag, MIME_ZIP,
                          {"Content-Disposition": f'attachment; filename="{arquivo}"'})


@router.get("/v1/retrato/pacote")
def pacote(
    request: Request,
    disp: Annotated[Dispositivo, Depends(exigir_rota("GET", "/v1/retrato/pacote"))],
    lado: str = "768",
) -> Response:
    if lado not in {str(x) for x in retrato.LADOS}:
        raise ErroApi(422, "lado_invalido", "lado: 512 ou 768")
    est = _estado(request.app.state.ctx)
    return _servir(request, disp, est, f"pacote-{lado}.zip", est["pacotes"].get(lado))


@router.get("/v1/retrato/modelos")
def modelos(
    request: Request,
    disp: Annotated[Dispositivo, Depends(exigir_rota("GET", "/v1/retrato/modelos"))],
) -> Response:
    est = _estado(request.app.state.ctx)
    return _servir(request, disp, est, "modelos.zip", est.get("modelos"))
