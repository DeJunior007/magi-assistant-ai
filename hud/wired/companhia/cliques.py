"""O que ela faz quando o Pedro clica nela (c1 a c12): o clique, a parte do corpo e a situação viram uma
``Resposta(gesto, fala, extra)``.

Puro: relógio (epoch) e ``rng`` de fora, sem Qt. O que dura entre reinícios (a raiva, os limites, as falas
já ditas, as que ele cortou) fica em ``~/.local/state/magi/condessa-cliques.json``
(``MAGI_CLIQUES_ESTADO`` muda). Número só sai lido do Snapshot;
projeto fora da lista dele (``projetos_dele``) é "um projeto".
"""

from __future__ import annotations

import copy
import json
import logging
import os
import random
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

RAJADA_S = 4.0  # entre dois cliques "seguidos"
RAJADA_SONO_S = 8.0  # dormindo, ela demora a perceber
BRAVA_S = 120.0
HORA, DIA = 3600.0, 86400.0
ORIGEM_CHANCE = 1 / 15
ESPERA_CLAUDE_S = 3 * HORA  # aviso mais velho que isto já não é "esperando você"
NOITE_BRANCA = (0, 6)  # madrugada: a brincadeira para no terceiro clique

QUENTE_C, CHEIO, VRAM_CHEIA = 85.0, 90.0, 95.0  # os mesmos limites das reações do sistema

FALAS: dict[str, tuple[str, ...]] = {
    "um": ("Oi. Pois não?",),
    "dois": ("Dois. Eu ouvi no primeiro.",),
    "tres": ("Três. Eu contei.",),
    "quatro": ("De novo? Tenho cara de botão?",),
    "dez": ("Dez cliques. Isso vai para o relatório.",),
    "dez-de-novo": ("Dez outra vez. Hoje eu não caio nessa.",),
    "madrugada": ("De madrugada eu paro de contar no três.",),
    "passou": ("Pronto. Passou. Não abusa.",),
    "rosto": ("Dedo na tela, não na minha cara.",),
    "cabelo": ("Demora duas horas. Não encosta.",),
    "botas": ("Lustrei hoje. Admira de longe.",),
    "corpo": (),
    "ombro": ("Toque no ombro é assunto sério. Fala.",),
    "mao": ("Isso é um aperto de mão ou um sequestro?",),
    "rosto-2": ("De novo na cara? Você é corajoso.",),
    "cabelo-2": ("Eu avisei do cabelo.",),
    "botas-2": ("Agora vai ter que engraxar.",),
    "ombro-2": ("O outro ombro está com ciúme.",),
    "mao-2": ("Minha mão tem dona, viu?",),
    "corpo-2": ("Dois. Eu ouvi no primeiro.",),
    "leva": ("Tá. Me leva, mas eu escolho reclamar.",),
    "leva-puxa": ("Devagar! Eu vim de bota.",),
    "leva-parede": ("Aqui acaba o quarto. Eu não atravesso parede.",),
    "leva-piso": ("Outro andar? Que passeio completo.",),
    "leva-pc": ("Ah, era para eu trabalhar.",),
    "leva-gata": ("Você me trouxe para a gata. Perdoado.",),
    "leva-fogo": ("Hm, quentinho. Boa escolha.",),
    "leva-varanda": ("A vista daqui presta. Fica um pouco.",),
    "leva-casa": ("De volta ao meu lugar. E eu com fome.",),
    "leva-solta": ("Pronto? Era só isso o passeio?",),
    "gata": ("Caiu de pé. Ela ensaia isso quando ninguém olha.",),
    "gata-2": ("De novo? Ela já está pedindo milhas.",),
    "pega": ("Ei, aquele chão estava ótimo.",),
    "voa": ("Caí de pé. A gata que me ensinou.",),
    "andar": ("Existe escada, sabia?",),
    "carinho": ("Isso não muda sua nota.", "Hm. Pode continuar. Não, para.", "Bagunçou minha franja."),
    "sono": ("Zz... cinco minutos...", "Quem morreu?"),
    "acorda": ("Isso é hora?",),
    "acorda-noite": ("Isso é hora?", "Você também devia estar dormindo."),
    "pc": ("Um segundo. Tô compilando.", "Tô trabalhando. Um de nós precisa."),
    "pc-vira": ("Fala. Perdi o raciocínio mesmo.",),
    "comendo": ("É meu. Pega o seu.", "De boca cheia eu não respondo."),
    "gelo": ("Não tô falando com você.",),
    "desculpa": ("Aceito. Desta vez.",),
    "flagra": ("Perdeu alguma coisa aqui?", "Pode olhar. Eu deixo."),
    "flagra-musica": ("Não tô cantarolando. É ruído térmico.",),
    "chaveiro": ("Achou. Não conta pra ninguém.", "É da sorte. Não é fofo."),
    "origem": ("Fui rainha. Me rebaixaram pra cá. Provisório.",
               "Foi um erro de experimento. O log sumiu.",
               "Acordei no meio de uma trilha de chefe."),
    "menu": ("Fala. Tô prestando atenção.",),
}
#: a chave daqui → (chave, variante) do baralho (``persona/falas/clique*.toml``)
BARALHO = {"um": ("c1", "um"), "tres": ("c1", "tres"), "dez": ("c1", "dez"), "passou": ("c1", "passou"),
           "rosto": ("c2", "rosto"), "cabelo": ("c2", "cabelo"), "botas": ("c2", "botas"),
           "corpo": ("c2", "corpo"), "ombro": ("c2", "ombro"), "mao": ("c2", "mao"),
           **{f"{p}-2": ("c2", f"{p}-2") for p in ("rosto", "cabelo", "botas", "ombro", "mao", "corpo")},
           **{k: ("c13", k.partition("-")[2] or "leva") for k in (
               "leva", "leva-puxa", "leva-parede", "leva-piso", "leva-pc", "leva-gata", "leva-fogo",
               "leva-varanda", "leva-casa", "leva-solta")},
           **{k: ("c14", k) for k in ("gata", "gata-2", "pega", "voa", "andar")},
           "carinho": ("c3", None), "sono": ("c5", None), "pc": ("c6", None), "comendo": ("c7", None),
           "gelo": ("c8", "brava"), "desculpa": ("c8", "desculpa"), "flagra": ("c10", None),
           "flagra-musica": ("c10", "musica"), "chaveiro": ("c11", None), "origem": ("c12", None)}
#: o que o corpo faz quando o clique cai em cada região: no 1º, no 2º e no 3º seguido (cada vez pior)
GESTO_DA = {"rosto": ("surpresa", "envergonhar", "brava"), "cabelo": ("olhar", "emburrar", "brava"),
            "botas": ("orgulhosa", "confusa", "emburrar"), "ombro": ("olhar", "acenar", "surpresa"),
            "mao": ("acenar", "envergonhar", "emburrar"), "corpo": ("olhar", "confusa", "emburrar"),
            "chaveiro": ("piscar", "rir", "emburrar")}
CLAUDE_S = 1800.0  # o clique só conta do Claude de meia em meia hora; no resto, quem responde é a região
_DITA = {f for fs in FALAS.values() for f in fs}
_NUMEROS = ("zero um dois três quatro cinco seis sete oito nove dez onze doze treze quatorze quinze "
            "dezesseis dezessete dezoito dezenove vinte").split()


@dataclass(frozen=True)
class Situacao:
    """O estado dela e do PC na hora do clique."""

    modo: str = "acordada"  # "acordada" | "dormindo" | "pc" | "comendo"
    snap: object = None  # o Snapshot do HUD; None = sem leitura
    jogo: bool = False
    musica: bool = False

    @property
    def claude(self) -> bool:
        return bool(getattr(getattr(self.snap, "claude", None), "running", 0))


@dataclass(frozen=True)
class Resposta:
    """``gesto``: o nome pedido ao corpo (``WiredUI.gesto``); dormindo, ``"virar-dormindo"`` e ``"acordar"``
    (levanta, boceja e volta a dormir). ``extra``: ``"menu"`` = abrir a conversa; a ``fala`` é o que ela diz
    se ninguém abrir."""

    gesto: str | None = None
    fala: str | None = None
    extra: str | None = None


# ---------------------------------------------------------------- textos com número


def por_extenso(n: int, feminino: bool = False) -> str:
    if feminino and n in (1, 2):
        return ("uma", "duas")[n - 1]
    return _NUMEROS[n] if 0 <= n < len(_NUMEROS) else str(n)


def _minutos(s: float) -> str:
    m = max(0, int(s // 60))
    if m < 1:
        return "menos de um minuto"
    if m < 60:
        return f"{por_extenso(m)} minuto{'s' * (m > 1)}"
    h = m // 60
    return f"{por_extenso(h, True)} hora{'s' * (h > 1)}"


def _falta(s: float) -> str:
    """"Falta um minuto e dez.", de dez em dez segundos (para cima)."""
    s = max(10, -int(-s // 10) * 10)
    m, r = divmod(s, 60)
    if not m:
        return f"Faltam {por_extenso(r)} segundos."
    resto = f" e {por_extenso(r)}." if r else "."
    return f"Falta{'m' * (m > 1)} {por_extenso(m)} minuto{'s' * (m > 1)}{resto}"


def caminho_projetos() -> Path:
    env = os.environ.get("MAGI_PROJETOS_DELE")
    return Path(env).expanduser() if env else Path.home() / ".config/magi/projetos-dele.txt"


def projetos_dele(caminho: Path | None = None) -> frozenset[str]:
    """Os projetos que ela pode chamar pelo nome: um por linha, ``#`` comenta. Sem o arquivo, nenhum."""
    try:
        linhas = (caminho or caminho_projetos()).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return frozenset()
    return frozenset(x.strip().casefold() for x in linhas if x.strip() and not x.strip().startswith("#"))


def _nome(projeto, dele) -> str:
    return str(projeto) if str(projeto or "").casefold() in dele else "um projeto"


def esperando(view, agora: float) -> tuple[str, float] | None:
    """(projeto, há quantos s) do último aviso do Claude que ainda espera o Pedro; ``None`` = ninguém."""
    ev = getattr(view, "last_event", None)
    if not ev or ev[1] not in ("stop", "notify") or not 0 <= agora - ev[0] <= ESPERA_CLAUDE_S:
        return None
    if any(rodando and p == ev[2] for p, rodando, _ in getattr(view, "sessions", None) or ()):
        return None  # voltou a trabalhar
    return ev[2], agora - ev[0]


def resumo_claude(view, agora: float, dele=frozenset()) -> str:
    """As sessões do Claude em uma fala (c9)."""
    rodando = [p for p, r, _ in getattr(view, "sessions", None) or () if r]
    n = max(int(getattr(view, "running", 0) or 0), len(rodando))
    esp = esperando(view, agora)
    # sempre com o sujeito: "Dois rodando." o Pedro leu e não entendeu (2026-12-31)
    if not n:
        return "O Claude está parado. É a sua vez."

    def em(projeto) -> str:
        nome = _nome(projeto, dele)
        return "" if nome == "um projeto" else f" em {nome}"

    if n == 1:
        a = em(rodando[0]) if rodando else ""
        if esp is None:
            return f"Tem um Claude trabalhando{a}. Só esse."
        b = em(esp[0]).replace(" em ", " de ", 1)
        return f"Tem um Claude trabalhando{a}, e o{b or 'utro'} está esperando você."
    fala = f"Tem {por_extenso(n)} Claudes trabalhando"
    return fala + (f", e um esperando você há {_minutos(esp[1])}." if esp is not None else ".")


def resumo(snap, agora: float, dele=frozenset()) -> str:
    """Só o que está fora do normal e, no fim, um número bom (c4). Campo sem leitura não entra."""
    def ler(nome):
        v = getattr(snap, nome, None)
        return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None

    ruim, bom = [], []
    for campo, limite, mal, bem in (
            ("disk_pct", CHEIO, "Disco em {:.0f}%.", "Disco em {:.0f}%."),
            ("gpu_temp", QUENTE_C, "GPU a {:.0f} graus.", "GPU a {:.0f} graus."),
            ("cpu_temp", QUENTE_C, "Processador a {:.0f} graus.", "Processador a {:.0f} graus."),
            ("ram", CHEIO, "Memória em {:.0f}%.", "Memória em {:.0f}%."),
            ("vram", VRAM_CHEIA, "Memória de vídeo em {:.0f}%.", None)):
        v = ler(campo)
        if v is None:
            continue
        if v >= limite:
            ruim.append(mal.format(v))
        elif bem:
            bom.append(bem.format(v))
    if getattr(snap, "reinicio", None) is True:
        ruim.append("O PC pede para reiniciar.")
    esp = esperando(getattr(snap, "claude", None), agora)
    if not ruim and not bom:
        base = "Sem leitura do PC agora. Não vou inventar."
        return base + (f" Claude esperando você há {_minutos(esp[1])}." if esp else "")
    partes = ruim[:3]
    if esp is not None:
        nome = _nome(esp[0], dele)
        onde = "" if nome == "um projeto" else f" em {nome}"
        partes = (partes or ["PC em ordem."]) + [f"Claude esperando você{onde} há {_minutos(esp[1])}."]
    if not partes:
        partes = ["Nada pegando fogo."]
    return " ".join(partes + (bom[-1:] if ruim or esp else bom[-1:] + ["De nada."]))


# ---------------------------------------------------------------- a máquina


def caminho_padrao() -> Path:
    env = os.environ.get("MAGI_CLIQUES_ESTADO")
    return Path(env).expanduser() if env else Path.home() / ".local/state/magi/condessa-cliques.json"


class Cliques:
    """Cada método devolve a ``Resposta`` na hora; ``Resposta()`` vazia = ela não liga."""

    def __init__(self, caminho: Path | None = None, relogio=time.time, rng: random.Random | None = None,
                 dele: frozenset[str] | None = None, memoria=None) -> None:
        self.memoria = memoria  # ``companhia.memoria.Memoria``; ``None`` = só as falas daqui
        self._cartas: dict[str, str] = {}  # fala dita → id no baralho (para o ``cortar``)
        if memoria is not None:
            for chave in {c for c, _ in BARALHO.values()}:  # clique dele nunca fica sem resposta
                memoria.baralho.somar(chave, {}, repete=True)
        self.caminho = caminho or caminho_padrao()
        self.relogio, self.rng = relogio, rng or random.Random()
        self.dele = projetos_dele() if dele is None else dele
        self._n, self._ultimo, self._do_modo = 0, float("-inf"), ""
        self._antes: dict | None = None  # o estado de antes do clique que pode virar duplo
        self.vez: dict[str, float] = {}  # limite ou fala → quando saiu (epoch)
        self.cortadas: set[str] = set()
        self.brava_ate = 0.0
        self.acordou: list = ["", 0]  # (a noite, quantas vezes)
        self._ler()

    # -- estado em disco

    def _ler(self) -> None:
        try:
            d = json.loads(self.caminho.read_text(encoding="utf-8"))
            self.vez = {str(k): float(v) for k, v in d["vez"].items()}
            self.cortadas = {str(x) for x in d.get("cortadas", ())}
            self.brava_ate = float(d.get("brava_ate", 0.0))
            noite, n = d.get("acordou", ("", 0))
            self.acordou = [str(noite), int(n)]
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            log.warning("cliques: estado ilegível, começando do zero")

    def _gravar(self) -> None:
        d = {"vez": self.vez, "cortadas": sorted(self.cortadas), "brava_ate": self.brava_ate,
             "acordou": self.acordou}
        try:
            self.caminho.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self.caminho.parent, prefix=".cliques-")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False)
            os.replace(tmp, self.caminho)
        except OSError:
            log.warning("cliques: não deu para gravar o estado")

    # -- limites e falas

    def _passou(self, chave: str, s: float) -> bool:
        antes = self.vez.get(chave)
        agora = self.relogio()
        return antes is None or agora < antes or agora - antes >= s

    def _hoje(self, chave: str) -> bool:
        antes = self.vez.get(chave)
        return antes is not None and time.localtime(antes)[:3] == time.localtime(self.relogio())[:3]

    def _marcar(self, chave: str) -> None:
        self.vez[chave] = self.relogio()

    def _tirar(self, chave: str) -> str | None:
        """A fala da chave dita há mais tempo (as nunca ditas primeiro), sem as que ele cortou."""
        if self.memoria is not None and chave in BARALHO:
            nome, variante = BARALHO[chave]
            falta = max(0, round(self.brava_ate - self.relogio()))
            carta = self.memoria.baralho.tirar(nome, variante, segundos=falta or None,
                                               **self.memoria.condicoes())
            if carta is not None:
                self._cartas[carta.texto] = carta.id
                return carta.texto
        fs = [f for f in FALAS[chave] if f not in self.cortadas]
        if not fs:
            return None
        velha = min(self.vez.get(f, 0.0) for f in fs)
        f = self.rng.choice([f for f in fs if self.vez.get(f, 0.0) == velha])
        self._marcar(f)
        return f

    @property
    def brava(self) -> bool:
        return 0 < self.brava_ate - self.relogio() <= BRAVA_S

    # -- entradas

    def clique(self, parte: str | None, sit: Situacao) -> Resposta:
        """Um clique simples. Sai na hora: se vier outro logo, ``duplo`` devolve o que este gastou."""
        agora = self.relogio()
        janela = RAJADA_SONO_S if sit.modo == "dormindo" else RAJADA_S
        seguido = 0 <= agora - self._ultimo <= janela and self._do_modo == sit.modo
        self._n, self._ultimo, self._do_modo = (self._n + 1 if seguido else 1), agora, sit.modo
        self._antes = copy.deepcopy((self.vez, self.acordou))
        r = self._responder(parte, sit)
        self._gravar()
        return r

    def _responder(self, parte: str | None, sit: Situacao) -> Resposta:
        n = self._n
        if self.brava:
            fala = self._tirar("gelo") if n % 2 else None
            return Resposta("olhar", fala or _falta(self.brava_ate - self.relogio()))
        if sit.modo == "dormindo":
            return self._dormindo(n)
        if self.brava_ate:  # os dois minutos acabaram desde o último clique
            recente = 0 <= self.relogio() - self.brava_ate <= 10 * 60
            self.brava_ate = 0.0
            if recente:
                self._n = 1
                return Resposta("orgulhosa", self._tirar("passou"))
        branca = NOITE_BRANCA[0] <= time.localtime(self.relogio()).tm_hour < NOITE_BRANCA[1]
        if n == 10 and not branca:
            return self._dez()
        if parte == "chaveiro" and n < 3:
            nova = not self._hoje("chaveiro")
            if nova:
                self._marcar("chaveiro")
            return Resposta("piscar", self._tirar("chaveiro") if nova else None)
        if sit.modo == "comendo" and n < 3 and self._passou("comendo", 120):
            self._marcar("comendo")
            return Resposta(None, self._tirar("comendo"))
        parada = sit.modo == "acordada"  # no PC e comendo, gesto nenhum: não tira ela do que faz
        if sit.claude and n == 1 and self._passou("claude", CLAUDE_S):
            self._marcar("claude")
            return Resposta("pensar" if parada else None,
                            resumo_claude(sit.snap.claude, self.relogio(), self.dele))
        if sit.modo == "pc" and n <= 3:
            if n == 3 and self._passou("pc-vira", 600):
                self._marcar("pc-vira")
                return Resposta("olhar", self._tirar("pc-vira"))
            return Resposta(None, self._tirar("pc"))
        if n == 1:
            return self._primeiro(parte, sit, parada)
        if n > 3 and branca:
            return Resposta(None, self._tirar("madrugada"))
        gestos = GESTO_DA.get(parte or "corpo", GESTO_DA["corpo"])
        gesto = gestos[min(n, 3) - 1] if parada and n <= 3 else None
        if n == 2:
            chave = f"{parte or 'corpo'}-2"
            return Resposta(gesto, self._tirar(chave if chave in FALAS else "dois"))
        fala = self._tirar({3: "tres", 4: "quatro"}[n]) if n in (3, 4) else None
        return Resposta(gesto,
                        fala or f"{por_extenso(n).capitalize()}.")

    def _primeiro(self, parte: str | None, sit: Situacao, parada: bool) -> Resposta:
        gesto = GESTO_DA.get(parte or "corpo", GESTO_DA["corpo"])[0] if parada else None
        if parte in GESTO_DA and parte not in ("corpo", "chaveiro"):
            return Resposta(gesto, self._tirar(parte) or self._tirar("um"))  # a região sempre responde
        if (parada and not sit.jogo and self._passou("origem", 7 * DIA)
                and self.rng.random() < ORIGEM_CHANCE):
            self._marcar("origem")
            return Resposta("orgulhosa", self._tirar("origem"))
        fala = self._tirar("corpo") if self.rng.random() < 0.5 else None
        return Resposta(gesto, fala or self._tirar("um"))

    def levada(self, chave: str, gesto: str | None = None) -> Resposta:
        """Uma fala do passeio pela mão (``mao.Passeio``) ou de quem foi jogada para cima (``jogar``)."""
        self._n = 0
        fala = self._tirar(chave)
        self._gravar()
        return Resposta(gesto, fala)

    def _dez(self) -> Resposta:
        self._n = 0
        if not self._passou("brava", HORA):
            return Resposta("emburrar", self._tirar("dez-de-novo"))
        self._marcar("brava")
        self.brava_ate = self.relogio() + BRAVA_S
        return Resposta("brava", self._tirar("dez"))

    def _noite(self) -> str:
        return time.strftime("%Y-%m-%d", time.localtime(self.relogio() - DIA / 2))

    def _dormindo(self, n: int) -> Resposta:
        noite = self._noite()
        if self.acordou[0] != noite:
            self.acordou = [noite, 0]
        if n % 3 or self.acordou[1] >= 2:
            return Resposta("virar-dormindo", self._tirar("sono"))
        self.acordou[1] += 1
        h = time.localtime(self.relogio()).tm_hour
        return Resposta("acordar", self._tirar("acorda-noite" if h >= 22 or h < 6 else "acorda"))

    def duplo(self, sit: Situacao) -> Resposta:
        """O segundo clique de um duplo (o primeiro já teve a resposta dele)."""
        if self.brava:
            self.brava_ate, self._n = 0.0, 0
            r = Resposta("orgulhosa", self._tirar("desculpa"))
        elif sit.modo == "dormindo":
            return self.clique(None, sit)
        else:
            if self._antes is not None and self._n == 1:  # a conversa toma o lugar daquela resposta
                self.vez, self.acordou = self._antes
            self._n, self._antes = 0, None
            r = Resposta(None, self._tirar("menu"), "menu")
        self._gravar()
        return r

    def segurar(self, sit: Situacao) -> Resposta:
        """O resumo (c4), sempre que ele pedir. Dormindo ou ocupada, só a fala."""
        self._n = 0
        return Resposta("orgulhosa" if sit.modo == "acordada" else None,
                        resumo(sit.snap, self.relogio(), self.dele))

    def arrastar(self, parte: str | None, sit: Situacao) -> Resposta:
        """Carinho na cabeça (c3)."""
        if parte not in ("cabelo", "rosto"):
            return Resposta()
        if self.brava or sit.modo == "dormindo":
            r = Resposta("olhar" if self.brava else None, self._tirar("gelo" if self.brava else "sono"))
        else:
            cora = sit.modo == "acordada" and self._passou("carinho", 600)
            if cora:
                self._marcar("carinho")
            r = Resposta("envergonhar" if cora else None, self._tirar("carinho"))
        self._gravar()
        return r

    def parado(self, sit: Situacao) -> Resposta:
        """O mouse parou 3 s em cima dela (c10)."""
        if self.brava or sit.modo != "acordada" or sit.jogo or not self._passou("flagra", 600):
            return Resposta()
        self._marcar("flagra")
        fala = self._tirar("flagra-musica" if sit.musica and self.rng.random() < 0.5 else "flagra")
        self._gravar()
        return Resposta("envergonhar", fala)

    def cortar(self, fala: str | None) -> bool:
        """"Sem sentido" numa fala daqui (h10): ela não volta. False = a fala não é daqui."""
        if fala in self._cartas:
            self.memoria.baralho.cortar(self._cartas.pop(fala))
        elif fala not in _DITA:
            return False
        self.cortadas.add(fala)
        self._gravar()
        return True


__all__ = ["FALAS", "Cliques", "Resposta", "Situacao", "caminho_padrao", "esperando", "por_extenso",
           "projetos_dele", "resumo", "resumo_claude"]
