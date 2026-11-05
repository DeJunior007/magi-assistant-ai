"""Comentários de música por voz (reações R4.1): "Condessa, sem comentário de música".

Grava ``[falas] musica`` em ``condessa-gosto.toml`` (ao lado do ``config.toml``), o mesmo arquivo
que o ``Taste`` do HUD relê pelo mtime: vale no próximo tick, sem reiniciar nada. O rosto continua
reagindo à música; só o texto some.

O arquivo é do Pedro: a edição mexe em uma linha e o resto (seções, chaves, comentários, ordem)
fica byte a byte. Como a edição é por texto, o resultado é conferido com ``tomllib`` antes de
gravar: só muda ``falas.musica``, ou nada é gravado. TOML inválido (o Pedro no meio de uma edição)
também não é tocado. Sem frase em ``reply`` no ``intents.yaml``: a confirmação só sai se gravou.
"""

from __future__ import annotations

import asyncio
import copy
import logging
import os
import re
import tempfile
import tomllib
from pathlib import Path

from magi.common.config import config_path
from magi.common.contracts import ActionHandler, ActionRequest, ActionResult, Expression, IntentId

log = logging.getLogger(__name__)

GOSTO = "condessa-gosto.toml"

SAY_MUSICA_DESLIGADA = "Sem comentário de música."
SAY_MUSICA_LIGADA = "Comentários de música de volta."
SAY_GOSTO_FALHOU = "Não consegui gravar isso."

_CABECALHO_FALAS = re.compile(r"""^\s*\[\s*(?:falas|"falas"|'falas')\s*\]\s*(?:#.*)?$""")
_CABECALHO = re.compile(r"^\s*\[")
_CHAVE_MUSICA = re.compile(r"""^(\s*(?:musica|"musica"|'musica')\s*=\s*)(true|false)\b(.*)$""")


class GostoInvalido(ValueError):
    """O arquivo não é TOML válido ou a edição mudaria mais do que ``falas.musica``."""


def _ler(texto: str) -> dict:
    try:
        return tomllib.loads(texto)
    except tomllib.TOMLDecodeError as e:
        raise GostoInvalido(str(e)) from e


def _editar(texto: str, valor: bool) -> str:
    """O texto com a linha de ``musica`` trocada ou inserida no ``[falas]`` (criado se faltar)."""
    novo = "true" if valor else "false"
    nl = "\r\n" if "\r\n" in texto else "\n"
    linhas = texto.split(nl)
    inicio = next((i for i, ln in enumerate(linhas) if _CABECALHO_FALAS.match(ln)), None)
    if inicio is None:
        base = texto.rstrip("\r\n")
        return f"{base}{nl}{nl}[falas]{nl}musica = {novo}{nl}" if base else f"[falas]{nl}musica = {novo}{nl}"
    for i in range(inicio + 1, len(linhas)):
        if _CABECALHO.match(linhas[i]):
            break
        if m := _CHAVE_MUSICA.match(linhas[i]):
            linhas[i] = f"{m[1]}{novo}{m[3]}"
            return nl.join(linhas)
    linhas.insert(inicio + 1, f"musica = {novo}")
    return nl.join(linhas)


def definir_musica(texto: str, valor: bool) -> str:
    """O texto do gosto com ``[falas] musica = valor``; ``GostoInvalido`` se não dá para garantir."""
    antes = _ler(texto)
    falas = antes.get("falas")
    if isinstance(falas, dict) and falas.get("musica") is valor:
        return texto
    esperado = copy.deepcopy(antes)
    if falas is not None and not isinstance(falas, dict):
        raise GostoInvalido("falas não é uma tabela")
    esperado.setdefault("falas", {})["musica"] = valor
    novo = _editar(texto, valor)
    if _ler(novo) != esperado:
        raise GostoInvalido("a edição mudaria outra coisa além de falas.musica")
    return novo


def _gravar_atomico(destino: Path, conteudo: bytes, modo: int) -> None:
    fd, tmp = tempfile.mkstemp(prefix=".gosto-", suffix=".toml", dir=destino.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(conteudo)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, modo)
        os.replace(tmp, destino)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def gravar_musica(caminho: Path, valor: bool) -> None:
    """Aplica ``definir_musica`` no arquivo (cria se não existir; link simbólico segue sendo link)."""
    destino = caminho.resolve()
    destino.parent.mkdir(parents=True, exist_ok=True)
    existe = destino.exists()
    texto = destino.read_bytes().decode("utf-8") if existe else ""
    novo = definir_musica(texto, valor)
    if existe and novo == texto:
        return  # já estava assim: não mexe no mtime
    _gravar_atomico(destino, novo.encode("utf-8"), destino.stat().st_mode & 0o777 if existe else 0o644)


class FalasActions:
    """``caminho``: injetável nos testes; sem ele, resolvido na hora ao lado do ``config.toml``."""

    intents = frozenset({IntentId.FALAS_MUSICA_DESLIGA.value, IntentId.FALAS_MUSICA_LIGA.value})

    def __init__(self, caminho: Path | None = None) -> None:
        self.caminho = caminho

    async def run(self, req: ActionRequest) -> ActionResult:
        ligar = req.intent.id == IntentId.FALAS_MUSICA_LIGA.value
        caminho = self.caminho or config_path().parent / GOSTO
        try:
            await asyncio.to_thread(gravar_musica, caminho, ligar)
        except (OSError, ValueError) as e:  # GostoInvalido e UnicodeDecodeError são ValueError
            log.warning("falas: não gravei [falas] musica em %s: %s", caminho, e)
            return ActionResult(ok=False, speech=SAY_GOSTO_FALHOU, expression=Expression.CONFUSED)
        return ActionResult(ok=True, speech=SAY_MUSICA_LIGADA if ligar else SAY_MUSICA_DESLIGADA)


def handlers(caminho: Path | None = None) -> list[ActionHandler]:
    return [FalasActions(caminho)]
