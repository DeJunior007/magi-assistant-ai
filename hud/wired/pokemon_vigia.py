"""Vigia do save de Pokémon: avisa quando a equipe mudou. Thread só com o jogo aberto, sem Qt.

O HUD chama ``ver(emulacao)`` a cada amostra (barato; não lê disco) e olha ``versao``: mudou, ``equipe`` é
outra. ``ao_mudar`` é opcional e **roda na thread do vigia**; para a interface, só emita um sinal do Qt ali.

- o jogo abriu: lê o último save logo;
- a cada ``PASSO_S`` olha a data do arquivo. Mudou: espera ``ASSENTO_S`` sem mudança e lê;
- leitura ruim (save no meio, formato desconhecido): fica a última equipe boa e tenta até ``TENTATIVAS`` vezes
  o mesmo arquivo; depois só quando ele mudar;
- o jogo fechou ou trocou: ``equipe`` volta a None.

O log não diz a equipe nem o caminho.
"""
from __future__ import annotations

import logging
import os
import threading
import time
from collections.abc import Callable

from . import pokemon_save as ps

log = logging.getLogger(__name__)

PASSO_S = 5.0
ASSENTO_S = 5.0
TENTATIVAS = 3


class Olheiro:
    """A lógica de um jogo aberto, sem thread nem relógio próprios: ``passo(agora)`` (segundos, como
    ``time.time()``) devolve a equipe nova ou None se nada mudou."""

    def __init__(self, chave: str, raiz: str | os.PathLike[str] | None = None) -> None:
        self.chave, self.raiz = chave, raiz
        self.equipe: ps.Equipe | None = None
        self._vista: tuple | None = None    # a última assinatura olhada
        self._desde = 0.0                   # quando ela apareceu
        self._lida: tuple | None = None     # a última lida com sucesso (ou desistida)
        self._falhas = 0

    def passo(self, agora: float) -> ps.Equipe | None:
        arq = ps.achar_save(self.chave, self.raiz)
        ass = ps.assinatura(arq) if arq is not None else None
        if arq is None or ass is None:  # ainda sem save, ou o emulador está trocando a pasta
            return None
        if ass != self._vista:
            # na primeira olhada, um arquivo já antigo não precisa assentar
            self._desde = agora if self._vista is not None else min(agora, ass[3] / 1e9)
            self._vista, self._falhas = ass, 0
        if ass == self._lida or agora - self._desde < ASSENTO_S:
            return None
        c = ps.ler_bytes(arq)
        nova = ps.equipe_dos_bytes(self.chave, c) if c is not None else None
        if nova is None:
            self._falhas += 1
            if self._falhas >= TENTATIVAS:
                self._lida = ass
                log.info("pokémon: save ilegível; fica a última equipe até o próximo save")
            return None
        self._lida = ass
        if nova == self.equipe:
            return None
        self.equipe = nova
        return nova


class Vigia:
    """``ver`` e ``parar`` são da thread da interface e não bloqueiam; ``equipe`` e ``versao`` leem-se de
    qualquer uma."""

    def __init__(self, ao_mudar: Callable[[ps.Equipe | None], None] | None = None, *, ligado: bool = True,
                 raiz: str | os.PathLike[str] | None = None, passo_s: float = PASSO_S) -> None:
        self.ligado, self.raiz, self.passo_s = ligado, raiz, passo_s
        self.equipe: ps.Equipe | None = None
        self.versao = 0
        self._ao_mudar = ao_mudar
        self._trava = threading.Lock()
        self._jogo: str | None = None
        self._fim: threading.Event | None = None  # da thread atual

    def ver(self, emulacao) -> None:
        """``emulador.Emulacao`` aberto agora, ou None."""
        jogo = getattr(emulacao, "jogo", None) if self.ligado else None
        if jogo is not None and not emulacao.emulador.startswith("ryujinx"):
            jogo = None  # a pasta do save dos outros é diferente
        if jogo == self._jogo:
            return
        self._jogo = jogo
        if self._fim is not None:
            self._fim.set()
            self._fim = None
        self._publicar(None, None)
        if jogo is not None:
            self._fim = threading.Event()
            threading.Thread(target=self._rodar, args=(jogo, self._fim), name="pokemon-vigia",
                             daemon=True).start()

    def parar(self) -> None:
        self.ver(None)

    def _publicar(self, equipe: ps.Equipe | None, fim: threading.Event | None) -> None:
        with self._trava:
            if fim is not None and fim.is_set():  # o jogo fechou durante a leitura
                return
            if equipe is None and self.equipe is None:
                return
            self.equipe = equipe
            self.versao += 1
        if self._ao_mudar is not None:
            self._ao_mudar(equipe)

    def _rodar(self, jogo: str, fim: threading.Event) -> None:
        olheiro = Olheiro(jogo, self.raiz)
        while not fim.is_set():
            try:
                nova = olheiro.passo(time.time())
                if nova is not None:
                    self._publicar(nova, fim)
            except Exception as e:  # noqa: BLE001 - o vigia nunca derruba o HUD; só o tipo, sem dados do save
                log.warning("pokémon: o vigia do save falhou (%s)", type(e).__name__)
            fim.wait(self.passo_s)


__all__ = ["ASSENTO_S", "PASSO_S", "TENTATIVAS", "Olheiro", "Vigia"]
