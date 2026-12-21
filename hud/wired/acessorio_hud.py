"""I1 do SDD condessa-acessorios: o jogo aberto → acessório e visual da Condessa no palco.

``Acessorios(ator).atualizar(steam_app, emulacao, mono)`` a cada ciclo do chip (``WiredHUD.set_jogo``):
``acessorio_regra.jogos_do_estado`` → ``Seletor`` (D2, debounce D10, arte D12) → ``ator.definir_acessorio``
e ``ator.definir_visual`` (o recolor/troca do corpo de ``VISUAIS``). Devolve a ``Escolha`` (os pets dela
ficam para os P*: o Pikachu do emulador já tem o caminho próprio, ``set_emulacao``).

- **Arte (D12):** um id tem arte quando a camada tem os desenhos dele (``ator.tem_arte``) **ou** quando
  o visual dele está disponível. O visual do ``pokemon`` é o casaco azul do Ash (``visual_recolor``, só
  código, aprovado 2026-11-29) e depois a Pokébola no lugar do Pochita (``visual_pokebola``, sprite em
  ``~/.local/share/magi/acessorios/pokemon/pokebola.png``; sem ele o Pochita fica). Como o casaco não
  depende de arte, ``pokemon`` sempre tem arte: funciona antes do boné de treinador ser aprovado (a
  camada não acha ``pokemon/acessorio.json`` e não desenha peça nenhuma).
- ``MAGI_NO_ACESSORIOS=1``: nada (nem regra, nem visual). ``MAGI_ACESSORIO=<id>``: fixa o id desde já,
  sem jogo aberto (prévias; o ator já fixa a camada, isto fixa o visual), ex.: ``MAGI_ACESSORIO=pokemon``.
- A loja da Steam (``acessorio_loja.Loja``, cache em disco + rede) só é montada no primeiro appid.
- **Magia (M1):** a troca vai por ``ator.trocar_acessorio(id, visual, mono)`` (``acessorio_magia``,
  design §5): a peça antiga se desfaz, a nova surge com brilho e faíscas nas cores do acessório
  (``pokemon``: vermelho, branco e às vezes o amarelo de choque); no ``cyberpunk`` a magia é o glitch
  (``acessorio_glitch``, A3). Na partida (``MAGI_ACESSORIO``) e num
  ator sem ``trocar_acessorio``, a troca é seca.
"""
from __future__ import annotations

import logging
import os
from collections.abc import Callable

from .acessorio_regra import SAIR_S, Escolha, Seletor, jogos_do_estado

log = logging.getLogger(__name__)


def _pokemon():
    """Casaco azul (recolor por material) e depois a Pokébola no lugar do Pochita."""
    from . import visual_pokebola, visual_recolor
    return visual_recolor.compor(visual_recolor.criar("pokemon"), visual_pokebola.criar())


def _witcher():
    """Bruxo (W1, prioridade SSS): couro marrom, cabelo branco/prata, olhos de bruxo; o medalhão é a peça
    da camada (``witcher/acessorio.json``, ponto ``pescoco``, fora do repo)."""
    from . import visual_recolor
    return visual_recolor.criar("witcher")


def _cyberpunk():
    """Cyberpunk 2077 (A3): as cores da Rebecca; a troca é em glitch (``acessorio_glitch``), sem peça."""
    from . import visual_recolor
    return visual_recolor.criar("rebecca")


# id → (disponível?, criar a fn(QImage) -> QImage)
VISUAIS: dict[str, tuple[Callable[[], bool], Callable[[], Callable]]] = {
    "pokemon": (lambda: True, _pokemon),
    "witcher": (lambda: True, _witcher),
    "cyberpunk": (lambda: True, _cyberpunk),
}


class _LojaPreguicosa:
    """A ``Loja`` só nasce no primeiro appid da Steam (ela lê o cache do disco e liga a rede)."""

    def __init__(self, fabrica: Callable[[], object] | None = None):
        self._fabrica = fabrica
        self._loja = None

    def _l(self):
        if self._loja is None:
            if self._fabrica is None:
                from .acessorio_loja import Loja
                self._fabrica = Loja
            self._loja = self._fabrica()
        return self._loja

    def info(self, appid):
        return self._l().info(appid)

    def correcao(self, appid):
        return self._l().correcao(appid)


class Acessorios:
    def __init__(self, ator, loja=None, entrar: float = 5.0, sair: float = SAIR_S,
                 visuais: dict | None = None):
        self.ator = ator
        self.visuais = VISUAIS if visuais is None else visuais
        self.desligado = os.environ.get("MAGI_NO_ACESSORIOS") == "1"
        self.forcado = None if self.desligado else (os.environ.get("MAGI_ACESSORIO") or None)
        self.seletor = Seletor(loja if loja is not None else _LojaPreguicosa(), tem_arte=self.tem_arte,
                               entrar=entrar, sair=sair)
        self.escolha: Escolha | None = None
        self.aplicado: str | None = None
        self._fns: dict[str, Callable] = {}
        if self.forcado:
            self._aplicar(self.forcado)

    def tem_arte(self, id_: str) -> bool:
        try:
            if self.ator is not None and self.ator.tem_arte(id_):
                return True
        except Exception:  # noqa: BLE001 - camada quebrada: só o visual decide
            log.exception("acessorios: tem_arte(%s) do ator falhou", id_)
        v = self.visuais.get(id_)
        return bool(v and v[0]())

    def atualizar(self, steam, emulacao, mono: float, avulso: str | None = None) -> Escolha | None:
        """``steam``: ``gamerhud.steam_app()``; ``emulacao``: ``emulador.emulacao_atual()``; ``avulso``: o
        nome do MangoHud (jogo fora da Steam)."""
        if self.desligado:
            return None
        self.escolha = self.seletor.atualizar(jogos_do_estado(steam, emulacao, avulso), mono)
        self._aplicar(self.forcado or (self.escolha.acessorio if self.escolha else None), mono)
        return self.escolha

    def _visual(self, id_: str | None):
        v = self.visuais.get(id_) if id_ else None
        if v is None or not v[0]():
            return None
        if id_ not in self._fns:
            self._fns[id_] = v[1]()
        return self._fns[id_]

    def _aplicar(self, id_: str | None, mono: float | None = None) -> None:
        if id_ == self.aplicado or self.ator is None:
            return
        log.info("acessorios: %s → %s", self.aplicado, id_)
        self.aplicado = id_
        trocar = getattr(self.ator, "trocar_acessorio", None)
        if trocar is not None:
            trocar(id_, self._visual(id_), mono)
            return
        self.ator.definir_acessorio(id_)
        self.ator.definir_visual(self._visual(id_))


__all__ = ["VISUAIS", "Acessorios"]
