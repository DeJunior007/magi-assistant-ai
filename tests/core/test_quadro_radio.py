"""A manchete do quadro da Rádio Ayanami: o núcleo manda, e o HUD que reabre recebe a última."""

from __future__ import annotations

import asyncio
import json

from magi.common.contracts import RADIO_SOURCE, CardLevel, CardMsg
from magi.common.events import decode_hud, encode_hud_line
from magi.core.assemble import _quadro_loop
from magi.core.hud_client import HudServer

CARD = CardMsg(CardLevel.LINK, "Dan Da Dan volta em julho", "https://x", source=RADIO_SOURCE,
               at=1_798_700_000)


def test_a_hora_vai_e_volta():
    assert decode_hud(encode_hud_line(CARD)) == CARD
    assert "at" not in CardMsg(CardLevel.ALTA, "T").to_dict()


async def test_hud_que_reabre_recebe_a_ultima_manchete(tmp_path):
    srv = HudServer(tmp_path / "hud.sock")
    await srv.start()
    try:
        await srv.send(CardMsg(CardLevel.ALTA, "SSD cheio"))  # aviso: não volta
        await srv.send(CardMsg(CardLevel.LINK, "Sem hora", source=RADIO_SOURCE))
        r, w = await asyncio.open_unix_connection(str(srv.path))
        d = json.loads(await asyncio.wait_for(r.readline(), 2))
        assert d["title"] == "Sem hora" and d["at"] > 0  # a hora em que o núcleo mandou
        w.close()
    finally:
        await srv.stop()


async def test_o_laco_so_manda_quando_muda_e_aguenta_erro():
    saida, mandou = [CARD, CARD, None, RuntimeError("banco")], []

    class Q:
        async def manchete(self):
            if not saida:
                raise asyncio.CancelledError
            x = saida.pop(0)
            if isinstance(x, Exception):
                raise x
            return x

    class Hud:
        async def send(self, msg):
            mandou.append(msg)

    try:
        await _quadro_loop(Q(), Hud(), cada_s=0)
    except asyncio.CancelledError:
        pass
    assert mandou == [CARD]
