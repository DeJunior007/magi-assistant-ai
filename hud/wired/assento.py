"""B1 do SDD condessa-rotinas (R8, R9, D2): o assento da Condessa no computador do santuário.

O assento é uma imagem **separada do corpo dela** e não passa pelo recolor (o visual do jogo não troca a
madeira nem o couro). Tem a camada ``atras`` (pintada antes dela) e, se houver encosto, a ``frente`` (pintada
depois dela, por cima do cabelo).

Arte: uma pasta com ``assento.json``, ``atras.png`` e, opcional, ``frente.png`` (as duas do mesmo tamanho e
alinhadas, em px do quadro dela, viradas para a direita, como ela no quiosque):

- a do jogo: ``$MAGI_ACESSORIOS_DIR/<id>/assento/`` (**fora do repo**; padrão
  ``~/.local/share/magi/acessorios``);
- o padrão: ``hud/images/condessa/assentos/padrao/`` (só desenho original).

``assento.json``::

    {"pivo": [x, y],            # o centro do tampo, px da imagem; cai no x do ponto (mais ``desloc``)
     "altura": 65,              # do chão ao pivo: tem de ser ALTURA_TAMPO, a pose sentada é uma só
     "apoio_dos_pes": [x, y]}   # onde o pé dela apoia (o aro da cadeira), px da imagem; null = no chão

Sem o do jogo (ou com ele fora do contrato) vale o padrão. Sem nenhum, ``disponivel(id)`` é ``False`` e a pose
sentada sai do sorteio (R8).

**Uso** (M4/I1c; um ``Assento`` por ator, na thread da interface; o relógio dele anda no ``tick`` do palco)::

    a = assento.criar(ator)               # None sem o ponto "teclado" na geometria
    assento.inserir(elementos, a)         # no fim do condessa_pontos.criar: põe as 2 camadas na ordem do §2.2

    a.definir_jogo(id)                    # a cada troca de acessório (ator.trocar_acessorio); None = sem jogo
    assento.disponivel(id)                # o diretor: a pose sentada entra no sorteio?
    a.pedir(True)                         # passo ("assento", True): surge; False se não há arte (não sente)
    a.pronto                              # o passo acaba quando isto vira True (o "tcham" já tocou)
    a.sentar()                            # o ator, ao começar a sentar; False = não está pronto, não sente
    a.levantar()                          # o ator, quando ela já está de pé (também na interrupção)
    a.pedir(False)                        # passo ("assento", False): some sozinho, ninguém precisa esperar

- **Com ela sentada**, ``pedir(False)`` fica guardado até o ``levantar()``.
- **Troca embaixo dela** (R9, o Pedro em 2026-12-03): se o assento muda com ele inteiro e pedido (ela
  sentada ou de pé ao lado), ela não levanta: o velho pisca, se desfaz e o novo se forma no mesmo lugar, ao
  mesmo tempo, com o contorno do novo, a estrela, as faíscas e o "tcham" (``TROCA_S`` + ``TCHAM_S`` = 2,6 s).
  Nunca fica vazio embaixo dela. Uma troca nova no meio espera esta acabar (com o "tcham") e vem logo depois.
  Com o assento ainda surgindo ou sumindo, vale o de antes: o que está volta a zero e o novo surge.
- **Surgir** dura ``ENTRAR_S`` (2,6 s; o Pedro pediu 2 a 3): estrela no tampo, pontilhado com contorno na cor
  do jogo, faíscas, e o "tcham" (clarão que esvai, estouro e estrelinhas). **Sumir** dura ``SUMIR_S`` (2,0 s),
  mais as últimas faíscas.
- **Interrupção:** a forma é uma posição (``_pos``) que anda para a frente ou para trás; um pedido contrário
  no meio volta do ponto em que está. Faíscas e "tcham" têm relógio próprio e acabam sozinhos: nada é cortado.
- Arte instalada com o HUD ligado só vale quando ele reiniciar (``carregar`` guarda o resultado).

``fase``: ``"fora"``, ``"surgindo"``, ``"tcham"``, ``"pronto"`` (com ou sem ela em cima), ``"trocando"`` ou
``"sumindo"``.
"""
from __future__ import annotations

import json
import logging
import math
import random
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPoint, QRect, QRectF
from PySide6.QtGui import QColor, QImage, QPainter

from . import condessa_pontos as pontos
from .acessorio_camada import pastas_padrao
from .acessorio_magia import (
    BAYER,
    BRANCO,
    LADO,
    NIVEIS,
    QUADROS_S,
    _np,
    _qimage,
    branco,
    cores_de,
    estrela_px,
    pontilhar,
)

log = logging.getLogger(__name__)

PADRAO_DIR = Path(__file__).resolve().parents[1] / "images" / "condessa" / "assentos" / "padrao"
PONTO = "teclado"
ALTURA_TAMPO = 65           # px do quadro, do chão ao centro do tampo (design §3.5)

FORMA_S = 1.9               # a forma inteira: estrela e pontilhado
TCHAM_S = 0.7
ENTRAR_S = FORMA_S + TCHAM_S
SUMIR_S = 2.0
BRILHO = (0.0, 0.6)         # fases em ``_pos`` (s da entrada)
SURGIR = (0.4, FORMA_S)
CLARAO_S = 0.3
DT_MAX = 0.25               # um engasgo do HUD não pula a magia
# a troca embaixo dela (R9), em s da troca: o velho pisca e, em ``TROCA``, cada pixel dele que sai dá lugar ao
# do novo (o mesmo pontilhado, alinhado no pivo: nunca fica buraco); depois o contorno esvai e vem o "tcham"
TROCA_S = FORMA_S
TROCA = (0.3, 1.7)
PISCA_S = 0.4               # o clarão do velho, antes de ele se desfazer
PISCA = 0.7                 # a opacidade máxima do clarão
FAISCA_CADA = 0.03
FAISCA_VIDA = (0.5, 0.8)
MARGEM = 30                 # px do quadro em volta da imagem onde as faíscas e o estouro cabem
N_ESTOURO = 12


# ---------------------------------------------------------------- arte


@dataclass(frozen=True, eq=False)
class Arte:
    """Um assento carregado. ``id``: o jogo (``None`` = padrão). Imagens em px do quadro."""

    id: str | None
    atras: QImage
    frente: QImage | None
    pivo: tuple[int, int]
    apoio: tuple[int, int] | None
    inteira: QImage                      # as duas camadas juntas (a silhueta do contorno)
    opaco: tuple[int, int, int, int]     # x0, y0, x1, y1 do desenho, a partir do pivo


def _ponto(v) -> tuple[int, int]:
    x, y = v
    return int(x), int(y)


def _imagem(png: Path) -> QImage:
    img = QImage(str(png))
    if img.isNull():
        raise ValueError(f"{png.name} não abre")
    return img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)


@cache   # o mesmo assento é sempre o mesmo objeto (``_alvo`` compara por identidade)
def carregar(pasta: Path, id_: str | None = None) -> Arte | None:
    """O assento da ``pasta``; ``None`` (com aviso no log) se ela não existe ou foge do contrato."""
    js = pasta / "assento.json"
    if not js.is_file():
        return None
    try:
        d = json.loads(js.read_text(encoding="utf-8"))
        if d["altura"] != ALTURA_TAMPO:
            raise ValueError(f"tampo a {d['altura']} px do chão (o contrato é {ALTURA_TAMPO})")
        atras = _imagem(pasta / "atras.png")
        frente = _imagem(pasta / "frente.png") if (pasta / "frente.png").exists() else None
        if frente is not None and frente.size() != atras.size():
            raise ValueError("frente.png e atras.png de tamanhos diferentes")
        pivo = _ponto(d["pivo"])
        if not atras.rect().contains(QPoint(*pivo)):
            raise ValueError(f"pivo {pivo} fora da imagem")
        apoio = _ponto(d["apoio_dos_pes"]) if d.get("apoio_dos_pes") is not None else None
        inteira = atras.copy()
        if frente is not None:
            p = QPainter(inteira)
            p.drawImage(0, 0, frente)
            p.end()
        ys, xs = _np(inteira)[..., 3].nonzero()
        if not len(xs):
            raise ValueError("imagem vazia")
        opaco = (int(xs.min()) - pivo[0], int(ys.min()) - pivo[1], int(xs.max()) + 1 - pivo[0],
                 int(ys.max()) + 1 - pivo[1])
        return Arte(id_, atras, frente, pivo, apoio, inteira, opaco)
    except (OSError, KeyError, TypeError, ValueError, AttributeError) as e:
        log.warning("assento %s ignorado: %s", pasta, e)
        return None


def procurar(id_: str | None) -> Arte | None:
    """O assento do jogo ``id_``; sem ele, o padrão; sem o padrão, ``None``."""
    do_jogo = carregar(pastas_padrao()[0] / id_ / "assento", id_) if id_ else None
    return do_jogo or carregar(PADRAO_DIR)


def disponivel(id_: str | None = None) -> bool:
    """(R8) Há assento para o jogo ``id_`` (o dele ou o padrão)? ``False``: a pose sentada sai do sorteio."""
    return procurar(id_) is not None


# ---------------------------------------------------------------- a magia


def _no_pivo(arte: Arte) -> tuple[int, int]:
    """A ``origem`` do pontilhado que põe a grade no pivo (o mesmo ponto da tela em todo assento)."""
    return -arte.pivo[0] % LADO, -arte.pivo[1] % LADO


def _resto(img: QImage, nivel: int, origem: tuple[int, int]) -> QImage:
    """O contrário do ``pontilhar``: só os pixels em que ``BAYER >= nivel`` (os que o novo ainda não tomou),
    com o alfa caindo junto (``0,5 + 0,5 × resto/NIVEIS``)."""
    a = _np(img)
    h, w = a.shape[:2]
    ox, oy = origem
    yy, xx = np.mgrid[0:h, 0:w]
    fica = BAYER[(yy + oy) % LADO, (xx + ox) % LADO] >= nivel
    al = 0.5 + 0.5 * (NIVEIS - nivel) / NIVEIS
    a[..., 3] = np.where(fica, np.rint(a[..., 3] * al), 0).astype(np.uint8)
    return _qimage(a)


@dataclass(frozen=True)
class _Faisca:
    """Uma faísca: de (x, y) até (x + dx, y + dy), px a partir do pivo, em ``vida`` s. ``estouro``: sai
    rápido, freia e perde o brilho; senão sobe por igual, piscando."""

    t0: float
    vida: float
    x: float
    y: float
    dx: float
    dy: float
    tam: int
    cor: str
    estouro: bool = False

    def em(self, mono: float) -> tuple[int, int, int, QColor] | None:
        v = (mono - self.t0) / self.vida
        if not 0 <= v < 1:
            return None
        cor = QColor(self.cor)
        if self.estouro:
            u = 1 - (1 - v) ** 2
            cor.setAlphaF(1 - v * v)
        else:
            u = v
            if math.sin((self.t0 + v * 4) * 2 * math.pi) < -0.6:
                return None
            cor.setAlphaF(min(1.0, (1 - v) * 3))
        return round(self.x + self.dx * u), round(self.y + self.dy * u), self.tam, cor


def _rampa(v: float, ab: tuple[float, float]) -> float:
    return min(1.0, max(0.0, (v - ab[0]) / (ab[1] - ab[0])))


class Assento:
    """O estado e a magia do assento. Ver a docstring do módulo. ``desloc``: do ponto (os pés dela em pé) ao
    centro do tampo, px do quadro em x (a I1c acerta com a folha sentada)."""

    def __init__(self, ator, ponto: str = PONTO, desloc: int = 0, semente: int | None = None) -> None:
        self.ator, self.geo = ator, ator.geo
        self.x, self.piso = self.geo.pontos[ponto]
        self.desloc = desloc
        self.rng = random.Random(semente)
        self.jogo: str | None = None
        self.arte: Arte | None = None      # o que está (ou esteve por último) na tela
        self.sentada = False
        self.versao = 0                    # muda quando algo visível mudou
        self._querido = False
        self._pos = 0.0                    # 0 (nada) … FORMA_S (inteiro)
        self._troca: float | None = None   # a troca embaixo dela: 0 … TROCA_S (None = sem troca)
        self.velha: Arte | None = None     # o assento que sai na troca (e as faíscas dele, até acabarem)
        self._andando = False
        self._agora: float | None = None
        self._tcham: float | None = None   # quando o último "tcham" começou
        self._faiscas: list[_Faisca] = []
        self._prox_faisca = 0.0
        self._vivo = False
        self._cache: dict[tuple, QImage] = {}
        self.camadas = (_Camada(self, "atras"), _Camada(self, "frente"))

    # ------------------------------------------------------------ pedidos

    def definir_jogo(self, id_: str | None) -> None:
        """O acessório do jogo aberto. Com o assento inteiro, ele troca embaixo dela (R9)."""
        self.jogo = id_

    def pedir(self, surgir: bool) -> bool:
        """Surgir ou sumir (com ela sentada, só some depois do ``levantar()``). ``False``: pediu para surgir
        e não há arte nenhuma."""
        if surgir and not disponivel(self.jogo):
            return False
        self._querido = surgir
        return True

    def sentar(self) -> bool:
        """Ela vai sentar: prende o assento como está. ``False`` (e não prende) se ele não está pronto (no
        meio de uma troca embaixo dela também pode: o assento nunca fica vazio)."""
        if self.pronto or self.fase == "trocando":
            self.sentada = True
        return self.sentada

    def levantar(self) -> None:
        """Ela já está de pé: solta o que ficou guardado (o sumir)."""
        self.sentada = False

    # ------------------------------------------------------------ estado

    @property
    def fase(self) -> str:
        if self._pos <= 0:
            return "fora"
        if self._troca is not None:
            return "trocando"
        if not self.sentada and self._alvo() == 0:
            return "sumindo"
        if self._pos < FORMA_S:
            return "surgindo"
        return "tcham" if self._no_tcham() else "pronto"

    @property
    def pronto(self) -> bool:
        """Inteiro, parado, do jogo certo e com o "tcham" acabado: ela pode sentar."""
        return self.fase == "pronto"

    @property
    def tem_arte(self) -> bool:
        """(R8) Há assento para o jogo de agora (o dele ou o padrão)?"""
        return disponivel(self.jogo)

    @property
    def visivel(self) -> bool:
        return self._pos > 0

    def apoio_dos_pes(self) -> tuple[int, int] | None:
        """Onde o pé dela apoia, em px do quadro a partir do ponto dela no chão (y negativo = acima do chão);
        ``None`` = no próprio chão."""
        a = self.arte
        if a is None or a.apoio is None:
            return None
        return a.apoio[0] - a.pivo[0] + self.desloc, a.apoio[1] - a.pivo[1] - ALTURA_TAMPO

    @property
    def arte_sombra(self) -> Arte | None:
        """O assento que faz sombra: na troca, o velho até a metade, depois o novo."""
        if self._troca is not None and self.velha is not None and self._troca < TROCA_S / 2:
            return self.velha
        return self.arte

    def _alvo(self) -> float:
        if self.sentada:
            return FORMA_S
        return FORMA_S if self._querido and self.arte is procurar(self.jogo) else 0.0

    def _no_tcham(self) -> bool:
        return self._tcham is not None and self._agora is not None and self._agora - self._tcham < TCHAM_S

    # ------------------------------------------------------------ tempo

    def avancar(self, mono: float) -> float:
        """Anda até ``mono`` (as duas camadas chamam; a segunda vez no mesmo instante não faz nada) e devolve
        o próximo prazo."""
        if mono != self._agora:
            # parado antes: o relógio começa agora, senão o primeiro passo pularia o tempo de descanso
            dt = min(DT_MAX, max(0.0, mono - self._agora)) if self._andando else 0.0
            self._agora = mono
            self._passo(mono, dt)
        return mono + (QUADROS_S if self._vivo else 1.0)

    def _passo(self, mono: float, dt: float) -> None:
        self._faiscas = [f for f in self._faiscas if mono - f.t0 < f.vida]
        if self._pos <= 0 and self._querido and not self._faiscas and not self._no_tcham():
            nova = procurar(self.jogo)     # só depois das últimas faíscas do outro: a caixa suja é da imagem
            if nova is not self.arte:
                self.arte = nova
                self._cache.clear()
        nova = None
        if (self._troca is None and self._pos >= FORMA_S and (self.sentada or self._querido)
                and not self._faiscas and not self._no_tcham()):
            nova = procurar(self.jogo)
        if nova is not None and nova is not self.arte:   # (R9) troca embaixo dela: nunca fica vazio
            self.velha, self.arte, self._troca, self._tcham = self.arte, nova, 0.0, None
            self._cache.clear()
        alvo = self._alvo() if self.arte is not None else 0.0
        antes = self._pos
        if self._troca is not None:
            self._troca = min(TROCA_S, self._troca + dt)
            if self._troca >= TROCA_S:
                self._troca = None
                self._tcham = mono
                self._estourar(mono)
        elif alvo > antes:
            self._pos = min(alvo, antes + dt)
            if self._pos >= FORMA_S:
                self._tcham = mono
                self._estourar(mono)
        elif alvo < antes:
            self._pos = max(0.0, antes - dt * FORMA_S / SUMIR_S)
        self._andando = self._pos != alvo or self._troca is not None
        t = self._troca if self._troca is not None else self._pos
        if self._andando and 0.2 < t < FORMA_S - 0.1 and mono >= self._prox_faisca:
            self._prox_faisca = mono + FAISCA_CADA
            self._faiscas.append(self._nova_faisca(mono))
        vivo = self._andando or bool(self._faiscas) or self._no_tcham()
        if vivo or self._vivo or self._pos != antes:
            self.versao += 1
        self._vivo = vivo
        if not vivo:
            self.velha = None

    def _cores(self) -> list[str]:
        cores, as_vezes = cores_de(self.arte.id if self.arte else None)
        return [*cores, *cores, as_vezes] if as_vezes else list(cores)

    def _nova_faisca(self, mono: float) -> _Faisca:
        r = self.rng
        x0, y0, x1, y1 = self._opaco()
        return _Faisca(mono, r.uniform(*FAISCA_VIDA), r.uniform(x0 - 8, x1 + 8), r.uniform(y0 + 4, y1),
                       r.uniform(-5, 5), -r.uniform(14, 26), r.choice((1, 2, 2)), r.choice(self._cores()))

    def _opaco(self) -> tuple[int, int, int, int]:
        """O desenho, a partir do pivo; na troca, o dos dois assentos."""
        x0, y0, x1, y1 = self.arte.opaco
        if self.velha is not None and self._troca is not None:
            v = self.velha.opaco
            x0, y0, x1, y1 = min(x0, v[0]), min(y0, v[1]), max(x1, v[2]), max(y1, v[3])
        return x0, y0, x1, y1

    def _estourar(self, mono: float) -> None:
        cores = self._cores()
        for i in range(N_ESTOURO):
            a = 2 * math.pi * i / N_ESTOURO
            raio = MARGEM - 3 if i % 2 == 0 else MARGEM * 0.65
            self._faiscas.append(_Faisca(mono, 0.5, 0, 0, raio * math.cos(a), -raio * math.sin(a), 2,
                                         BRANCO if i % 2 else cores[(i // 2) % len(cores)], True))

    # ------------------------------------------------------------ desenho (px da imagem)

    def nivel(self) -> int:
        """O pontilhado: 0 (nada) … ``NIVEIS`` (inteiro). Na troca, o do assento que entra."""
        if self._troca is not None:
            return math.ceil(NIVEIS * _rampa(self._troca, TROCA))
        return math.ceil(NIVEIS * _rampa(self._pos, SURGIR))

    def nivel_velha(self) -> int:
        """Na troca, o pontilhado do assento que sai (0 fora da troca)."""
        if self._troca is None or self.velha is None:
            return 0
        return NIVEIS - self.nivel()

    def imagem(self, camada: str) -> QImage | None:
        """A camada (``"atras"``/``"frente"``) no ponto da magia em que está; ``None`` se não há nada dela."""
        im = getattr(self.arte, camada) if self.arte is not None else None
        n = self.nivel()
        if im is None or n == 0:
            return None
        if n >= NIVEIS:
            return im
        if self._troca is not None:   # a grade no pivo, a mesma da que sai
            return self._memo(("troca-" + camada, n), lambda: pontilhar(im, n, origem=_no_pivo(self.arte)))
        return self._memo((camada, n), lambda: pontilhar(im, n))

    def imagem_velha(self, camada: str) -> QImage | None:
        """A camada do assento que sai na troca; ``None`` fora da troca ou se já se desfez."""
        im = getattr(self.velha, camada) if self.velha is not None else None
        n = self.nivel_velha()
        if im is None or n == 0:
            return None
        if n >= NIVEIS:
            return im
        return self._memo(("velha-" + camada, n), lambda: _resto(im, NIVEIS - n, _no_pivo(self.velha)))

    def _memo(self, chave: tuple, fazer) -> QImage:
        if chave not in self._cache:
            for k in [k for k in self._cache if k[0] == chave[0]]:   # só o último de cada tipo
                del self._cache[k]
            self._cache[chave] = fazer()
        return self._cache[chave]

    def _canto(self, s: float, o: tuple[float, float], arte: Arte | None = None) -> tuple[int, int, int]:
        """(x, y) da imagem (``arte``, ou a de agora) no dispositivo e o ``k``."""
        arte = arte or self.arte
        k = self.ator.escala_inteira(s)
        px, py = pontos.disp(self.x, self.geo.pisos[self.piso], s, o)
        return (px + (self.desloc - arte.pivo[0]) * k, py - (ALTURA_TAMPO + arte.pivo[1]) * k, k)

    def _caixa(self, camada: str) -> QRectF | None:
        """A área da camada agora, na base 1920: a imagem com o contorno e, na da frente, os efeitos (na troca
        e enquanto as faíscas dela vivem, a dos dois assentos)."""
        if self.arte is None:
            return None
        s, o = self.ator.escala_atual
        out = None
        for arte in (self.arte, self.velha):
            if arte is None:
                continue
            if camada == "frente" and self._vivo:
                m = MARGEM
            elif (self._pos > 0 and getattr(arte, camada) is not None
                  and (arte is self.arte or self._troca is not None)):
                m = 1
            else:
                continue
            x, y, k = self._canto(s, o, arte)
            w, h = arte.atras.width(), arte.atras.height()
            r = pontos.rect_base(QRect(x - m * k, y - m * k, (w + 2 * m) * k, (h + 2 * m) * k), s, o)
            out = r if out is None else out.united(r)
        return out

    def _pintar(self, p: QPainter, camada: str, mono: float) -> None:
        if self.arte is None:
            return
        s, o = pontos._sem_transformar(p)
        x, y, k = self._canto(s, o)

        def colar(im: QImage, borda: int = 0, canto: tuple[int, int] | None = None) -> None:
            cx, cy = canto or (x, y)
            p.drawImage(QRect(cx - borda * k, cy - borda * k, im.width() * k, im.height() * k), im)

        im = self.imagem(camada)
        if camada == "atras":   # o contorno é da silhueta inteira: fica atrás, entra e sai esmaecendo
            f = _rampa(self._troca, (0.0, TROCA_S)) if self._troca is not None else _rampa(self._pos, SURGIR)
            if 0 < f < 1:
                cor = QColor(self._cores()[0])
                p.setOpacity(min(1.0, f * 5, (1 - f) * 5))
                colar(self._memo(("contorno",), lambda: pontilhar(self.arte.inteira, 0, cor)), 1)
                p.setOpacity(1.0)
        velha = self.imagem_velha(camada)
        if velha is not None:   # a que sai fica embaixo da que entra; pisca branco antes de se desfazer
            vx, vy, _ = self._canto(s, o, self.velha)
            colar(velha, canto=(vx, vy))
            if self._troca < PISCA_S:
                p.setOpacity(PISCA * math.sin(math.pi * self._troca / PISCA_S))
                colar(self._memo(("velha-branco-" + camada, self.nivel_velha()), lambda: branco(velha)),
                      canto=(vx, vy))
                p.setOpacity(1.0)
        if im is not None:
            colar(im)
            t = None if self._tcham is None else mono - self._tcham
            if t is not None and 0 <= t < CLARAO_S:
                p.setOpacity(1 - t / CLARAO_S)
                colar(branco(im))
                p.setOpacity(1.0)
        if camada == "frente":
            self._pintar_efeitos(p, x + self.arte.pivo[0] * k, y + self.arte.pivo[1] * k, k, mono)
        p.restore()

    def _pintar_efeitos(self, p: QPainter, x: int, y: int, k: int, mono: float) -> None:
        """Estrela, faíscas e estrelinhas, a partir do pivo em (x, y) do dispositivo."""
        def px(ax: int, ay: int, tam: int, cor: QColor) -> None:
            p.fillRect(QRect(x + ax * k, y + ay * k, tam * k, tam * k), cor)

        def estrela(cx: int, cy: int, f: float, tam: int, x_: bool) -> None:
            if 0 < f < 1:
                for dx, dy in estrela_px(round(tam * math.sin(math.pi * f)), x_):
                    px(cx + dx, cy + dy, 1, QColor(BRANCO if abs(dx) + abs(dy) < 3 else self._cores()[0]))

        for f in self._faiscas:
            e = f.em(mono)
            if e is not None:
                px(*e)
        f = _rampa(self._troca if self._troca is not None else self._pos, BRILHO)
        estrela(0, 0, f, 7, f >= 0.5)
        if self._tcham is not None:   # as estrelinhas do "tcham", uma depois da outra
            x0, y0, x1, y1 = self.arte.opaco
            for j, (ex, ey) in enumerate(((x0 + 3, y0 + 3), (x1 - 4, y0 + 8), (x0 + 6, (y0 + y1) // 2))):
                estrela(ex, ey, (mono - self._tcham - 0.1 - 0.12 * j) / 0.32, 4, False)


class _Camada:
    """Metade do assento como ``palco.Elemento``: ``atras`` entra antes dela, ``frente`` (o encosto e as
    faíscas), depois."""

    def __init__(self, assento: Assento, nome: str) -> None:
        self.assento, self.nome = assento, nome
        self.camada = "frente" if nome == "atras" else "cima"   # as camadas do palco
        self._versao = assento.versao
        self._antes: QRectF | None = None
        self._rects: list[QRectF] = []

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        prazo = self.assento.avancar(mono)
        agora = self.assento._caixa(self.nome)
        self._rects = [r for r in (self._antes, agora) if r is not None]
        if self._antes == agora:
            self._rects = self._rects[:1]
        self._antes = agora
        mudou = self._versao != self.assento.versao and bool(self._rects)
        self._versao = self.assento.versao
        return mudou, prazo

    def rects(self) -> list[QRectF]:
        return list(self._rects)

    def paint(self, p: QPainter, mono: float, sky) -> None:
        self.assento._pintar(p, self.nome, mono)


# ---------------------------------------------------------------- criação


def criar(ator, ponto: str = PONTO, **kw) -> Assento | None:
    """O assento do ator no ``ponto``; ``None`` se a geometria dele não tem o ponto (o palco antigo). Nasce
    mesmo sem arte: ``pedir(True)`` devolve ``False``."""
    return Assento(ator, ponto, **kw) if ponto in ator.geo.pontos else None


def inserir(elementos: list, assento: Assento | None) -> None:
    """Põe as duas camadas em ``elementos`` (a lista do ``condessa_pontos.criar``) na ordem do design §2.2:
    depois dos pets e antes do cenário fixo (o braseiro pinta por cima do encosto)."""
    if assento is None:
        return
    fixos = (pontos.Fogueira, pontos.Peca, pontos.LuzNela)
    i = next((i for i, e in enumerate(elementos) if isinstance(e, fixos)), len(elementos))
    elementos[i:i] = assento.camadas


__all__ = ["ALTURA_TAMPO", "ENTRAR_S", "PADRAO_DIR", "PONTO", "SUMIR_S", "TROCA_S", "Arte", "Assento",
           "carregar",
           "criar", "disponivel", "inserir", "procurar"]
