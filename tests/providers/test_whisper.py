"""Transcrição local (faster-whisper) com um modelo falso: nada é carregado aqui."""

from __future__ import annotations

from types import SimpleNamespace as NS

import numpy as np
import pytest

from magi.common.config import ProviderConfig
from magi.common.contracts import ApiKey, PcmFormat, ProviderError, ProviderTask
from magi.providers.base import CallCtx
from magi.providers.registry import Registry
from magi.providers.whisper_provider import WhisperBackend

KEY = ApiKey(provider="whisper", name="local", secret="")


class FakeModel:
    def __init__(self, *partes: str) -> None:
        self.partes, self.calls = partes, []

    def transcribe(self, x, **kw):
        self.calls.append((x, kw))
        return (NS(text=t) for t in self.partes), None


def make(*partes: str, **options) -> tuple[WhisperBackend, FakeModel, CallCtx]:
    b, fake = WhisperBackend(ProviderConfig("whisper", (), options={"local": True})), FakeModel(*partes)
    b._models["small"] = fake
    return b, fake, CallCtx(provider="whisper", task=ProviderTask.STT, model="small", options=options)


async def test_junta_os_trechos_e_passa_so_os_nomes_da_dica():
    b, fake, ctx = make(" Rodar", " FIFA 22. ", language="pt")
    hint = "Pedro fala em português. Vocabulário: FIFA 22, LEDs."
    t, uso = await b.transcribe(KEY, ctx, b"\0\0" * 16_000, PcmFormat(), hint, "auto")
    x, kw = fake.calls[0]
    assert t.heard == "Rodar FIFA 22." and uso.input_units == 1.0
    assert kw["language"] == "pt" and kw["hotwords"] == "FIFA 22, LEDs" and kw["vad_filter"]
    assert x.dtype == np.float32 and len(x) == 16_000


async def test_so_ruido_volta_vazio_e_auto_deixa_o_modelo_detectar():
    b, fake, ctx = make()
    t, _ = await b.transcribe(KEY, ctx, b"\0\0" * 48_000, PcmFormat(rate=48_000), "", "auto")
    assert t.heard == "" and fake.calls[0][1]["language"] is None and len(fake.calls[0][0]) == 16_000


async def test_unload_solta_o_modelo_mas_nao_no_meio_de_um_audio():
    b, _, _ = make()
    with b._lock:
        b.unload()
        assert b._models
    b.unload()
    assert not b._models


async def test_so_transcreve():
    b, _, ctx = make()
    with pytest.raises(ProviderError):
        await b.chat(KEY, ctx, [], (), False)


async def test_pelo_registro_recebe_voz_sem_chave(make_config, budget):
    b, _, _ = make("oi")
    cfg = make_config(
        providers={"whisper": {"local": True}}, tasks={"stt": {"provider": "whisper", "model": "small"}}
    )
    reg = Registry(cfg, budget, backends={"whisper": lambda c: b}, get_secret=lambda n: None)
    assert reg.stt().ready()
    assert (await reg.stt().transcribe(b"\0\0" * 160, PcmFormat(), personal=True)).heard == "oi"
