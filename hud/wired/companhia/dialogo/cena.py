"""A cena: o formato escrito à mão em ``persona/cenas/*.toml`` e o carregador. Sem Qt.

O formato está explicado, com exemplo, em ``persona/cenas/README.md``. Em resumo: um arquivo por cena, uma
tabela por passo (a primeira é o começo), e três coisas que cabem na própria linha:

- ``[condição]`` na frente de uma fala ou opção;
- ``@gesto`` no fim de uma fala;
- ``-> passo +efeito #marca`` no fim de uma opção.

``carregar`` nunca levanta: a cena com defeito fica de fora e o defeito volta na lista (quem escreve vê
tudo de uma vez no ``conferir``; o HUD segue com as outras).
"""

from __future__ import annotations

import random
import re
import tomllib
from collections.abc import Collection, Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path

PASTA = Path(__file__).resolve().parents[4] / "persona" / "cenas"
SAIDAS = "saidas.toml"  # as falas fora de cena; não é uma cena

JEITOS = ("rainha", "experimento", "trilha")
NORMAL = "normal"  # nenhum dos três: ela de sempre
TODOS = (NORMAL, *JEITOS)
MOMENTOS = ("comeco", "meio", "fim")  # onde ele estava quando saiu
TAMANHOS = ("curta", "longa")  # quantas trocas houve
MEDIDAS = ("confianca", "provocacao")
MOTIVOS = ("tchau", "agora_nao", "fechou", "ignorou", "interrompida")

CONFIANCA_MAX = 100
CONFIANCA_INICIAL = 50
PONTOS_MAX = 8  # o teto da provocação e de cada jeito
FALA_MAX = 110
OPCAO_MAX = 40
BALAO_MAX = 70
OPCOES_MAX = 3
SEGUE = "..."  # o texto do botão de um passo que só continua

GESTOS = frozenset(
    "acenar orgulhosa pulinho happy confused alert thinking listening emburrada rindo envergonhada bocejo "
    "piscadinha pensando brava surpresa triste olhar virar desvirar pc parapeito fogueira casa digitar "
    "onigiri cha sentar cochilar deitar".split())

_NOME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_COND = re.compile(r"\[([^\]]*)\]\s*")
_GESTO = re.compile(r"(?:^|\s+)@(\S+)$")
_LIMITE = re.compile(r"(\w+)(>=|<)(\d+)")
_EFEITO = re.compile(r"([+-]+)(\w+)")


@dataclass(frozen=True)
class Contexto:
    """O que uma condição enxerga."""

    jeito: str = NORMAL
    marcas: frozenset[str] = frozenset()
    confianca: int = CONFIANCA_INICIAL
    provocacao: int = 0
    momento: frozenset[str] = frozenset()

    def depois_de(self, opcao: Opcao) -> Contexto:
        ef = dict(opcao.efeitos)
        return replace(self, marcas=self.marcas | set(opcao.marcas),
                       confianca=limitar(self.confianca + ef.get("confianca", 0), CONFIANCA_MAX),
                       provocacao=limitar(self.provocacao + ef.get("provocacao", 0), PONTOS_MAX))


@dataclass(frozen=True)
class Cond:
    """``[rainha trilha sabe-da-coroa !riu confianca>=60]``: jeitos (e momentos) valem um **ou** outro; o
    resto vale tudo junto."""

    jeitos: frozenset[str] = frozenset()
    momentos: frozenset[str] = frozenset()
    tem: frozenset[str] = frozenset()  # marcas e, nas saídas, curta/longa
    nao_tem: frozenset[str] = frozenset()
    limites: tuple[tuple[str, str, int], ...] = ()

    def vale(self, c: Contexto) -> bool:
        tudo = c.marcas | c.momento
        return ((not self.jeitos or c.jeito in self.jeitos)
                and (not self.momentos or bool(self.momentos & c.momento))
                and self.tem <= tudo and not self.nao_tem & tudo
                and all((getattr(c, campo) >= n) == (op == ">=") for campo, op, n in self.limites))

    @property
    def peso(self) -> int:
        """Quanto mais específica, mais vale: entre as falas que servem, ganha a de maior peso."""
        return sum(map(len, (self.tem, self.nao_tem, self.limites))) + bool(self.jeitos) + bool(self.momentos)

    @property
    def marcas(self) -> frozenset[str]:
        return (self.tem | self.nao_tem) - set(TAMANHOS)


@dataclass(frozen=True)
class Fala:
    texto: str
    gesto: str | None = None
    cond: Cond = Cond()


@dataclass(frozen=True)
class Opcao:
    texto: str
    vai: str  # o próximo passo; nos botões de saída, o motivo
    cond: Cond = Cond()
    efeitos: tuple[tuple[str, int], ...] = ()  # confianca, provocacao e no máximo um jeito
    marcas: tuple[str, ...] = ()
    segue: bool = False  # o "..." de quem só continua: não conta como resposta dele


@dataclass(frozen=True)
class Passo:
    nome: str
    falas: tuple[Fala, ...]
    opcoes: tuple[Opcao, ...] = ()  # vazio: a cena acaba aqui
    despede: bool = False  # acaba com ela se despedindo: fecha sem ele precisar dar tchau


@dataclass(frozen=True)
class Cena:
    id: str
    passos: dict[str, Passo]  # na ordem do arquivo; o primeiro é o começo
    jeitos: tuple[str, ...] = TODOS
    pede: Cond = Cond()
    depois: int = 0  # dias desde a última conversa
    hora: tuple[int, int] | None = None
    repete: int | None = None  # dias; None = nunca
    convite: tuple[Fala, ...] = ()

    @property
    def comeco(self) -> str:
        return next(iter(self.passos))


@dataclass(frozen=True)
class Problema:
    nivel: str  # "erro" (não pode ir para o HUD) ou "aviso"
    onde: str
    texto: str

    def __str__(self) -> str:
        return f"{self.nivel}: {self.onde}: {self.texto}"


#: o que garante a saída mesmo sem o ``saidas.toml``
BOTAO = Opcao("Tchau", "tchau")
RESERVA: dict[str, tuple[Fala, ...]] = {
    "tchau": (Fala("Até mais.", "acenar"),),
    "agora_nao": (Fala("Tá bom.", "acenar"),),
    "ignorou": (Fala("", "sentar"),),
    "fechou": (),
    "interrompida": (),
    "volta": (Fala("A gente parou no meio. Por onde vai?"),),
    "convite": (Fala("Tenho uma coisa pra contar."),),
}
MUDAS = ("ignorou", "fechou", "interrompida")  # só gesto: ela não fala


@dataclass(frozen=True)
class Saidas:
    """As falas de fora das cenas (``saidas.toml``): os botões de saída, as despedidas e os convites."""

    botoes: tuple[Opcao, ...] = (BOTAO,)
    falas: dict[str, tuple[Fala, ...]] = field(default_factory=lambda: dict(RESERVA))


def limitar[N: (int, float)](n: N, teto: int) -> N:
    return max(0, min(teto, n))


def melhores(falas: Iterable[Fala], c: Contexto) -> list[Fala]:
    """As falas que servem no contexto e empatam na mais específica."""
    servem = [f for f in falas if f.cond.vale(c)]
    topo = max((f.cond.peso for f in servem), default=0)
    return [f for f in servem if f.cond.peso == topo]


def escolher_fala(falas: Iterable[Fala], c: Contexto, rng: random.Random,
                  evitar: Collection[str] = ()) -> Fala | None:
    """Uma das ``melhores``, fugindo das ditas há pouco enquanto houver outra que sirva."""
    servem = [f for f in falas if f.cond.vale(c)]
    boas = melhores([f for f in servem if f.texto not in evitar] or servem, c)
    return rng.choice(boas) if boas else None


# ---------------------------------------------------------------- leitura


def _cond(texto: str, err: list[str], saidas: bool = False) -> Cond:
    grupos: dict[str, set[str]] = {"jeitos": set(), "momentos": set(), "tem": set(), "nao_tem": set()}
    limites = []
    for t in texto.split():
        nome = t.removeprefix("!")
        if m := _LIMITE.fullmatch(t):
            if m[1] not in MEDIDAS:
                err.append(f"não sei medir {m[1]!r} (só {' e '.join(MEDIDAS)})")
            else:
                limites.append((m[1], m[2], int(m[3])))
        elif nome in TODOS:
            grupos["jeitos"] |= set(TODOS) - {nome} if t != nome else {nome}
        elif nome in MOMENTOS + TAMANHOS:
            if not saidas:
                err.append(f"{nome!r} só vale em {SAIDAS}")
            elif nome in TAMANHOS:
                grupos["tem" if t == nome else "nao_tem"].add(nome)
            else:
                grupos["momentos"] |= set(MOMENTOS) - {nome} if t != nome else {nome}
        elif _NOME.fullmatch(nome):
            grupos["tem" if t == nome else "nao_tem"].add(nome)
        else:
            err.append(f"condição {t!r}: marca é minúscula, sem acento, com hífen")
    return Cond(**{k: frozenset(v) for k, v in grupos.items()}, limites=tuple(limites))


def _tira_cond(texto: str, err: list[str], saidas: bool) -> tuple[Cond, str]:
    texto = texto.strip()
    m = _COND.match(texto)
    return (_cond(m[1], err, saidas), texto[m.end():]) if m else (Cond(), texto)


def _lista(v: object, onde: str, err: list[str]) -> list[str]:
    v = [v] if isinstance(v, str) else v
    if not isinstance(v, list) or not v or not all(isinstance(x, str) for x in v):
        err.append(f"{onde}: esperava um texto ou uma lista de textos")
        return []
    return v


def _falas(v: object, onde: str, err: list[str], gesto: str | None = None, saidas: bool = False,
           muda: bool = False) -> tuple[Fala, ...]:
    out = []
    for bruta in _lista(v, onde, err):
        cond, texto = _tira_cond(bruta, err, saidas)
        m = _GESTO.search(texto)
        if m:
            texto = texto[:m.start()]
        if muda and (texto or not m):
            err.append(f"{onde}: aqui ela não fala, é só @gesto")
            continue
        if not texto and not muda:
            err.append(f"{onde}: fala vazia")
        out.append(Fala(texto, m[1] if m else gesto, cond))
    return tuple(out)


def _opcao(bruta: str, onde: str, err: list[str], saidas: bool = False) -> Opcao | None:
    cond, resto = _tira_cond(bruta, err, saidas)
    texto, seta, fim = resto.rpartition("->")
    texto, partes = texto.strip(), fim.split()
    if not seta or not texto or not partes:
        err.append(f'{onde}: opção {bruta!r} precisa ser "texto -> passo"')
        return None
    efeitos: dict[str, int] = {}
    marcas = []
    for t in partes[1:]:
        m = _EFEITO.fullmatch(t)
        if m and m[2] in JEITOS:
            if m[1] != "+" or efeitos.keys() & set(JEITOS):
                err.append(f"{onde}: {t!r}: uma opção dá um ponto, a um jeito só (+{m[2]})")
            efeitos[m[2]] = 1
        elif m and len(set(m[1])) == 1 and m[2] in MEDIDAS:
            efeitos[m[2]] = efeitos.get(m[2], 0) + len(m[1]) * (1 if m[1][0] == "+" else -1)
        elif t[0] == "#" and _NOME.fullmatch(t[1:]) and t[1:] not in TODOS + MOMENTOS + TAMANHOS:
            marcas.append(t[1:])
        else:
            err.append(f"{onde}: não entendi {t!r} (é +efeito, -efeito ou #marca)")
    return Opcao(texto, partes[0], cond, tuple(efeitos.items()), tuple(marcas))


def _inteiro(d: dict, chave: str, err: list[str]) -> int | None:
    v = d.get(chave)
    if v is None or (type(v) is int and v >= 0):
        return v
    err.append(f"{chave}: esperava um número de dias")
    return None


def _hora(v: object, err: list[str]) -> tuple[int, int] | None:
    if v is None:
        return None
    m = re.fullmatch(r"(\d{1,2})-(\d{1,2})", v) if isinstance(v, str) else None
    if not m or int(m[1]) > 23 or int(m[2]) > 24 or m[1] == m[2]:
        err.append('hora: esperava "9-18"')
        return None
    return int(m[1]), int(m[2])


def _passo(nome: str, d: dict, err: list[str]) -> Passo:
    if sobra := d.keys() - {"fala", "gesto", "opcoes", "segue", "despede"}:
        err.append(f"[{nome}] chave desconhecida: {', '.join(sorted(sobra))}")
    gesto = d.get("gesto")
    if gesto is not None and not isinstance(gesto, str):
        err.append(f"[{nome}] gesto: esperava um texto")
        gesto = None
    if "opcoes" in d and "segue" in d:
        err.append(f"[{nome}] tem opcoes e segue: escolha um")
    opcoes: list[Opcao | None] = []
    if "opcoes" in d:
        opcoes = [_opcao(o, f"[{nome}]", err) for o in _lista(d["opcoes"], f"[{nome}] opcoes", err)]
        if len(opcoes) > OPCOES_MAX:
            err.append(f"[{nome}] tem {len(opcoes)} opções; o máximo é {OPCOES_MAX} (a saída entra sozinha)")
    elif "segue" in d:
        if isinstance(d["segue"], str):
            opcoes = [Opcao(SEGUE, d["segue"], segue=True)]
        else:
            err.append(f"[{nome}] segue: esperava o nome de um passo")
    despede = d.get("despede", False)
    if type(despede) is not bool or (despede and ("opcoes" in d or "segue" in d)):
        err.append(f"[{nome}] despede = true é só para o último passo, sem opcoes nem segue")
    return Passo(nome, _falas(d.get("fala"), f"[{nome}] fala", err, gesto), tuple(o for o in opcoes if o),
                 despede is True)


def ler_cena(texto: str, id_padrao: str) -> tuple[Cena | None, list[str]]:
    """A cena do texto TOML, ou None com tudo que está errado nela."""
    try:
        d = tomllib.loads(texto)
    except tomllib.TOMLDecodeError as e:
        return None, [f"TOML inválido: {e}"]
    err: list[str] = []
    passos = {k: _passo(k, v, err) for k, v in d.items() if isinstance(v, dict)}
    topo = {k: v for k, v in d.items() if k not in passos}
    if sobra := topo.keys() - {"id", "jeitos", "pede", "depois", "hora", "repete", "convite"}:
        err.append(f"chave desconhecida: {', '.join(sorted(sobra))}")
    if not passos:
        err.append("não tem nenhum passo")
    for p in passos.values():
        err += [f"[{p.nome}] a opção {o.texto!r} vai para {o.vai!r}, que não existe"
                for o in p.opcoes if o.vai not in passos]
    id_ = topo.get("id", id_padrao)
    if not isinstance(id_, str) or not _NOME.fullmatch(id_):
        err.append(f"id {id_!r}: minúsculo, sem acento, com hífen")
    jeitos = topo.get("jeitos", " ".join(TODOS))
    if not isinstance(jeitos, str) or not jeitos.split() or set(jeitos.split()) - set(TODOS):
        err.append(f'jeitos: esperava um texto com {", ".join(TODOS)}')
        jeitos = ""
    pede = topo.get("pede", "")
    if not isinstance(pede, str):
        err.append("pede: esperava um texto com as marcas")
        pede = ""
    cond = _cond(pede, err)
    if cond.jeitos:
        err.append("pede: o jeito da cena vai em jeitos")
    cena = Cena(id_, passos, tuple(j for j in TODOS if j in jeitos.split()), cond,
                _inteiro(topo, "depois", err) or 0, _hora(topo.get("hora"), err),
                _inteiro(topo, "repete", err),
                _falas(topo["convite"], "convite", err) if "convite" in topo else ())
    return (None, err) if err else (cena, [])


def carregar(pasta: Path | None = None) -> tuple[dict[str, Cena], list[Problema]]:
    """Todas as cenas da pasta por id, e o que não deu para ler."""
    cenas: dict[str, Cena] = {}
    problemas = []
    for arq in sorted((pasta or PASTA).glob("*.toml")):
        if arq.name == SAIDAS:
            continue
        try:
            cena, err = ler_cena(arq.read_text(encoding="utf-8"), arq.stem)
        except (OSError, UnicodeDecodeError) as e:
            cena, err = None, [f"não deu para ler: {e}"]
        if cena and cena.id in cenas:
            cena, err = None, [f"o id {cena.id!r} já é de outra cena"]
        if cena:
            cenas[cena.id] = cena
        problemas += [Problema("erro", arq.name, t) for t in err]
    return cenas, problemas


def carregar_saidas(pasta: Path | None = None) -> tuple[Saidas, list[Problema]]:
    """As falas de saída. O que faltar ou vier errado fica com o de reserva: sair funciona sempre."""
    err: list[str] = []
    botoes, falas = (BOTAO,), dict(RESERVA)
    try:
        d = tomllib.loads(((pasta or PASTA) / SAIDAS).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        d, err = {}, [f"não deu para ler: {e}"]
    if sobra := d.keys() - {"botao", *RESERVA}:
        err.append(f"chave desconhecida: {', '.join(sorted(sobra))}")
    if "botao" in d:
        lidos = [_opcao(b, "botao", err, saidas=True) for b in _lista(d["botao"], "botao", err)]
        bons = tuple(b for b in lidos if b and b.vai in ("tchau", "agora_nao"))
        if len(bons) < len(lidos):
            err.append("botao: todo botão vai para tchau ou agora_nao")
        botoes = bons or (BOTAO,)
    for chave in RESERVA.keys() & d.keys():
        falas[chave] = _falas(d[chave], chave, err, saidas=True, muda=chave in MUDAS) or RESERVA[chave]
    return Saidas(botoes, falas), [Problema("erro", SAIDAS, t) for t in err]
