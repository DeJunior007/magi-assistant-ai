"""Reação → gesto do corpo da Condessa (condessa-companhia b1). Puro, sem Qt.

O ``Reactor`` decide **se** ela reage; aqui se diz **com que gesto** o sprite mostra isso, e com que
prioridade: ``COMUM`` espera a rotina acabar (ou some), ``IMPORTANTE`` corta a rotina. Quem encaixa o gesto
no tempo é o ``diretor.Diretor.pedir``. Reação fora do mapa não mexe o corpo (as olhadas para os painéis e
as piscadas, que saem às centenas por dia).
"""

from __future__ import annotations

from ..reacoes.catalogo import GESTO_NOVAS
from ..reacoes.det_claude_codigo import GESTOS as DO_CODIGO

COMUM, IMPORTANTE = 1, 2

#: gesto → tags da folha, da preferida à vizinha (sem a folha ``expr2``, cai para uma da folha base)
GESTOS: dict[str, tuple[str, ...]] = {
    "acenar": ("acenar",),
    "orgulhosa": ("orgulhosa",),
    "pular": ("pulinho", "happy"),
    "feliz": ("happy",),
    "rir": ("expr2:rindo", "happy"),
    "envergonhar": ("expr2:envergonhada", "happy"),
    "bocejar": ("expr2:bocejo", "thinking"),
    "piscar": ("expr2:piscadinha", "piscada"),
    "pensar": ("expr2:pensando", "thinking"),
    "brava": ("expr2:brava", "emburrada"),
    "emburrar": ("emburrada", "expr2:brava"),
    "surpresa": ("expr2:surpresa", "alert"),
    "alerta": ("alert", "expr2:surpresa"),
    "confusa": ("confused",),
    "triste": ("expr2:triste", "confused"),
    "ouvir": ("listening",),
    "olhar": ("virar",),  # o diretor vira a cabeça e volta sozinho
}

#: os únicos com ela dormindo, e só por clique (o ``Diretor`` escolhe a tag da pose e a devolve ao sono)
DO_SONO = frozenset({"virar-dormindo", "acordar"})

#: ``chave`` ou ``chave/variante`` do registro → (gesto, prioridade); as mais comuns do uso real.
REACOES: dict[str, tuple[str, int]] = {
    "sacada_olhar": ("olhar", COMUM),
    "seguir_cursor": ("olhar", COMUM),
    "observando_hud": ("olhar", COMUM),
    "notificacao": ("olhar", COMUM),
    "news": ("olhar", COMUM),
    "torcida": ("feliz", COMUM),
    "torcida/punho": ("pular", COMUM),
    "claude_erro": ("confusa", COMUM),
    "claude_espera": ("acenar", IMPORTANTE),
    "claude_terminou": ("orgulhosa", IMPORTANTE),
    "claude/demorando": ("bocejar", COMUM),
    "ideia": ("surpresa", COMUM),
    "fps_drop": ("confusa", COMUM),
    "fps_drop/recuperou": ("feliz", COMUM),
    "fps_drop/vergonha": ("envergonhar", COMUM),
    "episodio/cobranca": ("confusa", COMUM),
    "episodio/recuperou": ("feliz", COMUM),
    "bom_dia": ("acenar", IMPORTANTE),
    "pedro_voltou": ("acenar", IMPORTANTE),
    "pedro_voltou/orgulhosa": ("orgulhosa", IMPORTANTE),
    "ei_to_aqui": ("acenar", COMUM),
    "game_on": ("feliz", IMPORTANTE),
    "game_off": ("orgulhosa", COMUM),
    "game_off/curto": ("confusa", COMUM),
    "eu_avisei": ("orgulhosa", COMUM),
    "desconfiada": ("pensar", COMUM),
    "hot": ("alerta", IMPORTANTE),
    "hot/alivio": ("feliz", COMUM),
    "sufocando": ("surpresa", COMUM),
    "rede_caiu": ("alerta", IMPORTANTE),
    "rede_voltou": ("feliz", COMUM),
    "cleanup": ("orgulhosa", COMUM),
    "long_session": ("acenar", IMPORTANTE),
    "almoco": ("acenar", COMUM),
    "mao_no_queixo": ("pensar", COMUM),
    "falando_sozinha": ("pensar", COMUM),
    "suspiro": ("bocejar", COMUM),
    "bocejo": ("bocejar", COMUM),
    "piscada_gato": ("piscar", COMUM),
    "piscadinha": ("piscar", COMUM),
    "sorriso_canto": ("feliz", COMUM),
    "rindo_sozinha": ("rir", COMUM),
    "hover": ("feliz", COMUM),
    "encarando": ("envergonhar", COMUM),
    "posando_print": ("orgulhosa", COMUM),
    "soprando_franja": ("emburrar", COMUM),
    "beicinho": ("emburrar", COMUM),
    "impaciente": ("emburrar", COMUM),
    "skips": ("emburrar", COMUM),
    "ajeitando_fone": ("ouvir", COMUM),
    "cabeca_ritmo": ("ouvir", COMUM),
    "cantarolando": ("ouvir", COMUM),
    "cantando_junto": ("ouvir", COMUM),
    "refrao": ("pular", COMUM),
    "musica_dancante": ("pular", COMUM),
    "musica_parou": ("confusa", COMUM),
    "music_love": ("envergonhar", COMUM),
    "music_like": ("feliz", COMUM),
    "music_meh": ("emburrar", COMUM),
    "music_hate": ("brava", COMUM),
    "volume_alto": ("surpresa", COMUM),
    "truque/fone": ("ouvir", IMPORTANTE),
    "truque/fone_inverso": ("ouvir", IMPORTANTE),
    "truque/piscadinha": ("piscar", IMPORTANTE),
    "truque/aplaudido": ("envergonhar", IMPORTANTE),
    "truque/ignorado": ("emburrar", COMUM),
}


REACOES.update({c: (g, COMUM) for c, g in GESTO_NOVAS.items()})  # as 49 do Conselho
#: digitar e comer são rotina (cadeira, prato): em pé, solta, ela só pensa ou sorri
VIZINHO = {"teclar": "pensar", "comer": "feliz"}
REACOES.update({c: (VIZINHO.get(g, g), p) for c, (g, p) in DO_CODIGO.items()})


def gesto_da(chave: str, variante: str | None = None) -> tuple[str, int] | None:
    """(gesto, prioridade) da reação, pela variante ou pela chave; ``None`` = o corpo não mostra."""
    return (REACOES.get(f"{chave}/{variante}") if variante else None) or REACOES.get(chave)


def folha_do_gesto(nome: str, tem) -> str | None:
    """A primeira tag de ``nome`` que a folha tem (``tem(tag) -> bool``); ``None`` = nenhuma."""
    return next((t for t in GESTOS.get(nome, ()) if tem(t)), None)


def de_clique(causa: str) -> bool:
    """Resposta a um clique dele (``"clique"``, ``"clique:cabeca"``…): não espera o intervalo nem a rotina."""
    return causa.split(":", 1)[0] == "clique"


__all__ = ["COMUM", "DO_SONO", "GESTOS", "IMPORTANTE", "REACOES", "de_clique", "folha_do_gesto", "gesto_da"]
