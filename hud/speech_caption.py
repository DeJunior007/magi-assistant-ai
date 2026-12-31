"""Legenda que se escreve conforme a Condessa fala (efeito máquina de escrever, sem Qt).

O núcleo manda ``{"t":"speech","text":…,"dur":…,"i":…}`` quando cada frase começa a tocar no
satélite. Aqui fica o texto já dito (frases inteiras) e a frase atual, revelada na proporção do
tempo: ``len(frase) * clamp((agora + LEAD_S - início) / dur)`` caracteres, arredondado para
palavra inteira (a palavra aparece quando ela começa a dizê-la, nunca cortada no meio).

- Sem ``dur`` na mensagem (TTS em streaming): estima ``FALLBACK_CPS`` caracteres por segundo.
- Sem nenhum ``speech`` no turno (núcleo antigo, TTS sem aviso): revela o ``subtitle`` a
  ``FALLBACK_CPS`` desde que o áudio começou (primeiro nível de boca) ou, sem boca, desde
  ``FALLBACK_WAIT_S`` depois de entrar em ``speaking``.
- Fora de ``speaking`` (a fala acabou, foi interrompida, resposta só em texto): mostra inteiro,
  como antes.
- O ``subtitle`` chega *antes* do ``speaking`` (o núcleo manda a legenda e logo depois entra na
  fala). Com ``now`` ele fica pendente por até ``PENDING_S``: se a fala começa, a legenda nova
  nasce vazia e se escreve; se vier outro estado (ou o prazo passar), aparece inteira (resposta
  só em texto). Antes, ela era pintada inteira e logo resetada pelo ``speaking`` (o "pisca").
- A estimativa sem aviso nunca encolhe o que já foi mostrado quando o primeiro ``speech`` chega.

Com ``ritmo=True`` (o HUD usa) a frase é dividida pelas **sílabas**, com uma pausa na pontuação, e não pelos
caracteres; e a boca manda: com o áudio mudo há mais de ``MUDO_S`` nenhuma palavra entra. Numa frase com
``dur`` o texto alcança o tempo do áudio quando a voz volta; sem ``dur`` (streaming) o silêncio não conta no
tempo estimado. O satélite não manda o instante de cada palavra: só o começo e a duração da frase e o volume.

Com ``texto_manda`` (o HUD liga na tela do santuário), a resposta **sem voz** também se escreve, letra a
letra, no tempo de ``fala_texto`` (a mesma lista de sílabas que a boca segue e que o som do sintetizador vai
seguir). ``escrevendo(now)`` diz se ela está "falando" assim e ``boca(now)`` a abertura da boca. Havendo voz,
vale a voz.

Com a voz **sintetizada** (``speech`` com ``ritmo``), a frase se escreve letra a letra e a boca abre nas
vogais pela lista de ``fala_texto``, com o tempo vezes ``ritmo``, desde o aviso mais ``atraso`` (``[voz]
atraso_ms``, para fone Bluetooth). O volume do som não conta. Interrompida, o que falta corre em ``CORRE_S``.

``deadline(now)`` diz quando a legenda muda de novo (próxima palavra), no máximo
``MAX_FPS`` vezes por segundo; ``None`` = parada, nada a redesenhar.
"""

from __future__ import annotations

import os
import re
import tomllib
from functools import lru_cache
from pathlib import Path

import fala_texto

LEAD_S = 0.08  # a palavra aparece um pouco antes do som
FALLBACK_CPS = 15.0  # velocidade estimada da fala sem duração (caracteres/s)
FALLBACK_WAIT_S = 1.0  # sem boca nem aviso de frase: espera a síntese antes de começar
PENDING_S = 0.6  # subtitle fora da fala espera o speaking por até isso antes de aparecer inteiro
MAX_FPS = 30.0
MUDO_S = 0.12  # silêncio maior que isso é pausa na fala, não o vão entre duas sílabas
MUDO_MAX_S = 0.8  # mais que isso sem som: o volume parou de valer (segue só pelo tempo)
BOCA_MIN = 0.02  # nível de boca que conta como som (o do ``turn_phase``)
CORRE_S = 0.2  # interrompida no pulso: o resto do texto corre
_WORD = re.compile(r"\S+")


@lru_cache(maxsize=32)
def marcas(text: str) -> tuple[tuple[float, int], ...]:
    """(fração 0..1 da frase em que a palavra começa, fim dela no texto), pelo tempo de ``fala_texto``."""
    q, total = fala_texto.instantes(text), fala_texto.duracao(text) or 1.0
    return tuple((q[m.start()] / total, m.end()) for m in _WORD.finditer(text))


def reveal_words(text: str, frac: float) -> str:
    """Prefixo de ``text`` com as palavras já alcançadas por ``frac`` (0..1) do texto: a palavra
    entra quando o ponteiro passa do seu começo, inteira."""
    if frac >= 1.0:
        return text
    if frac <= 0.0:
        return ""
    n = len(text) * frac
    end = 0
    for m in _WORD.finditer(text):
        if m.start() >= n:
            break
        end = m.end()
    return text[:end]


def _next_word_frac(text: str, frac: float) -> float | None:
    """Fração em que a próxima palavra (depois de ``frac``) entra; ``None`` = não há mais."""
    if not text:
        return None
    n = len(text) * frac
    for m in _WORD.finditer(text):
        if m.start() >= n:
            return min(1.0, (m.start() + 1e-6) / len(text))
    return None


def atraso_da_voz(caminho: Path | None = None) -> float:
    """``[voz] atraso_ms`` do ``config.toml``, em segundos; ausente ou estranho → 0."""
    if caminho is None:
        base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
        caminho = Path(os.environ.get("MAGI_CONFIG") or Path(base) / "magi" / "config.toml").expanduser()
    try:
        v = tomllib.loads(caminho.read_text(encoding="utf-8"))["voz"]["atraso_ms"]
    except (OSError, ValueError, KeyError, TypeError):
        return 0.0
    return min(400, max(0, v)) / 1000 if isinstance(v, (int, float)) else 0.0


class SpeechCaption:
    """Estado da legenda sincronizada. Chame os ``on_*`` com o relógio monotônico do HUD e
    leia ``text(now)``/``deadline(now)`` para desenhar."""

    def __init__(self, ritmo: bool = False, atraso: float = 0.0) -> None:
        self.atraso = atraso  # s entre o aviso da frase e o som no ouvido (voz sintetizada)
        self._pulso: float | None = None  # o ``ritmo`` da frase atual (``None`` = não é a sintetizada)
        self._corre: tuple[int, float] | None = None  # interrompida: (letras já mostradas, quando)
        self.texto_manda = False  # a resposta sem voz se escreve letra a letra (ver o topo do módulo)
        self._texto_em: float | None = None  # ela começou a se escrever aqui
        self._teve_voz = False  # este turno já falou: a legenda que sobra não se escreve de novo
        self.ritmo = ritmo  # sílabas, pausas e o volume da boca (ver o topo do módulo)
        self._som_em: float | None = None  # último nível de boca com som
        self._nivel_em = 0.0  # último nível de boca (com som ou não)
        self._parado = 0.0  # silêncio já descontado do tempo estimado
        self._parado_base = 0.0
        self.full = ""  # legenda do último ``subtitle`` (a fala inteira)
        self.speaking = False
        self._spoken: list[str] = []  # frases já ditas, inteiras
        self._cur: tuple[str, float, float] | None = None  # (frase, início, duração)
        self._speak_at = 0.0  # entrou em speaking
        self._mouth_at: float | None = None  # primeiro nível de boca da fala (áudio tocando)
        self._pending: tuple[str, float] | None = None  # subtitle esperando o speaking (texto, prazo)
        self._estimada = False  # a frase atual veio sem duração
        self._floor = ""  # já mostrado pela estimativa quando o 1º ``speech`` chegou (não encolhe)

    # -- eventos ---------------------------------------------------------------------------

    def _promote(self, now: float) -> None:
        if self._pending is not None:
            nova = not (self._teve_voz and self._pending[0] == self.full)
            self.full, self._corre = self._pending[0], None
            self._spoken, self._cur, self._pending = [], None, None
            self._texto_em = now if self.texto_manda and nova else None

    def on_state(self, expr: str, now: float) -> None:
        if expr == "speaking":
            if not self.speaking:  # fala nova: começa do zero
                self._promote(now)
                self.speaking, self._teve_voz, self._texto_em = True, True, None
                self._pulso = self._corre = None
                self._spoken, self._cur, self._floor = [], None, ""
                self._speak_at, self._mouth_at = now, None
                self._som_em, self._parado, self._parado_base = None, 0.0, 0.0
            return
        if self.speaking and self._pulso is not None:
            dito = self.text(now)
            self._corre = (len(dito), now) if self.full.startswith(dito) and dito != self.full else None
        self._pulso = None
        self._promote(now)  # resposta só em texto
        if expr in ("listening", "thinking"):  # o turno é outro
            self._texto_em, self._teve_voz = None, False
        self.speaking = False  # fim (ou interrupção): a legenda fica inteira

    def on_mouth(self, now: float, level: float = 1.0) -> bool:
        """Nível de boca (o áudio está tocando). ``True`` = era o primeiro da fala: a estimativa
        sem aviso de frase passa a contar daqui."""
        if self.ritmo and self.speaking:
            self._nivel_em = now
            if level > BOCA_MIN:
                self._som_em, self._parado_base = now, self._parado
            elif self._som_em is not None:
                self._parado = self._parado_base + max(0.0, min(now - self._som_em, MUDO_MAX_S) - MUDO_S)
        if self.speaking and self._mouth_at is None:
            self._mouth_at = now
            return True
        return False

    def on_subtitle(self, text: str, now: float | None = None) -> None:
        """Legenda da fala inteira. Fora da fala e com ``now``: pendente até o ``speaking`` (ou
        ``PENDING_S``); sem ``now``: vale na hora."""
        if not self.speaking and now is not None:
            self._pending = (text or "", now + PENDING_S)
            return
        self.full, self._texto_em = text or "", None
        if not self.speaking:
            self._spoken, self._cur = [], None  # resposta só em texto ou aviso: vale o subtitle

    def on_speech(self, text: str, dur: float | None, now: float, ritmo: float | None = None) -> None:
        """A frase ``text`` começa a tocar agora. ``dur`` em segundos (``None``/negativo = sem). ``ritmo``: é
        a voz sintetizada, e a tela segue a lista de sílabas com o tempo vezes ele."""
        if not self.speaking or not text.strip():
            return  # aviso atrasado de uma fala que já acabou
        if self._cur is not None:
            self._spoken.append(self._cur[0])
        elif not self._spoken:  # 1º aviso: o que a estimativa já escreveu não some
            self._floor = self.text(now)
        text = " ".join(text.split())
        self._pulso = ritmo if ritmo and ritmo > 0 else None
        if self._pulso is not None:
            self._estimada = False
            self._cur = (text, now + self.atraso, dur or fala_texto.duracao(text) * ritmo)
            return
        if dur is None or dur <= 0:
            dur = len(text) / FALLBACK_CPS
            self._estimada = True
        else:
            self._estimada = False
        self._parado = self._parado_base = 0.0
        if self._som_em is not None:
            self._som_em = now  # o silêncio entre as frases não é desta
        self._cur = (text, now, max(0.05, dur))

    def esquecer(self) -> None:
        """A fala acabou e já foi lida: a legenda sai (o núcleo não manda uma vazia no fim)."""
        self.full, self._floor, self._spoken = "", "", []
        self._cur = self._corre = self._texto_em = None

    # -- leitura ---------------------------------------------------------------------------

    def _fallback_origin(self) -> float:
        wait = self._speak_at + FALLBACK_WAIT_S
        return wait if self._mouth_at is None else min(self._mouth_at, wait)

    def _tempo(self, now: float) -> float:
        """O tempo da fala em ``now``: parado na pausa da voz (``ritmo``)."""
        if not self.ritmo or self._som_em is None:
            return now
        if self._cur is None or self._estimada:
            return now - self._parado
        mudo = now - self._som_em
        if MUDO_S < mudo < MUDO_MAX_S and now - self._nivel_em < 2 * MUDO_S:
            return self._som_em + MUDO_S
        return now

    def _revelar(self, text: str, frac: float) -> str:
        if not self.ritmo or frac >= 1.0 or frac <= 0.0:
            return reveal_words(text, frac)
        return text[:max((fim for ini, fim in marcas(text) if ini < frac), default=0)]

    def _proxima(self, text: str, frac: float) -> float | None:
        if not self.ritmo:
            return _next_word_frac(text, frac)
        return next((min(1.0, ini + 1e-6) for ini, _ in marcas(text) if ini >= frac), None)

    def _progress(self, now: float) -> tuple[str, float] | None:
        """(texto sendo revelado, fração 0..1) ou ``None`` = nada sendo revelado."""
        if not self.speaking:
            return None
        now = self._tempo(now)
        if self._cur is not None:
            text, start, dur = self._cur
            return text, (now + LEAD_S - start) / dur
        if self.full:
            origin = self._fallback_origin()
            return self.full, (now + LEAD_S - origin) * FALLBACK_CPS / max(1, len(self.full))
        return None

    def _check_pending(self, now: float) -> None:
        if self._pending is not None and not self.speaking and now >= self._pending[1]:
            self._promote(self._pending[1])

    def escrevendo(self, now: float) -> bool:
        """Ela está "falando" por texto agora (sem voz)."""
        self._check_pending(now)
        return (not self.speaking and self._texto_em is not None
                and now - self._texto_em < fala_texto.duracao(self.full))

    def no_pulso(self) -> bool:
        """Ela está falando com a voz sintetizada: a boca segue a lista, e não o volume do som."""
        return self.speaking and self._pulso is not None and self._cur is not None

    def _t(self, now: float) -> float:
        """O instante na lista da frase atual (só com ``no_pulso``)."""
        return (now - self._cur[1]) / self._pulso

    def boca(self, now: float) -> float:
        """A abertura da boca (0..1) na fala por texto ou com a voz sintetizada."""
        if self.no_pulso():
            return fala_texto.boca(self._cur[0], self._t(now))
        return fala_texto.boca(self.full, now - self._texto_em) if self.escrevendo(now) else 0.0

    def inicio_do_texto(self) -> float | None:
        """O instante 0 da lista ``fala_texto.pulsos(self.full)`` (``None`` = não é fala por texto)."""
        return self._texto_em

    def text(self, now: float) -> str:
        """Legenda a desenhar agora."""
        self._check_pending(now)
        if not self.speaking:
            if self.escrevendo(now):
                return self.full[:fala_texto.letras(self.full, now - self._texto_em)].rstrip()
            if self._corre is not None:
                n, em = self._corre
                if now < em + CORRE_S:
                    return self.full[:n + int((len(self.full) - n) * (now - em) / CORRE_S)].rstrip()
                self._corre = None
            if self.full:
                return self.full
            return " ".join([*self._spoken, *([self._cur[0]] if self._cur else [])])
        prog = self._progress(now)
        if prog is None:
            return " ".join(self._spoken)
        text, frac = prog
        if self.no_pulso():
            part = text[:fala_texto.letras(text, self._t(now))].rstrip()
        else:
            part = self._revelar(text, frac)
        if self._cur is None:
            return part
        out = " ".join(x for x in (*self._spoken, part) if x)
        if self._floor and len(out) < len(self._floor) and self._floor.startswith(out):
            return self._floor  # a fala alcança o que a estimativa já tinha mostrado
        return out

    def deadline(self, now: float) -> float | None:
        """Próximo instante em que ``text`` muda (``None`` = parada)."""
        self._check_pending(now)
        if self._pending is not None and not self.speaking:
            return max(now + 1 / MAX_FPS, self._pending[1])
        if self.escrevendo(now):
            t = now - self._texto_em
            prox = [x for x in (fala_texto.proxima(self.full, t), fala_texto.proxima_boca(self.full, t),
                                fala_texto.duracao(self.full)) if x is not None and x > t]
            return max(now + 1 / MAX_FPS, self._texto_em + min(prox) + 1e-6)
        if self._corre is not None and not self.speaking:
            return now + 1 / MAX_FPS
        if self.no_pulso():
            text, start, _ = self._cur
            t = self._t(now)
            prox = [x for x in (fala_texto.proxima(text, t), fala_texto.proxima_boca(text, t),
                                fala_texto.duracao(text)) if x is not None and x > t]
            return max(now + 1 / MAX_FPS, start + min(prox) * self._pulso + 1e-6) if prox else None
        prog = self._progress(now)
        if prog is None:
            return None
        text, frac = prog
        if self._cur is None and frac <= 0:  # fallback ainda esperando o áudio
            return max(now + 1 / MAX_FPS, self._fallback_origin() - LEAD_S)
        nxt = self._proxima(text, max(0.0, frac))
        if nxt is None:
            return None
        if self._cur is not None:
            _, start, dur = self._cur
            at = start + nxt * dur - LEAD_S
        else:
            at = self._fallback_origin() + nxt * len(text) / FALLBACK_CPS - LEAD_S
        return max(now + 1 / MAX_FPS, at + self._parado)
