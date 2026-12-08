"""Confere os tempos das animações com ``wired/anim_nucleo.conferir``.

Guia: ``specs/condessa-pets/NUCLEO-ANIMACAO.md`` (#conferencia).

Uso:

    # as tags de uma ou mais folhas do Aseprite (json-array ou json-hash)
    .venv/bin/python hud/tools/anim_check.py hud/images/condessa/condessa-sheet.json [--tag pulinho]

    # um tiro planejado, antes de existir arte (durações em ms e, se quiser, os papéis)
    .venv/bin/python hud/tools/anim_check.py --duracoes 160,40,80,80,120,40 \\
        --papeis preparo,smear,impacto,segue,volta,overshoot

Na folha, ``meta.magi.animacao`` (opcional) diz o que é ciclo e os papéis de cada tag:

    "magi": {"animacao": {"ciclos": ["andar"], "papeis": {"pulinho": ["preparo", "smear", ...]}}}

Sem isso, é ciclo a tag em ``CICLOS``, a que começa com ``CICLO_PREFIXOS`` ou a de direção ``pingpong``.
Sai com 1 se houver erro.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wired import anim_nucleo as an  # noqa: E402

CICLOS = {"andar", "bocas", "falar", "respirar", "parado"}
CICLO_PREFIXOS = ("idle", "dormindo")


def _tags(json_path: Path) -> list[tuple[str, list[int], bool, list[str] | None]]:
    d = json.loads(json_path.read_text(encoding="utf-8"))
    frames = d["frames"]
    if isinstance(frames, dict):
        frames = list(frames.values())
    meta = d.get("meta", {})
    anim = meta.get("magi", {}).get("animacao", {})
    ciclos = set(anim.get("ciclos", [])) | CICLOS
    papeis = anim.get("papeis", {})
    out = []
    for t in meta.get("frameTags", []):
        durs = [int(frames[i].get("duration", 100)) for i in range(int(t["from"]), int(t["to"]) + 1)]
        nome = t["name"]
        ciclo = nome in ciclos or nome.startswith(CICLO_PREFIXOS) or t.get("direction") == "pingpong"
        out.append((nome, durs, ciclo, papeis.get(nome)))
    return out


def _relatar(nome: str, durs: list[int], ciclo: bool, papeis: list[str] | None) -> int:
    avisos = an.conferir(durs, ciclo=ciclo, papeis=papeis)
    tipo = "ciclo" if ciclo else "tiro"
    total = sum(durs)
    print(f"{nome:<18} {tipo:<5} {len(durs):>3} q  {total:>5} ms  {durs}")
    if papeis:
        print(f"{'':<18} papéis: {papeis}")
    for a in avisos:
        print(f"{'':<18} {a}")
    return len(an.erros(avisos))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folhas", nargs="*", type=Path)
    ap.add_argument("--tag", action="append", help="só estas tags (pode repetir)")
    ap.add_argument("--duracoes", help="tiro planejado: ms separados por vírgula")
    ap.add_argument("--papeis", help="papéis do tiro planejado, separados por vírgula")
    ap.add_argument("--ciclo", action="store_true", help="o tiro planejado é um ciclo")
    a = ap.parse_args(argv)
    n_erros = 0
    if a.duracoes:
        durs = [int(x) for x in a.duracoes.split(",") if x.strip()]
        papeis = [x.strip() for x in a.papeis.split(",")] if a.papeis else None
        n_erros += _relatar("planejado", durs, a.ciclo, papeis)
    for f in a.folhas:
        print(f"== {f}")
        for nome, durs, ciclo, papeis in _tags(f):
            if a.tag and nome not in a.tag:
                continue
            n_erros += _relatar(nome, durs, ciclo, papeis)
    if not a.duracoes and not a.folhas:
        ap.print_help()
        return 2
    print(f"\n{n_erros} erro(s)")
    return 1 if n_erros else 0


if __name__ == "__main__":
    raise SystemExit(main())
