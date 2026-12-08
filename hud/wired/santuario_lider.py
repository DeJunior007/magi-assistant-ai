"""O líder da equipe Pokémon (o 1º) de pé no santuário, na vaga ``lider`` do cenário inteiro (o Lumiose).

Aprovado pelo Pedro em 2026-12-02 e 2026-12-08 (``APROVACAO-2026-12-02.md``, "Enfeites por jogo e luz"): o
desenho animado de batalha (``pokemon_animado``: o pixel da 5ª geração, depois o 3D animado, senão o parado),
em escala inteira sem filtro (o vizinho mais próximo), de pé no chão da vaga e virado para a sala. Só com
um Pokémon aberto (a equipe do ``pokemon_vigia``) e um tema com ``[[vaga]] nome = "lider"``; a vaga pode
dizer ``escala`` (fixa) e ``virar`` (padrão sim).

O tamanho (Pedro, 2026-12-08: "grandes são grandes, pequenos pequenos") segue a altura de verdade da espécie
(``pokemon_animado.altura``) na régua da Condessa (``PX_POR_M``: ela tem ``CONDESSA_PX`` px para
``CONDESSA_M`` m), entre ``PISO_PX`` e ``TETO_PX``; a escala é a inteira (``ESCALAS``) que chega mais perto
disso (``escala_para``). Sem a altura, ``ESCALA``. Os pés ficam no chão da vaga e ele cresce para cima; largo
demais, encosta na esquerda da vaga (a coluna) e cresce para a direita. A bola, a queda, o pulinho e o clarão
crescem junto.

A sombra (luz na GPU): como a dela e a dos pets (``santuario_gpu_luz.atores``: ``disp``, ``player``,
``quadros``, ``folha``, ``piso``), só com ele inteiro à vista (``visivel``). Na CPU ninguém tem sombra.

Nada é seco (um só contador de passos de ``PASSO_S``):

- **entra**: a bola dele cai na frente da vaga e quica, balança, abre; um clarão branco sai dela, o Pokémon
  surge branco em pontilhado e ganha a cor, dá um pulinho e vem o tcham (as estrelinhas da magia);
- **fica**: o desenho em laço, no ritmo do próprio gif;
- **volta** (a equipe mudou de líder ou o jogo fechou): a bola aparece aberta, ele fica vermelho, encolhe para
  dentro dela num clarão vermelho, a bola fecha, balança e some; se há outro líder, o novo entra em seguida;
- **some** (o cenário saiu): o pontilhado, como os elementos do tema.

A luz: é um ``palco.Elemento`` do plano do ambiente, como as bandeiras: o desenho e a bola recebem a luz do
cenário (na CPU, ``_pintar_iluminado``; na GPU, a camada ``ela``) e à noite escurecem de leve como ela e os
pets; o clarão, a silhueta branca ou vermelha e as estrelas têm luz própria (``paint_brilho``).

Ela e os pets não param em cima dele: a vaga tem o ``ocupados.lider`` da geometria do tema. O log nunca diz
quem é.
"""

from __future__ import annotations

import logging
import math
import random
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from . import pokemon_animado as arte
from . import pokemon_dados as dados
from . import santuario_elementos as se
from . import santuario_pontos as sp

log = logging.getLogger(__name__)

NOME_VAGA = "lider"
ESCALA = 2  # sem a altura da espécie
ESCALAS = (1, 2, 3)
# a régua: a Condessa de pé tem ~254 px QHD do pé ao alto do cabelo; ela tem 1,60 m. Assim o Pikachu de 0,4 m
# dá ~64 px (o pet dela tem por aí) e um de 1,5 m fica quase da altura dela
CONDESSA_PX, CONDESSA_M = 254, 1.6
PX_POR_M = CONDESSA_PX / CONDESSA_M
PISO_PX, TETO_PX = 32, 330  # o menor que ainda se vê; o maior que cabe entre o chão (975) e a viga de cima
VIRAR = True
PASSO_S = 0.05
CEL = 2  # a grade da arte do cenário (px QHD)
OLHAR_S = 1.0  # sem desenho ainda: de quanto em quanto olha se chegou

# -- a entrada (em passos)
QUEDA = (-72, -58, -40, -18, 0, -12, -16, -12, 0, -4, 0)  # px acima do chão: a bola cai e quica
BALANCO = (2, 0, -2, 0, 2, 0)  # px para os lados: a bola balança no chão
TAMPA = (2, 4, 6, 6)  # px: a metade de cima abre
CLARAO = (2, 5, 9, 13, 15, 13, 9, 5, 2)  # raio do clarão em células
SURGE = 4  # passos do pontilhado da silhueta branca
COR = (0.75, 0.5, 0.25, 0.0)  # o branco por cima dele, saindo
BOLA_SAI = 4  # passos do pontilhado da bola saindo
PULO = (-4, -8, -12, -14, -12, -8, -4, 0)  # px: o pulinho
TCHAM = len(se.ESTRELA) + 2  # passos das estrelinhas (cada uma começa um pouco depois)

E_TAMPA = len(QUEDA) + len(BALANCO)  # a bola abre
E_CLARAO = E_TAMPA + 1
E_SURGE = E_TAMPA + 3  # ele aparece (branco, pontilhado)
E_COR = E_SURGE + SURGE  # o branco sai
E_BOLA_SAI = E_SURGE + 2
E_PULO = E_COR + len(COR)
E_TCHAM = E_PULO + len(PULO) - 2
E_FIM = E_TCHAM + TCHAM

# -- a volta (em passos)
V_BOLA = 3  # a bola aparece aberta, em pontilhado
VERMELHO = (0.35, 0.65, 0.9, 1.0)  # o vermelho por cima dele, entrando
V_ENCOLHE = 4
ENCOLHE = (0.8, 0.6, 0.42, 0.26, 0.12)  # a silhueta vermelha entra na bola
CLARAO_V = (3, 6, 8, 6, 3)
V_FECHA = V_ENCOLHE + len(ENCOLHE)
FECHA = (4, 2, 0)
V_BALANCA = V_FECHA + len(FECHA)
V_SOME = V_BALANCA + len(BALANCO)
V_FIM = V_SOME + BOLA_SAI

SOME = 8  # passos do pontilhado quando o cenário sai

BRANCO, CIANO = "#ffffff", "#bff4ff"
VERMELHO_COR, VERMELHO_BORDA = "#ff4a4a", "#ffb0a0"


@dataclass(frozen=True)
class Vaga:
    """Onde ele fica (px QHD): a caixa da vaga (os pés no fundo dela), a escala e se vira para a direita."""

    caixa: tuple[int, int, int, int]
    escala: int | None = None  # None = pela altura da espécie
    virar: bool = VIRAR
    piso: str = "baixo"  # o piso da geometria em que os pés pousam (a sombra)

    @property
    def chao(self) -> int:
        return self.caixa[1] + self.caixa[3]

    @property
    def centro(self) -> int:
        x, _y, w, _h = self.caixa
        return (x + w // 2) // CEL * CEL


def vaga_do_tema(m) -> Vaga | None:
    """A vaga do líder na montagem ``m`` (``santuario_pecas.Montagem``); None = o cenário não tem."""
    geo = getattr(m, "geometria", None)
    if not getattr(m, "inteiro", False) or geo is None:
        return None
    v = geo.vagas.get(NOME_VAGA)
    if v is None:
        return None
    op = getattr(geo, "vagas_opcoes", {}).get(NOME_VAGA, {})
    caixa = tuple(round(c / sp.BASE_K) for c in v)
    chao = v[1] + v[3]
    piso = min(geo.pisos, key=lambda n: abs(geo.pisos[n] - chao)) if geo.pisos else "baixo"
    esc = op.get("escala")
    return Vaga(caixa, None if esc is None else int(esc), bool(op.get("virar", VIRAR)), piso)


def escala_para(altura_m: float | None, alt_px: int) -> int:
    """A escala inteira do desenho (``alt_px`` de altura em 1×) para a altura de verdade ``altura_m`` na régua
    da Condessa: a de ``ESCALAS`` que chega mais perto do alvo (empate: a menor), sem passar do
    ``TETO_PX``."""
    if altura_m is None or alt_px <= 0:
        return ESCALA
    alvo = min(TETO_PX, max(PISO_PX, altura_m * PX_POR_M))
    cabem = [k for k in ESCALAS if alt_px * k <= TETO_PX] or [ESCALAS[0]]
    return min(cabem, key=lambda k: (abs(alt_px * k - alvo), k))


def quem(p) -> tuple | None:
    """O que muda o desenho (o nível e a vida não)."""
    return None if p is None else (p.nacional, p.forma, p.brilhante)


def _pontilhado(img: QImage, fase: float) -> QImage:
    """``img`` com só a fração ``fase`` (0…1) dos pixels, no Bayer 4×4 (no desenho 1×, a célula vira a da
    grade quando ampliado)."""
    if fase >= 1:
        return img
    img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    h, w = img.height(), img.width()
    a = np.frombuffer(img.constBits(), np.uint8).reshape(h, img.bytesPerLine() // 4, 4)[:, :w].copy()
    b = np.tile(se._BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w]
    a[b >= fase] = 0
    return QImage(np.ascontiguousarray(a).data, w, h, w * 4, QImage.Format.Format_ARGB32_Premultiplied).copy()


def _silhueta(img: QImage, cor: str) -> QImage:
    out = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    q = QPainter(out)
    q.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    q.fillRect(out.rect(), QColor(cor))
    q.end()
    return out


def _bola_desenhada(chave: str) -> QImage:
    """Sem a bola da PokeAPI: a das bandeiras (``santuario_bandeiras._bola``), 1× (18 px)."""
    from . import santuario_bandeiras as sb

    img = QImage(18, 18, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    q = QPainter(img)
    q.scale(0.5, 0.5)  # a das bandeiras é desenhada em células de 2 px; aqui 1 px, a escala dobra de novo
    sb._bola(q, 18, 18, 18, sb.BOLAS.get(chave, sb.BOLA_COMUM))
    q.end()
    return img


class Lider:
    """O ``palco.Elemento`` do líder. ``definir(pokemon, vaga)`` (linha da interface) diz quem e onde."""

    camada, plano = "fundo", "ambiente"

    def __init__(self, pasta: Path | None = None, get=None) -> None:
        self.pasta = pasta
        self._get = get  # (testes) o download de mentira
        self.alvo = None  # o Pokemon que a equipe diz (ou None)
        self.vaga_alvo: Vaga | None = None
        self.atual = None  # o que está na tela (ou entrando, ou voltando)
        self.vaga: Vaga | None = None
        self.estado = "nada"  # nada | espera | entra | fica | volta | some
        self._t0 = 0.0  # quando o estado de agora começou
        self._laco0 = 0.0  # quando o laço do desenho começou
        self._quadros: arte.Quadros | None = None
        self._bola: QImage | None = None
        self._olhar = -math.inf
        self._vista: tuple | None = None  # o que a última pintura mostrou (para saber se mudou)
        self._area: QRect | None = None  # a área de agora (px QHD)
        self._sujas: list[QRect] = []
        self._cache: dict[tuple, QImage] = {}
        self._avisou = False
        self._k = ESCALA  # a escala do desenho de agora
        self._mono = 0.0  # o último tick (a sombra pergunta fora dele)
        self._sombra: _Sombra | None = None

    # -- de fora

    def definir(self, pokemon, vaga: Vaga | None) -> None:
        """O líder da equipe (``pokemon_save.Pokemon``; ovo não conta) e a vaga do cenário; None = nenhum."""
        if pokemon is not None and getattr(pokemon, "ovo", False):
            pokemon = None
        self.alvo = pokemon if vaga is not None else None
        self.vaga_alvo = vaga

    @property
    def ativo(self) -> bool:
        """Algo dele (a bola, o clarão, ele) está na tela."""
        return self.estado in ("entra", "fica", "volta", "some")

    # -- a sombra na GPU (o mesmo protocolo dos pets: ``santuario_gpu_luz.atores``)

    @property
    def visivel(self) -> bool:
        """Ele inteiro à vista, com os pés no chão (a sombra só então)."""
        if self._quadros is None:
            return False
        k = self._passo(self._mono)
        return (self.estado == "fica" or self.estado == "entra" and k >= E_COR
                or self.estado == "volta" and k < V_ENCOLHE)

    @property
    def piso(self) -> str:
        return self.vaga.piso if self.vaga is not None else "baixo"

    @property
    def player(self):
        return _Indice(self._quadros.indice(self._mono - self._laco0) if self._quadros is not None else 0)

    @property
    def quadros(self):
        return self._sombra

    @property
    def folha(self):
        return self._sombra

    def disp(self, s: float, o: tuple[float, float]) -> QRect:
        """O desenho de agora (sem o pulinho: a sombra fica no chão) em px do dispositivo."""
        from . import condessa_pontos as cp

        r = self._rect_desenho()
        x, y = cp.disp(sp.base(r.x()), sp.base(r.y()), s, o)
        k = max(1, round(self._k * sp.BASE_K * s))
        w, h = self._quadros.tamanho
        return QRect(x, y, w * k, h * k)

    def __repr__(self) -> str:  # nunca quem é
        return f"Lider({self.estado})"

    # -- o tempo

    def _passo(self, mono: float) -> int:
        return int((mono - self._t0) / PASSO_S + 1e-6)

    def _ir(self, estado: str, mono: float) -> None:
        self.estado, self._t0 = estado, mono

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        self._mono = mono
        self._transitar(mono)
        vista = self._estado_visto(mono)
        area = self._area_de_agora()
        mudou = vista != self._vista or area != self._area
        # o que repintar: onde estava e onde está (só no tick em que mudou)
        self._sujas = [a for a in (self._area, area) if a is not None] if mudou else []
        self._vista, self._area = vista, area
        return mudou, self._prazo(mono)

    def _transitar(self, mono: float) -> None:
        for _ in range(4):  # uma volta acaba e a próxima já começa no mesmo tick
            antes = self.estado
            self._um_passo(mono)
            if self.estado == antes:
                return

    def _um_passo(self, mono: float) -> None:
        e = self.estado
        if e in ("nada", "espera"):
            if self.alvo is None or self.vaga_alvo is None:
                self.atual, self.vaga, self._quadros = None, None, None
                self.estado = "nada"
                return
            if self.estado == "nada" or quem(self.alvo) != quem(self.atual) or mono >= self._olhar:
                self._olhar = mono + OLHAR_S
                self._preparar()
            if self._quadros is None:
                self.estado = "espera"
                return
            self._ir("entra", mono)
            self._laco0 = mono + E_SURGE * PASSO_S
            return
        if e == "entra":
            if self._passo(mono) >= E_FIM:
                self._ir("fica", mono)
            return
        if e == "fica":
            if self.vaga_alvo != self.vaga:
                self._ir("some", mono)
            elif quem(self.alvo) != quem(self.atual):
                self._ir("volta", mono)
            return
        if e == "volta" and self._passo(mono) >= V_FIM or e == "some" and self._passo(mono) >= SOME:
            self.atual, self.vaga, self._quadros, self._bola, self._sombra = None, None, None, None, None
            self._cache.clear()
            self._ir("nada", mono)

    def _preparar(self) -> None:
        """Carrega o desenho do alvo (já guardado) ou pede o download."""
        p = self.alvo
        self.atual, self.vaga, self._quadros, self._bola, self._sombra = p, self.vaga_alvo, None, None, None
        self._cache.clear()
        pasta = self.pasta or arte.pasta_padrao()
        caminho = arte.achar(p.nacional, p.forma, p.brilhante, pasta)
        alt = arte.altura(p.nacional, p.forma, pasta)
        pode_pedir = arte.ligado() or self._get is not None
        sem_altura = alt is None and self.vaga.escala is None and pode_pedir and not (
            arte.chegou(p.nacional, p.forma, p.brilhante) or arte.desistiu(p.nacional, p.forma, p.brilhante))
        if caminho is None or sem_altura:
            if not self._avisou:
                self._avisou = True
                log.info("líder: sem o desenho guardado; pedindo à PokeAPI")
            kw = {"get": self._get} if self._get is not None else {}
            arte.pedir(p.nacional, p.forma, p.brilhante, dados.bola(p.bola), pasta, **kw)
            return
        q = arte.carregar(caminho)
        if q is None:
            log.info("líder: o desenho guardado não abriu")
            return
        v = self.vaga
        if v.virar:
            q = arte.Quadros(tuple(i.flipped(Qt.Orientation.Horizontal) for i in q.imagens), q.duracoes)
        self._quadros = q
        self._sombra = _Sombra(q)
        self._k = self.vaga.escala or escala_para(alt, q.tamanho[1])
        b = arte.achar_bola(dados.bola(p.bola), pasta)
        bola = arte.carregar(b) if b is not None else None
        self._bola = bola.imagens[0] if bola is not None else _bola_desenhada(dados.bola(p.bola))

    def _prazo(self, mono: float) -> float:
        if self.estado == "nada":
            return mono + OLHAR_S
        if self.estado == "espera":
            return min(self._olhar, mono + OLHAR_S)
        prox = self._t0 + (self._passo(mono) + 1) * PASSO_S
        if self.estado == "fica":
            prox = mono + OLHAR_S
        if self._quadros is not None and self._mostra_desenho(mono):
            prox = min(prox, mono + self._quadros.ate_o_proximo(mono - self._laco0))
        return prox

    def _mostra_desenho(self, mono: float) -> bool:
        k = self._passo(mono)
        return (self.estado == "fica" or self.estado == "entra" and k >= E_SURGE
                or self.estado == "volta" and k < V_ENCOLHE or self.estado == "some")

    def _estado_visto(self, mono: float) -> tuple:
        if not self.ativo:
            return (self.estado,)
        k = self._passo(mono) if self.estado != "fica" else 0
        i = self._quadros.indice(mono - self._laco0) if self._mostra_desenho(mono) else -1
        return self.estado, k, i, id(self._quadros)

    # -- a geometria (px QHD)

    def _tam(self) -> tuple[int, int]:
        w, h = self._quadros.tamanho
        return w * self._k, h * self._k

    def _px(self, v: float) -> int:
        """Um deslocamento da animação (desenhada para 2×) na escala de agora, na grade."""
        return round(v * self._k / 2 / CEL) * CEL

    def _rect_desenho(self, pulo: int = 0) -> QRect:
        """No meio da vaga, os pés no chão dela; largo demais, encosta na esquerda da vaga (a coluna fica
        livre) e cresce para a direita."""
        w, h = self._tam()
        x = max((self.vaga.centro - w // 2) // CEL * CEL, self.vaga.caixa[0] // CEL * CEL)
        return QRect(x, self.vaga.chao - h + pulo, w, h)

    def _centro(self) -> int:
        """O meio do desenho (onde a bola cai)."""
        r = self._rect_desenho()
        return (r.x() + r.width() // 2) // CEL * CEL

    def _rect_bola(self, dx: int = 0, dy: int = 0) -> QRect:
        k = self._k
        w, h = self._bola.width() * k, self._bola.height() * k
        x = (self._centro() - w // 2) // CEL * CEL
        return QRect(x + dx, self.vaga.chao - h + dy, w, h)

    def _area_de_agora(self) -> QRect | None:
        if not self.ativo or self._quadros is None:
            return None
        bola = self._rect_bola(dy=self._px(QUEDA[0]))
        r = self._rect_desenho().united(QRect(*self.vaga.caixa)).united(bola)
        m = self._raio(max(CLARAO)) * CEL + 4 * CEL
        c = self._rect_bola().center()
        r = r.united(QRect(c.x() - m, c.y() - m, 2 * m, 2 * m))
        return r.adjusted(-16, -16 + self._px(min(PULO)), 16, 8)

    def _raio(self, raio: int) -> int:
        """O raio do clarão (células, desenhado para 2×) na escala de agora."""
        return max(1, round(raio * self._k / 2))

    def rects(self) -> list[QRectF]:
        areas = list(self._sujas)
        if self._area is not None and self._area not in areas:
            areas.append(self._area)
        r = QRect()
        for a in areas:
            r = r.united(a)
        if r.isEmpty():
            return []
        return [QRectF(sp.base(r.x()), sp.base(r.y()), sp.base(r.width()), sp.base(r.height()))]

    # -- a pintura

    def _img(self, chave: tuple, fazer) -> QImage:
        img = self._cache.get(chave)
        if img is None:
            if len(self._cache) > 64:
                self._cache.clear()
            img = self._cache[chave] = fazer()
        return img

    def _quadro(self, mono: float) -> tuple[int, QImage]:
        i = self._quadros.indice(mono - self._laco0)
        return i, self._quadros.imagens[i]

    def _cena(self, mono: float) -> dict:
        """O que se vê agora: o desenho (fase do pontilhado, pulo), a bola (deslocamento, tampa, fase), a
        silhueta (cor, quanto, escala), o clarão (raio, cor) e as estrelas (passo)."""
        k = self._passo(mono)
        c: dict = {}
        if self.estado == "fica":
            c["desenho"] = (1.0, 0)
        elif self.estado == "some":
            fase = max(0.0, 1 - (k + 1) / SOME)
            c["desenho"] = (fase, 0)
        elif self.estado == "entra":
            if k < len(QUEDA):
                c["bola"] = (0, self._px(QUEDA[k]), 0, 1.0)
            elif k < E_TAMPA:
                c["bola"] = (self._px(BALANCO[k - len(QUEDA)]), 0, 0, 1.0)
            else:
                j = k - E_TAMPA
                tampa = self._px(TAMPA[min(j, len(TAMPA) - 1)])
                sai = k - E_BOLA_SAI
                fase = 1.0 if sai < 0 else max(0.0, 1 - (sai + 1) / BOLA_SAI)
                if fase > 0:
                    c["bola"] = (0, 0, tampa, fase)
            if E_CLARAO <= k < E_CLARAO + len(CLARAO):
                c["clarao"] = (self._raio(CLARAO[k - E_CLARAO]), BRANCO, CIANO)
            if k >= E_SURGE:
                fase = min(1.0, (k - E_SURGE + 1) / SURGE)
                pulo = self._px(PULO[k - E_PULO]) if E_PULO <= k < E_PULO + len(PULO) else 0
                c["desenho"] = (fase, pulo)
                if k < E_COR:
                    c["silhueta"] = (BRANCO, 1.0, 1.0)
                elif k < E_COR + len(COR):
                    c["silhueta"] = (BRANCO, COR[k - E_COR], 1.0)
            if k >= E_TCHAM:
                c["estrelas"] = k - E_TCHAM
        elif self.estado == "volta":
            if k < V_FECHA:
                fase = min(1.0, (k + 1) / V_BOLA)
                c["bola"] = (0, 0, self._px(TAMPA[-1]), fase)
            elif k < V_BALANCA:
                c["bola"] = (0, 0, self._px(FECHA[k - V_FECHA]), 1.0)
            elif k < V_SOME:
                c["bola"] = (self._px(BALANCO[k - V_BALANCA]), 0, 0, 1.0)
            else:
                c["bola"] = (0, 0, 0, max(0.0, 1 - (k - V_SOME + 1) / BOLA_SAI))
            if k < V_ENCOLHE:
                c["desenho"] = (1.0, 0)
                c["silhueta"] = (VERMELHO_COR, VERMELHO[min(k, len(VERMELHO) - 1)], 1.0)
            elif k < V_FECHA:
                c["silhueta"] = (VERMELHO_COR, 1.0, ENCOLHE[k - V_ENCOLHE])
            if V_ENCOLHE <= k < V_ENCOLHE + len(CLARAO_V):
                c["clarao"] = (self._raio(CLARAO_V[k - V_ENCOLHE]), VERMELHO_BORDA, VERMELHO_COR)
        return c

    def paint(self, p: QPainter, mono: float, sky, brilho: bool = True) -> None:
        if not self.ativo or self._quadros is None:
            return
        c = self._cena(mono)
        p.save()
        p.scale(sp.BASE_K, sp.BASE_K)  # px QHD
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        if "bola" in c:
            self._pintar_bola(p, *c["bola"])
        if "desenho" in c:
            fase, pulo = c["desenho"]
            i, img = self._quadro(mono)
            if fase < 1:
                img = self._img(("pont", i, round(fase * 16)), lambda: _pontilhado(img, fase))
            p.drawImage(self._rect_desenho(pulo), img)
        p.restore()
        if brilho:
            self.paint_brilho(p, mono)

    def _pintar_bola(self, p: QPainter, dx: int, dy: int, tampa: int, fase: float) -> None:
        b = self._bola
        if fase < 1:
            b = self._img(("bola", round(fase * 16)), lambda: _pontilhado(self._bola, fase))
        k = self._k
        r = self._rect_bola(dx, dy)
        meio = b.height() // 2
        # a metade de baixo fica; a de cima sobe ``tampa`` px (abre)
        p.drawImage(QRect(r.x(), r.y() + meio * k, r.width(), (b.height() - meio) * k), b,
                    QRect(0, meio, b.width(), b.height() - meio))
        p.drawImage(QRect(r.x(), r.y() - tampa, r.width(), meio * k), b, QRect(0, 0, b.width(), meio))

    def paint_brilho(self, p: QPainter, mono: float) -> None:
        """Só o que tem luz própria: o clarão, a silhueta branca ou vermelha e as estrelas."""
        if not self.ativo or self._quadros is None:
            return
        c = self._cena(mono)
        if not ({"clarao", "silhueta", "estrelas"} & c.keys()):
            return
        p.save()
        p.scale(sp.BASE_K, sp.BASE_K)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        if "silhueta" in c:
            cor, quanto, escala = c["silhueta"]
            i, img = self._quadro(mono)
            fase = c.get("desenho", (1.0, 0))[0]
            sil = self._img(("sil", i, cor, round(fase * 16)),
                            lambda: _silhueta(_pontilhado(img, fase), cor))
            pulo = c.get("desenho", (1.0, 0))[1]
            r = self._rect_desenho(pulo)
            if escala < 1:  # encolhendo para dentro da bola
                br = self._rect_bola()
                w = max(CEL, round(r.width() * escala / CEL) * CEL)
                h = max(CEL, round(r.height() * escala / CEL) * CEL)
                cx = round((r.center().x() * escala + br.center().x() * (1 - escala)) / CEL) * CEL
                cy = round((r.center().y() * escala + br.center().y() * (1 - escala)) / CEL) * CEL
                r = QRect(cx - w // 2, cy - h // 2, w, h)
            p.setOpacity(quanto)
            p.drawImage(r, sil)
            p.setOpacity(1.0)
        if "clarao" in c:
            raio, miolo, borda = c["clarao"]
            img = self._img(("clarao", raio, miolo, borda), lambda: _clarao(raio, miolo, borda))
            br = self._rect_bola()
            cx, cy = br.center().x() // CEL * CEL, br.center().y() // CEL * CEL
            p.drawImage(cx - img.width() // 2, cy - img.height() // 2, img)
        if "estrelas" in c:
            self._estrelas(p, c["estrelas"])
        p.restore()

    def _estrelas(self, p: QPainter, k: int) -> None:
        """As estrelinhas da magia em volta dele (as mesmas dos elementos do tema)."""
        r = self._rect_desenho()
        cx, cy = r.center().x(), r.center().y()
        rnd = random.Random(7)
        for i in range(se.N_ESTRELAS):
            ang = 2 * math.pi * i / se.N_ESTRELAS + rnd.uniform(-0.3, 0.3) - math.pi / 2
            d = rnd.uniform(0.7, 1.0)
            ex = round((cx + (r.width() / 2 + 10) * d * math.cos(ang)) / CEL) * CEL
            ey = round((cy + (r.height() / 2 + 10) * d * math.sin(ang)) / CEL) * CEL
            j = k - i % 3
            if 0 <= j < len(se.ESTRELA):
                a, cor = se.ESTRELA[j] * CEL, QColor(se.CORES_ESTRELA[i % 3])
                p.fillRect(QRect(ex - a, ey, 2 * a + CEL, CEL), cor)
                p.fillRect(QRect(ex, ey - a, CEL, 2 * a + CEL), cor)


class _Indice:
    """O ``player.indice`` que a sombra da GPU lê."""

    def __init__(self, i: int) -> None:
        self.indice = i


class _Q:
    def __init__(self, w: int) -> None:
        self.w = w


class _Sombra:
    """Os quadros como a sombra da GPU os lê: ``imagem(i)`` e ``quadros[i].w`` (1×)."""

    def __init__(self, q: arte.Quadros) -> None:
        self._q = q
        self.quadros = [_Q(i.width()) for i in q.imagens]

    def imagem(self, i: int) -> QImage:
        return self._q.imagens[i]


def _clarao(raio: int, miolo: str, borda: str) -> QImage:
    """Um clarão redondo em células de ``CEL`` px: o miolo forte, a borda na cor dela e quatro raios."""
    n = raio + 3
    lado = (2 * n + 1) * CEL
    img = QImage(lado, lado, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    q = QPainter(img)
    cm, cb = QColor(miolo), QColor(borda)
    for j in range(-n, n + 1):
        for i in range(-n, n + 1):
            d = math.hypot(i, j)
            if d <= raio * 0.55:
                c = QColor(cm)
                c.setAlpha(235)
            elif d <= raio:
                c = QColor(cb)
                c.setAlpha(round(200 - 120 * (d - raio * 0.55) / max(1e-6, raio * 0.45)))
            elif (i == 0 or j == 0) and d <= raio + 3:  # os raios em cruz
                c = QColor(cm)
                c.setAlpha(170)
            else:
                continue
            q.fillRect((i + n) * CEL, (j + n) * CEL, CEL, CEL, c)
    q.end()
    return img


__all__ = ["CONDESSA_M", "CONDESSA_PX", "ESCALA", "ESCALAS", "Lider", "NOME_VAGA", "PISO_PX", "PX_POR_M",
           "TETO_PX", "VIRAR", "Vaga", "escala_para", "quem", "vaga_do_tema"]
