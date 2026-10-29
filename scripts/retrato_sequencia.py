"""Gera ``tests/fixtures/retrato/sequencia.json`` para o ``AnimadorTest`` do app (CA-M10).

Porta de referência do ``Animador`` (``android/retrato/.../logica/Animador.kt``, spec §4.3) a partir
do ``hud/wired/portrait.py``. **Não importa o ``portrait.py``** (ele puxa PySide6/numpy): as
constantes (``BLINK_EVERY``, ``BLINK_LEN`` do ``mascot.py``; ``MOUTH_LEVELS``, ``MOUTH_HOLD`` do
``portrait.py``) são lidas com ``ast`` e as funções puras do subconjunto do MVP são **replicadas**
aqui, linha a linha:

- ``Mascot._advance`` (agenda da piscada) e o ``max(..., now + 0.8)`` do ``set_expression``;
- ``PartsPortrait._eye_target`` sem olhar/reação/repouso (dormindo à noite → último do ``blink``;
  piscando → ``blink[:2]`` meio/fechado/meio por terços; senão ``eyes`` do ``[states]``);
- ``PartsPortrait.mouth_id`` sem ``shapes`` (``[speech] mouths`` pelos ``MOUTH_LEVELS``, troca só
  depois de ``MOUTH_HOLD``);
- respiração da spec §4.3: ``breath_px × sin(2π t / breath_period)`` só acordada (sem arredondar).

O ``rng`` é o ``java.util.Random`` (LCG de 48 bits) replicado, e ``uniform(a, b)`` é
``a + (b - a) * nextDouble()`` como no ``random.Random`` do Python — o Kotlin faz a mesma conta.
Noite = 23h–7h (spec §4.3 e design §3; o HUD usa 22h). Uso: ``python scripts/retrato_sequencia.py``.
"""

from __future__ import annotations

import ast
import json
import math
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "tests" / "fixtures" / "retrato" / "sequencia.json"
SEMENTE = 20261029
HZ = 60
DURACAO = 10.0
T0 = 1000.0
NOITE = (23, 7)

# portrait.toml de exemplo (sem arte; nomes de olho/boca do conjunto do MVP, design §7.1)
TOML = """\
breath_px = 2
breath_period = 4.5

[speech]
mouths = ["C1", "C2", "C3"]

[states.sleeping]
eyes = "B14"
mouth = "C1"
blink = ["B2", "B3", "B15"]

[states.listening]
eyes = "B1"
mouth = "C1"

[states.thinking]
eyes = "B13"
mouth = "C7"

[states.speaking]
eyes = "B1"
mouth = "C1"
blink = ["B2", "B3"]
"""

ESTADOS = {
    "sleeping": {"eyes": "B14", "mouth": "C1", "blink": ["B2", "B3", "B15"]},
    "listening": {"eyes": "B1", "mouth": "C1"},
    "thinking": {"eyes": "B13", "mouth": "C7"},
    "speaking": {"eyes": "B1", "mouth": "C1", "blink": ["B2", "B3"]},
}
FALA = ["C1", "C2", "C3"]
BREATH_PX = 2.0
BREATH_PERIOD = 4.5


def constantes(caminho: Path, nomes: set[str]) -> dict:
    """Atribuições de nível de módulo ``NOME = <literal>`` lidas sem executar o arquivo."""
    achadas = {}
    for no in ast.parse(caminho.read_text(encoding="utf-8")).body:
        if isinstance(no, ast.Assign) and len(no.targets) == 1 and isinstance(no.targets[0], ast.Name):
            nome = no.targets[0].id
            if nome in nomes:
                achadas[nome] = ast.literal_eval(no.value)
    faltam = nomes - achadas.keys()
    if faltam:
        raise SystemExit(f"constantes ausentes em {caminho}: {sorted(faltam)}")
    return achadas


C = constantes(RAIZ / "hud" / "wired" / "mascot.py", {"BLINK_EVERY", "BLINK_LEN"})
C |= constantes(RAIZ / "hud" / "wired" / "portrait.py", {"MOUTH_LEVELS", "MOUTH_HOLD"})
BLINK_EVERY, BLINK_LEN = tuple(C["BLINK_EVERY"]), float(C["BLINK_LEN"])
MOUTH_LEVELS, MOUTH_HOLD = tuple(C["MOUTH_LEVELS"]), float(C["MOUTH_HOLD"])


class JavaRandom:
    """``java.util.Random``: LCG de 48 bits, ``nextDouble`` = (26 bits << 27 + 27 bits) × 2⁻⁵³."""

    MULT, ADD, MASK = 0x5DEECE66D, 0xB, (1 << 48) - 1

    def __init__(self, semente: int):
        self.s = (semente ^ self.MULT) & self.MASK

    def _next(self, bits: int) -> int:
        self.s = (self.s * self.MULT + self.ADD) & self.MASK
        return self.s >> (48 - bits)

    def next_double(self) -> float:
        return ((self._next(26) << 27) + self._next(27)) * (1.0 / (1 << 53))

    def uniform(self, a: float, b: float) -> float:
        return a + (b - a) * self.next_double()


class AnimadorRef:
    """Mesma máquina do ``Animador.kt``."""

    def __init__(self, rng: JavaRandom):
        self.rng = rng
        self.blink_at: float | None = None
        self.estado: str | None = None
        self.boca, self.boca_desde = "C1", -math.inf

    def _uniform(self) -> float:
        return self.rng.uniform(*BLINK_EVERY)

    def quadro(self, estado: str, nivel: float, now: float, hora: int) -> dict:
        noite = hora >= NOITE[0] or hora < NOITE[1]
        dormindo_noite = estado == "sleeping" and noite
        if self.blink_at is None:
            self.blink_at = now + self._uniform()
        if estado != self.estado:
            if self.estado is not None and estado != "sleeping":
                self.blink_at = max(self.blink_at, now + 0.8)
            self.estado = estado
        if not dormindo_noite:
            while now >= self.blink_at + BLINK_LEN:
                self.blink_at += self._uniform()
                if self.blink_at + BLINK_LEN <= now:
                    self.blink_at = now + self._uniform()
        piscando = not dormindo_noite and self.blink_at <= now < self.blink_at + BLINK_LEN
        cfg = ESTADOS.get(estado, {})
        if dormindo_noite:
            olhos = (cfg.get("blink") or ["B15", "B15"])[-1]
        elif piscando:
            meio, fechado = (cfg.get("blink") or ["B2", "B3"])[:2]
            t = (now - self.blink_at) / BLINK_LEN
            olhos = fechado if 1 / 3 <= t < 2 / 3 else meio
        else:
            olhos = cfg.get("eyes", "B1")
        if estado == "speaking":
            lvl = min(1.0, max(0.0, nivel))
            i = 0 if lvl < MOUTH_LEVELS[0] else (1 if lvl < MOUTH_LEVELS[1] else 2)
            quer = FALA[min(i, len(FALA) - 1)]
            if quer != self.boca and now - self.boca_desde >= MOUTH_HOLD:
                self.boca, self.boca_desde = quer, now
            boca = self.boca
        else:
            boca = cfg.get("mouth", "C1")
        acordada = not dormindo_noite
        dy = BREATH_PX * math.sin(2 * math.pi * now / BREATH_PERIOD) if acordada and BREATH_PX > 0 else 0.0
        fps = 60 if estado == "speaking" or piscando else (8 if dormindo_noite else 30)
        return {"olhos": olhos, "boca": boca, "dy": dy, "acordada": acordada, "fps": fps}


def roteiro(i: int) -> tuple[str, float, int]:
    """(estado, nível, hora) do quadro ``i``: dorme (dia), ouve, pensa, fala, parada, dorme (noite)."""
    s = i / HZ
    if s < 2.0:
        return "sleeping", 0.0, 12
    if s < 3.5:
        return "listening", 0.0, 12
    if s < 5.0:
        return "thinking", 0.0, 12
    if s < 9.0:
        nivel = round(abs(math.sin(s * 7.3)) * (0.6 + 0.4 * math.sin(s * 1.9)), 2)
        return "speaking", nivel, 12
    if s < 9.5:
        return "idle", 0.0, 12
    return "sleeping", 0.0, 23


def gerar() -> dict:
    anim = AnimadorRef(JavaRandom(SEMENTE))
    quadros = []
    for i in range(int(DURACAO * HZ)):
        estado, nivel, hora = roteiro(i)
        t = T0 + i / HZ
        q = anim.quadro(estado, nivel, t, hora)
        quadros.append({"t": t, "estado": estado, "nivel": nivel, "hora": hora, **q})
    return {
        "v": 1,
        "semente": SEMENTE,
        "hz": HZ,
        "constantes": {"BLINK_EVERY": list(BLINK_EVERY), "BLINK_LEN": BLINK_LEN,
                       "MOUTH_LEVELS": list(MOUTH_LEVELS), "MOUTH_HOLD": MOUTH_HOLD},
        "toml": TOML,
        "quadros": quadros,
    }


def main() -> None:
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text(json.dumps(gerar(), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{SAIDA.relative_to(RAIZ)}: {int(DURACAO * HZ)} quadros")


if __name__ == "__main__":
    main()
