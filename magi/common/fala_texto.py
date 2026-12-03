"""O ritmo da fala por texto: quando cada letra aparece e quando cada sílaba "soa" (puro, sem Qt nem áudio).

O texto manda. ``pulsos(texto)`` é a lista que a boca, o balão e o som do sintetizador seguem, na ordem:

    Pulso(t, letra, silaba, tom, forte)

- ``t``: segundos desde o começo do texto;
- ``letra``: o índice em ``texto`` da primeira letra da sílaba (ou da pontuação, na pausa);
- ``silaba``: a sílaba, como está escrita; ``""`` na pausa;
- ``tom``: ``NORMAL``, ``PERGUNTA`` ou ``EXCLAMACAO`` (da frase inteira, pelo sinal do fim) ou ``PAUSA``;
- ``forte``: é a sílaba forte (a tônica) da palavra. As átonas ("de", "que", "com") não têm.

Cada sílaba dura ``SILABA_S`` e as letras dela se dividem nesse tempo; um algarismo conta como uma sílaba. A
pausa vale só para a pontuação no fim da palavra ("3.5" e "12:30" não param). A próxima sílaba depois de uma
pausa já vem com o ``t`` atrasado: quem toca o som não precisa somar nada. Mesma entrada, mesma lista.

Serve ao HUD (``hud/fala_texto.py`` só aponta para cá) e ao núcleo: só biblioteca padrão, nada de HUD ou Qt.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from functools import lru_cache
from typing import NamedTuple

NORMAL, PERGUNTA, EXCLAMACAO, PAUSA = "normal", "pergunta", "exclamação", "pausa"
SILABA_S = .11
FECHA_EM = .65  # da sílaba: daí em diante a boca quase fecha
PAUSAS = {",": .16, ";": .20, ":": .20, "–": .16, "—": .16, ".": .30, "!": .30, "?": .30, "…": .36}

_PALAVRA = re.compile(r"\S+")
_PEDACO = re.compile(r"[^\W\d_]+|\d", re.UNICODE)
_FECHA = "\"')]}»”’*_"
_VOGAIS = frozenset("aeiouyáàâãäéèêëíìîïóòôõöúùûü")
_FRACAS = frozenset("iuyü")
_ATAQUES = frozenset(a + b for a in "bcdfgkptv" for b in "lr") | {"lh", "nh", "ch", "sh", "th", "ph"}
_ABERTURA = {v: n for n, vs in ((1.0, "aáàâãä"), (.75, "eéèêëoóòôõö"), (.45, "iíìîïuúùûüy")) for v in vs}
# sem acento escrito, a forte é a última só quando a palavra acaba assim ("jardim", "depois", "energia")
_OXITONA = re.compile(r"([iu]|[iu]m|[iu]ns|[^aeiouyms]|[iu]s|(i|(?<![qg])u)[aeo]s?)$")
_ATONAS = frozenset("""a o as os e ou de do da dos das em no na nos nas um uns me te se lhe lhes vos que com
por pelo pela pelos pelas ao aos mas si""".split())


class Pulso(NamedTuple):
    t: float
    letra: int
    silaba: str
    tom: str
    forte: bool = False


def silabas(palavra: str) -> tuple[str, ...]:
    """As sílabas de ``palavra`` (só letras); juntas, dão a palavra de volta. É separação para o ouvido:
    ditongo crescente fica junto ("his-tó-ria"), hiato com acento separa ("sa-í-da")."""
    p = palavra.lower()
    if len(p) != len(palavra) or not p:
        return (palavra,) if palavra else ()
    nucleos: list[list[int]] = []  # [começo, fim) de cada grupo de vogais que soa junto
    i = 0
    while i < len(p):
        if p[i] not in _VOGAIS:
            i += 1
            continue
        if p[i] in "uü" and i and p[i - 1] in "qg" and p[i + 1:i + 2] and p[i + 1] in _VOGAIS:
            i += 1  # que, gui, água: o u vai com a consoante
            continue
        fim = i + 1
        while fim < len(p) and p[fim] in _VOGAIS and _juntas(p[fim - 1], p[fim]):
            fim += 1
        nucleos.append([i, fim])
        i = fim
    if len(nucleos) < 2:
        return (palavra,)
    cortes = []
    for (_, a), (b, _) in zip(nucleos, nucleos[1:], strict=False):
        meio = p[a:b]  # as consoantes entre os dois (com o u de "qu", se houver)
        n = len(meio)
        if n <= 1 or meio in ("qu", "gu", "qü", "gü") or meio in _ATAQUES:
            cortes.append(a)
        elif meio[-2:] in _ATAQUES or meio[-2:] in ("qu", "gu", "qü", "gü"):
            cortes.append(b - 2)
        else:
            cortes.append(b - 1)
    return tuple(palavra[a:b] for a, b in zip([0, *cortes], [*cortes, len(palavra)], strict=True))


def forte(silabas_: tuple[str, ...]) -> int | None:
    """O índice da sílaba forte da palavra já separada (``None`` = palavrinha átona)."""
    ss = [s.lower() for s in silabas_]
    if not ss or "".join(ss) in _ATONAS:
        return None
    for marcas in ("áéíóúâêôàèìòù", "ãõ"):  # "órgão": o acento vale mais que o til
        for i in range(len(ss) - 1, -1, -1):
            if any(c in marcas for c in ss[i]):
                return i
    if len(ss) == 1 or _OXITONA.search(ss[-1]):
        return len(ss) - 1
    return len(ss) - 2


def _juntas(a: str, b: str) -> bool:
    """As vogais vizinhas soam numa sílaba só."""
    if b in "íìúù":
        return False  # sa-í-da
    if a in _FRACAS or b in _FRACAS:
        return True  # pai, rio, história
    return (a, b) in (("ã", "o"), ("ã", "e"), ("õ", "e"))  # mão, mãe, põe; po-e-ta separa


def _tom(fim: str) -> str:
    return PERGUNTA if "?" in fim else EXCLAMACAO if "!" in fim else NORMAL


@lru_cache(maxsize=64)
def _montar(texto: str) -> tuple[tuple[Pulso, ...], tuple[float, ...], float]:
    """(pulsos, o instante de cada caractere, a duração)."""
    palavras = []  # (começo, fim, a pontuação do fim, onde ela começa)
    for m in _PALAVRA.finditer(texto):
        cru = m.group().rstrip(_FECHA)
        nu = cru.rstrip("".join(PAUSAS))
        palavras.append((m.start(), m.end(), cru[len(nu):], m.start() + len(nu)))
    tons = [NORMAL] * len(palavras)
    tom = NORMAL
    for i in range(len(palavras) - 1, -1, -1):
        fim = palavras[i][2]
        if any(c in ".!?…" for c in fim):
            tom = _tom(fim)
        tons[i] = tom
    pulsos: list[Pulso] = []
    quando = [0.0] * len(texto)
    t = fim_da_fala = 0.0
    antes = 0  # o primeiro caractere ainda sem instante
    for (ini, fim, sinais, onde), tom in zip(palavras, tons, strict=True):
        for k in range(antes, ini):
            quando[k] = t  # o espaço vem com a letra seguinte
        k = ini
        for m in _PEDACO.finditer(texto, ini, onde):
            j = m.start()
            ss = silabas(m.group())
            qual = forte(ss)
            for i, s in enumerate(ss):
                pulsos.append(Pulso(round(t, 4), j, s, tom, i == qual))
                for q in range(k, j):
                    quando[q] = t  # aspas, hífen
                for q in range(len(s)):
                    quando[j + q] = t + SILABA_S * q / len(s)
                j += len(s)
                k = j
                t += SILABA_S
        for q in range(k, fim):
            quando[q] = t if k == ini else max(0.0, t - SILABA_S / 8)  # a pontuação, colada na palavra
        fim_da_fala = t
        if sinais:
            pulsos.append(Pulso(round(t, 4), onde, "", PAUSA))
            t += max(PAUSAS[c] for c in sinais)
        antes = fim
    for k in range(antes, len(texto)):
        quando[k] = fim_da_fala
    return tuple(pulsos), tuple(quando), fim_da_fala


def pulsos(texto: str) -> tuple[Pulso, ...]:
    """As sílabas e as pausas de ``texto``, no tempo (ver o topo do módulo)."""
    return _montar(texto)[0]


def instantes(texto: str) -> tuple[float, ...]:
    """Quando cada caractere de ``texto`` aparece (s), sem voltar no tempo."""
    return _montar(texto)[1]


def duracao(texto: str) -> float:
    """Do começo ao fim da última sílaba (a pausa do fim não conta)."""
    return _montar(texto)[2]


def letras(texto: str, t: float) -> int:
    """Quantos caracteres de ``texto`` já apareceram em ``t``."""
    return len(texto) if t >= duracao(texto) else bisect_right(instantes(texto), t)


def proxima(texto: str, t: float) -> float | None:
    """Quando a próxima letra aparece (``None`` = já apareceram todas)."""
    q = instantes(texto)
    i = bisect_right(q, t)
    return q[i] if i < len(q) and t < duracao(texto) else None


@lru_cache(maxsize=64)
def _boca(texto: str) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """(os instantes em que a boca muda, a abertura a partir de cada um)."""
    ts, vs = [], []
    for p in pulsos(texto):
        abre = max((_ABERTURA.get(c, 0.0) for c in p.silaba.lower()), default=0.0) or .45
        ts += [p.t] if p.tom == PAUSA else [p.t, p.t + SILABA_S * FECHA_EM]
        vs += [0.0] if p.tom == PAUSA else [abre, .2 * abre]
    return (*ts, duracao(texto)), (*vs, 0.0)


def boca(texto: str, t: float) -> float:
    """A abertura da boca (0..1) em ``t``: abre na vogal de cada sílaba e quase fecha no fim dela."""
    ts, vs = _boca(texto)
    i = bisect_right(ts, t) - 1
    return vs[i] if i >= 0 else 0.0


def proxima_boca(texto: str, t: float) -> float | None:
    """Quando a boca muda de novo (``None`` = acabou)."""
    ts = _boca(texto)[0]
    i = bisect_right(ts, t)
    return ts[i] if i < len(ts) else None


__all__ = ["EXCLAMACAO", "NORMAL", "PAUSA", "PAUSAS", "PERGUNTA", "SILABA_S", "Pulso", "boca", "duracao",
           "forte", "instantes", "letras", "proxima", "proxima_boca",
           "pulsos", "silabas"]
