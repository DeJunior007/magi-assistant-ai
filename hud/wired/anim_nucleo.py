"""Núcleo de animação: a batida, os papéis dos quadros, o impacto e a conferência.

O guia é ``specs/condessa-pets/NUCLEO-ANIMACAO.md`` (cada seção tem uma etiqueta ``#...`` para o grep); as
regras dos bonecos continuam em ``specs/condessa-pets/REGRAS-ANIMACAO.md``. Aqui fica o que dá para medir:

- **batida**: as folhas do HUD andam em múltiplos de 40 ms (25 q/s). "Em uns" = 40, "em dois" = 80,
  "em três" = 120. ``em_degraus`` faz a animação **por código** (quique, pulinho, bola caindo) andar na mesma
  batida das folhas, em vez de deslizar liso por baixo de um boneco que anda em dois;
- **papéis**: preparo, smear, impacto, segue, volta, overshoot, segura, meio e chave, cada um com a faixa
  de ms de partida (``FAIXA_MS``);
- **impacto**: ``hitstop_ms`` (congelar pelo peso, com teto), ``tremor`` (decai em degraus, horizontal no
  chão e vertical no ar, como no Smash), ``clarao_ativo`` (1 ou 2 batidas, nunca mais);
- **espaçamento**: ``entrar``/``sair``/``entrar_sair`` e ``posicao_px`` (sempre pixel inteiro);
- **conferência**: ``conferir`` devolve os avisos de um tiro ou ciclo (as regras A1–A12 do guia).
  ``hud/tools/anim_check.py`` roda isso nas folhas ou num tiro planejado antes de existir arte.

Sem Qt: dá para usar em ferramenta, teste e no ator.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from enum import StrEnum

# ---------------------------------------------------------------- batida

BATIDA_MS = 40                       # o passo das folhas (Aseprite): toda duração é múltiplo dele
UNS, DOIS, TRES, QUATRO = 40, 80, 120, 160


def na_batida(ms: float, batida: int = BATIDA_MS) -> int:
    """``ms`` arredondado para a batida mais perto, nunca menos que uma batida."""
    return max(batida, int(round(ms / batida)) * batida)


def em_degraus(t_ms: float, passo_ms: int = DOIS) -> float:
    """O tempo "em dois" (ou em ``passo_ms``): parado dentro do passo, pula no fim dele.

    Para animação por código: ``f(em_degraus(t))`` anda em degraus como um quadro de folha."""
    if passo_ms <= 0:
        return t_ms
    return math.floor(t_ms / passo_ms) * passo_ms


# ---------------------------------------------------------------- papéis dos quadros


class Papel(StrEnum):
    PREPARO = "preparo"       # antecipação: encolhe ao contrário; segura mais que o smear
    SMEAR = "smear"           # o borrão desenhado: 1 quadro (2 só em ação violenta), entre duas chaves
    IMPACTO = "impacto"       # o auge/contato: segura um pouco mais que o smear
    SEGUE = "segue"           # follow-through: o corpo continua pelo embalo
    VOLTA = "volta"           # recuperação para a pose de descanso
    OVERSHOOT = "overshoot"   # 1 px além do descanso, por 1 quadro: o "snap"
    SEGURA = "segura"         # pose forte segurando (fim da ação, susto, tcham)
    MEIO = "meio"             # in-between comum
    CHAVE = "chave"           # pose-chave sem papel especial


FAIXA_MS: dict[Papel, tuple[int, int]] = {
    Papel.PREPARO: (80, 240),
    Papel.SMEAR: (40, 80),
    Papel.IMPACTO: (40, 320),         # até o teto do congelamento
    Papel.SEGUE: (80, 160),
    Papel.VOLTA: (80, 160),
    Papel.OVERSHOOT: (40, 80),
    Papel.SEGURA: (160, 2000),
    Papel.MEIO: (40, 120),
    Papel.CHAVE: (40, 800),
}

SMEAR_MAX_MS = 80          # smear que fica mais que isso vira desenho deformado parado
SMEAR_MAX_SEGUIDOS = 2


# ---------------------------------------------------------------- impacto


class Peso(StrEnum):
    LEVE = "leve"
    MEDIO = "medio"
    PESADO = "pesado"
    CLIMAX = "climax"


HITSTOP_MS: dict[Peso, int] = {      # de 2–4 / ~6 / 6–10 / 12–18 quadros a 60 q/s, na batida de 40 ms
    Peso.LEVE: 80,
    Peso.MEDIO: 120,
    Peso.PESADO: 160,
    Peso.CLIMAX: 280,
}
HITSTOP_TETO_MS = 320                # teto duro (Sakurai): nenhum multiplicador passa daqui

TREMOR_PX: dict[Peso, int] = {Peso.LEVE: 1, Peso.MEDIO: 2, Peso.PESADO: 3, Peso.CLIMAX: 4}


def hitstop_ms(peso: Peso | str, mult: float = 1.0) -> int:
    """Quanto tempo quem bate e quem apanha congelam (os dois, o mesmo tempo).

    ``mult`` é o tempero por golpe (elétrico > 1, projétil < 1, ponta da espada > base)."""
    base = HITSTOP_MS[Peso(peso)] * max(0.0, mult)
    return min(HITSTOP_TETO_MS, na_batida(base))


def tremor(t_ms: float, dur_ms: float, amp_px: int, *, no_ar: bool = False,
           passo_ms: int = BATIDA_MS) -> tuple[int, int]:
    """O deslocamento (dx, dy) em pixel inteiro de quem treme em ``t_ms`` de um tremor de ``dur_ms``.

    Alterna o lado a cada ``passo_ms`` e a amplitude cai em degraus até 0 (amp × (n−k)/n). No chão treme na
    horizontal (na vertical o pé entraria no chão); no ar, na vertical. Fora do intervalo: (0, 0)."""
    if amp_px <= 0 or dur_ms <= 0 or t_ms < 0 or t_ms >= dur_ms:
        return (0, 0)
    n = max(1, math.ceil(dur_ms / passo_ms))
    k = min(n - 1, int(t_ms // passo_ms))
    d = int(round(amp_px * (n - k) / n))
    d = d if k % 2 == 0 else -d
    return (0, d) if no_ar else (d, 0)


def tremor_de_quem_bate(amp_px: int) -> int:
    """Quem bate treme bem menos que quem apanha (um terço, arredondado para baixo)."""
    return max(0, amp_px // 3)


def clarao_ativo(t_ms: float, batidas: int = 1, batida: int = BATIDA_MS) -> bool:
    """O clarão (silhueta branca/invertida) está aceso em ``t_ms`` desde o contato? 1 ou 2 batidas no máximo:
    mais que isso parece atordoado, não impacto."""
    batidas = min(2, max(1, int(batidas)))
    return 0 <= t_ms < batidas * batida


def overshoot_px(velocidade_px_por_quadro: float) -> int:
    """Quanto passar do ponto ao parar: 1 px; 2 px só no que vinha rápido (≥ 8 px por quadro)."""
    return 2 if velocidade_px_por_quadro >= 8 else 1


# ---------------------------------------------------------------- espaçamento


def entrar(t: float) -> float:
    """Começa devagar (ease-in)."""
    t = min(1.0, max(0.0, t))
    return t * t


def sair(t: float) -> float:
    """Termina devagar (ease-out)."""
    t = min(1.0, max(0.0, t))
    return 1.0 - (1.0 - t) * (1.0 - t)


def entrar_sair(t: float) -> float:
    """Devagar nas pontas, rápido no meio."""
    t = min(1.0, max(0.0, t))
    return 3 * t * t - 2 * t * t * t


def posicao_px(a: int, b: int, t: float, curva=entrar_sair) -> int:
    """De ``a`` a ``b`` (px) na fração ``t`` pela ``curva``, sempre em pixel inteiro (nada de meio pixel)."""
    return int(round(a + (b - a) * curva(t)))


# ---------------------------------------------------------------- conferência


@dataclass(frozen=True)
class Aviso:
    nivel: str      # "erro" ou "aviso"
    regra: str      # A1..A12 (ver o guia, #conferencia)
    msg: str

    def __str__(self) -> str:
        return f"[{self.nivel}] {self.regra}: {self.msg}"


def conferir(duracoes: list[int], *, ciclo: bool = False, papeis: list[str] | None = None,
             batida: int = BATIDA_MS) -> list[Aviso]:
    """Os avisos de uma sequência de durações (ms). ``ciclo``: repete (andar, respirar), então durações
    iguais são aceitas. ``papeis``: o papel de cada quadro (``Papel``), se o tiro foi planejado com eles."""
    out: list[Aviso] = []
    n = len(duracoes)
    if n == 0:
        return [Aviso("erro", "A1", "sequência vazia")]
    for i, d in enumerate(duracoes):
        if d <= 0:
            out.append(Aviso("erro", "A1", f"quadro {i}: duração {d} ms"))
        elif d % batida:
            out.append(Aviso("aviso", "A2", f"quadro {i}: {d} ms fora da batida de {batida} ms"))
    if not ciclo and n >= 3:
        if len(set(duracoes)) == 1:
            out.append(Aviso("erro", "A3", f"tiro com as {n} durações iguais ({duracoes[0]} ms): sem ritmo"))
        elif statistics.median(duracoes) <= TRES and max(duracoes) < 2 * statistics.median(duracoes):
            out.append(Aviso("aviso", "A4", "ação rápida sem pose que segura (maior quadro < 2× a mediana)"))
    if papeis is None:
        return out
    if len(papeis) != n:
        return out + [Aviso("erro", "A5", f"{len(papeis)} papéis para {n} quadros")]
    try:
        ps = [Papel(p) for p in papeis]
    except ValueError as e:
        return out + [Aviso("erro", "A12", f"papel desconhecido: {e}")]
    seguidos = 0
    for i, (p, d) in enumerate(zip(ps, duracoes, strict=True)):
        lo, hi = FAIXA_MS[p]
        if not lo <= d <= hi:
            out.append(Aviso("aviso", "A11", f"quadro {i} ({p.value}): {d} ms fora de {lo}–{hi}"))
        if p is Papel.SMEAR:
            seguidos += 1
            if d > SMEAR_MAX_MS:
                out.append(Aviso("erro", "A6", f"quadro {i}: smear de {d} ms (máx. {SMEAR_MAX_MS})"))
            if seguidos > SMEAR_MAX_SEGUIDOS:
                out.append(Aviso("erro", "A7", f"quadro {i}: mais de {SMEAR_MAX_SEGUIDOS} smears seguidos"))
            if i == n - 1 and not ciclo:
                out.append(Aviso("erro", "A8", f"quadro {i}: smear no fim; ele vai entre duas chaves"))
            elif i == 0 and not ciclo:
                out.append(Aviso("aviso", "A8", "quadro 0: smear no começo; a chave antes dele tem de ser "
                                                "a pose de onde o tiro sai (descanso)"))
            if i + 1 < n and ps[i + 1] is Papel.SMEAR:
                pass
            elif i + 1 < n:
                prox = duracoes[i + 1]
                if ps[i + 1] is Papel.IMPACTO and prox < d:
                    out.append(Aviso("aviso", "A9", f"quadro {i + 1}: o impacto ({prox} ms) não segura "
                                                    f"mais que o smear ({d} ms)"))
            if i > 0 and ps[i - 1] is Papel.PREPARO and duracoes[i - 1] <= d:
                out.append(Aviso("aviso", "A10", f"quadro {i - 1}: o preparo ({duracoes[i - 1]} ms) não "
                                                 f"segura mais que o smear ({d} ms)"))
        else:
            seguidos = 0
    return out


def erros(avisos: list[Aviso]) -> list[Aviso]:
    return [a for a in avisos if a.nivel == "erro"]
