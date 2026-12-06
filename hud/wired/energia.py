"""Energia do PC no HUD (frente "energia", 2026-12-04): os watts de agora, a média e os kWh desde o boot.

Sem Qt, sem root e sem subprocesso: a cada 2 s (``INTERVALO_S``; o poll do HUD é de 1 s), dois arquivos lidos.

- **CPU**: o contador RAPL de cada pacote (``/sys/class/powercap/intel-rapl:N/energy_uj``, µJ acumulados, que
  voltam a zero em ``max_energy_range_uj``). Joules de verdade, não amostra: a integral da CPU é exata. Em AMD
  Ryzen o mesmo contador aparece como ``package-N``. Ilegível (sem a regra do udev) = sem CPU.
- **GPU**: o hwmon da placa (amdgpu: ``power1_average``, ou ``power1_input`` nas que só têm esse; µW). Sem
  hwmon, NVIDIA pelo NVML (``libnvidia-ml.so.1`` via ctypes, ``nvmlDeviceGetPowerUsage`` em mW), nunca o
  ``nvidia-smi``. Não há contador de energia: a integral é a soma das leituras.
- **Resto** (placa-mãe, memória, SSD, ventoinhas) e a perda da fonte: **estimados** (``resto_w`` e
  ``eficiencia``). O monitor fica de fora. A tomada inteira só um medidor externo mede.
- **Ampères**: não há sensor de corrente. São a potência dividida pela tensão da tomada (``[hud] energia_tensao``,
  127 V por padrão; fator de potência 1): uma conta, como o resto, e por isso também levam o ``~``.

Modos (``[hud] energia``): ``"pc"`` (padrão: ``~`` na frente; CPU+GPU medidos + resto estimado, divididos pela
eficiência da fonte), ``"cpu_gpu"`` (só o medido) ou ``false`` (desligado).

**Desde que ligou**: o boot é o ``btime`` do ``/proc/stat``. Com o HUD aberto, tudo é medido. O tempo com o
HUD fechado (do boot até ele abrir, e entre fechar e reabrir) entra assim: a CPU pelo contador, se nesse
tempo ele não pode ter dado a volta (``PMAX_CPU_W``); senão, e na GPU sempre, pela média medida — e conta como
``estimado_s``. A suspensão não conta (relógio monotônico). O estado mora em
``~/.local/state/magi/energia.json`` (``MAGI_ENERGIA_ESTADO`` muda), gravado de forma atômica a cada
``GRAVAR_S`` e ao fechar o HUD.

``Mostrador`` é o que a tela mostra: nos saltos os números rolam até o valor novo (``ROLA_S``) e a linha,
quando aparece, é escrita letra por letra e termina com o "tcham" (como o ``santuario_letreiro``). Com jogo
aberto ou ``graficos_animados = false``, troca direto.
"""

from __future__ import annotations

import ctypes
import decimal
import json
import logging
import math
import os
import time
import tomllib
from dataclasses import dataclass, replace
from pathlib import Path

log = logging.getLogger(__name__)

POWERCAP = Path("/sys/class/powercap")
HWMON = Path("/sys/class/hwmon")
GPU_HWMON = ("amdgpu", "nouveau", "xe", "i915")
# acima de qualquer CPU de mesa: até range/PMAX segundos o contador não pode ter dado a volta
PMAX_CPU_W = 250.0
RESTO_W = 30.0  # placa-mãe, memória, SSD, ventoinhas, USB (estimativa; [hud] energia_resto_w)
EFICIENCIA = 0.88  # da fonte (80 Plus Gold na faixa de 20–50% de carga; [hud] energia_eficiencia)
TENSAO_V = 127.0  # da tomada, para os ampères ([hud] energia_tensao; false: sem ampères)
GRAVAR_S = 60.0
INTERVALO_S = 2.0  # uma leitura a cada 2 s (o poll do HUD é de 1 s)
ROLA_S = 0.4  # os números rolando até o valor novo
QPS = 10
ENV_ESTADO = "MAGI_ENERGIA_ESTADO"
MODOS = ("pc", "cpu_gpu")


def estado_path() -> Path:
    env = os.environ.get(ENV_ESTADO)
    return Path(env).expanduser() if env else Path.home() / ".local/state/magi/energia.json"


def btime(stat: str = "/proc/stat") -> float | None:
    """O instante do boot (epoch), do ``/proc/stat``."""
    try:
        with open(stat) as f:
            for linha in f:
                if linha.startswith("btime "):
                    return float(linha.split()[1])
    except (OSError, ValueError, IndexError):
        pass
    return None


def _ler_int(p: Path | str) -> int | None:
    try:
        with open(p) as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return None


# ------------------------------------------------------------------ fontes


class Rapl:
    """Os contadores de energia dos pacotes da CPU (µJ)."""

    def __init__(self, raiz: Path | str = POWERCAP):
        self.zonas: list[tuple[Path, int]] = []  # (energy_uj, max_energy_range_uj)
        raiz = Path(raiz)
        try:
            dirs = sorted(raiz.iterdir())
        except OSError:
            dirs = []
        for d in dirs:
            try:
                nome = (d / "name").read_text().strip()
            except OSError:
                continue
            if not nome.startswith("package"):
                continue
            faixa = _ler_int(d / "max_energy_range_uj")
            if faixa and _ler_int(d / "energy_uj") is not None:  # legível sem root
                self.zonas.append((d / "energy_uj", faixa))

    @property
    def ok(self) -> bool:
        return bool(self.zonas)

    @property
    def faixa_j(self) -> float:
        return min((f for _, f in self.zonas), default=0) / 1e6

    def ler(self) -> tuple[int, ...] | None:
        vals = tuple(_ler_int(p) for p, _ in self.zonas)
        return None if not vals or None in vals else vals  # type: ignore[return-value]

    def delta_j(self, antes: tuple[int, ...], agora: tuple[int, ...]) -> float:
        """Joules entre duas leituras (uma volta do contador, no máximo)."""
        tot = 0
        for a, b, (_, faixa) in zip(antes, agora, self.zonas, strict=False):
            tot += b - a if b >= a else b + faixa - a
        return tot / 1e6


class GpuHwmon:
    """A potência das placas de vídeo pelo hwmon do driver (W)."""

    def __init__(self, raiz: Path | str = HWMON):
        self.arquivos: list[Path] = []
        raiz = Path(raiz)
        try:
            dirs = sorted(raiz.iterdir())
        except OSError:
            dirs = []
        for d in dirs:
            try:
                nome = (d / "name").read_text().strip()
            except OSError:
                continue
            if nome not in GPU_HWMON:
                continue
            for f in ("power1_average", "power1_input"):
                if _ler_int(d / f) is not None:
                    self.arquivos.append(d / f)
                    break

    @property
    def ok(self) -> bool:
        return bool(self.arquivos)

    def watts(self) -> float | None:
        vals = [_ler_int(p) for p in self.arquivos]
        vals = [v for v in vals if v is not None]
        return sum(vals) / 1e6 if vals else None


class Nvml:
    """NVIDIA pelo NVML (ctypes, sem subprocesso). Sem a biblioteca, ``ok`` é False."""

    def __init__(self, lib=None):
        self.lib, self.handles = None, []
        try:
            lib = lib or ctypes.CDLL("libnvidia-ml.so.1")
            if lib.nvmlInit_v2() != 0:
                return
            n = ctypes.c_uint(0)
            if lib.nvmlDeviceGetCount_v2(ctypes.byref(n)) != 0:
                return
            for i in range(n.value):
                h = ctypes.c_void_p()
                if lib.nvmlDeviceGetHandleByIndex_v2(i, ctypes.byref(h)) == 0:
                    self.handles.append(h)
            self.lib = lib
        except (OSError, AttributeError):
            self.lib = None

    @property
    def ok(self) -> bool:
        return self.lib is not None and bool(self.handles)

    def watts(self) -> float | None:
        if not self.ok:
            return None
        tot, achou = 0, False
        for h in self.handles:
            mw = ctypes.c_uint(0)
            if self.lib.nvmlDeviceGetPowerUsage(h, ctypes.byref(mw)) == 0:
                tot, achou = tot + mw.value, True
        return tot / 1000 if achou else None


PADRAO = object()  # "a fonte que houver no PC"


def gpu_padrao():
    """O hwmon, se houver; senão o NVML; senão None."""
    g = GpuHwmon()
    if g.ok:
        return g
    n = Nvml()
    return n if n.ok else None


# ------------------------------------------------------------------ config


@dataclass(frozen=True)
class Config:
    modo: str | None = "pc"  # "pc" | "cpu_gpu" | None (desligado)
    resto_w: float = RESTO_W
    eficiencia: float = EFICIENCIA
    tarifa: float | None = None  # R$/kWh; None = sem custo na tela
    tensao: float | None = TENSAO_V  # V da tomada (os ampères); None = sem ampères na tela


def ler_config(caminho: Path | None = None) -> Config:
    """``[hud] energia``, ``energia_resto_w``, ``energia_eficiencia``, ``energia_tarifa`` e ``energia_tensao`` do
    config.toml."""
    from .tela_santuario import config_path

    try:
        bruto = tomllib.loads((caminho or config_path()).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return Config()
    hud = bruto.get("hud")
    if not isinstance(hud, dict):
        return Config()
    modo = hud.get("energia", "pc")
    modo = None if modo is False else (modo if modo in MODOS else "pc")

    def num(chave, padrao, lo, hi):
        v = hud.get(chave, padrao)
        ok = isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi
        return float(v) if ok else padrao

    tarifa = num("energia_tarifa", 0.0, 0.0, 100.0)
    # 90 a 260 V (as tomadas do mundo, com folga); false (ou 0) tira os ampères; fora da faixa, os 127 V
    tensao = None if hud.get("energia_tensao") in (False, 0) else num("energia_tensao", TENSAO_V, 90.0, 260.0)
    return Config(modo, num("energia_resto_w", RESTO_W, 0.0, 500.0),
                  num("energia_eficiencia", EFICIENCIA, 0.5, 1.0),
                  tarifa or None, tensao)


# ------------------------------------------------------------------ a conta


@dataclass(frozen=True)
class Leitura:
    agora_w: float | None  # o número de agora no modo (PC estimado ou CPU+GPU)
    media_w: float | None  # desde que ligou
    kwh: float  # desde que ligou
    custo: float | None  # R$ desde que ligou (só com tarifa)
    cpu_w: float | None
    gpu_w: float | None
    estimado: bool  # modo "pc": leva o "~"
    boot: float  # epoch do boot
    estimado_s: float = 0.0  # quanto do tempo desde o boot entrou pela média (HUD fechado)
    medido_s: float = 0.0
    tensao: float | None = None  # V da tomada: os ampères são agora_w / tensao (None = sem ampères)

    @property
    def amperes(self) -> float | None:
        """A corrente que a potência de agora puxa da tomada (estimada: não há sensor de corrente)."""
        if self.agora_w is None or not self.tensao:
            return None
        return self.agora_w / self.tensao


class Energia:
    """Integra CPU e GPU desde o boot e guarda a conta no disco (sobrevive ao HUD reiniciar)."""

    CAMPOS = ("cpu_j", "gpu_j", "cpu_mj", "cpu_s", "gpu_mj", "gpu_s", "pend_cpu", "pend_gpu", "medido_s",
              "estimado_s")
    MIN_MEDIA_S = 30.0  # segundos medidos antes de a média tapar o tempo sem HUD

    def __init__(self, caminho: Path | None = None, rapl: Rapl | None = None, gpu=PADRAO,
                 config: Config | None = None, boot: float | None = None):
        """``gpu``: um objeto com ``watts()``, None (sem GPU) ou, por padrão, a que houver no PC."""
        self.caminho = caminho or estado_path()
        self.rapl = rapl if rapl is not None else Rapl()
        self.gpu = gpu_padrao() if gpu is PADRAO else gpu
        self.cfg = config or Config()
        self.boot = boot if boot is not None else btime()
        self._zerar()
        self.cpu_w: float | None = None
        self.gpu_w: float | None = None
        self._prev: tuple[float, float, tuple[int, ...] | None] | None = None  # (mono, wall, contadores)
        self._gravado = float("-inf")
        self._carregado = False

    def _zerar(self) -> None:
        # totais desde o boot (j); só o medido com o HUD aberto (mj, s: a média que tapa os buracos);
        # buracos que esperam a média (pend, em s); e os segundos medidos e estimados
        for k in self.CAMPOS:
            setattr(self, k, 0.0)

    @property
    def ok(self) -> bool:
        return self.boot is not None and (self.rapl.ok or self.gpu is not None)

    # -------------------------------------------------- estado no disco

    def _carregar(self, wall: float, cont: tuple[int, ...] | None) -> None:
        """Na primeira leitura do processo: retoma a conta deste boot (ou começa) e tapa o tempo sem HUD."""
        self._carregado = True
        try:
            d = json.loads(self.caminho.read_text(encoding="utf-8"))
            if not isinstance(d, dict) or abs(float(d.get("boot", -1)) - self.boot) > 2:
                d = None  # outro boot: começa do zero
        except (OSError, ValueError, TypeError):
            d = None
        # o contador nasce no boot
        desde, antes = self.boot, (tuple(0 for _ in cont) if cont is not None else None)
        if d is not None:
            try:
                for k in self.CAMPOS:
                    setattr(self, k, max(0.0, float(d.get(k, 0.0))))
                desde = min(wall, float(d["t"]))
                antes = tuple(int(x) for x in d["rapl"]) if d.get("rapl") is not None else None
            except (KeyError, TypeError, ValueError):
                self._zerar()
                d, desde = None, self.boot
        self._tapar(max(0.0, wall - desde), antes, cont, novo_boot=d is None)

    def _tapar(self, gap: float, antes, cont, novo_boot: bool) -> None:
        """O tempo sem medida: a CPU pelo contador (se não pode ter dado a volta), o resto pela média."""
        if gap <= 0:
            return
        cpu_ok = False
        if (antes is not None and cont is not None and len(antes) == len(cont)
                and gap * PMAX_CPU_W < self.rapl.faixa_j):
            j = self.rapl.delta_j(antes, cont)
            # no boot o contador pode não ter zerado (reinício a quente): só vale se for plausível
            if j <= gap * PMAX_CPU_W and (not novo_boot or j >= gap * 1.0):
                self.cpu_j += j
                cpu_ok = True
        if not cpu_ok and self.rapl.ok:
            self.pend_cpu += gap
        if self.gpu is not None:
            self.pend_gpu += gap
        self.estimado_s += gap
        self._resolver()

    def _resolver(self) -> None:
        if self.pend_cpu and self.cpu_s >= self.MIN_MEDIA_S:
            self.cpu_j += self.cpu_mj / self.cpu_s * self.pend_cpu
            self.pend_cpu = 0.0
        if self.pend_gpu and self.gpu_s >= self.MIN_MEDIA_S:
            self.gpu_j += self.gpu_mj / self.gpu_s * self.pend_gpu
            self.pend_gpu = 0.0

    def gravar(self, wall: float | None = None) -> None:
        """Grava a conta (atômico). Erro de disco não derruba o HUD."""
        if self._prev is None or self.boot is None:
            return
        wall = time.time() if wall is None else wall
        d = {"versao": 1, "boot": self.boot, "t": self._prev[1],
             "rapl": list(self._prev[2]) if self._prev[2] is not None else None,
             **{k: getattr(self, k) for k in self.CAMPOS}}
        try:
            self.caminho.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.caminho.with_name(f"{self.caminho.name}.{os.getpid()}.tmp")
            tmp.write_text(json.dumps(d), encoding="utf-8")
            os.replace(tmp, self.caminho)
            self._gravado = wall
        except OSError as e:
            log.debug("energia: não gravou (%s)", e)

    # -------------------------------------------------- leitura

    def poll(self, mono: float | None = None, wall: float | None = None) -> None:
        if not self.ok:
            return
        mono = time.monotonic() if mono is None else mono
        wall = time.time() if wall is None else wall
        if self._prev is not None and mono - self._prev[0] < INTERVALO_S * 0.9:
            return
        cont = self.rapl.ler() if self.rapl.ok else None
        g = self.gpu.watts() if self.gpu is not None else None
        if not self._carregado:
            self._carregar(wall, cont)
        elif self._prev is not None:
            dt = mono - self._prev[0]
            if 0 < dt <= 30:
                if cont is not None and self._prev[2] is not None:
                    j = self.rapl.delta_j(self._prev[2], cont)
                    self.cpu_w = j / dt
                    self.cpu_j, self.cpu_mj, self.cpu_s = self.cpu_j + j, self.cpu_mj + j, self.cpu_s + dt
                if g is not None:
                    gj = (g if self.gpu_w is None else (g + self.gpu_w) / 2) * dt
                    self.gpu_j, self.gpu_mj, self.gpu_s = self.gpu_j + gj, self.gpu_mj + gj, self.gpu_s + dt
                self.medido_s += dt
                self._resolver()
            elif dt > 30:  # o HUD travou: o buraco entra como o do HUD fechado
                self._tapar(dt, self._prev[2], cont, novo_boot=False)
        if g is not None:
            self.gpu_w = g
        self._prev = (mono, wall, cont)
        if wall - self._gravado >= GRAVAR_S:
            self.gravar(wall)

    def leitura(self) -> Leitura | None:
        if not self.ok or self._prev is None or self.cfg.modo is None:
            return None
        pc = self.cfg.modo == "pc"
        partes = [w for w in (self.cpu_w, self.gpu_w) if w is not None]
        agora = sum(partes) if partes else None
        tempo = self.medido_s + self.estimado_s
        # o buraco que ainda espera a média entra, por ora, com a leitura de agora
        cpu_p = self.cpu_mj / self.cpu_s if self.cpu_s else (self.cpu_w or 0.0)
        gpu_p = self.gpu_mj / self.gpu_s if self.gpu_s else (self.gpu_w or 0.0)
        j = self.cpu_j + self.gpu_j + cpu_p * self.pend_cpu + gpu_p * self.pend_gpu
        if pc:
            agora = None if agora is None else (agora + self.cfg.resto_w) / self.cfg.eficiencia
            j = (j + self.cfg.resto_w * tempo) / self.cfg.eficiencia
        kwh = j / 3.6e6
        media = j / tempo if tempo >= 1 else agora
        custo = kwh * self.cfg.tarifa if self.cfg.tarifa else None
        return Leitura(agora, media, kwh, custo, self.cpu_w, self.gpu_w, pc, self.boot, self.estimado_s,
                       self.medido_s, self.cfg.tensao)


# ------------------------------------------------------------------ textos


def numero(v: float, casas: int) -> str:
    """``v`` com ``casas`` decimais, arredondado como na escola (0,25 vira 0,3; o ``format`` arredonda para o par)
    e com a vírgula do pt-BR."""
    q = decimal.Decimal(1).scaleb(-casas)
    s = str(decimal.Decimal(repr(float(v))).quantize(q, rounding=decimal.ROUND_HALF_UP))
    return s.replace(".", ",")


def watts(w: float | None, estimado: bool) -> str:
    if w is None:
        return "– –"
    return f"{'~' if estimado else ''}{numero(w, 0)} W"


def amperes(a: float | None, estimado: bool) -> str:
    """"1,3 A", "12,6 A", "103 A". ``estimado``: o "~" (no modo "pc" ele já vem na frente dos watts e vale para os
    dois; no "cpu_gpu" os watts são medidos, mas os ampères continuam uma conta)."""
    if a is None:
        return ""
    v = numero(a, 1) if a < 99.95 else numero(a, 0)
    return f"{'~' if estimado else ''}{v} A"


def kwh(v: float) -> str:
    """"0,42 KWH", "12,3 KWH", "123 KWH"."""
    if v < 9.995:
        return f"{numero(v, 2)} KWH"
    return f"{numero(v, 1)} KWH" if v < 99.95 else f"{numero(v, 0)} KWH"


def reais(v: float | None) -> str:
    return "" if v is None else "R$ " + numero(v, 2)


def textos(lt: Leitura | None) -> dict[str, str]:
    """Os pedaços da linha: agora (com os ampères), média, kwh, custo e desde."""
    if lt is None:
        na = "– –"
        return {"watts": na, "amperes": "", "agora": na, "media": f"MÉD {na}", "kwh": na, "custo": "",
                "desde": ""}
    w, a = watts(lt.agora_w, lt.estimado), amperes(lt.amperes, not lt.estimado)
    return {"watts": w, "amperes": a, "agora": f"{w} · {a}" if a else w,
            "media": "MÉD " + watts(lt.media_w, False), "kwh": kwh(lt.kwh), "custo": reais(lt.custo),
            "desde": "DESDE " + time.strftime("%H:%M", time.localtime(lt.boot))}


#: o pedaço da direita da linha (não cabem os três): (fase, segundos); o custo só com tarifa
FIM = (("kwh", 8.0), ("desde", 4.0))
FIM_CUSTO = ("custo", 4.0)


def fase_fim(mono: float, custo: bool) -> tuple[str, float]:
    """(a fase do pedaço da direita agora, quando ela troca). Sem leitura, fica no kWh (o "– –")."""
    fases = FIM + ((FIM_CUSTO,) if custo else ())
    ciclo = sum(d for _, d in fases)
    n, r = divmod(mono, ciclo)
    fim = n * ciclo
    for nome, d in fases:
        fim += d
        if r < d:
            return nome, fim
        r -= d
    return fases[0][0], fim  # (arredondamento do float no fim do ciclo)


# ------------------------------------------------------------------ o que a tela mostra


def _suave(f: float) -> float:
    return f * f * (3 - 2 * f)


@dataclass
class Mostrador:
    """Os números rolam do valor velho ao novo em ``ROLA_S`` (nos saltos, ``_salto``); a primeira leitura (o
    elemento aparecendo) é escrita letra por letra em ``ESCREVE_S`` e termina com o tcham. ``quieto``: direto
    ao fim."""

    ESCREVE_S = 0.6
    TCHAM_S = 0.3
    alvo: Leitura | None = None
    de: Leitura | None = None
    visto: bool = False
    _t0: float = float("-inf")  # começo da rolagem
    _ap: float = float("-inf")  # começo da aparição
    _mono: float = float("-inf")
    _prox: float = float("-inf")

    def _vivo(self) -> bool:
        return (self._mono - self._t0 < ROLA_S) or (self._mono - self._ap < self.ESCREVE_S + self.TCHAM_S)

    def tick(self, lt: Leitura | None, mono: float, quieto: bool) -> tuple[bool, float]:
        """(repintar?, próximo prazo)."""
        era = self._vivo()
        self._mono = mono
        if lt != self.alvo or not self.visto:
            primeira = self.visto and self.alvo is None and lt is not None
            self.de = self.agora() if self.visto else lt
            self.alvo = lt
            if quieto or not self.visto or lt is None:
                self._t0 = self._ap = float("-inf")
            elif primeira:
                self._ap = mono
            elif self.de is not None and _salto(self.de, lt):
                self._t0 = mono
            mudou = self.visto
            self.visto = True
            self._prox = mono + 1 / QPS
            return mudou, self._prox if self._vivo() else float("inf")
        if quieto:
            self._t0 = self._ap = float("-inf")
        vivo = self._vivo()
        if not era and not vivo:
            return False, float("inf")
        if vivo and mono < self._prox:
            return False, self._prox
        self._prox = mono + 1 / QPS
        return True, self._prox if vivo else float("inf")

    def agora(self) -> Leitura | None:
        """A leitura do quadro de agora (os números no meio do caminho durante a rolagem)."""
        a, b = self.de, self.alvo
        f = (self._mono - self._t0) / ROLA_S
        if a is None or b is None or f >= 1 or f < 0:
            return b
        k = _suave(f)

        def mix(x, y):
            return y if x is None or y is None else x + (y - x) * k

        return replace(b, agora_w=mix(a.agora_w, b.agora_w), media_w=mix(a.media_w, b.media_w),
                       kwh=mix(a.kwh, b.kwh), custo=mix(a.custo, b.custo))

    def mostra(self) -> tuple[Leitura | None, float, bool]:
        """(leitura, fração das letras escritas, tcham?)."""
        dt = self._mono - self._ap
        if dt < 0 or dt >= self.ESCREVE_S + self.TCHAM_S:
            return self.agora(), 1.0, False
        if dt < self.ESCREVE_S:
            return self.agora(), _suave(dt / self.ESCREVE_S), False
        return self.agora(), 1.0, True


# a rolagem só nos saltos de 3% (e 3 W) para cima; o vaivém miúdo troca direto (custo: ~0,1% de núcleo)
SALTO = 0.03


def _salto(a: Leitura, b: Leitura) -> bool:
    """Vale rolar de ``a`` para ``b``? Um salto nos watts de agora, ou a média, os kWh ou o custo mudaram no
    texto."""
    ta, tb = textos(a), textos(b)
    if (ta["media"], ta["kwh"], ta["custo"]) != (tb["media"], tb["kwh"], tb["custo"]):
        return True
    if a.agora_w is None or b.agora_w is None:
        return False
    d = abs(b.agora_w - a.agora_w)
    return ta["agora"] != tb["agora"] and d >= 3.0 and d >= SALTO * abs(a.agora_w)


def escrever(s: str, f: float, tcham: bool) -> str:
    """``s`` com ``f`` das letras (a aparição) ou com o ◆ do tcham no fim."""
    if tcham:
        return s + " ◆"
    return s[:math.ceil(f * len(s))] if f < 1 else s
