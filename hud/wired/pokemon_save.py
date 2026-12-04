"""Leitor da equipe Pokémon no save do emulador (Ryujinx), para as 6 bandeiras do santuário. Puro, sem Qt.

Aprovado pelo Pedro em 2026-12-02: **só leitura**, quando o jogo abre e a cada save. O arquivo é aberto com
``O_RDONLY``, lido para a memória e fechado. Nada é gravado, nada vai para a rede, e a equipe não entra em
log: o ``repr`` de ``Pokemon`` e de ``Equipe`` não mostra o conteúdo.

API: ``ler_equipe("scarlet")`` acha o save e devolve ``Equipe`` ou None; ``equipe_dos_bytes(chave, dados)`` é
a parte pura. Save zerado, pela metade, de outro formato ou com uma soma que não bate: None, sem exceção.

**Origem de cada fato.** O código foi escrito do zero, sem abrir, copiar nem traduzir o do PKHeX (GPL-3). O
formato é conhecimento público da comunidade, e o PKHeX é a referência mais usada; daqui só entram fatos
(posições, constantes, números de espécie), escritos de memória e conferidos nos saves do PC:

- pasta do save no Ryujinx: ``bis/user/save/<n>/``; o id do jogo são os 8 primeiros bytes do ``ExtraData0``
  (``ProgramId`` do ``SaveDataAttribute`` do Switch); ``0/`` é a versão confirmada (formato da LibHac).
  Conferido nas pastas;
- ids dos jogos: públicos. Scarlet, Legends Z-A e Let's Go Pikachu conferidos; Violet e Eevee, não;
- ``main`` da 9ª geração: blocos ``chave u32, tipo u8, …`` cifrados por um xorshift32 semeado pela chave,
  com um XOR fixo de 127 bytes por cima e 32 bytes de hash no fim. **Os 127 bytes não estão aqui**: são
  deduzidos do próprio save (``deduzir_xor``, ideia deste repositório). Conferido: a cadeia
  fecha no último byte;
- o bloco ``0x3AA1A9AD`` é a equipe (``specs/santuario-pecas/PROPOSTA-jogos-e-luz-2026-12-02.md`` §3.1);
- cada Pokémon: cifra LCRNG, 4 blocos embaralhados, soma de 16 bits e a posição dos campos. Conferido pela
  soma, pelo nome padrão × espécie e pela vida máxima plausível;
- Let's Go: índices em ``0x5A00`` e lista em ``0x5C00`` (mesma proposta); a tabela de blocos depois de
  ``FEEB`` e o CRC-16/ARC saíram de testar os CRC comuns contra o save (19 de 19 blocos testados batem).

Não coberto: o hash SHA-256 do fim do ``main`` (o sal dele não é deduzível), Sword/Shield, BDSP, Legends
Arceus e emuladores que não sejam o Ryujinx.

**Onde procurar** (decisão do Pedro em 2026-12-03): as pastas do Ryujinx comuns no home, a de uma instalação
portátil que veio na linha de comando (``--root-data-dir``), e as portáteis já vistas, lembradas em
``~/.local/state/magi/ryujinx-pastas.json`` (``MAGI_RYUJINX_PASTAS`` muda). ``ultimo_jogado`` diz o jogo de
Pokémon jogado por último, pelo ``games/<id>/gui/metadata.json`` do próprio Ryujinx.
"""
from __future__ import annotations

import json
import os
import re
import stat
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import permutations
from pathlib import Path

from . import pokemon_dados as dados

VAGAS = 6
MAX_BYTES = 16 * 1024 * 1024  # o maior (Scarlet) tem 4,4 MB
_M32 = 0xFFFFFFFF


# ---------------------------------------------------------------- o que sai daqui


@dataclass(frozen=True, repr=False)
class Pokemon:
    nacional: int        # número da Pokédex nacional (já convertido)
    forma: int
    nivel: int
    apelido: str         # o nome mostrado no jogo (sem apelido, é o nome da espécie no idioma do jogo)
    apelidado: bool
    bola: int            # id do jogo; ``pokemon_dados.bola`` dá a chave do desenho
    brilhante: bool
    ovo: bool
    vida: int
    vida_max: int

    @property
    def nome(self) -> str:
        return dados.nome(self.nacional)

    @property
    def tipos(self) -> tuple[str, ...]:
        return dados.tipos(self.nacional, self.forma)

    @property
    def nome_forma(self) -> str:
        return dados.nome_forma(self.nacional, self.forma)

    @property
    def desmaiado(self) -> bool:
        return not self.ovo and self.vida == 0

    def __repr__(self) -> str:  # nunca em log
        return "Pokemon(<oculto>)"


@dataclass(frozen=True, repr=False)
class Equipe:
    jogo: str                             # chave de ``JOGOS``
    vagas: tuple[Pokemon | None, ...]     # sempre 6, na ordem da equipe; None = espaço vazio

    @property
    def lider(self) -> Pokemon | None:
        return self.vagas[0]

    def __repr__(self) -> str:
        return f"Equipe({self.jogo}, <oculta>)"


# ---------------------------------------------------------------- qual jogo


@dataclass(frozen=True)
class Jogo:
    chave: str
    titulo: int                           # id do jogo no Switch
    arquivo: str                          # dentro de ``<pasta>/0/``
    nome: re.Pattern[str]                 # no nome da ROM, só letras e números minúsculos
    leitor: Callable[[bytes], tuple[Pokemon | None, ...] | None]


def _so_letras(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def jogo_da_linha(args: Iterable[str]) -> str | None:
    """Linha de comando do emulador → chave do jogo, pelo id ou pelo nome do arquivo; None = não sei."""
    for a in args:
        base = os.path.basename(a)
        for m in re.finditer(r"(?<![0-9a-fA-F])0100[0-9a-fA-F]{12}(?![0-9a-fA-F])", base):
            for j in JOGOS.values():
                if j.titulo == int(m.group(0), 16):
                    return j.chave
        if "pokemon" in _so_letras(a):
            alvo = _so_letras(base)
            for j in JOGOS.values():
                if j.nome.search(alvo):
                    return j.chave
    return None


# ---------------------------------------------------------------- onde está o save


MAX_PASTAS = 8
_Raiz = str | os.PathLike[str] | None


def _arquivo_pastas() -> Path | None:
    env = os.environ.get("MAGI_RYUJINX_PASTAS")
    if env:
        return Path(env).expanduser()
    if os.environ.get("MAGI_NO_EMULADOR") == "1":
        return None
    try:
        return Path.home() / ".local/state/magi/ryujinx-pastas.json"
    except RuntimeError:
        return None


def lembradas() -> tuple[Path, ...]:
    """As pastas de dados de Ryujinx portáteis já vistas na linha de comando, a mais recente primeiro."""
    arq = _arquivo_pastas()
    try:
        if arq is None or arq.stat().st_size > 64 * 1024:
            return ()
        d = json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ()
    return tuple(Path(p) for p in d if isinstance(p, str))[:MAX_PASTAS] if isinstance(d, list) else ()


def lembrar(pasta: str | os.PathLike[str]) -> None:
    """Guarda a pasta de dados de um Ryujinx portátil, para achar o save dele com o jogo fechado. Nunca
    levanta exceção; nada vai para o log."""
    arq = _arquivo_pastas()
    if arq is None:
        return
    p = str(Path(pasta).expanduser())
    antes = [str(x) for x in lembradas()]
    if antes[:1] == [p]:
        return
    novas = [p] + [x for x in antes if x != p][: MAX_PASTAS - 1]
    try:
        arq.parent.mkdir(parents=True, exist_ok=True)
        tmp = arq.with_name(arq.name + ".tmp")
        tmp.write_text(json.dumps(novas), encoding="utf-8")
        os.replace(tmp, arq)
    except OSError:
        pass


def raizes(raiz: _Raiz = None, extras: tuple[str, ...] = ()) -> tuple[Path, ...]:
    """Pastas do Ryujinx (as que têm ``bis/``): ``MAGI_RYUJINX_DIR`` ou a ``raiz`` pedida; senão as ``extras``
    (a da linha de comando), as portáteis lembradas e as comuns no home, sem repetir.

    Com ``MAGI_NO_EMULADOR=1`` (testes) as comuns e as lembradas ficam de fora (as lembradas voltam com
    ``MAGI_RYUJINX_PASTAS``)."""
    pedida = os.environ.get("MAGI_RYUJINX_DIR") or raiz
    if pedida:
        return (Path(pedida).expanduser(),)
    out = [Path(e).expanduser() for e in extras if e] + list(lembradas())
    if os.environ.get("MAGI_NO_EMULADOR") != "1":
        try:
            casa = Path.home()
        except RuntimeError:
            casa = None
        if casa is not None:
            out += [casa / ".var/app/io.github.ryubing.Ryujinx/config/Ryujinx",
                    casa / ".var/app/org.ryujinx.Ryujinx/config/Ryujinx",
                    casa / ".config/Ryujinx"]
    vistas: set[str] = set()
    return tuple(p for p in out if not (str(p) in vistas or vistas.add(str(p))))


# emuladores da família do yuzu (Eden, Citron, Sudachi, Suyu, Torzu, yuzu): o save mora em
# ``<pasta>/nand/user/save/0000000000000000/<perfil>/<ID DO JOGO>/``, sem ``ExtraData0``
YUZU = ("eden", "citron", "sudachi", "suyu", "torzu", "yuzu")
_YUZU_FLATPAK = {"eden": "dev.eden_emu.eden", "citron": "org.citron_emu.citron",
                 "sudachi": "org.sudachi_emu.sudachi", "yuzu": "org.yuzu_emu.yuzu"}


def raizes_yuzu(extras: tuple[str, ...] = ()) -> tuple[Path, ...]:
    """Pastas de dados dos emuladores da família do yuzu (as que têm ``nand/``): ``MAGI_EDEN_DIR``; senão as
    ``extras`` e as comuns no home (flatpak e ``~/.local/share``). Com ``MAGI_NO_EMULADOR=1`` (testes), só a
    ``MAGI_EDEN_DIR`` e as ``extras``."""
    pedida = os.environ.get("MAGI_EDEN_DIR")
    if pedida:
        return (Path(pedida).expanduser(),)
    out = [Path(e).expanduser() for e in extras if e]
    if os.environ.get("MAGI_NO_EMULADOR") != "1":
        try:
            casa = Path.home()
        except RuntimeError:
            casa = None
        if casa is not None:
            for nome in YUZU:
                if nome in _YUZU_FLATPAK:
                    out.append(casa / ".var/app" / _YUZU_FLATPAK[nome] / "data" / nome)
                out.append(casa / ".local/share" / nome)
    vistas: set[str] = set()
    return tuple(p for p in out if not (str(p) in vistas or vistas.add(str(p))))


def _save_yuzu(jogo: Jogo, extras: tuple[str, ...] = ()) -> tuple[int, Path] | None:
    """O save mais novo desse jogo nas pastas da família do yuzu: ``<arquivo>`` ou, sem ele, ``backup``
    (o Eden grava o do Legends Z-A só como ``backup``)."""
    titulo = f"{jogo.titulo:016X}"
    melhor: tuple[int, Path] | None = None
    for r in raizes_yuzu(extras):
        base = r / "nand/user/save/0000000000000000"
        try:
            perfis = [e.path for e in os.scandir(base) if e.is_dir()]
        except OSError:
            continue
        for perfil in perfis:
            for nome in (jogo.arquivo, "backup"):
                arq = Path(perfil, titulo, nome)
                try:
                    st = arq.stat()
                except OSError:
                    continue
                if stat.S_ISREG(st.st_mode) and (melhor is None or st.st_mtime_ns > melhor[0]):
                    melhor = (st.st_mtime_ns, arq)
                break  # achou o arquivo do jogo: o backup do mesmo perfil não conta
    return melhor


def _ultima_vez(arq: Path) -> datetime | None:
    try:
        if arq.stat().st_size > 64 * 1024:
            return None
        d = json.loads(arq.read_text(encoding="utf-8"))
        v = d.get("last_played_utc") if isinstance(d, dict) else None
        t = datetime.fromisoformat(v) if isinstance(v, str) else None
    except (OSError, ValueError):
        return None
    return t.replace(tzinfo=UTC) if t is not None and t.tzinfo is None else t


def ultimo_jogado(raiz: _Raiz = None, extras: tuple[str, ...] = ()) -> str | None:
    """A chave do jogo de Pokémon jogado por último no Ryujinx (``last_played_utc`` do
    ``games/<id>/gui/metadata.json``), em qualquer das ``raizes``; None = nenhum jogado."""
    melhor: tuple[datetime, str] | None = None
    for r in raizes(raiz, extras):
        for j in JOGOS.values():
            t = _ultima_vez(r / "games" / f"{j.titulo:016x}" / "gui" / "metadata.json")
            if t is not None and (melhor is None or t > melhor[0]):
                melhor = (t, j.chave)
    return melhor[1] if melhor else None


def achar_save(chave: str, raiz: _Raiz = None, extras: tuple[str, ...] = ()) -> Path | None:
    """O arquivo do save confirmado desse jogo; com mais de um perfil ou instalação, o gravado por último.

    De cada pasta de save lê só os 8 bytes do id; as dos outros jogos não são abertas."""
    jogo = JOGOS.get(chave)
    if jogo is None:
        return None
    melhor: tuple[int, Path] | None = None
    for r in raizes(raiz, extras):
        try:
            pastas = [e.path for e in os.scandir(r / "bis/user/save") if e.is_dir()]
        except OSError:
            continue
        for p in pastas:
            try:
                with open(os.path.join(p, "ExtraData0"), "rb", buffering=0) as f:
                    if int.from_bytes(f.read(8), "little") != jogo.titulo:
                        continue
                arq = Path(p, "0", jogo.arquivo)
                st = arq.stat()
            except OSError:
                continue
            if stat.S_ISREG(st.st_mode) and (melhor is None or st.st_mtime_ns > melhor[0]):
                melhor = (st.st_mtime_ns, arq)
    if not (os.environ.get("MAGI_RYUJINX_DIR") or raiz):  # pasta do Ryujinx pedida: só ela
        y = _save_yuzu(jogo)
        if y is not None and (melhor is None or y[0] > melhor[0]):
            melhor = y
    return melhor[1] if melhor else None


def assinatura(arq: Path) -> tuple[str, int, int, int] | None:
    """Muda quando o save muda: (caminho, inode, tamanho, mtime)."""
    try:
        st = arq.stat()
    except OSError:
        return None
    return str(arq), st.st_ino, st.st_size, st.st_mtime_ns


def ler_bytes(arq: Path) -> bytes | None:
    """A cópia em memória, só leitura. None se o arquivo mudou durante a leitura, é grande demais ou não é um
    arquivo comum (um FIFO não prende a thread)."""
    try:
        fd = os.open(arq, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
    except OSError:
        return None
    try:
        a = os.fstat(fd)
        if not stat.S_ISREG(a.st_mode) or not 0 < a.st_size <= MAX_BYTES:
            return None
        partes, falta = [], a.st_size
        while falta and (b := os.read(fd, min(falta, 1 << 20))):
            partes.append(b)
            falta -= len(b)
        d = os.fstat(fd)
        if falta or (a.st_size, a.st_mtime_ns) != (d.st_size, d.st_mtime_ns):
            return None
        return b"".join(partes)
    except OSError:
        return None
    finally:
        os.close(fd)


# ---------------------------------------------------------------- um Pokémon


@dataclass(frozen=True)
class _Campos:
    """Onde fica cada campo no Pokémon já decifrado."""
    bloco: int                            # tamanho de cada um dos 4 blocos embaralhados
    total: int                            # com os dados de equipe (nível, vida máxima…) no fim
    pid: int
    forma: Callable[[bytes], int]
    nome: int
    ivs: int                              # u32: bit 30 = ovo, bit 31 = tem apelido
    bola: int
    nivel: int
    vida: int
    vida_max: int
    nacional: Callable[[int], int | None]


_GERACAO9 = _Campos(bloco=80, total=344, pid=0x1C, forma=lambda p: p[0x24], nome=0x58, ivs=0x8C, bola=0x124,
                    nivel=0x148, vida=0x8A, vida_max=0x14A, nacional=dados.nacional_de_interno9)
_LETSGO = _Campos(bloco=56, total=260, pid=0x18, forma=lambda p: p[0x1D] >> 3, nome=0x40, ivs=0x74, bola=0xDC,
                  nivel=0xEC, vida=0xF0, vida_max=0xF2,
                  nacional=lambda n: n if 1 <= n <= 151 or n in (808, 809) else None)
_TAM_NOME = 26  # 12 letras UTF-16 e o zero
_ORDENS = tuple(permutations(range(4)))


def _u16(b: bytes, o: int) -> int:
    return int.from_bytes(b[o:o + 2], "little")


def _u32(b: bytes, o: int) -> int:
    return int.from_bytes(b[o:o + 4], "little")


def _lcrng(b: bytes, semente: int) -> bytes:
    out = bytearray()
    for i in range(0, len(b) - 1, 2):
        semente = (semente * 0x41C64E6D + 0x6073) & _M32
        out += (_u16(b, i) ^ semente >> 16).to_bytes(2, "little")
    return bytes(out)


def _decifrar(b: bytes, c: _Campos) -> bytes | None:
    """O Pokémon em claro e na ordem; None se a soma de verificação não bate."""
    chave, fim = _u32(b, 0), 8 + 4 * c.bloco
    corpo = _lcrng(b[8:fim], chave)
    if sum(_u16(corpo, i) for i in range(0, len(corpo), 2)) & 0xFFFF != _u16(b, 6):
        return None
    blocos = [b""] * 4
    for lugar, qual in enumerate(_ORDENS[(chave >> 13 & 31) % 24]):
        blocos[qual] = corpo[lugar * c.bloco:(lugar + 1) * c.bloco]
    return b[:8] + b"".join(blocos) + _lcrng(b[fim:c.total], chave)


class _Ruim(Exception):
    """Interna: o save não é o que se esperava."""


def _pokemon(b: bytes, c: _Campos) -> Pokemon | None:
    """None = vaga vazia; ``_Ruim`` = dados que não batem."""
    if len(b) < c.total:
        raise _Ruim
    if not any(b[:c.total]):
        return None
    p = _decifrar(b[:c.total], c)
    if p is None:
        raise _Ruim
    especie = _u16(p, 8)
    if especie == 0:
        return None
    nacional = c.nacional(especie)
    nivel = p[c.nivel]
    if nacional is None or not 1 <= nivel <= 100:
        raise _Ruim
    ivs = _u32(p, c.ivs)
    nome = p[c.nome:c.nome + _TAM_NOME].decode("utf-16-le", "replace").split("\0", 1)[0]
    brilho = _u16(p, 0x0C) ^ _u16(p, 0x0E) ^ _u16(p, c.pid) ^ _u16(p, c.pid + 2)
    return Pokemon(nacional=nacional, forma=c.forma(p), nivel=nivel, apelido=nome, apelidado=bool(ivs >> 31),
                   bola=p[c.bola], brilhante=brilho < 16, ovo=bool(ivs >> 30 & 1),
                   vida=_u16(p, c.vida), vida_max=_u16(p, c.vida_max))


# ---------------------------------------------------------------- 9ª geração: blocos cifrados


def _passo(x: int) -> int:
    x ^= x << 2 & _M32
    x ^= x >> 15
    return x ^ (x << 13 & _M32)


def _fluxo(estado: int, n: int) -> bytes:
    out = bytearray()
    while len(out) < n:
        out += estado.to_bytes(4, "little")
        estado = _passo(estado)
    return bytes(out[:n])


def _semente(chave: int) -> int:
    for _ in range(chave.bit_count()):
        chave = _passo(chave)
    return chave


PERIODO = 127  # do XOR fixo
_HASH = 32     # no fim do arquivo
_JANELA = 8


def _diferenca(estado: int) -> int:
    f = _fluxo(estado, PERIODO + _JANELA)
    return int.from_bytes(f[:_JANELA], "little") ^ int.from_bytes(f[PERIODO:], "little")


def _algebra() -> tuple[list[tuple[int, int]], list[list[int]]]:
    """A inversa de ``_diferenca`` (linear em GF(2)) e as tabelas do teste rápido, por eliminação de Gauss.

    Num trecho de zeros do save, ``c[i] ^ c[i+127]`` não depende do XOR fixo, só do estado do xorshift. 64
    bits dessa diferença dão os 32 do estado e sobram 32 para conferir."""
    m, piv = [(_diferenca(1 << i), 1 << i) for i in range(32)], []
    for bit in range(_JANELA * 8):
        k = len(piv)
        j = next((j for j in range(k, 32) if m[j][0] >> bit & 1), None)
        if j is None:
            continue
        m[k], m[j] = m[j], m[k]
        m = [(v ^ m[k][0], e ^ m[k][1]) if i != k and v >> bit & 1 else (v, e) for i, (v, e) in enumerate(m)]
        piv.append(bit)
    inversa = [(bit, m[i][1]) for i, bit in enumerate(piv)]
    tabelas = [[_diferenca(_estado(b << 8 * k, inversa)) ^ b << 8 * k for b in range(256)]
               for k in range(_JANELA)]
    return inversa, tabelas


def _estado(dif: int, inversa: list[tuple[int, int]]) -> int:
    e = 0
    for bit, v in inversa:
        if dif >> bit & 1:
            e ^= v
    return e


_alg: tuple[list[tuple[int, int]], list[list[int]]] | None = None


def deduzir_xor(c: bytes, passo: int = 4096) -> list[bytes]:
    """Candidatos ao XOR fixo de 127 bytes, o mais votado primeiro, amostrando o arquivo a cada ``passo``."""
    global _alg
    if _alg is None:
        _alg = _algebra()
    inversa, (t0, t1, t2, t3, t4, t5, t6, t7) = _alg
    votos: Counter[bytes] = Counter()
    de = int.from_bytes
    for base in range(0, len(c) - _HASH - 2 * PERIODO, passo):
        x = de(c[base:base + 11], "little") ^ de(c[base + PERIODO:base + PERIODO + 11], "little")
        for fase in range(4):  # o começo da palavra de 32 bits é desconhecido
            y = x >> 8 * fase & 0xFFFFFFFFFFFFFFFF
            if y and not (t0[y & 255] ^ t1[y >> 8 & 255] ^ t2[y >> 16 & 255] ^ t3[y >> 24 & 255]
                          ^ t4[y >> 32 & 255] ^ t5[y >> 40 & 255] ^ t6[y >> 48 & 255] ^ t7[y >> 56]):
                p = base + fase
                f = _fluxo(_estado(y, inversa), PERIODO)
                xor = bytes(a ^ b for a, b in zip(c[p:p + PERIODO], f, strict=True))
                r = PERIODO - p % PERIODO
                votos[xor[r:] + xor[:r]] += 1
    return [x for x, _ in votos.most_common(4)]


_OBJETO, _LISTA = 4, 5
_TAMANHO = {1: 1, 2: 1, 3: 1, 8: 1, 9: 2, 10: 4, 11: 8, 12: 1, 13: 2, 14: 4, 15: 8, 16: 4, 17: 8}
_BLOCO_EQUIPE = 0x3AA1A9AD


def _blocos(c: bytes, xor: bytes) -> Iterator[tuple[int, int, int, int]]:
    """(chave, tipo, começo dos dados, fim) de cada bloco, decifrando só os cabeçalhos; ``_Ruim`` se a cadeia
    não fecha exatamente antes do hash."""
    fim, i, dobro, de = len(c) - _HASH, 0, xor + xor[:10], int.from_bytes
    while i < fim:
        r = i % PERIODO
        cab = de(c[i:i + 10], "little") ^ de(dobro[r:r + 10], "little")
        chave = cab & _M32
        s = _semente(chave)
        resto = cab >> 32 ^ (s | _passo(s) << 32)
        tipo, ini = resto & 0xFF, i + 5
        if tipo == _OBJETO:
            ini = i + 9
            prox = ini + (resto >> 8 & _M32)
        elif tipo == _LISTA:
            ini = i + 10
            prox = ini + (resto >> 8 & _M32) * _TAMANHO.get(resto >> 40 & 0xFF, fim)
        elif tipo in (1, 2, 3):
            prox = ini
        elif tipo in _TAMANHO:
            prox = ini + _TAMANHO[tipo]
        else:
            raise _Ruim
        if prox > fim:
            raise _Ruim
        yield chave, tipo, ini, prox
        i = prox


_xor_bom: bytes | None = None  # o último que fechou a cadeia (é o mesmo nos jogos conferidos), só na memória


def _bloco_da_equipe(c: bytes) -> bytes | None:
    global _xor_bom

    def tentar(xor: bytes) -> bytes | None:
        achado = None
        try:
            for chave, tipo, ini, fim in _blocos(c, xor):
                if chave == _BLOCO_EQUIPE and tipo == _OBJETO:
                    achado = (ini, fim)
        except _Ruim:
            return None
        if achado is None:
            return b""
        ini, fim = achado
        f = _fluxo(_semente(_BLOCO_EQUIPE), fim - ini + 5)[5:]  # 5 = tipo e tamanho, do mesmo fluxo
        return bytes(b ^ f[j] ^ xor[(ini + j) % PERIODO] for j, b in enumerate(c[ini:fim]))

    if _xor_bom is not None and (r := tentar(_xor_bom)) is not None:
        return r or None
    for passo in (4096, 256):
        for xor in deduzir_xor(c, passo):
            if (r := tentar(xor)) is not None:
                _xor_bom = xor
                return r or None
    return None


def _ler_geracao9(vaga: int, conta: bool) -> Callable[[bytes], tuple[Pokemon | None, ...] | None]:
    """``vaga``: bytes de cada espaço; ``conta``: 4 bytes no fim, o primeiro com quantos há na equipe."""
    def ler(c: bytes) -> tuple[Pokemon | None, ...] | None:
        if not any(c[-_HASH:]):  # o arquivo é gravado do começo ao fim: sem o hash, ficou pela metade
            return None
        b = _bloco_da_equipe(c)
        if b is None or len(b) != vaga * VAGAS + 4 * conta:
            return None
        n = b[vaga * VAGAS] if conta else VAGAS
        if n > VAGAS:
            return None
        return tuple(_pokemon(b[i * vaga:(i + 1) * vaga], _GERACAO9) if i < n else None for i in range(VAGAS))
    return ler


# ---------------------------------------------------------------- Let's Go


_LG_TAMANHO, _LG_TABELA = 0x100000, 0xB8610
_LG_EQUIPE, _LG_LISTA, _LG_POKEMON, _LG_LUGARES = 0x5A00, 0x5C00, 260, 1000


def _crc16_arc(b: bytes) -> int:
    r = 0
    for x in b:
        r = r >> 8 ^ _CRC[(r ^ x) & 0xFF]
    return r


def _crc_tabela() -> tuple[int, ...]:
    out = []
    for v in range(256):
        for _ in range(8):
            v = v >> 1 ^ (0xA001 if v & 1 else 0)
        out.append(v)
    return tuple(out)


_CRC = _crc_tabela()


def _ler_letsgo(c: bytes) -> tuple[Pokemon | None, ...] | None:
    if len(c) != _LG_TAMANHO or c[_LG_TABELA:_LG_TABELA + 4] != b"FEEB":
        return None
    # tabela: (tamanho u32, número u16, CRC u16) por bloco; os blocos vêm em ordem, de 512 em 512 bytes
    conferir, pos = {_LG_EQUIPE, _LG_LISTA}, 0
    for i in range(32):
        o = _LG_TABELA + 4 + 8 * i
        tam = _u32(c, o)
        if not tam or _u16(c, o + 4) != i or pos + tam > _LG_TABELA:
            break
        if pos in conferir:
            if _crc16_arc(c[pos:pos + tam]) != _u16(c, o + 6):
                return None
            conferir.discard(pos)
        pos += (tam + 511) // 512 * 512
    if conferir:
        return None
    out: list[Pokemon | None] = []
    for i in range(VAGAS):
        k = _u16(c, _LG_EQUIPE + 2 * i)  # 1001 = espaço vazio
        o = _LG_LISTA + k * _LG_POKEMON
        out.append(_pokemon(c[o:o + _LG_POKEMON], _LETSGO) if k < _LG_LUGARES else None)
    return tuple(out)


# ---------------------------------------------------------------- tudo junto


JOGOS: dict[str, Jogo] = {j.chave: j for j in (
    Jogo("scarlet", 0x0100A3D008C5C000, "main", re.compile("scarlet"), _ler_geracao9(344, True)),
    Jogo("violet", 0x01008F6008C5E000, "main", re.compile("violet"), _ler_geracao9(344, True)),
    Jogo("legends-za", 0x0100F43008C44000, "main", re.compile("legendsza"), _ler_geracao9(480, False)),
    Jogo("letsgo-pikachu", 0x010003F003A34000, "savedata.bin", re.compile("letsgo.*pikachu"), _ler_letsgo),
    Jogo("letsgo-eevee", 0x0100187003A36000, "savedata.bin", re.compile("letsgo.*eevee"), _ler_letsgo),
)}


def equipe_dos_bytes(chave: str, c: bytes) -> Equipe | None:
    """A equipe de um save já na memória; None se algo não bate. Nunca levanta exceção."""
    jogo = JOGOS.get(chave)
    if jogo is None:
        return None
    try:
        vagas = jogo.leitor(c)
    except (_Ruim, ArithmeticError, LookupError, ValueError):
        return None
    return Equipe(chave, vagas) if vagas is not None else None


def ler_equipe(chave: str, raiz: _Raiz = None, extras: tuple[str, ...] = ()) -> Equipe | None:
    """Acha o save do jogo, copia para a memória e lê. Custa dezenas de ms: fora da thread da interface."""
    arq = achar_save(chave, raiz, extras)
    c = ler_bytes(arq) if arq is not None else None
    return equipe_dos_bytes(chave, c) if c is not None else None


__all__ = [
    "JOGOS", "VAGAS", "YUZU", "Equipe", "Jogo", "Pokemon", "achar_save", "assinatura", "equipe_dos_bytes",
    "jogo_da_linha", "lembradas", "lembrar", "ler_bytes", "ler_equipe", "raizes", "raizes_yuzu",
    "ultimo_jogado"
]
