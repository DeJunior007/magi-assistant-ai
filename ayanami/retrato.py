"""Retrato da Condessa na Ayanami (dono: M1.3; condessa-celular spec §4.1, §9.3, design §7).

O PC envia um ``.tar.zst`` (``PUT /v1/retrato``) com ``portrait.toml``, ``satellite.toml``,
``parts/``, ``eyes/``, ``mouth/`` e ``wakeword/``. Este módulo:

- :func:`validar_tar`: só caminhos relativos, sem ``..``, sem link, só arquivos/pastas dentro dos
  permitidos; exige ``portrait.toml`` e algo em ``parts/``. Falha → :class:`TarInvalido`.
- :func:`gerar_versao`: extrai com ``tarfile`` (filtro ``data``), compõe com Pillow os pacotes
  512 e 768 (WebP q 90 com alfa, zip ``STORED``, manifesto da §4.1), o ``modelos.zip`` (se veio
  ``wakeword/condessa.onnx``) e grava ``ok`` por último. Zip acima do teto → :class:`RetratoGrande`.
- :func:`publicar`: ponteiro ``<raiz>/atual`` (arquivo com a versão, troca atômica) e mantém só a
  versão atual e a anterior.

A ordem de pintura é :data:`ORDEM_PINTURA` (cópia do ``PARTS_ORDER`` + extras de
``hud/wired/portrait.py``; a imagem da Ayanami não tem o HUD, um teste compara os dois).

Layout: ``<raiz>/<versao>/{original.tar.zst, pacote-512.zip, pacote-768.zip, modelos.zip, ok}``,
``<raiz>/entrada/`` (uploads em curso) e ``<raiz>/atual``.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import shutil
import subprocess
import tarfile
import tomllib
import zipfile
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from typing import IO, Any

ORIGINAL = "original.tar.zst"
OK = "ok"
ATUAL = "atual"
ENTRADA = "entrada"
LADOS = (512, 768)
MIB = 1024 * 1024
TETOS: Mapping[int, int] = {512: 8 * MIB, 768: 15 * MIB}
MAX_EXTRAIDO = 1024 * MIB  # soma dos membros do tar (contra bomba de descompressão)
MAX_MEMBROS = 4000
VERSAO_RE = re.compile(r"^[0-9a-f]{64}$")

# ordem de pintura (R1.1 / ``PARTS_ORDER`` + extras do ``portrait.py``); olhos/boca são marcadores
ORDEM_PINTURA: tuple[str, ...] = (
    "back", "back_tip", "tail_l", "tail_l_tip", "tail_r", "tail_r_tip",
    "arm_l", "arm_r", "body", "head", "olhos", "boca",
    "lock_l", "lock_r", "bangs_c", "bangs", "clip",
)
MARCADORES = ("olhos", "boca")
# camadas pré-compostas do pacote (design §7.1); None = marcador sem arquivo
CAMADAS: tuple[tuple[str, tuple[str, ...] | None], ...] = (
    ("fundo_busto", ("back", "back_tip", "tail_l", "tail_l_tip", "tail_r", "tail_r_tip")),
    ("corpo", ("arm_l", "arm_r", "body")),
    ("cabeca", ("head",)),
    ("olhos", None),
    ("boca", None),
    ("frente", ("lock_l", "lock_r", "bangs_c", "bangs", "clip")),
)
FRANJA_DIVIDIDA = ("bangs_c", "lock_l", "lock_r")  # como o ``split_hair`` do HUD
OLHOS_MVP = ("B1", "B2", "B3", "B13", "B14", "B15")
BOCAS_MVP = ("C1", "C2", "C3", "C7")
MODELOS = ("condessa.onnx", "melspectrogram.onnx", "embedding_model.onnx", "silero_vad.onnx")
MODELOS_OBRIGATORIOS = MODELOS[:3]
SATELITE_PADRAO = {"limiar": 0.6, "patience": 3, "gate_dbfs": -50}

_ARQUIVOS_RAIZ = ("portrait.toml", "satellite.toml")
_PASTAS = ("parts", "eyes", "mouth", "wakeword")
_DATA_ZIP = (1980, 1, 1, 0, 0, 0)


class TarInvalido(ValueError):
    """O tar enviado não passa na validação (motivo curto, sem caminho do PC)."""


class RetratoGrande(RuntimeError):
    """Pacote acima do teto (código ``retrato_grande``)."""

    codigo = "retrato_grande"


# --------------------------------------------------------------------------- tar


@contextmanager
def ler_zst(caminho: Path) -> Iterator[IO[bytes]]:
    """Fluxo descomprimido do ``.tar.zst`` (``zstandard`` se houver; senão o binário ``zstd``)."""
    try:
        import zstandard
    except ImportError:  # pragma: no cover - depende da imagem
        zstandard = None
    if zstandard is not None:
        with caminho.open("rb") as f, zstandard.ZstdDecompressor().stream_reader(f) as r:
            yield r
        return
    proc = subprocess.Popen(["zstd", "-dcq", "--", str(caminho)],  # pragma: no cover
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:  # pragma: no cover
        assert proc.stdout is not None
        yield proc.stdout
    finally:  # pragma: no cover
        if proc.stdout is not None:
            proc.stdout.close()
        if proc.poll() is None:
            proc.kill()
        proc.wait()


def _nome(m: tarfile.TarInfo) -> PurePosixPath | None:
    nome = m.name
    if nome.startswith("/") or "\\" in nome:
        raise TarInvalido("caminho absoluto")
    p = PurePosixPath(nome)
    if ".." in p.parts:
        raise TarInvalido("caminho com ..")
    partes = [x for x in p.parts if x != "."]
    return PurePosixPath(*partes) if partes else None


def _permitido(p: PurePosixPath, pasta: bool) -> bool:
    if pasta:
        return p.parts[0] in _PASTAS
    if len(p.parts) == 1:
        return p.name in _ARQUIVOS_RAIZ
    return p.parts[0] in _PASTAS


def validar_tar(caminho: Path) -> list[str]:
    """Valida o ``.tar.zst``; devolve os arquivos (relativos). :class:`TarInvalido` se não passa."""
    arquivos: list[str] = []
    total = 0
    try:
        with ler_zst(caminho) as fluxo, tarfile.open(fileobj=fluxo, mode="r|") as tar:
            for m in tar:
                if m.issym() or m.islnk():
                    raise TarInvalido("link no tar")
                if not (m.isfile() or m.isdir()):
                    raise TarInvalido("membro que não é arquivo nem pasta")
                p = _nome(m)
                if p is None:
                    continue
                if not _permitido(p, m.isdir()):
                    raise TarInvalido("arquivo fora dos permitidos")
                if m.isfile():
                    arquivos.append(p.as_posix())
                    total += m.size
                if len(arquivos) > MAX_MEMBROS or total > MAX_EXTRAIDO:
                    raise TarInvalido("tar grande demais")
    except TarInvalido:
        raise
    except Exception as e:  # noqa: BLE001 - zstd/tar corrompido
        raise TarInvalido(f"tar ilegível ({type(e).__name__})") from None
    if "portrait.toml" not in arquivos:
        raise TarInvalido("falta portrait.toml")
    if not any(a.startswith("parts/") for a in arquivos):
        raise TarInvalido("falta parts/")
    return arquivos


def extrair(caminho: Path, destino: Path) -> None:
    """Extrai (já validado) com o filtro ``data`` do ``tarfile``."""
    destino.mkdir(parents=True, exist_ok=True)
    with ler_zst(caminho) as fluxo, tarfile.open(fileobj=fluxo, mode="r|") as tar:
        tar.extractall(destino, filter="data")


# --------------------------------------------------------------------------- composição


def _sha(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def _webp(img: Any) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "WEBP", quality=90, method=6, exact=False)
    return buf.getvalue()


def _abrir(caminho: Path) -> Any:
    from PIL import Image

    with Image.open(caminho) as im:
        return im.convert("RGBA")


def _partes_da_camada(pasta: Path, nomes: tuple[str, ...]) -> list[Path]:
    existe = {n for n in nomes if (pasta / "parts" / f"{n}.png").is_file()}
    if "bangs_c" in nomes:  # franja dividida (com presilha) ou franja inteira, como o HUD
        if all((pasta / "parts" / f"{n}.png").is_file() for n in FRANJA_DIVIDIDA):
            existe -= {"bangs"}
        else:
            existe -= {"bangs_c", "lock_l", "lock_r", "clip"}
    return [pasta / "parts" / f"{n}.png" for n in nomes if n in existe]


def _base(pasta: Path) -> int:
    from PIL import Image

    for p in sorted((pasta / "parts").glob("*.png")):
        with Image.open(p) as im:
            return max(im.size)
    raise TarInvalido("parts/ sem png")


def _compor(arquivos: list[Path], base: int) -> Any:
    from PIL import Image

    tela = Image.new("RGBA", (base, base), (0, 0, 0, 0))
    for arq in arquivos:
        im = _abrir(arq)
        if im.size != (base, base):
            camada = Image.new("RGBA", (base, base), (0, 0, 0, 0))
            camada.paste(im.crop((0, 0, min(im.width, base), min(im.height, base))), (0, 0))
            im = camada
        tela = Image.alpha_composite(tela, im)
    return tela


def _reduzir(img: Any, lado: int) -> Any:
    from PIL import Image

    return img if img.size == (lado, lado) else img.resize((lado, lado), Image.Resampling.LANCZOS)


def _zip(destino: Path, arquivos: Mapping[str, bytes]) -> None:
    tmp = destino.with_name(f".{destino.name}.tmp")
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_STORED) as z:
        for nome, dados in arquivos.items():
            z.writestr(zipfile.ZipInfo(nome, date_time=_DATA_ZIP), dados)
    tmp.replace(destino)


def montar_pacote(pasta: Path, versao: str, lado: int, base: int) -> dict[str, bytes]:
    """Arquivos do pacote de ``lado`` (nome → bytes), com o ``manifesto.json`` primeiro."""
    arquivos: dict[str, bytes] = {}
    camadas: list[dict[str, Any]] = []
    for ident, nomes in CAMADAS:
        if nomes is None:
            camadas.append({"id": ident, "grupo": "busto"})
            continue
        partes = _partes_da_camada(pasta, nomes)
        if not partes:
            continue
        arq = f"camadas/{ident}.webp"
        arquivos[arq] = _webp(_reduzir(_compor(partes, base), lado))
        camadas.append({"id": ident, "arq": arq, "x": 0, "y": 0, "w": lado, "h": lado, "grupo": "busto"})
    recortes: dict[str, dict[str, dict[str, Any]]] = {"olhos": {}, "bocas": {}}
    for chave, sub, ids in (("olhos", "eyes", OLHOS_MVP), ("bocas", "mouth", BOCAS_MVP)):
        for i in ids:
            orig = pasta / sub / f"{i}.png"
            if not orig.is_file():
                continue
            img = _reduzir(_compor([orig], base), lado)
            caixa = img.getchannel("A").getbbox()
            if caixa is None:
                continue
            x0, y0, x1, y1 = caixa
            arq = f"{chave}/{i}.webp"
            arquivos[arq] = _webp(img.crop(caixa))
            recortes[chave][i] = {"arq": arq, "x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0}
    arquivos["portrait.toml"] = (pasta / "portrait.toml").read_bytes()
    manifesto = {"v": 1, "versao": versao, "lado": lado, "base": base, "camadas": camadas,
                 "olhos": recortes["olhos"], "bocas": recortes["bocas"],
                 "sha256": {n: _sha(d) for n, d in arquivos.items()}}
    return {"manifesto.json": json.dumps(manifesto, ensure_ascii=False, sort_keys=False).encode(),
            **arquivos}


def _satelite(pasta: Path) -> dict[str, Any]:
    cfg = dict(SATELITE_PADRAO)
    arq = pasta / "satellite.toml"
    if not arq.is_file():
        return cfg
    sec = tomllib.loads(arq.read_text(encoding="utf-8")).get("satellite") or {}
    if "wake_threshold" in sec:
        cfg["limiar"] = float(sec["wake_threshold"])
    if "wake_patience" in sec:
        cfg["patience"] = int(sec["wake_patience"])
    gate = sec.get("wake_gate_dbfs")
    if isinstance(gate, int | float) and not isinstance(gate, bool):
        cfg["gate_dbfs"] = gate
    return cfg


def montar_modelos(pasta: Path) -> dict[str, bytes] | None:
    """``modelos.zip`` (nome → bytes) ou ``None`` se faltam os ``.onnx`` obrigatórios."""
    ww = pasta / "wakeword"
    if not all((ww / m).is_file() for m in MODELOS_OBRIGATORIOS):
        return None
    arquivos = {m: (ww / m).read_bytes() for m in MODELOS if (ww / m).is_file()}
    meta = {"v": 1, **_satelite(pasta), "sha256": {n: _sha(d) for n, d in arquivos.items()}}
    return {"modelos.json": json.dumps(meta).encode(), **arquivos}


def _info(caminho: Path) -> dict[str, Any]:
    h = hashlib.sha256()
    with caminho.open("rb") as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloco)
    return {"sha256": h.hexdigest(), "bytes": caminho.stat().st_size}


def gerar_versao(raiz: Path, versao: str, *, tetos: Mapping[int, int] = TETOS) -> dict[str, Any]:
    """Gera os pacotes de ``<raiz>/<versao>/original.tar.zst`` e grava ``ok`` (JSON) por último."""
    if not VERSAO_RE.match(versao):
        raise ValueError("versão inválida")
    pasta = raiz / versao
    feito = ler_ok(pasta)
    if feito is not None:
        return feito
    original = pasta / ORIGINAL
    validar_tar(original)
    trabalho = pasta / ".extraido"
    shutil.rmtree(trabalho, ignore_errors=True)
    try:
        extrair(original, trabalho)
        base = _base(trabalho)
        pacotes: dict[str, Any] = {}
        for lado in LADOS:
            destino = pasta / f"pacote-{lado}.zip"
            _zip(destino, montar_pacote(trabalho, versao, lado, base))
            if destino.stat().st_size > tetos[lado]:
                raise RetratoGrande(f"pacote {lado} com {destino.stat().st_size} bytes")
            pacotes[str(lado)] = _info(destino)
        modelos = montar_modelos(trabalho)
        if modelos is not None:
            _zip(pasta / "modelos.zip", modelos)
        info = {"versao": versao, "lados": list(LADOS), "pacotes": pacotes,
                "modelos": _info(pasta / "modelos.zip") if modelos is not None else None}
    finally:
        shutil.rmtree(trabalho, ignore_errors=True)
    tmp = pasta / f".{OK}.tmp"
    tmp.write_text(json.dumps(info), encoding="utf-8")
    tmp.replace(pasta / OK)
    return info


# --------------------------------------------------------------------------- estado


def ler_ok(pasta: Path) -> dict[str, Any] | None:
    try:
        return json.loads((pasta / OK).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def versao_atual(raiz: Path) -> str | None:
    try:
        v = (raiz / ATUAL).read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return v if VERSAO_RE.match(v) else None


def _versoes(raiz: Path) -> list[Path]:
    if not raiz.is_dir():
        return []
    return [p for p in raiz.iterdir() if p.is_dir() and VERSAO_RE.match(p.name)]


def gerando(raiz: Path) -> bool:
    """Há versão recebida ainda sem ``ok`` (job pendente ou rodando)."""
    return any((p / ORIGINAL).is_file() and not (p / OK).is_file() for p in _versoes(raiz))


def estado(raiz: Path) -> dict[str, Any] | None:
    """O ``ok`` da versão atual + ``gerando``; ``None`` sem versão atual íntegra."""
    v = versao_atual(raiz)
    info = ler_ok(raiz / v) if v else None
    if info is None:
        return None
    return {**info, "gerando": gerando(raiz)}


def ja_existe(raiz: Path, versao: str) -> bool:
    """Mesma versão já íntegra (``ok``) ou já recebida e na fila."""
    pasta = raiz / versao
    return (pasta / OK).is_file() or (pasta / ORIGINAL).is_file()


def publicar(raiz: Path, versao: str) -> list[str]:
    """Aponta ``atual`` para ``versao`` e apaga as versões prontas além da atual e da anterior."""
    anterior = versao_atual(raiz)
    if anterior == versao:  # job repetido da mesma versão: nada muda (não perde a anterior)
        return []
    tmp = raiz / f".{ATUAL}.tmp"
    tmp.write_text(versao, encoding="utf-8")
    tmp.replace(raiz / ATUAL)
    manter = {versao, anterior}
    apagadas = []
    for p in _versoes(raiz):
        if p.name not in manter and (p / OK).is_file():
            shutil.rmtree(p, ignore_errors=True)
            apagadas.append(p.name)
    return sorted(apagadas)


def descartar(raiz: Path, versao: str) -> None:
    """Apaga a pasta de uma versão que falhou (o PC pode reenviar)."""
    if VERSAO_RE.match(versao) and versao != versao_atual(raiz):
        shutil.rmtree(raiz / versao, ignore_errors=True)
