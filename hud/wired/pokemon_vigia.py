"""Vigia do save de Pokémon: avisa quando a equipe mudou. Uma thread, sem Qt.

O HUD chama ``ver(emulacao)`` a cada amostra (barato; não lê disco) e olha ``versao``: mudou, ``equipe`` é
outra. ``ao_mudar`` é opcional e **roda na thread do vigia**; para a interface, só emita um sinal do Qt ali.

Qual save (decisão do Pedro em 2026-12-03, revista em 2026-12-04):

- um Pokémon que o leitor conhece aberto no Ryujinx ou num emulador da família do yuzu (Eden, Citron…): o save
  dele (e a pasta de dados da linha de comando, se for um Ryujinx portátil, que fica lembrada);
- nenhum Pokémon aberto: nenhuma equipe. As bandeiras são do jogo aberto (e do cenário Pokémon), não do
  santuário de todo dia;
- outro Pokémon aberto (outro emulador, ROM que o leitor não conhece): nenhuma equipe.

Ao passar de um para outro, a equipe à vista fica até a nova ser lida (o mesmo time não enrola e desce de
novo). Em cada um:

- lê o último save logo;
- a cada ``PASSO_S`` olha a data do arquivo. Mudou: espera ``ASSENTO_S`` sem mudança e lê;
- leitura ruim (save no meio, formato desconhecido): fica a última equipe boa e tenta até ``TENTATIVAS`` vezes
  o mesmo arquivo; depois só quando ele mudar;
- não há save desse jogo: ``equipe`` volta a None.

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

    def __init__(self, chave: str, raiz: str | os.PathLike[str] | None = None, extras: tuple[str, ...] = ()
                 ) -> None:
        self.chave, self.raiz, self.extras = chave, raiz, extras
        self.sem_save = False  # a última olhada não achou save deste jogo
        self.equipe: ps.Equipe | None = None
        self._vista: tuple | None = None    # a última assinatura olhada
        self._desde = 0.0                   # quando ela apareceu
        self._lida: tuple | None = None     # a última lida com sucesso (ou desistida)
        self._falhas = 0

    def passo(self, agora: float) -> ps.Equipe | None:
        arq = ps.achar_save(self.chave, self.raiz, self.extras)
        self.sem_save = arq is None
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
        self._alvo: tuple | None = None  # ("aberto", chave, pasta de dados)
        self._fim: threading.Event | None = None  # da thread atual

    @staticmethod
    def alvo_de(emulacao) -> tuple | None:
        """O que vigiar com ``emulacao`` aberta (``emulador.Emulacao`` ou None)."""
        if emulacao is None or not emulacao.pokemon:
            return None
        # Ryujinx e a família do yuzu (Eden etc.) guardam o save do mesmo jeito; os outros, noutro formato
        leitor = emulacao.emulador.startswith("ryujinx") or emulacao.emulador in ps.YUZU
        jogo = emulacao.jogo if leitor else None
        return ("aberto", jogo, getattr(emulacao, "dados", None)) if jogo is not None else None

    def ver(self, emulacao) -> None:
        """``emulador.Emulacao`` aberto agora, ou None."""
        self._trocar(self.alvo_de(emulacao) if self.ligado else None)

    def parar(self) -> None:
        self._trocar(None)

    def _trocar(self, alvo: tuple | None) -> None:
        if alvo == self._alvo:
            return
        self._alvo = alvo
        if self._fim is not None:
            self._fim.set()
            self._fim = None
        if alvo is None:
            self._publicar(None, None)
            return
        self._fim = threading.Event()
        threading.Thread(target=self._rodar, args=(alvo, self._fim), name="pokemon-vigia",
                         daemon=True).start()

    def _publicar(self, equipe: ps.Equipe | None, fim: threading.Event | None) -> None:
        with self._trava:
            if fim is not None and fim.is_set():  # o jogo fechou durante a leitura
                return
            if equipe == self.equipe:  # a mesma (outra thread leu o mesmo save): nada muda na tela
                return
            self.equipe = equipe
            self.versao += 1
        if self._ao_mudar is not None:
            self._ao_mudar(equipe)

    def _rodar(self, alvo: tuple, fim: threading.Event) -> None:
        extras = (alvo[2],) if alvo[0] == "aberto" and alvo[2] else ()
        if extras:
            ps.lembrar(extras[0])
        olheiro: Olheiro | None = None
        while not fim.is_set():
            try:
                chave = alvo[1]
                if chave is None:
                    self._publicar(None, fim)
                else:
                    if olheiro is None or olheiro.chave != chave:
                        olheiro = Olheiro(chave, self.raiz, extras)
                    nova = olheiro.passo(time.time())
                    if nova is not None:
                        self._publicar(nova, fim)
                    elif olheiro.sem_save:
                        self._publicar(None, fim)
            except Exception as e:  # noqa: BLE001 - o vigia nunca derruba o HUD; só o tipo, sem dados do save
                log.warning("pokémon: o vigia do save falhou (%s)", type(e).__name__)
            fim.wait(self.passo_s)


__all__ = ["ASSENTO_S", "PASSO_S", "TENTATIVAS", "Olheiro", "Vigia"]
