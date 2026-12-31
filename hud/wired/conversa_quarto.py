"""A conversa com escolhas no quarto (condessa-companhia, A6): liga a caixa (``santuario_dialogo``), a cena
(``companhia.dialogo``) e o corpo dela.

- **Ele puxa**: o botão direito nela (ou o clique duplo) abre o menu ("Conversar", "Só passei pra dar oi",
  "Nada, esquece").
- **Ela puxa**: no máximo um convite por dia, num balão; clicar nela ou no balão aceita, não clicar não
  é nada.
- **Sair**: a última opção, o X, Esc, clicar fora, um jogo abrindo, ela sendo chamada por voz ou 90 s sem
  resposta. Só o "tchau" clicado tem despedida, e ela sai no balão.
- **Ela pergunta** ("Quer um som?"): a mesma caixa, com outras regras (``pergunta_quarto``).

``hud`` é o que este arquivo usa do HUD: ``wired``, ``tela()`` (a do quarto, ou ``None``), ``jogando()``,
``a_vista()`` e ``falar_ja(texto)``.
"""

from __future__ import annotations

import logging
import random
import time

from . import santuario_dialogo as sd
from .companhia.dialogo.escolha import conversar, convidar
from .pergunta_quarto import PerguntaQuarto

log = logging.getLogger(__name__)

CONVITE_VALE_S = 180.0  # quanto tempo clicar nela ainda aceita o convite
CONVITE_A_CADA_S = 60.0  # de quanto em quanto tempo ela pensa em convidar
CONVITE_ESPERA_S = 600.0  # o HUD abriu agora: antes disso, nada de convite
MENU_S = 90.0  # o menu esquecido fecha
SEGURA_S = 20.0  # ela não começa outra rotina enquanto conversa (renovado a cada passo)
TIPO_CONVITE = "convite"

#: o gesto escrito na cena → o do corpo (``companhia.corpo.GESTOS``)
GESTO = {"acenar": "acenar", "orgulhosa": "orgulhosa", "pulinho": "pular", "happy": "feliz",
         "confused": "confusa", "alert": "alerta", "thinking": "pensar", "listening": "ouvir",
         "emburrada": "emburrar", "rindo": "rir", "envergonhada": "envergonhar", "bocejo": "bocejar",
         "piscadinha": "piscar", "pensando": "pensar", "brava": "brava", "surpresa": "surpresa",
         "triste": "triste", "olhar": "olhar", "virar": "olhar"}
#: os que são uma rotina inteira: ela vai depois que a caixa fecha
ROTINA = {"cha": "cha", "digitar": "pc", "pc": "pc", "parapeito": "parapeito", "onigiri": "onigiri"}

OI = ("Oi. Anotei a visita.", "Oi! Volta quando quiser, eu moro aqui.", "Oi. Era isso? Adorei.",
      "Visita curta, nota alta.")
SEM_ASSUNTO = (
    "Hoje eu já contei tudo. Amanhã eu invento mais.", "Acabou meu assunto. O seu eu escuto outro dia.")


class ConversaQuarto:
    def __init__(self, hud, memoria, rng: random.Random | None = None) -> None:
        self.hud, self.memoria = hud, memoria
        self.rng = rng or random.Random()
        self.conversa = None  # a cena aberta; ``None`` com a caixa viva = o menu
        self._rotina: str | None = None  # a que espera a caixa fechar
        self._convite = None
        self._convite_ate = float("-inf")
        self._convite_prox = time.monotonic() + CONVITE_ESPERA_S
        self._desde = 0.0  # quando a tela atual da caixa apareceu
        self.pergunta = PerguntaQuarto(self)  # a do núcleo, com "Quero" e "Agora não"

    # ---------------------------------------------------------------- de fora

    @property
    def caixa(self):
        """A caixa, se está na tela."""
        c = getattr(self.hud.tela(), "caixa", None)
        return c if c is not None and c.viva else None

    @property
    def aberta(self) -> bool:
        c = self.caixa
        return c is not None and c.fase != "fechando"

    def abrir_menu(self) -> bool:
        """O clique duplo nela. ``False`` = agora não dá (ela diz a fala do clique)."""
        self.hud.soltar_legenda()
        if self._ocupada() or self.aberta:
            w = self.hud.wired
            log.info("conversa: o menu não abriu (aberta=%s jogo=%s à vista=%s voz=%s legenda=%s)", self.aberta,
                     self.hud.jogando(), self.hud.a_vista(), w.magui_state, w.caption is not None)
            return self.aberta
        self._convite = None
        self.conversa = None
        return self._mostrar(sd.menu(jeito=self.memoria.vinculo.jeito()))

    def aceitar(self, mono: float | None = None) -> bool:
        """Ele clicou nela ou no balão logo depois de um convite: começa a cena que ela ofereceu."""
        mono = time.monotonic() if mono is None else mono
        convite, self._convite = self._convite, None
        if convite is None or mono > self._convite_ate or self._ocupada() or self.aberta:
            return False
        self.memoria.teto.reagiu()
        from .companhia.dialogo.motor import Conversa

        return self._comecar(Conversa(convite.cena, self.memoria.vinculo, clock=self.memoria.clock,
                                      rng=self.rng, saidas=self.memoria.saidas))

    def responder(self, r: int | str | None) -> None:
        """O que a caixa devolveu: o índice da opção, ``"fechar"`` ou ``None``."""
        c = self.caixa
        if c is None or r is None:
            return
        if self.pergunta.no_ar:
            self.pergunta.responder(r)
        elif r == "fechar":
            self.sair("fechou")
        elif self.conversa is None:
            self._do_menu(int(r))
        else:
            c.marcar(int(r))
            self._passo(self.conversa.escolher(int(r)))

    def sair(self, motivo: str) -> None:
        """Fecha sem despedida falada (X, fora, jogo, voz)."""
        if self.conversa is not None:
            self.memoria.saiu_em = self.memoria.clock()
            self._passo(self.conversa.sair(motivo))
        self._fechar()

    def tick(self, mono: float) -> None:
        """A cada segundo: o tempo sem resposta, o que interrompe, a rotina que espera e o convite."""
        if self.pergunta.tick(mono):
            return
        if self.aberta:
            if self._ocupada():
                self.sair("interrompida")
                return
            d = self.hud.wired.condessa_diretor
            if d is not None:
                d.segurar(SEGURA_S)
            if self.conversa is not None:
                self._passo(self.conversa.tick())
            elif mono - self._desde >= MENU_S:  # o menu esquecido
                self._fechar()
            return
        if self._rotina is not None and self.caixa is None:
            nome, self._rotina = self._rotina, None
            self._ir(nome)
        if self._convite is not None and mono > self._convite_ate:
            self._convite = None
            self.memoria.teto.ignorou(TIPO_CONVITE)
        if mono >= self._convite_prox:
            self._convite_prox = mono + CONVITE_A_CADA_S
            self._convidar(mono)

    # ---------------------------------------------------------------- por dentro

    def _ocupada(self) -> bool:
        """Não dá para conversar: jogo, voz ou resposta do núcleo no ar, ela dormindo, a tela apagada."""
        w, d = self.hud.wired, self.hud.wired.condessa_diretor
        return (self.hud.tela() is None or self.hud.jogando() or not self.hud.a_vista()
                or w.magui_state in ("listening", "thinking", "speaking") or w.caption is not None
                or bool(d is not None and d.no_sono and not d.chamada))

    def _mostrar(self, tela) -> bool:
        scr = self.hud.tela()
        if scr is None or not hasattr(scr, "caixa"):
            return False
        self._desde = time.monotonic()
        scr.caixa_situar()
        scr.caixa.mostrar(tela, self._desde)
        return True

    def _fechar(self) -> None:
        c = self.caixa
        if c is not None:
            c.fechar(time.monotonic())
        self.conversa = None

    def _do_menu(self, i: int) -> None:
        if i == 0:
            m = self.memoria
            c = conversar(m.cenas.values(), m.vinculo, m.saidas, self.rng)
            if c is not None:
                self.caixa.marcar(0)
                self._comecar(c)
                return
            self._fechar()
            self._falar(self.rng.choice(SEM_ASSUNTO), "envergonhar")
            return
        self._fechar()
        if i == 1:
            self._falar(self.rng.choice(OI), "acenar")

    def _comecar(self, conversa) -> bool:
        self.conversa = conversa
        self._passo(conversa.abrir())
        return True

    def _passo(self, tela) -> None:
        """Uma tela da conversa: vai para a caixa, ou, se acabou, a despedida vai para o balão."""
        if tela is None:
            return
        self._gesto(tela.gesto)
        if self.conversa is not None and self.conversa.aberta:
            self._mostrar(tela)
            return
        self._fechar()
        self.memoria.saiu_em = self.memoria.clock()
        if tela.texto:
            self._falar(tela.texto)

    def _falar(self, texto: str, gesto: str | None = None) -> None:
        if gesto:
            self._no_corpo(gesto)
        self.hud.falar_ja(texto)

    def _gesto(self, nome: str | None) -> None:
        self._rotina = ROTINA.get(nome)  # a do último passo é a que vale
        if nome in GESTO:
            self._no_corpo(GESTO[nome])

    def _no_corpo(self, nome: str) -> None:
        """Só se ela está de pé e livre: numa cena, gesto nenhum a tira do sofá ou do parapeito."""
        w = self.hud.wired
        d = w.condessa_diretor
        if d is not None and d.livre:
            w.gesto(nome, "clique:conversa", prio=2)

    def _ir(self, nome: str) -> None:
        d = self.hud.wired.condessa_diretor
        if d is None or not d.livre or self._ocupada():
            return
        ponto = d.pontos_rotina.get(nome)
        if nome in d.rotinas and ponto is not None and d.alcanca_ponto(ponto):
            d.iniciar_rotina(nome)

    def _convidar(self, mono: float) -> None:
        from .companhia.teto import POR_HORA

        w, m = self.hud.wired, self.memoria
        if self._ocupada() or w.snap.caption is not None:
            return
        d = w.condessa_diretor
        situacao = w.reactor._situacao(TIPO_CONVITE)
        if (d is None or not d.livre or d.noite or d.noite_dormir
                or any(POR_HORA.get(s) == 0 for s in situacao) or not m.teto.pode(TIPO_CONVITE, situacao)):
            return
        convite = convidar(m.cenas.values(), m.vinculo, (), m.saidas, self.rng)
        if convite is None:
            return
        self._gesto(convite.gesto or "acenar")
        if self.hud.falar_ja(convite.texto):
            self._convite, self._convite_ate = convite, mono + CONVITE_VALE_S
            m.teto.anotar(TIPO_CONVITE, convite.cena.id, True)


__all__ = ["GESTO", "ROTINA", "ConversaQuarto"]
