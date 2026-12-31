"""``PYTHONPATH=hud python -m wired.companhia.dialogo conferir | simular | jogar``.

O uso está em ``persona/cenas/README.md``. Nada aqui toca no vínculo de verdade.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

from .cena import CONFIANCA_INICIAL, PASTA, TODOS, Cena, carregar, carregar_saidas
from .conferir import conferir, simular
from .escolha import conversar
from .motor import Conversa
from .vinculo import Vinculo


def _jogar(cenas: dict[str, Cena], saidas, id_: str | None, jeito: str | None, marcas: list[str],
           estado: Path | None) -> int:
    with tempfile.TemporaryDirectory(prefix="condessa-jogar-") as tmp:
        v = Vinculo(estado or Path(tmp) / "vinculo.json")
        v.marcas |= dict.fromkeys(marcas, v.agora())
        if jeito:
            v._jeito = jeito
        if id_ and id_ not in cenas:
            print(f"não achei a cena {id_!r}")
            return 1
        conversa = Conversa(cenas[id_], v, saidas=saidas) if id_ else conversar(cenas.values(), v, saidas)
        if conversa is None:
            print("nenhuma cena serve agora")
            return 1
        tela = conversa.abrir()
        print(f"({conversa.cena.id}, jeito {tela.jeito or 'normal'}; vazio fecha a caixa)")
        while tela:
            print(f"\nCondessa{f' ({tela.gesto})' if tela.gesto else ''}: {tela.texto or '...'}")
            if not conversa.aberta:
                break
            for i, o in enumerate(tela.opcoes, 1):
                print(f"  {i}. {o}")
            try:
                r = input("> ").strip()
            except EOFError:
                r = ""
            if not r:
                tela = conversa.sair("fechou")
            elif r.isdecimal():
                tela = conversa.escolher(int(r) - 1)
        pontos = ", ".join(f"{k} {n:.0f}" for k, n in v.pesos().items() if n >= 0.5) or "nenhum"
        print(f"\nconfiança {v.confianca - CONFIANCA_INICIAL:+d}, provocação {v.provocacao}, "
              f"jeitos: {pontos}, marcas: {', '.join(v.marcas) or 'nenhuma'}")
        v.gravar_agora()
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m wired.companhia.dialogo",
                                 description="As cenas da Condessa.")
    ap.add_argument("--pasta", type=Path, default=PASTA, help="onde estão as cenas")
    sub = ap.add_subparsers(dest="acao", required=True)
    c = sub.add_parser("conferir", help="acha os defeitos de todas as cenas")
    c.add_argument("--estrito", action="store_true", help="aviso também reprova")
    sub.add_parser("simular", help="percorre todos os caminhos")
    j = sub.add_parser("jogar", help="joga uma cena aqui no terminal (sem tocar no vínculo de verdade)")
    j.add_argument("cena", nargs="?", help="o id; sem ele, a que ela escolheria")
    j.add_argument("--jeito", choices=TODOS)
    j.add_argument("--marca", action="append", default=[], help="começa com esta marca (pode repetir)")
    j.add_argument("--estado", type=Path, help="guarda o vínculo neste arquivo, para jogar várias seguidas")
    a = ap.parse_args(argv)

    cenas, problemas = carregar(a.pasta)
    saidas, das_saidas = carregar_saidas(a.pasta)
    problemas += das_saidas
    if a.acao == "conferir":
        problemas += conferir(cenas.values(), saidas)
        print(*problemas, sep="\n", end="\n" if problemas else "")
        erros = sum(p.nivel == "erro" for p in problemas)
        print(f"{len(cenas)} cenas, {erros} erros, {len(problemas) - erros} avisos")
        return int(bool(problemas if a.estrito else erros))
    for p in problemas:
        print(p, file=sys.stderr)
    if a.acao == "simular":
        print(*simular(cenas.values()), sep="\n")
        return 0
    return _jogar(cenas, saidas, a.cena, a.jeito, a.marca, a.estado)


if __name__ == "__main__":
    sys.exit(main())
