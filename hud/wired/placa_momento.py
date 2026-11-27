"""O texto da placa de madeira do santuário (I6): o momento dela em caixa alta pt-BR. Sem Qt.

A tela do santuário (T2/T3) desenha o texto na placa (``santuario_pontos.PLACA``) em MAGI Pixel; aqui só sai
o dado, a chave ``momento`` de ``dados_placa``, tirado de onde o ``main_screen`` já tira o estado e o
momento (``Snapshot.chip`` ou ``Snapshot.magui_state`` e ``Snapshot.momento``, ver ``_g_talk``).

Prioridade: a fase da conversa (falando, pensando, ouvindo) ganha; depois ela dormindo/cochilando (o estado
comum ``condessa_estado``, se a tela passar); depois o momento da vida (``vida.Momento``) com os nomes do
medidor (``main_screen.MOMENTO_NOME``: ``jogando`` = "PILOTANDO"); sem nada, a placa fica vazia.
"""

from __future__ import annotations

#: estado (fase do turno, ``Snapshot.chip``/``magui_state``, ou o estado comum dela) → texto da placa
ESTADO_PLACA = {"speaking": "FALANDO", "thinking": "PENSANDO", "listening": "OUVINDO",
                "dormindo": "DORMINDO", "cochilando": "DORMINDO"}

#: ``vida.Momento`` → texto da placa (os nomes de ``main_screen.MOMENTO_NOME`` em caixa alta)
MOMENTO_PLACA = {"conversa": "CONVERSA", "alerta": "ALERTA", "jogando": "PILOTANDO", "esperando": "ESPERANDO",
                 "no_flow": "NO FLOW", "trabalhando_junto": "TRABALHANDO JUNTO", "estudando": "ESTUDANDO",
                 "curtindo": "CURTINDO", "aturando": "ATURANDO", "ouvindo": "OUVINDO",
                 "pedro_sumiu": "PEDRO SUMIU", "tedio": "TÉDIO", "a_toa": "À TOA"}


def momento_placa(estado: str | None, momento: str | None) -> str:
    """O texto da placa: o ``estado`` (``ESTADO_PLACA``) se ele tem nome, senão o ``momento``
    (``MOMENTO_PLACA``, ou o próprio nome em caixa alta), senão vazio."""
    if estado is not None and str(estado) in ESTADO_PLACA:
        return ESTADO_PLACA[str(estado)]
    if not momento:
        return ""
    m = str(momento)
    return MOMENTO_PLACA.get(m, m.replace("_", " ").upper())


def dados_placa(snap, condessa: str | None = None) -> dict[str, str]:
    """Os dados da placa a partir do ``Snapshot`` do HUD: ``{"momento": …}``. ``condessa`` = o estado comum
    dela (``"acordada"``/``"cochilando"``/``"dormindo"``), que vale fora da conversa."""
    estado = getattr(snap, "chip", None) or getattr(snap, "magui_state", None)
    if estado not in ESTADO_PLACA and condessa in ESTADO_PLACA:
        estado = condessa
    return {"momento": momento_placa(estado, getattr(snap, "momento", None))}


__all__ = ["ESTADO_PLACA", "MOMENTO_PLACA", "dados_placa", "momento_placa"]
