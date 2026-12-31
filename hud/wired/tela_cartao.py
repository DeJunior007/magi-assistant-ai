"""Cartão Noturno: o quarto da Condessa e da gata Ayanami num cartão — o overlay (estilo ``cartao`` do
``hud/condessa_overlay.py``, ``CartaoVivo``: o cartão recomposto por ``recompor_overlay`` em 576×287 px,
2 × 2,5 px por célula). A classe ``Cartao`` também desenha o cartão grande original (4×5 px por
célula, sem uso hoje). A arte (``hud/images/telas/cartao/``, ``cartao.json``) é uma grade de 493×132
células com o pixel
retangular 4×5 px em 2560×1440 (1972×660 px), centrada na tela. Camadas, de baixo para cima (a ordem
do JSON): céu, estrelas, lua, cidade, quarto, brilho da lanterna, lanterna, pétalas, **a Condessa e a
gata**, os Zz, moldura, os quatro galhos (por cima da moldura, vazando nos cantos), as duas placas e,
por cima de tudo, os textos das placas (título fixo "◆ CONDESSA // MAGI · PET" e o estado real dela).

Vivo (tudo em degraus de célula, sem alfa suave; cada coisa só pede repintura do próprio retângulo
quando um degrau muda):

- **janelas da cidade** acendem e apagam (``tela_base.Janelas``, a variante ``cidade_apagada``), menos
  de madrugada;
- **estrelas** piscam (só à noite) e a **lua** some de dia;
- **lanterna**: o brilho em volta respira em 3 anéis (todo, ~70 %, ~45 % dos pixels mais perto da chama)
  e a chama tremula em rajadas curtas (a chama trocada pela cor de baixo na paleta da própria
  lanterna); de dia, ``lanterna_apagada`` e sem brilho;
- **galhos** balançam ±1 célula com as rajadas de vento (atraso da esquerda para a direita);
- **pétalas**: nas rajadas, as que estão no ar caem célula a célula até o chão, ficam um pouco e somem;
  depois brotam de novo no lugar; as do chão escorregam 1 célula e voltam;
- a Condessa (``dormindo-deitada``, k = 3) e a gata (``gato-dormindo``, k = 3) e os **Zz** (1, 2, 3 e
  some); acordada (ouvindo, falando…) ela fica ``sentada`` (k = 2: a k = 3 a cabeça entraria na placa).

No overlay (``overlay=True``) o quarto, ela e a gata passam pela luz da hora e da lanterna (``cartao_luz``)
e os dois atores têm passagens, gestos, boca e vida própria (``cartao_atores``). A luz entra nas próprias
imagens das ``Op``: quem monta o cartão (``CartaoVivo`` e a magia da janela) só copia pixels, como antes. O
que repintar sai da diferença entre as ``Op`` de antes e de agora (``mudancas``).
"""

from __future__ import annotations

import math
import random
import time
from collections import OrderedDict
from dataclasses import replace
from datetime import datetime

import numpy as np
from PySide6.QtCore import QPoint, QRect, QSize
from PySide6.QtGui import QColor, QImage, QPainter

from . import cartao_atores as ca
from . import cartao_luz as cl
from . import tela_base as tb
from .tela_base import Balanco, Faixa, Op, Sobre, Vento

CARTAO_W, CARTAO_H = 1972, 660
ORIGEM = ((tb.TELA_W - CARTAO_W) // 2, (tb.TELA_H - CARTAO_H) // 2)  # (294, 390) no espaço 2560
K_DORMINDO = 3
K_ACORDADA = 2
# overlay: o cartão recomposto (``recompor_overlay``) em 288×115 células de 2 × 2,5 px (a proporção
# 1 : 1,25 da arte; linhas alternando 2 e 3 px) = 576×287 px; os atores em k = 1 (pixel quadrado)
OV_CEL = (2.0, 2.5)  # no tamanho padrão; em outro tamanho tudo × L/576, bordas arredondadas (floor)
OV_CELULAS = (288, 115)
TAMANHO_OVERLAY = (576, 287)  # o padrão (L = 576)
OV_L_MIN, OV_L_MAX = 288, 1152  # larguras aceitas (o overlay ainda limita à largura útil da tela)
K_OVERLAY = 1  # atores no tamanho padrão (× L/576 nos outros)
OV_X0 = 72  # 1ª coluna da cena (antes: a parede do lado da estante; a lanterna fica inteira)
OV_CORTE = (293, 358)  # faixa de parede lisa tirada do meio (a junta mais parecida, medida)
OV_TETO = 17  # linhas do teto da cena cortadas (a moldura de cima e as placas descem junto)
OV_TOPO_MOLDURA = 22  # linhas de cima da moldura copiadas inteiras (borda, trilho duplo e chanfros)
OV_CANTO_ESQ, OV_CANTO_DIR = 30, 31  # colunas dos cantos da moldura copiadas como estão
OV_MEIO = 340  # coluna da moldura repetida no meio (borda de cima e de baixo, sem enfeite)
OV_ORNAMENTO = (244, 257)  # o losango de baixo (colunas), posto no meio novo
# placas recompostas: (camada, colunas da tampa esquerda, coluna do meio, tampa direita, linhas de cima,
# linhas de baixo, largura nova, x novo, y novo)
OV_PLACAS = {
    # título: logo depois do canto esquerdo, na altura original (o bico direito encontra o trilho)
    "placa_titulo": ((94, 114), 200, (289, 301), (7, 14), (23, 30), 140, 30, 7),
    # estado: na altura original (a barra de cima = a borda de cima), a ponta direita onde o canto
    # direito a espera (a coluna 472 original cai na 267 nova)
    "placa_estado": ((378, 392), 420, (460, 473), (12, 19), (23, 30), 90, 178, 12),
}
FORCA_LANTERNA = {"condessa": 1.1, "gata": 0.65}  # quanto da lanterna chega em cada uma
SOMBRA_LONGE = {"condessa": 0.13, "gata": 0.09}  # quanto a sombra cresce até a parede
BALANCO_CHAMA = ((0.5, 2.6), (0.18, 0.5))  # s entre os passos da chama: calma, na rajada
SOMBRAS_CACHE = 24
PO_N = 7  # ciscos no raio da janela
CARONA_S = 0.05  # pétala, cisco, estrela, galho e chama esperam até isto pelo passo dela ou da gata
FALA_PASSO = 0.08  # falando, o resto do cartão anda com a boca, ou sozinho a cada isto (s)
LIMIARES_BOCA = (0.1, 0.3, 0.55, 0.8)  # amplitude da fala → nível da boca (os da condessa-bocas.json)
APOIO_OVERLAY = {"condessa": (175, 97), "gata": (238, 96)}  # células do cartão recomposto (chão)
ZZ_OVERLAY = ((186, 44, 6), (194, 35, 8), (204, 25, 10))
GALHOS = ("galhos_esq_baixo", "galhos_esq_alto", "galhos_janela", "galhos_dir")  # da esquerda p/ direita
GALHO_LAG = {"galhos_esq_baixo": 0.0, "galhos_esq_alto": 0.15, "galhos_janela": 0.5, "galhos_dir": 0.9}
# Zz (células da arte, canto de cima à esquerda de cada Z com a borda): perto da janela, à direita
# dos galhos dela e abaixo da placa do título
ZZ = ((274, 50, 6), (283, 40, 8), (294, 30, 10))
ZZ_COR = {"#": "#b45cf0", "o": "#2a0f45"}
ZZ_PASSO = 0.9  # s entre um Z e o próximo (1, 2, 3, some)
PETALA_PASSO = 0.3  # s por célula caindo
PETALA_CHAO = 121  # célula de baixo onde a pétala pousa (piso do quarto)
CHAMA_PISCA = ((3.0, 8.0), (0.6, 1.6), (0.07, 0.22))  # intervalo entre rajadas, duração, cada piscada
RESPIRA = 1.6  # s por degrau do brilho (2 ↔ 1)
ANEIS = (1.0, 0.7, 0.45)  # fração dos pixels do brilho em cada nível (2, 1, 0)
TITULO = ("CONDESSA", "// MAGI · PET")
COR_ESTADO = {"DORMINDO": "#a64dea", "COCHILANDO": "#a64dea", "OUVINDO": "#5fd0e0", "PENSANDO": "#5fd0e0",
              "FALANDO": "#ff5fb4", "ACORDADA": "#3fe680"}


def _lum(c) -> float:
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


class BalancoGuardado(Balanco):
    """O ``Balanco`` sem refazer a previsão a cada tick: antes do instante que ele mesmo previu, com o mesmo
    vento e os mesmos níveis, nada muda. (A previsão era um terço do gasto do cartão parado.)"""

    def __init__(self, faixas: list[Faixa], vento: Vento) -> None:
        super().__init__(faixas, vento)
        self._guardado: tuple = (None, 0.0, 0.0)

    def tick(self, mono: float) -> tuple[bool, float]:
        self.vento.garantir(mono)
        chave = (tuple(r.inicio for r in self.vento.rajadas), self.niveis)
        antes, desde, ate = self._guardado
        if chave == antes and desde <= mono < ate:
            return False, ate
        mudou, ate = super().tick(mono)
        self._guardado = ((chave[0], self.niveis), mono, ate)
        return mudou, ate


class Cartao(tb.CenaBase):
    NOME = "cartao"
    FUNDO = "#0e0b16"

    def __init__(self, camadas: tb.Camadas, condessa: tb.Folha, gata: tb.Folha,
                 rng: random.Random | None = None, overlay: bool = False) -> None:
        super().__init__(camadas, condessa, gata, rng)
        self.overlay = overlay  # True: o cartão recomposto do overlay, fundo transparente
        self.esc = 1.0  # overlay: L/576
        self.parte = ""  # overlay: o degrau da hora dentro do look (``cartao_luz.parte_do_dia``)
        self.balanco = 0
        self.po: tb.Piscas | None = None
        if overlay:
            self.FUNDO = "#00000000"
            self.condessa, self.gata = ca.AtorVivo(condessa), ca.AtorVivo(gata)
            self.vida, self.vida_gata = ca.VidaDela(self.rng), ca.VidaGata(self.rng)
            self._sombras: OrderedDict = OrderedDict()
            self._sil: OrderedDict = OrderedDict()
            self._de_fora: OrderedDict = OrderedDict()
        m = camadas.meta
        self.lant = m["lanterna"]
        self.janelas = tb.Janelas(m["janelas_cidade"], self.rng)
        est = camadas.np["estrelas"]
        ys, xs = np.nonzero(est[..., 3])
        self.estrelas = [(int(x), int(y), int(x), int(y)) for x, y in zip(xs, ys, strict=True)]
        self.piscas = tb.Piscas(len(self.estrelas), self.rng, aceso=(3.0, 9.0), apagado=(0.8, 3.0),
                                deriva=False)
        self.petalas = [tuple(p) for p in m["petalas"]]
        self.vento = Vento(self.rng, intervalo=(25.0, 60.0), primeira=(5.0, 15.0))
        balanco = BalancoGuardado if overlay else Balanco
        self.balancos = {g: balanco([Faixa(0.6, GALHO_LAG[g], 4.4 + i * 0.5, i * 1.3)], self.vento)
                         for i, g in enumerate(GALHOS)}
        self._prep_lanterna()
        self.zz_pos = ZZ_OVERLAY if overlay else ZZ
        self._zz = [tb.bitmap(tb.contorno(tb.glifo_z(n)), ZZ_COR) for _, _, n in self.zz_pos]
        self.zz_n = 0
        self.zz_t = 0.0
        self.dorme = True
        self.deitada = False
        self.texto_estado = "DORMINDO"
        self._reset_vivos(0.0)

    # ---------------------------------------------------------------- preparação

    def grade_para(self, s: float) -> tb.Grade:
        if self.overlay:  # L/576 = s · 2560 / 576
            self.esc = s * tb.TELA_W / TAMANHO_OVERLAY[0]
            return tb.Grade(OV_CEL[0] * self.esc, OV_CEL[1] * self.esc, 0, 0, piso=True)
        return tb.Grade(4 * s, 5 * s, round(ORIGEM[0] * s), round(ORIGEM[1] * s))

    def _prep_lanterna(self) -> None:
        """Anéis do brilho (por distância da chama, com o pixel 4×5) e a chama mais fraca."""
        b = self.cam.np["lanterna_brilho"]
        cx, cy = self.lant["brilho_centro"]
        ys, xs = np.nonzero(b[..., 3])
        d = np.hypot((xs - cx) * 4.0, (ys - cy) * 5.0)
        self.aneis = []
        for frac in ANEIS:
            lim = np.quantile(d, frac) if frac < 1 else math.inf
            a = np.zeros_like(b)
            sel = d <= lim
            a[ys[sel], xs[sel]] = b[ys[sel], xs[sel]]
            self.aneis.append(a)
        lan = self.cam.np["lanterna"]
        x0, y0, x1, y1 = self.lant["chama"]
        paleta = np.unique(lan[lan[..., 3] > 0][:, :3], axis=0).astype(float)
        lums = np.array([_lum(c) for c in paleta])
        fraca = lan.copy()
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if lan[y, x, 3] == 0:
                    continue
                c = lan[y, x, :3].astype(float)
                lc = _lum(c)
                cand = np.nonzero(lums < lc - 1)[0]
                if len(cand) == 0:
                    continue
                alvo = c * 0.78
                j = cand[np.argmin(np.abs(paleta[cand] - alvo).sum(axis=1))]
                fraca[y, x, :3] = paleta[j].astype(np.uint8)
        self.chama_fraca = fraca

    def graduadas(self, fase: tb.Fase) -> dict[str, np.ndarray]:
        n = self.cam.np
        cx = self.cam.meta["camadas"]["ceu"]["caixa"]
        out = {"ceu": tb.graduar(n["ceu"], fase.looks, 0.5, (cx[1], cx[3]))}
        for c in ("cidade", "cidade_apagada"):
            out[c] = tb.graduar(n[c], fase.looks, 0.3, (cx[1], cx[3]), gradiente=False)
        if self.overlay:
            self._preparar_luz(fase, out)
        return out

    # ---------------------------------------------------------------- luz (overlay)

    def _preparar_luz(self, fase: tb.Fase, out: dict[str, np.ndarray]) -> None:
        """O tom da hora, o quarto sem a lanterna, o raio da janela e os ciscos; o resto sai por demanda."""
        n = self.cam.np
        w, h = OV_CELULAS
        t = self.tom = cl.tom(fase.looks, self.parte)
        self.lamp = cl.campo_lanterna(w, h, self.lant["brilho_centro"])
        self.jan = cl.campo_janela(w, h, t.inclina)
        out["quarto"] = cl.quarto(n["quarto"], t, self.lamp, self.jan, 0)
        for c in ("petalas", "galhos_janela"):
            a = out[c] = n[c].copy()
            a[..., :3] = np.clip(a[..., :3] * np.minimum(1.2, np.asarray(t.quarto) * 0.9), 0, 255)
        raio = cl.campo_feixe(w, h, t.inclina) * (n["quarto"][..., 3] > 0)
        feixe = np.zeros((h, w, 4), np.uint8)
        feixe[raio > 0, :3] = np.asarray(t.ceu, np.uint8)
        feixe[..., 3] = np.rint(raio * t.feixe * 255)
        self._feixe = feixe
        ys, xs = np.nonzero(raio >= 1)
        sorte = [self.rng.randrange(len(xs)) for _ in range(PO_N)] if len(xs) else []
        self.po_cel = [(int(xs[i]), int(ys[i])) for i in sorte]
        self.po = tb.Piscas(len(self.po_cel), self.rng, aceso=(2.0, 6.0), apagado=(2.0, 7.0))
        self._sombras.clear()

    def nivel_luz(self) -> int:
        """A chama agora: 0 apagada, 1 fraca, 2 e 3 respirando."""
        return 0 if not self.fase.lanterna else 1 if self.fraca else 1 + self.brilho

    def _camada_lampada(self, nivel: int) -> Op | None:
        nome = f"quarto_luz{nivel}"
        if nome not in self.dev:
            a = cl.quarto(self.cam.np["quarto"], self.tom, self.lamp, self.jan, nivel)
            a[self.lamp <= 0] = 0
            self.dev[nome] = tb.ampliar(a, self.grade, tb.caixa_alfa(a))
        return self.op_dev(nome)

    def _canto(self, nome: str, ator) -> tuple[int, int]:
        """Onde o canvas do ator começa no cartão, em px de k = 1."""
        cx, cy = APOIO_OVERLAY[nome]
        ax, ay = ator.folha.apoio
        return round(cx * OV_CEL[0]) - ax, math.floor((cy + 1) * OV_CEL[1]) - ay

    def _sombra(self, nome: str) -> Op | None:
        """A sombra do ator na chama de agora (parede, piso e contato)."""
        ator = getattr(self, nome)
        if ator.q is None:
            return None
        f = ator.folha.chave(ator._base())
        sil = self._sil.get((nome, f))
        if sil is None:
            m = cl.silhueta(ator.folha.pixels(f)[..., 3], self._canto(nome, ator), *OV_CELULAS)
            sil = self._sil[(nome, f)] = (np.packbits(m), hash(m.tobytes()))
            if len(self._sil) > 64:
                self._sil.popitem(last=False)
        nivel = self.nivel_luz()
        chave = (nome, sil[1], nivel, self.balanco if nivel else 0)
        got = self._sombras.get(chave)
        if chave not in self._sombras:
            w, h = OV_CELULAS
            m = np.unpackbits(sil[0], count=w * h).reshape(h, w).astype(bool)
            tapa = cl.mascara_sombra(m, self.lant["brilho_centro"], self.balanco, SOMBRA_LONGE[nome]) \
                if nivel else np.zeros((h, w), np.float32)
            a = cl.sombra(self.cam.np["quarto"], self.tom, self.lamp, self.jan, nivel, tapa, cl.contato(m))
            cx = tb.caixa_alfa(a)
            got = self._sombras[chave] = None if cx is None else Op(*tb.ampliar(a, self.grade, cx))
            if len(self._sombras) > SOMBRAS_CACHE:
                self._sombras.popitem(last=False)
        else:
            self._sombras.move_to_end(chave)
        return got

    def _luz_nos_atores(self) -> None:
        nivel = self.nivel_luz()
        for nome in ("condessa", "gata"):
            ator, forca = getattr(self, nome), FORCA_LANTERNA[nome]
            ator.luz = (nivel, self.fase.looks, self.parte)
            ator.iluminar = lambda a, f=forca: cl.ator(a, self.tom, self.nivel_luz(), f)

    def _gata_em_casa(self) -> bool:
        """A gata pintada é a do cartão? (Na magia ``atores_ops`` vem trocado: sem ela, ou andando.)"""
        return "atores_ops" not in self.__dict__ or any(o is self.gata.op() for o in self.atores_ops())

    def _gata_de_fora(self, op: Op) -> Op:
        """A gata andando da magia (``overlay_magia.compor_cartao``) chega sem luz: entra na mesma do
        quarto."""
        chave = (op.img.cacheKey(), self.gata.luz)
        got = self._de_fora.get(chave)
        if got is None:
            im = op.img.convertToFormat(QImage.Format.Format_RGBA8888)
            a = np.frombuffer(im.constBits(), np.uint8, count=im.sizeInBytes())
            w, h = im.width(), im.height()
            a = a.reshape(h, im.bytesPerLine())[:, :w * 4].reshape(h, w, 4)
            got = self._de_fora[chave] = tb.para_qimage(self.gata.iluminar(a))
            if len(self._de_fora) > 32:
                self._de_fora.popitem(last=False)
        return Op(got, op.pos, op.clip)

    def preparar(self, size, fase, mono) -> bool:
        self._memo_ops: dict[tuple, Op | None] = {}
        refez = super().preparar(size, fase, mono)
        if refez:
            for i, a in enumerate(self.aneis):
                cx = tb.caixa_alfa(a)
                if cx is not None:
                    self.dev[f"brilho{i}"] = tb.ampliar(a, self.grade, cx)
            x0, y0, x1, y1 = self.lant["chama"]
            self.dev["chama_fraca"] = tb.ampliar(self.chama_fraca, self.grade, (x0, y0, x1, y1))
            for i, z in enumerate(self._zz):
                x, y, _ = self.zz_pos[i]
                img, pos = tb.ampliar(z, self.grade)
                self.dev[f"zz{i}"] = (img, QPoint(pos.x() + self.grade.dx(x), pos.y() + self.grade.dy(y)))
            if self.overlay:
                self.dev["feixe"] = tb.ampliar(self._feixe, self.grade, tb.caixa_alfa(self._feixe))
                cor = np.minimum(255, np.asarray(self.tom.ceu) * 0.75 + 70).astype(np.uint8)
                cisco = np.zeros((*self._feixe.shape[:2], 4), np.uint8)
                cisco[...] = (*cor.tolist(), 150)
                for i, (x, y) in enumerate(self.po_cel):
                    for dy in (0, -1):  # no meio do tempo aceso ele anda uma célula na diagonal
                        c = (x - dy, y + dy, x - dy, y + dy)
                        self.dev[f"po{i}{dy}"] = tb.ampliar(cisco, self.grade, c)
        return refez

    def _reset_vivos(self, mono: float) -> None:
        self.janelas.prox = 0.0
        self.brilho = 2
        self.brilho_t = mono + RESPIRA
        self.fraca = False
        self.balanco, self.balanco_t = 0, mono + 1.0
        self.pisca_ini = mono + self.rng.uniform(*CHAMA_PISCA[0])
        self.pisca_fim = self.pisca_ini + self.rng.uniform(*CHAMA_PISCA[1])
        self.pisca_t = self.pisca_ini
        # pétalas: (dx, dy, visível); o que está no ar cai nas rajadas
        self.pet = [[0, 0, True] for _ in self.petalas]
        self.pet_t = [math.inf] * len(self.petalas)  # próximo passo de cada pétala
        self.pet_fase = ["parada"] * len(self.petalas)
        self.rajada_vista = None
        for b in self.balancos.values():
            b.niveis = (0,)

    def reiniciar(self, mono: float) -> None:
        f = self.fase
        self.janelas.iniciar(f.luzes, mono)
        self.piscas.iniciar(mono, f.noite)
        self._reset_vivos(mono)
        self.vento.rajadas = []
        self.vento.garantir(mono)
        self.zz_t = mono
        if self.po is not None:
            self.po.iniciar(mono, True)

    # ---------------------------------------------------------------- estado dela

    def estado(self, mono: float, magui: str | None) -> list[QRect]:
        """Pose pelo estado comum da Condessa (``condessa_estado``, o mesmo do palco e do Discreto):
        dormindo → deitada (e a gata dormindo, com os Zz); cochilando → ``cochilar`` sentada; acordada →
        sentada. Placa: a fala (OUVINDO/PENSANDO/FALANDO) ou a atividade (DORMINDO/COCHILANDO/ACORDADA),
        com o ponto na cor do humor quando acordada parada."""
        self.magui = magui
        e = self.estado_condessa(magui)
        self._estado_aplicado = (e.atividade, e.fala, e.humor)
        self.dorme = e.atividade != "acordada"
        self.deitada = e.atividade == "dormindo"
        cochila = e.atividade == "cochilando"
        antes = (getattr(self, "texto_estado", None), getattr(self, "cor_estado", None))
        from . import condessa_estado as ce
        if e.fala != "nada":
            self.texto_estado = {"ouvindo": "OUVINDO", "pensando": "PENSANDO", "falando": "FALANDO"}[e.fala]
            self.cor_estado = COR_ESTADO[self.texto_estado]
        else:
            self.texto_estado = e.atividade.upper()
            self.cor_estado = ce.cor_humor(e.humor) if e.atividade == "acordada" else COR_ESTADO["DORMINDO"]
        if self.grade is None:
            return []
        o = self.pt(ORIGEM[0], ORIGEM[1])
        ap = self.cam.meta["apoio"]
        s = self.s

        def ponto(nome: str) -> QPoint:
            if self.overlay:  # célula do chão → px (o apoio cai na borda de cima da célula de baixo)
                cx, cy = APOIO_OVERLAY[nome]
                return QPoint(self.grade.x(cx), self.grade.y(cy + 1))
            x, y = ap[nome]["tela_px"]
            return QPoint(o.x() + round(x * s), o.y() + round(y * s))

        cond, gata = ponto("condessa"), ponto("gata")
        k_dorme = K_OVERLAY * self.esc if self.overlay else K_DORMINDO * s
        k_acorda = K_OVERLAY * self.esc if self.overlay else K_ACORDADA * s
        sujos = []
        if self.overlay:
            tag = "dormindo-deitada" if self.deitada else "cochilar" if cochila else \
                "pensar" if e.fala == "pensando" else "sentada"
            self.condessa.definir(tag, k_dorme, cond, mono)
            self.modo = "dormindo" if self.deitada else "" if cochila else \
                "parada" if e.fala == "nada" else e.fala
            if e.fala != "falando":
                self.condessa.boca = 0
            self._ponto_gata = (k_dorme, gata)
            self._viver_gata(mono)
            self._luz_nos_atores()
        elif self.deitada:  # dormindo: deitada, e a gata dorme junto
            sujos += self.condessa.definir("dormindo-deitada", k_dorme, cond, mono)
            sujos += self.gata.definir("gato-dormindo", k_dorme, gata, mono)
        else:  # sentada (ou cochilando); a gata sentada de dia, deitada à tarde/noite
            sujos += self.condessa.definir("cochilar" if cochila else "sentada", k_acorda, cond, mono)
            dia = self.fase is not None and self.fase.dia
            sujos += self.gata.definir("gato-sentado" if dia else "gato-deitado", k_dorme, gata, mono)
        if not self.deitada and self.zz_n:
            self.zz_n = 0
            sujos.append(self.zz_rect())
        if self.overlay and antes[0] is not None and (self.texto_estado, self.cor_estado) != antes:
            sujos.append(self.cel(self.cam.meta["textos"]["placa_estado"]["placa"]))  # o texto da placa
        return sujos

    # ---------------------------------------------------------------- vivo

    def _viver_gata(self, mono: float) -> float:
        base = "gato-dormindo" if self.deitada else \
            "gato-sentado" if self.fase is not None and self.fase.dia else "gato-deitado"
        pose, t = self.vida_gata.tick(self.gata, base, mono)
        self.gata.definir(pose, *self._ponto_gata, mono)
        return t

    def _tick_overlay(self, mono: float) -> tuple[float, float]:
        """Gestos dela, vida da gata, ciscos e o balanço da chama; devolve o próximo prazo delas duas e o do
        resto."""
        vivo = min(self.vida.tick(self.condessa, self.modo, mono), self._viver_gata(mono))
        prazo = self.po.tick(mono, True)[1]
        if self.fase.lanterna:
            if mono >= self.balanco_t:
                self.balanco = self.rng.choice((-1, 1)) if self.balanco == 0 else 0
                self.balanco_t = mono + self.rng.uniform(*BALANCO_CHAMA[self.vento.em_rajada(mono)])
            prazo = min(prazo, self.balanco_t)
        self._luz_nos_atores()
        return min(vivo, self.condessa.tick(mono)[1], self.gata.tick(mono)[1]), prazo

    def zz_rect(self) -> QRect:
        r = QRect()
        for i in range(len(self.zz_pos)):
            img, pos = self.dev[f"zz{i}"]
            r = r.united(QRect(pos, img.size()))
        return r

    def brilho_rect(self) -> QRect:
        return self.cel(self.cam.meta["camadas"]["lanterna_brilho"]["caixa"]).united(
            self.cel(self.lant["caixa"]))

    def galho_rect(self, g: str) -> QRect:
        x0, y0, x1, y1 = self.cam.meta["camadas"][g]["caixa"]
        return self.cel((x0 - 1, y0, x1 + 1, y1))

    def petala_rect(self, i: int) -> QRect:
        dx, dy, _ = self.pet[i]
        return self.cel(self.petalas[i], dx, dy)

    def _no_ar(self, i: int) -> bool:
        return self.petalas[i][3] < PETALA_CHAO - 10

    def _tick_petalas(self, mono: float) -> tuple[list[QRect], float]:
        sujos: list[QRect] = []
        raj = next((r for r in self.vento.rajadas if r.inicio <= mono < r.fim), None)
        if raj is not None and raj is not self.rajada_vista:  # rajada nova: as pétalas reagem
            self.rajada_vista = raj
            for i in range(len(self.petalas)):
                if self.pet_fase[i] != "parada" or not self.pet[i][2]:
                    continue
                if self._no_ar(i):
                    if self.rng.random() < 0.75:
                        self.pet_fase[i] = "caindo"
                        self.pet_t[i] = mono + self.rng.uniform(0.2, 1.2)
                elif self.rng.random() < 0.6:
                    self.pet_fase[i] = "escorrega"
                    self.pet_t[i] = mono + self.rng.uniform(0.3, max(0.4, raj.fim - mono - 1.0))
        for i in range(len(self.petalas)):
            if mono < self.pet_t[i]:
                continue
            antes = self.petala_rect(i)
            p = self.pet[i]
            fase = self.pet_fase[i]
            if fase == "caindo":
                p[1] += 1
                if p[1] % 2 == 0:
                    p[0] += 1
                if self.petalas[i][3] + p[1] >= PETALA_CHAO:
                    self.pet_fase[i] = "pousada"
                    self.pet_t[i] = mono + self.rng.uniform(6.0, 14.0)
                else:
                    self.pet_t[i] = mono + PETALA_PASSO
            elif fase == "pousada":  # some
                p[2] = False
                self.pet_fase[i] = "sumida"
                self.pet_t[i] = mono + self.rng.uniform(4.0, 10.0)
            elif fase == "sumida":  # brota de novo no galho
                p[0], p[1], p[2] = 0, 0, True
                self.pet_fase[i] = "parada"
                self.pet_t[i] = math.inf
            elif fase == "escorrega":
                p[0] += 1
                self.pet_fase[i] = "volta"
                self.pet_t[i] = mono + self.rng.uniform(3.0, 7.0)
            elif fase == "volta":
                p[0] = 0
                self.pet_fase[i] = "parada"
                self.pet_t[i] = math.inf
            sujos += [antes, self.petala_rect(i)]
        prazos = [t for t in self.pet_t if t != math.inf]
        prox_raj = min((r.inicio for r in self.vento.rajadas if r.inicio > mono), default=mono + 60)
        return sujos, min(prazos + [prox_raj])

    def _tick_lanterna(self, mono: float) -> tuple[bool, float]:
        if not self.fase.lanterna:
            return False, mono + 3600
        mudou = False
        while mono >= self.brilho_t:  # respira: 2 ↔ 1 (às vezes segura um degrau a mais)
            self.brilho = 1 if self.brilho == 2 else 2
            self.brilho_t += RESPIRA * self.rng.choice((1.0, 1.0, 1.5))
            mudou = True
        if mono >= self.pisca_t:
            if mono < self.pisca_fim:
                self.fraca = not self.fraca
                self.pisca_t = mono + self.rng.uniform(*CHAMA_PISCA[2])
            else:
                if self.fraca:
                    self.fraca = False
                self.pisca_ini = mono + self.rng.uniform(*CHAMA_PISCA[0])
                self.pisca_fim = self.pisca_ini + self.rng.uniform(*CHAMA_PISCA[1])
                self.pisca_t = self.pisca_ini
            mudou = True
        if self.brilho_t - mono > 120:  # voltou de muito tempo parada
            self.brilho_t = mono + RESPIRA
        return mudou, min(self.brilho_t, self.pisca_t)

    def tick(self, mono: float) -> tuple[list[QRect], float]:
        f = self.fase
        sujos, prazo = self.tick_atores(mono)
        trocas, t = self.janelas.tick(mono, f.luzes)
        prazo = min(prazo, t)
        sujos += [self.cel(self.janelas.caixas[i]) for i in trocas]
        mud, t = self.piscas.tick(mono, f.noite)
        prazo = min(prazo, t)
        sujos += [self.cel(self.estrelas[i]) for i, *_ in mud]
        m, t = self._tick_lanterna(mono)
        prazo = min(prazo, t)
        if m:
            sujos.append(self.brilho_rect())
        self.vento.garantir(mono)
        for g, b in self.balancos.items():
            antes = b.niveis
            m, t = b.tick(mono)
            prazo = min(prazo, t)
            if m and b.niveis != antes:
                sujos.append(self.galho_rect(g))
        s2, t = self._tick_petalas(mono)
        sujos += s2
        prazo = min(prazo, t)
        sujos += self.estado_mudou(mono)  # o estado comum (palco, Discreto e overlay iguais)
        prazo = min(prazo, mono + 1.0)
        if self.deitada:
            if mono >= self.zz_t + ZZ_PASSO:
                passos = int((mono - self.zz_t) / ZZ_PASSO)
                self.zz_t += passos * ZZ_PASSO
                n = (self.zz_n + passos) % (len(self.zz_pos) + 1)
                if n != self.zz_n:
                    self.zz_n = n
                    sujos.append(self.zz_rect())
            prazo = min(prazo, self.zz_t + ZZ_PASSO)
        if self.overlay:
            vivo, t = self._tick_overlay(mono)
            prazo = min(prazo, t)
            prazo = vivo if vivo <= prazo + CARONA_S else prazo  # o miúdo espera o próximo passo delas
        return tb.unir(sujos), prazo

    # ---------------------------------------------------------------- desenho

    def ops(self) -> list[Op]:
        f = self.fase
        out: list[Op | None] = [self.op_cel("ceu")]
        for i, c in enumerate(self.estrelas):
            if f.noite and self.piscas.vis[i]:
                out.append(self.op_cel("estrelas", c))
        if f.lua:
            out.append(self.op_cel("lua"))
        out.append(self.op_cel("cidade_apagada"))
        for i in sorted(self.janelas.acesas):
            out.append(self.op_cel("cidade", self.janelas.caixas[i]))
        out.append(self.op_cel("quarto"))
        if self.overlay:
            if f.lanterna:
                out.append(self._camada_lampada(self.nivel_luz()))
            if self._gata_em_casa():
                out.append(self._sombra("gata"))
            out += [self._sombra("condessa"), self.op_dev("feixe")]
            for i, (v, dy) in enumerate(zip(self.po.vis, self.po.dy, strict=True)):
                if v:
                    out.append(self.op_dev(f"po{i}{dy}"))
        if f.lanterna:
            nivel = 0 if self.fraca else self.brilho
            out.append(self.op_dev(f"brilho{2 - nivel}"))
            out.append(self.op_cel("lanterna"))
            if self.fraca:
                out.append(self.op_dev("chama_fraca"))
        else:
            out.append(self.op_cel("lanterna_apagada"))
        for i, c in enumerate(self.petalas):
            dx, dy, vis = self.pet[i]
            if vis:
                out.append(self.op_cel("petalas", c, dx, dy))
        atores = self.atores_ops()
        if self.overlay and len(atores) > 1 and not self._gata_em_casa():
            atores[0] = self._gata_de_fora(atores[0])
        out += atores
        if self.deitada:
            for i in range(self.zz_n):
                out.append(self.op_dev(f"zz{i}"))
        out.append(self.op_cel("moldura"))
        for g in GALHOS:
            out.append(self.op_cel(g, None, self.balancos[g].niveis[0]))
        out += [self.op_cel("placa_titulo"), self.op_cel("placa_estado")]
        return [o for o in out if o is not None]

    def op_dev(self, nome: str) -> Op | None:
        o = self._memo_ops.get((nome,))
        if o is None:
            d = self.dev.get(nome)
            o = self._memo_ops[(nome,)] = None if d is None else Op(d[0], d[1])
        return o

    def op_cel(self, nome: str, caixa: tuple | None = None, dx: int = 0, dy: int = 0) -> Op | None:
        """``op`` guardada, recortada à ``caixa`` de células: a mesma cópia é sempre o mesmo objeto."""
        chave = (nome, caixa, dx, dy)
        if chave not in self._memo_ops:
            clip = None if caixa is None else self.cel(caixa, dx, dy)
            self._memo_ops[chave] = self.op(nome, dx, dy, clip=clip)
        return self._memo_ops[chave]

    def sobre(self) -> list[Sobre]:
        """O título da placa (fixo); o estado é um grupo da tela (muda com ela)."""
        from .tela_texto import titulo_cartao
        r = self.texto_rect("placa_titulo")
        return [Sobre(r.adjusted(-4, -4, 4, 4), lambda p: titulo_cartao(p, self, r))]

    def texto_rect(self, placa: str) -> QRect:
        x0, y0, x1, y1 = self.cam.meta["textos"][placa]["texto_tela_px"]
        return self.rect(ORIGEM[0] + x0, ORIGEM[1] + y0, x1 - x0, y1 - y0)


# ====================================================================== recomposição do overlay


def _faixas(*partes) -> np.ndarray:
    """Mapa de índices novos → originais: ``(a, b)`` = os originais a..b−1; ``("rep", c, n)`` = a
    coluna/linha ``c`` repetida ``n`` vezes; ``("nada", n)`` = ``n`` vazios (−1)."""
    out: list[int] = []
    for p in partes:
        if p[0] == "rep":
            out += [p[1]] * p[2]
        elif p[0] == "nada":
            out += [-1] * p[1]
        else:
            out += list(range(p[0], p[1]))
    return np.array(out, int)


def _remapear(a: np.ndarray, cols: np.ndarray, linhas: np.ndarray, w: int, h: int) -> np.ndarray:
    """``a`` recomposta: o pixel novo (y, x) = ``a[linhas[y], cols[x]]`` (−1 ou fora = vazio)."""
    out = np.zeros((h, w, 4), np.uint8)
    cols, linhas = cols[:w], linhas[:h]
    cx = (cols >= 0) & (cols < a.shape[1])
    ly = (linhas >= 0) & (linhas < a.shape[0])
    xs, ys = np.nonzero(cx)[0], np.nonzero(ly)[0]
    out[np.ix_(ys, xs)] = a[np.ix_(linhas[ys], cols[xs])]
    return out


class _Recomposta:
    def __init__(self, np_: dict, meta: dict) -> None:
        self.np, self.meta = np_, meta


def recompor_overlay(cam: tb.Camadas) -> _Recomposta:
    """O cartão do overlay, das camadas originais, sem esticar nada:

    - **cena** (céu, lua, cidade, quarto, lanterna, pétalas, galhos da janela): colunas ``OV_X0``… sem
      a faixa ``OV_CORTE`` (parede lisa) e sem as ``OV_TETO`` linhas de cima (o teto);
    - **moldura**: as colunas dos cantos copiadas como estão, o meio = a coluna ``OV_MEIO`` repetida, o
      losango de baixo posto no meio novo; linhas: as de cima (borda e chanfros) inteiras, o resto sem
      as ``OV_TETO`` linhas cortadas da cena;
    - **silhueta** = moldura + quarto recompostos assim: a cena só aparece dentro dela;
    - **galhos**: os de baixo à esquerda nos cantos (colunas da moldura), o do alto à esquerda e o da
      direita deslocados inteiros para os cantos novos, sem corte de linhas (vazam por cima);
    - **placas**: tampas copiadas, meio repetido, alturas de cima e de baixo emendadas (14 linhas),
      postas no alto à esquerda (título) e à direita (estado).
    Devolve as camadas novas (288×115) e o JSON com as coordenadas convertidas."""
    W, H = OV_CELULAS
    m0 = cam.meta
    ow = cam.np["quarto"].shape[1]
    c1, c2 = OV_CORTE
    cena_c = _faixas((OV_X0, c1), (c2, c2 + W - (c1 - OV_X0)))
    cena_l = _faixas((OV_TETO, OV_TETO + H))
    o0, o1 = OV_ORNAMENTO
    meio = W - OV_CANTO_ESQ - OV_CANTO_DIR
    mold_c = _faixas((0, OV_CANTO_ESQ), ("rep", OV_MEIO, meio), (ow - OV_CANTO_DIR, ow))
    t = OV_TOPO_MOLDURA
    mold_l = _faixas((0, t), (t + OV_TETO, t + OV_TETO + H - t))
    id_l = _faixas((0, H))

    def de_cena_x(x: int) -> int | None:
        if OV_X0 <= x < c1:
            return x - OV_X0
        if c2 <= x < c2 + W - (c1 - OV_X0):
            return x - OV_X0 - (c2 - c1)
        return None

    out: dict[str, np.ndarray] = {}
    for nome, a in cam.np.items():
        if nome in ("moldura",):
            b = _remapear(a, mold_c, mold_l, W, H)
            orn = _remapear(a, _faixas((o0, o1 + 1)), mold_l, o1 + 1 - o0, H)
            x = W // 2 - (o1 + 1 - o0) // 2
            sel = orn[..., 3] > 0
            b[:, x:x + orn.shape[1]][sel] = orn[sel]
        elif nome in ("galhos_esq_baixo",):
            b = _remapear(a, _faixas((0, OV_CANTO_ESQ)), mold_l, W, H)
        elif nome == "galhos_esq_alto":
            b = _remapear(a, _faixas((OV_X0, OV_X0 + W)), id_l, W, H)
        elif nome == "galhos_dir":
            b = _remapear(a, _faixas((ow - W, ow)), id_l, W, H)
        elif nome in OV_PLACAS:
            (l0, l1), mc, (r0, r1), (t0, t1), (b0, b1), wn, xn, yn = OV_PLACAS[nome]
            pc = _faixas((l0, l1), ("rep", mc, wn - (l1 - l0) - (r1 - r0)), (r0, r1))
            pl = _faixas((t0, t1), (b0, b1))
            peca = _remapear(a, pc, pl, wn, len(pl))
            b = np.zeros((H, W, 4), np.uint8)
            b[yn:yn + peca.shape[0], xn:xn + wn] = peca
        else:
            b = _remapear(a, cena_c, cena_l, W, H)
        out[nome] = b
    # silhueta da moldura (moldura + quarto pelos mapas da moldura): a cena fica dentro dela
    sil = (_remapear(cam.np["moldura"], mold_c, mold_l, W, H)[..., 3] > 0) | \
        (_remapear(cam.np["quarto"], mold_c, mold_l, W, H)[..., 3] > 0)
    for nome in ("ceu", "estrelas", "lua", "cidade", "cidade_apagada", "quarto", "lanterna_brilho",
                 "lanterna", "lanterna_apagada", "petalas", "galhos_janela"):
        out[nome][~sil] = 0

    def caixa_cena(c):
        x0, y0, x1, y1 = c
        a, b = de_cena_x(x0), de_cena_x(x1)
        if a is None or b is None:
            return None
        return [a, y0 - OV_TETO, b, y1 - OV_TETO]

    meta = dict(m0)
    meta["camadas"] = {n: {"caixa": list(tb.caixa_alfa(a) or (0, 0, 0, 0))} for n, a in out.items()}
    meta["janelas_cidade"] = [c for c in (caixa_cena(c) for c in m0["janelas_cidade"]) if c and c[1] >= 0]
    meta["petalas"] = [c for c in (caixa_cena(c) for c in m0["petalas"]) if c and c[1] >= 0]
    lan = m0["lanterna"]
    cx, cy = lan["brilho_centro"]
    meta["lanterna"] = {"caixa": caixa_cena(lan["caixa"]), "chama": caixa_cena(lan["chama"]),
                        "brilho_centro": [de_cena_x(cx), cy - OV_TETO]}
    textos = {}
    for nome, (_, _, _, _, _, wn, xn, yn) in OV_PLACAS.items():
        placa = [xn, yn, xn + wn - 1, yn + 13]
        esq, dir_ = (16, 10) if nome == "placa_titulo" else (14, 13)
        textos[nome] = {"placa": placa, "texto_celulas": [xn + esq, yn + 3, xn + wn - dir_, yn + 10]}
    meta["textos"] = textos
    meta["apoio"] = {k: {"celula": list(v)} for k, v in APOIO_OVERLAY.items()}
    return _Recomposta(out, meta)


# ====================================================================== overlay (estilo "cartao")


class Rects:
    """``Op.rect()`` guardado: as ``Op`` do cartão são as mesmas de um quadro para o outro, e cada repintura
    pergunta o de todas."""

    MAX = 1024

    def __init__(self) -> None:
        self._r: dict[int, tuple[Op, QRect]] = {}  # a Op vai junto: enquanto está aqui, o id é só dela

    def __call__(self, o: Op) -> QRect:
        got = self._r.get(id(o))
        if got is None:
            if len(self._r) >= self.MAX:
                self._r.clear()
            got = self._r[id(o)] = (o, o.rect())
        return got[1]


def compor(p: QPainter, area: QRect, fundo: QColor, ops: list[Op], rect=Op.rect) -> None:
    """``tela_base.compor`` do cartão (sem ``Sobre``): os mesmos pixels, com os retângulos já sabidos."""
    if area.isEmpty():
        return
    p.setClipRect(area)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
    p.fillRect(area, fundo)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
    for op in ops:
        r = rect(op)
        if r.intersects(area):
            r = r.intersected(area)
            p.drawImage(r, op.img, r.translated(-op.pos))


def mudancas(antes: list[Op], agora: list[Op], rect=Op.rect) -> list[QRect]:
    """Os retângulos que mudam ao trocar uma lista de cópias pela outra: os das ``Op`` que entraram ou saíram
    (as que ficam não trocam de ordem entre si)."""
    def chave(o: Op) -> tuple:
        c = o.clip
        return (id(o.img), o.pos.x(), o.pos.y(), None if c is None else c.getRect())
    ids_a, ids_b = {id(o) for o in antes}, {id(o) for o in agora}
    if ids_a == ids_b:
        return []
    a = {chave(o): o for o in antes if id(o) not in ids_b}
    b = {chave(o): o for o in agora if id(o) not in ids_a}
    return tb.unir([rect(o) for k, o in a.items() if k not in b]
                   + [rect(o) for k, o in b.items() if k not in a])


def _texto_img(rect: QRect, desenhar) -> Op:
    """Texto pré-desenhado numa imagem transparente (cola igual em toda composição)."""
    img = QImage(rect.size(), QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    q = QPainter(img)
    q.translate(-rect.x(), -rect.y())
    desenhar(q, rect)
    q.end()
    return Op(img, rect.topLeft())


class CartaoVivo:
    """O cartão no tamanho do overlay: o cartão recomposto (``recompor_overlay``) com largura ``L`` px
    (padrão 576: 2 × 2,5 px por célula; em outro ``L`` as células viram blocos entre as bordas
    arredondadas da grade, ``tamanho_overlay``), fundo transparente fora da arte.

    Mesma cena (``Cartao`` com ``overlay=True``) e a mesma mecânica da tela do Modo Discreto: uma imagem
    montada por ``tela_base.compor`` e remendada só nos retângulos sujos (``atualizar`` pela hora,
    ``estado`` pelo estado dela, ``tick`` pelo que é vivo); a janela só copia dela. O dia todo: o
    quarto segue a hora (lua e estrelas só à noite, lanterna apagada de dia). Os textos das placas
    (título fixo e o estado real) são pré-desenhados em imagens."""

    def __init__(self, cartao: Cartao, relogio=time.monotonic, largura: int = TAMANHO_OVERLAY[0]) -> None:
        self.c = cartao
        self.relogio = relogio
        self._t_boca = float("-inf")  # a última troca de boca
        self.size = QSize(*tamanho_overlay(largura))
        self.magui: str | None = "sleeping"
        self._img: QImage | None = None
        self._min: tuple | None = None
        self._txt: dict[str, Op] = {}
        self._ops: list[Op] = []  # o que está pintado em ``_img``
        self._rects = Rects()

    def _rect_celulas(self, placa: str) -> QRect:
        return self.c.cel(self.c.cam.meta["textos"][placa]["texto_celulas"])

    def _textos(self) -> list[Op]:
        """Textos das placas pré-desenhados (por tamanho e estado; a fonte acompanha L/576)."""
        from . import tela_texto as tt
        esc = self.c.esc
        k_t = (self.size.width(), "titulo")
        if k_t not in self._txt:
            self._txt = {k: v for k, v in self._txt.items() if k[0] == self.size.width()}
            self._txt[k_t] = _texto_img(self._rect_celulas("placa_titulo"),
                                        lambda p, r: tt.titulo_pequeno(p, r, esc))
        est, cor = self.c.texto_estado, getattr(self.c, "cor_estado", None) or "#a64dea"
        k_e = (self.size.width(), est, cor)
        if k_e not in self._txt:
            self._txt[k_e] = _texto_img(self._rect_celulas("placa_estado"),
                                        lambda p, r: tt.estado_pequeno(p, r, est, cor, esc))
        return [self._txt[k_t], self._txt[k_e]]

    def redimensionar(self, largura: int, mono: float | None = None) -> bool:
        """Outra largura (a altura segue a proporção): refaz as camadas e a imagem; True se mudou."""
        novo = QSize(*tamanho_overlay(largura))
        if novo == self.size:
            return False
        self.size = novo
        self._img, self._min = None, None
        self.atualizar(mono=mono)
        return True

    def _compor(self, rects: list[QRect]) -> None:
        if self._img is None:
            return
        self._ops = self.c.ops() + self._textos()
        self._pintar(rects)

    def _pintar(self, rects: list[QRect]) -> None:
        p = QPainter(self._img)
        for r in rects:
            compor(p, r.intersected(self._img.rect()), QColor(self.c.FUNDO), self._ops, self._rects)
        p.end()

    def _remendar(self) -> list[QRect]:
        """Repinta só o que mudou desde a última pintura; devolve os retângulos."""
        antes, self._ops = self._ops, self.c.ops() + self._textos()
        full = self._img.rect()
        novos = (r.intersected(full) for r in mudancas(antes, self._ops, self._rects))
        rects = [r for r in novos if not r.isEmpty()]
        if rects:
            self._pintar(rects)
        return rects

    def boca(self, v: float) -> list[QRect]:
        """A amplitude da fala (0..1), no ritmo em que chega: o que repintar."""
        n = sum(v >= x for x in LIMIARES_BOCA) if self.c.texto_estado == "FALANDO" else 0
        if self._img is None or n == self.c.condessa.boca:
            return []
        self.c.condessa.boca = n
        self._t_boca = self.relogio()
        self.c.tick(self._t_boca)  # o cabelo e a chama vão na mesma repintura
        return self._remendar()

    def atualizar(self, now: datetime | None = None, mono: float | None = None) -> list[QRect]:
        """A hora (a cada minuto): refaz tudo se o degrau do céu/lanterna mudou."""
        now = now or datetime.now()
        mono = self.relogio() if mono is None else mono
        chave = (now.year, now.month, now.day, now.hour, now.minute)
        if chave == self._min and self._img is not None:
            return []
        self._min = chave
        fase = replace(tb.fase_em(now, cartao=False), modo="cartao")
        parte = cl.parte_do_dia(now.hour)
        if parte != self.c.parte:  # a luz também tem degrau dentro do mesmo céu
            self.c.parte, self.c._chave = parte, None
        self.c.magui = self.magui  # a primeira pose já é a do estado de agora, sem passagem
        refez = self.c.preparar(self.size, fase, mono)
        if not refez and self._img is not None:  # mesmo degrau do céu: a pose pode mudar (noite)
            self.c.estado(mono, self.magui)
            return self._remendar()
        self.c.estado(mono, self.magui)
        self._img = QImage(self.size, QImage.Format.Format_ARGB32_Premultiplied)
        self._compor([self._img.rect()])
        return [self._img.rect()]

    def estado(self, magui: str | None, mono: float | None = None) -> list[QRect]:
        """O estado dela (dormindo, ouvindo…): atores e placa; devolve o que repintar."""
        mono = self.relogio() if mono is None else mono
        self.magui = magui
        if self._img is None:
            self.atualizar(mono=mono)
            return [self._img.rect()]
        self.c.estado(mono, magui)
        return self._remendar()

    def tick(self, mono: float | None = None) -> tuple[list[QRect], float]:
        mono = self.relogio() if mono is None else mono
        if self._img is None:
            self.atualizar(mono=mono)
        falta = self._t_boca + FALA_PASSO - mono
        if 0.005 < falta <= FALA_PASSO:  # a boca acabou de levar tudo junto: espera a próxima
            return [], mono + falta
        _, prazo = self.c.tick(mono)
        rects = self._remendar()
        return rects, max(prazo, mono + (FALA_PASSO if self.c.texto_estado == "FALANDO" else 0.02))

    def imagem(self) -> QImage | None:
        return self._img

    def mascote_rect(self) -> QRect:
        return self.c.condessa.rect()


def tamanho_overlay(largura: int) -> tuple[int, int]:
    """(largura, altura) do cartão do overlay para a largura ``largura`` (presa em 288..1152): a altura
    é a da grade na mesma escala (115 células de 2,5 × L/576, com floor), a proporção fica."""
    L = max(OV_L_MIN, min(OV_L_MAX, int(largura)))
    f = L / TAMANHO_OVERLAY[0]
    g = tb.Grade(OV_CEL[0] * f, OV_CEL[1] * f, 0, 0, piso=True)
    return g.x(OV_CELULAS[0]), g.y(OV_CELULAS[1])


def criar_vivo(rng: random.Random | None = None, relogio=time.monotonic,
               largura: int = TAMANHO_OVERLAY[0]) -> CartaoVivo | None:
    """O cartão do overlay, ou None se a arte faltar (o overlay cai no estilo ``card``)."""
    if not tb.ok("cartao"):
        return None
    try:
        c = Cartao(recompor_overlay(tb.Camadas("cartao")), ca.folha_dela(), ca.folha_gata(),
                   rng or random.Random(), overlay=True)
    except Exception:  # noqa: BLE001 - arte faltando ou quebrada
        import logging
        logging.getLogger(__name__).exception("cartão do overlay: arte não carregou")
        return None
    return CartaoVivo(c, relogio, largura)


__all__ = ["CARTAO_H", "CARTAO_W", "COR_ESTADO", "Cartao", "CartaoVivo", "K_OVERLAY", "ORIGEM",
           "OV_L_MAX", "OV_L_MIN", "TAMANHO_OVERLAY", "TITULO", "criar_vivo", "tamanho_overlay"]
