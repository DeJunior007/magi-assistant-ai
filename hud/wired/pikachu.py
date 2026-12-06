"""O Pikachu no palco: aparece enquanto um emulador Nintendo está aberto (aprovado pelo Pedro em 2026-11-26).

Arte de terceiros (Pokémon): a folha **não** fica no repositório. Ela é gerada por
``~/Documentos/condessa-pet/pixel-art/pikachu_folha.py`` em ``~/.local/share/magi/pikachu/``
(``MAGI_PIKACHU_DIR`` muda); sem ela o palco segue sem o Pikachu.

Comportamento (um ``palco.Elemento``, como a gata):

- **chegar**: com ``ator.emulacao`` presente (o HUD põe o ``emulador.Emulacao`` no ator), ele sai de trás
  do card do rádio (``BASTIDOR``) andando de 4 patas até o lugar dele ao lado da Condessa
  (``PIKACHU_PONTOS``), para em pé e dá um pulinho; a gata desconfia dele (``Gata.desconfiar``);
- **ficar**: em pé, sentado, deitado ou dormindo (mais à noite), trocando por dissolve curto; de vez em
  quando um pulo ou uma faísca;
- **seguir**: ela parada num ponto novo há ``SEGUE_S``: ele anda até lá (no outro piso, passa por trás
  dos cards como ela). No santuário (geometria com vagas) só depois de ``SEGUE_LONGE_S``, para não andar a
  cada ação curta dela; ``SEGUE_S`` fica para quando ela parou em cima dele;
- **dar licença** (``condessa_pontos.Licenca``, santuário): ela vai para onde ele está: levanta pose por pose
  e anda para a vaga dele no ponto, antes de ela chegar;
- **ir embora**: o emulador fechou: ele levanta e volta andando para trás do card do rádio.

No santuário (borda ``"esquerda"``, D9, C5) ele entra pela esquerda do andar de baixo ou aparece no andar de
cima vindo da esquerda (sorteio, ``PIKACHU_MESMO_ANDAR``): no andar dela, anda até o lugar dele; no outro,
espia (anda um pouco, pula) e depois vai até ela como num seguir. Para trocar de andar ele nunca usa a
escada: sai pela esquerda e entra pela esquerda do outro andar (``Geometria.rota_pet``). Vai embora pela
esquerda. Atrás do guarda-corpo de cima ele recebe a frente, como a gata.

Coordenadas na base 1920 (as mesmas de ``condessa_pontos``); as poses olham para a esquerda e o andar
para a direita é o espelho.
"""

from __future__ import annotations

import logging
import os
import random
from pathlib import Path

import numpy as np
from PySide6.QtCore import QRect, QRectF
from PySide6.QtGui import QPainter

from . import condessa_pontos as cp
from .folhas import Montador, QuadroM, Quadros, _np_qimage, _qimage_np, com_dur, ponte
from .geometria import Geometria
from .pet_vivo import (
    Parado,
    Passeio,
    desvio_do_corpo,
    espelhar_no_corpo,
    fase_do_andar,
    fechar_olhos,
    ler_avanco,
    ler_desenhados,
    ler_marcha,
    ler_vida,
    respirar,
    tags_da_marcha,
)
from .sprites import Folha, Player

log = logging.getLogger(__name__)

PIKACHU_DIR = Path(os.environ.get("MAGI_PIKACHU_DIR", Path.home() / ".local/share/magi/pikachu"))
PIKACHU_JSON = PIKACHU_DIR / "pikachu-sheet.json"

#: onde ele fica (x na base 1920, piso) quando a Condessa está em cada ponto: do outro lado da gata
#: (apelido de compatibilidade: a tabela vem da geometria, ``geo.pikachu_pontos``)
PIKACHU_PONTOS: dict[str, tuple[float, str]] = dict(cp.GEO.pikachu_pontos)
VEL = 80.0  # base 1920 por segundo andando
SEGUE_S = 4.0  # ela parada no ponto novo esse tempo: ele vai atrás
#: (condessa-rotinas, M2) com vagas na geometria: só vai atrás com ela lá há esse tempo, se não estiver no caminho
SEGUE_LONGE_S = 20.0
LEVANTA = {"dormindo": "deitado", "deitado": "sentado", "sentado": "em-pe"}  # (M2) para dar licença
LEVANTA_S = 0.35  # cada passo do levantar (o dissolve e um respiro)
#: (borda "esquerda") chance de entrar no andar em que ela está; senão, no outro (e vai até ela pela borda)
PIKACHU_MESMO_ANDAR = 0.7
ESPIA = 110.0  # (borda "esquerda", no outro andar) quanto ele anda para dentro do limite antes de ir até ela
POSES = ("em-pe", "sentado", "deitado", "dormindo")
PONTE_PASSOS, PONTE_MS = 2, 90
#: (onda 0) dissolves dos tiros: "fora" = de/para em pé; "dentro" = entre os quadros dele (começa na pose parada)
PONTE_TIRO = {"pulo": "fora", "faisca": "fora", "uivar": "dentro"}
VIVOS_MAX = 24  # imagens da respiração e da piscada guardadas


#: trocas de pose desenhadas (a tag da folha, se houver, entra no lugar do dissolve; a volta é ela ao
#: contrário)
TROCAS = {"sentar": ("em-pe", "sentado"), "deitar": ("sentado", "deitado"),
          "adormecer": ("deitado", "dormindo")}


def _folha(json_path: Path, pre: str = "pk", poses: tuple[str, ...] = POSES,
           extras: tuple[str, ...] = ("pulo", "faisca"), marcha=None) -> Folha:
    """A folha montada de um pet de chão: ``<pre>-<pose>`` de cada pose parada e ``<pre>-andar`` viram
    ``<pre>:<pose>``, ``<pre>:andar`` e o espelho ``<pre>:andar-d``, com dissolves curtos entre todas
    (``<pre>:a>b``); os ``extras`` (um tiro só) entram como ``<pre>:<extra>``. Com ``marcha`` (``pet_vivo``),
    nada de dissolve de ou para o andar: entram o partir, o parar e o giro da folha. ``TROCAS``: sentar,
    deitar e adormecer desenhados. Os tiros em ``meta.magi.desenhados`` não levam dissolve."""
    m = Montador()
    m.add_folha(json_path, "")
    T = m.tag
    prontos = ler_desenhados(json_path)
    um = {p: T(f"{pre}-{p}")[0] for p in poses}
    for p in poses:
        m.add_tag(f"{pre}:{p}", T(f"{pre}-{p}"))
    if marcha is not None:
        tags_da_marcha(m, pre, pre, marcha.eixo)
        nos = poses
    else:
        andar = T(f"{pre}-andar")
        m.add_tag(f"{pre}:andar", andar)
        desvio = desvio_do_corpo(andar)  # o espelho gira no meio do corpo, e não no rosto (onda 0 do andar)
        m.add_tag(f"{pre}:andar-d", [espelhar_no_corpo(q, desvio) for q in andar])
        um["andar"], um["andar-d"] = andar[0], espelhar_no_corpo(andar[0], desvio)
        nos = (*poses, "andar", "andar-d")
    for t, (a, b) in TROCAS.items():
        if f"{pre}-{t}" in m.tags and {a, b} <= set(poses):
            m.add_tag(f"{pre}:{a}>{b}", T(f"{pre}-{t}"))
            m.add_tag(f"{pre}:{b}>{a}", T(f"{pre}-{t}")[::-1])
    # dissolves curtos entre as poses paradas e o andar (a ponte + o 1º quadro do destino)
    for a in nos:
        for b in nos:
            if a != b and f"{pre}:{a}>{b}" not in m.tags:
                m.add_tag(f"{pre}:{a}>{b}", ponte(um[a], um[b], PONTE_PASSOS, PONTE_MS))
    for x in extras:
        qs, como = T(f"{pre}-{x}"), None if f"{pre}-{x}" in prontos else PONTE_TIRO.get(x)
        cru = qs
        if como == "fora":
            # as pontes saem da espera do 1º e do último quadro: o tiro não fica mais comprido (a licença espera)
            a = max(PONTE_MS, qs[0].dur - PONTE_PASSOS * PONTE_MS)
            z = max(PONTE_MS, qs[-1].dur - 2 * PONTE_PASSOS * PONTE_MS + qs[0].dur - a)
            qs = [com_dur(qs[0], a), *qs[1:-1], com_dur(qs[-1], z)] if len(qs) > 1 else qs
            qs = (ponte(um["em-pe"], qs[0], PONTE_PASSOS, PONTE_MS) + qs
                  + ponte(qs[-1], um["em-pe"], PONTE_PASSOS, PONTE_MS))
        elif como == "dentro":
            qs = [q for i, b in enumerate(qs)
                  for q in ((ponte(qs[i - 1], b, PONTE_PASSOS, PONTE_MS) if i else []) + [b])]
        m.add_tag(f"{pre}:{x}", qs)
        if PONTE_TIRO.get(x) != "dentro" and marcha is None:
            # chegou andando: um dissolve só, do andar para o 1º quadro do tiro
            resto = qs[PONTE_PASSOS:] if como == "fora" else cru
            for a in ("andar", "andar-d"):
                m.add_tag(f"{pre}:{a}>{x}", ponte(um[a], cru[0], PONTE_PASSOS, PONTE_MS) + resto)
    return m.folha()


class Pikachu(Passeio, cp.ComLicenca):
    """O Pikachu: terceiro ator do palco (um ``palco.Elemento``). Ver o docstring do módulo.

    É também a base dos outros pets de chão (``pets_witcher``): ``NOME`` (a chave na geometria: borda,
    vagas, rota), ``PRE`` (o prefixo das tags), ``POSES``/``EXTRAS`` (a folha), ``_ativo`` (quando está no
    palco), ``_pontos`` (onde fica), ``CHEGADA`` (o tiro ao chegar), ``DESCONFIA`` (a gata desconfia dele) e
    ``_ocioso`` (o que faz parado)."""

    NOME = "pikachu"
    PRE = "pk"
    POSES = POSES
    EXTRAS = ("pulo", "faisca")
    CHEGADA: str | None = "pulo"
    DESCONFIA = True
    VEL = VEL
    PISCA = True  # (onda 0) parado, pisca sozinho (além de respirar)

    def __init__(self, ator, gata=None, json_path: Path = PIKACHU_JSON,
                 rng: random.Random | None = None, geo: Geometria = cp.GEO) -> None:
        self.ator = ator
        self.geo = geo
        #: por onde ele entra e sai (no palco antigo: andando de trás do card do rádio)
        self.borda = geo.bordas[self.NOME]
        if self.borda.tipo not in ("bastidor", "esquerda") or self.borda.x is None:
            raise ValueError(f"{self.NOME}: borda {self.borda.tipo!r} (só 'bastidor' ou 'esquerda')")
        self.gata = gata
        self.rng = rng or random.Random()
        self.marcha = ler_marcha(json_path, self.PRE)
        self.folha = self._ler_folha(json_path)
        self.quadros = Quadros(self.folha, cache=16)
        self.player = Player(self.folha, regras={}, loop_inicial=f"{self.PRE}:em-pe")
        self.player.iniciar(0.0)
        self._preparar_passeio(self.VEL, (f"{self.PRE}:andar", f"{self.PRE}:andar-d"),
                               ler_avanco(json_path, f"{self.PRE}-andar"))
        self._tiro: tuple[str, str] | None = None  # (tag, loop de volta) esperando o dissolve acabar
        #: (folha com ``meta.magi.vida``) o rabo, as orelhas, o pelo e a piscada em todos os quadros; sem ela,
        #: a ``Parado`` de sempre. (sorteio à parte: não mexe no do cérebro)
        self.vida = ler_vida(json_path, self.folha, random.Random(), self.PISCA)
        self.parado = Parado(random.Random(), self.PISCA)
        self._fase = (False, False)  # (respirando para baixo, olhos fechados)
        self._vivos: dict = {}
        self.visivel = False
        self.x, self.piso = self.borda.x, geo.piso_casa
        self.pose = "em-pe"  # pose parada atual (ou "andar"/"andar-d")
        self._rota: list[tuple[float, str]] = []  # pontos (x, piso) a percorrer; troca de piso no bastidor
        self._saindo = False
        self._oculto = False  # (marcha) acabou de aparecer na borda, escondido: entra já andando
        self._forcado = False  # (marcha) tem de ir, mesmo que seja perto (a licença)
        self._chegou_cb = False
        self._prox = 0.0
        self._levanta_em = 0.0  # (licença) quando dá para o próximo passo do levantar
        self._t = None  # último mono do tick
        self._ponto_dela: tuple | None = None
        self._ponto_desde = 0.0
        self._visto: tuple | None = None
        self._rect_antes: QRectF | None = None
        self._rects: list[QRectF] = []
        #: o que aconteceu desde a última leitura do HUD ("chegou", "faisca", "saiu"): o rosto da Condessa
        self.eventos: list[str] = []
        #: §3.4 do acordo: nos 5 primeiros dias com ele a gata arrepia; depois, não liga (o HUD decide)
        self.gata_arrepia = True

    def _ler_folha(self, json_path: Path) -> Folha:
        return _folha(json_path, self.PRE, self.POSES, self.EXTRAS, self.marcha)

    # -- estado de fora
    def _ativo(self) -> bool:
        return getattr(self.ator, "emulacao", None) is not None

    def _noite(self) -> bool:
        return bool(getattr(getattr(self.ator, "diretor", None), "noite", False))

    @property
    def camada(self) -> str:
        _, piso_dela = self.ator.posicao
        pisos = self.geo.pisos
        return "cima" if pisos[self.piso] > pisos[piso_dela] + 0.5 else "frente"

    @property
    def andando(self) -> bool:
        return bool(self._rota)

    # -- poses
    def _para(self, pose: str, ms: float) -> None:
        """Vai para ``pose`` (loop), pelo dissolve curto se vier de outra."""
        pre = self.PRE
        if pose == self.pose and self.player.loop_atual == f"{pre}:{pose}":
            return
        self._tiro = None
        if pose != self.pose:
            self._frear()
        ponte_tag = f"{pre}:{self.pose}>{pose}"
        if self.player.tem(ponte_tag):
            self.player.tocar(ponte_tag, ms, loop=False, destino=f"{pre}:{pose}")
        else:
            self.player.tocar(f"{pre}:{pose}", ms, loop=True)
        self.pose = pose

    def _atirar(self, tag: str, pose: str, ms: float) -> None:
        """Vai para ``pose`` e, **acabado o dissolve** (onda 0: antes ele era apagado), toca o tiro ``tag``."""
        direto = f"{self.PRE}:{self.pose}>{tag.split(':')[1]}"
        if self.player.tem(direto) and not self.player.ocupado():
            self.pose, self._tiro = pose, None
            self._frear()
            self.player.tocar(direto, ms, loop=False, destino=f"{self.PRE}:{pose}")
            return
        self._para(pose, ms)
        self._tiro = (tag, f"{self.PRE}:{pose}")
        self._soltar_tiro(ms)

    def _soltar_tiro(self, ms: float) -> None:
        if self._tiro is None or self.player.ocupado():
            return
        (tag, volta), self._tiro = self._tiro, None
        if not self._no_caminho(self._lic_ponto):  # ela vem para cá: dar licença vem antes do enfeite
            self.player.tocar(tag, ms, loop=False, destino=volta)

    def _tiro_acabando(self, lic: str | None) -> bool:
        """(licença) Ela vem para cá e o tiro já está no último quadro, quase a pose parada: pode sair."""
        p = self.player
        return (p.tag.split(":")[-1].split(">")[-1] in self.EXTRAS and self._no_caminho(lic)
                and p.pos_na_tag == self.folha.tags[p.tag].ate - self.folha.tags[p.tag].de)

    def _one_shot(self, tag: str, ms: float) -> None:
        self._atirar(tag, "em-pe", ms)
        if tag == "pk:faisca":
            self.eventos.append("faisca")

    def _rota_ate(self, alvo: tuple[float, str]) -> list[tuple[float, str]]:
        return self.geo.rota_pet(self.NOME, self.piso, alvo)

    def _entrada(self, alvo: tuple[float, str]) -> tuple[str, list[tuple[float, str]]]:
        """(piso por onde ele entra, rota a partir da borda). Bastidor: no piso do lugar dele. Esquerda:
        sorteio entre o andar dela e os outros da borda; no outro andar ele espia antes de ir até ela."""
        b = self.borda
        outros = [p for p in b.pisos if p != alvo[1]]
        if b.tipo != "esquerda" or not outros or self.rng.random() < PIKACHU_MESMO_ANDAR:
            return alvo[1], [alvo]
        piso = outros[0] if len(outros) == 1 else self.rng.choice(outros)
        return piso, [self._livre(self.geo.limites[piso][0] + ESPIA, piso)]

    def aqui(self) -> tuple[float, str] | None:
        return (self.x, self.piso) if self.visivel else None

    def parada(self) -> tuple[float, str] | None:
        if not self.visivel or self._saindo:
            return None
        return self._rota[-1] if self._rota else (self.x, self.piso)

    def _livre(self, x: float, piso: str, ponto: str | None = None) -> tuple[float, str]:
        """(vagas, Q3) onde ele para: ``x`` ou a borda livre mais perto, fora dos itens do piso e de quem está
        ou vai parar ali (ela, com a licença também no ``ponto`` para onde vai; a gata à vista)."""
        geo, outros = self.geo, self._faixas_dela(piso, ponto)
        g = getattr(self.gata, "parada", lambda: None)()
        if g is not None and g[1] == piso:
            outros.append(geo.faixa("gata", g[0]))
        outros.extend(self._outros(piso))
        return geo.vaga_livre(self.NOME, x, piso, tuple(outros)), piso

    def _outros(self, piso: str) -> list[tuple[float, float]]:
        """Faixas de outros pets parados no ``piso`` (os do Witcher se evitam); o Pikachu não tem."""
        return []

    def _andar(self, rota: list[tuple[float, str]], ms: float, forcado: bool = False) -> None:
        self._rota, self._forcado = list(rota), forcado
        self._passo_rota(ms)

    def _passo_rota(self, ms: float) -> None:
        while self._rota:
            x, piso = self._rota[0]
            if piso != self.piso:  # troca de piso atrás dos cards (ninguém vê)
                self.piso, self.x = piso, x
                self._frear()
                self._rota.pop(0)
                self._oculto = True
                continue
            if self.marcha is not None:
                if self._oculto:
                    self._oculto = False
                    self._entrar_marchando(x, ms, self.borda.tipo == "esquerda")
                else:  # no fim da rota de quem sai, ou antes de trocar de piso, ninguém vê: some andando
                    some = self._rota[1][1] != piso if len(self._rota) > 1 else self._saindo
                    self._marchar(x, some, self._forcado)
                return
            if abs(x - self.x) < 0.5:
                self._rota.pop(0)
                continue
            if not self._no_meio_do_passo:  # (o corvo no ar: decide ao pousar)
                self._para("andar" if x < self.x else "andar-d", ms)
            return
        # chegou
        if self._saindo:
            self._saindo = False
            self.visivel = False
            self._para("em-pe", ms)
            self.eventos.append("saiu")
            return
        chegada = f"{self.PRE}:{self.CHEGADA}" if self.CHEGADA and not self._chegou_cb else None
        if chegada is None:
            self._para("em-pe", ms)
        if not self._chegou_cb and self.piso != self.ator.posicao[1]:  # espiando no outro andar: só o pulo
            if chegada:
                self._atirar(chegada, "em-pe", ms)
        elif not self._chegou_cb:
            self._chegou_cb = True
            if chegada:
                self._atirar(chegada, "em-pe", ms)
            self.eventos.append("chegou")
            desconfiar = (getattr(self.gata, "desconfiar", None) if self.gata_arrepia and self.DESCONFIA
                          else None)
            if desconfiar is not None:
                try:
                    desconfiar()
                except Exception:  # noqa: BLE001 - reação da gata é enfeite
                    log.exception("gata: desconfiar falhou")
        self._prox = (self._t or 0.0) + self.rng.uniform(20, 50)

    def _mover(self, mono: float, dt: float) -> None:
        # (onda 0) na 2ª metade do dissolve da partida já vai acelerando; noutro tiro ou dissolve, espera
        p = self.player
        if self.marcha is not None:
            if self._rota:
                self._mover_marchando(mono)
            return
        if not self._rota or p.loop_atual not in self._loops_andar or (p.ocupado() and p.pos_na_tag == 0):
            return
        if self._passear(self._rota[0][0], mono, dt):
            if self.x == self._rota[0][0]:
                self._rota.pop(0)
            else:
                self._frear()  # (casado ao quadro) o alvo mudou no meio do passo: decide o rumo de novo
            self._passo_rota(mono * 1000.0)

    def _mover_marchando(self, mono: float) -> None:
        if self.pose in LEVANTA:  # sentado, deitado: levanta antes, pose por pose
            if not self.player.ocupado():
                self._levantar(mono, mono * 1000.0)
            return
        sumiu = self.marcha.sumiu
        if self._passo_da_marcha(mono):
            self.pose = "em-pe"
            x, _ = self._rota.pop(0)
            if sumiu:
                self.x = x
            self._passo_rota(mono * 1000.0)
        elif self.player.loop_atual in self._loops_andar:
            self.pose = self.player.loop_atual.split(":")[1]

    # -- cérebro
    def _pontos(self):
        """Onde ele fica (x, piso) quando ela está em cada ponto."""
        return self.geo.pikachu_pontos

    def _alvo(self) -> tuple[float, str]:
        pp, casa = self._pontos(), self.geo.casa
        return self._livre(*pp.get(self.ator.lugar or casa, pp[casa]))

    def _ceder(self, ponto: str) -> tuple[float, str] | None:
        """A vaga dele com ela no ``ponto``; ``None`` se não é melhor do que onde ele está (ou vai parar)."""
        pp = self._pontos()
        if ponto not in pp:
            return None
        alvo, atual = self._livre(*pp[ponto], ponto), self.parada()
        return None if atual[1] == alvo[1] and abs(atual[0] - alvo[0]) < 0.5 else alvo

    def _levantar(self, mono: float, ms: float) -> bool:
        """Levanta uma pose por vez; ``True`` de pé (pode andar)."""
        if mono < self._levanta_em:
            return False
        acima = LEVANTA.get(self.pose)
        if acima is None:
            return True
        self._para(acima, ms)
        self._levanta_em = mono + LEVANTA_S
        return False

    def _cerebro(self, mono: float) -> None:
        ms = mono * 1000.0
        ativo = self._ativo()
        if not self.visivel:
            if ativo:
                piso, rota = self._entrada(self._alvo())
                self.visivel, self._saindo, self._chegou_cb = True, False, False
                self.x, self.piso = self.borda.x, piso
                self.pose, self._oculto = "andar", True
                self._frear()
                self.player.tocar(f"{self.PRE}:andar", ms, loop=True)
                self._andar(rota, ms)
            return
        if not ativo and not self._saindo:
            self._saindo = True
            self._andar([(self.borda.x, self.piso)], ms)
            return
        lic = self._licenca(mono)
        if self._saindo or (self.player.ocupado() and not self._tiro_acabando(lic)):
            return
        if self._rota:
            if self._no_caminho(lic):  # ia parar onde ela vai ficar: muda o destino
                alvo = self._ceder(lic)
                if alvo is not None:
                    self._andar(self._rota_ate(alvo), ms, forcado=True)
            return
        # seguir a Condessa: ela parada num ponto novo há SEGUE_S (com vagas: SEGUE_LONGE_S)
        lugar = self.ator.lugar
        x_dela, piso_dela = self.ator.posicao
        chave = (lugar, round(x_dela), piso_dela)
        if chave != self._ponto_dela:
            self._ponto_dela, self._ponto_desde = chave, mono
        ha = mono - self._ponto_desde if lugar is not None else 0.0
        cede = lic or (lugar if ha >= SEGUE_S else None)  # ela vai para cima dele (licença) ou já está
        if self._no_caminho(cede):
            alvo = self._ceder(cede)
            if alvo is not None:
                if self._levantar(mono, ms):
                    self._andar(self._rota_ate(alvo), ms, forcado=True)
                return
        alvo = self._alvo()
        segue = SEGUE_LONGE_S if self.NOME in self.geo.larguras else SEGUE_S
        if lic is None and lugar is not None and ha >= segue and (
                abs(alvo[0] - self.x) > self._perto or alvo[1] != self.piso):
            self._andar(self._rota_ate(alvo), ms)
            return
        if mono < self._prox:
            return
        self._ocioso(mono, ms)

    def _ocioso(self, mono: float, ms: float) -> None:
        """Parado no lugar dele, na hora de mudar: troca de pose ou um tiro (pulo, faísca)."""
        noite, r = self._noite(), self.rng.random()
        p = self.pose
        if p == "em-pe":
            if r < 0.15:
                self._one_shot("pk:pulo" if self.rng.random() < 0.5 else "pk:faisca", ms)
            elif r < 0.7:
                self._para("sentado", ms)
            self._prox = mono + self.rng.uniform(25, 70)
        elif p == "sentado":
            if r < (0.55 if noite else 0.3):
                self._para("deitado", ms)
            elif r < 0.6:
                self._para("em-pe", ms)
            self._prox = mono + self.rng.uniform(40, 120)
        elif p == "deitado":
            if r < (0.7 if noite else 0.3):
                self._para("dormindo", ms)
            elif r < 0.8:
                self._para("sentado", ms)
            self._prox = mono + self.rng.uniform(60, 180)
        elif p == "dormindo":
            if not noite or r < 0.15:
                self._para("deitado", ms)
            self._prox = mono + self.rng.uniform(120, 360) * (2 if noite else 1)
        else:
            self._para("em-pe", ms)
            self._prox = mono + 5

    def pousar(self, lugar: str | None, mono: float = 0.0) -> bool:
        """(cenário inteiro, I5, D2) Feito agora na geometria nova, a areia o remonta de pé na vaga dele, com
        ela no ``lugar`` (só se ele está no palco: o jogo dele aberto)."""
        pp, casa = self._pontos(), self.geo.casa
        if casa not in pp or not self._ativo():
            return False
        self.x, self.piso = self._livre(*pp.get(lugar or casa, pp[casa]), lugar)
        self.visivel, self._saindo, self._oculto, self._chegou_cb = True, False, False, True
        self._rota, self.pose = [], "em-pe"
        self.player.tocar(f"{self.PRE}:em-pe", mono * 1000.0, loop=True)
        self._prox = mono + 5
        return True

    # -- palco.Elemento
    def disp(self, s, o) -> QRect:
        k = self.ator.escala_inteira(s)
        q = self.folha.quadros[self.player.indice]
        px, py = cp.disp(self.x, self.geo.pisos[self.piso], s, o)
        ref = q.ref if isinstance(q, QuadroM) else (0, 0)
        return QRect(px - ref[0] * k, py - ref[1] * k, q.w * k, q.h * k)

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        dt = 0.0 if self._t is None else max(0.0, min(0.5, mono - self._t))
        self._t = mono
        self._cerebro(mono)
        self._mover(mono, dt)
        self.player.avancar(mono * 1000.0)
        self._soltar_tiro(mono * 1000.0)
        vida_ate = float("inf")
        if self.vida is not None and self.visivel:
            vida_ate = self.vida.tick(mono, self.player.indice, fase_do_andar(self.player))
        vivo = self.vida is None and self._parado_vivo()
        if vivo:
            self._fase = self.parado.fase(mono)
        else:
            self.parado.parar()
            self._fase = (False, False)
        s, o = self.ator.escala_atual
        r = cp.rect_base(self.disp(s, o), s, o) if self.visivel else None
        visto = (self.visivel, self.player.indice, round(self.x, 1), self.piso, self._fase,
                 self.vida and self.vida.e)
        mudou = visto != self._visto
        self._visto = visto
        rs = [x for x in (self._rect_antes, r) if x is not None]
        self._rects = rs if not (len(rs) == 2 and rs[0] == rs[1]) else [r]
        self._rect_antes = r
        prazo = mono + 1.0
        if self.visivel:
            prazo = min(prazo, self.player.proximo_ms() / 1000.0)
            if self._rota:
                prazo = min(prazo, mono + 1 / 30)  # andando: ~30 quadros por segundo de posição
            if vivo:
                prazo = min(prazo, self.parado.prazo(mono))
            prazo = min(prazo, vida_ate)
        return mudou, prazo

    def rects(self) -> list[QRectF]:
        return list(self._rects)

    def _parado_vivo(self) -> bool:
        """Numa pose parada de 1 quadro só (a folha com a animação própria fica como é)."""
        p = self.player
        t = self.folha.tags.get(p.tag)
        return (self.visivel and not self._rota and t is not None and t.de == t.ate
                and p.tag in {f"{self.PRE}:{x}" for x in self.POSES})

    def _olhos(self, a) -> list[tuple[int, int, int, int]]:
        """Os olhos abertos do quadro (y0, x0, y1, x1), para piscar: pedaços escuros com brilho dentro."""
        from .visual_recolor import _rotulos
        m = (a[..., :3].max(-1) < 110) & (a[..., 3] > 0)
        if not m.any():
            return []
        lab, out = _rotulos(m), []
        for k in np.unique(lab[m]):
            ys, xs = np.nonzero((lab == k) & m)
            y0, x0, y1, x1 = int(ys.min()), int(xs.min()), int(ys.max()), int(xs.max())
            if (14 <= len(ys) <= 45 and 3 <= y1 - y0 <= 8 and 3 <= x1 - x0 <= 8
                    and x1 < a.shape[1] // 2 and a[y0 + 1:y1, x0 + 1:x1, :3].max() > 200):
                # (andando, a beira do olho é mais clara: vermelho 143, e o da bochecha é 147)
                if self.vida is not None:
                    r = a[..., 2] < 145
                    x0 -= int(x0 > 0 and r[y0:y1 + 1, x0 - 1].sum() > 1)
                    x1 += int(r[y0:y1 + 1, x1 + 1].sum() > 1)
                    y1 += int(r[y1 + 1, x0:x1 + 1].sum() > 1)
                out.append((y0, x0, y1, x1))
        return out

    def _olhar(self, a: np.ndarray, fechados: bool) -> np.ndarray:
        """(``vida``) O quadro com os olhos no ponto (gancho: o lobo acende os dele)."""
        return fechar_olhos(a, self._olhos(a)) if fechados else a

    def _chave_viva(self):
        """(``vida``) O que, além do estado dela, muda o ``_olhar``."""
        return None

    def _imagem(self):
        """O quadro atual, com o movimento da folha (``vida``) ou a respiração e a piscada da pose parada
        (gancho: o lobo acende os olhos)."""
        i = self.player.indice
        img = self.quadros.imagem(i)
        if self.vida is not None:
            return self.vida.imagem(i, img, self.folha.quadros[i].espelho, self._olhar, self._chave_viva())
        if self._fase == (False, False):
            return img
        chave = (i, self._fase)
        r = self._vivos.get(chave)
        if r is None:
            a = _qimage_np(img)
            if self._fase[1]:
                a = fechar_olhos(a, self._olhos(a))
            r = _np_qimage(respirar(a) if self._fase[0] else a)
            if len(self._vivos) >= VIVOS_MAX:
                self._vivos.clear()
            self._vivos[chave] = r
        return r

    def paint(self, p: QPainter, mono: float, sky) -> None:
        if not self.visivel:
            return
        s, o = cp._sem_transformar(p)
        dst = self.disp(s, o)
        cp._desenhar(p, self._imagem(), dst)
        # no santuário, o guarda-corpo de cima (como a gata); atrás dela no mesmo piso, o pedaço dela fica
        if self.piso in self.geo.frentes:
            _, piso_dela = self.ator.posicao
            menos = (self.ator.rect_dispositivo(s, o) if piso_dela == self.piso and self.camada == "frente"
                     else None)
            cp.pintar_frente(p, self.geo, self.piso, dst, s, o, menos)
        p.restore()


def criar(ator, gata=None, geo: Geometria | None = None) -> Pikachu | None:
    """O Pikachu, se a folha dele estiver no PC (fora do repositório)."""
    if not PIKACHU_JSON.exists():
        return None
    try:
        return Pikachu(ator, gata, geo=geo or cp.GEO)
    except (OSError, KeyError, ValueError) as e:
        log.warning("pikachu desligado: %s", e)
        return None


__all__ = ["PIKACHU_JSON", "PIKACHU_PONTOS", "Pikachu", "criar"]
