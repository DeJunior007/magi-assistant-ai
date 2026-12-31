"""Confere as falas escritas e mostra quanto dura o estoque. Na raiz do repositório:

    python -m hud.wired.companhia.falas conferir [lote.toml ...]
    python -m hud.wired.companhia.falas estoque --estado ~/.local/state/magi/condessa-baralho.json \\
        --registro ~/.local/state/magi/condessa-teto-registro.jsonl

``conferir`` lê a pasta inteira (o lote novo não pode repetir o antigo) e, com arquivos, só mostra o que é
deles. Erro reprova (sai com 1); aviso é de ritmo e não reprova.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import NamedTuple

from .baralho import DESCANSO_S, Baralho, ler_arquivo, limpar
from .teto import ler_registro

PASTA = Path(__file__).resolve().parents[3] / "persona" / "falas"
LONGA = 70  # letras no balão, com os campos preenchidos
PARECIDA = 0.7  # palavras em comum sobre o total das duas (Jaccard)
CURTAS_PCT = 25  # do lote, abrindo com frase de até 3 palavras
JANELA = 40  # começo de 2 palavras repetido dentro disso cansa
COMECO_MAX, COMECO_PCT = 4, 1  # o mesmo começo de 2 palavras: até 4 falas ou 1% do total
# Campos que quem chama sabe preencher, com um exemplo comprido (mede o balão). Campo novo entra aqui.
CAMPOS = {
    "agentes": 12, "artist": "Hitsujibungaku", "assunto": "a reunião de terça", "bateria": 15, "chuva": 100,
    "commits": 12, "cpu": 100, "dia": "segunda-feira", "disco": 100, "fps": 144, "fps_min": 100, "gb": "12,5",
    "hora": "21h45", "horas": 400, "horas_codigo": 12, "horas_jogo": 12, "kwh": "~10,8", "mb": 120,
    "meses": 12, "minutos": 120, "nivel": 10, "pendencia": "a caixa de fala", "pendencias": 13,
    "projeto": "um projeto", "projetos": 12, "prontos": 12, "segundos": 119, "semanas": 12, "temp": 100,
    "travadas": 12, "watts": "~450",
}
CLICHES = ("posso ajudar", "posso te ajudar", "estou aqui para", "tô aqui para", "tô aqui pra",
           "fico feliz em", "espero que", "com certeza", "não hesite", "ótima pergunta", "boa pergunta",
           "à disposição", "conte comigo", "sem problemas", "lembre-se", "como assistente", "não se preocupe",
           "claro!")
_CLICHES = tuple(f" {limpar(c)} " for c in CLICHES if c != "claro!")
_NUMERO = re.compile(
    r"\d|\b(?:dois|duas|tres|quatro|cinco|seis|sete|oito|nove|dez|onze|doze|treze|catorze|quinze|vinte|trinta"
    r"|quarenta|cinquenta|sessenta|setenta|oitenta|noventa|cem|(?<!por )cento|duzent[oa]s|trezent[oa]s"
    r"|quatrocent[oa]s|quinhent[oa]s|mil|terceir[oa]|quarta|quint[oa]|decim[oa]|vigesim[oa])\b")


class Fala(NamedTuple):
    arquivo: str
    chave: str
    variante: str
    marca: str
    texto: str
    campos: list[str]
    curta: bool
    numeros: bool  # a variante pode ter número escrito

    @property
    def onde(self) -> str:
        return f"{self.arquivo} [{self.chave}] {self.variante}: {self.texto}"


def ler(pasta: Path) -> tuple[list[Fala], list[tuple[str, str]]]:
    falas, problemas = [], []
    for arq in sorted(pasta.glob("*.toml")):
        chaves, ruins = ler_arquivo(arq)
        problemas += [(arq.name, r) for r in ruins]
        for chave, bolo in chaves.items():
            for variante, cartas in bolo["v"].items():
                falas += [Fala(arq.name, chave, variante, c[0], c[1], c[4], c[6], variante in bolo["numeros"])
                          for c in cartas]
    return falas, problemas


def parecidas(falas: list[Fala], limite: float = PARECIDA) -> list[tuple[Fala, Fala, float]]:
    """Pares com palavras demais em comum. Só compara quem divide uma palavra rara (são 10 mil falas)."""
    sacos = [frozenset(limpar(f.texto).split()) for f in falas]
    vezes = Counter(p for s in sacos for p in s)
    indice: dict[str, list[int]] = defaultdict(list)
    pares = []
    for i, saco in enumerate(sacos):
        raras = sorted(saco, key=lambda p: (vezes[p], p))[:len(saco) - math.ceil(limite * len(saco)) + 1]
        for j in {j for p in raras for j in indice[p]}:
            igual = len(saco & sacos[j]) / len(saco | sacos[j])
            if igual >= limite and falas[i].marca != falas[j].marca:
                pares.append((falas[j], falas[i], igual))
        for p in raras:
            indice[p].append(i)
    return pares


def _erros_da_fala(f: Fala):
    fora = [c for c in f.campos if c not in CAMPOS]
    if fora:
        yield f"campo desconhecido {fora}"
    else:
        n = len(f.texto.format(**CAMPOS))
        if n > LONGA:
            yield f"longa ({n} letras, até {LONGA})"
    if "—" in f.texto or "–" in f.texto:
        yield "travessão"
    limpa = limpar(f.texto)
    cliche = next((c.strip() for c in _CLICHES if c in f" {limpa} "), None)
    if cliche or f.texto.lower().startswith("claro!"):
        yield f"clichê de assistente ({cliche or 'claro!'})"
    if not f.numeros and _NUMERO.search(limpar(re.sub(r"\{.*?\}", " ", f.texto))):
        yield "número escrito (vira campo, ou a variante entra em numeros)"


def conferir(pasta: Path = PASTA, lote: set[str] | None = None) -> tuple[list[str], list[str]]:
    """(erros, avisos). ``lote``: só o que envolve estes arquivos."""
    falas, problemas = ler(pasta)
    do_lote = [f for f in falas if lote is None or f.arquivo in lote]
    erros = [p for arq, p in problemas if lote is None or arq in lote]
    erros += [f"{e}: {f.onde}" for f in do_lote for e in _erros_da_fala(f)]

    vistas: dict[str, Fala] = {}
    for f in falas:
        antes = vistas.setdefault(f.marca, f)
        if antes is not f and (lote is None or {f.arquivo, antes.arquivo} & lote):
            erros.append(f"repetida: {f.onde}  =  {antes.onde}")
    erros += [f"quase igual ({p:.0%}): {b.onde}  ~  {a.onde}" for a, b, p in parecidas(falas)
              if lote is None or {a.arquivo, b.arquivo} & lote]

    def comeco(f: Fala) -> str:
        return " ".join(limpar(f.texto).split()[:2])

    maximo = max(COMECO_MAX, len(falas) * COMECO_PCT // 100)
    no_lote = {comeco(f) for f in do_lote}
    avisos = [f"começo demais: {n} falas abrem com “{c}” (até {maximo})"
              for c, n in Counter(map(comeco, falas)).items() if n > maximo and c in no_lote]
    if do_lote:
        pct = 100 * sum(f.curta for f in do_lote) / len(do_lote)
        if pct > CURTAS_PCT:
            avisos.append(f"ritmo: {pct:.0f}% do lote abre com frase de até 3 palavras "
                          f"(o bom é até {CURTAS_PCT}%)")
    ultimo: dict[str, int] = {}
    for i, f in enumerate(do_lote):
        c = comeco(f)
        if i - ultimo.get(c, -JANELA - 1) <= JANELA:
            avisos.append(f"começo repetido em menos de {JANELA} falas (“{c}”): {f.onde}")
        ultimo[c] = i
    return erros, avisos


def estoque(baralho: Baralho, registro: list[dict]) -> list[tuple[str, str, int, int, float, float | None]]:
    """(chave, nome, falas, livres, por dia, dias que dura), a que acaba antes primeiro. O ritmo é a média do
    registro (no mínimo 1 dia). Sem uso, a duração é ``None``; ``inf`` = as falas voltam do descanso antes de
    acabar."""
    ts = [x["t"] for x in registro]
    dias = max(1.0, (max(ts) - min(ts)) / 86400.0) if ts else 1.0
    saiu = Counter(str(x.get("id", "")).rpartition(".")[0] for x in registro if x.get("saiu") is True)
    linhas = []
    for chave, (nome, total, livres) in baralho.estoque().items():
        ritmo = saiu[chave] / dias
        dura = None if not ritmo else math.inf if total / ritmo >= DESCANSO_S / 86400 else livres / ritmo
        linhas.append((chave, nome, total, livres, ritmo, dura))
    return sorted(linhas, key=lambda x: (x[5] is None, x[5] or 0.0, x[2], x[0]))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="falas", description="As falas da Condessa.")
    ap.add_argument("--pasta", type=Path, default=PASTA)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("conferir", help="acusa fala longa, repetida, parecida, fora do tom")
    c.add_argument("lote", nargs="*", type=Path, help="só estes arquivos (comparados com todos)")
    e = sub.add_parser("estoque", help="quantos dias cada chave dura no ritmo do registro")
    e.add_argument("--estado", type=Path, required=True)
    e.add_argument("--registro", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.cmd == "conferir":
        lote = {p.name for p in a.lote} or None
        faltam = [n for n in lote or () if not (a.pasta / n).exists()]
        erros, avisos = conferir(a.pasta, lote)
        erros += [f"não achei {n} em {a.pasta}" for n in faltam]
        for x in [f"ERRO  {x}" for x in erros] + [f"aviso {x}" for x in avisos]:
            print(x)
        print(f"{len(ler(a.pasta)[0])} falas na pasta, {len(erros)} erros, {len(avisos)} avisos")
        return 1 if erros else 0
    print(f"{'chave':<14}{'falas':>6}{'livres':>7}{'por dia':>9}{'dura':>9}  nome")
    baralho = Baralho(a.pasta, a.estado)
    for chave, nome, total, livres, ritmo, dura in estoque(baralho, ler_registro(a.registro)):
        prazo = "sem uso" if dura is None else "gira" if dura == math.inf else f"{dura:.0f} d"
        print(f"{chave:<14}{total:>6}{livres:>7}{ritmo:>9.2f}{prazo:>9}  {nome}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
