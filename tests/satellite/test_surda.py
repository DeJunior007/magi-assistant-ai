"""Condessa surda: nada do microfone é ouvido nem enviado, menos com o atalho segurado.

Cada bloco falso carrega o próprio índice nas amostras, então dá para dizer exatamente quais
blocos chegaram ao núcleo.
"""

import asyncio
import subprocess
import sys

import numpy as np
import pytest
from wyoming.audio import AudioChunk

from magi.common.contracts import CHUNK_SAMPLES, AudioEnd, AudioEndReason, ListenRequest, WakeEvent
from magi.common.events import from_event, to_event
from magi.satellite import surda
from magi.satellite.__main__ import main, wake_loop
from magi.satellite.ptt import PttSource, PushToTalk
from magi.satellite.wake import WakeSpotter


class Detector:
    """Acorda nos blocos de índice em ``wakes``; anota tudo que ouviu e os resets."""

    name = "fake"

    def __init__(self, wakes=()):
        self.wakes, self.ouvidos, self.resets = set(wakes), [], 0

    def process(self, block):
        self.ouvidos.append(int(block[0]))
        return 1.0 if int(block[0]) in self.wakes else 0.0

    def reset(self):
        self.resets += 1


class Voz:
    name = "voz"

    def process(self, block):
        return 0.9

    def reset(self):
        pass


class Client:
    def __init__(self):
        self.events = []

    async def send(self, msg):
        return await self.send_event(to_event(msg))

    async def send_event(self, ev):
        self.events.append(from_event(ev))
        return True

    @property
    def blocos(self):
        return [int(np.frombuffer(e.audio, "<i2")[0]) for e in self.events if isinstance(e, AudioChunk)]

    @property
    def fins(self):
        return [e.reason for e in self.events if isinstance(e, AudioEnd)]

    @property
    def tipos(self):
        return [to_event(e).type if not hasattr(e, "event") else e.event().type for e in self.events]


async def rodar(arq, n, script, *, wakes=(), listens=None):
    """Passa os blocos 1..n; antes do bloco ``i`` roda ``script[i]`` (ações em ordem)."""
    ptt, client, det = PushToTalk(), Client(), Detector(wakes)
    fila = asyncio.Queue() if listens is None else listens
    acoes = {
        "surda": lambda: surda.definir(True, arq),
        "ouve": lambda: surda.definir(False, arq),
        "aperta": lambda: ptt.set(PttSource.KEYBOARD, True),
        "solta": lambda: ptt.set(PttSource.KEYBOARD, False),
        "listen": lambda: fila.put_nowait(ListenRequest(timeout_ms=3000, reason="followup")),
    }

    class Mic:
        async def blocks(self):
            for i in range(1, n + 1):
                for a in script.get(i, "").split():
                    acoes[a]()
                yield np.full(CHUNK_SAMPLES, i, "<i2").tobytes()

    await wake_loop(Mic(), WakeSpotter(det, gate_dbfs=None), client, "pc", vad=Voz(), listens=fila,
                    ptt=ptt, surda=lambda: surda.ligada(arq))
    return client, det


@pytest.fixture
def arq(tmp_path):
    return tmp_path / "magi" / "surda"


async def test_surda_nao_ouve_nem_acorda(arq):
    client, det = await rodar(arq, 20, {1: "surda"}, wakes=range(1, 21))
    assert client.events == [] and det.ouvidos == []


async def test_gravacao_do_wake_e_cancelada_na_hora(arq):
    client, det = await rodar(arq, 20, {8: "surda"}, wakes=[3])
    assert isinstance(client.events[0], WakeEvent)
    assert client.fins == [AudioEndReason.CANCELLED]
    assert max(client.blocos) == 7


async def test_escuta_em_curso_e_cancelada_na_hora(arq):
    client, _ = await rodar(arq, 20, {3: "listen", 8: "surda"})
    assert client.fins == [AudioEndReason.CANCELLED]
    assert client.blocos == [3, 4, 5, 6, 7]


async def test_magi_listen_respondido_sem_audio(arq):
    client, _ = await rodar(arq, 20, {1: "surda", 5: "listen"})
    assert client.blocos == []
    assert client.tipos == ["audio-start", "audio-stop"]
    assert client.fins == [AudioEndReason.CANCELLED]


async def test_atalho_grava_so_enquanto_segurado(arq):
    script = {1: "surda", 10: "aperta", 15: "solta", 20: "listen"}
    client, det = await rodar(arq, 30, script, wakes=range(1, 31))
    # o bloco 10 começou antes do aperto e não há pré-rolo; a continuação (20) é recusada
    assert client.blocos == [11, 12, 13, 14]
    assert client.fins == [AudioEndReason.PTT_RELEASE, AudioEndReason.CANCELLED]
    assert det.ouvidos == []


async def test_ligar_com_o_atalho_segurado_nao_corta(arq):
    client, _ = await rodar(arq, 20, {5: "aperta", 8: "surda", 12: "solta"})
    assert client.fins == [AudioEndReason.PTT_RELEASE]
    assert client.blocos[-1] == 11


async def test_atalho_alem_do_teto_nao_volta_a_ouvir(arq):
    """15 s segurando encerram a gravação; ainda segurado e surda, nada mais é ouvido."""
    client, det = await rodar(arq, 260, {1: "surda", 5: "aperta"}, wakes=range(1, 261))
    assert client.fins == [AudioEndReason.MAX_LENGTH]
    assert det.ouvidos == [] and len(client.blocos) < 200


async def test_ao_desligar_volta_a_ouvir_sem_vazar(arq):
    client, det = await rodar(arq, 30, {10: "surda", 20: "ouve"}, wakes=[22])
    assert det.resets >= 2  # janela do modelo esquecida ao ligar e ao desligar
    assert det.ouvidos == [*range(1, 10), 21, 22]  # 20 é o bloco da virada
    assert isinstance(client.events[0], WakeEvent)
    assert min(client.blocos) == 21  # pré-rolo só com o que veio depois


def test_reset_do_spotter_esquece_o_portao():
    det = Detector()
    sp = WakeSpotter(det, gate_dbfs=-50.0)
    sp.feed(np.full(CHUNK_SAMPLES, 1, "<i2"), now=0.0)  # silêncio: fica guardado no portão
    sp.reset()
    sp.feed(np.full(CHUNK_SAMPLES, 9000, "<i2"), now=0.1)
    assert det.ouvidos == [9000]


def test_arquivo_e_acoes(arq):
    assert surda.aplicar("estado", arq) is False
    assert not arq.parent.exists()  # consultar não cria nada
    assert surda.aplicar("on", arq) is True and surda.aplicar("on", arq) is True
    assert surda.aplicar("alternar", arq) is False and surda.aplicar("alternar", arq) is True
    assert surda.aplicar("off", arq) is False and surda.aplicar("off", arq) is False
    with pytest.raises(ValueError):
        surda.aplicar("talvez", arq)


def test_cli_so_mexe_no_arquivo(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))

    def nao(*a, **k):
        raise AssertionError("não devia rodar o satélite")

    monkeypatch.setattr("magi.satellite.__main__.run", nao)
    monkeypatch.setattr("magi.satellite.__main__.load_settings", nao)
    arq = tmp_path / "magi" / "surda"
    passos = ((["on"], True), (["estado"], True), (["off"], False), ([], True), (["alternar"], False))
    for args, existe in passos:
        main(["--surda", *args])
        assert arq.exists() is existe
        assert ("surda" in capsys.readouterr().out) is existe


def test_cli_diz_quando_nao_conseguiu(tmp_path, monkeypatch):
    (tmp_path / "magi").write_text("é arquivo, não pasta")
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    with pytest.raises(SystemExit) as e:
        main(["--surda", "on"])
    assert "não consegui" in str(e.value)


def test_modulo_leve():
    code = ("import sys, magi.satellite.surda; "
            "print([m for m in ('numpy', 'wyoming', 'onnxruntime') if m in sys.modules])")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"
