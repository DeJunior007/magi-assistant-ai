"""As receitas de luz por hora do santuário na GPU e a mistura entre elas (SDD ``specs/santuario-luz``,
T3). Sem Qt.

- ``RECEITAS``: ``dia``, ``tarde``, ``noite`` e ``chuva``, as quatro aprovadas pelo Pedro em
  2026-12-03 (a ``noite`` é a variante com mais contraste, prévia 11). ``amb`` 1 = a arte de hoje;
  ``deslav``: quanto da luz pintada sai antes.
- ``alvo(hora)``: os pesos e as lanternas da ``santuario_luz.Hora`` (quem manda na hora continua
  sendo o ``hora_em``).
- ``misturar(alvo)``: a receita pronta, com todo número misturado. Nada é trocado de uma vez.
- ``Transicao``: anda do que está na tela até o alvo em ``TRANSICAO_S`` (o degrau de minutos e o
  salto de hora).

Provisório (perguntas ainda abertas em DECISOES.md): **S4**, o céu de dia e de tarde é o de hoje
recolorido pelo shader (``ceu="noite"`` deixa a receita da noite o dia todo, até a arte nova);
**S5**, nada aqui decide que chove: quem quiser chuva passa ``chuva`` de 0 a 1.
"""

from __future__ import annotations

from dataclasses import dataclass

TRANSICAO_S = 2.0
CEUS = ("shader", "noite")  # S4
NOMES = ("dia", "tarde", "noite")  # a ordem de ``santuario_luz.CEUS``
NIVEL_CHEIO = 5  # o nível da madrugada já é a lanterna acesa inteira: a imagem aprovada é uma noite só
N_LANTERNAS = 6
Receita = dict[str, float | tuple[float, ...]]

_SOL = dict(raio_sol=40.0, sol_k=1.0, sol_em=(786.0, 67.0))
_LUA = dict(raio_sol=40.0, sol_k=0.0, sol_em=(815.0, 73.0))  # o centro da lua da arte, px do recorte

#: ``amb``, ``ela``, ``piso``: a luz do quarto no cenário, nela e no piso; ``sol``, ``lamp``, ``ncor``: as
#: cores da luz de
#: fora, das lanternas e da névoa; ``forca``: das lanternas; ``min_ela``: o piso de luz dela (nunca some no
#: escuro)
RECEITAS: dict[str, Receita] = {
    "dia": dict(
        mistura=1.0,
        topo=(0.30, 0.55, 0.90),
        horizonte=(0.80, 0.90, 0.96),
        predio=(0.47, 0.60, 0.76),
        disco=(1.0, 0.99, 0.93),
        janela=(0.80, 0.92, 1.0),
        amb=(1.32, 1.72, 1.12),
        ela=(1.06, 1.06, 1.0),
        piso=(1.30, 1.50, 1.05),
        sol=(1.0, 0.94, 0.76),
        lamp=(1.0, 0.66, 0.36),
        forca=0.0,
        deslav=0.62,
        nevoa=0.16,
        ncor=(0.80, 0.88, 0.96),
        raios=0.30,
        frestas=0.62,
        contorno=0.50,
        molhado=0.0,
        chuva=0.0,
        tom=(1.02, 1.0, 0.97),
        brilho=0.55,
        limiar=0.95,
        min_ela=1.0,
        vidro=0.86,
        poeira=0.35,
        ceu_k=1.0,
        **_SOL,
    ),
    "tarde": dict(
        mistura=1.0,
        topo=(0.36, 0.28, 0.58),
        horizonte=(1.0, 0.62, 0.42),
        predio=(0.46, 0.28, 0.46),
        disco=(1.0, 0.86, 0.58),
        janela=(1.0, 0.82, 0.48),
        amb=(1.12, 0.96, 0.78),
        ela=(1.04, 0.90, 0.80),
        piso=(1.12, 0.98, 0.76),
        sol=(1.0, 0.56, 0.30),
        lamp=(1.0, 0.60, 0.28),
        forca=0.50,
        deslav=0.35,
        nevoa=0.26,
        ncor=(0.96, 0.58, 0.46),
        raios=0.62,
        frestas=0.80,
        contorno=0.95,
        molhado=0.0,
        chuva=0.0,
        tom=(1.04, 0.99, 0.94),
        brilho=0.75,
        limiar=0.80,
        min_ela=0.95,
        vidro=1.0,
        poeira=0.9,
        ceu_k=1.0,
        **_SOL,
    ),
    "noite": dict(
        mistura=0.0,
        topo=(0.12, 0.10, 0.30),  # só contam no meio da mistura com a tarde: a noite é a arte
        horizonte=(0.40, 0.33, 0.66),
        predio=(0.16, 0.13, 0.34),
        disco=(0.92, 0.86, 0.96),
        janela=(0.80, 0.50, 0.80),
        amb=(0.36, 0.36, 0.60),
        ela=(0.74, 0.74, 0.90),
        piso=(0.98, 0.90, 0.86),
        sol=(0.56, 0.60, 1.0),
        lamp=(1.0, 0.62, 0.26),
        forca=2.1,
        deslav=0.0,
        nevoa=0.18,
        ncor=(0.38, 0.33, 0.70),
        raios=0.62,
        frestas=0.34,
        contorno=1.0,
        molhado=0.0,
        chuva=0.0,
        tom=(1.0, 0.99, 1.03),
        brilho=1.0,
        limiar=0.78,
        min_ela=0.88,
        vidro=1.08,
        poeira=0.8,
        ceu_k=0.70,
        **_LUA,
    ),
    "chuva": dict(
        mistura=0.85,
        topo=(0.17, 0.19, 0.33),
        horizonte=(0.40, 0.42, 0.58),
        predio=(0.22, 0.24, 0.38),
        disco=(0.46, 0.48, 0.62),
        janela=(0.98, 0.74, 0.52),
        amb=(0.70, 0.84, 0.92),
        ela=(0.76, 0.82, 0.92),
        piso=(0.84, 0.90, 0.86),
        sol=(0.36, 0.44, 0.66),
        lamp=(1.0, 0.66, 0.36),
        forca=1.05,
        deslav=0.15,
        nevoa=0.48,
        ncor=(0.40, 0.43, 0.60),
        raios=0.0,
        frestas=0.0,
        contorno=0.60,
        molhado=1.0,
        chuva=1.0,
        tom=(0.97, 1.0, 1.04),
        brilho=0.85,
        limiar=0.78,
        min_ela=0.86,
        vidro=1.08,
        poeira=0.0,
        ceu_k=1.0,
        **_LUA,
    ),
}


@dataclass(frozen=True)
class Alvo:
    """Os pesos (dia, tarde, noite; somam 1), a chuva (0 a 1) e cada lanterna à noite (0 a 1)."""

    pesos: tuple[float, float, float] = (0.0, 0.0, 1.0)
    chuva: float = 0.0
    lanternas: tuple[float, ...] = (1.0,) * N_LANTERNAS


def alvo(hora, chuva: float = 0.0, ceu: str = "shader") -> Alvo:
    """O alvo de uma ``santuario_luz.Hora`` (só lê ``ceu`` e ``lampadas``)."""
    chuva = min(1.0, max(0.0, chuva))
    if ceu == "noite":
        return Alvo(chuva=chuva)
    de, para, t = hora.ceu
    pesos = [0.0, 0.0, 0.0]
    pesos[de] += 1 - t / 16
    pesos[para] += t / 16
    lanternas = tuple(min(1.0, n / NIVEL_CHEIO) for n in hora.lampadas)
    return Alvo((pesos[0], pesos[1], pesos[2]), chuva, lanternas)


def _media(partes: list[tuple[float, float | tuple[float, ...]]]) -> float | tuple[float, ...]:
    if isinstance(partes[0][1], tuple):
        return tuple(sum(p * v[i] for p, v in partes) for i in range(len(partes[0][1])))
    return sum(p * v for p, v in partes)


def misturar(a: Alvo) -> Receita:
    """A receita do alvo, mais ``lanternas``: a força de cada uma. De dia e de tarde elas são as da
    receita; as da noite acendem e apagam uma a uma, com a ``Hora``."""
    partes = [(p * (1 - a.chuva), n) for p, n in zip(a.pesos, NOMES, strict=True)] + [(a.chuva, "chuva")]
    partes = [(p, n) for p, n in partes if p > 0]
    out = {k: _media([(p, RECEITAS[n][k]) for p, n in partes]) for k in RECEITAS["noite"]}
    out["lanternas"] = tuple(
        sum(p * RECEITAS[n]["forca"] * (aceso if n == "noite" else 1.0) for p, n in partes)
        for aceso in a.lanternas
    )
    return out


def _entre(a: Alvo, b: Alvo, t: float) -> Alvo:
    def m(x, y):
        return tuple(u + (v - u) * t for u, v in zip(x, y, strict=True))

    return Alvo(m(a.pesos, b.pesos), a.chuva + (b.chuva - a.chuva) * t, m(a.lanternas, b.lanternas))


class Transicao:
    """Do alvo que está na tela para o novo em ``TRANSICAO_S``, suave nas pontas. Um alvo novo no meio
    parte de onde está; o primeiro entra pronto (a entrada da GPU já é animada por quem chama)."""

    def __init__(self) -> None:
        self._de = self._para = None
        self._t0 = 0.0
        self._receita: tuple[Alvo, Receita] | None = None

    def agora(self, mono: float) -> Alvo:
        if self._para is None:
            return Alvo()
        t = min(1.0, max(0.0, (mono - self._t0) / TRANSICAO_S))
        return self._para if t >= 1 else _entre(self._de, self._para, t * t * (3 - 2 * t))

    def para(self, a: Alvo, mono: float) -> None:
        if a == self._para:
            return
        self._de = a if self._para is None else self.agora(mono)
        self._para, self._t0 = a, mono

    def receita(self, mono: float) -> Receita:
        a = self.agora(mono)
        if self._receita is None or self._receita[0] != a:
            self._receita = (a, misturar(a))
        return self._receita[1]
