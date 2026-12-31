"""Reações da Condessa ao HUD, à música e aos cliques do Pedro — só no rosto (e, raramente, uma
linha de texto na legenda). Nada aqui chama IA nem fala em voz alta.

``Reactor.observe(snap, ...)`` (1 Hz, com o Snapshot novo) e ``Reactor.on_click(alvo)`` geram uma
``Reaction``: olhos/boca da checklist (B*/C*), para onde olhar (nome de painel), humor do fundo,
efeito desenhado em código e por quanto tempo. O retrato só a usa parado (dormindo de dia);
ouvindo/falando/pensando, a reação é descartada.

Gosto, regras e falas: ``persona/condessa-gosto.toml``, decidido pelo Conselho da Condessa
(``persona/conselho/``). Gêneros por artista vêm do cache do núcleo
(``~/.local/share/magi/artist-genres.json``). O Pedro sobrepõe o que quiser em
``~/.config/magi/condessa-gosto.toml`` (mesmo formato; ``[falas] musica = false`` desliga os
comentários de música; ``[pedro] favoritas = ["artista", ...]`` nunca levam careta). As
favoritas do Spotify chegam sozinhas pelo núcleo (``~/.local/share/magi/pedro-favoritas.json``).
"""

from __future__ import annotations

import hashlib
import json
import random
import re
import time
import tomllib
import unicodedata
from collections import deque
from dataclasses import dataclass, replace
from pathlib import Path

from .reacoes import DETECTORES, det_musica, governador, humor, passivas, registro, repouso
from .reacoes import diretor as _diretor
from .reacoes import episodio as _episodio
from .reacoes import estado as _estado
from .reacoes import momento as _momento
from .reacoes import placar as _placar
from .reacoes import sem_sentido as _sem_sentido
from .reacoes import torcida as _torcida
from .reacoes.atividade import Atividade
from .reacoes.catalogo import ATIVAS, CENAS, DEFS, _passos, com_suor
from .reacoes.contratos import Classe, Def, Disparo, Passo
from .reacoes.governador import Pedido, Tipo
from .reacoes.vida import VIDA_PADRAO, Cena, Evento, Fone, Momento, mesclar

COUNCIL_FILE = Path(__file__).resolve().parents[2] / "persona" / "condessa-gosto.toml"
GENRES_FILE = Path.home() / ".local/share/magi/artist-genres.json"
CLEANUP_FILE = Path.home() / ".local/share/magi/cleanup_state.json"
TASTE_FILE = Path.home() / ".config/magi/condessa-gosto.toml"
SEEN_FILE = Path.home() / ".local/state/magi/condessa-artistas.json"
FAVORITES_FILE = Path.home() / ".local/share/magi/pedro-favoritas.json"  # do Spotify, pelo núcleo
SPEECH_FILE = Path.home() / ".config/magi/config.toml"  # [speech] language = "en-gb": falas em inglês

HOT_C, COOL_C = 85.0, 78.0  # temperatura: entra em "quente" e só sai abaixo de COOL_C
FPS_DROP = 0.6  # FPS abaixo de 60% da média por 2 leituras seguidas
LONG_SESSION = 2 * 3600.0
SKIP_WINDOW = 40.0  # "próxima" até 40 s depois da faixa começar conta como pular
LINE_GAP = 4 * 60.0  # entre duas falas de texto quaisquer
MUSIC_LINE_GAP = 20 * 60.0  # entre comentários de música
LINE_SECS = 7.0
CLEANUP_MIN_BYTES = 1_000_000_000  # faxina menor que isso não é comemorada (= cleanup_announce_gb)
CLICK_TALK = 0.25  # chance de comentar um clique comum (player, card)
CLIQUES_S = 30.0  # ctx["cliques"]: cliques do HUD dos últimos 30 s (det_entrada)
ATIVO_S = 60.0  # Pedro "ativo" para o placar da madrugada (como o truque: < 60 s parado)
EXPRESSOES_N = 10  # linhas guardadas para o ✗ do hover e o atalho
PASSIVA_A_CADA = 10.0  # passivas.sortear roda a cada 10 s (design §4)
CLICK_MS = 1800.0  # olhada de um clique comum (player, card)
ATENCAO_MS = 500.0
FONE_ESPERA_S = 10.0  # fone fora do lugar por isso, sem cena tocando: a troca vira um passo P11
SALVAR_S = 60.0  # Estado (humor, postura, contadores) no disco
ORIGEM_MAX = 64
CLAUDE_LONGO_S = 300.0  # acordo §1: "Claude terminou" só mexe no humor depois de > 5 min
BOOT_FILE = Path("/proc/sys/kernel/random/boot_id")
FALA_SERIA = frozenset({"hot", "fps_drop", "v2", "v4", "v11"})  # fura o teto e não sai muda
FALA_DE_CLIQUE = frozenset({"led", "player", "card"})  # resposta a gesto dele: não conta no teto
FALA_DE_ABERTURA = frozenset({"game_on", "pikachu"})  # na abertura do jogo, não durante
NOTA_DE = {"music_love": 2, "music_like": 1, "music_ok": 0, "music_meh": -1, "music_tolerate": -1,
           "music_hate": -2}
EVENTO_NOTA = {2: "faixa_nota2", 1: "faixa_nota1", -1: "faixa_nota_menos1", -2: "faixa_nota_menos2"}
# disparo → acontecimento de humor (acordo §1); os de música saem do veredito da faixa
EVENTO_DE = {"tsundere": ("tag_elogio", "pedro"), "gaguejando": ("tag_elogio", "pedro"),
             "cleanup": ("faxina", "sistema"), "game_on": ("jogo_abriu", "jogo"),
             "ideia": ("commit", "claude"), "v1": ("claude_fim", "claude"), "v13": ("commit", "claude"),
             "pulou_essa": ("birra", "musica"),
             "pedro_voltou": ("pedro_volta", "pedro")}
# a volta orgulhosa aplica o Δ pelo degrau que o diretor escolheu (acordo-pj §2): 3ª = nada
VOLTA_EVENTO = {"orgulhosa": "pedro_volta", "orgulhosa_longa": "pedro_volta", "cochilou": "pedro_volta",
                None: "pedro_volta", "orgulhosa_2": "pedro_volta_2"}
# positivas da meta 6 (a lista do test_vida_simulacao): zeram o relógio da ``torcida``
POSITIVAS = frozenset({"sorriso_canto", "rindo_sozinha", "piscada_gato", "corando", "cantarolando",
                       "cantando_junto", "refrao", "piscadinha", "brilho_presilha", "music_love",
                       "music_like", "pedro_voltou", "bom_dia", "ideia", "commit", "musica_comecou",
                       "cabeca_ritmo", "claude_terminou", "game_on", "truque", "duelo_ado", "torcida",
                       "v1", "v7", "v8", "v10", "v13"})
EXPRESSOES = frozenset({"gesto", "cena", "ativa", "atencao"})  # alvos do "isso foi sem sentido"
POS_BATALHA = frozenset({"game_off", "eu_avisei", "desconfiada"})  # a linha vai na que já sai
PARADA = "sleeping"  # = integration.IDLE_STATES: só parada ela toca reação nova (fila anda à parte)
_SPLIT = re.compile(r"\s*(?:,|&|/|;| feat\.? | ft\.? | x | e )\s*")


@dataclass(frozen=True)
class Reaction:
    name: str
    eyes: str | None = None  # B*/F* da checklist; None = os do estado
    mouth: str | None = None  # C*
    look: str | None = None  # painel: magi, fps, player, radio, claude, led, net, history
    mood: str = "calm"  # fundo: calm, happy, stress, sad, focus, surprise, sleepy, love
    effect: str | None = None  # sweat, notes, question, bang, blush
    dur: float = 4.0
    bob: bool = False  # balança a cabeça no ritmo
    prio: int = 1
    line: str | None = None  # texto curto na legenda (sem voz)
    efeitos: tuple[str, ...] = ()  # até 3 efeitos do passo (reacoes.contratos.EFEITO); effect = o 1º
    corpo: tuple[str, ...] = ()  # extras: "bob", "sway", "tails", "fone_on/off", "braco:P*", "iris:<olhar>"
    noturna: bool = False  # aparece também com ela dormindo de noite (classe NOTURNA)


R = Reaction
REACTIONS: dict[str, Reaction] = {
    "music_love": R("music_love", "B5", "C13", "player", "love", "notes", 9.0, True, 2),
    "music_like": R("music_like", "B2", "C5", "player", "happy", None, 6.0, True, 1),
    "music_ok": R("music_ok", None, None, "player", "calm", None, 2.5, False, 1),
    "music_meh": R("music_meh", "F1", "C11", "player", "calm", None, 4.0, False, 1),
    "music_hate": R("music_hate", "B7", "C12", "player", "stress", "sweat", 4.5, False, 2),
    "music_new": R("music_new", "B9", "C7", "player", "surprise", "question", 10.0, False, 2),
    "music_tolerate": R("music_tolerate", "B4", "C14", "player", "calm", None, 4.0, False, 1),
    "news": R("news", None, "C7", "radio", "focus", None, 3.5, False, 1),
    "hot": R("hot", None, "C8", "magi", "stress", "sweat", 6.0, False, 3),
    "fps_drop": R("fps_drop", None, "C11", "fps", "focus", None, 3.5, False, 2),
    "game_on": R("game_on", "B4", "C6", "fps", "happy", None, 4.0, False, 2),
    "game_off": R("game_off", "B4", "C5", "fps", "happy", None, 3.0, False, 1),
    "long_session": R("long_session", "B14", "C1", None, "sad", None, 8.0, False, 1),
    "cleanup": R("cleanup", "B4", "C10", None, "happy", "blush", 6.0, False, 2),
    "led": R("led", "B9", "C7", "led", "surprise", "bang", 2.5, False, 2),
    "player": R("player", None, None, "player", "calm", None, 1.8, False, 1),
    "card": R("card", None, None, "magi", "focus", None, 2.0, False, 1),
    "claude": R("claude", "B13", "C1", "claude", "focus", None, 5.0, False, 1),
    "skips": R("skips", "B13", "C10", "player", "stress", "question", 5.0, False, 2),
}
MUSIC_BY_NOTE = {2: "music_love", 1: "music_like", 0: "music_ok", -1: "music_meh", -2: "music_hate"}
MOOD_OF_STATE = {"happy": "happy", "alert": "stress", "confused": "sad", "thinking": "focus"}

# para onde fica cada painel, visto do retrato (nome do olhar do portrait.toml)
LOOK_DIRS = {
    "main": {"magi": "left", "led": "left", "fps": "down_left", "net": "down_left",
             "history": "down_left", "player": "up_right", "radio": "right", "claude": "down_right"},
    "idle": {"magi": "left", "led": "up_right", "fps": "left", "net": "left", "history": "left",
             "player": "down", "radio": "left", "claude": "left"},
}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c)).strip()


def _load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _load_toml(path: Path) -> dict:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def _has(text: str, words) -> bool:
    return any(re.search(rf"(?<!\w){re.escape(norm(w))}(?!\w)", text) for w in words)


def _in_hours(hour: int, span) -> bool:
    a, b = int(span[0]), int(span[1])
    return a <= hour < b if a < b else (hour >= a or hour < b)


@dataclass(frozen=True)
class Verdict:
    """Nota final de uma faixa e o porquê (para a reação e a fala certas)."""
    note: int
    artist: str = ""  # chave normalizada do artista reconhecido ("" = nenhum)
    genres: tuple[str, ...] = ()
    rival: bool = False
    slowed: bool = False
    known: bool = False


class Taste:
    """Gosto da Condessa: acordo do conselho + ajustes do Pedro, relidos quando os arquivos mudam."""

    def __init__(self, genres_file: Path | None = None, taste_file: Path | None = None,
                 council_file: Path | None = None, favorites_file: Path | None = None,
                 speech_file: Path | None = None):
        self.genres_file = genres_file or GENRES_FILE
        self.taste_file = taste_file or TASTE_FILE
        self.council_file = council_file or COUNCIL_FILE
        self.favorites_file = favorites_file or FAVORITES_FILE
        self.speech_file = speech_file or SPEECH_FILE
        self.english = False  # a Condessa fala inglês (config do núcleo): falas de [falas_en]
        self.pedro_tracks: set[tuple[str, str]] = set()
        self._mtimes: tuple = ()
        self.genres: dict[str, list[str]] = {}
        self.cfg: dict = {}
        self.table: dict[str, int] = {}
        self.artists: dict[str, int] = {}
        self.lines = {"musica": True, "geral": True}
        self.pedro: set[str] = set()

    # ------------------------------------------------------------ carga

    def _reload(self) -> None:
        files = (self.genres_file, self.taste_file, self.council_file, self.favorites_file, self.speech_file)
        mt = tuple(p.stat().st_mtime if p.exists() else 0 for p in files)
        if mt == self._mtimes:
            return
        self._mtimes = mt
        raw = _load_json(self.genres_file)
        self.genres = {norm(k): list(v.get("genres") or ()) for k, v in raw.items() if isinstance(v, dict)}
        council, mine = _load_toml(self.council_file), _load_toml(self.taste_file)
        cfg = {k: dict(v) if isinstance(v, dict) else v for k, v in council.items()}
        for k, v in mine.items():  # o Pedro sobrepõe tabela a tabela
            cfg[k] = (cfg.get(k, {}) | v) if isinstance(v, dict) and isinstance(cfg.get(k), dict) else v
        self.cfg = cfg
        speech = _load_toml(self.speech_file).get("speech", {})
        lang = speech.get("language", "") if isinstance(speech, dict) else ""
        self.english = str(lang).strip().lower().startswith("en")
        self.table = {str(k): int(v) for k, v in dict(cfg.get("generos", {})).items()}
        self.artists = {norm(k): int(v) for k, v in dict(cfg.get("artistas", {})).items()}
        falas = dict(cfg.get("falas", {}))
        self.lines = {"musica": True, "geral": True} | {k: v for k, v in falas.items() if isinstance(v, bool)}
        fav = _load_json(self.favorites_file)
        mine_fav = dict(cfg.get("pedro", {})).get("favoritas", [])
        self.pedro = {norm(a) for a in [*mine_fav, *fav.get("artists", [])]}
        self.pedro_tracks = {(norm(t[0]), norm(t[1])) for t in fav.get("tracks", []) if len(t) >= 2}

    def section(self, name: str) -> dict:
        self._reload()
        return dict(self.cfg.get(name, {}))

    def ctx(self, key: str, default):
        return self.section("contexto").get(key, default)

    def vida(self) -> dict:
        """``[vida]`` (specs/condessa-vida): padrões do acordo < conselho < Pedro, mescla profunda."""
        self._reload()
        cache = getattr(self, "_vida_cache", None)
        if cache is not None and cache[0] == self._mtimes:
            return cache[1]
        conselho = _load_toml(self.council_file).get("vida", {})
        mine = _load_toml(self.taste_file).get("vida", {})
        cfg = mesclar(VIDA_PADRAO, *(t for t in (conselho, mine) if isinstance(t, dict)))
        self._vida_cache = (self._mtimes, cfg)
        return cfg

    def lines_for(self, key: str) -> dict[str, list[str]]:
        self._reload()
        table = dict(self.cfg.get("falas", {})).get(key, {})
        if self.english:  # em inglês, se a fala foi traduzida (senão a de sempre)
            table = dict(self.cfg.get("falas_en", {})).get(key) or table
        return {k: list(v) for k, v in dict(table).items()} if isinstance(table, dict) else {}

    def mood(self, key: str, default: str) -> str:
        return str(self.section("humor").get(key, default))

    # ------------------------------------------------------------ artista

    def artist_key(self, artist: str) -> str:
        """Primeiro nome reconhecido em "A, B feat. C" (a string inteira primeiro)."""
        self._reload()
        whole = norm(artist or "")
        for cand in [whole, *_SPLIT.split(whole)]:
            if cand and (cand in self.artists or cand in self.genres):
                return cand
        return ""

    def pedro_favorite(self, title: str, artist: str) -> bool:
        """Faixa ou artista entre os favoritos do Pedro (Spotify ou ajuste dele)."""
        key = self.artist_key(artist) or norm(artist or "")
        first = _SPLIT.split(norm(artist or ""))[0] if artist else ""
        return key in self.pedro or (norm(title or ""), first) in self.pedro_tracks

    def known(self, artist: str) -> bool:
        return bool(self.artist_key(artist))

    def base(self, key: str) -> int:
        """Nota do artista sem título nem contexto (gênero → ajuste por artista)."""
        self._reload()
        return self._base(key)

    def _base(self, key: str) -> int:
        if key in self.artists:
            return max(-2, min(2, self.artists[key]))
        vals = [self.table.get(g, 0) for g in self.genres.get(key, [])]
        return max(vals) if vals else 0

    def candidates(self, floor: int) -> list[str]:
        # um _reload só (antes, um por artista: ~3 mil stat() a cada batida do HUD, ~0,3 s na abertura)
        self._reload()
        return sorted(k for k in set(self.artists) | set(self.genres) if self._base(k) >= floor)

    # ------------------------------------------------------------ nota

    def verdict(self, title: str, artist: str, hour: int = 12, plays: int = 1, gaming: bool = False,
                claude: bool = False) -> Verdict:
        """gênero → artista → título (±1) → contexto (±1) → limite -2..2."""
        key = self.artist_key(artist)
        genres = tuple(self.genres.get(key, ()))
        note = self.base(key) if key else 0
        rival = key in {norm(a) for a in self.section("rivais").get("artistas", [])}
        t = norm(title or "")
        tw = self.section("titulo")
        slowed = _has(t, tw.get("desce", []))
        if rival:
            return Verdict(2, key, genres, True, slowed, True)
        up = _has(t, tw.get("sobe", [])) or _has(t, tw.get("agua", []))
        down = slowed or (note == 2 and _has(t, [tw.get("remix_rival", "remix")]))
        note += max(-1, min(1, int(up) - int(down)))
        if note < 0 and _has(t, tw.get("suaviza", [])):
            note = 0
        bonus = 0
        g = set(genres)
        if _in_hours(hour, self.ctx("madrugada", [22, 4])) and g & set(self.ctx("madrugada_generos", [])):
            bonus = 1
        party = g & set(self.ctx("festa_generos", []))
        if not gaming and party and _in_hours(hour, self.ctx("festa", [20, 0])):
            bonus = 1
        if claude and g & set(self.ctx("claude_generos", [])):
            bonus = 1
        if plays >= int(self.ctx("repeticao_cai", 3)) and note <= 1:
            bonus -= 1
        note = max(-2, min(2, note + max(-1, min(1, bonus))))
        drop = self.section("cai_apos").get(key)
        if isinstance(drop, dict) and plays >= int(drop.get("plays", 99)):
            note = min(note, int(drop.get("nota", note)))
        return Verdict(note, key, genres, False, slowed, bool(key))

    def affinity(self, title: str, artist: str, hour: int = 12) -> int:
        return self.verdict(title, artist, hour).note


def _passo_antigo(r: Reaction) -> Passo:
    """O rosto de uma das 19 antigas como um passo de sequência."""
    return Passo(int(r.dur * 1000), r.eyes, r.mouth, r.look, (r.effect,) if r.effect else (),
                 ("bob",) if r.bob else ())


class _Diretor(_diretor.Diretor):
    """O diretor do ``Reactor``: as antigas sem roteiro tocam o rosto de antes e as do catálogo
    saem dos ``defs`` do ``Reactor`` (com a variante do disparo)."""

    def __init__(self, reactor: Reactor, *args) -> None:
        super().__init__(*args)
        self.reactor = reactor

    def _cena(self, ac):
        if ac.tipo is None:
            r = REACTIONS.get(ac.chave)
            if r is not None:
                return Cena(ac.chave, None, ac.causa, (_passo_antigo(r),), ac.nivel)
            disp = self.reactor._origem.get(ac.causa, (None,))[0]  # noqa: SLF001
            d = governador._achar(disp, self.reactor.defs) if disp is not None else None  # noqa: SLF001
            return None if d is None else Cena(ac.chave, None, ac.causa, d.passos, ac.nivel)
        return super()._cena(ac)


class Reactor:
    def __init__(self, taste: Taste | None = None, cleanup_file: Path | None = None,
                 seen_file: Path | None = None, clock=time.time, rng: random.Random | None = None,
                 detectores=None, sortear=None, defs: dict | None = None,
                 registro_file: Path | None = None, atividade: Atividade | None = None,
                 estado_file: Path | None = None, boot_id: str | None = None,
                 sem_sentido_file: Path | None = None, baralho=None, teto=None):
        self.baralho, self.teto = baralho, teto  # None (overlay, testes) = sorteio antigo
        self._carta_id = ""  # id da fala de ``pick``, para o registro
        self.condicoes = dict  # () -> o que filtra as falas do baralho (``companhia.memoria``)
        self.taste = taste or Taste()
        self.cleanup_file = cleanup_file or CLEANUP_FILE
        self.seen_file = seen_file or SEEN_FILE
        self.clock = clock
        self.rng = rng or random.Random()
        self.current: Reaction | None = None
        self.until = 0.0
        self.line: str | None = None
        self.line_until = 0.0
        self._last_line = -1e9
        self._last_line_prio = 0
        self._last_music_line = -1e9
        self._last_hate = -1e9
        self._cooldown: dict[str, float] = {}
        self._prev = None
        self._track: tuple | None = None
        self._track_at = 0.0
        self._pending: tuple | None = None  # (quando, track, chave, variante, humor): depois do "?"
        self._plays: dict[tuple, int] = {}
        self._day = ""
        self._fav_used = False
        self._skips = 0
        self._hot = False
        self._low_fps = 0
        self._game_since: float | None = None
        self._long_done = False
        self._cleanup_at = self._cleanup_stamp()
        self._claude_running = 0
        self._seen: set[str] = set(_load_json(self.seen_file).get("artists", []))
        # reações novas (design §4): detectores + passivas -> governador -> sequência de passos
        self.detectores = DETECTORES if detectores is None else tuple(detectores)
        self.sortear = sortear or passivas.sortear
        self.defs = defs if defs is not None else {k: DEFS[k] for k in ATIVAS}
        #: expressões que saíram, para o corpo: (chave, variante, causa); quem tem o sprite esvazia
        self.para_o_corpo: deque[tuple[str, str | None, str]] = deque(maxlen=8)
        self.registro_file = registro_file  # None = registro.REGISTRO_FILE (lido na hora)
        self.atividade = atividade if atividade is not None else Atividade()
        self.estado = governador.Estado()  # histórico do governador, o mesmo entre ticks
        self.ctx: dict = {}
        self._seq: tuple[Def, tuple[Passo, ...], float] | None = None  # (def, passos, início)
        self._seq_face: tuple[int, Reaction] | None = None
        self._next_passiva = -1e9
        self._verdict: Verdict | None = None
        self._musica: list[tuple[Disparo, dict]] = []  # disparos de _music/_decide deste tick
        self._cliques: list[tuple[float, str]] = []  # (monotônico, alvo) dos últimos CLIQUES_S
        self._artista_novo = False  # a faixa atual é do 1º artista nunca visto (_seen)
        # vida (specs/condessa-vida): estado → momento → diretor → passivas → repouso. O relógio da
        # vida é o de parede (persistido), andando junto com o ``now`` monotônico do tick.
        self.vida = self.taste.vida()
        self.estado_file = estado_file  # None = estado.ESTADO_FILE (lido na hora)
        self.vida_estado = _estado.Estado.carregar(self.clock(), self.vida.get("humor"), estado_file)
        self.humor = self.vida_estado.humor
        gov = governador.Governador(self.vida)
        gov.importar(self.vida_estado.governador, self.clock())
        self.diretor = _Diretor(self, self.vida_estado, self.vida, self.rng, gov)
        self.boot_id = boot_id
        self.momento: Momento | None = None
        self._momento_desde = 0.0
        self._off: float | None = None  # relógio da vida − now
        self._salvo_em = -1e18
        self._origem: dict[str, tuple[Disparo, dict]] = {}  # causa → (disparo, opções da antiga)
        self._fila_disp: list[tuple[Disparo, dict]] = []  # disparos de fora do tick (cliques)
        self._ultima_musica: float | None = None
        self._fone_errado: float | None = None
        self._repouso_log: tuple | None = None
        self.repouso = None  # vida.Repouso do tick (o retrato recebe por set_rest)
        self._eventos: list[tuple[str, str]] = []  # (tipo, fonte) de humor da música deste tick
        self._boot_visto = str(self.vida_estado.governador.get("boot") or "")
        # contadores por momento/faixa e a escada do Tédio (V0.8b): o que já saiu e o "ei" pendente
        self._marcas: dict = {"momento_desde": None, "faixa": None, "ei_em": None}
        # placar, "sem sentido" e piso da torcida (V1.7): guardados no ``Estado``
        self.placar = _placar.Placar(self.vida)
        self.placar.importar(self.vida_estado.placar)
        self.sem_sentido = _sem_sentido.SemSentido(self.vida, sem_sentido_file,
                                                   frozenset(passivas.NEGATIVAS))
        self.torcida = _torcida.Torcida(self.vida)
        self.torcida.importar(self.vida_estado.torcida)
        self.diretor.ganchos_truque.append(self._placar_truque)
        self._expressoes: list[dict] = []  # últimas linhas de expressão (alvo do "sem sentido")
        self._virada: dict | None = None  # virada do placar esperando o próximo slot de passiva
        self._ui_now = -1e18  # ``now`` do último gesto da UI entre ticks

    # ------------------------------------------------------------ saída

    def active(self, now: float) -> Reaction | None:
        if self._seq is not None:
            if now >= self.until:
                self._seq = self._seq_face = None
            else:
                return self._passo(now)
        if self.current is not None and now >= self.until:
            self.current = None
        return self.current

    def _passo(self, now: float) -> Reaction:
        """Passo atual da sequência como ``Reaction`` de 1 rosto (bloqueios já aplicados)."""
        d, passos, inicio = self._seq
        ms, i = (now - inicio) * 1000.0, 0
        while i < len(passos) - 1 and ms >= passos[i].ms:
            ms -= passos[i].ms
            i += 1
        if self._seq_face is not None and self._seq_face[0] == i:
            return self._seq_face[1]
        p = passos[i]
        line = self.line if now < self.line_until else None
        r = Reaction(d.chave, p.eyes, p.mouth, p.look, d.mood, p.efeitos[0] if p.efeitos else None,
                     self.until - inicio, "bob" in p.corpo, d.prio, line, p.efeitos, p.corpo,
                     Classe.NOTURNA in d.classes)
        self._seq_face = (i, r)
        return r

    def tocar(self, d: Def, disparo: Disparo, now: float,
              passos: tuple[Passo, ...] | None = None) -> Reaction:
        """Começa a sequência ``d`` (aprovada pelo governador) agora; a fala, se houver, vai à legenda."""
        passos = passos if passos is not None else d.passos
        self.current, self._seq, self._seq_face = None, (d, passos, now), None
        self.until = now + max(1, sum(p.ms for p in passos)) / 1000.0
        musica = Classe.MUSICA in d.classes
        fala = d.fala and disparo.fmt.get("fala", True)  # ``fala=False``: o detector quer só o gesto
        if fala and self._cabe_fala(d.fala, now, d.prio, musica):
            self._falar(self.pick(d.fala, disparo.variante, **disparo.fmt), now, d.prio, musica, d.fala)
        return self._passo(now)

    def dizer(self, line: str | None, now: float, prio: int = 2, direta: bool = False) -> bool:
        """Uma fala avulsa na legenda (sem voz), respeitando o intervalo entre falas; ``prio`` maior que a
        da última fala passa por cima dela (o Pikachu sobre a ``game_on``, acordo 2026-11-26 §2.1).
        ``direta``: resposta a ele, sem intervalo."""
        if direta:
            self._last_line = -1e9
        return self._falar(line, now, prio, False)

    def rosto(self, chave: str, seq: str, now: float, motivo: str, mood: str = "calm") -> bool:
        """Uma sequência de rosto avulsa (passos do catálogo, ``"B7 C12 2000 | …"``), sem texto; não corta
        uma sequência em curso (``False``: ela estava ocupada)."""
        if self._seq is not None and now < self.until:
            return False
        d = Def(chave, chave, chave, _passos(seq), frozenset(), mood)
        self.tocar(d, Disparo(chave, motivo), now)
        self.ctx["ultima_expressao_em"] = self._rel(now)
        self._log("gesto", chave, motivo, now, d)
        return True

    def caption(self, now: float) -> str | None:
        if self.line is not None and now >= self.line_until:
            self.line = None
        return self.line

    def cancel(self) -> None:
        """Ela começou a falar/pensar: a reação parada some (a fala dela manda)."""
        self.current = None
        self._seq = self._seq_face = None

    # ------------------------------------------------------------ disparo

    def pick(self, key: str, variant: str | None = None, **fmt) -> str | None:
        table = self.taste.lines_for(key)
        self._carta_id = ""
        if self.baralho is not None and not self.taste.english:  # as falas novas são só em português
            self.baralho.somar(key, table, repete=key in FALA_SERIA | FALA_DE_CLIQUE)
            fmt = {"humor": str(self.humor.faixa(self._agora())),
                   "pedro_mal": bool(self.ctx.get("pedro_mal")), **self.condicoes(), **fmt}
            carta = self.baralho.tirar(key, variant, **fmt)
            if carta is None:
                return None
            self._carta_id = carta.id
            return carta.texto
        opts = (table.get(variant) if variant else None) or table.get("padrao") or []
        if not opts:
            return None
        try:
            return self.rng.choice(opts).format(**fmt)
        except (KeyError, IndexError, ValueError):
            return None

    @staticmethod
    def _tipo_fala(key: str) -> str:
        return f"serio:{key}" if key in FALA_SERIA else f"clique:{key}" if key in FALA_DE_CLIQUE else key

    def _situacao(self, key: str) -> tuple[str, ...]:
        """Onde ele está, para o teto (vale a mais dura)."""
        if key in FALA_DE_ABERTURA:
            return ("a_toa",)
        c = self.ctx
        return tuple(n for n, sim in (
            ("jogo", c.get("jogo")), ("chamada", c.get("chamada")),
            ("foco", c.get("momento") == Momento.NO_FLOW or c.get("claude_foco")),
            ("trabalho", c.get("claude")),
            ("madrugada", c.get("madrugada"))) if sim) or ("a_toa",)

    def _cabe_fala(self, key: str, now: float, prio: int, music: bool) -> bool:
        """Cabe uma fala agora? Vem antes do ``pick``: carta tirada é carta gasta."""
        if not self.taste.lines.get("musica" if music else "geral", True):
            return False
        gap_ok = now - self._last_line >= LINE_GAP or prio > self._last_line_prio
        if not gap_ok or (music and now - self._last_music_line < MUSIC_LINE_GAP):
            return False
        if self.teto is None or not key:
            return True
        motivo = self.teto.motivo(self._tipo_fala(key), self._situacao(key))
        if motivo is not None:
            self.teto.anotar(self._tipo_fala(key), key, False, motivo)
        return motivo is None

    def _falar(self, line: str | None, now: float, prio: int, music: bool, key: str = "") -> bool:
        """Põe ``line`` na legenda se as falas estão ligadas e o intervalo entre falas deixa."""
        if not self._cabe_fala("", now, prio, music):
            return False
        if self.teto is not None and key:
            self.teto.anotar(self._tipo_fala(key), self._carta_id or key, bool(line),
                             None if line else "sem_carta")
        if not line:
            return False
        self.line, self.line_until, self._last_line = line, now + LINE_SECS, now
        self._last_line_prio = prio
        if music:
            self._last_music_line = now
        return True

    def _olhar(self, card: str, now: float, motivo: str, ms: float = ATENCAO_MS) -> bool:
        """Atenção dirigida: só olha para o card (fora de cota); não corta uma sequência."""
        if self._seq is not None and now < self.until:
            return False
        d = Def("atencao", "atencao", "Atenção", (Passo(int(ms), look=card),), frozenset(), "calm")
        self.tocar(d, Disparo("atencao", motivo), now)
        self.ctx["ultima_expressao_em"] = self._rel(now)
        self._log("atencao", f"atencao:{card}", motivo, now)
        return True

    # ------------------------------------------------------------ entradas

    def on_click(self, target: str, now: float) -> None:
        self._cliques = [c for c in self._cliques if now - c[0] <= CLIQUES_S] + [(now, target)]
        self.ctx["cliques"] = tuple(self._cliques)
        try:  # clique no HUD é evento real: o det_tempo decide a volta (57/62/20) no próximo tick
            relogio = self.clock()
            parado = self.atividade.parado_s(relogio)
            self._voltou(self.atividade.evento(relogio, "clique"), parado, "clique")
        except Exception:  # noqa: BLE001 — arquivo de estado ilegível não derruba o clique
            pass
        if target == "led":  # o LED é reação (ativa solta): passa pelo diretor no próximo tick
            self._fila_disp.append((Disparo("led", "clique", fmt={"causa": "clique:led"}), {}))
        elif target in ("next", "prev", "playpause"):
            tocou = now - self._track_at
            if target == "next" and self._track is not None and tocou <= SKIP_WINDOW:
                self._fila_disp.append((Disparo("pulo", "next", fmt={
                    "tocou_s": tocou, "causa": f"pulo:{self._track}"}), {}))
            self._click("player", now)
        elif target == "radio":  # (2026-12-09) a rádio abre a estação à vista: ela olha para lá
            self._click("radio", now)
        elif target.startswith("card:"):
            card = target[5:]
            self._click(card if card in LOOK_DIRS["main"] else "magi", now)

    def _voltou(self, primeiro: bool, parado: float | None, motivo: str) -> None:
        """Deixa a volta para o ``det_tempo`` (2ª antes do tick: vale a medida da 1ª)."""
        antes = self.ctx.get("volta_clique")
        if antes is not None:
            primeiro, parado = antes[0] or primeiro, antes[1]
        else:
            self.ctx["volta_motivo"] = motivo
        self.ctx["volta_clique"] = (primeiro, parado)

    def presenca(self, ocioso: bool | None, ocioso_s: float = 0.0) -> None:
        """Mouse/teclado parados há ``ocioso_s`` (``True``), em uso (``False``) ou sem o sinal (``None``)."""
        volta = self.atividade.mexendo(self.clock(), None if ocioso is None else not ocioso, ocioso_s)
        if volta is not None:
            self._voltou(*volta, "mexeu")

    def on_hover(self, evento: str, now: float) -> None:
        """Mouse no retrato (sinal A, R2.A): ``"in"``/``"move"``/``"out"`` e os gestos ``"dbl"``,
        ``"long"``, ``"arrasto"``. Não reage aqui: deixa no ``ctx`` para o ``det_entrada``
        (``ctx["gestos"]`` = ``(monotônico, evento)`` dos últimos ``CLIQUES_S``, só ``in`` e os
        gestos; ``ctx["rosto_parado"]`` = desde quando o cursor está parado no rosto, ou None).
        O duplo clique é carinho (humor, ≤ 3/h) ou o aplauso do truque de salão."""
        if evento in ("in", "move"):
            self.ctx["rosto_parado"] = now
        elif evento == "out":
            self.ctx["rosto_parado"] = None
        if evento in ("move", "out"):
            return
        if evento == "dbl":
            rel = self._rel(now)
            if not self.diretor.clique(rel):
                self.humor.aplicar(Evento("clique_carinho", "pedro", rel), rel)
        antes = [g for g in self.ctx.get("gestos") or () if now - g[0] <= CLIQUES_S]
        self.ctx["gestos"] = (*antes, (now, evento))

    def _click(self, card: str, now: float) -> None:
        """Clique comum: ela sempre olha (atenção); comenta só de vez em quando (1 em 4)."""
        key = "player" if card == "player" else "card"
        fala = self.rng.random() < CLICK_TALK and self._cabe_fala(key, now, 1, False)
        line = self.pick(key) if fala else None
        if self._olhar(card, now, "clique", CLICK_MS) and line:
            self._falar(line, now, 1, False, key)

    def observe(self, snap, now: float, hour: int | None = None) -> None:
        """Um tick (1 Hz, com o Snapshot novo): estado → momento → diretor → passivas → repouso.

        Todas as reações (as 19 antigas, os detectores, a música, os cliques da fila) viram
        ``Disparo`` e entram pelo diretor; o ``ctx`` é montado uma vez (design §2)."""
        hour = time.localtime(self.clock()).tm_hour if hour is None else hour
        rel = self._rel(now)
        prev, self._prev = self._prev, snap
        self._music(snap, now, hour, first=prev is None)
        ctx = self._contexto(snap, now, hour)
        disparos: list[tuple[Disparo, dict]] = []
        if prev is None:  # ao abrir o HUD só registra (não reage ao que já estava rolando)
            self._hot = self._is_hot(snap)
            self._game_since = now if snap.gaming else None
            self._musica.clear()
        else:
            if self._boot_visto and self._boot_visto == self._boot():
                ctx["_sistema_acordou"] = True  # "HUD acordou" só uma vez por boot
            for det in self.detectores:
                try:
                    disparos.extend((d, {}) for d in det(prev, snap, ctx) or ())
                except Exception:  # noqa: BLE001 — um detector quebrado não derruba o HUD
                    continue
            if ctx.pop("sem_sentido_voz", None) is not None:  # "isso foi sem sentido" (V1.9)
                self.sem_sentido_voz(now)
            disparos += self._legado(snap, prev, now, hour, ctx)
            disparos += self._fila_disp + self._musica
            self._musica, self._fila_disp = [], []
            disparos = self._placar_tick(ctx, disparos, rel)
        self._vida(ctx, disparos, now, rel, hour, primeiro=prev is None)

    def _legado(self, snap, prev, now: float, hour: int, ctx: dict) -> list[tuple[Disparo, dict]]:
        """As 19 reações de antes (HUD) como ``Disparo`` para o diretor; o cooldown de cada uma
        segura o detector, e o ``det_sistema`` cala as do episódio (``ctx["_sistema_cala"]``)."""
        out: list[tuple[Disparo, dict]] = []
        cala = ctx.get("_sistema_cala") or ()

        def antiga(key: str, variant: str | None = None, cooldown: float = 0.0,
                   mood: str | None = None, **fmt) -> None:
            if key in cala or now < self._cooldown.get(key, -1e9):
                return
            self._cooldown[key] = now + cooldown
            out.append((Disparo(key, "antiga", variant, fmt), {"mood": mood} if mood else {}))

        if snap.news and (not prev.news or snap.news[0] != prev.news[0]):
            antiga("news", cooldown=20.0)
        hot = self._is_hot(snap, self._hot)
        if hot and not self._hot:
            t = max(x for x in (snap.cpu_temp, snap.gpu_temp) if x is not None)
            antiga("hot", cooldown=300.0, temp=f"{t:.0f}")
        self._hot = hot
        night = _in_hours(hour, self.taste.ctx("madrugada", [22, 4]))
        if snap.gaming and not prev.gaming:
            self._game_since, self._long_done = now, False
            antiga("game_on", cooldown=30.0)
        elif prev.gaming and not snap.gaming:
            took = now - (self._game_since if self._game_since is not None else now)
            if took < 60 * float(self.taste.ctx("jogo_curto_min", 10)):
                antiga("game_off", "curto", 30.0, self.taste.mood("game_off_curto", "calm"))
            elif night and self._long_done:
                antiga("game_off", "madrugada", 30.0, self.taste.mood("game_off_madrugada", "sad"))
            else:
                antiga("game_off", cooldown=30.0)
            self._game_since = None
        if snap.fps is not None and snap.fps_avg and snap.fps < FPS_DROP * snap.fps_avg:
            self._low_fps += 1
            if self._low_fps == 2:
                antiga("fps_drop", cooldown=90.0, fps=f"{snap.fps:.0f}")
        else:
            self._low_fps = 0
        if self._game_since is not None and not self._long_done and now - self._game_since >= LONG_SESSION:
            self._long_done = True
            antiga("long_session", "madrugada" if night else None)
        stamp = self._cleanup_stamp()
        if stamp != self._cleanup_at:
            self._cleanup_at = stamp
            antiga("cleanup", cooldown=60.0)
        running = getattr(snap.claude, "running", 0) or 0
        if running > self._claude_running:
            antiga("claude", cooldown=120.0)
        self._claude_running = running
        return out

    def _contexto(self, snap, now: float, hour: int) -> dict:
        """``ctx`` do tick, montado uma vez e reaproveitado (o ``estado`` do governador fica)."""
        v = self._verdict if self._track is not None else None
        ctx = self.ctx
        self.vida = self.taste.vida()
        if self._track is not None:
            self._ultima_musica = now
        try:
            parado = float(self.atividade.parado_s(self.clock()) or 0.0)
        except Exception:  # noqa: BLE001 — estado da atividade ilegível = Pedro ativo
            parado = 0.0
        turno = getattr(snap, "turn_tag", None)
        humor_pedro = snap.mood if isinstance(getattr(snap, "mood", None), int) else 3  # sem dado = 3
        sin = _momento.sinais(
            now, parado_s=parado, ultimo_turno_pedro=turno[1] if turno else None,
            ultima_musica=self._ultima_musica, magui_ativa=getattr(snap, "magui_state", PARADA) != PARADA,
            musica_nota=v.note if v is not None else None,
            estudando=bool(getattr(snap, "estudando", False)),
            claude_rodando=bool(getattr(snap.claude, "running", 0)),
            alerta="quente" if self._hot and not snap.gaming else None)
        sin.pop("musica_nota")  # o ctx segue com 0 sem música (os detectores); humor.sinais converte
        ctx.update(sin)
        ctx["placar_bom_dia"] = self.placar.bom_dia(self._rel(now))  # o det_tempo põe no "bom dia"
        ctx.update(
            defs=self.defs, estado=self.estado, agora=now, relogio=self.clock(), hora=hour,
            madrugada=_in_hours(hour, self.taste.ctx("madrugada", [22, 4])),
            humor=humor_pedro, jogo=bool(snap.gaming), claude=bool(getattr(snap.claude, "running", 0)),
            musica_nota=v.note if v is not None else 0, ado=v is not None and v.artist == "ado",
            faixa=self._track, faixa_desde=self._track_at, veredito=v,
            magui=getattr(snap, "magui_state", PARADA), atividade=self.atividade, taste=self.taste,
            desligadas=frozenset(self.taste.section("reacoes").get("desligadas", ())),
            favorita_dia=self.favorite_of_day(),
            cliques=tuple(c for c in self._cliques if now - c[0] <= CLIQUES_S),
            plays=self._plays.get(self._track, 0) if self._track is not None else 0,
            artista_novo=self._artista_novo and self._track is not None,
            pc_problema=self._hot or self._low_fps >= 2 or (snap.cpu or 0) >= 90,
            fps_estavel=not (snap.fps is not None and snap.fps_avg and snap.fps < 0.9 * snap.fps_avg),
            # vida: o que estado, momento, passivas e repouso leem (o tempo da vida é ``_rel``)
            vida=self.vida, memo=ctx.get("memo") or {}, humor_estado=self.humor,
            pedro_mal=humor_pedro <= 1, pedro_ausente_min=parado / 60.0, inatividade_s=parado,
            silencio_min=min(1e6, sin["sem_musica_ha_s"]) / 60.0, musica=self._track is not None,
            faixa_ha_s=now - self._track_at if self._track is not None else 0.0,
            animo=self.humor.animo, energia=self.humor.energia, fone=self.vida_estado.postura.fone,
            causas=dict(self.diretor.causas), episodio=bool(ctx.get("_sistema_ep_estado")),
            ultima_expressao_em=ctx.get("ultima_expressao_em"),
        )
        ctx["parada"] = ctx["magui"] == PARADA and self.active(now) is None
        ctx["dancante"] = v is not None and det_musica.dancante(ctx)
        ctx["faixa_agua"] = det_musica.faixa_agua(ctx) if self._track is not None else None
        return ctx

    # ------------------------------------------------------------ vida

    def _rel(self, now: float) -> float:
        """Relógio da vida (o de parede no 1º tick, andando junto com o ``now`` monotônico)."""
        if self._off is None:
            self._off = self.clock() - now
        return now + self._off

    def _boot(self) -> str:
        if self.boot_id is None:
            try:
                self.boot_id = BOOT_FILE.read_text(encoding="utf-8").strip()
            except OSError:
                self.boot_id = ""
        return self.boot_id

    def _vida(self, ctx: dict, disparos: list[tuple[Disparo, dict]], now: float, rel: float,
              hour: int, primeiro: bool = False) -> None:
        # 1 · estado: eventos de humor (música e disparos), depois o tick
        validos = self._filtrar(disparos, ctx, rel, hour)
        for tipo, fonte in self._eventos:
            self.humor.aplicar(Evento(tipo, fonte, rel), rel)
        self._eventos.clear()
        for d in validos:
            ev = self._evento(d)
            if ev is not None:
                self.humor.aplicar(Evento(ev[0], ev[1], rel), rel)
        sin = humor.sinais(ctx)
        self.humor.tick(rel, hour, sin)
        faixa = self.humor.faixa(rel)
        # 2 · momento (com histerese) e filtros
        m = _momento.decidir(sin, self.momento, rel)
        if m != self.momento:
            self.momento, self._momento_desde = m, rel
        ctx.update(momento=m, momento_ha_s=rel - self._momento_desde, faixa_humor=faixa,
                   animo=self.humor.animo, energia=self.humor.energia)
        self._contadores(ctx, rel, now)
        fs = humor.filtros(ctx)
        ctx["filtros"] = fs
        # 3 · diretor: uma cena (ou uma atenção)
        dr = self.diretor
        if validos:
            dr.receber(validos, rel, ctx)
        cena = dr.proxima(rel, ctx)
        dr.prontas.clear()  # uma cena por tick; a que sobrou já é velha no próximo
        if ctx["magui"] != PARADA:  # falando/ouvindo/pensando: a fala dela manda
            cena = None
            dr.atencoes.clear()
        if cena is not None:
            self._tocar_cena(cena, now, rel, hour, ctx)
        else:
            card = dr.atencao(rel)
            if card is not None:
                self._olhar(card, now, "diretor", dr.atencao_ms)
        # 4 · passivas (a cada 10 s, só sem sequência tocando)
        livre = ctx["magui"] == PARADA and (self._seq is None or now >= self.until)
        self.torcida.atualizar(rel, jogo=bool(ctx.get("jogo")), presente=float(
            ctx.get("inatividade_s") or 0.0) < float(self.vida["momentos"]["pedro_sumiu_s"]))
        if not primeiro and livre and now >= self._next_passiva:
            self._next_passiva = now + PASSIVA_A_CADA
            self._passivas(ctx, now, rel, hour)
        elif not primeiro and livre and dr.tocando(rel) is None:  # piso da torcida furando o slot
            esc = self.torcida.fora_do_slot(rel, m, dr.gov, dr._ctx_gov(), self.rng)  # noqa: SLF001
            if esc is not None:
                self._tocar_torcida(esc, ctx, now, rel, hour)
        ctx["causas"] = dict(dr.causas)
        # 5 · repouso (e a troca de fone que faltou, por um passo de cena P11)
        self._repouso(ctx, m, faixa, fs, now, rel)
        self._salvar(rel)

    def _filtrar(self, disparos: list[tuple[Disparo, dict]], ctx: dict, rel: float,
                 hour: int) -> list[Disparo]:
        """Disparos que o diretor pode receber (catálogo: contexto, desligadas e cooldown), cada
        um com a ``causa`` no ``fmt``; a origem fica em ``_origem`` para o rosto da antiga."""
        out: list[Disparo] = []
        for d0, opts in disparos:
            d = self._adaptar(d0)
            if d.chave not in REACTIONS and d.chave not in _diretor.ROTEIROS:
                df = governador._achar(d, self.defs)  # noqa: SLF001 — mesmo pacote
                if df is None or not governador._contexto_ok(df, ctx, hour):  # noqa: SLF001
                    continue
                toques = self.estado.toques.get(df.chave)
                if toques and rel - toques[-1] < df.cooldown_s:
                    continue
            fmt = dict(d.fmt or {})
            fmt.setdefault("causa", f"{d.chave}:{d.variante or ''}")
            d = replace(d, fmt=fmt)
            self._origem.pop(fmt["causa"], None)
            self._origem[fmt["causa"]] = (d, opts)
            out.append(d)
        while len(self._origem) > ORIGEM_MAX:
            self._origem.pop(next(iter(self._origem)))
        return out

    @staticmethod
    def _adaptar(d: Disparo) -> Disparo:
        """Disparos de antes que já têm roteiro de cena (V0.10): a volta do Pedro."""
        if d.chave in ("sobressalto", "sentiu_falta"):
            fora = {"fora_s": d.fmt["fora_s"]} if "fora_s" in (d.fmt or {}) else {}
            return Disparo("pedro_voltou", d.motivo, None,
                           {"cochilou": d.chave == "sobressalto", "causa": "pedro_voltou", **fora})
        return d

    @staticmethod
    def _evento(d: Disparo) -> tuple[str, str] | None:
        """Acontecimento de humor (acordo §1) que o disparo carrega, ou None."""
        k, v = d.chave, d.variante
        if k in ("hot", "fps_drop"):
            return ("fps_recuperou" if v in ("alivio", "recuperou") else "fps_episodio"), "jogo"
        if k == "claude_terminou":
            return ("claude_fim", "claude") if float(d.fmt.get("dur_s", 0)) > CLAUDE_LONGO_S else None
        if k == "pedro_voltou":
            return None  # o Δ sai na cena, pelo degrau da habituação (``_tocar_cena``)
        if d.motivo.startswith("turno: "):
            tag = f"tag_{d.motivo[7:]}"
            return (tag, "pedro") if tag in _estado.EVENTOS else None
        return EVENTO_DE.get(k)

    def _tocar_cena(self, cena: Cena, now: float, rel: float, hour: int, ctx: dict) -> None:
        """Toca a cena do diretor: as antigas com o humor/fala de antes, o catálogo com os bloqueios."""
        disp, opts = self._origem.get(cena.causa, (None, {}))
        linha_placar = (disp.fmt or {}).get("placar_linha") if disp is not None else None
        if cena.tipo == "pedro_voltou" and cena.ramo in VOLTA_EVENTO:
            self.humor.aplicar(Evento(VOLTA_EVENTO[cena.ramo], "pedro", rel), rel)
        antiga = "skips" if cena.tipo == "impaciente" else (
            disp.chave if disp is not None and disp.chave in REACTIONS else None)
        roteiro = (cena.tipo, cena.ramo) in CENAS or (cena.tipo, None) in CENAS
        passos = cena.passos
        df = governador._achar(disp, self.defs) if disp is not None and not roteiro else None  # noqa: SLF001
        if antiga is not None:
            r = REACTIONS[antiga]
            classes = frozenset({Classe.MUSICA}) if antiga.startswith("music_") else frozenset()
            d = Def(antiga, "antiga", antiga, passos, classes,
                    opts.get("mood") or self.taste.mood(antiga, r.mood), r.prio, 0.0,
                    fala=antiga if opts.get("talk", True) else None)
            if disp is None or disp.chave != antiga:
                disp = Disparo(antiga, "diretor")
        elif df is not None:
            d = df
            if cena.passos == df.passos:
                passos = governador.aplicar_bloqueios(df, {**ctx, "agora": rel})
            governador._aprovar(df, disp, rel, hour, self.estado)  # noqa: SLF001 — cooldown/blush/lágrima
        else:
            base = CENAS.get((cena.tipo, cena.ramo)) or CENAS.get((cena.tipo, None))
            d = base or Def(cena.tipo, "cena", cena.tipo, passos, frozenset())
            disp = Disparo(cena.tipo, disp.motivo if disp is not None else "diretor", cena.ramo,
                           disp.fmt if disp is not None else {})
        self.tocar(d, disp, now, passos)
        if linha_placar:  # pós-batalha / "bom dia": 1 linha na expressão que já sai
            self._falar_placar(linha_placar, now)
        ctx["ultima_expressao_em"] = rel
        self._log("cena" if roteiro else "ativa", d.chave, disp.motivo, now, d, disp, cena.causa)

    def _passivas(self, ctx: dict, now: float, rel: float, hour: int) -> None:
        dr = self.diretor
        if self._virada is not None and self._tocar_virada(ctx, now, rel, hour):
            return
        if rel - ctx.get("_passivas_inicio", rel) >= passivas.AQUECIMENTO_S:
            cena = dr.truque(rel, ctx)
            if cena is not None:
                self._tocar_cena(cena, now, rel, hour, ctx)
                return
        esc = self.torcida.no_slot(rel, ctx.get("momento"), dr.gov, dr._ctx_gov(), self.rng)  # noqa: SLF001
        if esc is not None:
            self._tocar_torcida(esc, ctx, now, rel, hour)
            return
        fatores = self.sem_sentido.fatores(ctx.get("momento"), rel)
        extra = (self.sortear(ctx, rel, self.rng, fatores) if fatores
                 else self.sortear(ctx, rel, self.rng))
        if extra is None:
            return
        if extra.chave == passivas.ATENCAO:  # piso de vida: olhada dirigida, fora de cota
            dr.gov.registrar(Pedido(Tipo.ATENCAO, "atencao"), rel)
            self._olhar(self._card_piso(ctx), now, "piso", dr.vida["atencao_ms"][1])
            return
        d = governador._achar(extra, self.defs)  # noqa: SLF001
        if d is None:
            return
        if dr.sortear_passiva([extra.chave], rel, ctx) is None:
            ctx["_passivas_recusadas"] = [*(ctx.get("_passivas_recusadas") or [])[-7:], rel]  # piso
            if extra.motivo == "piso":  # V0.9: o piso não fica sem nada (governador recusou)
                dr.gov.registrar(Pedido(Tipo.ATENCAO, "atencao"), rel)
                self._olhar(self._card_piso(ctx), now, "piso", dr.vida["atencao_ms"][1])
            neg = Pedido(Tipo.GESTO, extra.chave, negativa=True)
            if extra.chave in _diretor.NEGATIVAS and \
                    dr.gov.motivo(neg, rel, dr._ctx_gov()) == "negativa_sem_causa":  # noqa: SLF001
                self._log("descartada_sem_causa", extra.chave, extra.motivo, now)
            return
        if d.chave == _torcida.CHAVE:  # a do sorteio conta no intervalo e na alternância do piso
            self.torcida.registrar(rel, extra.variante)
            d = com_suor(d) if ctx.get("episodio") else d
            self.humor.aplicar(Evento("torcida", "jogo", rel), rel)
        self.tocar(d, extra, now, governador.aplicar_bloqueios(d, {**ctx, "agora": rel}))
        governador._aprovar(d, extra, rel, hour, self.estado)  # noqa: SLF001
        ctx["ultima_expressao_em"] = rel
        self._marcar(d.chave, ctx, rel, now)
        self._log("gesto", d.chave, extra.motivo, now, d, extra)

    # ------------------------------------------------------------ placar, torcida, sem sentido

    def _tocar_torcida(self, esc, ctx: dict, now: float, rel: float, hour: int) -> bool:
        """Piso da ``torcida`` (já aprovado pelo governador): suor com episódio aberto e o Δ."""
        disp = Disparo(esc.chave, esc.causa, esc.var)
        d = governador._achar(disp, self.defs)  # noqa: SLF001
        if d is None:
            return False
        d = com_suor(d) if ctx.get("episodio") else d
        self.tocar(d, disp, now, governador.aplicar_bloqueios(d, {**ctx, "agora": rel}))
        governador._aprovar(d, disp, rel, hour, self.estado)  # noqa: SLF001
        self.humor.aplicar(Evento("torcida", "jogo", rel), rel)  # Δ = estado.EVENTOS (= [vida.torcida])
        ctx["ultima_expressao_em"] = rel
        self._log("gesto", d.chave, esc.causa, now, d, disp, esc.causa)
        return True

    def _tocar_virada(self, ctx: dict, now: float, rel: float, hour: int) -> bool:
        """Virada do placar no slot de passiva: ``piscadinha`` (ela) / ``soprando_franja`` (ele, com
        a causa ``placar:virada``). Recusada pelo governador, a virada só muda o número."""
        v, self._virada = self._virada, None
        disp = Disparo(v["chave"], "placar:virada")
        d = governador._achar(disp, self.defs)  # noqa: SLF001
        if d is None or self.diretor.sortear_passiva([d.chave], rel, ctx) is None:
            return False
        self.tocar(d, disp, now, governador.aplicar_bloqueios(d, {**ctx, "agora": rel}))
        governador._aprovar(d, disp, rel, hour, self.estado)  # noqa: SLF001
        ctx["ultima_expressao_em"] = rel
        self._marcar(d.chave, ctx, rel, now)
        self._log("gesto", d.chave, disp.motivo, now, d, disp, "placar:virada")
        return True

    def _ref(self, origem: str, rel: float) -> str:
        """Id da linha de origem de um ponto: ``<hora local ISO>#<origem>``."""
        return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(rel)) + "#" + origem

    def _pontuar(self, fonte: str | None, origem: str, rel: float) -> _placar.Ponto | None:
        """Ponto no placar (se a fonte/teto deixar): grava a linha e guarda a virada."""
        if not fonte:
            return None
        p = self.placar.pontuar(fonte, self._ref(origem, rel), rel)
        return self._ponto(p, rel)

    def _ponto(self, p: _placar.Ponto | None, rel: float) -> _placar.Ponto | None:
        if p is None:
            return None
        linha = {"tipo": "placar", "momento": str(self.ctx.get("momento") or ""), **p.linha}
        registro.gravar_placar(linha, self.registro_file or registro.REGISTRO_FILE)
        if p.virada is not None:
            self._virada = p.virada
            self.diretor.causas["placar:virada"] = rel  # a negativa dele tem culpado: o ponto
        return p

    def corpo_mostrou(self, causa: str) -> None:
        """O sprite fez mesmo o gesto da ``causa``: o truque passa a valer (placar b10)."""
        if causa == "reacao:truque":
            self.diretor.truque_visto = True

    def _placar_truque(self, lado: str, agora: float) -> None:
        """Gancho do diretor no fim da janela do truque (aplaudido → ela; ignorado → ele)."""
        fonte = "ela_truque_aplaudido" if lado == "aplaudido" else "ele_truque_ignorado"
        self._pontuar(fonte, f"truque:{lado}", agora)

    def _placar_tick(self, ctx: dict, disparos: list[tuple[Disparo, dict]],
                     rel: float) -> list[tuple[Disparo, dict]]:
        """Fontes do placar deste tick: fim de partida (com a linha pós-batalha na expressão que já
        sai), faixa até o fim / pulo (nota 2, Ado/Favorita) e "ativo depois da 1h"."""
        ep = ctx.get("_sistema_ep")
        fim = getattr(ep, "fim_partida", None)
        if fim is not None:
            ep.fim_partida = None
            fonte = _episodio.fonte_placar(fim, float(self.vida["placar"]["partida_min_min"]))
            linha = _placar.Placar.linha_pos_batalha(self._pontuar(fonte, "game_off", rel))
            if linha:
                disparos = [(replace(d, fmt={**(d.fmt or {}), "placar_linha": linha}), o)
                            if d.chave in POS_BATALHA else (d, o) for d, o in disparos]
        m = ctx.pop("_musica_fim", None)
        if m is not None:
            origem = "faixa:" + "|".join(m.get("faixa") or ())
            if m.get("nota") == 2 and m.get("ate_fim"):
                self._pontuar("ele_faixa_nota2", origem, rel)
            elif m.get("nota") == 2 and m.get("pulo"):
                self._pontuar("ela_pulo_nota2", origem, rel)
            if m.get("especial") and m.get("ate_fim"):
                self._pontuar("ela_favorita_ado", origem, rel)
        trabalho = ctx.get("claude") or ctx.get("estudando")
        lazer = (ctx.get("jogo") or self._track is not None) and not trabalho
        if lazer and float(ctx.get("inatividade_s") or 0.0) < ATIVO_S:  # trabalho nunca conta
            self._ponto(self.placar.ativo(rel, self._ref("ativo", rel)), rel)
        return disparos

    def _falar_placar(self, linha: str, now: float) -> None:
        """A linha do placar substitui a fala da expressão (se as falas estão ligadas)."""
        if self.taste.lines.get("geral", True):
            self.line, self.line_until, self._last_line = linha, now + LINE_SECS, now

    # ------------------------------------------------------------ API para a UI e a voz

    def _agora(self) -> float:
        """Relógio da vida fora do tick (o do último tick; antes do 1º, o de parede)."""
        if "agora" not in self.ctx:
            return self.clock()
        return self._rel(max(float(self.ctx["agora"]), self._ui_now))

    def placar_resumo(self) -> dict:
        """Hover do medidor: ``{"texto": "Condessa X × Y Pedro · semana X × Y", "ultimos": [...]}``."""
        return self.placar.resumo(self._agora())

    def ajustes(self) -> int:
        """Quantos pesos o "sem sentido" está ajustando agora ("ajustes: N")."""
        return self.sem_sentido.ajustes(self._agora())

    def ultimas_expressoes(self, n: int = 3) -> list[dict]:
        """As ``n`` últimas linhas de expressão (alvos do ✗ / atalho), a mais nova por último."""
        return [dict(x) for x in self._expressoes[-n:]]

    def marcar_sem_sentido(self, alvo: dict | None = None, gesto: str = "atalho",
                           now: float | None = None) -> dict:
        """Pedro marcou "isso foi sem sentido". ``alvo`` = linha de ``ultimas_expressoes`` (None =
        a última expressão; sem nenhuma, ``alvo: nenhum``). O mesmo alvo em ≤ ``desfazer_s`` desfaz.
        Toca o ``hm… anotado`` (``B7 C12 ?`` 700): sem ânimo, sem placar, fora do ritmo. Devolve a
        linha gravada no ``sem-sentido.jsonl``."""
        if alvo is None and self._expressoes:
            alvo = self._expressoes[-1]
        if now is not None:
            self._ui_now = max(self._ui_now, now)
        rel = self._agora() if now is None else self._rel(now)
        linha = self.sem_sentido.marcar(alvo, gesto, rel)
        if "desfeito" not in linha and now is not None and self.ctx.get("magui", PARADA) == PARADA:
            r = _sem_sentido.REACAO
            d = Def("sem_sentido", "gesto", "sem_sentido", _passos(f"{r.rosto} {r.ms}"), frozenset())
            self.tocar(d, Disparo("sem_sentido", gesto), now)
        return linha

    def sem_sentido_voz(self, now: float | None = None) -> dict:
        """Voz "isso foi sem sentido": a última expressão de ≤ ``voz_janela_s`` (relógio de parede,
        o ``t`` da linha); sem nenhuma na janela, ``alvo: nenhum`` (o núcleo diz que não sabe)."""
        janela = float(self.sem_sentido.cfg.get("voz_janela_s", 60))
        alvo = self._expressoes[-1] if self._expressoes else None
        if alvo is None or self.clock() - float(alvo.get("t", 0.0)) > janela:
            return self.marcar_sem_sentido({}, "voz")  # vazio = ``nenhum``; sem o "hm… anotado"
        return self.marcar_sem_sentido(alvo, "voz", now)

    def _contadores(self, ctx: dict, rel: float, now: float) -> None:
        """Franja/cantando (≤ 1 por espera/faixa) e a escada do Tédio no ``ctx`` (acordo §3); as
        causas vivas de negativa (``claude_esperando``, ``ignorada``) vão para o diretor."""
        mk = self._marcas
        if mk["momento_desde"] != self._momento_desde:  # momento novo: zera o que é por momento
            mk.update(momento_desde=self._momento_desde, franja_espera=False, encarando=False,
                      ei_pendente=None, ei_ignorado=False)
        if mk["faixa"] != self._track or "cantando" not in mk:
            mk.update(faixa=self._track, franja_faixa=False, cantando=False)
        pend = mk["ei_pendente"]
        if pend is not None:  # "ei, tô aqui" esperando resposta: clique nela ou turno do Pedro
            turno = ctx.get("turno_pedro_ha_s")
            if any(c[0] >= pend for c in self._cliques) or (turno is not None and now - turno >= pend):
                mk["ei_pendente"] = None
            elif now - pend >= float(_momento.limiar(ctx, "escada_ei_resposta_s")):
                mk.update(ei_pendente=None, ei_ignorado=True)
        ei = mk["ei_em"]
        ctx.update(franja_na_espera=mk["franja_espera"], franja_na_faixa=mk["franja_faixa"],
                   cantando_na_faixa=mk["cantando"], encarando_feito=mk["encarando"],
                   ei_to_aqui_ha_s=None if ei is None else max(0.0, rel - ei),
                   ei_ignorado=mk["ei_ignorado"])
        if ctx["ei_ignorado"]:
            self.diretor.causas["ignorada"] = rel
        if ctx.get("claude_esperando"):
            self.diretor.causas["claude_esperando"] = rel

    def _marcar(self, chave: str, ctx: dict, rel: float, now: float) -> None:
        """Passiva que saiu: conta para os limites por espera/faixa e anda a escada do Tédio."""
        mk = self._marcas
        if chave == "soprando_franja":
            mk["franja_espera"] = mk["franja_espera"] or ctx.get("momento") == Momento.ESPERANDO
            mk["franja_faixa"] = mk["franja_faixa"] or self._track is not None
        elif chave == "cantando_junto":
            mk["cantando"] = True
        elif chave == "encarando":
            mk["encarando"] = True
        elif chave == "ei_to_aqui":
            mk.update(ei_em=rel, ei_pendente=now)
        elif chave == "beicinho":
            mk["ei_ignorado"] = False

    def _card_piso(self, ctx: dict) -> str:
        """Para onde ela olha no piso de vida: o que combina com o momento."""
        m = ctx.get("momento")
        if m in (Momento.CURTINDO, Momento.OUVINDO, Momento.ATURANDO):
            return "player"
        if m in (Momento.ESPERANDO, Momento.TRABALHANDO_JUNTO, Momento.NO_FLOW, Momento.ESTUDANDO):
            return "claude"
        return self.rng.choice(("history", "radio", "magi"))

    def _repouso(self, ctx: dict, m: Momento, faixa, fs, now: float, rel: float) -> None:
        post = self.vida_estado.postura
        sin = humor.sinais(ctx)  # musica_nota None sem música (o ctx guarda 0 para os detectores)
        alvo = repouso.fone_alvo(m, sin)
        livre = self.diretor.tocando(rel) is None and (self._seq is None or now >= self.until)
        if alvo != post.fone and livre:
            if self._fone_errado is None:
                self._fone_errado = rel
            elif rel - self._fone_errado >= FONE_ESPERA_S and rel - (ctx.get("ultima_expressao_em")
                                                                     or -1e18) >= float(
                    self.vida["min_entre_expressoes_s"]):  # passo de cena (P11), sem rajada (V0.9)
                self._fone_errado = None
                tipo = "recoloca_fone" if alvo == Fone.CABECA else "musica_parou"
                self.diretor._tocar(_diretor.Acontecimento(tipo, None, tipo, "fone", 3, tipo), rel)  # noqa: SLF001
                if self.diretor.prontas:
                    self._tocar_cena(self.diretor.prontas.popleft(), now, rel, ctx["hora"], ctx)
        elif alvo == post.fone:
            self._fone_errado = None
        ctx["fone"] = sin["fone"] = post.fone
        self.repouso = repouso.rosto(m, faixa, fs, post, sin)
        marca = (self.repouso, str(faixa), str(m))
        if marca != self._repouso_log:
            self._repouso_log = marca
            self._log("repouso", f"{self.repouso.eyes} {self.repouso.mouth}", "repouso", now)

    def medidor(self, now: float) -> tuple[float, str, str | None, tuple]:
        """(ânimo −1..+1, cor, momento, causas ``(texto, Δ, há_s)``) para o ``Snapshot``."""
        rel = self._rel(now)
        v, cor, mom, causas = self.humor.medidor()
        return v, cor, mom or None, tuple((c.texto, c.delta, max(0.0, rel - c.em)) for c in causas)

    def _salvar(self, rel: float) -> None:
        """Humor, postura e contadores do governador no ``Estado`` (a cada ``SALVAR_S``)."""
        if rel - self._salvo_em < SALVAR_S:
            return
        self._salvo_em = rel
        self.vida_estado.governador = {**self.diretor.gov.exportar(), "boot": self._boot()}
        self.vida_estado.placar = self.placar.exportar()
        self.vida_estado.sem_sentido = self.sem_sentido.exportar(rel)
        self.vida_estado.torcida = self.torcida.exportar(rel)
        try:
            self.vida_estado.salvar(rel, self.estado_file)
        except OSError:
            pass

    def _log(self, tipo: str, chave: str, motivo: str, now: float, d: Def | None = None,
             disp: Disparo | None = None, causa: str | None = None) -> None:
        h, ctx = self.humor, self.ctx
        campos = {"tipo": tipo, "momento": str(ctx.get("momento") or ""),
                  "filtros": sorted(str(f) for f in ctx.get("filtros") or ()),
                  "faixa": str(ctx.get("faixa_humor") or ""), "animo": round(h.animo, 3),
                  "energia": round(h.energia, 3), "causa": causa}
        caminho = self.registro_file or registro.REGISTRO_FILE
        if tipo in ("gesto", "cena", "ativa"):  # a olhada para um painel é só do rosto
            self.para_o_corpo.append((d.chave if d is not None else chave,
                                      disp.variante if disp is not None else None, causa or motivo))
        if tipo in EXPRESSOES:  # alvo do "sem sentido" (a linha de origem, como foi gravada)
            self._expressoes = [*self._expressoes[-(EXPRESSOES_N - 1):], {
                "t": self.clock(), "chave": d.chave if d is not None else chave,
                "variante": disp.variante if disp is not None else None, "motivo": motivo,
                **campos}]
            if (d.chave if d is not None else chave) in POSITIVAS:
                self.torcida.positiva(self._rel(now))
        if d is not None and disp is not None:
            registro.gravar(d, disp, self.clock(), caminho, campos)
        else:
            registro.gravar_vida(chave, motivo, self.clock(), caminho, campos)

    # ------------------------------------------------------------ detalhes

    @staticmethod
    def _is_hot(snap, was: bool = False) -> bool:
        temps = [x for x in (snap.cpu_temp, snap.gpu_temp) if x is not None]
        return bool(temps) and max(temps) >= (COOL_C if was else HOT_C)

    def _cleanup_stamp(self) -> str | None:
        """Marca da última faxina que valeu a pena (a mesma régua da fala do núcleo: ≥ 1 GB)."""
        data = _load_json(self.cleanup_file) if self.cleanup_file else {}
        try:
            worth = int(data.get("freed_bytes", 0)) >= CLEANUP_MIN_BYTES
        except (TypeError, ValueError):
            worth = False
        return data.get("at") if worth else None

    def favorite_of_day(self) -> str:
        """Favorita do Dia: sorteada pela data entre artistas com nota ≥ o piso do acordo."""
        pool = self.taste.candidates(int(self.taste.ctx("favorita_dia_piso", -1)))
        if not pool:
            return ""
        h = int(hashlib.sha1(self._day.encode()).hexdigest(), 16)
        return pool[h % len(pool)]

    def _music(self, snap, now: float, hour: int, first: bool = False) -> None:
        tr = snap.track
        key = (tr.title, tr.artist) if tr is not None and getattr(tr, "title", None) else None
        if key != self._track:
            self._track, self._track_at, self._pending = key, now, None
            if key is not None and not first:
                self._new_track(key, snap, now, hour)
        if self._pending and now >= self._pending[0] and self._pending[1] == self._track:
            _, _, rkey, variant, mood, fmt = self._pending
            self._pending = None
            self._musica.append((Disparo(rkey, "musica_nota", variant, fmt), {"mood": mood}))

    def _new_track(self, key: tuple, snap, now: float, hour: int) -> None:
        title, artist = key[0] or "", key[1] or ""
        day = time.strftime("%Y%m%d", time.localtime(self.clock()))
        if day != self._day:
            self._plays, self._day, self._fav_used = {}, day, False
        self._plays[key] = plays = self._plays.get(key, 0) + 1
        new = self._artista_novo = bool(artist) and norm(artist) not in self._seen
        gaming = bool(snap.gaming)
        claude = bool(getattr(snap.claude, "running", 0))
        v = self._verdict = self.taste.verdict(title, artist, hour, plays, gaming, claude)
        pedro = self.taste.pedro_favorite(title, artist)
        rkey, variant, mood = self._decide(v, plays, gaming, hour, now, pedro)
        ev = EVENTO_NOTA.get(v.note)
        if v.note >= 1 and variant == "favorita":
            ev = "favorita"
        elif v.note >= 1 and v.artist == "ado":
            ev = "ado"
        if ev is not None:
            self._eventos.append((ev, "musica"))
        if rkey is None:
            return
        causa = f"faixa:{title}|{artist}"
        fmt = {"artist": artist, "nota": NOTA_DE.get(rkey), "ado": v.artist == "ado", "causa": causa}
        if new:
            self._remember(artist)
        if new and v.note >= 0 and not v.known and not gaming:
            self._musica.append((Disparo("music_new", "musica_nova", None,
                                         {"artist": artist, "causa": causa + ":novo"}), {}))
            self._pending = (now + float(self.taste.ctx("novo_segundos", 10)), key, rkey, variant, mood, fmt)
            return
        talk = not gaming or variant == "batalha"  # jogando, só a fala de chefe passa
        self._musica.append((Disparo(rkey, "musica_nota", variant, fmt), {"mood": mood, "talk": talk}))

    def _decide(self, v: Verdict, plays: int, gaming: bool, hour: int, now: float,
                pedro: bool = False) -> tuple[str | None, str | None, str | None]:
        """Reação (chave, variante da fala, humor) para o veredito, pelas regras do acordo."""
        note, night = v.note, _in_hours(hour, self.taste.ctx("madrugada", [22, 4]))
        if gaming and note not in (2, -2):
            return None, None, None  # jogando: o rosto só reage aos extremos
        if note <= -1 and pedro:
            return "music_tolerate", None, None
        if v.artist and v.artist == self.favorite_of_day() and not self._fav_used:
            self._fav_used = True
            boosted = min(2, note + 1)
            if boosted >= int(self.taste.ctx("favorita_dia_amor_min", 1)):
                return "music_love", "favorita", None
            return "music_like", "favorita", None
        if plays >= int(self.taste.ctx("repeticao_acostuma", 5)):
            if note == 2:
                return "music_love", "quinta", "love"
            if note <= 0:
                return "music_tolerate", None, None
        if note == 2:
            if v.rival:
                return "music_love", "rival", self.taste.section("rivais").get("humor", "happy")
            if gaming and "trilha" in v.genres:
                return "music_love", "batalha", self.taste.mood("music_love_batalha", "focus")
            return "music_love", "madrugada" if night else None, None
        if note == -2:
            early = hour < int(self.taste.ctx("sem_careta_ate", 8))
            recent = now - self._last_hate < 60 * float(self.taste.ctx("careta_intervalo_min", 30))
            if early or recent:
                return "music_meh", None, "sleepy" if early else None
            self._last_hate = now
            return "music_hate", "slowed" if v.slowed else None, None
        return MUSIC_BY_NOTE[note], None, None

    def _remember(self, artist: str) -> None:
        self._seen.add(norm(artist))
        try:
            self.seen_file.parent.mkdir(parents=True, exist_ok=True)
            self.seen_file.write_text(json.dumps({"artists": sorted(self._seen)}, ensure_ascii=False),
                                      encoding="utf-8")
        except OSError:
            pass
