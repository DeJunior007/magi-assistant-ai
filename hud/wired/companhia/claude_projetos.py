"""O que ela pode dizer de cada projeto, de um arquivo local (fora do repositório, que é público).

``~/.config/magi/claude-projetos.toml`` (ou ``$MAGI_CLAUDE_PROJETOS``); sem o arquivo, todo projeto é
"um projeto", sem nome, sem nota e sem brincadeira:

```toml
notas = "~/pasta/das/notas"         # uma nota por projeto: <pasta>.md, com a seção "Pendências"
raizes = ["~/codigo"]               # onde ficam os repositórios (só para perguntar da CI)
[nomes]
minha-pasta = "o site"              # pasta = como ela fala; quem não está aqui não tem nome dito
[main_normal]
pastas = ["minha-pasta"]            # push direto na main é o normal daqui: ela não comenta
```
"""

from __future__ import annotations

import os
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

ARQUIVO = Path("~/.config/magi/claude-projetos.toml")
SEM_NOME = "um projeto"
NOTA_MAX = 256 * 1024
PENDENCIA_MAX = 40  # a fala inteira cabe em 70 letras
_TITULO = re.compile(r"^#+\s*(.*)$")
_PENDENCIAS = re.compile(r"pend[eê]nci|o que falta|\bfalta|pr[oó]ximos passos|a fazer", re.I)
_ITEM = re.compile(r"^(?:[-*]|\d+[.)])\s+(?:\[( |x|X)\]\s+)?(.+)$")
_FEITO = re.compile(r"^~~|^✅|^\**(?:feito|resolvid|conclu[ií]d)", re.I)
_PRIVADO = re.compile(r"https?:|@|/|\\|`|\b\d{1,3}(?:\.\d{1,3}){3}\b|senha|token|chave|secret|R\$", re.I)


@dataclass(frozen=True)
class Nota:
    pendencias: tuple[str, ...]  # textos curtos, na ordem da nota; o que não dá para dizer vem vazio
    data: str | None  # ``atualizado:`` da nota, AAAA-MM-DD


class Projetos:
    def __init__(self, arquivo: Path | None = None) -> None:
        self.arquivo = Path(arquivo or os.environ.get("MAGI_CLAUDE_PROJETOS") or ARQUIVO).expanduser()
        self._mtime: int | None = None
        self._dados: dict = {}

    def _ler(self) -> dict:
        try:
            m = self.arquivo.stat().st_mtime_ns
            if m != self._mtime:
                self._mtime = m
                self._dados = tomllib.loads(self.arquivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self._dados = {}
        return self._dados

    def _tabela(self, nome: str) -> dict:
        t = self._ler().get(nome)
        return t if isinstance(t, dict) else {}

    def conhecido(self, proj: str) -> bool:
        return isinstance(self._tabela("nomes").get(proj), str)

    def falar(self, proj: str) -> str:
        """Como ela chama o projeto; fora da lista, "um projeto"."""
        return self._tabela("nomes")[proj] if self.conhecido(proj) else SEM_NOME

    def main_normal(self, proj: str) -> bool:
        pastas = self._tabela("main_normal").get("pastas")
        return isinstance(pastas, list) and proj in pastas

    def raizes(self) -> list[Path]:
        r = self._ler().get("raizes")
        return [Path(x).expanduser() for x in r if isinstance(x, str)] if isinstance(r, list) else []

    def nota(self, proj: str) -> Nota | None:
        """As pendências da nota; só de projeto que está na lista."""
        pasta = self._ler().get("notas")
        if not isinstance(pasta, str) or not self.conhecido(proj) or Path(proj).name != proj:
            return None
        try:
            with (Path(pasta).expanduser() / f"{proj}.md").open(encoding="utf-8", errors="replace") as f:
                return ler_nota(f.read(NOTA_MAX))
        except OSError:
            return None


def ler_nota(texto: str) -> Nota | None:
    """Itens da primeira seção de pendências (caixa marcada e item riscado não contam)."""
    data = re.search(r"^atualizado:\s*(\d{4}-\d\d-\d\d)", texto, re.M)
    dentro, itens = False, []
    for linha in texto.splitlines():
        if t := _TITULO.match(linha):
            if itens:
                break
            dentro = bool(_PENDENCIAS.search(t[1]))
        elif dentro and (m := _ITEM.match(linha)) and m[1] not in ("x", "X") and not _FEITO.match(m[2]):
            itens.append(dizivel(m[2]))
    return Nota(tuple(itens), data[1] if data else None) if itens else None


def dizivel(item: str) -> str:
    """O item curto o bastante para um balão, ou vazio: endereço, caminho, valor e segredo não se diz."""
    item = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", item)
    if _PRIVADO.search(item):  # o item inteiro: o pedaço cortado engana
        return ""
    negrito = re.match(r"\*\*(.+?)\*\*", item)
    item = re.split(r"[.:;(—–]", negrito[1] if negrito else item, maxsplit=1)[0]
    item = re.sub(r"[*_{}]", "", item).strip(" ,")
    if not item or len(item) > PENDENCIA_MAX:
        return ""
    primeira = item.split()[0]
    return item if primeira[1:] != primeira[1:].lower() else item[0].lower() + item[1:]


__all__ = ["SEM_NOME", "Nota", "Projetos", "dizivel", "ler_nota"]
