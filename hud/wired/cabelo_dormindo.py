"""O cabelo dela ao vento enquanto dorme sentada junto à fogueira (Pedro aprovou em 2026-12-08: "igual
ao 02").

A folha ``images/condessa/fogueira/cabelo-dormindo-sheet.{png,json}`` traz o loop ``dormindo-sentada``
redesenhado: só o cabelo vem da arte da IA (nas 6 cores exatas da rampa ``cabelo``, que o recolor das roupas
reconhece); o corpo, a respiração e os Zz são os dos quadros originais, pixel a pixel. São 5,6 s, como o loop
original, com o cabelo a 12,5 fps. Cada quadro do json diz de que quadro do loop original ele saiu
(``origem``, 0..40): o ``QuadroM`` novo leva esse quadro em ``origem``, e a âncora dos acessórios e as
máscaras da frente saem dele.

``instalar(m)`` troca, no ``Montador`` do ator, a tag ``fogueira:dormindo-sentada`` pela nova e põe um
dissolve pontilhado curto (``folhas.ponte``: cada pixel é de um dos dois quadros, nenhuma cor nova, nada
deformado) só nas bordas do loop, onde o cabelo original encontra o da IA:

- ``fogueira:adormecer-sentada`` termina no último quadro dela e dissolve até o 1º do loop novo;
- ``fogueira:acordar`` começa dissolvendo do 1º quadro do loop novo (é no lugar dele que o acordar entra)
  até o 1º quadro dele.

Sem a folha (ou sem as tags da fogueira) nada muda.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from .folhas import Montador, QuadroM, ponte

log = logging.getLogger(__name__)

ARQUIVO = "cabelo-dormindo-sheet.json"
LOOP, ENTRA, SAI = "fogueira:dormindo-sentada", "fogueira:adormecer-sentada", "fogueira:acordar"
PONTE_PASSOS, PONTE_MS = 3, 80  # o dissolve das bordas: 3 × 80 ms (como as pontes do terreno e do chá)


def quadros(m: Montador) -> list[QuadroM] | None:
    """Os quadros do loop novo (``None`` sem a folha); ``ValueError`` se ela não casa com o loop original."""
    velho = m.tag(LOOP)
    if not velho or not velho[0].img:
        return None
    p = Path(velho[0].img).with_name(ARQUIVO)
    if not p.exists():
        return None
    d = json.loads(p.read_text(encoding="utf-8"))
    img = str(p.with_name(d["meta"]["image"]))
    out = []
    for f in d["frames"]:
        o = velho[int(f["origem"])]
        fr = f["frame"]
        if (fr["w"], fr["h"]) != (o.w, o.h) or tuple(f["ref"]) != o.ref or o.espelho \
                or o.mistura is not None:
            raise ValueError(f"{ARQUIVO}: o quadro {len(out)} não casa com o {f['origem']} do loop original")
        out.append(QuadroM(fr["x"], fr["y"], fr["w"], fr["h"], int(f["duration"]), img=img, ref=o.ref,
                           origem=o))
    if sum(q.dur for q in out) != sum(q.dur for q in velho):
        raise ValueError(f"{ARQUIVO}: o loop novo não dura o mesmo que o original")
    return out


def instalar(m: Montador) -> bool:
    """Põe o loop novo e as pontes das bordas no ``Montador``; ``True`` se pôs."""
    if not all(t in m.tags for t in (LOOP, ENTRA, SAI)):
        return False
    try:
        novos = quadros(m)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
        log.warning("cabelo dormindo ilegível (%s): fica o loop original", e)
        return False
    if not novos:
        return False
    entra, sai = m.tag(ENTRA), m.tag(SAI)
    m.add_tag(LOOP, novos)
    m.add_tag(ENTRA, entra + ponte(entra[-1], novos[0], PONTE_PASSOS, PONTE_MS))
    m.add_tag(SAI, ponte(novos[0], sai[0], PONTE_PASSOS, PONTE_MS) + sai)
    return True


__all__ = ["ARQUIVO", "ENTRA", "LOOP", "PONTE_MS", "PONTE_PASSOS", "SAI", "instalar", "quadros"]
