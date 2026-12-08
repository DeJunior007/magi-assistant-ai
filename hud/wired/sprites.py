"""Folha de sprites do Aseprite (json-array) e o player de clipes da Condessa. Sem Qt.

Veio do protótipo ``hud/pet2d/sprites.py`` (que agora só reexporta este módulo) para o HUD não
depender do protótipo. O ``hud/pet2d/palco.py`` continua usando o mesmo player.

A folha é lida do JSON exportado pelo Aseprite: ``frames[i].frame`` (x, y, w, h na PNG; no layout
"packed" o recorte de cada quadro fica em qualquer lugar da folha), ``frames[i].duration`` (ms) e
``meta.frameTags`` (nome, from, to, direction). O tamanho do quadro vem do JSON, nada é fixo aqui.

O player é uma máquina de clipes por **nome de tag**:

- um *loop* (``idle``, ``idle-virada``, ``dormindo``, ``andar``) toca até alguém pedir outra coisa;
- uma *transição* (``piscada``, ``virar``, ``happy``, ``adormecer``...) só entra quando o loop atual
  está no ``quadro_entrada`` da sua tag e, ao terminar, cai no loop de destino no ``quadro_saida``;
- uma *pose segurada* (``bocas``): entra como uma transição, mas fica parada num quadro escolhido
  de fora (``pose``) até ``soltar``; aí volta ao loop no ``quadro_saida``.

As regras ficam no dicionário ``REGRAS`` (transição → {loop de origem: loop de destino}, quadros
de entrada/saída). Tag nova não precisa de código: ``tocar(tag)`` toca qualquer tag como loop ou
uma vez, e uma regra nova é só mais uma entrada no dicionário.

**Pressa** (``pedir(..., pressa=True)``): o pedido é urgente (fala, estado do HUD). Em vez de esperar
o loop chegar sozinho ao quadro de entrada (até 3 s no idle, 4,8 s no dormindo), o loop anda até
ele pelo lado mais curto, um quadro a cada ``PASSO_PRESSA_MS``. E uma transição que está tocando
pode ser cortada num quadro **idêntico, pixel a pixel,** a um quadro do loop de destino
(``equivalentes``, calculado por quem tem a imagem): as expressões terminam com o idle normal, então
o corte ali não aparece. A transição com ``Regra.corre`` também **corre** com pressa: nenhum quadro dela passa
de ``corre`` ms, e a que sai de um loop e volta a ele anda para o lado mais curto (desfaz o gesto quadro a
quadro em vez de terminar), sem pular quadro. ``apressar()`` faz só isso, sem pedir nada.

O tempo é sempre passado de fora (``agora`` em ms), então o player roda igual na janela, no modo
PNG (relógio simulado) e nos testes.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Hashable
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

PASSO_PRESSA_MS = 40.0  # duração de cada quadro quando o loop corre até o quadro de entrada
SALTO_MS = 30_000.0  # atraso maior que isso no ``avancar``: retoma do quadro atual em vez de recuperar


@dataclass(frozen=True)
class Quadro:
    x: int
    y: int
    w: int
    h: int
    dur: int  # ms


@dataclass(frozen=True)
class Tag:
    nome: str
    de: int
    ate: int
    direcao: str = "forward"

    def sequencia(self) -> list[int]:
        """Índices dos quadros da folha na ordem de uma volta da tag."""
        ida = list(range(self.de, self.ate + 1))
        if self.direcao == "reverse":
            return ida[::-1]
        if self.direcao == "pingpong":
            return ida + ida[-2:0:-1]
        return ida


@dataclass
class Folha:
    imagem: Path
    quadros: list[Quadro]
    tags: dict[str, Tag]

    @cached_property
    def tamanho(self) -> tuple[int, int]:
        """(w, h) do quadro (o maior, se variarem); calculado uma vez (é lido a cada pintura)."""
        return max(q.w for q in self.quadros), max(q.h for q in self.quadros)

    @classmethod
    def carregar(cls, json_path: str | Path) -> Folha:
        json_path = Path(json_path)
        d = json.loads(json_path.read_text(encoding="utf-8"))
        frames = d["frames"]
        if isinstance(frames, dict):  # export "hash": mantém a ordem do arquivo
            frames = list(frames.values())
        quadros = [Quadro(f["frame"]["x"], f["frame"]["y"], f["frame"]["w"], f["frame"]["h"],
                          int(f.get("duration", 100))) for f in frames]
        tags = {t["name"]: Tag(t["name"], int(t["from"]), int(t["to"]), t.get("direction", "forward"))
                for t in d.get("meta", {}).get("frameTags", [])}
        imagem = json_path.parent / d.get("meta", {}).get("image", json_path.with_suffix(".png").name)
        return cls(imagem, quadros, tags)


@dataclass(frozen=True)
class Regra:
    """Transição: ``de`` = {loop de origem: loop de destino}; quadros relativos ao início da tag.

    ``segura``: a tag não toca, fica parada no quadro ``pos_inicial[origem]`` (e no que ``pose``
    mandar) até ``soltar``. ``manual``: só sai quando pedida pelo nome (``Player.pedir``); ``caminho``
    e ``ir_para`` não passam por ela (a escada: costas → idle-virada não é um atalho do desvirar)."""
    de: dict[str, str]
    quadro_entrada: int = 7
    quadro_saida: int = 7
    segura: bool = False
    pos_inicial: dict[str, int] = field(default_factory=dict)
    manual: bool = False
    #: com pressa, o máximo de cada quadro desta transição (ms); ``None`` = ela termina no tempo dela
    corre: float | None = None


#: Loops conhecidos (tocam sem fim). Tag que não está aqui e é tocada com ``tocar(..., loop=True)``
#: também vira loop; esta lista só serve para saber o que é "parado".
LOOPS = {"idle", "idle-virada", "dormindo", "andar"}

_IDLE = {"idle": "idle"}

#: Regras de encadeamento da folha oficial (2026-11-09, ``hud/images/condessa/``). O quadro 7
#: (contando do 0) é a pose parada de 640 ms do idle; toda one-shot entra no lugar dele e devolve
#: ao quadro 7 do loop seguinte. Exceções conferidas pixel a pixel na folha
#: (``tests/hud/test_condessa_ator.py``):
#:
#: - ``adormecer`` termina num quadro idêntico ao 41 do ``dormindo``: segue do 42;
#: - ``acordar`` começa no quadro 8 do ``dormindo`` (o tronco já subiu; só some o "Z");
#: - ``comecar`` cai no ``andar`` no 0 (o contato) e ``parar`` entra depois do último quadro do
#:   ciclo (no lugar do 0);
#: - ``bocas``: 10 quadros parados; 0–4 = aberturas de frente (o 0 é o idle 7), 5–9 = viradas (o 5 é
#:   o idle-virada 7).
REGRAS: dict[str, Regra] = {
    "piscada": Regra(de=dict(_IDLE)),
    "virar": Regra(de={"idle": "idle-virada"}),
    "desvirar": Regra(de={"idle-virada": "idle"}),
    **{t: Regra(de=dict(_IDLE)) for t in ("happy", "confused", "alert", "thinking", "listening",
                                           "acenar", "orgulhosa", "emburrada", "pulinho")},
    "adormecer": Regra(de={"idle": "dormindo"}, quadro_saida=42),
    "acordar": Regra(de={"dormindo": "idle"}, quadro_entrada=8),
    "comecar": Regra(de={"idle": "andar"}, quadro_saida=0),
    "parar": Regra(de={"andar": "idle"}, quadro_entrada=0),
    "bocas": Regra(de={"idle": "idle", "idle-virada": "idle-virada"}, segura=True,
                   pos_inicial={"idle": 0, "idle-virada": 5}),
}


def equivalencias(folha: Folha, chave: Callable[[int], Hashable],
                  loops: set[str] | None = None) -> dict[int, dict[str, int]]:
    """{índice do quadro: {loop: posição na tag}} para todo quadro de transição idêntico (mesma
    ``chave``, ex.: hash dos pixels) a um quadro de um loop. É onde a pressa pode cortar."""
    loops = LOOPS if loops is None else loops
    por_chave: dict[Hashable, dict[str, int]] = {}
    for nome in loops:
        tag = folha.tags.get(nome)
        if tag is None:
            continue
        for pos, i in enumerate(tag.sequencia()):
            por_chave.setdefault(chave(i), {}).setdefault(nome, pos)
    em_loop = {i for n in loops if n in folha.tags for i in folha.tags[n].sequencia()}
    out: dict[int, dict[str, int]] = {}
    for i in range(len(folha.quadros)):
        if i in em_loop:
            continue
        eq = por_chave.get(chave(i))
        if eq:
            out[i] = dict(eq)
    return out


@dataclass
class _Clipe:
    tag: str
    seq: list[int]
    loop: bool
    pos: int = 0  # posição em seq
    inicio: float = 0.0  # ms em que o quadro atual começou
    destino: str | None = None  # loop seguinte (transição)
    destino_pos: int = 0
    parado: bool = False  # pose segurada (bocas): não anda sozinho
    base: int = 0  # pose segurada: posição de ``pose(0)``


@dataclass
class Player:
    """Toca a folha por tags. Chame ``avancar(agora)`` e desenhe ``quadro_atual``."""

    folha: Folha
    regras: dict[str, Regra] = field(default_factory=lambda: dict(REGRAS))
    loop_inicial: str = "idle"
    #: quadros de transição idênticos a quadros de loop (``equivalencias``): pontos de corte da pressa
    equivalentes: dict[int, dict[str, int]] = field(default_factory=dict)
    #: chamado a cada quadro novo que entra na tela (``aviso(tag, pos)``): o ator anda a posição dela
    #: no palco no ritmo do andar (um passo por quadro, mesmo quando o ``avancar`` pula vários)
    aviso: Callable[[str, int], None] | None = None
    _clipe: _Clipe | None = None
    _fila: list[str] = field(default_factory=list)
    _pressa: bool = False
    _apressado: _Clipe | None = None  # ``apressar``
    #: tag → quanto mais rápido ela toca (a duração de cada quadro dividida); o Sandevistan acelera o andar
    ritmo: dict[str, float] = field(default_factory=dict)

    # -- consulta -------------------------------------------------------------------------------
    @property
    def tag(self) -> str:
        return self._clipe.tag if self._clipe else ""

    @property
    def loop_atual(self) -> str:
        """Loop em que o player está ou para onde a transição em curso vai."""
        c = self._clipe
        if c is None:
            return ""
        return c.tag if c.loop else (c.destino or c.tag)

    @property
    def indice(self) -> int:
        """Índice do quadro atual na folha."""
        c = self._clipe
        return c.seq[c.pos] if c else 0

    @property
    def quadro_atual(self) -> Quadro:
        return self.folha.quadros[self.indice]

    @property
    def pos_na_tag(self) -> int:
        return self._clipe.pos if self._clipe else 0

    @property
    def fila(self) -> tuple[str, ...]:
        return tuple(self._fila)

    @property
    def segurando(self) -> bool:
        """Numa pose segurada (``bocas``)."""
        return self._clipe is not None and self._clipe.parado

    @property
    def com_pressa(self) -> bool:
        return self._pressa and bool(self._fila)

    def tem(self, tag: str) -> bool:
        return tag in self.folha.tags

    # -- comandos -------------------------------------------------------------------------------
    def iniciar(self, agora: float) -> None:
        self._clipe = None
        self.limpar_fila()
        self.tocar(self.loop_inicial, agora, loop=True)

    def tocar(self, tag: str, agora: float, loop: bool = True, pos: int = 0,
              destino: str | None = None, destino_pos: int = 0) -> bool:
        """Toca ``tag`` já (sem regra). ``loop=False``: ao acabar vai para ``destino`` (ou volta
        ao loop em que estava)."""
        t = self.folha.tags.get(tag)
        if t is None:
            return False
        if not loop and destino is None:
            destino = self.loop_atual or self.loop_inicial
        seq = t.sequencia()
        self._clipe = _Clipe(tag, seq, loop, min(pos, len(seq) - 1), agora, destino, destino_pos)
        self._avisar()
        return True

    def _avisar(self) -> None:
        if self.aviso is not None and self._clipe is not None:
            self.aviso(self._clipe.tag, self._clipe.pos)

    def pedir(self, transicao: str, pressa: bool = False) -> bool:
        """Enfileira uma transição; ela entra no próximo quadro de entrada. ``False`` se não há
        regra/tag para ela a partir do loop em que o player vai estar quando a fila chegar nela.
        ``pressa``: o loop corre até o quadro de entrada e a transição em curso pode ser cortada
        num quadro idêntico ao loop (vale para a fila toda até ela esvaziar)."""
        regra = self.regras.get(transicao)
        if regra is None or transicao not in self.folha.tags:
            return False
        loop = self._loop_depois_da_fila()
        if loop not in regra.de:
            return False
        self._fila.append(transicao)
        self._pressa = self._pressa or pressa
        return True

    def apressar(self) -> None:
        """A transição em curso, se tem ``corre``, corre desde já (para o fim ou de volta ao começo)."""
        c = self._clipe
        if c is not None and not c.loop:
            self._apressado = c

    def limpar_fila(self) -> None:
        """Esquece o que não começou (a transição em curso termina normalmente)."""
        self._fila.clear()
        self._pressa = False

    def ir_para(self, loop: str, pressa: bool = False) -> bool:
        """Pede a transição que leva do loop (depois da fila) até ``loop``; ``True`` se já está lá."""
        origem = self._loop_depois_da_fila()
        if origem == loop:
            return True
        for nome, regra in self.regras.items():
            if (regra.de.get(origem) == loop and nome in self.folha.tags and not regra.segura
                    and not regra.manual):
                return self.pedir(nome, pressa)
        return False

    def ocupado(self) -> bool:
        """Há transição tocando, pose segurada ou algo na fila."""
        return bool(self._fila) or (self._clipe is not None and not self._clipe.loop)

    def pose(self, n: int) -> bool:
        """Pose segurada: mostra o quadro ``base + n`` da tag; ``True`` se mudou."""
        c = self._clipe
        if c is None or not c.parado:
            return False
        pos = max(0, min(len(c.seq) - 1, c.base + n))
        if pos == c.pos:
            return False
        c.pos = pos
        return True

    def soltar(self, agora: float) -> bool:
        """Sai da pose segurada para o loop de origem, no quadro de saída da regra."""
        c = self._clipe
        if c is None or not c.parado:
            return False
        regra = self.regras.get(c.tag)
        self.tocar(c.destino or self.loop_inicial, agora, loop=True,
                   pos=regra.quadro_saida if regra else c.destino_pos)
        return True

    @property
    def loop_final(self) -> str:
        """O loop em que o player vai estar quando a fila acabar."""
        return self._loop_depois_da_fila()

    def caminho(self, origem: str, alvo: str) -> list[str] | None:
        """Transições (sem poses seguradas) que levam do loop ``origem`` ao ``alvo``, a mais curta;
        ``[]`` se já está lá, ``None`` se não há (ex.: ``idle-virada`` → ``dormindo`` passa pelo idle)."""
        if origem == alvo:
            return []
        vistos, fila = {origem}, [(origem, [])]
        while fila:
            loop, rota = fila.pop(0)
            for nome, regra in self.regras.items():
                dest = regra.de.get(loop)
                if (dest is None or regra.segura or regra.manual or nome not in self.folha.tags
                        or dest in vistos):
                    continue
                if dest == alvo:
                    return rota + [nome]
                vistos.add(dest)
                fila.append((dest, rota + [nome]))
        return None

    def _loop_depois_da_fila(self) -> str:
        loop = self.loop_atual
        for nome in self._fila:
            loop = self.regras[nome].de.get(loop, loop)
        return loop

    # -- tempo ----------------------------------------------------------------------------------
    def _correndo(self, c: _Clipe) -> int:
        """Com pressa, o passo (+1/-1): o loop, até o quadro de entrada do 1º da fila; a transição com
        ``corre``, para o fim ou (se volta ao loop de onde saiu) para o lado mais curto; 0 = sem pressa."""
        if c.parado or not (self._pressa and self._fila or c is self._apressado):
            return 0
        if not c.loop:
            regra = self.regras.get(c.tag)
            if regra is None or regra.corre is None:
                return 0
            return -1 if regra.de.get(c.destino) == c.destino and c.pos < len(c.seq) / 2 else 1
        regra = self.regras[self._fila[0]]
        n = len(c.seq)
        alvo = regra.quadro_entrada % n
        if c.pos == alvo:
            return 0
        frente, tras = (alvo - c.pos) % n, (c.pos - alvo) % n
        return -1 if tras < frente else 1

    def proximo_ms(self) -> float:
        """Instante (ms) da próxima troca de quadro."""
        c = self._clipe
        if c is None or c.parado:
            return float("inf")
        dur = self.folha.quadros[c.seq[c.pos]].dur
        r = self.ritmo.get(c.tag)
        if r:
            dur = dur / r
        if self._correndo(c):
            dur = min(dur, self._passo_ms(c))
        return c.inicio + dur

    def _passo_ms(self, c: _Clipe) -> float:
        return PASSO_PRESSA_MS if c.loop else self.regras[c.tag].corre

    def avancar(self, agora: float) -> bool:
        """Anda o relógio até ``agora``; ``True`` se o quadro desenhado mudou."""
        c = self._clipe
        if c is None:
            return False
        antes = self.indice
        if agora - self.proximo_ms() > SALTO_MS:  # relógio parado muito tempo (tela escondida):
            c.inicio = agora  # retoma do quadro em que estava, sem "recuperar" milhares de quadros
        self._cortar()  # com pressa, corta a transição se o quadro já é o do loop
        c = self._clipe
        if self._correndo(c) and c.inicio + self._passo_ms(c) < agora:
            c.inicio = agora - self._passo_ms(c)  # a pressa conta de agora (não pula vários quadros)
        # pedido na fila e o loop já está parado no quadro de entrada: entra agora (corta a pose)
        self._tentar_entrar(max(agora, self._clipe.inicio))
        guarda = 0
        while self._clipe is not None and agora >= self.proximo_ms() and guarda < 10_000:
            guarda += 1
            c = self._clipe
            fim = self.proximo_ms()
            passo = self._correndo(c)
            if passo and (c.loop or 0 <= c.pos + passo < len(c.seq)):
                c.pos = (c.pos + passo) % len(c.seq)
                c.inicio = fim
                self._avisar()
            elif passo < 0:  # desfez a transição até o começo: está no loop de onde ela saiu
                self.tocar(c.destino, fim, loop=True, pos=self.regras[c.tag].quadro_entrada)
            elif c.pos + 1 < len(c.seq):
                c.pos += 1
                c.inicio = fim
                self._avisar()
            elif c.loop:
                c.pos = 0
                c.inicio = fim
                self._avisar()
            else:  # transição acabou: cai no destino
                dest = c.destino or self.loop_inicial
                regra = self.regras.get(c.tag)
                pos = regra.quadro_saida if regra else c.destino_pos
                self.tocar(dest, fim, loop=True, pos=pos)
            self._cortar()
            self._tentar_entrar(self._clipe.inicio)
        if not self._fila:
            self._pressa = False
        return self.indice != antes

    def _cortar(self) -> None:
        """Com pressa, uma transição em curso que está num quadro idêntico ao loop de destino vira
        o próprio loop (no mesmo quadro: não aparece)."""
        c = self._clipe
        if not (self._pressa and self._fila) or c is None or c.loop or c.parado or not c.destino:
            return
        pos = self.equivalentes.get(c.seq[c.pos], {}).get(c.destino)
        tag = self.folha.tags.get(c.destino)
        if pos is None or tag is None:
            return
        self._clipe = _Clipe(c.destino, tag.sequencia(), True, pos, c.inicio)

    def _tentar_entrar(self, quando: float) -> None:
        c = self._clipe
        if not self._fila or c is None or not c.loop:
            return
        nome = self._fila[0]
        regra = self.regras[nome]
        if c.tag not in regra.de:  # a fila ficou inválida (alguém chamou tocar): descarta
            self._fila.pop(0)
            return
        if c.pos == regra.quadro_entrada:
            self._fila.pop(0)
            if regra.segura:
                seq = self.folha.tags[nome].sequencia()
                base = regra.pos_inicial.get(c.tag, 0)
                self._clipe = _Clipe(nome, seq, False, base, quando, regra.de[c.tag], parado=True, base=base)
                self._avisar()
            else:
                self.tocar(nome, quando, loop=False, destino=regra.de[c.tag])
