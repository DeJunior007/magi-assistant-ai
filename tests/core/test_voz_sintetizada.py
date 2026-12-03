"""A voz sintetizada no núcleo: ``[voz]``, ``SinteseSpeaker`` e ``VozRoteada`` (T3). Sem áudio."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace as NS

import numpy as np
import pytest

from magi.common import fala_texto
from magi.common.config import ConfigError
from magi.common.contracts import PcmFormat, SatelliteHello, SpeechMsg
from magi.common.events import audio_start, decode_hud, encode_hud, from_event
from magi.core import assemble as asm
from magi.core import i18n
from magi.core.assemble import _wire_sintese
from magi.core.sintese import speaker as sp
from magi.core.sintese.config import VozCfg
from magi.core.tts import PhraseSpeaker

LIGADA = VozCfg(modo="sintetizador")


class Link:
    """O satélite do PC: aceita ``duck`` e ``suave``."""

    def __init__(self, quem: str = "pc") -> None:
        self.hello = SatelliteHello(quem)
        self.pcm: list[bytes] = []
        self.opcoes: list[dict] = []

    async def play(self, audio, fmt: PcmFormat, *, duck: bool = True, suave: bool = False) -> None:
        self.opcoes.append({"duck": duck, "suave": suave, "fmt": fmt})
        self.pcm.append(b"".join([c async for c in audio]))


class LinkAntigo(Link):
    async def play(self, audio, fmt: PcmFormat) -> None:
        await super().play(audio, fmt)


class Ia:
    def __init__(self) -> None:
        self.ditas: list[str] = []
        self.fechada = self.invalidada = False

    async def say(self, text, link, *, personal, on_sentence=None) -> None:
        self.ditas.append(text)

    async def say_stream(self, texts, link, *, personal, on_sentence=None) -> None:
        self.ditas += [t async for t in texts]

    def invalidate(self) -> None:
        self.invalidada = True

    async def aclose(self) -> None:
        self.fechada = True


async def textos(*ts: str):
    for t in ts:
        yield t


def test_sem_a_secao_tudo_fica_na_voz_de_ia():
    assert VozCfg.from_raw(None) == VozCfg() and VozCfg().modo == "ia" and VozCfg().celular == "ia"
    assert VozCfg.from_raw({"modo": "sintetizador", "animais": {"mudo": True}}).modo == "sintetizador"
    for ruim in ({"modo": "robo"}, {"volume": 2}, {"ritmo": "1"}, {"mudo": 1}, {"celular": True}, 3):
        with pytest.raises(ConfigError):
            VozCfg.from_raw(ruim)


async def test_uma_frase_por_vez_com_a_duracao_e_o_ritmo():
    cfg = VozCfg(modo="sintetizador", ritmo=1.2)
    link, avisos = Link(), []
    await sp.SinteseSpeaker(cfg).say("Oi,  meu bem. Quer jogar?", link, personal=True,
                                     on_sentence=lambda *a: avisos.append(a))
    assert [a[0] for a in avisos] == ["Oi, meu bem."]  # a outra só quando começar a tocar
    total = sum(sp.duracao(t, 1.2) for t in ("Oi, meu bem.", "Quer jogar?"))
    assert len(link.pcm[0]) / 2 / sp.TAXA == pytest.approx(total, abs=1e-3)
    await asyncio.sleep(avisos[0][1] + 0.05)
    assert [(a[0], a[2], a[3]) for a in avisos] == [("Oi, meu bem.", 0, 1.2), ("Quer jogar?", 1, 1.2)]
    assert link.opcoes == [{"duck": False, "suave": True, "fmt": sp.FORMATO}]
    assert avisos[0][1] >= fala_texto.duracao("Oi, meu bem.") * 1.2


async def test_satelite_que_nao_conhece_as_opcoes_e_so_simbolos():
    link = LinkAntigo()
    s = sp.SinteseSpeaker(LIGADA)
    await s.say("Oi.", link, personal=False)
    await s.say("  ", link, personal=False)
    await s.say("...", link, personal=False)
    assert len(link.pcm) == 2 and any(link.pcm[0])


async def test_texto_longo_cala_no_fim_de_uma_frase_e_muda_continua_no_tempo():
    frase = "Esta frase tem perto de sessenta letras, contando os espaços. "
    link = Link()
    await sp.SinteseSpeaker(LIGADA).say(frase * 6, link, personal=True)
    n = round(sp.duracao(frase.strip()) * sp.TAXA)
    x = np.frombuffer(link.pcm[0], "<i2")
    assert len(x) == 6 * n
    soa = [bool(x[i * n: (i + 1) * n].any()) for i in range(6)]
    assert soa == [True] * 4 + [False] * 2  # R10: passou de 240 letras, o resto é só texto
    link = Link()
    await sp.SinteseSpeaker(VozCfg(modo="sintetizador", mudo=True)).say(frase, link, personal=True)
    assert len(link.pcm[0]) == 2 * n and not any(link.pcm[0])


async def test_interrompida_nao_avisa_mais():
    avisos: list = []

    class Corta(Link):
        async def play(self, audio, fmt, *, duck=True, suave=False):
            async for _ in audio:
                if len(avisos) == 1 and self.pcm:
                    raise asyncio.CancelledError
                self.pcm.append(b"x")

    with pytest.raises(asyncio.CancelledError):
        link = Corta()
        audio_de = sp.SinteseSpeaker(LIGADA).say("Um. Dois. Três.", link, personal=True,
                                                 on_sentence=lambda *a: avisos.append(a))
        await audio_de
    await asyncio.sleep(0.05)
    assert len(avisos) == 1


def test_expressao_e_volume_mudam_o_som_e_o_mesmo_pedido_da_os_mesmos_bytes():
    a = sp.sintetizar("Boa noite.", LIGADA)
    assert a == sp.sintetizar("Boa noite.", LIGADA) != sp.sintetizar("Boa noite.", LIGADA, "happy")
    meio = np.abs(np.frombuffer(sp.sintetizar("Boa noite.", VozCfg(volume=0.25)), "<i2")).max()
    assert meio == pytest.approx(np.abs(np.frombuffer(a, "<i2")).max() / 2, abs=2)


async def test_a_ironia_passa_das_reticencias():
    """A frase aprovada: o núcleo a divide nas reticências, e a segunda metade continua irônica."""
    link = Link()
    await sp.SinteseSpeaker(LIGADA).say("Que surpresa... morreu de novo. Boa noite.", link, personal=False)
    meio = sp.sintetizar("morreu de novo.", LIGADA, antes="Que surpresa...")
    assert meio != sp.sintetizar("morreu de novo.", LIGADA)
    partes = (sp.sintetizar("Que surpresa...", LIGADA), meio, sp.sintetizar("Boa noite.", LIGADA))
    assert link.pcm[0] == b"".join(partes)


async def test_quem_fala():
    ia, aula = Ia(), [False]
    v = sp.VozRoteada(VozCfg(modo="sintetizador", celular="off"), ia, lambda: aula[0])
    pc, cel = Link(), Link("celular")
    await v.say("Boa noite.", pc, personal=True, expression="happy")
    assert ia.ditas == [] and pc.pcm[0] == sp.sintetizar("Boa noite.", v.cfg, "happy")
    aula[0] = True
    await v.say("Good evening.", pc, personal=True, on_sentence=print, expression="happy")
    await v.say_stream(textos("One.", "Two."), pc, personal=True)
    assert ia.ditas == ["Good evening.", "One.", "Two."] and len(pc.pcm) == 1
    consumidas: list[str] = []

    async def gera():
        for t in ("Um.", "Dois."):
            consumidas.append(t)
            yield t

    await v.say_stream(gera(), cel, personal=True)  # R19b: nem na aula; e o turno termina
    await v.say("Oi.", cel, personal=True)
    assert cel.pcm == [b"", b""] and consumidas == ["Um.", "Dois."] and len(ia.ditas) == 3
    v.invalidate()
    await v.aclose()
    assert ia.invalidada and ia.fechada


async def test_com_ia_so_o_celular_desligado_muda():
    ia = Ia()
    v = sp.VozRoteada(VozCfg(celular="off"), ia)
    await v.say("Oi.", Link(), personal=True)
    cel = Link("celular")
    await v.say("Oi.", cel, personal=True)
    assert ia.ditas == ["Oi."] and cel.pcm == [b""]
    assert sp.VozRoteada(LIGADA, ia).escolher(cel) is ia  # celular = "ia": como hoje
    assert isinstance(sp.VozRoteada(LIGADA, None, lambda: True).escolher(Link()), sp.SinteseSpeaker)


def nucleo(ia) -> NS:
    return NS(deps=NS(speaker=ia, learning=None), providers=None, warn=lambda m: None)


def test_o_nucleo_so_muda_com_a_chave(tmp_path):
    ia = PhraseSpeaker(lambda: None, auto_warm=False)
    for voz in (None, {"modo": "ia"}, {"modo": "ia", "volume": 0.2}, {"modo": "errado"}):
        c = nucleo(ia)
        _wire_sintese(c, NS(raw={} if voz is None else {"voz": voz}))
        assert c.deps.speaker is ia
    c = nucleo(None)
    _wire_sintese(c, NS(raw={}))
    assert c.deps.speaker is None
    _wire_sintese(c, NS(raw={"voz": {"modo": "sintetizador"}}))  # não precisa de TTS
    v = c.deps.speaker
    assert isinstance(v, sp.VozRoteada) and v.ia is None and not v.em_aula()
    _wire_sintese(c, NS(raw={"voz": {"modo": "sintetizador"}}))
    assert c.deps.speaker is v


def test_mensagens_no_fio():
    assert "ritmo" not in encode_hud(SpeechMsg("Oi.", 1.0, 0))
    assert decode_hud(encode_hud(SpeechMsg("Oi.", 1.0, 2, 1.1))) == SpeechMsg("Oi.", 1.0, 2, 1.1)
    assert set(audio_start().data) == {"rate", "width", "channels", "timestamp"}  # "ia": como hoje
    ev = audio_start(sp.FORMATO, duck=False, suave=True)
    assert ev.data["duck"] is False and ev.data["suave"] is True and from_event(ev).rate == sp.TAXA


class Provedores:
    def __init__(self) -> None:
        self.feito: list = []

    async def warm(self, *, tts: bool = True) -> int:
        self.feito.append(("warm", tts))
        return 1

    def unload_tts(self) -> None:
        self.feito.append("unload")


@pytest.fixture
def sem_aula():
    yield
    i18n.configure_aula(None)


async def test_a_aula_fala_ingles_com_a_voz_de_ia_e_so_ela_carrega_o_modelo(sem_aula, monkeypatch):
    aberta = [False]
    monkeypatch.setattr(asm.learning_voice, "session_active", lambda deps: aberta[0])
    monkeypatch.setattr(asm, "AULA_SOLTA_S", 0.01)
    i18n.configure("pt-br")
    i18n.configure_listen(None)
    c = nucleo(Ia())
    c.providers, c.tasks = Provedores(), []
    _wire_sintese(c, NS(raw={"voz": {"modo": "sintetizador", "celular": "off"}}))
    await c.deps.prewarm()
    assert c.providers.feito == [("warm", False)]
    assert (i18n.language(), i18n.listen_language(), i18n.tr("Pronto.")) == ("pt-br", "pt", "Pronto.")
    aberta[0] = True
    asm.aula_mudou(c, True)
    await asyncio.gather(*c.tasks)
    assert c.providers.feito[-1] == ("warm", True)
    assert (i18n.language(), i18n.listen_language()) == ("en-gb", "auto")
    assert "britânico" in i18n.language_name()
    await c.deps.prewarm()
    assert c.providers.feito[-1] == ("warm", True)
    asm.aula_mudou(c, False)
    await asyncio.sleep(0.05)
    assert "unload" not in c.providers.feito  # reabriu antes do prazo
    aberta[0] = False
    asm.aula_mudou(c, False)
    await asyncio.sleep(0.05)
    assert c.providers.feito[-1] == "unload" and i18n.language() == "pt-br"


async def test_com_a_voz_de_ia_a_aula_nao_mexe_em_nada(sem_aula):
    c = nucleo(Ia())
    c.providers, c.tasks, c.deps.prewarm = Provedores(), [], "o de sempre"
    _wire_sintese(c, NS(raw={"voz": {"celular": "off"}}))
    asm.aula_mudou(c, True)
    asm.aula_mudou(c, False)
    assert c.deps.prewarm == "o de sempre" and not c.providers.feito and not c.tasks
    assert i18n._em_aula is None
