"""W4 do SDD condessa-acessorios: os pets do The Witcher 3 no palco, o **corvo** e o **lobo branco**.

Os dois são pets de chão no molde do Pikachu (``pikachu.Pikachu`` é a base): com o acessório ``witcher`` à
vista na Condessa (``ator.acessorio``), eles **chegam andando** pela borda dos pets (R10: por enquanto
todos chegam andando, como o Pikachu), ficam no lugar deles (``Geometria.pontos_do_pet``) e, quando o
medalhão sai, **vão embora andando** pela mesma borda.

No santuário os dois também **dão licença** e só a seguem depois de ``pikachu.SEGUE_LONGE_S``, como o Pikachu
(``condessa_pontos.Licenca``; condessa-rotinas, M2).

- **corvo**: chega logo; parado, pisca de vez em quando. A gata não liga para ele. Com a folha que voa, chega,
  muda de lugar e vai embora **voando** e, no santuário, fica nos **poleiros**, nunca no chão (``Corvo``).
- **lobo**: chega ``ATRASO_LOBO`` (3–6 s, D9: logo atrás do corvo) depois dele; a gata desconfia dele na chegada (D6); só no
  andar de baixo (D7: com ela lá em cima, ele espera deitado no pé da escada); quando ele aparece, o medalhão
  vibra (``ator.vibrar``); sentado, deitado e dormindo
  (mais à noite) e, de vez em quando, um uivo (mais à noite). ``MAGI_LOBO_ATRASO_S`` muda o atraso (prévias).
  **Olhos noturnos** (R11, design §6): com o peso da noite do céu ≥ ``NOITE_OLHOS`` os olhos amarelos da folha
  acendem quase brancos com um halo âmbar de 2 px, entrando e saindo em ``OLHOS_FADE_S`` (de olhos fechados, nada).

Arte de jogo: as folhas ficam **fora do repo**, em ``$MAGI_ACESSORIOS_DIR/pets/{lobo,corvo}/``
(``condessa-pet/pixel-art/witcher_folha.py``); sem elas, nada aparece. A do lobo com o
partir, o parar e o giro anda pela ``pet_vivo.Marcha``; sem eles, pelo passeio de antes (e o corvo sem as tags
do voo, pelos pulinhos).
"""

from __future__ import annotations

import json
import logging
import math
import os
import random
from collections import OrderedDict
from collections.abc import Callable
from pathlib import Path

import numpy as np

from . import condessa_pontos as cp
from . import corvo_poleiros as po
from .corvo_voo import VEL_VOO, Voo
from .folhas import Montador, _np_qimage, _qimage_np
from .geometria import Geometria
from .pet_vivo import Passadas, espelhar_no_corpo, respirar
from .pikachu import Pikachu
from .sprites import Folha

log = logging.getLogger(__name__)

PETS_DIR = Path(os.environ.get("MAGI_ACESSORIOS_DIR") or Path.home() / ".local/share/magi/acessorios") / "pets"
ACESSORIO = "witcher"
ATRASO_LOBO = (3.0, 6.0)       # s depois do corvo (D9, Pedro 01/12: logo depois, não minutos)
NOITE_OLHOS = 0.5              # peso da noite (vivo_tecnica.pesos) a partir do qual os olhos acendem
OLHOS_FADE_S = 1.0
OLHOS_NIVEIS = 8               # degraus do fade (cache por quadro × degrau)
OLHO_ACESO = (255, 244, 186)   # o olho aceso (quase branco-quente: Pedro 01/12, "brilho mais forte")
OLHO_HALO = (255, 168, 40)     # o halo âmbar: 1 px forte + 1 px fraco em volta
HALO = ((1, 0.75, 210), (2, 0.35, 90))   # (raio, quanto puxa o pelo para o âmbar, alfa sobre o fundo)
VOA = ("decolar", "bater", "planar", "planar-pisca", "pousar")   # (corvo) as tags da folha que voa
ENTRA_ALTO = 70.0              # (corvo) a altura, sobre o piso, com que aparece e some na borda (base 1920)
FORA_VOO = 40.0                # quanto atrás do x da borda: de asas abertas ele é mais largo que o lobo
PERTO_VOO = 24.0               # até essa distância ele não decola (não há desenho de passinho)
DESVIA = 80.0                  # no ar, um alvo a menos disto à frente espera ele pousar
VIDA = ("olhar", "arrumar")      # (corvo) tags opcionais da folha que voa: o que ele faz parado
VIDA_S = (9.0, 24.0)             # (corvo no poleiro) de quanto em quanto tempo
TROCA_S = (45.0, 120.0)          # (corvo no poleiro) quanto descansa antes de trocar
FOGE_S = 4.0                     # (corvo no poleiro) ela parada ali há esse tempo, sem pedir licença
LONGE_VOO = 90.0                 # (corvo no poleiro) não troca por um mais perto do que isto
INGREME = 0.5                  # menos x do que isto por y: em vez de subir reto, passa por trás da borda
OLHO_MAX_PX = 8                # amarelo em pedaço maior que isto não é olho


def olhos(a: np.ndarray) -> np.ndarray:
    """Máscara dos olhos do lobo num quadro RGBA: os pedacinhos amarelos (os olhos de bruxo da folha)."""
    r, g, b = (a[..., i].astype(int) for i in range(3))
    m = (r > 170) & (g > 140) & (b < 130) & (r - b > 80) & (a[..., 3] > 0)
    if not m.any():
        return m
    from .visual_recolor import _rotulos
    lab = _rotulos(m)
    tam = np.bincount(lab[m])
    return m & (tam[np.maximum(lab, 0)] <= OLHO_MAX_PX)


def acender(a: np.ndarray, f: float) -> np.ndarray:
    """O quadro com os olhos acesos na fração ``f`` (0…1): o olho vai para ``OLHO_ACESO`` e ganha o halo (``HALO``)."""
    m = olhos(a)
    if f <= 0 or not m.any():
        return a
    from .visual_recolor import _dilatar
    out = a.astype(float)
    out[m, :3] += (np.array(OLHO_ACESO) - out[m, :3]) * f
    dentro = m
    for raio, puxa, alfa in HALO:
        anel = _dilatar(m, raio) & ~dentro
        dentro = dentro | anel
        cheio = anel & (a[..., 3] > 0)
        out[cheio, :3] += (np.array(OLHO_HALO) - out[cheio, :3]) * puxa * f
        vazio = anel & (a[..., 3] == 0)
        out[vazio, :3] = OLHO_HALO
        out[vazio, 3] = alfa * f
    return np.clip(out.round(), 0, 255).astype(np.uint8)


def _peso_noite(sky) -> float:
    try:
        from .vivo_tecnica import pesos
        return float(pesos(sky).get("noite", 0.0))
    except Exception:   # céu num formato inesperado: sem brilho, nada quebra
        return 0.0


def _atraso_lobo(rng: random.Random) -> float:
    v = os.environ.get("MAGI_LOBO_ATRASO_S")
    if v:
        try:
            return max(0.0, float(v))
        except ValueError:
            log.warning("MAGI_LOBO_ATRASO_S inválido: %r", v)
    return rng.uniform(*ATRASO_LOBO)


class _PetDoJogo(Pikachu):
    """Base dos pets do Witcher: aparecem com o acessório à vista e se evitam no chão."""

    def __init__(self, *a, **kw) -> None:
        super().__init__(*a, **kw)
        self.vizinho: _PetDoJogo | None = None   # o outro pet do Witcher (para não parar em cima dele)

    def _witcher(self) -> bool:
        return getattr(self.ator, "acessorio", None) == ACESSORIO

    def _ativo(self) -> bool:
        return self._witcher()

    def _pontos(self):
        return self.geo.pontos_do_pet(self.NOME)

    def _outros(self, piso: str) -> list[tuple[float, float]]:
        v = self.vizinho
        if v is None or not v.visivel or v.andando or v.aqui() is None or v.piso != piso:
            return []
        return [self.geo.faixa(v.NOME, v.x)]

    def tick(self, mono, sky):
        self.eventos.clear()   # só o Pikachu tem quem leia os eventos (o rosto dela)
        return super().tick(mono, sky)


def _folha_do_voo(json_path: Path, eixo: float) -> Folha:
    """As tags da folha que voa: ``cv:<tag>`` e, para a direita, ``cv:<tag>-d`` (espelho no meio do corpo).
    O ``cv:virar-d`` é o giro da folha, e o ``cv:virar`` o mesmo de trás para a frente."""
    m = Montador()
    m.add_folha(json_path, "")
    m.add_tag("cv:em-pe", m.tag("cv-em-pe"))
    m.add_tag("cv:piscar", m.tag("cv-piscar"))
    m.add_tag("cv:virar-d", m.tag("cv-virar"))
    m.add_tag("cv:virar", m.tag("cv-virar")[::-1])
    for t in VIDA:
        if f"cv-{t}" in m.tags:
            m.add_tag(f"cv:{t}", m.tag(f"cv-{t}"))
    for t in VOA:
        qs = m.tag(f"cv-{t}")
        m.add_tag(f"cv:{t}", qs)
        m.add_tag(f"cv:{t}-d", [espelhar_no_corpo(q, round(-2 * eixo)) for q in qs])
    return m.folha()


class Corvo(_PetDoJogo):
    """Com a folha que voa (as tags de ``VOA`` e o ``cv-virar``) ele vai de um lugar ao outro **pelo ar**
    (``corvo_voo.Voo``), e chega e sai voando pela borda, no alto; sem elas, dá os pulinhos de antes
    (``cv-andar``). Para a direita ele vira antes de decolar e desvira depois de pousar (parado, olha para a
    esquerda). Um alvo novo no meio do voo muda o pouso no fim do trecho; se ficou para trás, ele pousa, vira
    e vai. No ar ele passa na frente de todos e não ocupa lugar no chão.

    **Poleiros** (``corvo_poleiros``, só no santuário e com a folha que voa): ele nunca pousa no chão. Entra
    direto num poleiro livre, troca de vez em quando (``TROCA_S``), e sai de um que ela vai ocupar: na hora,
    se é licença ou se ela está na varanda; depois de ``FOGE_S``, se ela só parou ali. Nas rotas, o nome do
    poleiro entra no lugar do piso; o ``piso`` dele fica ``"baixo"``: com ela embaixo, ele pousa e voa atrás
    dela; com ela em cima, na frente (``_passa_por_ela``). Não ocupa vaga nem segura a licença."""

    NOME = "corvo"
    PRE = "cv"
    POSES = ("em-pe",)
    EXTRAS = ("piscar",)
    CHEGADA = "piscar"
    DESCONFIA = False
    VEL = 70.0
    PISCA = False           # o piscar dele é da folha (``cv-piscar``)
    NO_AR = (0, 1, 1, 1)    # (onda 0) o x só anda nos quadros no ar do pulinho; folha nova: ``avanco`` no json

    def __init__(self, *a, **kw) -> None:
        self._tempos: dict[str, float] | None = None   # a duração de cada trecho (s): a folha voa
        super().__init__(*a, **kw)
        #: no ar (ou virando para decolar): o voo e a linha do tempo [(tag, começo, fim)], contada de ``_t0``
        self._voo: Voo | None = None
        self._linha: list[tuple[str, float, float]] = []
        self._t0 = self._antes = 0.0
        self._giro = 0.0                                # quanto a linha do tempo espera virando, antes do voo
        self._trecho = -1
        self._y: float | None = None                    # o y (base 1920) do chão embaixo dele, no ar
        self._destino = self.piso                       # o piso onde pousa
        self._novo: tuple[float, str] | None = None     # o alvo mudou no meio do voo
        self._embora = False                            # este voo já é o de ir embora
        pol = po.da_geometria(self.geo) if self._tempos is not None else ()
        self._poleiros: dict[str, po.Poleiro] = {p.nome: p for p in pol}
        self._ys = {**self.geo.pisos, **{p.nome: p.ponto[1] for p in pol}}   # o y de onde ele pousa
        self._onde = self.piso                          # o poleiro (ou o piso) em que está, ou de onde saiu
        self._ultimos: list[str] = []
        self._troca_em = 0.0
        #: (``enfeites_pets``) as caixas dos enfeites do jogo, em px QHD: ele não pousa em cima deles
        self.enfeites: tuple[tuple[float, float, float, float], ...] = ()
        if self._tempos is not None:
            self.CHEGADA, self.parado.pisca = None, True
            return
        qs = [self.folha.quadros[i] for i in self.folha.tags["cv:andar"].sequencia()]
        if self.passadas is not None:
            self.passadas.suave = True
        elif len(qs) == len(self.NO_AR):
            self.passadas = Passadas(self.NO_AR, self.VEL * sum(q.dur for q in qs) / 1000.0, suave=True)

    def _ler_folha(self, json_path: Path) -> Folha:
        meta = json.loads(json_path.read_text(encoding="utf-8")).get("meta", {})
        if not {f"cv-{t}" for t in (*VOA, "virar")} <= {t["name"] for t in meta.get("frameTags", [])}:
            return super()._ler_folha(json_path)
        folha = _folha_do_voo(json_path, float(meta.get("magi", {}).get("eixo", 0)))
        durs = {t: [folha.quadros[i].dur / 1000.0 for i in folha.tags[f"cv:{t}"].sequencia()]
                for t in (*VOA, "virar")}
        self._tempos = {t: sum(d) for t, d in durs.items()} | {"tocar": durs["pousar"][0]}
        return folha

    def _ocioso(self, mono: float, ms: float) -> None:
        if self._tempos is None and self.rng.random() < 0.6:   # (a folha que voa pisca pela ``Parado``)
            self._one_shot("cv:piscar", ms)
        self._prox = mono + self.rng.uniform(6, 20)

    # -- os poleiros
    def _cerebro(self, mono: float) -> None:
        if not self._poleiros:
            super()._cerebro(mono)
            return
        ms, lugar = mono * 1000.0, self.ator.lugar
        x_dela, piso_dela = self.ator.posicao
        chave = (lugar, round(x_dela), piso_dela)
        if chave != self._ponto_dela:
            self._ponto_dela, self._ponto_desde = chave, mono
        parou = lugar is not None and mono - self._ponto_desde >= FOGE_S
        if not self.visivel:
            if self._ativo():
                self.visivel, self._saindo, self._oculto = True, False, True
                self.x, self.piso = self.borda.x, self.geo.piso_casa
                self._andar([self._escolher(None)], ms)
            return
        if not self._ativo() and not self._saindo:
            self._saindo = True
            self._andar([self._ate_a_borda()], ms)
            return
        lic = self._licenca(mono)
        if self._saindo or self.player.ocupado():
            return
        if self._rota:
            alvo = self._novo or self._rota[-1]
            if self._tem_de_sair(alvo[1], lic, parou):      # ia pousar onde ela está ou vai ficar
                self._andar([self._escolher(lic, alvo[1])], ms)
            return
        p = self._poleiros[self._onde]
        if self._tem_de_sair(p.nome, lic, parou):
            self._andar([self._escolher(lic)], ms)
        elif lugar is not None and lic is None and (
                mono >= self._troca_em or parou and po.tapado(p, self._balao())):
            alvo = self._escolher(lic)
            if not (self._passa_por_ela(alvo[1]) or po.tapado(self._poleiros[alvo[1]], self._balao())):
                self._andar([alvo], ms)
            self._troca_em = max(self._troca_em, mono + 5.0)
        elif mono >= self._prox:
            tags = [f"cv:{t}" for t in VIDA if f"cv:{t}" in self.folha.tags]
            if tags:
                self._one_shot(self.rng.choice(tags), ms)
            self._prox = mono + self.rng.uniform(*VIDA_S)

    def _tem_de_sair(self, nome: str, lic: str | None, parou: bool) -> bool:
        """Ela vem para o poleiro, ou já está nele (embaixo, só depois de parar: passar na frente pode)."""
        p = self._poleiros[nome]
        if po.coberto(p, self.enfeites) and any(
                self._livre_dela(q, lic) and not po.coberto(q, self.enfeites) for q in self._poleiros.values()):
            return True      # chegou um enfeite no poleiro dele
        return po.no_ponto(p, self.geo, lic) or (
            (parou or p.grupo == "corrimao") and po.cruza(p, self.geo, *self.ator.posicao, self.ator.lugar))

    def _livre_dela(self, p: po.Poleiro, lic: str | None) -> bool:
        agora = po.cruza(p, self.geo, *self.ator.posicao, self.ator.lugar)
        return not (agora or po.no_ponto(p, self.geo, lic))

    def _balao(self) -> tuple[float, float, float, float] | None:
        cabeca = getattr(self.ator, "cabeca_rect", lambda: None)()
        return None if cabeca is None else po.balao(self.geo, cabeca)

    def _escolher(self, lic: str | None, sem: str | None = None) -> tuple[float, str]:
        """Um poleiro livre, por sorteio: sem passar pelo rosto dela nem subir reto, longe do de agora, sem
        o balão na frente e fora dos dois últimos, enquanto houver. Sorteia antes o grupo, senão o terminal
        seria raro."""
        balao, aqui = self._balao(), self._onde if self._y is not None else None
        livres = [p for p in self._poleiros.values()
                  if p.nome not in (aqui, sem) and self._livre_dela(p, lic)]
        for passa in (lambda p: not po.coberto(p, self.enfeites),
                      lambda p: not self._passa_por_ela(p.nome),
                      lambda p: self._y is None or not self._reto_demais(*self._alvo_em(p)),
                      lambda p: self._y is None or abs(p.ponto[0] - self.x) >= LONGE_VOO,
                      lambda p: not po.tapado(p, balao),
                      lambda p: p.nome not in self._ultimos):
            livres = [p for p in livres if passa(p)] or livres
        grupo = self.rng.choice(sorted({p.grupo for p in livres}))
        return self._alvo_em(self.rng.choice([p for p in livres if p.grupo == grupo]))

    def _passa_por_ela(self, nome: str) -> bool:
        """Com ela em cima (ele voa na frente), o voo de ou para o corrimão passaria pelo rosto dela."""
        x, piso = self.ator.posicao
        grupos = {self._poleiros[n].grupo for n in (nome, self._onde) if n in self._poleiros}
        lo, hi = sorted((self.x, self._poleiros[nome].ponto[0]))
        a, b = self.geo.faixa("ela", x, self.ator.lugar)
        return piso == "cima" and "corrimao" in grupos and lo < b and hi > a

    def _alvo_em(self, p: po.Poleiro) -> tuple[float, str]:
        return p.ponto[0], p.nome

    def _andar_da_borda(self, nome: str) -> str:
        """Por qual andar da borda ele passa, de um poleiro ou para ele: o do chão mais perto embaixo."""
        pisos = self.geo.pisos
        return nome if nome in pisos else min((n for n in pisos if pisos[n] >= self._ys[nome]), key=pisos.get)

    def _ate_a_borda(self) -> tuple[float, str]:
        return self.borda.x, self._andar_da_borda(self._onde) if self._poleiros else self.piso

    def _imagem(self):
        if self._tempos is None or not self._fase[1]:
            return super()._imagem()
        img = self.quadros.imagem(self.folha.tags["cv:piscar"].de)   # o em pé de olho fechado
        return _np_qimage(respirar(_qimage_np(img))) if self._fase[0] else img

    # -- o voo
    @property
    def no_ar(self) -> bool:
        return self._voo is not None and not self._voo.no_chao(self._t0_voo())

    def _t0_voo(self) -> float:
        """Há quanto tempo o voo começou (negativo: ainda virando)."""
        return (self._t or 0.0) - self._t0 - self._giro

    @property
    def camada(self) -> str:
        return "cima" if self.no_ar and not self._poleiros else super().camada

    @property
    def _perto(self) -> float:
        return super()._perto if self._tempos is None else PERTO_VOO

    def aqui(self) -> tuple[float, str] | None:
        return None if self.no_ar or self._poleiros else super().aqui()

    def parada(self) -> tuple[float, str] | None:
        return None if self._poleiros else super().parada()

    def _entrada(self, alvo):
        return super()._entrada(alvo) if self._tempos is None else (alvo[1], [alvo])

    def _na_borda(self, piso: str) -> tuple[float, float]:
        """Onde ele aparece e some: escondido, atrás da borda, no alto."""
        fora = -FORA_VOO if self.borda.tipo == "esquerda" else FORA_VOO
        return self.borda.x + fora, self.geo.pisos[self._andar_da_borda(piso)] - ENTRA_ALTO

    def _andar(self, rota, ms: float, forcado: bool = False) -> None:
        if self._tempos is None:
            super()._andar(rota, ms, forcado)
        elif self._voo is not None:
            mesmo = rota[-1] == self._rota[-1] and self._saindo == self._embora
            self._novo = None if mesmo else rota[-1]
        else:
            self._partir(rota[-1], ms / 1000.0)

    def _reto_demais(self, x: float, piso: str) -> bool:
        y = self._ys[self.piso] if self._y is None else self._y
        return abs(x - self.x) < INGREME * abs(self._ys[piso] - y)

    def _partir(self, alvo: tuple[float, str], agora: float, v0: tuple[float, float] | None = None) -> None:
        """Planeja o voo até ``alvo``, a partir de ``agora`` (ou até a borda, se está indo embora ou vai
        trocar de andar por trás dela)."""
        pisos = self._ys
        x, piso = alvo
        aqui = self._onde if self._poleiros else self.piso
        rota, self._embora = [alvo], self._saindo
        do_chao = v0 is None and not self._oculto
        if do_chao and not self._saindo and piso != aqui and self._reto_demais(x, piso):
            piso = aqui
            rota = [(self.borda.x, piso), alvo]
        some = self._saindo or len(rota) > 1
        de = (self.x, pisos[self.piso] if self._y is None else self._y)
        para = self._na_borda(piso) if some else (x, pisos[piso])
        if self._oculto:   # entrando: já vem voando de trás da borda
            de = self._na_borda(piso)
            v0 = (math.copysign(VEL_VOO, para[0] - de[0]), 0.0)
            self._oculto = False
        self._voo = Voo(de, para, self._tempos, v0, some)
        self._rota, self._novo, self._tiro = rota, None, None
        if not self._poleiros:
            self._destino = piso
        d = "-d" if self._voo.lado > 0 else ""
        self._giro = self._tempos["virar"] if d and v0 is None else 0.0
        self._linha = [("virar-d", 0.0, self._giro)] if self._giro else []
        pisca = True
        for nome, a, b in self._voo.trechos:
            if nome == "planar" and pisca:
                nome, pisca = "planar-pisca", False
            self._linha.append((nome + d, a + self._giro, b + self._giro))
        if d and not some:
            fim = self._linha[-1][2]
            self._linha.append(("virar", fim, fim + self._tempos["virar"]))
        self._t0, self._trecho, self.pose = agora, -1, "voando"

    def _mover(self, mono: float, dt: float) -> None:
        if self._tempos is None:
            super()._mover(mono, dt)
            return
        pulou = mono - self._antes - dt      # a tela esteve escondida: o voo continua de onde estava
        self._antes = mono
        if pulou > 1e-6 and self._trecho >= 0:
            self._t0 += pulou
            self._trecho = -1
        while self._voo is not None:
            i = self._agora(mono)
            if self._novo is not None and 0 <= self._trecho < i and self._desviar(self._linha[i - 1][2]):
                continue
            if i == len(self._linha):
                self._pousou(self._t0 + self._linha[-1][2])
                continue
            self.x, self._y = self._voo.em(mono - self._t0 - self._giro)
            if i != self._trecho:
                self._trecho = i
                tag, ini, _ = self._linha[i]
                self.player.tocar(f"cv:{tag}", (self._t0 + ini) * 1000.0, loop=True)
            return

    def _agora(self, mono: float) -> int:
        """Qual pedaço da linha do tempo toca agora; o tamanho dela, se acabou."""
        return sum(1 for _, _, fim in self._linha if mono - self._t0 >= fim - 1e-9)

    def _desviar(self, t: float) -> bool:
        """No fim de um trecho no ar, com um alvo novo: refaz o voo daqui, se der para ir sem virar."""
        voo, (x, piso) = self._voo, self._novo
        tv = t - self._giro
        if tv <= voo.sai_do_chao or voo.trecho(tv) >= len(voo.trechos) - 1:
            return False
        onde = voo.em(tv)
        alvo_x = self._na_borda(piso)[0] if self._saindo else x
        if (alvo_x - onde[0]) * voo.lado < DESVIA:
            return False
        self.x, self._y = onde
        if not self._saindo and self._reto_demais(x, piso):
            return False
        self._partir(self._novo, self._t0 + t, voo.vel(tv))
        return True

    def _pousou(self, quando: float) -> None:
        self.x, self.piso = self._rota[0][0], self._destino
        sumiu, alvo = self._voo.some, self._novo or self._rota[-1]
        if self._poleiros:
            self._onde = self._rota[0][1]
            self._ultimos = [*self._ultimos, self._onde][-2:]
            self._troca_em = quando + self.rng.uniform(*TROCA_S)
        self._voo, self._rota, self._novo, self.pose = None, [], None, "em-pe"
        self._y = self._ys[self._onde] if self._poleiros and not sumiu else None
        if sumiu and not self._saindo:       # atrás da borda: volta voando no andar do alvo
            self.piso, self._oculto = self.piso if self._poleiros else alvo[1], True
            self._partir(alvo, quando)
            return
        self.player.tocar("cv:em-pe", quando * 1000.0, loop=True)
        if self._saindo and not sumiu:       # o medalhão saiu no meio de um voo para o outro lado
            self._partir(self._ate_a_borda(), quando)
            return
        self._passo_rota(quando * 1000.0)
        if self._poleiros:
            self._prox = quando + self.rng.uniform(*VIDA_S) / 3

    def pousar(self, lugar, mono: float = 0.0) -> bool:
        """(I5) O corvo não pousa em areia: o de antes só some e este entra voando, como sempre."""
        return not self._poleiros and super().pousar(lugar, mono)

    def disp(self, s, o):
        r = super().disp(s, o)
        if self._y is None:
            return r
        return r.translated(0, cp.disp(0, self._y, s, o)[1] - cp.disp(0, self.geo.pisos[self.piso], s, o)[1])

    def tick(self, mono, sky):
        mudou, prazo = super().tick(mono, sky)
        if self._voo is None:
            return mudou, prazo
        self.piso = self._destino
        return True, min(prazo, mono + 1 / 30)


class Lobo(_PetDoJogo):
    NOME = "lobo"
    PRE = "lb"
    POSES = ("em-pe", "sentado", "deitado", "dormindo")
    EXTRAS = ("uivar",)
    CHEGADA = None          # chega, para em pé e senta (o uivo fica para depois)
    DESCONFIA = True        # D6: a gata desconfia dele
    VEL = 95.0

    def __init__(self, *a, **kw) -> None:
        super().__init__(*a, **kw)
        self._desde: float | None = None     # quando o medalhão apareceu
        self._atraso = _atraso_lobo(self.rng)
        self.ao_uivar: Callable[[float], None] | None = None  # (mono) começou a uivar (``sons_bichos``)
        self._uivo_ate = 0.0                  # com som, a boca fica para cima até o uivo acabar
        self.brilho = 0.0                     # os olhos acesos (0…1, com fade)
        self._acesos: OrderedDict = OrderedDict()

    def tick(self, mono, sky):
        antes, uivava = self._t, self.player.tag == "lb:uivar"
        self._segurar_uivo()
        mudou, prazo = super().tick(mono, sky)
        if not uivava and self.player.tag == "lb:uivar" and self.ao_uivar is not None:
            self.ao_uivar(mono)
        dt = 0.0 if antes is None else max(0.0, min(0.5, mono - antes))
        alvo = 1.0 if _peso_noite(sky) >= NOITE_OLHOS else 0.0
        nivel = round(self.brilho * OLHOS_NIVEIS)
        passo = dt / OLHOS_FADE_S
        self.brilho = min(alvo, self.brilho + passo) if alvo > self.brilho else max(alvo, self.brilho - passo)
        if self.visivel and self.brilho != alvo:
            prazo = min(prazo, mono + OLHOS_FADE_S / OLHOS_NIVEIS / 2)
        if self.visivel and round(self.brilho * OLHOS_NIVEIS) != nivel:
            mudou = True
        return mudou, prazo

    def uivo_com_som(self, ate: float) -> None:
        """O uivo soa até ``ate`` (mono): a pose do meio espera por ele. Sem som, o uivo é o de sempre."""
        self._uivo_ate = ate

    def _segurar_uivo(self) -> None:
        c, p = self.player._clipe, self.player
        if c is None or c.tag != "lb:uivar":
            return
        durs = [p.folha.quadros[i].dur for i in c.seq]
        if c.pos == durs.index(max(durs)):  # o quadro da boca para cima
            c.inicio = max(c.inicio, self._uivo_ate * 1000 - durs[c.pos])

    def _chave_viva(self):
        return round(self.brilho * OLHOS_NIVEIS)

    def _olhar(self, a, fechados):
        n = self._chave_viva()
        if fechados or n == 0:
            return super()._olhar(a, fechados)
        out = acender(a[..., [2, 1, 0, 3]], n / OLHOS_NIVEIS)[..., [2, 1, 0, 3]]  # (o quadro vem em BGRA)
        fora = a[..., 3] == 0  # o halo no ar: aqui os px são premultiplicados
        out[fora, :3] = np.round(out[fora, :3] * (out[fora, 3:] / 255.0)).astype(np.uint8)
        return out

    def _imagem(self):
        img = super()._imagem()
        n = self._chave_viva()
        if n == 0 or (self.vida is not None and self.player.indice in self.vida.pecas):
            return img
        chave = (self.player.indice, n, self._fase)
        r = self._acesos.get(chave)
        if r is None:
            from .visual_recolor import _np, _qimage
            r = _qimage(acender(_np(img), n / OLHOS_NIVEIS), img.format())
            self._acesos[chave] = r
            if len(self._acesos) > 64:
                self._acesos.popitem(last=False)
        return r

    def _olhos(self, a):
        from .visual_recolor import _rotulos
        m = olhos(a[..., [2, 1, 0, 3]])  # (o quadro vem em BGRA)
        if not m.any():
            return []
        lab = _rotulos(m)
        caixas = []
        for k in np.unique(lab[m]):
            ys, xs = np.nonzero((lab == k) & m)
            y0, x0, y1, x1 = int(ys.min()) - 1, int(xs.min()) - 1, int(ys.max()) + 1, int(xs.max()) + 1
            # o contorno escuro do olho continua até 2 px para trás
            escuro = (a[y0:y1 + 1, x1 + 1:x1 + 3, :3].max(-1) < 110).any(0)
            caixas.append((y0, x0, y1, x1 + int(escuro.sum())))
        return caixas

    def _ativo(self) -> bool:
        if not self._witcher():
            self._desde = None
            return False
        agora = self._t or 0.0
        if self._desde is None:
            self._desde, self._atraso = agora, _atraso_lobo(self.rng)
        return agora - self._desde >= self._atraso or self.visivel

    def _cerebro(self, mono: float) -> None:
        antes = self.visivel
        super()._cerebro(mono)
        if self.visivel and not antes:   # o medalhão sente o lobo chegando
            vibrar = getattr(self.ator, "vibrar", None)
            if vibrar is not None:
                vibrar(mono)

    def _ocioso(self, mono: float, ms: float) -> None:
        noite, r = self._noite(), self.rng.random()
        p = self.pose
        if p == "em-pe":
            if r < (0.25 if noite else 0.08):
                self._atirar("lb:uivar", "sentado", ms)
            else:
                self._para("sentado", ms)
            self._prox = mono + self.rng.uniform(20, 50)
        elif p == "sentado":
            if r < (0.6 if noite else 0.4):
                self._para("deitado", ms)
            elif r < (0.7 if noite else 0.5):
                self.player.tocar("lb:uivar", ms, loop=False, destino="lb:sentado")
            elif r < 0.75:
                self._para("em-pe", ms)
            self._prox = mono + self.rng.uniform(40, 120)
        elif p == "deitado":
            if r < (0.7 if noite else 0.35):
                self._para("dormindo", ms)
            elif r < 0.8:
                self._para("sentado", ms)
            self._prox = mono + self.rng.uniform(60, 180)
        elif p == "dormindo":
            if not noite or r < 0.15:
                self._para("deitado", ms)
            self._prox = mono + self.rng.uniform(120, 360) * (2 if noite else 1)
        else:
            self._para("sentado", ms)
            self._prox = mono + 5


def criar(ator, gata=None, geo: Geometria | None = None) -> list[_PetDoJogo]:
    """[corvo, lobo] com as folhas no PC (fora do repositório); sem elas, nenhum. ``MAGI_NO_ACESSORIOS=1``
    desliga (R12)."""
    if os.environ.get("MAGI_NO_ACESSORIOS") == "1":
        return []
    geo = geo or cp.GEO
    out: list[_PetDoJogo] = []
    for cls in (Corvo, Lobo):
        js = PETS_DIR / cls.NOME / f"{cls.NOME}-sheet.json"
        if not js.exists() or cls.NOME not in geo.bordas:
            continue
        try:
            out.append(cls(ator, gata, json_path=js, geo=geo))
        except (OSError, KeyError, ValueError) as e:
            log.warning("%s desligado: %s", cls.NOME, e)
    if len(out) == 2:
        out[0].vizinho, out[1].vizinho = out[1], out[0]
    return out


__all__ = ["ACESSORIO", "ATRASO_LOBO", "NOITE_OLHOS", "Corvo", "Lobo", "PETS_DIR", "acender", "criar", "olhos"]
