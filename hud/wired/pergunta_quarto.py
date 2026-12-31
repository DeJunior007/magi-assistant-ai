"""A pergunta dela com botões no quarto (leva 3, P1): "Quer um som?" → "Quero" / "Agora não".

Vem do núcleo (``ask``) e usa a caixa da conversa (``santuario_dialogo``), com duas diferenças:

- **aparece com jogo aberto**: é a hora em que ela mais pergunta. O HUD está no outro monitor e a janela não
  aceita foco, então o clique não tira o jogo da frente. Parada, a caixa não custa quadro nenhum;
- **a voz não a fecha**: ela aparece enquanto ela ainda fala, e o microfone segue ouvindo. Quem responder
  primeiro ganha: respondida por voz, o núcleo manda ``ask_end`` e a caixa some.

O X, clicar fora ou o prazo (``ttl``) somem com ela sem fala e sem contar como recusa. Se ela falar outra
coisa no meio, a caixa dá a vez ao balão e volta depois, se ainda houver tempo. Com o HUD sem dar para ver
(abrindo, coberto, noutra tela), espera; vencida, some calada.
"""

from __future__ import annotations

import logging
import time

from . import santuario_dialogo as sd

log = logging.getLogger(__name__)

SEGURA_S = 20.0  # ela não começa outra rotina com a pergunta no ar (renovado a cada passo)
RESPOSTAS = ("yes", "no")


class PerguntaQuarto:
    """``conversa``: a ``ConversaQuarto``, dona da caixa. ``hud``: o mesmo dela, mais ``bridge``."""

    def __init__(self, conversa) -> None:
        self.conversa, self.hud = conversa, conversa.hud
        self.msg: dict | None = None  # a pergunta sem resposta
        self.ate = 0.0
        self.caixa = None  # a caixa em que ela está agora; ``None`` = esperando a vez
        self._cedeu = False  # ela falou outra coisa: só volta quando a fala acabar

    @property
    def no_ar(self) -> bool:
        return self.caixa is not None

    def chegou(self, msg: dict) -> None:
        """``ask``: a pergunta nova toma o lugar da que estava (o núcleo já não aceita a velha)."""
        if self.conversa.aberta and not self.no_ar:
            self.conversa.sair("interrompida")
        self._recolher()
        self.msg, self.ate, self._cedeu = msg, time.monotonic() + float(msg["ttl"]), False
        self.tick(time.monotonic())

    def acabou(self, qid: str | None = None) -> None:
        """``ask_end`` (ou o núcleo caiu, sem ``qid``): respondida por voz ou noutro lugar."""
        if self.msg is not None and qid in (None, self.msg["id"]):
            self.msg = None
            self._recolher()

    def outra_fala(self) -> None:
        """Ela vai dizer outra coisa (a legenda da pergunta chega sempre antes do ``ask``)."""
        if self.no_ar:
            self._cedeu = True
            self._recolher()

    def tick(self, mono: float) -> bool:
        """A cada segundo; ``True`` = a caixa é da pergunta."""
        if self.msg is None:
            return False
        if mono >= self.ate:
            self.acabou()
            return False
        if self.no_ar and self.caixa.fase in (None, "fechando"):  # alguém fechou por fora
            self.caixa = None
        if not self.no_ar and self._pode():
            self._mostrar()
        if self.no_ar and (d := self.hud.wired.condessa_diretor) is not None:
            d.segurar(SEGURA_S)
        return self.no_ar

    def responder(self, r: int | str) -> None:
        """O que a caixa devolveu: o índice do botão ou ``"fechar"``."""
        msg, self.msg = self.msg, None
        if msg is None:
            return
        v = RESPOSTAS[r] if isinstance(r, int) and r < len(RESPOSTAS) else "skip"
        self.hud.bridge.send_cmd("answer", {"id": msg["id"], "v": v})
        if isinstance(r, int):
            self.caixa.marcar(r)
        self._recolher()
        if v == "yes":
            self.conversa._no_corpo("feliz")

    # ---------------------------------------------------------------- por dentro

    def _pode(self) -> bool:
        h = self.hud
        if h.tela() is None or not h.a_vista() or getattr(h, "abertura", None) is not None:
            return False
        if self._cedeu and (h.wired.magui_state in ("listening", "thinking", "speaking")
                            or h.wired.main.balao_visivel(h.wired.snap)):
            return False
        return not self.conversa.aberta

    def _mostrar(self) -> None:
        m, scr = self.msg, self.hud.tela()
        scr.calar_fala(m["text"])
        if self.conversa._mostrar(sd.Menu((m["yes"], m["no"]), texto=m["text"],
                                          jeito=self.conversa.memoria.vinculo.jeito())):
            self.caixa = scr.caixa

    def _recolher(self) -> None:
        c, self.caixa = self.caixa, None
        if c is not None:
            c.fechar(time.monotonic())


__all__ = ["PerguntaQuarto"]
