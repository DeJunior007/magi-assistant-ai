"""Retrato na Ayanami (M1.3; condessa-celular spec §4.1, §9.3; CA-M29 parte tar, CA-M30).

Arte sempre sintética (PNGs 1024² gerados aqui com Pillow); nunca a do Pedro.
"""

from __future__ import annotations

import ast
import asyncio
import hashlib
import io
import json
import tarfile
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw

from ayanami import fila, retrato
from ayanami.workers import retrato as worker

zstandard = pytest.importorskip("zstandard")

BASE = 1024
PORTRAIT_PY = Path(__file__).resolve().parents[2] / "hud" / "wired" / "portrait.py"
PARTES = ("back", "back_tip", "tail_l", "arm_l", "arm_r", "body", "head",
          "lock_l", "lock_r", "bangs_c", "bangs", "clip")


def _png(caixa: tuple[int, int, int, int], cor: tuple[int, int, int]) -> bytes:
    im = Image.new("RGBA", (BASE, BASE), (0, 0, 0, 0))
    ImageDraw.Draw(im).rectangle(caixa, fill=(*cor, 255))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def arte(onnx: bool = True) -> dict[str, bytes]:
    arqs: dict[str, bytes] = {"portrait.toml": b'[states]\nidle = "B1"\n'}
    for i, nome in enumerate(PARTES):
        arqs[f"parts/{nome}.png"] = _png((100 + 20 * i, 100, 900 - 20 * i, 1000), (20 * i, 100, 200))
    arqs["eyes/B1.png"] = _png((400, 384, 626, 463), (10, 10, 10))
    arqs["eyes/B2.png"] = _png((410, 400, 616, 440), (10, 10, 10))
    arqs["mouth/C1.png"] = _png((466, 536, 559, 586), (200, 40, 40))
    if onnx:
        arqs["satellite.toml"] = b"[satellite]\nwake_threshold = 0.7\nwake_patience = 2\n"
        for m in retrato.MODELOS_OBRIGATORIOS:
            arqs[f"wakeword/{m}"] = b"onnx falso " + m.encode()
    return arqs


def tar_zst(arqs: dict[str, bytes], extras: list[tarfile.TarInfo] | None = None) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as t:
        for nome, dados in arqs.items():
            info = tarfile.TarInfo(nome)
            info.size = len(dados)
            t.addfile(info, io.BytesIO(dados))
        for info in extras or []:
            t.addfile(info, io.BytesIO(b"x" * info.size) if info.isfile() else None)
    return zstandard.ZstdCompressor().compress(buf.getvalue())


def guardar(raiz: Path, corpo: bytes) -> str:
    versao = hashlib.sha256(corpo).hexdigest()
    (raiz / versao).mkdir(parents=True)
    (raiz / versao / retrato.ORIGINAL).write_bytes(corpo)
    return versao


def _info(nome: str, tipo: bytes = tarfile.REGTYPE, alvo: str = "", size: int = 1) -> tarfile.TarInfo:
    i = tarfile.TarInfo(nome)
    i.type = tipo
    i.linkname = alvo
    i.size = size if tipo == tarfile.REGTYPE else 0
    return i


@pytest.mark.parametrize("extra", [
    _info("../fora.txt"),
    _info("/etc/passwd"),
    _info("parts/../../x.png"),
    _info("parts/link.png", tarfile.SYMTYPE, "../../segredo"),
    _info("parts/duro.png", tarfile.LNKTYPE, "portrait.toml"),
    _info("outro.txt"),
    _info("models/x.onnx"),
    _info("parts/fifo", tarfile.FIFOTYPE),
])
def test_tar_invalido(tmp_path, extra):
    arq = tmp_path / "x.tar.zst"
    arq.write_bytes(tar_zst({"portrait.toml": b"", "parts/back.png": b"p"}, [extra]))
    with pytest.raises(retrato.TarInvalido):
        retrato.validar_tar(arq)


def test_tar_sem_portrait_parts_ou_ilegivel(tmp_path):
    arq = tmp_path / "x.tar.zst"
    arq.write_bytes(tar_zst({"parts/back.png": b"p"}))
    with pytest.raises(retrato.TarInvalido, match="portrait"):
        retrato.validar_tar(arq)
    arq.write_bytes(tar_zst({"portrait.toml": b""}))
    with pytest.raises(retrato.TarInvalido, match="parts"):
        retrato.validar_tar(arq)
    arq.write_bytes(b"nao e zstd")
    with pytest.raises(retrato.TarInvalido, match="ilegível"):
        retrato.validar_tar(arq)


def test_tar_valido_aceita_pastas_e_ponto(tmp_path):
    arq = tmp_path / "x.tar.zst"
    arq.write_bytes(tar_zst({"./portrait.toml": b"", "parts/back.png": b"p", "wakeword/c.onnx": b"o"},
                            [_info("parts", tarfile.DIRTYPE), _info("./", tarfile.DIRTYPE)]))
    assert sorted(retrato.validar_tar(arq)) == ["parts/back.png", "portrait.toml", "wakeword/c.onnx"]


def _zip(caminho: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(caminho) as z:
        assert all(i.compress_type == zipfile.ZIP_STORED for i in z.infolist())
        return {n: z.read(n) for n in z.namelist()}


def test_gerar_versao_pacotes_manifesto_modelos(tmp_path):
    raiz = tmp_path / "retrato"
    versao = guardar(raiz, tar_zst(arte()))
    info = retrato.gerar_versao(raiz, versao)
    pasta = raiz / versao
    ok = json.loads((pasta / retrato.OK).read_text())
    assert ok == info and ok["versao"] == versao and ok["lados"] == [512, 768]
    assert (pasta / ".extraido").exists() is False
    for lado in (512, 768):
        zipado = pasta / f"pacote-{lado}.zip"
        assert ok["pacotes"][str(lado)] == {"sha256": hashlib.sha256(zipado.read_bytes()).hexdigest(),
                                            "bytes": zipado.stat().st_size}
        # ok gravado depois dos zips
        assert (pasta / retrato.OK).stat().st_mtime_ns >= zipado.stat().st_mtime_ns
        arqs = _zip(zipado)
        man = json.loads(arqs.pop("manifesto.json"))
        assert man["v"] == 1 and man["lado"] == lado and man["base"] == BASE and man["versao"] == versao
        assert [c["id"] for c in man["camadas"]] == [c for c, _ in retrato.CAMADAS]
        assert set(man["sha256"]) == set(arqs)
        assert all(hashlib.sha256(arqs[n]).hexdigest() == s for n, s in man["sha256"].items())
        assert set(man["olhos"]) == {"B1", "B2"} and set(man["bocas"]) == {"C1"}
        for rec in (*man["olhos"].values(), *man["bocas"].values()):
            assert 0 < rec["w"] < lado and 0 < rec["h"] < lado
            with Image.open(io.BytesIO(arqs[rec["arq"]])) as im:
                assert im.format == "WEBP" and im.size == (rec["w"], rec["h"]) and im.mode == "RGBA"
        b1 = man["olhos"]["B1"]
        assert abs(b1["x"] - round(400 * lado / BASE)) <= 4 and abs(b1["w"] - round(227 * lado / BASE)) <= 8
        with Image.open(io.BytesIO(arqs["camadas/corpo.webp"])) as im:
            assert im.size == (lado, lado)
        assert arqs["portrait.toml"] == arte()["portrait.toml"]
    mods = _zip(pasta / "modelos.zip")
    meta = json.loads(mods.pop("modelos.json"))
    assert meta["limiar"] == 0.7 and meta["patience"] == 2 and meta["gate_dbfs"] == -50
    assert set(mods) == set(retrato.MODELOS_OBRIGATORIOS)
    assert meta["sha256"] == {n: hashlib.sha256(d).hexdigest() for n, d in mods.items()}
    assert ok["modelos"]["bytes"] == (pasta / "modelos.zip").stat().st_size


def test_sem_onnx_modelos_null(tmp_path):
    raiz = tmp_path / "retrato"
    versao = guardar(raiz, tar_zst(arte(onnx=False)))
    assert retrato.gerar_versao(raiz, versao)["modelos"] is None
    assert not (raiz / versao / "modelos.zip").exists()


def test_acima_do_teto_retrato_grande_sem_ok(tmp_path):
    raiz = tmp_path / "retrato"
    versao = guardar(raiz, tar_zst(arte(onnx=False)))
    with pytest.raises(retrato.RetratoGrande):
        retrato.gerar_versao(raiz, versao, tetos={512: 100, 768: 100})
    assert not (raiz / versao / retrato.OK).exists()


def test_publicar_mantem_atual_e_anterior(tmp_path):
    raiz = tmp_path / "retrato"
    vs = []
    for i in range(3):
        v = f"{i:064x}"
        (raiz / v).mkdir(parents=True)
        (raiz / v / retrato.OK).write_text(json.dumps({"versao": v, "pacotes": {}, "modelos": None}))
        vs.append(v)
        retrato.publicar(raiz, v)
    pendente = "f" * 64
    (raiz / pendente).mkdir()
    (raiz / pendente / retrato.ORIGINAL).write_bytes(b"x")
    assert retrato.publicar(raiz, vs[2]) == []
    assert sorted(p.name for p in raiz.iterdir() if p.is_dir()) == sorted([vs[1], vs[2], pendente])
    assert retrato.versao_atual(raiz) == vs[2]
    assert retrato.gerando(raiz) is True
    assert retrato.estado(raiz)["gerando"] is True


def _strings(arvore: ast.AST) -> list[tuple[int, str]]:
    return sorted((n.lineno, n.value) for n in ast.walk(arvore)
                  if isinstance(n, ast.Constant) and isinstance(n.value, str))


def test_ordem_pintura_bate_com_portrait_py():
    arvore = ast.parse(PORTRAIT_PY.read_text(encoding="utf-8"))
    parts_order = next(ast.literal_eval(n.value) for n in ast.walk(arvore) if isinstance(n, ast.Assign)
                       and any(isinstance(t, ast.Name) and t.id == "PARTS_ORDER" for t in n.targets))
    assert [p for p in retrato.ORDEM_PINTURA if p in parts_order] == list(parts_order)
    extras = [p for p in retrato.ORDEM_PINTURA if p not in parts_order and p not in retrato.MARCADORES]
    strings = _strings(arvore)
    linha = {}
    for ln, s in strings:  # primeira aparição (literal "parts/x.png" ou nome solto na tupla)
        for nome in (*extras, *parts_order):
            if s in (f"parts/{nome}.png", nome) and nome not in linha and ln > 1100:
                linha[nome] = ln
    for e in extras:
        if e.endswith("_tip") and e != "back_tip":
            assert e[:-4] in parts_order
            fstrings = [ast.unparse(n) for n in ast.walk(arvore) if isinstance(n, ast.JoinedStr)]
            assert any("_tip.png" in f for f in fstrings)
        else:
            assert e in linha, e
    olhos = min(ln for ln, s in strings if s.startswith("eyes") and ln > linha["head"])
    seq = [linha["back"], linha["back_tip"], linha["head"], olhos,
           linha["lock_l"], linha["bangs_c"], linha["clip"]]
    assert seq == sorted(seq)
    assert set(retrato.FRANJA_DIVIDIDA) <= {s for _, s in strings}  # o ``split_hair`` do HUD


def test_def_na_fila():
    d = fila.POR_NOME["retrato.gerar"]
    assert (d.fila, d.prazo_s, d.tentativas, d.lock, d.cron) == ("lenta", 15 * 60, 1, "retrato", None)
    assert fila.resolver_corpo(d.corpo) is worker.gerar


def _deps(tmp_path, **extras):
    relogio = SimpleNamespace(agora=lambda: None)
    return SimpleNamespace(dados=tmp_path, extras=extras, db=object(), relogio=relogio)


def test_job_gera_e_publica(tmp_path):
    versao = guardar(tmp_path / "retrato", tar_zst(arte(onnx=False)))
    r = asyncio.run(worker.gerar(_deps(tmp_path), None, versao=versao))
    assert r["dados"]["versao"] == versao
    assert retrato.versao_atual(tmp_path / "retrato") == versao


def test_job_falha_apaga_e_avisa(tmp_path, monkeypatch):
    avisos = []

    async def avisar(deps, versao, motivo):
        avisos.append((versao, motivo))

    monkeypatch.setattr(worker, "_avisar_falha", avisar)
    versao = guardar(tmp_path / "retrato", tar_zst(arte(onnx=False)))
    with pytest.raises(retrato.RetratoGrande):
        asyncio.run(worker.gerar(_deps(tmp_path, retrato_tetos={512: 10, 768: 10}), None, versao=versao))
    assert avisos == [(versao, "retrato_grande")]
    assert not (tmp_path / "retrato" / versao).exists()
    assert retrato.versao_atual(tmp_path / "retrato") is None
