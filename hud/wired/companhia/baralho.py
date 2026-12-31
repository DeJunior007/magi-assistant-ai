"""O baralho de falas da Condessa (s1): cada fala é uma carta de ``persona/falas/*.toml`` e a que saiu só
volta depois de 30 dias. Sem carta livre, ``tirar`` devolve ``None`` e ela faz só o gesto.

Formato dos arquivos: ``persona/falas/README.md``. Puro, sem Qt; o relógio e o sorteio vêm de fora.

- O id é ``chave.hash``, com o hash feito do texto sem acento, caixa nem pontuação: reordenar o arquivo não
  muda nada, e o mesmo texto em duas chaves descansa junto.
- As falas lidas vão para um cache JSON ao lado do estado (abrir 10 mil falas custa poucos ms).
- Um dono por ``estado_file``: dois processos no mesmo arquivo apagam a memória um do outro.
"""

from __future__ import annotations

import hashlib
import json
import logging
import random
import re
import time
import tomllib
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from string import Formatter

from .. import gravador

log = logging.getLogger(__name__)

DESCANSO_S = 30 * 86400.0
JEITOS = frozenset({"rainha", "experimento", "trilha"})
HUMORES = frozenset({"radiante", "contente", "neutra", "emburrada"})  # vida.Faixa
CONDICOES = frozenset({"madrugada", "pedro_mal", "pos_saida"})  # verdadeiras ou não; ``!`` nega
MADRUGADA = (22, 4)  # [contexto] madrugada do gosto
PADRAO = "padrao"
AJUSTES = {"nome": str, "gesto": str, "gestos": dict, "repete": bool, "numeros": list}
CURTA = 3  # abrir com frase de até 3 palavras é a "forma curta" que cansa em seguida
_VERSAO = 1
_FIM = re.compile(r"[.!?…]+(?:\s|$)")


@dataclass(frozen=True)
class Carta:
    id: str
    texto: str
    gesto: str


def limpar(texto: str) -> str:
    """Sem acento, caixa nem pontuação: a mesma frase com uma vírgula a mais é a mesma frase."""
    t = unicodedata.normalize("NFKD", texto.lower())
    return " ".join(re.findall(r"\w+", "".join(c for c in t if not unicodedata.combining(c))))


def marca(texto: str) -> str:
    return hashlib.sha1((limpar(texto) or texto).encode()).hexdigest()[:10]


def abre_curta(texto: str) -> bool:
    """Abre com frase de até ``CURTA`` palavras e continua ("Três pulos. Critério ou ansiedade?")?"""
    frase, *resto = _FIM.split(texto, maxsplit=1)
    return len(frase.split()) <= CURTA and any(resto)


def campos(texto: str) -> list[str]:
    """Nomes entre chaves; ``ValueError`` com chave solta."""
    return sorted({nome for _, nome, _, _ in Formatter().parse(texto) if nome is not None})


def _carta(texto: str, gesto: str, filtros: list[str]) -> list:
    """A carta como vai ao cache: [marca, texto, gesto, filtros, campos, começo, curta]."""
    return [marca(texto), texto, gesto, filtros, campos(texto), limpar(texto).partition(" ")[0],
            abre_curta(texto)]


def _bolo(tabela: dict, onde: str, problemas: list[str]) -> dict:
    """Uma chave do TOML: ``{"nome", "repete", "numeros", "v": {variante: [carta...]}}``."""
    gestos = tabela.get("gestos") if isinstance(tabela.get("gestos"), dict) else {}
    bolo = {"nome": str(tabela.get("nome", "")), "repete": tabela.get("repete") is True,
            "numeros": tabela["numeros"] if isinstance(tabela.get("numeros"), list) else [], "v": {}}
    for lista, falas in tabela.items():
        if lista in AJUSTES:
            if not isinstance(falas, AJUSTES[lista]):
                problemas.append(f"{onde}: {lista} com tipo errado")
            continue
        variante, _, resto = lista.partition("@")
        filtros = resto.split("+") if resto else []
        ruins = [f for f in filtros if f.removeprefix("!") not in JEITOS | HUMORES | CONDICOES]
        if not isinstance(falas, list) or not variante or ruins:
            problemas.append(f"{onde}.{lista}: " + (f"condição desconhecida {ruins}" if ruins
                                                   else "não é uma lista de falas"))
            continue
        gesto = str(gestos.get(lista) or gestos.get(variante) or tabela.get("gesto") or "")
        for fala in falas:
            try:
                bolo["v"].setdefault(variante, []).append(_carta(fala, gesto, filtros))
            except (TypeError, ValueError, AttributeError):
                problemas.append(f"{onde}.{lista}: fala ilegível {fala!r}")
    return bolo


def _juntar(a: dict | None, b: dict) -> dict:
    """A mesma chave em dois arquivos (lote novo) soma as falas."""
    if a is None:
        return b
    v = {k: list(cs) for k, cs in a["v"].items()}
    for k, cs in b["v"].items():
        v[k] = v.get(k, []) + cs
    return {"nome": a["nome"] or b["nome"], "repete": a["repete"] or b["repete"],
            "numeros": a["numeros"] + b["numeros"], "v": v}


def ler_arquivo(arq: Path) -> tuple[dict[str, dict], list[str]]:
    problemas: list[str] = []
    try:
        dados = tomllib.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {}, [f"{arq.name}: {e}"]
    chaves = {}
    for chave, tabela in dados.items():
        if isinstance(tabela, dict):
            chaves[chave] = _bolo(tabela, f"{arq.name}:{chave}", problemas)
        else:
            problemas.append(f"{arq.name}: {chave} fora de uma chave")
    return chaves, problemas


def ler_estado(arq: Path) -> dict:
    """O JSON do arquivo, ou ``{}``. O ilegível vira ``.ruim`` e a vida segue."""
    try:
        dados = json.loads(arq.read_text(encoding="utf-8"))
        if isinstance(dados, dict):
            return dados
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        log.warning("companhia: %s ilegível (%s)", arq.name, e)
    try:
        arq.replace(arq.with_name(arq.name + ".ruim"))
    except OSError:
        pass
    return {}


def _tabela(d: dict, nome: str) -> dict:
    return d[nome] if isinstance(d.get(nome), dict) else {}


def _numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _dizivel(nome: str, valor) -> bool:
    """Campo ausente não sai, e campo no plural só de 2 para cima (nada de "1 minutos")."""
    return valor is not None and not (nome.endswith("s") and _numero(valor) and valor < 2)


def _serve(filtros: list[str], vale: set) -> bool:
    if not filtros:
        return True
    if any(f[0] == "!" and f[1:] in vale for f in filtros):
        return False
    for grupo in (JEITOS, HUMORES):  # dois jeitos na mesma lista: serve qualquer um
        pedidos = grupo.intersection(filtros)
        if pedidos and not pedidos & vale:
            return False
    return CONDICOES.intersection(filtros) <= vale


class Baralho:
    def __init__(self, pasta: Path, estado_file: Path, clock=time.time, rng: random.Random | None = None):
        self.pasta, self.estado_file = Path(pasta), Path(estado_file)
        self.clock = clock
        self.rng = rng or random.Random()
        self._arquivos = self._abrir()
        self._chaves = dict(self._arquivos)
        self._somadas: dict[str, tuple] = {}
        e = ler_estado(self.estado_file)
        self._usos: dict[str, list] = {
            k: v for k, v in _tabela(e, "usos").items()
            if isinstance(v, list) and len(v) == 2 and _numero(v[0]) and _numero(v[1])}
        self._descanso = {k: v for k, v in _tabela(e, "descanso").items() if _numero(v)}
        cortadas = e.get("cortadas")
        self._cortadas = {c for c in cortadas if isinstance(c, str)} if isinstance(cortadas, list) else set()
        ultima = e.get("ultima")
        self._ultima = ultima if isinstance(ultima, list) and len(ultima) == 2 else ["", False]

    def _abrir(self) -> dict[str, dict]:
        """As falas de todos os arquivos, do cache se nenhum mudou."""
        arqs = sorted(self.pasta.glob("*.toml"))
        assinatura = [_VERSAO, str(self.pasta)]
        for a in arqs:
            st = a.stat()
            assinatura.append([a.name, st.st_mtime_ns, st.st_size])
        cache = self.estado_file.with_name(self.estado_file.stem + "-cache.json")
        try:
            dados = json.loads(cache.read_bytes())
            if dados["assinatura"] == assinatura:
                return dados["chaves"]
        except (OSError, ValueError, KeyError, TypeError):
            pass
        chaves: dict[str, dict] = {}
        for a in arqs:
            novas, problemas = ler_arquivo(a)
            for p in problemas:
                log.warning("falas: %s", p)
            for chave, bolo in novas.items():
                chaves[chave] = _juntar(chaves.get(chave), bolo)
        gravador.depois(cache, json.dumps({"assinatura": assinatura, "chaves": chaves}, ensure_ascii=False,
                                          separators=(",", ":")))
        return chaves

    def somar(self, chave: str, tabela: dict[str, list[str]], repete: bool = False) -> None:
        """Põe na mesma chave as falas de fora da pasta (``[falas]`` do gosto). Chamar de novo com a mesma
        tabela não custa nada; com outra, troca."""
        novo = (tabela, repete)
        if self._somadas.get(chave) == novo:
            return
        self._somadas[chave] = novo
        problemas: list[str] = []
        self._chaves[chave] = _juntar(self._arquivos.get(chave), _bolo({**tabela, "repete": repete}, chave,
                                                                      problemas))
        for p in problemas:
            log.warning("falas: %s", p)

    def tirar(self, chave: str, variante: str | None = None, jeito: str | None = None, **fmt) -> Carta | None:
        """A fala livre menos usada da chave, já com os campos no lugar; ``None`` = só o gesto.

        ``variante`` que a chave não tem cai em ``padrao``. ``jeito=None`` é o tom normal: só as falas que
        servem a qualquer jeito. Em ``fmt`` vão os campos do texto e as condições ``humor="radiante"``,
        ``pedro_mal=True``, ``pos_saida=True`` (ele acabou de encerrar uma conversa) e ``madrugada`` (sem
        ela, vale o relógio)."""
        agora = self.clock()
        bolo = self._chaves.get(chave)
        if bolo is None or self._descanso.get(chave, 0.0) > agora:
            return None
        cartas = bolo["v"].get(variante or PADRAO) or bolo["v"].get(PADRAO) or ()
        if fmt.get("madrugada") is None:
            h = time.localtime(agora).tm_hour
            fmt["madrugada"] = h >= MADRUGADA[0] or h < MADRUGADA[1]
        vale = {c for c in CONDICOES if fmt.get(c)} | {jeito, fmt.get("humor")}
        tem = {k for k, v in fmt.items() if _dizivel(k, v)}
        servem = [c for c in cartas
                  if c[0] not in self._cortadas and _serve(c[3], vale) and tem.issuperset(c[4])]
        livres = [c for c in servem if self._livre(c[0], agora)]
        if livres:
            fila = sorted(livres, key=self._ordem)
        elif bolo["repete"]:  # aviso que não pode sair mudo: volta a mais antiga
            fila = sorted(servem, key=lambda c: self._usos[c[0]][1])
        else:
            return None
        for m, texto, gesto, _, _, comeco, curta in fila:
            try:
                pronto = texto.format(**fmt)
            except (LookupError, ValueError, TypeError, AttributeError):
                continue
            self._usos[m] = [self._usos.get(m, (0,))[0] + 1, agora]
            self._ultima = [comeco, curta]
            gravador.depois(self.estado_file, self._texto())
            return Carta(f"{chave}.{m}", pronto, gesto)
        return None

    def _livre(self, m: str, agora: float) -> bool:
        uso = self._usos.get(m)
        return uso is None or abs(agora - uso[1]) >= DESCANSO_S  # abs: relógio que andou para trás

    def _ordem(self, c: list) -> tuple:
        """Primeiro a que não imita a anterior (mesmo começo pesa mais que mesma forma curta), depois a
        menos usada, depois a sorte."""
        comeco, curta = self._ultima
        return (2 * (c[5] == comeco) + (c[6] and curta), self._usos.get(c[0], (0,))[0], self.rng.random())

    def cortar(self, id: str) -> None:
        """ "Essa não": some para sempre, em qualquer chave que tenha o mesmo texto."""
        self._cortadas.add(id.rpartition(".")[2])
        gravador.agora(self.estado_file, self._texto())

    def descansar(self, chave: str, segundos: float) -> None:
        """O assunto inteiro fica quieto por ``segundos`` (0 acorda)."""
        self._descanso[chave] = self.clock() + segundos
        gravador.agora(self.estado_file, self._texto())

    def estoque(self) -> dict[str, tuple[str, int, int]]:
        """Por chave: nome, falas que existem (sem as cortadas) e quantas estão livres agora."""
        agora, sai = self.clock(), {}
        for chave, bolo in self._chaves.items():
            ms = {c[0] for cs in bolo["v"].values() for c in cs} - self._cortadas
            sai[chave] = (bolo["nome"], len(ms), sum(self._livre(m, agora) for m in ms))
        return sai

    def _texto(self) -> str:
        agora = self.clock()
        self._descanso = {k: v for k, v in self._descanso.items() if v > agora}
        return json.dumps({"usos": self._usos, "cortadas": sorted(self._cortadas), "descanso": self._descanso,
                           "ultima": self._ultima}, ensure_ascii=False, separators=(",", ":"))
