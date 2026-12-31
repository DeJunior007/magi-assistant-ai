# ruff: noqa: E501  (tabela de dados: uma reação por linha)
"""Catálogo das 115 reações (90 da planilha + I1–I25): só dados. Dono: R0.4.

Fontes: sequências de ``reacoes.md`` e acordo §1–§2 (ajustes aplicados), classes do spec §3 mais a
classe do detector (spec §5), sinais condicionados do spec §5. Reações de variante (spec §1) usam a
chave atual + ``variante``: em ``DEFS`` a chave é ``chave`` (sem variante) ou ``(chave, variante)``,
como o governador procura (``_achar``).

``TODAS``: as 115 ``Def`` em ordem. ``NOVAS``: as 49 de 2026-12-31 (n1 a n49). ``DEFS``: por chave. ``ATIVAS``: chaves de ``DEFS`` sem sinal
pendente e não substituídas (R8, CA-05). Sinal de arte (``ARTE``, hoje só ``P13`` da I20): conta como
pronto se o PNG existe na pasta do retrato montada (``$MAGI_PORTRAIT_DIR`` ou
``~/.local/share/magi/condessa``), checado uma vez na importação — depois de rodar o
``condessa_build`` com a arte nova, reabra o HUD (R3.1).

Notação das sequências: passos separados por ``|``; em cada passo, ``B*``/``F*`` = olhos,
``C*``/``V*`` = boca, ``D*`` = efeito (``contratos.EFEITO``), ``E2`` = fone na cabeça (``fone_on``),
``E3`` = fone no pescoço (``fone_off``), ``P*`` = braço (``braco:P*``), ``iris:<olhar>`` = sacada do
O1, ``bob``/``sway``/``tails`` = corpo, número = ms. Apelidos da notação do Conselho: ``O1`` = olhar
de frente, para ele (``iris:B1``), ``rubor`` = ``D1``, ``!`` = ``D5``, ``?`` = ``D4``.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from .contratos import EFEITO, Classe, Def, Passo

_P, _T, _M, _S, _E = Classe.PASSIVA, Classe.TEMPO, Classe.MUSICA, Classe.SISTEMA, Classe.PEDRO
_SONO, _RARA, _DIA, _NOT = Classe.SONO, Classe.RARA, Classe.DIARIA, Classe.NOTURNA
_ZOE, _COB, _VIT, _VOL = Classe.ZOEIRA, Classe.COBRANCA, Classe.VITORIA, Classe.VOLTA


_APELIDO = {"O1": "iris:B1", "rubor": "D1", "!": "D5", "?": "D4"}  # notação do acordo placar-e-jogo


def _passos(seq: str) -> tuple[Passo, ...]:
    out = []
    for parte in seq.split("|"):
        ms, eyes, mouth, look, efeitos, corpo = 0, None, None, None, [], []
        for t in (_APELIDO.get(t, t) for t in parte.split()):
            if t.isdigit():
                ms = int(t)
            elif t[0] in "BF":
                eyes = t
            elif t[0] in "CV":
                mouth = t
            elif t[0] == "D":
                efeitos.append(EFEITO[t])
            elif t == "E2":
                corpo.append("fone_on")
            elif t == "E3":
                corpo.append("fone_off")
            elif t[0] == "P":
                corpo.append(f"braco:{t}")
            elif t.startswith("look:"):  # olhar para um painel (LOOK_DIRS): roteiros de cena
                look = t[5:]
            else:  # bob / sway / tails / iris:<olhar>
                corpo.append(t)
        out.append(Passo(ms, eyes, mouth, look, efeitos=tuple(efeitos), corpo=tuple(corpo)))
    return tuple(out)


# (n, chave, variante, nome, sequência, classes, sinal, cooldown_s, extras)
_PASSIVA_CD = 120.0
_LINHAS: tuple = (
    (1, "respirar", None, "Respirar e balançar", "B1 C1 bob 4000 | B1 C1 tails 3000", {_P}, None, _PASSIVA_CD, {}),
    (2, "sacada_olhar", None, "Sacada de olhar", "B1 C1 2500 | B1 iris:F1 700 | B1 iris:B1 400", {_P}, None, _PASSIVA_CD, {}),
    (3, "piscada_dupla", None, "Piscada dupla", "B3 80 | B1 120 | B3 80 | B1 C1 200", {_P}, None, _PASSIVA_CD, {}),
    (4, "piscada_gato", None, "Piscada lenta de gato", "B2 150 | B3 C5 500 | B2 150 | B1 C1 200", {_P}, None, _PASSIVA_CD, {}),
    (5, "seguir_cursor", None, "Sacada pro card", "B1 iris:F3 2000", {_P, _E}, None, 60.0, {}),
    (6, "observando_hud", None, "Observando o HUD", "F1 900 | F4 900 | F5 900 | F3 900", {_P}, None, _PASSIVA_CD, {}),
    (7, "sorriso_canto", None, "Micro sorriso de canto", "B1 C10 1500", {_P}, None, _PASSIVA_CD, {}),
    (8, "beicinho", None, "Beicinho passageiro", "B1 C9 1200", {_P, _ZOE}, None, _PASSIVA_CD, {}),
    (9, "suspiro", None, "Suspiro leve", "B2 C4 bob 900 | B1 C1 500", {_P}, None, _PASSIVA_CD, {}),
    (10, "cantarolando", None, "Cantarolando sozinha", "B2 C13 1200 | B1 C1 D6 1000", {_P, _RARA}, None, 3600.0, {}),
    (11, "rindo_sozinha", None, "Rindo sozinha", "B1 C5 800 | B5 C6 1200 | B4 C5 800", {_P, _RARA}, None, 3600.0, {}),
    (12, "corando", None, "Corando sozinha", "F3 C1 600 | B4 C5 D1 1800 | B1 C1 600", {_P, _DIA}, None, 86400.0, {}),
    (13, "falando_sozinha", None, "Falando sozinha em silêncio", "B13 V1 300 | B13 V5 150 | B13 V2 250 | B13 V3 300", {_P, _RARA}, None, 3600.0, {}),
    (14, "brilho_presilha", None, "Brilho da presilha", "B1 C1 D9 900", {_P}, None, _PASSIVA_CD, {}),
    (15, "encarando", None, "Encarando", "B1 C1 iris:B1 3000 | B3 500 | B1 C10 1000", {_P, _E}, None, 600.0, {}),
    (16, "soprando_franja", None, "Soprando a franja", "B13 C1 800 | B2 V4 700 | B1 C1 500", {_P, _ZOE}, None, _PASSIVA_CD, {}),
    (17, "bocejo", None, "Bocejo", "B14 C1 800 | B15 C4 1200 | B14 C1 600 | B1 C1 400", {_P, _T, _SONO}, None, 600.0, {}),
    (18, "cochilo", None, "Cochilo", "B14 C1 1500 | B15 C1 D3 3000", {_P, _T, _SONO}, None, 600.0, {"mood": "sleepy"}),
    (19, "cabeca_pesada", None, "Cabeça pesada", "B14 C1 1500 | B15 C1 500 | B9 C7 400 | B14 C1 800", {_P, _T, _SONO}, None, 600.0, {}),
    (20, "sobressalto", None, "Acordando em sobressalto", "B9 C7 D5 500 | B2 C9 500 | B1 C5 600", {_T, _E, _VOL}, None, 600.0, {}),
    (21, "fone_repouso", None, "Fone em repouso", "B1 C1 E3 3000", {_P}, None, _PASSIVA_CD, {}),
    (22, "ajeitando_fone", None, "Ajeitando o fone", "B5 C5 E2 900 | B1 E2 P11 500", {_P}, None, _PASSIVA_CD, {}),
    (23, "cabeca_ritmo", None, "Cabeça no ritmo", "B2 C1 E2 sway 1500 | B1 C5 E2 1500", {_P}, None, _PASSIVA_CD, {}),
    (24, "colocando_fone", None, "Colocando o fone", "F4 600 | B2 C1 E2 400 | B5 C13 D6 E2 bob 2000", {_M}, None, 180.0, {}),
    (25, "tirando_fone", None, "Tirando o fone", "B9 C7 E3 500 | B1 C1 600", {_M}, None, 600.0, {}),
    (26, "refrao", None, "Essa é das minhas", "B4 C5 E2 500 | B5 C6 D9 D6 E2 bob 2500", {_M}, None, 600.0, {}),
    (27, "cantando_junto", None, "Cantando junto", "B5 V1 400 | B5 V2 300 | B5 V3 400 | B4 V5 300", {_M}, None, 600.0, {}),
    (28, "musica_repetida", None, "Música repetida", "B7 C12 1000 | F7 C11 1200", {_M}, None, 600.0, {}),
    (29, "musica_triste", None, "Música triste", "B10 C9 E2 1200 | F7 C1 D7 2500", {_M, _NOT}, None, 600.0, {}),
    (30, "musica_dancante", None, "Música dançante", "B4 C10 E2 sway 1500 | B5 C6 D6 tails 2000", {_M}, None, 600.0, {}),
    (31, "volume_alto", None, "Volume alto demais", "B9 C4 D2 E3 600 | B7 C9 700", {_M}, None, 600.0, {}),
    (32, "acabou_fila", None, "Acabou a fila", "B5 C5 E2 1200 | B2 C1 1000 | B1 C1 E3 800", {_M}, None, 600.0, {}),
    (33, "music_new", "amou", "Descobriu música que amou", "B13 C7 800 | B9 C7 D5 500 | B5 C13 D9 D6 2500", {_M}, None, 600.0, {}),
    (34, "hot", None, "Temperatura escalando", "F1 C8 D2 3000 | B9 C7 D5 D2 1500", {_S, _COB}, None, 600.0, {}),
    (35, "hot", "alivio", "Alívio térmico", "B3 C4 900 | B4 C5 1500", {_S, _VIT}, None, 600.0, {}),
    (36, "fps_drop", None, "FPS despencando", "F3 C11 1500 | B6 C8 D2 1500", {_S, _COB}, None, 600.0, {}),
    (37, "fps_drop", "recuperou", "FPS recuperou", "F3 500 | B4 C5 1500", {_S, _VIT}, None, 600.0, {}),
    (38, "rede_caiu", None, "Rede caiu", "F3 C7 800 | B10 C9 D4 2000", {_S}, None, 600.0, {}),
    (39, "rede_voltou", None, "Rede voltou", "B9 C7 400 | B4 C5 1500", {_S, _VIT}, None, 600.0, {}),
    (40, "transferencia_acabou", None, "Transferência pesada acabou", "F5 C7 600 | B4 C10 1500", {_S}, None, 600.0, {}),
    (41, "disco_cheio", None, "Disco quase cheio", "F3 C11 D2 1500 | B10 C8 2000", {_S, _COB}, None, 600.0, {}),
    (42, "cleanup", None, "Faxina do SSD em andamento", "F7 C8 2500 | B13 C1 1500", {_S}, None, 600.0, {}),
    (43, "ventoinha", None, "Ventoinha alta", "B7 C9 1200 | F1 C12 D2 1500", {_S}, None, 600.0, {}),
    (44, "game_on", None, "Jogo abriu", "B4 C10 800 | B6 C8 2000", {_S}, None, 600.0, {}),
    (45, "game_off", None, "Jogo fechou em paz", "B2 C5 1000 | B4 C5 1500", {_S}, None, 600.0, {}),
    (46, "notificacao", None, "Notificação chegou", "F5 C7 700 | B1 C1 600", {_S}, None, 600.0, {}),
    (47, "popup_erro", None, "Popup de erro", "B9 C7 D5 600 | B6 C8 D2 1500", {_S}, None, 600.0, {}),
    (48, "hud_acordou", None, "HUD acordou", "B15 C1 800 | B2 C1 600 | B1 C5 1200", {_S}, None, 600.0, {}),
    (49, "pc_desligando", None, "PC desligando", "B1 C5 800 | B14 C1 700 | B15 C1 1200", {_S}, None, 600.0, {"substituida": True}),
    (50, "pede_reinicio", None, "Atualização pedindo reinício", "B7 C12 1200 | F6 C11 1200", {_S}, None, 600.0, {}),
    (51, "posando_print", None, "Posando pra print", "B1 C1 200 | B4 C5 D9 1200", {_E}, None, 600.0, {}),
    (52, "claude", None, "Lendo (Claude Code trabalhando)", "F7 C1 1500 | F5 C1 1500", {_E}, None, 600.0, {}),
    (53, "claude", "terminou", "Claude Code terminou", "B4 C10 1000 | B5 C5 1500", {_E, _VIT}, None, 600.0, {}),
    (54, "claude_erro", None, "Claude Code com erro", "B10 C11 1000 | F7 C8 1800", {_E}, None, 600.0, {}),
    (55, "claude_espera", None, "Claude Code esperando você", "F7 C1 1000 | B1 C7 D4 2000", {_E}, None, 600.0, {}),
    (56, "claude", "demorando", "Claude Code demorando", "B7 C9 1500 | B14 C1 2500", {_E}, None, 600.0, {}),
    (57, "bom_dia", None, "Bom dia", "B14 C1 1000 | B1 C5 P9 800 | B4 C5 1500", {_T, _E, _VOL}, None, 600.0, {}),
    (58, "almoco", None, "Hora do almoço", "B4 C5 800 | F3 C9 1500", {_T}, None, 600.0, {}),
    (59, "meia_noite", None, "Meia-noite", "B7 C12 1200 | F7 C11 1200", {_T}, None, 600.0, {}),
    (60, "madrugada", None, "Madrugada pesada", "B14 C4 1500 | F7 C9 2500", {_T}, None, 600.0, {}),
    (61, "long_session", "pausa", "Sugerindo pausa", "B10 C5 1000 | F1 C5 1200", {_T}, None, 600.0, {}),
    (62, "sentiu_falta", None, "Sentiu sua falta", "B10 C9 800 | B9 C7 500 | B4 C5 D1 1800", {_T, _E, _VOL}, None, 600.0, {}),
    (63, "data_especial", None, "Data especial", "B9 C7 D5 500 | B5 C6 D1 D6 2500", {_T}, None, 600.0, {}),
    (64, "led", None, "Cutucada", "B9 C7 600 | B7 C9 800 | B6 C8 D8 1500 | B1 C1 600", {_E}, None, 3.0, {}),
    (65, "hover", None, "Hover", "B4 C5 D1 1500", {_E}, None, 600.0, {}),
    (66, "led", "fone", "Cutucada com fone", "B10 C7 D4 E3 700 | B1 C1 800", {_E}, None, 3.0, {}),
    (67, "carinho", None, "Carinho", "B2 C1 600 | B5 C5 D1 tails 2000", {_E}, None, 600.0, {}),
    (68, "mouse_sacudido", None, "Mouse sacudido", "B9 C7 D2 600 | B10 C9 sway 1200", {_E}, None, 600.0, {"substituida": True}),
    (69, "clique_duplo", None, "Clique duplo", "B9 D5 400 | B6 C8 1200", {_E}, None, 600.0, {}),
    (70, "segurar_clique", None, "Segurar o clique", "B2 C1 600 | B3 C5 2500", {_E}, None, 86400.0, {}),
    (71, "noticia_boa", None, "Notícia boa", "F5 C7 600 | B4 C5 1500", {_E}, None, 600.0, {}),
    (72, "noticia_ruim", None, "Notícia ruim", "F5 C7 600 | B10 C9 1800", {_E}, None, 600.0, {}),
    (73, "noticia_absurda", None, "Notícia absurda", "B9 C7 600 | B7 C12 1500", {_E}, None, 600.0, {}),
    (74, "tsundere", None, "Tsundere (elogio)", "B6 C9 D1 1500 | F1 C12 D1 1500 | B1 C1 600", {_E}, None, 600.0, {}),
    (75, "ideia", None, "Ideia!", "B13 C7 P10 1200 | B9 C7 D5 500 | B4 C6 tails 1500", {_E, _VIT}, None, 600.0, {}),
    (76, "rindo", None, "Rindo", "B5 C6 bob 1800 | B5 C6 D7 1200 | B4 C5 800", {_E}, None, 600.0, {}),
    (77, "flagrada", None, "Flagrada olhando", "B1 C1 1000 | B1 C1 D2 iris:F1 1200 | B1 C10 D1 iris:B1 1500", {_E}, None, 600.0, {"prio": 2}),
    (78, "desconfiada", None, "Desconfiada", "B7 C12 1200 | F6 C12 1500", {_M, _ZOE}, None, 600.0, {}),
    (79, "triste_leve", None, "Triste leve", "B10 C9 1200 | F7 C9 2000", {_E}, None, 600.0, {}),
    (80, "impaciente", None, "Impaciente", "B7 C9 1500 | F7 C9 1500 | B7 C4 1000", {_S, _COB}, None, 600.0, {}),
    (81, "surpresa_boa", None, "Surpresa boa", "B9 C7 500 | B4 C6 D1 tails 1500", {_M}, None, 600.0, {}),
    (82, "claude", "com_musica", "Foco com fone", "F7 C1 E2 bob 1500 | F5 C1 E2 1500", {_E}, None, 600.0, {}),
    (83, "piscadinha", None, "Provocação com piscadinha", "B4 C10 800 | B16 C10 1200", {_M, _ZOE}, None, 600.0, {}),
    (84, "eu_avisei", None, "Eu avisei", "B6 C1 800 | B4 C10 1800", {_S, _ZOE, _COB}, None, 600.0, {"prio": 2}),
    (85, "indiferente", None, "Indiferente", "F6 C1 1500 | B2 C11 1000", {_M, _ZOE}, None, 600.0, {}),
    (86, "desculpa", None, "Pedindo desculpa", "B10 C9 1000 | B3 C1 1000 | B6 C10 D1 1500", {_E}, None, 600.0, {}),
    (87, "gaguejando", None, "Gaguejando", "B9 V5 D2 400 | B10 V5 D1 400 | B4 C5 D1 1200", {_E}, None, 600.0, {}),
    (88, "sussurro", None, "Sussurrando um segredo", "F1 500 | B1 V4 600 | B4 C10 1200", {_E}, None, 600.0, {}),
    (89, "indecisa", None, "Indecisa", "F1 C11 P10 900 | F6 C11 900 | B13 C7 1200", {_M}, None, 600.0, {}),
    (90, "claude", "pesado", "Concentração extrema", "F7 C8 3000 | B2 C8 300", {_E}, None, 600.0, {}),
    ("I1", "fim_expediente", None, "Fim de expediente", "B4 C5 P9 1200 | B2 C5 800", {_T}, None, 600.0, {}),
    ("I2", "boa_noite", None, "Boa noite", "B1 C5 800 | B14 C1 700 | B15 C1 1200", {_T, _NOT}, None, 600.0, {}),
    ("I3", "skips", "tontura", "Tontura de pulos", "B9 C7 D2 600 | B10 C9 1200", {_M}, None, 600.0, {}),
    ("I4", "fps_drop", "vergonha", "Vergonha de FPS", "F3 C11 1200 | B6 C8 D2 1500 | B7 C12 1000", {_S, _COB}, None, 600.0, {"prio": 2}),
    ("I5", "sufocando", None, "Sistema sufocando", "B9 C7 D5 600 | B6 C8 D2 1500", {_S, _COB}, None, 600.0, {}),
    ("I6", "sem_tropeco", None, "Partida sem tropeço", "B9 C7 400 | B5 C6 D9 2500", {_S, _VIT}, None, 600.0, {}),
    ("I7", "favorita_dia", None, "Favorita do Dia em campo", "B1 C1 200 | B4 C5 D9 1200", {_M}, None, 600.0, {}),
    ("I8", "duelo_ado", None, "Duelo com a Ado", "B7 C12 800 | B6 C8 1200 | B4 C10 1200", {_M}, None, 600.0, {}),
    ("I9", "conta_anonima", None, "A Conta Anônima", "B5 V1 300 | B5 V2 300 | F1 C1 D2 1200 | B4 C10 800", {_M}, None, 600.0, {}),
    ("I10", "diva_diva", None, "Diva contra Diva", "B7 C12 1000 | B4 C10 1200", {_M}, None, 600.0, {}),
    ("I11", "tema_agua", None, "Tema água", "B13 C7 800 | B4 C6 D6 1800", {_M}, None, 600.0, {}),
    ("I12", "musica_triste", "chopin", "Calada pelo Chopin", "B3 C5 3000 | B2 C1 600", {_M, _NOT}, None, 600.0, {}),
    ("I13", "music_love", "chefe", "Modo chefe", "B6 C8 E2 2000 | B4 C10 D9 1500", {_M}, None, 600.0, {}),
    ("I14", "elevador", None, "Música de elevador", "B2 C1 1500 | B7 C4 1200", {_M, _ZOE}, None, 600.0, {}),
    ("I15", "pulou_essa", None, "Você pulou ESSA?", "B9 C7 400 | B6 C8 D8 1500 | B7 C9 1000", {_M, _ZOE}, None, 600.0, {}),
    ("I16", "silencio_longo", None, "Silêncio longo", "B10 C9 2000 | B1 C1 800", {_P, _T, _DIA, _NOT}, None, 86400.0, {}),
    ("I17", "ei_to_aqui", None, "Ei, tô aqui", "B1 C9 1200 | B9 C7 D4 800 | B1 C10 800", {_P, _T}, None, 7200.0, {}),
    ("I18", "esperando_resposta", None, "Esperando resposta", "B1 C1 3000", {_E}, None, 600.0, {}),
    ("I19", "aniversario_dela", None, "Aniversário dela", "B9 C7 D5 500 | B5 C6 D1 D6 D9 3000", {_T}, None, 600.0, {}),
    ("I20", "bracos_cruzados", None, "Braços cruzados", "B7 C9 P13 2000 | B1 C1 600", {_P, _DIA}, "P13", 86400.0, {}),
    # V1.1 (acordo §3): só arte existente; sem sinal — sem o PNG do braço, o retrato usa o da base
    ("I21", "mao_no_queixo", None, "Mão no queixo", "B1 C1 P10 2500 | F1 C1 P10 1500 | B1 C1 400", {_P}, None, 600.0, {}),
    ("I22", "sacada_player", None, "Sacada ao player", "B1 C1 look:player 1400 | B3 80 | B1 C1 400", {_P, _M}, None, 300.0, {}),
    ("I23", "flagra_no_forum", None, "Flagra no fórum", "B1 C1 look:history 2000 | B1 C1 D2 iris:B1 900 | B1 C10 800", {_P, _ZOE}, None, 600.0, {}),
    # V1.2 (acordo-pj §1): torcida, positiva do grupo Jogando (Δ ânimo em [vida.torcida]); sem texto
    ("I24", "torcida", None, "Torcida (tela do jogo)", "B1 C10 look:fps 700 | B4 C10 tails look:fps 800", {_P}, None, _PASSIVA_CD, {}),
    ("I25", "torcida", "punho", "Torcida (punho)", "P12 B4 C10 tails 900 | B4 C10 600", {_P}, None, _PASSIVA_CD, {}),
)

TODAS: tuple[Def, ...] = tuple(
    Def(chave, n, nome, _passos(seq), frozenset(cls), cooldown_s=cd, sinal=sinal, variante=var, **ext)
    for n, chave, var, nome, seq, cls, sinal, cd, ext in _LINHAS
)
# As 49 do Conselho (ata 2026-12-31-conversa-com-escolhas §5): o rosto sai do gesto; a fala, de
# ``persona/falas/reacoes-novas.toml``; o limite de cada uma, de ``det_novas_base.LIMITES``.
_ROSTO = {
    "acenar": "O1 B1 C10 600 | P9 B4 C5 1500", "alerta": "B9 C7 ! 500 | B1 C1 900", "bocejar": "B14 C6 1200 | B1 C1 800",
    "confusa": "B7 C12 ? 1200 | B1 C1 600", "emburrar": "B7 C9 1200 | F1 C12 800", "envergonhar": "B4 C5 rubor 1200 | F1 C10 600",
    "feliz": "B4 C5 1500", "olhar": "F1 C1 900 | O1 B1 C10 900", "orgulhosa": "B6 C1 800 | B4 C10 D9 1600",
    "ouvir": "B2 C5 1200 | B1 C10 900", "pensar": "F4 C1 900 | B1 C12 1100", "piscar": "O1 B1 C10 500 | B16 C10 900",
    "pular": "B4 C6 bob 1500", "rir": "B4 C6 1500 | B1 C10 600", "surpresa": "B9 C7 ! 600 | B1 C10 900",
}
# (chave, nome, gesto do corpo, classe)
_LINHAS_NOVAS: tuple = (
    ("n1", "Começou a chover", "olhar", _T), ("n2", "Do mesmo compasso", "ouvir", _M), ("n3", "Hora espelhada", "piscar", _T),
    ("n4", "O disco inteiro", "orgulhosa", _M), ("n5", "Interrompida no caminho", "pensar", _E), ("n6", "Perdeu o balão", "acenar", _E),
    ("n7", "O que está no forno", "pensar", _S), ("n8", "A RAM respirou", "pular", _S), ("n9", "Esfriou de repente", "feliz", _T),
    ("n10", "O sol indo embora", "olhar", _T), ("n11", "A chuva parou", "olhar", _T), ("n12", "Água dentro, água fora", "pular", _M),
    ("n13", "Trovoada", "surpresa", _T), ("n14", "Faixa longa até o fim", "acenar", _M), ("n15", "Mesma abertura", "rir", _M),
    ("n16", "Aturou por amizade", "confusa", _M), ("n17", "Créditos com trilha", "ouvir", _M), ("n18", "Recorde da casa", "pular", _S),
    ("n19", "Encontro marcado", "feliz", _S), ("n20", "Não solta", "envergonhar", _E), ("n21", "A gata primeiro", "emburrar", _E),
    ("n22", "Bater na porta", "surpresa", _E), ("n23", "Guardou antes de sair", "orgulhosa", _E), ("n24", "Meio-dia", "feliz", _T),
    ("n25", "Sexta às seis", "pular", _T), ("n26", "Pulou a fala", "piscar", _E), ("n27", "Ele puxou a conversa", "surpresa", _E),
    ("n28", "Acordou de outro jeito", "feliz", _E), ("n29", "O jeito passou", "bocejar", _E), ("n30", "Mandou ela andar", "olhar", _E),
    ("n31", "Na hora de dormir", "bocejar", _E), ("n32", "O PC religou", "orgulhosa", _S), ("n33", "Foi pedir números a outro", "emburrar", _S),
    ("n34", "Configurações abertas", "alerta", _S), ("n35", "A previsão errou", "rir", _T), ("n36", "Show para ninguém", "envergonhar", _E),
    ("n37", "Commit com trilha", "orgulhosa", _E), ("n38", "Clique no compasso", "rir", _E), ("n39", "A cadeira já tinha dono", "bocejar", _T),
    ("n40", "Vista para dois", "olhar", _E), ("n41", "Você veio primeiro", "envergonhar", _E), ("n42", "Pausa na porta do final", "alerta", _M),
    ("n43", "Mesma música, outro dono", "pensar", _M), ("n44", "Fim de semana sem código", "feliz", _T), ("n45", "Dois climas", "pensar", _S),
    ("n46", "Claude relâmpago", "surpresa", _S), ("n47", "Acabaram juntos", "orgulhosa", _S), ("n48", "Duas mãos, duas vidas", "rir", _S),
    ("n49", "Órbita", "acenar", _E),
)
NOVAS: tuple[Def, ...] = tuple(  # n46: o hook não avisa quando um pedido começa
    Def(c, c, nome, _passos(_ROSTO[g]), frozenset({cl}), cooldown_s=1.0, fala=c,
        sinal="claude_inicio" if c == "n46" else None)
    for c, nome, g, cl in _LINHAS_NOVAS
)
GESTO_NOVAS: dict[str, str] = {c: g for c, _nome, g, _cl in _LINHAS_NOVAS}  # nomes de ``companhia.corpo.GESTOS``
DEFS: dict[str | tuple[str, str], Def] = {
    (d.chave if d.variante is None else (d.chave, d.variante)): d for d in (*TODAS, *NOVAS)
}
# -- condessa-companhia v1 a v21 (``det_claude_codigo``): fora da planilha; os limites são do detector, a
# fala é do baralho (a mesma chave) e o gesto está em ``det_claude_codigo.GESTOS``
_LINHAS_CODE: tuple = (
    ("v1", "Terminou, vem ver", "B4 C10 1000 | B5 C5 1500", {_E}),
    ("v2", "Tem pergunta te esperando", "F7 C1 1000 | B1 C7 D4 2000", {_E}),
    ("v3", "Chefe da operação", "B4 C10 1000 | F7 C8 1500", {_E}),
    ("v4", "Bateu o limite do Claude", "B9 C7 D5 800 | B2 C9 1500", {_E}),
    ("v5", "A cota voltou", "B13 C7 600 | B4 C6 1500", {_E}),
    ("v6", "Espera comprida", "B7 C9 1500 | B14 C1 2500", {_E}),
    ("v7", "Voltou e já tinha acabado", "B4 C10 1000 | B5 C5 1500", {_E}),
    ("v8", "Vermelho, depois verde", "B13 C7 600 | B4 C6 tails 1500", {_E}),
    ("v9", "Travado no mesmo erro", "B10 C9 1000 | B1 C1 P10 1800", {_E}),
    ("v10", "Subiu para produção", "B4 C10 1000 | B5 C5 1500", {_E}),
    ("v11", "A CI quebrou depois do push", "B9 C7 D4 800 | B10 C9 1500", {_E}),
    ("v12", "A CI nem começou", "B6 C8 D8 1800", {_E}),
    ("v13", "Commit em qualquer projeto", "B4 C6 1200", {_E}),
    ("v14", "Commit de madrugada", "B2 C9 1200 | B14 C1 1500", {_E}),
    ("v15", "Push direto na main", "B9 C7 D5 800 | B16 C10 1200", {_E, _ZOE}),
    ("v16", "Bancada aberta", "B1 C10 1000 | F7 C1 1500", {_E}),
    ("v17", "Onde a gente parou", "B1 C10 1500", {_E}),
    ("v18", "Projeto parado que voltou", "B9 C7 600 | B4 C6 1500", {_E}),
    ("v19", "Pulando entre projetos", "B9 C7 D4 800 | B4 C10 1200", {_E, _ZOE}),
    ("v20", "Concentração protegida", "F7 C1 2000", {_E}),
    ("v21", "Fechamento do dia de trabalho", "B4 C10 1000 | B5 C5 1500", {_E}),
)
CODE: tuple[Def, ...] = tuple(Def(k, k, nome, _passos(seq), frozenset(cls), cooldown_s=0.0, fala=k)
                              for k, nome, seq, cls in _LINHAS_CODE)
DEFS.update({d.chave: d for d in CODE})
# -- fim do bloco v1 a v21
# sinal que é só a arte existir: sinal → arquivo na pasta do retrato (o mesmo que o retrato desenha)
ARTE: dict[str, str] = {"P13": "extra/P13.png"}


def tem_arte(rel: str) -> bool:
    """O arquivo existe na pasta do retrato (mesma regra de ``wired.portrait.portrait_dir``)."""
    pasta = os.environ.get("MAGI_PORTRAIT_DIR") or Path.home() / ".local/share/magi/condessa"
    return (Path(pasta).expanduser() / rel).is_file()


def ativas(tem: Callable[[str], bool] = tem_arte) -> frozenset[str | tuple[str, str]]:
    """Chaves sem sinal pendente: sem sinal, ou com sinal de arte (``ARTE``) cujo PNG existe."""
    return frozenset(
        k for k, d in DEFS.items()
        if not d.substituida and (d.sinal is None or (d.sinal in ARTE and tem(ARTE[d.sinal])))
    )


ATIVAS: frozenset[str | tuple[str, str]] = ativas()
TORCIDA: tuple[str | tuple[str, str], ...] = ("torcida", ("torcida", "punho"))  # as 2 variantes


def com_suor(d: Def) -> Def:
    """``D2`` em todos os passos ("aguenta firme"): a ``torcida`` com episódio FPS/calor aberto."""
    suor = EFEITO["D2"]
    return replace(d, passos=tuple(
        p if suor in p.efeitos else replace(p, efeitos=(suor, *p.efeitos)[:3]) for p in d.passos
    ))


# -- Roteiros de cena (acordo §5, spec §8): classe CENA (``governador.Tipo.CENA``), por ramo --------
# Fora de ``DEFS``/``TODAS``: só o diretor (V0.10) os toca. ``look:<painel>`` = olhar para o card.
# (tipo, ramo, nome, sequência, classes, família, nível)  nível: 1 interrompe · 2 fila · 3 absorve
_CLIMAX = {
    "2": "B5 C13 D6 bob 2500", "2_ado": "B16 C13 D6 bob 2500", "1": "B2 C10 1500", "0": "B1 C1 600",
    "-1": "B7 C9 1200", "-2": "B7 C9 P13 2000",
}
_CHEGA = "look:player 600 | B1 C1 P11 E2 700"
_PISCADINHA = "B4 C10 800 | B16 C10 D9 1200 | P9 B5 C6 1500"
_VOLTA = ("F1 C12 P13 1000", "B1 C10 800", "B4 C5 rubor 800", "F1 C10 400")
_CONTINUACAO = ("ignorado", "aplaudido")  # continuação de cena: não define o nível do tipo
_LINHAS_CENA: tuple = (
    *(("musica_comecou", r, "Música começou", f"{_CHEGA} | {c}", {_M}, "musica", 2)
      for r, c in _CLIMAX.items() if r not in ("-1", "-2")),
    # −1: põe o fone, dá a chance (``musica_nota_menos1_chance_s``, o diretor ajusta o passo 1) e tira
    ("musica_comecou", "-1", "Música começou (−1)", "look:player 600 | B1 C1 P11 E2 8000 | B7 C9 1200 | B1 C1 E3 500", {_M}, "musica", 2),
    ("musica_comecou", "-2", "Música começou (−2)", "look:player 600 | B7 C9 P13 2000", {_M}, "musica", 2),
    *(("faixa_trocou", r, "Faixa trocou", c, {_M}, "musica", 3) for r, c in _CLIMAX.items()),
    ("impaciente", None, "Três pulos", "B7 C9 1500 | F7 C9 1500 | B7 C4 1000", {_M}, "musica", 2),
    ("musica_parou", None, "Música parou", "B1 C1 P11 E3 1000 | B1 C1 iris:B1 800", {_M}, "musica_fim", 2),
    ("pedro_fala", "com_fone", "Pedro fala (tira o fone)", "B1 C1 E3 400 | B1 C1 iris:B1 600", {_E}, "pedro", 1),
    ("pedro_fala", "sem_fone", "Pedro fala", "B1 C1 iris:B1 600", {_E}, "pedro", 1),
    ("recoloca_fone", None, "Recoloca o fone", "B1 C1 P11 E2 700", {_M}, "fone", 3),
    ("jogo_abriu", None, "Cockpit", "B1 C10 P12 800", {_S}, "jogo", 2),
    # acordo-pj §2: susto e "você viu isso?" de frente (O1), sem a desconfiada para a parede (B7 C8)
    ("episodio", "cobranca", "Episódio de jogo", "look:fps B1 C1 600 | B9 C7 D2 ! 500 | O1 B7 C12 D2 1000", {_S, _COB}, "jogo", 2),
    ("episodio", "recuperou", "Recuperou", "look:fps B1 C1 600 | B4 C10 800 | O1 P12 B1 C5 600", {_S}, "jogo", 2),
    ("jogo_fechou", "limpo", "Relatório: limpo", "B4 C5 P12 1500", {_S, _VIT}, "jogo_fim", 2),
    ("jogo_fechou", "episodios", "Relatório: eu avisei", "B6 C1 800 | B4 C10 1800", {_S, _ZOE}, "jogo_fim", 2),
    ("jogo_fechou", "pedro_mal", "Relatório: desconfiada suave", "B7 C12 1200 | B1 C1 600", {_S}, "jogo_fim", 2),
    ("pedro_voltou", "cochilou", "Voltou: sobressalto e tsundere", "B9 C7 D5 500 | B2 C9 iris:B1 500 | B6 C9 D1 1500 | F1 C12 600", {_E, _VOL}, "pedro", 1),
    # volta orgulhosa (acordo-pj §2): braços cruzados → escapa o rubor → disfarce; 2ª volta < 1 h: curta
    ("pedro_voltou", "orgulhosa", "Voltou: sorriso que escapa", f"{_VOLTA[0]} | {_VOLTA[1]} | {_VOLTA[2]} | {_VOLTA[3]}", {_E, _VOL}, "pedro", 1),
    ("pedro_voltou", "orgulhosa_2", "Voltou de novo: sorriso curto", "B1 C10 600 | B4 C5 800", {_E, _VOL}, "pedro", 1),
    ("claude_terminou", None, "Claude terminou", "look:claude 400 | B1 C10 D9 1000", {_E}, "claude", 3),
    # truque (acordo-pj §2): 2 números alternados; o aceno P9 no fim é o "pode bater palma"
    ("truque", None, "Truque: piscadinha", _PISCADINHA, {_RARA}, "truque", 2),
    ("truque", "piscadinha", "Truque: piscadinha", _PISCADINHA, {_RARA}, "truque", 2),
    ("truque", "fone", "Truque: o fone", "P11 B1 C10 600 | E3 B16 C10 600 | E2 B5 C6 D9 tails 900 | P9 B4 C5 900", {_RARA}, "truque", 2),
    ("truque", "fone_inverso", "Truque: o fone (sem fone)", "P11 B1 C10 600 | E2 B16 C10 600 | E3 B5 C6 D9 tails 900 | P9 B4 C5 900", {_RARA}, "truque", 2),
    ("truque", "aplaudido", "Truque aplaudido", "B4 C6 rubor 1000", {_RARA}, "truque", 3),
    ("truque", "ignorado", "Truque ignorado", "F1 C12 800", {_ZOE}, "truque", 3),  # vira a cara, sem beicinho
    ("de_novo", None, "De novo?", "B7 C12 1000", {_ZOE}, "de_novo", 3),
)
CENAS: dict[tuple[str, str | None], Def] = {
    (tipo, ramo): Def(tipo, "cena", nome, _passos(seq), frozenset(cls), cooldown_s=1.0, variante=ramo,
        mood="focus" if tipo == "jogo_abriu" else "calm")
    for tipo, ramo, nome, seq, cls, _fam, _niv in _LINHAS_CENA
}
FAMILIA_CENA: dict[str, str] = {t: f for t, _r, _n, _s, _c, f, _v in _LINHAS_CENA}
NIVEL_CENA: dict[str, int] = {t: v for t, _r, _n, _s, _c, _f, v in _LINHAS_CENA if _r not in _CONTINUACAO}
SAIDA: tuple[Passo, ...] = _passos("B1 C1 200")  # saída de uma cena interrompida (spec §8)
# Fora de ``CENAS`` (que vai até 4 passos): volta com o Pedro fora ≥ ``passo_extra_fora_min`` (passo
# extra antes do disfarce) e a 3ª volta em < 1 h, que é só atenção dirigida (olhar nele), sem cena.
VOLTA_LONGA: Def = replace(
    CENAS[("pedro_voltou", "orgulhosa")], variante="orgulhosa_longa",
    passos=_passos(f"{_VOLTA[0]} | {_VOLTA[1]} | {_VOLTA[2]} | B5 C6 tails 700 | {_VOLTA[3]}"),
)
VOLTA_ATENCAO: tuple[Passo, ...] = _passos("O1 B1 C10 600")
