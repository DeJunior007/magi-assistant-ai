"""A troca de tema do santuário com a tela aberta: animada, nunca seca (SDD ``santuario-pecas``, design
§12.4).

É a **magia da Condessa** (D10, aprovada em 2026-12-02): sai dela e se espalha.

1. uma thread resolve a config (hash dos arquivos) e monta as camadas que mudam, no tamanho da tela
(``QImage``);
2. a tela passa a pintar cópias das camadas de agora (``santuario._EM_TROCA``), e cada passo cola nelas os
   blocos da vez (40 px QHD, em anéis a partir da ``origem``, o peito dela, com a borda sorteada por
   semente fixa). Os recortes da
   frente de cima e do braseiro trocam junto;
3. os blocos recém-trocados ficam acesos (``brilho``); depois do último vem o **tcham**: um clarão curto e
   estrelas de pixel (``estrelas``), só onde a camada que mudou aparece;
4. no fim, ``santuario.definir_montagem`` com a montagem nova.

A mudança de hora usa o mesmo caminho: ``suave`` troca de uma vez (um degrau pequeno da luz, sem magia).

Quem manda é a tela: ``avancar(mono)`` a cada ``scene_tick`` devolve os retângulos (dispositivo) a repintar.
Só ``QImage`` fora da linha do desenho; os ``QPixmap`` são feitos aqui, na dela.
"""

from __future__ import annotations

import logging
import math
import random
import threading

import numpy as np
from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap

from . import santuario
from . import santuario_pecas as pecas

log = logging.getLogger(__name__)

COLUNAS, LINHAS = 64, 36  # blocos de 40 px QHD
PASSO_S = 0.05
ABRE = 5  # passos só dela: as estrelas em volta antes de a magia sair
VARREDURA = 24  # passos até o bloco mais longe
SORTEIO = 4  # blocos de borda irregular
BRILHO = (150, 105, 60, 28)  # alfa do bloco aceso, por passos desde que trocou
COR_BRILHO = "#e9b8ff"
CLARAO = (64, 46, 30, 16)  # alfa do clarão do tcham, por passo
TCHAM = 12  # passos do tcham
ESTRELA = (1, 2, 4, 5, 4, 3, 2, 1)  # o braço da estrela, em células, por passo
N_ESTRELAS = 22
CORES_ESTRELA = ("#ffffff", "#ffd6f4", "#c9a8ff")
#: camada do tema → o que ela repinta na tela (``santuario.imagens``)
PINTA = {"fundo": "ceu", "cenario": "ambiente", "graficos": "molduras"}
_N_VARREDURA = ABRE + VARREDURA


def mascara(img: QImage, inverso: bool = False, borda: int = 0) -> set[tuple[int, int]]:
    """Os blocos (coluna, linha) em que ``img`` é mais opaca que transparente (``inverso``: o contrário)."""
    if borda:
        img = img.copy(borda, 0, img.width() - 2 * borda, img.height())
    p = img.scaled(
        COLUNAS, LINHAS, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
    )
    return {
        (c, j)
        for j in range(LINHAS)
        for c in range(COLUNAS)
        if (p.pixelColor(c, j).alpha() >= 128) != inverso
    }


class Troca:
    """Uma troca em andamento. ``frentes_de(montagem, tamanho)`` dá os recortes completos de agora (os do
    tema ou os
    arquivos de hoje); a tela a fornece."""

    def __init__(
        self,
        cfg: pecas.ConfigPecas | None,
        tamanho: QSize,
        frentes_de,
        pastas=None,
        sincrona: bool = False,
        origem: tuple[float, float] = (0.5, 0.6),
        hora=None,
        suave: bool = False,
        final: str | None = None,
        ator=None,
        escala=None,
    ) -> None:
        self.cfg, self.tam, self._pastas = (
            cfg,
            QSize(tamanho),
            pastas,
        )  # cfg None: a montagem de agora, outra hora
        self.hora_de, self.hora, self.suave = santuario.hora(), hora or santuario.hora(), suave
        self.origem = origem  # fração da tela
        self._frentes_de = frentes_de
        self.de, self.para = santuario.montagem(), None
        self.camadas: tuple[str, ...] = ()
        self._imgs: dict[str, QImage] = {}
        self._masc: dict[str, set] = {}
        self.pronta = threading.Event()
        self.erro = False
        self.passo = -1  # −1: ainda carregando
        self.fim = False
        self.frentes: dict[str, tuple[QImage, QRect]] | None = None  # em obras
        self._novas: dict[str, QPixmap] = {}
        self._frentes_novas: dict[str, tuple[QImage, QRect]] = {}
        self._t0 = 0.0
        rnd = random.Random(7)
        ox, oy = origem[0] * COLUNAS, origem[1] * LINHAS
        longe = max(math.hypot(x - ox, y - oy) for x in (0, COLUNAS) for y in (0, LINHAS)) + SORTEIO
        self._quando = {
            (c, j): ABRE
            + min(
                VARREDURA,
                int((math.hypot(c + 0.5 - ox, j + 0.5 - oy) + rnd.uniform(0, SORTEIO)) / longe * VARREDURA)
                + 1,
            )
            for c in range(COLUNAS)
            for j in range(LINHAS)
        }
        self._passos = np.array([[self._quando[c, j] for c in range(COLUNAS)] for j in range(LINHAS)])
        self._mapas: dict[tuple, np.ndarray] = {}
        self.refazer: list[QRect] | None = None  # o que mudou no fundo em cache; None = tudo o que ficou sujo
        self.final = None  # de ``santuario_finais``; sem ele, o clarão com as estrelas
        if final and not suave:
            from . import santuario_finais

            self.final = santuario_finais.criar(final, self, ator, escala)
        self.tcham = self.final.passos if self.final else TCHAM
        if sincrona:
            self._carregar()
        else:
            threading.Thread(target=self._carregar, name="santuario-tema", daemon=True).start()

    # -------------------------------------------------------- fora da linha do desenho

    def _carregar(self) -> None:
        try:
            para = self.de if self.cfg is None else pecas.resolver(self.cfg, self._pastas)
            mudam = tuple(
                c
                for c in pecas.CAMADAS
                if para.da_camada(c) != self.de.da_camada(c)
                or santuario.chave_tema(PINTA[c], para, self.hora)
                != santuario.chave_tema(PINTA[c], self.de, self.hora_de)
            )
            nomes = tuple(PINTA[c] for c in mudam)
            self._imgs = santuario.imagens(nomes, para, self.tam, self.hora)
            self.camadas, self.para = mudam, para
            if self.suave:
                return
            b = santuario.borda_ambiente(self.tam.width())
            if "fundo" in mudam:  # o céu só aparece nas aberturas
                amb = (
                    self._imgs.get("ambiente")
                    or santuario.imagens(("ambiente",), para, self.tam, self.hora)["ambiente"]
                )
                self._masc["fundo"] = mascara(amb, inverso=True, borda=b)
            if "cenario" in mudam:
                self._masc["cenario"] = mascara(self._imgs["ambiente"], borda=b)
            if "graficos" in mudam:
                self._masc["graficos"] = mascara(self._imgs["molduras"])
            if self.final:
                self.final.carregar()
        except Exception:  # noqa: BLE001 - arte ruim não derruba o HUD: fica o tema de agora
            log.exception("santuário: a troca de tema falhou; fica o de agora")
            self.erro = True
        finally:
            self.pronta.set()

    # -------------------------------------------------------- na linha do desenho

    @property
    def aparece(self) -> bool:
        """A magia vai para a tela (já carregou e há o que trocar): a luz na GPU sai da frente dela."""
        return self.pronta.is_set() and not self.suave and not self.erro and bool(self.camadas)

    def prazo(self, mono: float) -> float:
        if self.fim:
            return float("inf")
        return mono + PASSO_S if self.passo < 0 else max(mono, self._t0 + (self.passo + 1) * PASSO_S)

    def avancar(self, mono: float) -> list[QRect]:
        """Um passo, se está na hora: os retângulos (dispositivo) que mudaram."""
        if self.fim or not self.pronta.is_set():
            return []
        if self.passo < 0:
            if self.erro or not self.camadas:
                self.fim = True
                if not self.erro:
                    santuario.definir_hora(self.hora)
                return []
            if self.suave:
                self._novas = {n: QPixmap.fromImage(i) for n, i in self._imgs.items()}
                santuario.frentes(self.para, self.tam, self._imgs.get("ambiente"), self.hora)
                self._terminar()
                return [QRect(0, 0, self.tam.width(), self.tam.height())]
            self._comecar()
            self._t0 = mono
        alvo = int((mono - self._t0) / PASSO_S + 1e-6)
        if alvo <= self.passo:
            return []
        antes, self.passo = self.passo, alvo
        tela = QRect(0, 0, self.tam.width(), self.tam.height())
        ultimo = _N_VARREDURA + len(BRILHO) - 1
        self.refazer = None
        if antes < ultimo:
            self._colar([b for b, q in self._quando.items() if antes < q <= alvo])
        if self.final and alvo < ultimo + self.tcham:  # depois dos blocos: o final pinta por cima deles
            mudou = self.final.avancar(alvo - ultimo)
            if antes >= ultimo:
                self.refazer = mudou
        if alvo >= ultimo + self.tcham:
            self._terminar()
            return [tela]
        if alvo >= ultimo:
            return [self.final.sujo() if self.final and antes >= ultimo else tela]
        sujos = [b for b, q in self._quando.items() if antes - len(BRILHO) < q <= alvo]
        m = round(16 * self.tam.width() / 2560) + 1  # o plano pode estar deslocado (parallax)
        r = self._roda().adjusted(-m, -m, m, m) if alvo <= ABRE + len(ESTRELA) else QRect()
        if sujos:
            (c0, c1), (j0, j1) = ((min(v), max(v)) for v in zip(*sujos, strict=True))
            r = r.united(self._bloco(c0, j0).united(self._bloco(c1, j1)).adjusted(-m, -m, m, m))
        return [r.intersected(tela)] if not r.isEmpty() else []

    def _roda(self) -> QRect:
        """O quadrado em volta dela onde as estrelas do começo aparecem."""
        w, h = self.tam.width(), self.tam.height()
        x, y, r = round(self.origem[0] * w), round(self.origem[1] * h), round(w * 0.075)
        return QRect(x - r, y - r, 2 * r, 2 * r)

    def _comecar(self) -> None:
        for nome, img in self._imgs.items():
            self._novas[nome] = QPixmap.fromImage(img)
            atual = (
                santuario.ambiente_estendido(self.tam)[0]
                if nome == "ambiente"
                else santuario.no_dispositivo(nome, self.tam)
            )
            santuario._EM_TROCA[nome] = atual.copy() if atual is not None else QPixmap(self._novas[nome])
        if "cenario" in self.camadas:
            self.frentes = {
                k: (i.copy(), r) for k, (i, r) in self._frentes_de(self.de, self.tam, self.hora_de).items()
            }
            santuario.frentes(self.para, self.tam, self._imgs.get("ambiente"), self.hora)  # no cache
            self._frentes_novas = self._frentes_de(self.para, self.tam, self.hora)
        self._imgs = {}
        if self.final:
            self.final.comecar()

    def _bloco(self, c: int, j: int) -> QRect:
        w, h = self.tam.width(), self.tam.height()
        x0, y0 = c * w // COLUNAS, j * h // LINHAS
        return QRect(x0, y0, (c + 1) * w // COLUNAS - x0, (j + 1) * h // LINHAS - y0)

    def _colar(self, blocos: list[tuple[int, int]]) -> None:
        if not blocos:
            return
        rs = [self._bloco(c, j) for c, j in blocos]
        fonte = QPainter.CompositionMode.CompositionMode_Source
        for nome, nova in self._novas.items():
            b = santuario.borda_ambiente(self.tam.width()) if nome == "ambiente" else 0
            p = QPainter(santuario._EM_TROCA[nome])
            p.setCompositionMode(fonte)
            for r, (c, _) in zip(rs, blocos, strict=True):
                r = r.translated(b, 0)
                if b and c in (0, COLUNAS - 1):  # a borda estendida vai junto com a coluna da ponta
                    r = r.adjusted(-b if c == 0 else 0, 0, b if c else 0, 0)
                p.drawPixmap(r, nova, r)
            p.end()
        for k, (img, r0) in (self.frentes or {}).items():
            if k not in self._frentes_novas:
                continue
            nova, rn = self._frentes_novas[k]
            p = QPainter(img)
            p.setCompositionMode(fonte)
            for r in rs:
                d = r.intersected(r0)
                if not d.isEmpty():
                    p.drawImage(d.translated(-r0.topLeft()), nova, d.translated(-rn.topLeft()))
            p.end()

    def _terminar(self) -> None:
        self.fim = True
        if self.final:
            self.final.terminar()
        self.frentes = None
        w, h = self.tam.width(), self.tam.height()
        for nome, pm in self._novas.items():  # o que já está na memória vira o cache da montagem nova
            fonte = santuario.chave_tema(nome, self.para, self.hora)
            if nome == "ambiente":
                key = ("ambiente+borda", w, h, santuario.borda_ambiente(w), fonte)
            else:
                key = (nome, w, h, santuario._papel_chave() if nome == "molduras" else None, fonte)
            for k in [k for k in santuario._NO_DISP if k[0] == key[0]]:
                del santuario._NO_DISP[k]
            santuario._NO_DISP[key] = pm
        santuario.definir_hora(self.hora)
        santuario.definir_montagem(self.para)

    # -------------------------------------------------------- o brilho e o tcham

    def brilho(self, p: QPainter, camadas: tuple[str, ...], dev: QRect) -> None:
        """Os blocos acesos e o clarão das ``camadas`` (painter em px do dispositivo)."""
        if self.fim or self.passo < 0:
            return
        k = self.passo - (_N_VARREDURA + len(BRILHO) - 1)
        if k >= (0 if self.final else len(CLARAO)) or not any(c in self._masc for c in camadas):
            return
        if camadas not in self._mapas:  # (LINHAS, COLUNAS): onde a camada aparece; e o passo de cada bloco
            onde = np.zeros((LINHAS, COLUNAS), bool)
            for c, j in set().union(*(self._masc.get(c, ()) for c in camadas)):
                onde[j, c] = True
            self._mapas[camadas] = onde
        if k >= 0:
            alfa = np.full((LINHAS, COLUNAS), CLARAO[k])
        else:
            idade = self.passo - self._passos
            alfa = np.array((*BRILHO, 0))[np.where((idade >= 0) & (idade < len(BRILHO)), idade, len(BRILHO))]
        alfa = (alfa * self._mapas[camadas]).astype(np.uint32)
        cor = QColor(COR_BRILHO)
        a = np.ascontiguousarray(alfa << 24 | cor.red() << 16 | cor.green() << 8 | cor.blue(), np.uint32)
        img = QImage(a.data, COLUNAS, LINHAS, COLUNAS * 4, QImage.Format.Format_ARGB32).convertToFormat(
            QImage.Format.Format_ARGB32_Premultiplied
        )
        p.save()
        p.setClipRect(dev, Qt.ClipOperation.IntersectClip)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.drawImage(
            QRect(0, 0, self.tam.width(), self.tam.height()), img
        )  # um desenho só: cada ponto é um bloco
        p.restore()

    def estrelas(self, p: QPainter, dev: QRect) -> None:
        """As estrelas de pixel do tcham (painter em px do dispositivo)."""
        if self.fim or self.passo < 0:
            return
        k = self.passo - (_N_VARREDURA + len(BRILHO) - 1)
        cel = max(2, round(self.tam.width() / 512))  # a célula da arte
        if k < 0:  # o começo: as estrelas dela
            rnd, roda = random.Random(5), self._roda()
            for n in range(9):
                ang, i = n * math.tau / 9 + rnd.uniform(-0.2, 0.2), self.passo - n % 4
                if 0 <= i < len(ESTRELA):
                    raio = roda.width() * (0.22 + 0.02 * i)
                    self._estrela(
                        p,
                        round(roda.center().x() + math.cos(ang) * raio),
                        round(roda.center().y() + math.sin(ang) * raio),
                        max(1, ESTRELA[i] // 2),
                        cel,
                        CORES_ESTRELA[n % 3],
                        dev,
                    )
            return
        if self.final:
            self.final.frente(p, dev)
            return
        blocos = sorted(set().union(*self._masc.values()))
        rnd = random.Random(11)
        for n in range(min(N_ESTRELAS, len(blocos))):
            r = self._bloco(*rnd.choice(blocos))
            i = k - rnd.randrange(TCHAM - len(ESTRELA) + 1)
            if 0 <= i < len(ESTRELA):
                self._estrela(p, r.center().x(), r.center().y(), ESTRELA[i], cel, CORES_ESTRELA[n % 3], dev)

    @staticmethod
    def _estrela(p: QPainter, x: int, y: int, a: int, cel: int, cor: str, dev: QRect) -> None:
        x, y, b = x // cel * cel, y // cel * cel, a // 3 * cel
        for r in (
            QRect(x - a * cel, y, (2 * a + 1) * cel, cel),
            QRect(x, y - a * cel, cel, (2 * a + 1) * cel),
            QRect(x - b, y - b, 2 * b + cel, 2 * b + cel),
        ):
            if r.intersects(dev):
                p.fillRect(r, QColor(cor))
