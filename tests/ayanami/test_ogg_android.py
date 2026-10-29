"""Ogg Opus escrito pelo app Android (condessa-celular A3.1, DSC10, CA-M14).

Lê ``android/voz/src/test/resources/ogg/escrito.ogg``, gerado pelo ``OggOpusEscritorTest`` (Kotlin):
50 pacotes sintéticos de 20 ms a 16 kHz, ``pre_skip`` 312. A estrutura (páginas, CRC, ``OpusHead``,
granule) é conferida em Python puro; o ``ffprobe`` confirma que o arquivo é aceito (pula sem ele).
"""

from __future__ import annotations

import json
import shutil
import struct
import subprocess
from pathlib import Path

import pytest

FIXTURE = (Path(__file__).resolve().parents[2]
           / "android/voz/src/test/resources/ogg/escrito.ogg")


def _crc_ogg(pagina: bytes) -> int:
    dados = pagina[:22] + b"\0\0\0\0" + pagina[26:]
    c = 0
    for b in dados:
        c ^= b << 24
        for _ in range(8):
            c = ((c << 1) ^ 0x04C11DB7) if c & 0x80000000 else c << 1
            c &= 0xFFFFFFFF
    return c


def _paginas(arquivo: bytes) -> list[tuple[int, int, list[bytes]]]:
    """(flags, granule, pacotes) de cada página, conferindo o CRC."""
    saida, o, parcial = [], 0, b""
    while o < len(arquivo):
        assert arquivo[o:o + 4] == b"OggS" and arquivo[o + 4] == 0
        nseg = arquivo[o + 26]
        tabela = arquivo[o + 27:o + 27 + nseg]
        fim = o + 27 + nseg + sum(tabela)
        pagina = arquivo[o:fim]
        assert struct.unpack_from("<I", pagina, 22)[0] == _crc_ogg(pagina)
        pacotes, d = [], 27 + nseg
        for s in tabela:
            parcial += pagina[d:d + s]
            d += s
            if s < 255:
                pacotes.append(parcial)
                parcial = b""
        saida.append((pagina[5], struct.unpack_from("<q", pagina, 6)[0], pacotes))
        o = fim
    assert parcial == b""
    return saida


def test_fixture_pequena_e_estrutura_ogg_opus():
    arquivo = FIXTURE.read_bytes()
    assert 0 < len(arquivo) <= 4096
    paginas = _paginas(arquivo)
    assert [f for f, _, _ in paginas] == [0x02, 0, 0x04]  # BOS, tags, EOS
    head = paginas[0][2][0]
    magia, versao, canais, pre_skip, taxa, ganho, familia = struct.unpack("<8sBBHIhB", head)
    assert (magia, versao, canais, pre_skip, taxa, ganho, familia) == (b"OpusHead", 1, 1, 312, 16000, 0, 0)
    assert paginas[1][2][0].startswith(b"OpusTags")
    audio = [p for _, _, ps in paginas[2:] for p in ps]
    assert len(audio) == 50 and all(p[0] == 0x48 for p in audio)
    assert paginas[-1][1] == 50 * 320 * 3  # granule final = amostras a 16 kHz × 3


@pytest.mark.skipif(shutil.which("ffprobe") is None, reason="sem ffprobe")
def test_ffprobe_aceita():
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,channels:format=duration",
         "-of", "json", str(FIXTURE)],
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert r.returncode == 0, r.stderr
    info = json.loads(r.stdout)
    (stream,) = info["streams"]
    assert stream["codec_name"] == "opus" and stream["channels"] == 1
    assert float(info["format"]["duration"]) == pytest.approx(1.0, abs=0.05)
