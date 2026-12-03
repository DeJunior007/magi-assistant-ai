"""Quem fala: ``SinteseSpeaker`` (a voz sintetizada) e ``VozRoteada`` (qual voz fala agora).

- ``SinteseSpeaker``: uma frase por vez, texto → ``fala_texto.pulsos`` → ``notas`` → PCM de 24 kHz, pelo
  mesmo ``link.play``. ``on_sentence`` leva um quarto valor, ``ritmo``: com ele a tela segue a mesma lista.
- Muda, ou depois de ``LIMITE`` caracteres (R10), a frase sai em silêncio com a mesma duração: a boca e o
  texto continuam iguais.
- ``VozRoteada``: celular desligado → nada; aula aberta → a voz de IA; o resto, o sintetizador.
"""

from __future__ import annotations

import asyncio
import inspect
import re
from collections.abc import AsyncIterable, AsyncIterator, Callable
from typing import Any

from magi.common import fala_texto
from magi.common.contracts import PcmFormat, SatelliteLink, Speaker
from magi.core.compose import sentences
from magi.core.sintese.altura import emocao, notas
from magi.core.sintese.config import IA, OFF, SINTETIZADOR, VozCfg
from magi.core.sintese.timbre import CAUDA_S, TAXA, VOCAL_75, frase_pcm
from magi.core.tts import _chunks, _Playhead

FORMATO = PcmFormat(TAXA, 2, 1)
LIMITE = 240  # R10: caracteres falados por envio; o som para no fim de uma frase
CELULAR = "celular"  # = id do ``magi.elo.remote.RemoteLink``
OnSentence = Callable[[str, float | None, int, float], None]
_ESPACOS = re.compile(r"\s+")


def duracao(texto: str, ritmo: float = 1.0) -> float:
    """A frase falada inteira: as sílabas, a pausa do fim e o resto da sala."""
    ps = fala_texto.pulsos(texto)
    if not ps:
        return 0.0
    pausa = 0.0
    if ps[-1].tom == fala_texto.PAUSA:
        pausa = max(fala_texto.PAUSAS.get(c, 0.0) for c in texto[ps[-1].letra:])
    return fala_texto.duracao(texto) * ritmo + max(pausa * ritmo, CAUDA_S)


def sintetizar(
    texto: str, cfg: VozCfg, expressao: str | None = None, *, som: bool = True, antes: str = "",
) -> bytes:
    """PCM de ``texto`` (uma frase). Puro (R6). ``antes``: a frase de antes;
    se ela parou em reticências e esta continua ("Que surpresa... de novo."), a emoção é uma só."""
    total = duracao(texto, cfg.ritmo)
    if not som or cfg.mudo or not cfg.volume:
        return bytes(2 * round(total * TAXA))
    junto = antes.endswith(("...", "…")) and texto[:1].islower()
    e = emocao(f"{antes} {texto}" if junto else texto, expressao)
    ns = notas(texto, fala_texto.pulsos(texto), e, fala_texto.SILABA_S, cfg.ritmo)
    return frase_pcm(VOCAL_75, ns, total, cfg.volume)


class SinteseSpeaker:
    """``Speaker`` da voz sintetizada. Nada fica guardado entre as falas."""

    def __init__(self, cfg: VozCfg) -> None:
        self.cfg = cfg

    async def say(
        self, text: str, link: SatelliteLink, *, personal: bool, on_sentence: OnSentence | None = None,
        expression: str | None = None,
    ) -> None:
        if text.strip():
            await self.say_stream(_um(text), link, personal=personal, on_sentence=on_sentence,
                                  expression=expression)

    async def say_stream(
        self, texts: AsyncIterable[str], link: SatelliteLink, *, personal: bool,
        on_sentence: OnSentence | None = None, expression: str | None = None,
    ) -> None:
        audio = self._falar(texts, on_sentence, expression)
        await link.play(audio, FORMATO, **_opcoes(link, duck=self.cfg.abaixar_musica, suave=True))

    async def _falar(
        self, texts: AsyncIterable[str], on_sentence: OnSentence | None, expressao: str | None,
    ) -> AsyncIterator[bytes]:
        ritmo = self.cfg.ritmo
        relogio = None
        if on_sentence is not None:
            relogio = _Playhead(FORMATO, lambda t, dur, i: on_sentence(t, dur, i, ritmo))
        falados, antes = 0, ""
        try:
            async for cru in texts:
                for frase in sentences(_ESPACOS.sub(" ", cru).strip()):
                    pcm = await asyncio.to_thread(
                        sintetizar, frase, self.cfg, expressao, som=falados < LIMITE, antes=antes)
                    falados, antes = falados + len(frase), frase
                    if not pcm:  # só símbolos: nada a dizer
                        continue
                    if relogio is not None:
                        relogio.start(frase, len(pcm))
                        relogio.advance(len(pcm))
                    async for bloco in _chunks(pcm, FORMATO):
                        yield bloco
        except BaseException:
            if relogio is not None:
                relogio.cancel()
            raise


class VozRoteada:
    """``Speaker`` que escolhe a voz a cada fala. ``ia`` é o ``PhraseSpeaker`` (ou ``None``, sem TTS)."""

    def __init__(self, cfg: VozCfg, ia: Speaker | None, em_aula: Callable[[], bool] = lambda: False) -> None:
        self.cfg, self.ia, self.em_aula = cfg, ia, em_aula
        self.sintese = SinteseSpeaker(cfg)

    def escolher(self, link: Any) -> Any:
        """Quem fala neste satélite agora; ``None`` = ninguém (só o texto)."""
        celular = getattr(getattr(link, "hello", None), "satellite", "") == CELULAR
        if celular and self.cfg.celular == OFF:
            return None
        if self.cfg.modo != SINTETIZADOR or celular:
            return self.ia
        if self.cfg.aula == IA and self.ia is not None and self.em_aula():
            return self.ia
        return self.sintese

    async def say(
        self, text: str, link: SatelliteLink, *, personal: bool, on_sentence: Any = None,
        expression: str | None = None,
    ) -> None:
        quem = self.escolher(link)
        if quem is None:
            await link.play(_calado(_um(text)), FORMATO)  # o turno termina como sempre, por ``playback-done``
            return
        await quem.say(text, link, personal=personal,
                       **_aceitos(quem.say, on_sentence=on_sentence, expression=expression))

    async def say_stream(
        self, texts: AsyncIterable[str], link: SatelliteLink, *, personal: bool, on_sentence: Any = None,
        expression: str | None = None,
    ) -> None:
        quem = self.escolher(link)
        if quem is None:
            await link.play(_calado(texts), FORMATO)
            return
        await quem.say_stream(texts, link, personal=personal,
                              **_aceitos(quem.say_stream, on_sentence=on_sentence, expression=expression))

    def invalidate(self) -> None:
        if hasattr(self.ia, "invalidate"):
            self.ia.invalidate()

    async def aclose(self) -> None:
        if hasattr(self.ia, "aclose"):
            await self.ia.aclose()


def _aceitos(f: Callable[..., Any], **kw: Any) -> dict[str, Any]:
    """Só os argumentos com valor que ``f`` conhece."""
    pode = inspect.signature(f).parameters
    return {k: v for k, v in kw.items() if v is not None and k in pode}


def _opcoes(link: Any, **kw: Any) -> dict[str, Any]:
    """``duck`` e ``suave`` só para o satélite que os entende (o celular não)."""
    return _aceitos(link.play, **kw)


async def _um(texto: str) -> AsyncIterator[str]:
    yield texto


async def _calado(textos: AsyncIterable[str]) -> AsyncIterator[bytes]:
    """Consome as frases (quem as gera espera por isso) e não manda som."""
    async for _ in textos:
        pass
    return
    yield b""  # pragma: no cover - só para ser um gerador
