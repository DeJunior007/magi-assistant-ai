"""Transcrição local (faster-whisper), sem chave, sem internet e sem mandar a voz para fora do PC.

Config::

    [providers.whisper]
    local = true

    [tasks]
    stt = { provider = "whisper", model = "small", language = "pt" }

O modelo vem do cache do Hugging Face (nada é baixado aqui). Ele carrega na primeira ativação
(``warm``, enquanto o Pedro ainda está falando) e sai da memória depois de ``OCIOSO_S`` sem uso.
O VAD do próprio faster-whisper descarta ruído e silêncio antes do modelo: sem voz, texto vazio.
"""

from __future__ import annotations

import asyncio
import contextlib
import ctypes
import gc
import logging
import re
import threading
from typing import Any

import numpy as np

from magi.common.config import ProviderConfig
from magi.common.contracts import ApiKey, PcmFormat, ProviderError, Transcript, Usage
from magi.providers.base import CallCtx, audio_seconds, with_timeout

log = logging.getLogger(__name__)

RATE = 16_000
OCIOSO_S = 900.0
THREADS = 4
#: Frases do dia a dia dela: põem o modelo no tom de ordem curta ("Abre o", e não "Abril").
CONTEXTO = "Condessa, abre o FIFA. Abre o Spotify. Roda o jogo. Fecha o jogo. Pausa a música. Apaga os LEDs."


class WhisperBackend:
    def __init__(self, pcfg: ProviderConfig) -> None:
        self.threads = int(pcfg.options.get("threads", THREADS))
        self.idle_s = float(pcfg.options.get("idle_s", OCIOSO_S))
        self._models: dict[str, Any] = {}
        self._lock = threading.Lock()  # um áudio por vez: o modelo já usa ``threads`` núcleos
        self._timer: asyncio.TimerHandle | None = None

    def _load(self, name: str) -> Any:
        if name not in self._models:
            from faster_whisper import WhisperModel

            try:
                self._models[name] = WhisperModel(
                    name, device="cpu", compute_type="int8", cpu_threads=self.threads, local_files_only=True
                )
            except Exception as e:  # modelo fora do cache, arquivo quebrado
                raise ProviderError(f"whisper: não carregou o modelo '{name}': {e}") from e
            log.info("whisper: modelo '%s' carregado", name)
        return self._models[name]

    def _run(self, ctx: CallCtx, audio: bytes, fmt: PcmFormat, hint: str, language: str) -> str:
        x = np.frombuffer(audio, "<i2").astype(np.float32) / 32768
        if fmt.channels > 1:
            x = x[: len(x) // fmt.channels * fmt.channels].reshape(-1, fmt.channels).mean(axis=1)
        if fmt.rate != RATE and len(x):
            n = int(len(x) * RATE / fmt.rate)
            x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
        lang = str(ctx.options.get("language") or language)
        names = re.split(r"Vocabul(?:ário|ary): ", hint)[-1].rstrip(".")
        with self._lock:
            segments, _ = self._load(ctx.model).transcribe(
                x,
                language=None if lang == "auto" else lang,
                beam_size=int(ctx.options.get("beam_size", 2)),
                vad_filter=True,
                condition_on_previous_text=False,
                without_timestamps=True,
                initial_prompt=CONTEXTO if lang == "pt" else None,
                hotwords=names or None,
            )
            return " ".join(s.text.strip() for s in segments).strip()

    async def transcribe(
        self, key: ApiKey, ctx: CallCtx, audio: bytes, fmt: PcmFormat, hint: str, language: str
    ) -> tuple[Transcript, Usage | None]:
        if fmt.width != 2:
            raise ProviderError("whisper: só PCM de 16 bits")
        text = await with_timeout(ctx, asyncio.to_thread(self._run, ctx, audio, fmt, hint, language))
        self._descansar()
        return Transcript.raw(text, language), ctx.usage(audio_seconds(audio, fmt))

    async def warm(self, key: ApiKey, ctx: CallCtx) -> None:
        def load() -> None:
            with self._lock:
                self._load(ctx.model)

        await asyncio.to_thread(load)
        self._descansar()

    def _descansar(self) -> None:
        """Conta de novo o tempo parado até soltar o modelo."""
        if self._timer is not None:
            self._timer.cancel()
        self._timer = asyncio.get_running_loop().call_later(self.idle_s, self.unload)

    def unload(self) -> None:
        if not self._lock.acquire(blocking=False):  # transcrevendo agora: o fim dela conta de novo
            return
        try:
            if not self._models:
                return
            self._models.clear()
        finally:
            self._lock.release()
        gc.collect()
        with contextlib.suppress(OSError, AttributeError):  # só na glibc
            ctypes.CDLL(None).malloc_trim(0)
        log.info("whisper: modelo fora da memória")

    # -- o resto do contrato: só transcreve --------------------------------------------------

    def _so_stt(self, *_: Any, **__: Any) -> Any:
        raise ProviderError("whisper só faz transcrição (stt)")

    tts_format = synthesize = embed_dimensions = _so_stt

    async def _so_stt_async(self, *_: Any, **__: Any) -> Any:
        self._so_stt()

    chat = ask = embed = search = _so_stt_async
