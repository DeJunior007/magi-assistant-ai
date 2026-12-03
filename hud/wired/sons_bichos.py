"""Sons raros e baixos dos animais do santuário (specs/condessa-voz, R21 a R24).

- ``Regra``: pode soar agora? No máximo 4 por hora somando todos, 1 a cada 10 min por animal (a coruja, 1 por
  hora); nunca com ela falando, ouvindo ou pensando, nem com jogo aberto, nem das 23h às 7h. Pura, com o
  relógio de quem chama.
- ``Gatilhos``: olha os pets do palco (sem mexer neles) e diz o que acabou de acontecer: a gata chegou, a gata
  deitou perto dela, o corvo chegou, é noite com o acessório da Sonserina. O uivo não espera a olhada: o lobo
  avisa no quadro em que começa (``Lobo.ao_uivar``), e segura a pose enquanto o som dura.
- ``Sons``: junta os dois e toca (``Tocador``). Antes, uma thread confere se há call no Discord; sem resposta,
  não toca.

Nasce **mudo**: só toca com ``[voz.animais] mudo = false`` no ``config.toml``, lido na hora de cada som.
``com_jogo = true`` deixa soar com jogo aberto (lobo, corvo e coruja só aparecem com o jogo deles aberto).

Os WAV de ``hud/sons`` são síntese nossa, sem amostra de jogo, já com o volume nivelado entre si. O uivo foi
sintetizado das curvas medidas num uivo real CC0 (Freesound 500646, betchkal); a gravação não entra nele.
"""

from __future__ import annotations

import logging
import os
import subprocess
import threading
import time
import tomllib
import wave
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)

SONS_DIR = Path(__file__).resolve().parents[1] / "sons"
SONS: dict[str, tuple[str, ...]] = {  # "animal:som" → os arquivos, que se revezam
    "coruja:pio": ("coruja.wav",),
    "corvo:grasnado": ("corvo.wav",),
    "gata:miado": ("gata-miado-1.wav", "gata-miado-2.wav", "gata-miado-3.wav"),
    "gata:ronronar": ("gata-ronronar.wav",),
    "lobo:uivo": ("lobo-uivo.wav",),
}
POR_HORA = 4
ENTRE_S = {"coruja": 3600.0}  # por animal; os outros, ENTRE_PADRAO_S
ENTRE_PADRAO_S = 600.0
CALADA = (23, 7)  # das 23h às 7h, nenhum
CORUJA_DESDE = 18  # h
GANHO = 10 ** (-14 / 20)  # R24: 12 dB abaixo da voz dela, com 2 de folga
PERTO = 220.0  # base 1920: a gata "perto dela" (= condessa_pontos.GATA_LONGE)
TAXA = 24_000
BLOCO_S, ADIANTE_S, SAIDA_MS, SUMIR_S = 0.02, 0.04, 50, 0.04  # R23: 20 + 40 + 50 + 40 = 150 ms no pior caso
PACAT = ("pacat", "--playback", "--raw", "--format=s16le", f"--rate={TAXA}", "--channels=1",
         f"--latency-msec={SAIDA_MS}", "--client-name=magi", "--stream-name=animais")
VALE_S = 1.5  # a resposta da call demorou mais que isto: o momento passou
PASSO_MS = 50
UIVO_S = 2.9  # do som do uivo até ele ficar baixo (o resto é eco): o lobo fecha a boca aí
DISCORD = ("discord", "vesktop", "webcord", "webrtc voiceengine")


# ---------------------------------------------------------------- configuração


@dataclass(frozen=True)
class Config:
    mudo: bool = True
    com_jogo: bool = False
    por_hora: int = POR_HORA
    volume: float = 0.5  # o da voz dela (``[voz] volume``): os animais ficam sempre abaixo


def config_path() -> Path:
    if env := os.environ.get("MAGI_CONFIG"):
        return Path(env).expanduser()
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "magi" / "config.toml"


def ler_config(caminho: Path | None = None) -> Config:
    """``[voz.animais]`` e ``[voz] volume``; ausente, ilegível ou valor estranho → mudo."""
    try:
        voz = tomllib.loads((caminho or config_path()).read_text(encoding="utf-8")).get("voz")
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return Config()
    voz = voz if isinstance(voz, dict) else {}
    a = voz.get("animais")
    a = a if isinstance(a, dict) else {}
    vol, hora = voz.get("volume", 0.5), a.get("por_hora", POR_HORA)
    vol = float(vol) if isinstance(vol, (int, float)) and not isinstance(vol, bool) else 0.5
    hora = hora if isinstance(hora, int) and not isinstance(hora, bool) else POR_HORA
    return Config(mudo=a.get("mudo", True) is not False, com_jogo=a.get("com_jogo") is True,
                  por_hora=max(0, min(POR_HORA, hora)), volume=max(0.0, min(1.0, vol)))


def config_do_hud() -> Config:
    """A do ``config.toml``; sem tela de verdade (testes, prévias), sempre mudo."""
    sem_tela = os.environ.get("QT_QPA_PLATFORM") in ("offscreen", "minimal")
    return Config() if sem_tela or os.environ.get("MAGI_NO_SONS") == "1" else ler_config()


# ---------------------------------------------------------------- a regra


class Regra:
    """R22 e R23, sem tempo próprio: ``mono`` em segundos, ``hora`` de 0 a 23."""

    def __init__(self) -> None:
        self._feitos: deque[float] = deque()
        self._ultimo: dict[str, float] = {}

    def pode(self, animal: str, mono: float, hora: int, *, ocupada: bool, jogo: bool, cfg: Config) -> bool:
        de, ate = CALADA
        if cfg.mudo or ocupada or (jogo and not cfg.com_jogo) or hora >= de or hora < ate:
            return False
        while self._feitos and mono - self._feitos[0] >= 3600.0:
            self._feitos.popleft()
        if len(self._feitos) >= cfg.por_hora:
            return False
        return mono - self._ultimo.get(animal, float("-inf")) >= ENTRE_S.get(animal, ENTRE_PADRAO_S)

    def tocou(self, animal: str, mono: float) -> None:
        self._feitos.append(mono)
        self._ultimo[animal] = mono


# ---------------------------------------------------------------- o que aconteceu no palco


class Gatilhos:
    """Compara os pets com a última olhada. Na primeira, só aprende: abrir o HUD não faz ninguém soar."""

    def __init__(self) -> None:
        self._antes: dict[str, bool] | None = None
        self._gata_voltando = False  # saiu de cena: o miado é quando ela volta e para

    def olhar(self, ator, elementos, hora: int) -> list[str]:
        """Os sons que o que acabou de acontecer pede, do mais raro ao mais comum."""
        agora = {"coruja:pio": getattr(ator, "acessorio", None) == "sonserina" and hora >= CORUJA_DESDE}
        for e in elementos:
            nome = getattr(e, "NOME", "")
            if nome == "corvo":
                agora["corvo:grasnado"] = bool(e.visivel and getattr(e, "_chegou_cb", False))
            elif nome == "gata":
                if e.aqui() is None:
                    self._gata_voltando = True
                chegou = self._gata_voltando and e.aqui() is not None and e.parada() == e.aqui()
                agora["gata:miado"] = chegou
                if chegou:
                    self._gata_voltando = False
                agora["gata:ronronar"] = e.estado == "gato:deitado" and self._perto(ator, e)
        antes, self._antes = self._antes, agora
        if antes is None:
            return []
        return [som for som in SONS if agora.get(som) and not antes.get(som)]

    @staticmethod
    def _perto(ator, gata) -> bool:
        x, piso = ator.posicao
        aqui = gata.aqui()
        return aqui is not None and aqui[1] == piso and abs(aqui[0] - x) <= PERTO


# ---------------------------------------------------------------- a call e o som


def em_call(saida: str | None = None) -> bool:
    """Há captura de microfone do Discord aberta? Na dúvida (sem ``pactl``, erro, demora), sim: não toca."""
    if saida is None:
        try:
            r = subprocess.run(["pactl", "list", "source-outputs"], capture_output=True, text=True,
                               timeout=1.0, env={**os.environ, "LC_ALL": "C"}, check=True)
        except (OSError, subprocess.SubprocessError):
            return True
        saida = r.stdout
    blocos = saida.lower().split("source output #")[1:]
    return any("corked: no" in b and any(d in b for d in DISCORD) for b in blocos)


class Tocador:
    """Um som por vez: um ``pacat`` que só vive enquanto o som toca, alimentado por uma thread quase em
    tempo real (``ADIANTE_S`` à frente), para ``sumir`` ser só escrever o som baixando. O ``QSoundEffect``
    foi medido e custa 88 MB e 340 ms, e abre os decodificadores da placa de vídeo."""

    def __init__(self, comando: tuple[str, ...] = PACAT) -> None:
        self.comando = comando
        self._parar: threading.Event | None = None
        self.thread: threading.Thread | None = None

    def tocar(self, arquivo: Path, volume: float) -> None:
        self.sumir()
        with wave.open(str(arquivo)) as w:
            if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (TAXA, 1, 2):
                raise ValueError(f"{arquivo.name}: formato inesperado")
            x = np.frombuffer(w.readframes(w.getnframes()), "<i2") * min(1.0, max(0.0, volume))
        self._parar = parar = threading.Event()
        self.thread = threading.Thread(target=self._tocar, args=(x, parar), name="sons-tocar", daemon=True)
        self.thread.start()

    def _tocar(self, x: np.ndarray, parar: threading.Event) -> None:
        n, some = int(TAXA * BLOCO_S), int(TAXA * SUMIR_S)
        try:
            with subprocess.Popen(self.comando, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL) as p:
                inicio = time.monotonic()
                for i in range(0, len(x), n):
                    falta = inicio + i / TAXA - ADIANTE_S - time.monotonic()
                    if parar.wait(max(0.0, falta)):
                        fim = x[i: i + some]
                        p.stdin.write((fim * np.linspace(1, 0, len(fim))).astype("<i2").tobytes())
                        break
                    p.stdin.write(x[i: i + n].astype("<i2").tobytes())
                    p.stdin.flush()
        except OSError as e:  # sem pacat, ou o servidor de som caiu
            log.info("som de animal não tocou: %s", e)

    def sumir(self) -> None:
        """Baixa até zero em ``SUMIR_S`` e fecha (R23: com a folga e a saída, ≤ 150 ms). Não espera."""
        if self._parar is not None:
            self._parar.set()
            self._parar = None

    soltar = sumir


def _agendar_qt(ms: int, fn) -> None:
    from PySide6.QtCore import QTimer

    QTimer.singleShot(ms, fn)


def _numa_thread(fn) -> None:
    threading.Thread(target=fn, name="sons-call", daemon=True).start()


class Sons:
    """O que o HUD usa: ``olhar`` a 1 Hz, ``ocupar`` quando ela fala, ouve ou pensa, ``fechar`` no fim."""

    def __init__(self, tocador=None, config=config_do_hud, call=em_call, agendar=_agendar_qt,
                 lado=_numa_thread, pasta: Path = SONS_DIR) -> None:
        self.regra, self.gatilhos = Regra(), Gatilhos()
        self.tocador = tocador if tocador is not None else Tocador()
        self._config, self._call, self._agendar, self._lado, self.pasta = config, call, agendar, lado, pasta
        self.ocupada = False
        self._vez: dict[str, int] = {}
        self._pedido: dict | None = None  # esperando a resposta da call

    def ocupar(self, sim: bool) -> None:
        self.ocupada = bool(sim)
        if sim:
            self._pedido = None
            self.tocador.sumir()

    def olhar(self, ator, elementos, mono: float, hora: int, jogo: bool) -> None:
        for som in self.gatilhos.olhar(ator, elementos, hora):
            self.pedir(som, mono, hora, jogo)

    def pedir(self, som: str, mono: float, hora: int, jogo: bool, tocou=None) -> None:
        """Toca ``som`` se a regra e a call deixarem; ``tocou(atraso_s)`` é chamado quando começa."""
        cfg = self._config()
        pode = self.regra.pode(som.split(":")[0], mono, hora, ocupada=self.ocupada, jogo=jogo, cfg=cfg)
        if not pode or self._pedido is not None:
            return
        ped = self._pedido = {"som": som, "mono": mono, "volume": cfg.volume * GANHO, "passos": 0,
                              "tocou": tocou}
        self._lado(lambda: ped.update(call=self._call()))
        self._agendar(PASSO_MS, lambda: self._passo(ped))

    def _passo(self, ped: dict) -> None:
        """A call já respondeu? Toca, desiste ou olha de novo daqui a pouco (até ``VALE_S``)."""
        if ped is not self._pedido:
            return
        ped["passos"] += 1
        if "call" not in ped and ped["passos"] * PASSO_MS < VALE_S * 1000:
            self._agendar(PASSO_MS, lambda: self._passo(ped))
            return
        self._pedido = None
        som = ped["som"]
        arquivos, vez = SONS[som], self._vez.get(som, 0)
        arq = self.pasta / arquivos[vez % len(arquivos)]
        if ped.get("call", True) or self.ocupada or not arq.is_file():
            return
        self._vez[som] = vez + 1
        self.regra.tocou(som.split(":")[0], ped["mono"])
        try:
            self.tocador.tocar(arq, ped["volume"])
            if ped["tocou"] is not None:
                ped["tocou"](ped["passos"] * PASSO_MS / 1000)
        except Exception:  # noqa: BLE001 - som é enfeite: nunca derruba o HUD
            log.exception("som de animal falhou")

    def fechar(self) -> None:
        self._pedido = None
        self.tocador.soltar()


def hora_local(wall: float) -> int:
    return time.localtime(wall).tm_hour


__all__ = ["Config", "Gatilhos", "Regra", "SONS", "SONS_DIR", "Sons", "Tocador", "em_call", "hora_local",
           "ler_config"]
