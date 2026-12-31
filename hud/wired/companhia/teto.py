"""Quando a Condessa pode puxar assunto (s3, s5, s6) e o registro do que saiu e do que foi barrado (b9).

``tipo`` é o assunto (a chave da fala, ``"v1"``), com a classe na frente quando não é um balão comum:
``"clique:c3"`` responde a um gesto dele (sempre pode, não conta) e ``"serio:k4"`` é aviso sério (fura tudo,
mas conta no dia). Sair da conversa por "tchau", fechar ou deixar o tempo passar não é recusa: só
``agora_nao`` conta como uma.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Iterable
from pathlib import Path

from .. import gravador
from .baralho import _numero, _tabela, ler_estado

HORA = 3600.0
DIA = 86400.0
POR_DIA = 14  # puxados por ela
POR_HORA = {"a_toa": 3, "trabalho": 2, "madrugada": 1, "foco": 0, "jogo": 0, "chamada": 0,
            "jogando": 0, "no_flow": 0}  # os dois últimos: nomes de vida.Momento
OUTRA = 2  # situação fora da tabela
VIRA_H = 4  # o dia dela vira às 4h, como o do placar
SILENCIO_S = HORA  # "shh", "agora não" e os dois ignorados
RECUSAS = 2
MUDO_S = 7 * DIA
RECUSA_VALE_S = 30 * DIA  # recusa mais velha que isso não soma com a nova
IGNORADOS = 2
GIRO_BYTES = 512 * 1024
REPETE_S = 60.0  # a mesma barrada dentro disso não ganha outra linha


def _partes(tipo: str) -> tuple[str, str]:
    """(classe, assunto): classe ``clique``, ``serio`` ou vazia."""
    classe, _, assunto = tipo.partition(":")
    return (classe, assunto) if classe in ("clique", "serio") else ("", tipo)


def _nome(texto) -> str:
    """Só nome de coisa entra no registro, nunca frase."""
    return re.sub(r"[^\w.:-]+", "_", str(texto or ""))[:48]


def ler_registro(arq: Path) -> list[dict]:
    """As linhas do registro, o arquivo girado primeiro; linha quebrada é pulada."""
    linhas = []
    for a in (arq.with_name(arq.name + ".1"), arq):
        try:
            texto = a.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for crua in texto.splitlines():
            try:
                linha = json.loads(crua)
            except ValueError:
                continue
            if isinstance(linha, dict) and _numero(linha.get("t")):
                linhas.append(linha)
    return linhas


class Teto:
    def __init__(self, estado_file: Path, clock=time.time, registro_file: Path | None = None):
        self.estado_file = Path(estado_file)
        self.registro_file = registro_file or self.estado_file.with_name(
            self.estado_file.stem + "-registro.jsonl")
        self.clock = clock
        e = ler_estado(self.estado_file)
        saidas = e.get("saidas")
        self._saidas = [t for t in saidas if _numero(t)] if isinstance(saidas, list) else []
        self._ate = {k: v for k, v in _tabela(e, "ate").items() if _numero(v)}  # silêncio geral, por motivo
        self._mudos = {k: v for k, v in _tabela(e, "mudos").items() if _numero(v)}
        self._recusas = {k: v for k, v in _tabela(e, "recusas").items() if _numero(v)}  # a 1ª recusa
        self._ignorados = int(e["ignorados"]) if _numero(e.get("ignorados")) else 0
        self._barrada: tuple = ("", "", 0.0)

    # ---------------------------------------------------------------- pode?

    def pode(self, tipo: str, situacao: str | Iterable[str]) -> bool:
        return self.motivo(tipo, situacao) is None

    def motivo(self, tipo: str, situacao: str | Iterable[str]) -> str | None:
        """Por que não pode agora (vai no ``anotar``), ou ``None``. Com várias situações, vale a mais dura."""
        classe, assunto = _partes(tipo)
        if classe:
            return None
        agora = self.clock()
        for nome, ate in self._ate.items():
            if 0 < ate - agora <= SILENCIO_S:
                return nome
        if 0 < self._mudos.get(assunto, 0.0) - agora <= MUDO_S:
            return "recusado"
        situacoes = [situacao] if isinstance(situacao, str) else list(situacao) or ["a_toa"]
        dura = min(situacoes, key=lambda s: POR_HORA.get(s, OUTRA))
        limite = POR_HORA.get(dura, OUTRA)
        if limite == 0:
            return str(dura)
        if sum(self._dia(t) == self._dia(agora) for t in self._saidas) >= POR_DIA:
            return "dia_cheio"
        if sum(0 <= agora - t < HORA for t in self._saidas) >= limite:
            return "hora_cheia"
        return None

    @staticmethod
    def _dia(t: float) -> str:
        return time.strftime("%Y-%m-%d", time.localtime(t - VIRA_H * HORA))

    # ---------------------------------------------------------------- o que aconteceu

    def anotar(self, tipo: str, id: str, saiu: bool, motivo: str | None = None) -> None:
        """Uma linha no registro; o balão que saiu entra na conta (resposta a clique, não)."""
        agora = self.clock()
        if saiu and _partes(tipo)[0] != "clique":
            self._saidas = [t for t in self._saidas if 0 <= agora - t < 2 * DIA] + [agora]
            self._gravar()
        if not saiu:
            tipo0, motivo0, t0 = self._barrada
            if (tipo0, motivo0) == (tipo, motivo) and 0 <= agora - t0 < REPETE_S:
                return
            self._barrada = (tipo, motivo, agora)
        self._linha(tipo, id, saiu, motivo)

    def shh(self) -> None:
        """Silêncio pedido: 1 h sem puxar nada."""
        self._calar("shh")

    def agora_nao(self, tipo: str) -> None:
        """Ele dispensou o assunto: 1 h quieta; a segunda recusa do mesmo assunto o cala por 7 dias."""
        agora, assunto = self.clock(), _partes(tipo)[1]
        if 0 <= agora - self._recusas.get(assunto, -1e18) < RECUSA_VALE_S:
            del self._recusas[assunto]
            self._mudos[assunto] = agora + MUDO_S
        else:
            self._recusas[assunto] = agora
        self._ignorados = 0  # responder "agora não" é responder
        self._calar("agora_nao", tipo)

    def ignorou(self, tipo: str = "") -> None:
        """Um balão dela sumiu sem ele ligar. No segundo seguido, 1 h só no olhar, sem comentar."""
        self._ignorados += 1
        if self._ignorados >= IGNORADOS:
            self._ignorados = 0
            self._calar("ignorada", tipo)
        else:
            self._gravar()

    def reagiu(self) -> None:
        """Ele respondeu ou clicou: a conta dos ignorados recomeça."""
        if self._ignorados:
            self._ignorados = 0
            self._gravar()

    def _calar(self, motivo: str, tipo: str = "") -> None:
        self._ate[motivo] = self.clock() + SILENCIO_S
        self._gravar()
        self._linha(tipo, "", False, motivo)

    # ---------------------------------------------------------------- disco

    def _gravar(self) -> None:
        agora = self.clock()
        self._ate = {k: v for k, v in self._ate.items() if v > agora}
        self._mudos = {k: v for k, v in self._mudos.items() if v > agora}
        gravador.depois(self.estado_file, json.dumps({
            "saidas": self._saidas, "ate": self._ate, "mudos": self._mudos, "recusas": self._recusas,
            "ignorados": self._ignorados}))

    def _linha(self, tipo: str, id: str, saiu: bool, motivo: str | None) -> None:
        linha = {"t": round(self.clock()), "tipo": _nome(tipo), "id": _nome(id), "saiu": bool(saiu),
                 "motivo": _nome(motivo)}
        arq = self.registro_file
        try:
            arq.parent.mkdir(parents=True, exist_ok=True)
            if arq.exists() and arq.stat().st_size >= GIRO_BYTES:
                arq.replace(arq.with_name(arq.name + ".1"))
            with arq.open("a", encoding="utf-8") as f:
                f.write(json.dumps(linha, ensure_ascii=False) + "\n")
        except OSError:
            pass
