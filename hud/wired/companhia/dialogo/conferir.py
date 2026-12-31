"""Confere e percorre as cenas antes de irem para o HUD. Sem Qt.

``explorar`` anda por todos os caminhos de uma cena, em todos os contextos que mudam alguma coisa nela (jeito,
marcas citadas, limites de confiança e provocação), com as mesmas regras do motor. ``conferir`` soma a isso o
que só se vê olhando todas as falas juntas.
"""

from __future__ import annotations

import itertools
import re
import unicodedata
from collections.abc import Collection, Iterator
from dataclasses import dataclass, field

from .cena import (
    BALAO_MAX,
    CONFIANCA_INICIAL,
    CONFIANCA_MAX,
    FALA_MAX,
    GESTOS,
    MOMENTOS,
    MUDAS,
    OPCAO_MAX,
    PONTOS_MAX,
    SAIDAS,
    TODOS,
    Cena,
    Contexto,
    Fala,
    Problema,
    Saidas,
    limitar,
    melhores,
)

PASSOS = (4, 6)  # o tamanho de um caminho (o passo que só ``segue`` não conta)
COMECO_IGUAL = 4  # palavras
COMECO_PERTO, PERTO = 2, 40  # as 2 primeiras palavras não voltam nas 40 falas seguintes
FRASE_CURTA, CURTAS_MAX, CURTAS_DE = 3, 0.25, 20  # até 25% abrem com frase curta (a partir de 20 falas)
DESPEDE_DE = 6  # ela encerra em 1 de cada 6 cenas
CONTEXTOS_MAX = 1024


@dataclass
class Exploracao:
    caminhos: set[tuple[tuple[str, int], ...]] = field(default_factory=set)  # (passo, opção) até o fim
    falas: set[str] = field(default_factory=set)
    passos: set[str] = field(default_factory=set)
    becos: set[str] = field(default_factory=set)  # tem opções, mas houve contexto em que nenhuma aparecia
    iguais: set[tuple[str, str, str]] = field(default_factory=set)  # (passo, opção, opção): mesma resposta
    repetem: set[tuple[tuple[str, int], ...]] = field(default_factory=set)  # caminhos com fala repetida
    sem_marca: int = 0
    completa: bool = True  # False: contextos demais, só uma parte foi vista

    def tamanhos(self, cena: Cena) -> list[int]:
        def conta(passo: str) -> bool:
            return not any(o.segue for o in cena.passos[passo].opcoes)
        return [sum(conta(p) for p, _ in c) for c in self.caminhos]


def _palavras(texto: str) -> list[str]:
    plano = unicodedata.normalize("NFKD", texto.lower())
    return re.findall(r"[a-z0-9]+", "".join(c for c in plano if not unicodedata.combining(c)))


def _contextos(cena: Cena) -> Iterator[Contexto]:
    conds = [cena.pede, *(x.cond for p in cena.passos.values() for x in (*p.falas, *p.opcoes))]
    livres = sorted(set().union(*(c.marcas for c in conds)) - cena.pede.marcas)
    niveis = {"confianca": {CONFIANCA_INICIAL}, "provocacao": {0}}
    tetos = {"confianca": CONFIANCA_MAX, "provocacao": PONTOS_MAX}
    for campo, _, n in itertools.chain.from_iterable(c.limites for c in conds):
        niveis[campo] |= {limitar(n - 1, tetos[campo]), limitar(n, tetos[campo])}
    for tem in itertools.product((False, True), repeat=len(livres)):
        marcas = cena.pede.tem | {m for m, sim in zip(livres, tem, strict=True) if sim}
        for jeito, conf, prov in itertools.product(cena.jeitos, *map(sorted, niveis.values())):
            c = Contexto(jeito, frozenset(marcas), conf, prov)
            if cena.pede.vale(c):
                yield c


def tem_volta(cena: Cena) -> str | None:
    """Um passo que leva de volta a ele mesmo, ou None."""
    feitos: set[str] = set()

    def anda(nome: str, trilha: tuple[str, ...]) -> str | None:
        if nome in trilha:
            return nome
        if nome in feitos:
            return None
        achou = next((v for o in cena.passos[nome].opcoes if (v := anda(o.vai, (*trilha, nome)))), None)
        feitos.add(nome)
        return achou

    return next((v for nome in cena.passos if (v := anda(nome, ()))), None)


def explorar(cena: Cena) -> Exploracao:
    """Todos os caminhos. A cena não pode ter volta (``tem_volta``)."""
    x = Exploracao()
    proprias = {m for p in cena.passos.values() for o in p.opcoes for m in o.marcas}

    def anda(nome: str, c: Contexto, caminho: tuple[tuple[str, int], ...], ditas: frozenset[str],
             repete: bool, marcou: bool, primeira: bool) -> None:
        passo = cena.passos[nome]
        falas = {f.texto for f in melhores(passo.falas, c)}
        x.passos.add(nome)
        x.falas |= falas
        repete = repete or bool(falas & ditas)
        visiveis = [(i, o) for i, o in enumerate(passo.opcoes) if o.cond.vale(c)]
        if not visiveis:
            if passo.opcoes:
                x.becos.add(nome)
            fim = (*caminho, (nome, -1))
            x.caminhos.add(fim)
            if repete:
                x.repetem.add(fim)
            x.sem_marca += not marcou
            return
        depois = [(i, o, c.depois_de(o)) for i, o in visiveis]
        respostas = [{f.texto for f in melhores(cena.passos[o.vai].falas, d)} for _, o, d in depois]
        for (a, ra), (b, rb) in itertools.combinations(zip(visiveis, respostas, strict=True), 2):
            if primeira and ra & rb:  # com a marca da própria cena já dada (outra vez), não se cobra
                x.iguais.add((nome, a[1].texto, b[1].texto))
        for i, o, d in depois:
            anda(o.vai, d, (*caminho, (nome, i)), ditas | falas, repete, marcou or bool(o.marcas), primeira)

    contextos = list(itertools.islice(_contextos(cena), CONTEXTOS_MAX + 1))
    x.completa = len(contextos) <= CONTEXTOS_MAX
    for c in contextos[:CONTEXTOS_MAX]:
        anda(cena.comeco, c, (), frozenset(), False, False, not c.marcas & proprias)
    return x


def _sem_fala_para(falas: Collection[Fala], jeitos: Collection[str],
                   momentos: Collection[str] = ()) -> list[str]:
    """Os casos (jeito, e nas saídas o momento) sem uma fala que sirva sempre, sem depender de marca."""
    certas = [f.cond for f in falas if not (f.cond.tem or f.cond.nao_tem or f.cond.limites)]
    casos = [(j, frozenset({m} if m else ())) for j in jeitos for m in (momentos or ("",))]
    return [" ".join((j, *m)) for j, m in casos if not any(c.vale(Contexto(j, momento=m)) for c in certas)]


def _conferir_cena(cena: Cena) -> list[Problema]:
    out = []

    def erro(t: str) -> None:
        out.append(Problema("erro", cena.id, t))

    def aviso(t: str) -> None:
        out.append(Problema("aviso", cena.id, t))

    for p in cena.passos.values():
        for f in p.falas:
            if len(f.texto) > FALA_MAX:
                erro(f"[{p.nome}] fala com {len(f.texto)} letras (até {FALA_MAX}): {f.texto!r}")
            if f.gesto and f.gesto not in GESTOS:
                erro(f"[{p.nome}] não conheço o gesto {f.gesto!r}")
        for o in p.opcoes:
            if len(o.texto) > OPCAO_MAX:
                erro(f"[{p.nome}] opção com {len(o.texto)} letras (até {OPCAO_MAX}): {o.texto!r}")
        if falta := _sem_fala_para(p.falas, cena.jeitos):
            erro(f"[{p.nome}] sem fala garantida para {', '.join(falta)}: falta uma sem condição")
    for f in cena.convite:
        if len(f.texto) > BALAO_MAX:
            erro(f"convite com {len(f.texto)} letras (até {BALAO_MAX}): {f.texto!r}")
        if f.gesto and f.gesto not in GESTOS:
            erro(f"convite: não conheço o gesto {f.gesto!r}")
    if volta := tem_volta(cena):
        erro(f"[{volta}] volta para ele mesmo: os caminhos só andam para a frente")
        return out  # sem fim, não dá para percorrer
    x = explorar(cena)
    if not x.caminhos:
        erro("pede coisas que não dão certo juntas: nunca aparece")
        return out
    if not x.completa:
        aviso("condições demais para percorrer tudo: só uma parte foi conferida")
    else:
        for nome in cena.passos.keys() - x.passos:
            erro(f"[{nome}] ninguém chega nele")
        for f in {f.texto for p in cena.passos.values() if p.nome in x.passos for f in p.falas} - x.falas:
            aviso(f"fala que nunca sai: {f!r}")
    for nome in sorted(x.becos):
        erro(f"[{nome}] pode ficar sem nenhuma opção: deixe uma sem condição")
    for nome, a, b in sorted(x.iguais):
        erro(f"[{nome}] {a!r} e {b!r} recebem a mesma resposta")
    if not any(o.marcas for p in cena.passos.values() for o in p.opcoes):
        erro("não deixa nenhuma marca")
    elif x.sem_marca:
        aviso("tem caminho que não deixa marca")
    if x.repetem:
        aviso(f"{len(x.repetem)} caminhos ouvem a mesma fala duas vezes")
    tam = x.tamanhos(cena)
    if min(tam) < PASSOS[0] or max(tam) > PASSOS[1]:
        aviso(f"caminhos de {min(tam)} a {max(tam)} passos (o combinado é de {PASSOS[0]} a {PASSOS[1]})")
    return out


def _conferir_saidas(saidas: Saidas) -> list[Problema]:
    out = []

    def erro(t: str) -> None:
        out.append(Problema("erro", SAIDAS, t))

    for b in saidas.botoes:
        if len(b.texto) > OPCAO_MAX:
            erro(f"botão com {len(b.texto)} letras (até {OPCAO_MAX}): {b.texto!r}")
    for chave, falas in saidas.falas.items():
        teto = BALAO_MAX if chave == "convite" else FALA_MAX
        for f in falas:
            if len(f.texto) > teto:
                erro(f"{chave}: fala com {len(f.texto)} letras (até {teto}): {f.texto!r}")
            if f.gesto and f.gesto not in GESTOS:
                erro(f"{chave}: não conheço o gesto {f.gesto!r}")
            if chave in ("tchau", "agora_nao") and "?" in f.texto:
                erro(f"{chave}: despedida não pergunta nada: {f.texto!r}")
        momentos = MOMENTOS if chave in ("tchau", "agora_nao", "ignorou") else ()
        if falas and (falta := _sem_fala_para(falas, TODOS, momentos)):
            erro(f"{chave}: sem fala garantida para {', '.join(falta)}")
    return out


def _conferir_falas(cenas: Collection[Cena], saidas: Saidas) -> list[Problema]:
    """Fala repetida e jeito repetido de começar, olhando tudo na ordem dos arquivos."""
    out = []
    das_cenas = [(f"{c.id} [{p.nome}]", f.texto)
                 for c in cenas for p in c.passos.values() for f in p.falas]
    outras = [(f"{c.id} convite", f.texto) for c in cenas for f in c.convite]
    outras += [(f"{SAIDAS} {k}", f.texto) for k, fs in saidas.falas.items() if k not in MUDAS for f in fs]
    vistas: dict[tuple[str, ...], str] = {}
    comecos: dict[tuple[str, ...], str] = {}
    perto: dict[tuple[str, ...], tuple[int, str]] = {}
    for i, (onde, texto) in enumerate(das_cenas + outras):
        pal = tuple(_palavras(texto))
        if pal in vistas:
            out.append(Problema("erro", onde, f"fala repetida de {vistas[pal]}: {texto!r}"))
            continue
        vistas[pal] = onde
        longo, curto = pal[:COMECO_IGUAL], pal[:COMECO_PERTO]
        if len(longo) == COMECO_IGUAL and longo in comecos:
            out.append(Problema("aviso", onde, f"começa igual a {comecos[longo]}: {texto!r}"))
        elif len(curto) == COMECO_PERTO and curto in perto and i - perto[curto][0] <= PERTO:
            out.append(Problema("aviso", onde, f"abre com {' '.join(curto)!r}, como {perto[curto][1]}, "
                                               f"há {i - perto[curto][0]} falas"))
        comecos.setdefault(longo, onde)
        perto[curto] = (i, onde)
    curtas = sum(len(_palavras(re.split(r"[.!?…]", t, maxsplit=1)[0])) <= FRASE_CURTA for _, t in das_cenas)
    if len(das_cenas) >= CURTAS_DE and curtas > CURTAS_MAX * len(das_cenas):
        out.append(Problema("erro", "todas as cenas",
                            f"{curtas} de {len(das_cenas)} falas abrem com frase de até {FRASE_CURTA} "
                            f"palavras (o máximo é {CURTAS_MAX:.0%})"))
    return out


def conferir(cenas: Collection[Cena], saidas: Saidas) -> list[Problema]:
    out = [p for c in cenas for p in _conferir_cena(c)] + _conferir_saidas(saidas)
    dadas = {m for c in cenas for p in c.passos.values() for o in p.opcoes for m in o.marcas}
    for c in cenas:
        conds = [c.pede, *(f.cond for f in c.convite)]
        conds += [x.cond for p in c.passos.values() for x in (*p.falas, *p.opcoes)]
        out += [Problema("erro", c.id, f"pede a marca {m!r}, que ninguém dá")
                for m in sorted(set().union(*(k.marcas for k in conds)) - dadas)]
    for m in sorted({m for fs in saidas.falas.values() for f in fs for m in f.cond.marcas} - dadas):
        out.append(Problema("erro", SAIDAS, f"pede a marca {m!r}, que ninguém dá"))
    dela = [c.id for c in cenas if any(p.despede for p in c.passos.values())]
    if len(dela) > max(1, len(cenas) / DESPEDE_DE):
        out.append(Problema("aviso", "todas as cenas", f"ela encerra em {len(dela)} de {len(cenas)} "
                                                       f"(o combinado é 1 de cada {DESPEDE_DE})"))
    return out + _conferir_falas(cenas, saidas)


def simular(cenas: Collection[Cena]) -> list[str]:
    """Uma linha por cena e o total."""
    out = []
    vistas = escritas = caminhos = repetem = 0
    for c in cenas:
        if tem_volta(c):
            out.append(f"{c.id}: tem volta, não dá para percorrer")
            continue
        x = explorar(c)
        todas = {f.texto for p in c.passos.values() for f in p.falas}
        tam = x.tamanhos(c) or [0]
        out.append(f"{c.id}: {len(x.caminhos)} caminhos de {min(tam)} a {max(tam)} passos "
                   f"(média {sum(tam) / len(tam):.1f}); falas vistas {len(x.falas)} de {len(todas)}; "
                   f"{len(x.repetem)} caminhos repetem fala" + ("" if x.completa else " (só uma parte)"))
        vistas, escritas = vistas + len(x.falas), escritas + len(todas)
        caminhos, repetem = caminhos + len(x.caminhos), repetem + len(x.repetem)
    out.append(f"total: {len(cenas)} cenas, {caminhos} caminhos, falas vistas {vistas} de {escritas}, "
               f"{repetem} caminhos repetem fala")
    return out
