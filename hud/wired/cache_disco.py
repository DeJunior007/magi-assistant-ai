"""Cache em disco do que o HUD calcula ao abrir (pedido de 2026-12-05: a abertura mais rápida).

Os quadros da Condessa (``folhas.Quadros``: ler as PNG, achar a caixa opaca, comprimir) levavam ~1,2 s a
cada abertura, sempre com o mesmo resultado. Agora o resultado fica em ``$XDG_CACHE_HOME/magi/hud/``
(padrão ``~/.cache/magi/hud/``), fora do repo:

- o **nome** do arquivo vem da ``chave`` (o que foi pedido: a lista de quadros, a versão do formato);
- **dentro** dele vai a ``assinatura`` dos arquivos de entrada (caminho, mtime em ns e tamanho de cada
  um), tirada **antes** do cálculo. Arquivo trocado, sumido ou novo = assinatura diferente = calcula de
  novo e regrava o mesmo nome (editar a arte não acumula arquivos);
- o conteúdo é ``pickle`` só de tipos simples (tupla, lista, dicionário, bytes, números, texto): a leitura
  recusa qualquer classe, então um arquivo estranho na pasta não roda código, só vira "sem cache";
- a gravação é atômica (arquivo temporário + ``os.replace``): o HUD e o overlay podem gravar juntos;
- arquivos sem uso há ``PODAR_DIAS`` dias somem, e a pasta não passa de ``TETO_BYTES``.

``MAGI_HUD_CACHE_DIR`` troca a pasta (os testes usam uma temporária); ``off`` desliga o cache.
"""

from __future__ import annotations

import hashlib
import io
import os
import pickle
import time
from collections.abc import Iterable
from pathlib import Path

import numpy as np

VERSAO = 1
PODAR_DIAS = 30
TETO_BYTES = 512 * 1024 * 1024
SUFIXO = ".bin"


def pasta() -> Path | None:
    """A pasta do cache, ou None com ``MAGI_HUD_CACHE_DIR=off``."""
    v = os.environ.get("MAGI_HUD_CACHE_DIR", "")
    if v.strip().lower() == "off":
        return None
    if v:
        return Path(v)
    base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return Path(base) / "magi" / "hud"


def assinatura(arquivos: Iterable[str | Path]) -> tuple:
    """(caminho, mtime_ns, tamanho) de cada arquivo, em ordem; ``None`` nos dois para o que não existe."""
    out = []
    for p in sorted({str(a) for a in arquivos}):
        try:
            st = os.stat(p)
            out.append((p, st.st_mtime_ns, st.st_size))
        except OSError:
            out.append((p, None, None))
    return tuple(out)


def chave(*partes: object) -> str:
    """Nome curto e estável do que foi pedido (o ``repr`` das partes, com a versão do formato)."""
    return hashlib.blake2b(repr((VERSAO, partes)).encode(), digest_size=16).hexdigest()


class _SoTiposSimples(pickle.Unpickler):
    def find_class(self, module: str, name: str):  # noqa: ARG002 — nenhuma classe entra
        raise pickle.UnpicklingError(f"cache_disco: classe recusada ({module}.{name})")


def _arquivo(nome: str, k: str) -> Path | None:
    d = pasta()
    return None if d is None else d / f"{nome}-{k}{SUFIXO}"


def ler(nome: str, k: str, assin: tuple):
    """O valor guardado com a mesma ``assinatura``, ou None (sem arquivo, ilegível ou desatualizado)."""
    f = _arquivo(nome, k)
    if f is None:
        return None
    try:
        dados = f.read_bytes()
    except OSError:
        return None
    try:
        guardada, valor = _SoTiposSimples(io.BytesIO(dados)).load()
    except Exception:  # noqa: BLE001 — arquivo truncado/estranho = sem cache
        return None
    if guardada != assin:
        return None
    try:
        os.utime(f)  # usado agora: a poda não o leva
    except OSError:
        pass
    return valor


def gravar(nome: str, k: str, assin: tuple, valor) -> bool:
    """Guarda ``valor`` (só tipos simples) com a ``assinatura`` tirada antes do cálculo. Falha calada."""
    f = _arquivo(nome, k)
    if f is None:
        return False
    tmp = f.with_name(f"{f.name}.{os.getpid()}.tmp")
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_bytes(pickle.dumps((assin, valor), protocol=5))
        os.replace(tmp, f)
    except (OSError, pickle.PicklingError):
        try:
            tmp.unlink()
        except OSError:
            pass
        return False
    podar(f.parent, manter=f)
    return True


def podar(d: Path, manter: Path | None = None, agora: float | None = None) -> None:
    """Apaga os arquivos do cache sem uso há ``PODAR_DIAS`` e, se a pasta passar do teto, os mais velhos."""
    agora = time.time() if agora is None else agora
    try:
        itens = [(e.stat().st_mtime, e.stat().st_size, Path(e.path)) for e in os.scandir(d)
                 if e.is_file() and (e.name.endswith(SUFIXO) or e.name.endswith(".tmp"))]
    except OSError:
        return
    vivos = []
    for mt, tam, p in sorted(itens):
        velho = agora - mt > PODAR_DIAS * 86400 or (p.name.endswith(".tmp") and agora - mt > 3600)
        if velho and p != manter:
            try:
                p.unlink()
            except OSError:
                pass
        else:
            vivos.append((mt, tam, p))
    total = sum(t for _, t, _ in vivos)
    for _, tam, p in vivos:  # do mais velho para o mais novo
        if total <= TETO_BYTES:
            break
        if p == manter:
            continue
        try:
            p.unlink()
            total -= tam
        except OSError:
            pass


def np_para_simples(a: np.ndarray) -> tuple:
    """``ndarray`` → (dtype, forma, bytes): o pickle do cache não aceita classes."""
    a = np.ascontiguousarray(a)
    return (a.dtype.str, tuple(a.shape), a.tobytes())


def np_de_simples(t: tuple) -> np.ndarray:
    dtype, forma, dados = t
    return np.frombuffer(dados, dtype=np.dtype(dtype)).reshape(forma).copy()


__all__ = ["assinatura", "chave", "gravar", "ler", "np_de_simples", "np_para_simples", "pasta", "podar"]
