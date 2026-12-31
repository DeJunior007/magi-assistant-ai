"""Os enfeites por gênero no palco do santuário (o desenho; a regra e o mapa de vagas são o
``santuario_generos``).

``Gerente`` é quem a tela usa: ``pedir(id)`` (o jogo aberto; None = fechou) e ``passo(palco, pode, mono)``
a cada ``scene_tick``. ``pode``: o quarto padrão está à vista (nem cenário inteiro nem tema de jogo). A
pasta do gênero é lida numa thread (só ``QImage``); quando chega, os enfeites entram no palco um depois do
outro.

Cada ``Enfeite`` é um elemento do palco no plano do ambiente (``plano = "atras"`` → camada ``fundo``, antes
dela; ``"frente"`` → ``cima``, depois dela):

- **entra** em pontilhado (Bayer, na grade de 2 px), tocando a tag ``entrar`` se a folha tiver, e termina
  com o **tcham** (estrelinhas na cor da magia); **sai** tocando ``sair`` e some em pontilhado, com
  estrelinhas;
- **chega pela mão dela** (``enfeites_uso.Chegada``) quando ela está livre: o gerente pede, ela vai até
  perto e ele entra com o gesto; ocupada, dormindo, falando ou longe, ele entra sozinho, um depois do outro.
  ``ocupado_por`` (``"ela"``, ``"pet"``) diz quem está mexendo nele; ``tocar(tag, mono)`` toca a tag uma vez;
- fica no ``laco`` (ou ``parada``) e, **às vezes** (``[[enfeite.vez]]``), toca outra tag uma vez, num
  intervalo sorteado;
- a **luz**: o desenho recebe a luz do quarto (na GPU vai na camada dela, com a profundidade do shader: o
  que é mais perto, como a viga, tampa); o ``brilho`` (os mesmos quadros, só o que tem luz própria) e o
  halo da ``luz`` vão por cima, sem escurecer à noite (na GPU, na camada ``vivo``; ``paint_brilho``, como
  as bandeiras);
- na vaga ``ceu-alto``, passa de vez em quando pela ``rota``, recortado pelas aberturas do quarto (o alfa
  do ambiente).
"""

from __future__ import annotations

import logging
import math
import random
import threading
import zlib
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QRect, QRectF
from PySide6.QtGui import QColor, QImage, QPainter

from . import enfeites_niveis as en
from . import enfeites_uso as eu
from . import santuario_generos as sg
from . import santuario_pontos as sp
from .santuario_elementos import _BAYER, CEL, CORES_ESTRELA, ESTRELA, Folha

log = logging.getLogger(__name__)

SURGE_S = 0.6       # o pontilhado de entrar e de sair (mais lento que o dos elementos: é para ser visto)
TCHAM_S = 0.5
PASSO_ENTRE_S = 0.35  # um enfeite depois do outro
N_ESTRELAS = 6
CELULA_VOO = 2      # px QHD: o que passa no céu anda em células inteiras
FPS_VOO = 24.0
CHEGADA_TICK_S = 0.1  # esperando a mão dela: de quanto em quanto o gerente olha
LACO_MIN_S = 0.2    # o passo do laço (5 quadros/s), no relógio comum: todos trocam de quadro no mesmo tick
ARGB = QImage.Format.Format_ARGB32_Premultiplied


def _nivel_noite_padrao() -> float:
    return 0.0


# ---------------------------------------------------------------- a peça pronta (feita na thread)


@dataclass
class Peca:
    d: sg.DefEnfeite
    folha: Folha
    caixa: tuple[int, int, int, int]
    brilho: Folha | None = None
    luz: tuple[QImage, QRect] | None = None
    mascara: tuple[QImage, QRect] | None = None   # (céu) onde o quarto é aberto: alfa 255


#: o halo da ``luz``: força no centro e a queda (``(1 − d)^QUEDA``, d = distância / raio)
HALO_FORCA = 0.95
HALO_QUEDA = 1.8


def _halo(x: int, y: int, raio: int, cor: str) -> tuple[QImage, QRect]:
    """O halo da ``luz``, liso (sem os anéis pontilhados do ``mapa_luz`` das lâmpadas dos temas, que de noite
    viravam um disco de xadrez) e que só soma: alfa zero. No quarto, em ``Screen``, dá na mesma; na camada
    ``vivo`` da GPU (que vai por cima com ``cor·(1−a) + rgb``) o alfa cheio escurecia o quadrado inteiro."""
    rect = QRect(x - raio, y - raio, 2 * raio, 2 * raio)
    gx, gy = np.meshgrid(rect.x() + np.arange(rect.width()) + 0.5, rect.y() + np.arange(rect.height()) + 0.5)
    d = np.hypot(gx - x, gy - y) / raio
    forca = HALO_FORCA * np.clip(1.0 - d, 0.0, 1.0) ** HALO_QUEDA
    c = QColor(cor)
    a = np.zeros((rect.height(), rect.width(), 4), np.uint8)   # BGRA na memória; o alfa fica 0
    a[..., :3] = (forca[..., None] * np.array([c.blue(), c.green(), c.red()])).round().astype(np.uint8)
    img = QImage(a.data, rect.width(), rect.height(), rect.width() * 4,
                 QImage.Format.Format_ARGB32_Premultiplied).copy()
    return img, rect


def preparar(enf: sg.Enfeites, ambiente: QImage | None = None) -> list[Peca]:
    """As peças de ``enf`` prontas para o palco (só ``QImage``: serve fora da linha do desenho). Uma folha
    ruim só tira aquele enfeite. ``ambiente``: o ambiente do quarto em px QHD (o céu precisa: recorta pelas
    aberturas); sem ele, o enfeite do céu fica de fora."""
    out = []
    for d in enf.defs:
        try:
            f = Folha(d.folha)
        except (OSError, ValueError, KeyError, TypeError) as e:
            log.warning("enfeites: %s/%s sem folha (%s)", enf.id, d.nome, e)
            continue
        if "laco" not in f.tags and "parada" not in f.tags:
            log.warning("enfeites: %s/%s: a folha não tem a tag laco (nem parada)", enf.id, d.nome)
            continue
        w, h = f.tamanho()
        vaga = sg.VAGAS[d.vaga]
        caixa = d.caixa or sg.caixa_na_vaga(vaga, w, h)
        if not d.ceu and not sg.dentro(caixa, vaga):
            log.warning("enfeites: %s/%s: %d×%d não cabe na vaga %s", enf.id, d.nome, w, h, d.vaga)
            continue
        brilho = None
        if d.brilho is not None:
            try:
                brilho = Folha(d.brilho)
                if len(brilho.quadros) != len(f.quadros):
                    raise ValueError(f"{len(brilho.quadros)} quadros; a folha tem {len(f.quadros)}")
            except (OSError, ValueError, KeyError, TypeError) as e:
                log.warning("enfeites: %s/%s: brilho fora (%s)", enf.id, d.nome, e)
                brilho = None
        lz = _halo(d.luz.x, d.luz.y, d.luz.raio, d.luz.cor) if d.luz is not None else None
        mascara = None
        if d.ceu:
            if ambiente is None or ambiente.isNull():
                log.warning("enfeites: %s/%s: sem o ambiente para recortar o céu", enf.id, d.nome)
                continue
            mascara = mascara_ceu(ambiente, vaga.caixa)
        out.append(Peca(d, f, caixa, brilho, lz, mascara))
    return out


def mascara_ceu(ambiente: QImage, caixa: tuple[int, int, int, int]) -> tuple[QImage, QRect]:
    """Onde o quarto é aberto (alfa do ambiente < 128) dentro de ``caixa`` (px QHD): branco opaco."""
    r = QRect(*caixa).intersected(QRect(0, 0, ambiente.width(), ambiente.height()))
    img = ambiente.copy(r).convertToFormat(QImage.Format.Format_ARGB32)
    a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine() // 4, 4)
    a = a[:, : img.width(), 3]
    aberto = np.where(a < 128, np.uint32(0xFFFFFFFF), np.uint32(0))
    m = QImage(np.ascontiguousarray(aberto).data, img.width(), img.height(), img.width() * 4,
               QImage.Format.Format_ARGB32).convertToFormat(ARGB)
    return m.copy(), r


# ---------------------------------------------------------------- um enfeite no palco


class Enfeite:
    plano = "ambiente"

    def __init__(self, peca: Peca, mono: float, atraso: float = 0.0, noite=_nivel_noite_padrao,
                 surgir: bool = True, rng: random.Random | None = None,
                 cresce: en.Crescimento | None = None) -> None:
        self.p, self.d = peca, peca.d
        self.cresce = cresce   # (T10) o nível à vista e quando subir; None: não cresce
        self.nome = f"enfeite:{self.d.nome}"
        self.camada = "cima" if self.d.plano == "frente" else "fundo"
        self.na_frente = self.d.plano == "frente"  # na GPU, o corrimão não passa por cima dele
        self.noite = noite
        self.rng = rng or random.Random(zlib.crc32(self.d.nome.encode()))
        self.inicio = mono + atraso                    # quando começa a surgir
        self._surge_ate = self.inicio + (SURGE_S if surgir else 0.0)
        tags = peca.folha.tags
        self._entrar = tags.get("entrar") if surgir else None
        self._laco = self._repouso()
        self._laco_t0 = self.inicio + (self._dur(self._entrar) if self._entrar else 0.0)
        self.tcham: float | None = None
        self._tcham_em = max(self._surge_ate, self._laco_t0) if surgir else None
        self.saida: float | None = None                 # quando começou a sair
        self._nunca = False
        self._sair = tags.get("sair")
        self.removido = False
        self.palco = None
        self._vez: tuple[str, float] | None = None      # (tag, início) tocando agora
        self.ocupado_por: str | None = None             # "ela" | "pet": com alguém nele, o "às vezes" espera
        #: (``subidas.bolso``) mono → quanto dele está no lugar (0 = no bolso dela); None: acabou
        self.bolso: Callable[[float], float | None] | None = None
        self._prox = {v.tag: self._laco_t0 + self.rng.uniform(*v.intervalo)
                      for v in self.d.vezes if v.tag in tags}
        for v in self.d.vezes:
            if v.tag not in tags:
                log.info("enfeites: %s: a folha não tem a tag %r (vez)", self.d.nome, v.tag)
        # céu: as passagens
        self._voo: float | None = None                  # início da passagem de agora
        self._prox_voo = self.inicio + self.d.primeira if self.d.ceu else math.inf
        self._comp = self._comprimento() if self.d.ceu else 0.0
        self._visto: tuple | None = None
        self._antes: QRect | None = None

    # ---- tempo

    @property
    def nivel(self) -> int | None:
        return self.cresce.nivel if self.cresce is not None else None

    def _repouso(self) -> list[int]:
        tags = self.p.folha.tags
        if self.cresce is not None:
            return tags[en.tag_repouso(self.cresce.nivel)]
        return tags.get("laco") or tags.get("parada") or [0]

    def _dur(self, tag) -> float:
        return sum(self.p.folha.duracoes[i] for i in tag) if tag else 0.0

    def _na_tag(self, tag, t: float) -> tuple[int, float]:
        """(quadro, s até trocar) da ``tag`` (tocada uma vez) ``t`` s depois de começar."""
        durs = [self.p.folha.duracoes[i] for i in tag]
        acc = 0.0
        for k, dur in enumerate(durs):
            if t < acc + dur:
                return tag[k], acc + dur - t
            acc += dur
        return tag[-1], math.inf

    def sumir(self, mono: float, atraso: float = 0.0) -> None:
        """O gênero saiu: toca ``sair`` (se houver) e some em pontilhado."""
        if self.saida is None:
            self._nunca = mono < self.inicio   # nem começou a aparecer: sai sem animação nenhuma
            self.saida = max(mono + atraso, self.inicio)

    @property
    def _fim_sair(self) -> float:
        return (self.saida or 0.0) + self._dur(self._sair) + SURGE_S

    def guardar(self, bolso: Callable[[float], float | None]) -> None:
        """Ela o leva na subida: até ``bolso`` devolver ``None`` ninguém mexe nele."""
        self.bolso, self.ocupado_por = bolso, "ela"

    def _no_bolso(self, mono: float) -> float | None:
        if self.bolso is None:
            return None
        try:
            f = self.bolso(mono)
        except Exception:  # noqa: BLE001 - na dúvida, ele volta para o lugar
            log.exception("enfeites: %s: o bolso falhou", self.d.nome)
            f = None
        if f is None:
            self.bolso = self.ocupado_por = None
        return f

    def agora(self, mono: float) -> QImage:
        """O quadro de agora, no tamanho da ``caixa``."""
        return self.p.folha.quadros[self._estado(mono)[0]]

    def _estado(self, mono: float) -> tuple[int, float, float | None]:
        """(quadro, s até o próximo quadro, fase do pontilhado 0…1 ou None = inteiro)."""
        q, resto, fase = self._estado_no_lugar(mono)
        f = self._no_bolso(mono)
        if f is None or f >= 1:
            return q, resto, fase
        return q, min(resto, 1 / 30), f if fase is None else min(f, fase)

    def _estado_no_lugar(self, mono: float) -> tuple[int, float, float | None]:
        if self.saida is not None and mono >= self.saida:
            t = mono - self.saida
            if self._sair and t < self._dur(self._sair):
                q, resto = self._na_tag(self._sair, t)
                return q, resto, None
            u = (t - self._dur(self._sair)) / SURGE_S
            q = self._sair[-1] if self._sair else self._laco_quadro(mono)[0]
            return q, 1 / 30, max(0.0, 1 - u)
        if mono < self.inicio:
            return self._laco[0], self.inicio - mono, 0.0
        fase = None if mono >= self._surge_ate else (mono - self.inicio) / SURGE_S
        if self._entrar and mono < self._laco_t0:
            q, resto = self._na_tag(self._entrar, mono - self.inicio)
            return q, min(resto, 1 / 30 if fase is not None else resto), fase
        q, resto = self._laco_quadro(mono)
        if fase is not None:
            resto = min(resto, 1 / 30)
        return q, resto, fase

    def no_lugar(self, mono: float) -> bool:
        """Já entrou inteiro, não está saindo e não é o que passa no céu."""
        return not (self.d.ceu or self.removido or self.saida is not None or self.bolso is not None
                    or mono < max(self._surge_ate, self._laco_t0))

    def tocar(self, tag: str, mono: float) -> bool:
        """Toca uma vez a ``tag`` da folha. ``False`` se ela não existe, se ele não está parado no lugar
        (entrando, saindo, no céu) ou se ainda toca outra."""
        tag = en.tag_no_nivel(tag, self.nivel, self.p.folha.tags)
        seq = self.p.folha.tags.get(tag)
        if not seq or not self.no_lugar(mono):
            return False
        if self._vez is not None:
            self._laco_quadro(mono)   # fecha a que já acabou
            if self._vez is not None:
                return False
        self._vez = (tag, mono)
        return True

    def _adiar(self, tag: str, mono: float) -> None:
        v = next((v for v in self.d.vezes if tag in (
            v.tag, en.tag_no_nivel(v.tag, self.nivel, self.p.folha.tags))), None)
        if v is not None:   # uma tag tocada por alguém pode não estar no "às vezes"
            self._prox[v.tag] = mono + self.rng.uniform(*v.intervalo)

    def _laco_quadro(self, mono: float) -> tuple[int, float]:
        if self._vez is not None:
            tag, t0 = self._vez
            seq = self.p.folha.tags[tag]
            if mono - t0 < self._dur(seq):
                return self._na_tag(seq, mono - t0)
            self._adiar(tag, t0 + self._dur(seq))
            if self.cresce is not None and tag == en.tag_sobe(self.cresce.nivel):
                self.cresce.subiu()
                self._laco = self._repouso()
            self._vez = None
        if self.saida is None:
            if self.cresce is not None and self.cresce.falta():
                self._vez = (en.tag_sobe(self.cresce.nivel), mono)
                return self._laco_quadro(mono)
            for tag, quando in sorted(self._prox.items(), key=lambda kv: kv[1]):
                if mono >= quando and self.ocupado_por is not None:
                    self._adiar(tag, mono)
                elif mono >= quando:
                    self._vez = (en.tag_no_nivel(tag, self.nivel, self.p.folha.tags), mono)
                    return self._laco_quadro(mono)
        if len(self._laco) == 1:
            return self._laco[0], math.inf
        return self._na_laco(mono)

    def _na_laco(self, mono: float) -> tuple[int, float]:
        """(quadro, s até trocar) do laço no relógio comum: cada quadro dura um número inteiro de passos de
        ``LACO_MIN_S`` contados do mono 0, e os enfeites trocam juntos (7 no quarto: 5 ticks/s, não 35)."""
        passos = [max(1, round(self.p.folha.duracoes[i] / LACO_MIN_S)) for i in self._laco]
        k = math.floor(mono / LACO_MIN_S + 1e-6)
        r = k % sum(passos)
        for q, n in zip(self._laco, passos, strict=True):
            if r < n:
                return q, max(1e-3, (k + n - r) * LACO_MIN_S - mono)
            r -= n
        return self._laco[-1], math.inf

    # ---- o céu

    def _comprimento(self) -> float:
        r = self.d.rota
        return sum(math.dist(a, b) for a, b in zip(r, r[1:], strict=False))

    def _no_voo(self, mono: float) -> tuple[int, int] | None:
        """O centro de agora (px QHD, em células inteiras), ou None (fora da passagem)."""
        if not self.d.ceu or self.removido:
            return None
        if self._voo is None and mono >= self._prox_voo and self.saida is None:
            self._voo = self._prox_voo
        if self._voo is None:
            return None
        dist = (mono - self._voo) * self.d.velocidade
        if dist >= self._comp:
            self._prox_voo = mono + self.rng.uniform(*self.d.intervalo)
            self._voo = None
            return None
        r = self.d.rota
        for a, b in zip(r, r[1:], strict=False):
            seg = math.dist(a, b)
            if dist <= seg:
                u = dist / max(seg, 1e-6)
                x, y = a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u
                c = CELULA_VOO
                return round(x / c) * c, round(y / c) * c
            dist -= seg
        return r[-1]

    def caixa(self, mono: float) -> QRect | None:
        """Onde ele está agora (px QHD); None: não aparece (o céu fora da passagem)."""
        if not self.d.ceu:
            return QRect(*self.p.caixa)
        c = self._no_voo(mono)
        if c is None:
            return None
        w, h = self.p.folha.tamanho()
        return QRect(c[0] - w // 2, c[1] - h // 2, w, h)

    # ---- palco.Elemento

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        if self.saida is not None and (self._nunca or mono >= self._fim_sair):
            self.removido = True
            els = getattr(self.palco, "elementos", None)
            if els is not None and self in els:
                els.remove(self)
            return True, mono + 1.0
        q, resto, fase = self._estado(mono)
        if self._tcham_em is not None and mono >= self._tcham_em and self.saida is None:
            self.tcham, self._tcham_em = self._tcham_em, None
        k = self._k_tcham(mono)
        cx = self.caixa(mono)
        if cx is None:   # o do céu fora da passagem: nada a mostrar, nada a repintar até a próxima
            q, resto, fase, k = None, math.inf, None, None
        pos = None if cx is None else (cx.x(), cx.y())
        visto = (q, None if fase is None else round(fase * 16), k, pos, self._k_saida(mono))
        mudou = visto != self._visto
        self._visto = visto
        prazo = mono + resto
        if fase is not None or k is not None or self._k_saida(mono) is not None:
            prazo = min(prazo, mono + 1 / 30)
        if self._tcham_em is not None:
            prazo = min(prazo, self._tcham_em)
        if self._prox and self._vez is None and self.saida is None:
            prazo = min(prazo, min(self._prox.values()))
        if self.cresce is not None and self._vez is None and self.saida is None:
            prazo = min(prazo, mono + max(1.0, self.cresce.daqui_a()))   # a conta anda a 1 Hz
        if self.d.ceu:
            prazo = min(prazo, mono + 1 / FPS_VOO if self._voo is not None else self._prox_voo)
        if self.saida is not None:
            prazo = min(prazo, max(mono, self.saida) + (1 / 30 if mono >= self.saida else 0.0))
        if mono < self.inicio:
            prazo = min(prazo, self.inicio)
        if mudou and self.d.ceu:
            self._antes, self._agora = getattr(self, "_agora", None), cx
        return mudou, max(prazo, mono + 1 / 60)

    def _k_tcham(self, mono: float) -> int | None:
        if self.tcham is None:
            return None
        if mono - self.tcham >= TCHAM_S:
            self.tcham = None
            return None
        return int((mono - self.tcham) / 0.06)

    def _k_saida(self, mono: float) -> int | None:
        """As estrelinhas de quando ele começa a sair."""
        if self.saida is None or mono < self.saida or mono - self.saida >= TCHAM_S:
            return None
        return int((mono - self.saida) / 0.06)

    def _area(self) -> QRect:
        x, y, w, h = self.p.caixa
        if self.d.ceu:
            r = QRect(*sg.VAGAS["ceu-alto"].caixa)
            fw, fh = self.p.folha.tamanho()
            return r.adjusted(-fw, -fh, fw, fh)
        m = max(12, w // 3)
        r = QRect(x - m, y - m, w + 2 * m, h + 2 * m)
        if self.p.luz is not None:
            r = r.united(self.p.luz[1])
        return r

    def rects(self) -> list[QRectF]:
        if self.d.ceu:   # só onde estava e onde está (a passagem não repinta o céu inteiro)
            r = QRect()
            for q in (self._antes, getattr(self, "_agora", None)):
                if q is not None:
                    r = r.united(q.adjusted(-4, -4, 4, 4))
            if r.isEmpty():
                return []
        else:
            r = self._area()
        return [QRectF(sp.base(r.x()), sp.base(r.y()), sp.base(r.width()), sp.base(r.height()))]

    # ---- desenho

    @staticmethod
    def _pontilhado(img: QImage, fase: float) -> QImage:
        img = img.convertToFormat(ARGB)
        a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine() // 4, 4)
        a = a[:, : img.width()].copy()
        h, w = a.shape[:2]
        b = np.tile(_BAYER, (h // (4 * CEL) + 1, w // (4 * CEL) + 1)).repeat(CEL, 0).repeat(CEL, 1)[:h, :w]
        a[b >= fase] = 0
        return QImage(np.ascontiguousarray(a).data, w, h, w * 4, ARGB).copy()

    def _recortar_ceu(self, img: QImage, r: QRect) -> QImage:
        m, mr = self.p.mascara
        out = QImage(img.size(), ARGB)
        out.fill(0)
        q = QPainter(out)
        q.drawImage(0, 0, img)
        q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        fora = QImage(img.size(), ARGB)
        fora.fill(0)
        q2 = QPainter(fora)
        q2.drawImage(mr.topLeft() - r.topLeft(), m)
        q2.end()
        q.drawImage(0, 0, fora)
        q.end()
        return out

    def _imagem(self, folha: Folha, q: int, fase: float | None, r: QRect) -> QImage:
        img = folha.quadros[q]
        if fase is not None:
            img = self._pontilhado(img, fase)
        if self.d.ceu and self.p.mascara is not None:
            img = self._recortar_ceu(img, r)
        return img

    def paint(self, p: QPainter, mono: float, sky, brilho: bool = True) -> None:
        """``brilho=False`` (GPU): só o desenho, que recebe a luz do quarto; o resto, no ``paint_brilho``."""
        if self.removido or mono < self.inicio:
            return
        r = self.caixa(mono)
        if r is None:
            return
        q, _resto, fase = self._estado(mono)
        if fase is not None and fase <= 0:
            return
        p.save()
        p.scale(sp.BASE_K, sp.BASE_K)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.drawImage(r, self._imagem(self.p.folha, q, fase, r))
        p.restore()
        if brilho:
            self.paint_brilho(p, mono)

    def paint_brilho(self, p: QPainter, mono: float) -> None:
        """O que tem luz própria (o ``brilho`` e o halo da ``luz``) e as estrelinhas: não escurece à noite."""
        if self.removido or mono < self.inicio:
            return
        r = self.caixa(mono)
        q, _resto, fase = self._estado(mono)
        p.save()
        p.scale(sp.BASE_K, sp.BASE_K)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        k = 1.0 if fase is None else max(0.0, fase)
        if r is not None and k > 0:
            if self.p.brilho is not None:
                p.drawImage(r, self._imagem(self.p.brilho, q, fase, r))
            if self.p.luz is not None and not self.d.ceu:
                from . import santuario_luz as luz

                try:
                    noite = float(self.noite())
                except Exception:  # noqa: BLE001 - na dúvida, de dia
                    noite = 0.0
                li, lr = self.p.luz
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
                p.setOpacity(luz.BRILHO_TEMA * k * (0.35 + 0.65 * min(1.0, max(0.0, noite))))
                p.drawImage(lr.topLeft(), li)
                p.setOpacity(1.0)
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        kt, ks = self._k_tcham(mono), self._k_saida(mono)
        if not self.d.ceu and (kt is not None or ks is not None):
            self._estrelas(p, kt if kt is not None else ks)
        p.restore()

    def _estrelas(self, p: QPainter, k: int) -> None:
        x, y, w, h = self.d.caixa_no_nivel(self.p.caixa, self.nivel)
        cx, cy = x + w / 2, y + h / 2
        rnd = random.Random(zlib.crc32(self.d.nome.encode()))
        for i in range(N_ESTRELAS):
            ang = 2 * math.pi * i / N_ESTRELAS + rnd.uniform(-0.3, 0.3)
            rr = rnd.uniform(0.7, 1.0)
            ex = round(cx + (w / 2 + 8) * rr * math.cos(ang))
            ey = round(cy + (h / 2 + 8) * rr * math.sin(ang))
            j = k - i % 3
            if 0 <= j < len(ESTRELA):
                a, c = ESTRELA[j] * CEL, QColor(CORES_ESTRELA[i % 3])
                p.fillRect(QRect(ex - a, ey, 2 * a + CEL, CEL), c)
                p.fillRect(QRect(ex, ey - a, CEL, 2 * a + CEL), c)

    def __repr__(self) -> str:
        return f"Enfeite({self.d.nome})"


# ---------------------------------------------------------------- o gerente (a tela usa)


class Gerente:
    """O id pedido (o jogo aberto) → os enfeites no palco. ``passo`` a cada ``scene_tick``."""

    def __init__(self, raiz=None, ambiente=None, sincrono: bool = False) -> None:
        self.raiz = raiz            # a pasta ``generos`` (testes); None = ``sg.pasta_generos()``
        self._ambiente = ambiente   # () -> QImage px QHD; None = o do quarto de agora
        self.sincrono = sincrono
        self.tempo: en.TempoDeJogo | None = None   # (T10) a conta do tempo de jogo; None: nada cresce
        self.pedido: str | None = None
        self.mostrando: str | None = None
        self.elementos: list[Enfeite] = []
        self._carga: tuple[str, threading.Event, list] | None = None   # (id, pronta, [peças])
        self._cache: tuple[str, list[Peca]] | None = None
        self.convivio = eu.Convivio(lambda: self.elementos)   # ela usa os enfeites (o diretor sorteia)
        self._chegada: eu.Chegada | None = None               # os que esperam a mão dela

    def pedir(self, id_: str | None) -> None:
        if id_ != self.pedido:
            log.info("enfeites: %s → %s", self.pedido, id_)
        self.pedido = id_

    def _amb(self) -> QImage | None:
        if self._ambiente is not None:
            return self._ambiente()
        from . import santuario

        return santuario._compor("ambiente", santuario.montagem(), santuario.hora())

    def _carregar(self, id_: str, pronta: threading.Event, saida: list) -> None:
        try:
            enf = sg.ler(id_, self.raiz)
            if enf is not None and enf.defs:
                saida.extend(preparar(enf, self._amb() if any(d.ceu for d in enf.defs) else None))
        except Exception:  # noqa: BLE001 - arte ruim não derruba o HUD
            log.exception("enfeites: %s não carregou", id_)
        finally:
            pronta.set()

    def _sumir(self, mono: float) -> None:
        for n, e in enumerate(reversed(self.elementos)):
            e.sumir(mono, n * PASSO_ENTRE_S * 0.6)
        self.elementos = []
        self._chegada = None   # quem ainda esperava a mão dela nem aparece
        self.mostrando = None

    def passo(self, palco, pode: bool, mono: float, noite=_nivel_noite_padrao, surgir: bool = True) -> float:
        """Põe e tira os enfeites do palco. ``pode``: o quarto padrão à vista. Devolve o próximo prazo."""
        alvo = self.pedido if pode else None
        dela = getattr(getattr(palco, "ator", None), "diretor", None)
        if not hasattr(dela, "pode_receber"):
            dela = None
        elif dela.enfeites is not self.convivio:
            dela.enfeites = self.convivio
        if alvo != self.mostrando and self.mostrando is not None:
            self._sumir(mono)
        if alvo is None:
            self._carga = None
            return math.inf
        if alvo == self.mostrando:
            return self._chegando(palco, mono, dela, noite) if self._chegada is not None else math.inf
        if self._cache is not None and self._cache[0] == alvo:
            pecas = self._cache[1]
        else:
            if self._carga is None or self._carga[0] != alvo:
                self._carga = (alvo, threading.Event(), [])
                if self.sincrono:
                    self._carregar(*self._carga)
                else:
                    threading.Thread(target=self._carregar, args=self._carga, name="santuario-enfeites",
                                     daemon=True).start()
            if not self._carga[1].is_set():
                return mono + 0.1
            pecas = list(self._carga[2])
            self._cache, self._carga = (alvo, pecas), None
        self.mostrando = alvo
        self.elementos = []
        if not pecas:
            log.info("enfeites: %s sem nada para mostrar", alvo)
        chegada = eu.Chegada([(pc, pc.d.vaga) for pc in pecas], mono)
        if surgir and pecas and chegada.comecar(dela):
            log.info("enfeites: %s chega pela mão dela", alvo)
            self._chegada = chegada
            return self._chegando(palco, mono, dela, noite)
        self._por(palco, [self._enfeite(pc, mono, n * PASSO_ENTRE_S, noite, surgir)
                          for n, pc in enumerate(pecas)])
        return mono

    def _enfeite(self, pc: Peca, mono: float, atraso: float, noite, surgir: bool = True) -> Enfeite:
        cresce = en.crescimento(self.tempo, self.mostrando, pc.d.niveis, pc.folha.tags)
        return Enfeite(pc, mono, atraso, noite, surgir, cresce=cresce)

    def _chegando(self, palco, mono: float, dela, noite) -> float:
        n, novos = 0, []
        for pc, atraso in self._chegada.passo(mono, dela):
            if atraso is None:   # sozinho: um depois do outro
                atraso, n = n * PASSO_ENTRE_S, n + 1
            novos.append(self._enfeite(pc, mono, atraso, noite))
        self._por(palco, novos)
        if self._chegada.acabou:
            self._chegada = None
        return mono + CHEGADA_TICK_S if self._chegada is not None else mono

    def _por(self, palco, novos: list[Enfeite]) -> None:
        for e in novos:
            e.palco = palco
        palco.elementos[:0] = [e for e in novos if e.camada == "fundo"]   # atrás dos pets e das bandeiras
        palco.elementos += [e for e in novos if e.camada != "fundo"]
        self.elementos = self.elementos + novos


__all__ = ["Enfeite", "Gerente", "Peca", "mascara_ceu", "preparar"]
