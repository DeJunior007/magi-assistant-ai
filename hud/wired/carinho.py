"""O carinho na gata (Pedro, 2026-12-31: ela de costas no corrimão era "meio nada, devia ser outra coisa";
``specs/condessa-companhia/subidas.md``).

``instalar`` monta, dos quadros agachados da ``terreno:petala``, três animações sem arte nova: ela se agacha
(``AGACHAR``), a mão vai e volta nas costas da gata (``CARINHO``, o loop) e ela se levanta (``ERGUER``). A
pétala some do quadro e o braço esquerdo inclina a partir do ombro, linha por linha (``QuadroMao``): cada px é
um da folha.

A gata fica ``DX`` px do sprite à esquerda dela, atrás da mão; quem a deita e a faz fechar os olhos é a
``condessa_pontos.Gata``."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .folhas import Montador, QuadroM, Quadros, ponte
from .rotinas_vida import AGACHAR, CARINHO, ERGUER, NA_GATA
from .sprites import Regra

PONTO = NA_GATA
DX = 75  # px do sprite: dos pés dela ao meio da gata

PETALA_N = 34
ABERTOS, MEIO = 4, 5  # os quadros agachados da pétala: olhos abertos e quase fechados
#: onde a mão está (px do quadro): o braço vai de ``OMBRO`` a ``PULSO`` (linhas) e fica à esquerda do joelho
OMBRO, PULSO, JOELHO, DEDOS = 172, 205, 112, 226
MANGA = 197  # até esta linha a manga estica até o joelho, sem abrir vão no ombro
VAO = (221, 226, 80, 90)  # entre os dedos e o polegar (y0, y1, x0, x1): ali aparece o pelo
PASSOS, PASSO_MS = 3, 70  # o dissolve

#: (px que a mão foi à esquerda, px que ela subiu (< 0: afunda no pelo), ms): alisa da nuca para o rabo,
#: devagar, e volta por cima do pelo
VAI = ((-11, -2, 160), (-10, -3, 110), (-8, -3, 110), (-6, -3, 110), (-4, -3, 110), (-2, -3, 110),
       (0, -3, 120), (1, -4, 220))
VOLTA = ((-1, 0, 70), (-5, 2, 70), (-9, 1, 80))


VERSAO = 4  # mudou o ``mexer``: suba isto (o ``cache_disco`` guarda os quadros prontos pela lista deles)


@dataclass(frozen=True)
class QuadroMao(QuadroM):
    """Um quadro agachado com a mão em outro lugar, sem a pétala."""

    mao: tuple[int, int] = (0, 0)
    versao: int = VERSAO


def mexer(px: np.ndarray, dx: int, sobe: int) -> np.ndarray:
    """O quadro (h, w, 4) sem a pétala e com o braço inclinado: a mão ``dx`` px ao lado e ``sobe`` acima."""
    px = px.copy()
    px[DEDOS:, :JOELHO] = 0  # a pétala no chão, os riscos e as pontas dos dedos (dentro do pelo)
    y0, y1, x0, x1 = VAO
    vao = px[y0:y1, x0:x1]
    vao[vao[..., :3].max(-1) < 150] = 0
    vao[2:, :-1] = 0  # e o dedo de trás
    if not dx and not sobe:
        return px
    out = px.copy()
    out[OMBRO:, :JOELHO] = 0
    for y in range(OMBRO - max(0, sobe), DEDOS - min(0, sobe)):
        f = min(1.0, max(0.0, (y - OMBRO) / (PULSO - OMBRO)))
        de, lado = y + round(sobe * f), round(dx * f)
        if de >= DEDOS:
            continue
        linha = px[de, :JOELHO]
        xs = np.flatnonzero(linha[:, 3])
        para = xs + lado
        ok = (para >= 0) & (para < JOELHO)
        out[y, para[ok]] = linha[xs[ok]]
        if lado < 0 and y < MANGA:
            out[y, JOELHO + lado:JOELHO] = linha[-1]
    return out


class QuadrosDela(Quadros):
    """Os quadros da folha montada, com os ``QuadroMao``."""

    def _pixels(self, q: QuadroM) -> np.ndarray:
        px = super()._pixels(q)
        return mexer(px, *q.mao) if isinstance(q, QuadroMao) else px


def instalar(m: Montador, vira: QuadroM) -> tuple[dict[str, Regra], set[str]]:
    """As três animações no ``Montador``: (regras, loops). ``vira``: ela de lado, de onde o agachar sai."""
    pe = m.tag("terreno:petala")
    if len(pe) != PETALA_N:
        return {}, set()

    def q(i: int, mao: tuple[int, int], ms: int) -> QuadroMao:
        o = pe[i]
        return QuadroMao(o.x, o.y, o.w, o.h, ms, img=o.img, ref=o.ref, origem=o, cabelo=o.cabelo, mao=mao)

    def alisa(vai: tuple[int, ...], volta: int) -> list[QuadroMao]:
        return ([q(i, (dx, s), ms) for i, (dx, s, ms) in zip(vai, VAI, strict=True)]
                + [q(volta, (dx, s), ms) for dx, s, ms in VOLTA])

    a, f = ABERTOS, MEIO
    fora = q(a, (-6, 5), 200)  # a mão no ar, antes de encostar
    m.add_tag(AGACHAR, [*ponte(vira, fora, PASSOS, PASSO_MS), fora, q(a, (-9, 3), 90)])
    m.add_tag(CARINHO, alisa((a,) * 8, a) + alisa((a, a, f, f, f, f, f, f), f) + alisa((f,) * 8, f)
              + alisa((f, f, f, f, a, a, a, a), a))
    m.add_tag(ERGUER, [q(a, (-4, 3), 90), fora, *ponte(fora, vira, PASSOS, PASSO_MS)])
    return ({AGACHAR: Regra(de={"idle-virada": CARINHO}, quadro_entrada=7, quadro_saida=0),
             ERGUER: Regra(de={CARINHO: "idle-virada"}, quadro_entrada=0, quadro_saida=7)}, {CARINHO})


__all__ = ["AGACHAR", "CARINHO", "DX", "ERGUER", "PONTO", "QuadroMao", "QuadrosDela", "instalar", "mexer"]
