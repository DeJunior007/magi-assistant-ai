"""Modo Discreto do HUD (控えめ · LOW PROFILE; view ``idle``, Meta+M): a tela enxuta para quando o
Pedro está jogando ou só usando o PC e quer menos coisa na tela — o quarto da Condessa e pouco texto.

Gatilho: o mesmo da tela de espera que ela substitui — a view ``idle`` do ``settings.json`` (Meta+M,
``hud/alternar.py``, a ação ``hud`` do núcleo) no tema wired; o ``WiredUI.screen("idle")`` devolve esta
tela quando a arte está instalada (``hud/images/telas/ocioso`` — o nome da pasta vem da arte — e
``atores``) e cai na ``StandbyScreen`` antiga se faltar alguma coisa (``criar`` devolve None;
``MAGI_NO_TELAS=1`` também desliga). O Cartão Noturno (``tela_cartao``) não é esta tela: é o overlay
(``hud/condessa_overlay.py``, estilo ``cartao``).

**A cena**: o quarto escuro com a janela (céu graduado pela hora, lua só à noite, cidade), o chão com o
brilho, os livros e a planta, na escala 9 px por célula (285×160 células, a tela inteira). A Condessa
(k = 2) no ponto de apoio do JSON, pelo estado comum (``condessa_estado``, o mesmo do palco e do
overlay): acordada ``sentada`` com a piscada; cochilando ``cochilar``; dormindo ``dormindo-sentada``
(com os Zz do próprio sprite). A gata Ayanami ao lado (k = 2, sentada de dia, deitada à tarde/noite).
Vivo (pela hora, ``tela_base.fase_em``): janelas da cidade, a planta balançando (copa e meio, ±1
célula, a copa atrasada; a base presa ao vaso), a poeira/vagalumes na luz (só à noite) e os atores. Textos nos
retângulos do JSON: "// MODO DISCRETO 控えめ", "Tudo em ordem, sem barulho.", o subtítulo pelo estado
dela e o aviso "Meta+M volta ao painel completo."; topo (sem o botão LEARNING) e rodapé do HUD
("META+M · CONDESSA · LOW PROFILE", ``tela_texto``).

**Desenho** (como o ``palco``): uma camada estática do tamanho do dispositivo (``QImage``) montada por
``tela_base.compor`` — fundo, camadas coladas 1:1, atores e a moldura/textos fixos (pré-desenhados em
imagens). Quando algo vivo muda (``scene_tick``) só o retângulo sujo é refeito nela, pela mesma
composição (pixel-idêntico à tela inteira refeita) e repintado; o ``paint`` só copia dela e desenha por
cima os grupos ao vivo (relógio, subtítulo, fala, cartões LAST SESSION e pareamento). O clique na
Condessa é o "face" (push-to-talk).
"""

from __future__ import annotations

import logging
import os
import random
import time
from datetime import datetime

from PySide6.QtCore import QRect, QRectF, QSize
from PySide6.QtGui import QColor, QImage, QPainter

from . import learning_rodape as LR
from . import learning_summary as lsum
from . import pairing_card as pcard
from . import sky as _sky
from . import tela_base as tb
from . import tela_texto as tt
from .main_screen import (
    F,
    Screen,
    Snapshot,
    dev_rect,
    draw_learning_rodape,
    learning_rodape_caixa,
    learning_rodape_cor,
    mq,
    wrapped,
)
from .tela_base import Faixa, Op, Sobre

log = logging.getLogger(__name__)

K_ATORES = 2  # a Condessa e a gata no Modo Discreto: 2 px do dispositivo por pixel do sprite (2560)
PLANTA_X = (243, 271)  # colunas da planta com 1 de folga para o balanço
DORMINDO = "dormindo-sentada"  # de madrugada: dormindo sentada, com os Zz do próprio sprite
SUB_REF = "A Condessa está de olho, quietinha."  # o tamanho do subtítulo é o desta frase no retângulo
SUBTITULOS = {
    "parada": "A Condessa está de olho, quietinha.",
    "cochilando": "A Condessa cochilou um pouquinho...",
    "dormindo": "A Condessa pegou no sono...",
    "listening": "A Condessa está ouvindo.",
    "thinking": "A Condessa está pensando...",
    "speaking": "A Condessa está falando.",
}


class Discreto(tb.CenaBase):
    NOME = "ocioso"

    def __init__(self, camadas: tb.Camadas, condessa: tb.Folha, gata: tb.Folha,
                 rng: random.Random | None = None) -> None:
        super().__init__(camadas, condessa, gata, rng)
        m = camadas.meta
        self.FUNDO = m.get("ambiente", "#0e0b16")
        self.textos = m["textos_tela"]
        self.janelas = tb.Janelas(m["janelas_cidade"], self.rng)
        self.particulas = [tuple(c) for c in m["particulas"]]
        self.piscas = tb.Piscas(len(self.particulas), self.rng)
        fx = {f["nome"]: (f["y0"], f["y1"]) for f in m["planta_faixas"]}
        self.faixas = [fx["base"], fx["meio"], fx["topo"]]  # da presa (vaso) para a ponta
        self.vento = tb.Vento(self.rng)
        self.balanco = tb.Balanco([Faixa(0.0, 0.0, 4.2, 0.0, maximo=0), Faixa(0.55, 0.0, 4.2, 0.7),
                                   Faixa(0.72, 0.35, 4.2, 0.7)], self.vento)
        self.cochilando = False
        self.humor: int | None = None
        self.sub = "parada"

    def grade_para(self, s: float) -> tb.Grade:
        corte = self.cam.meta.get("corte_tela_esquerda_px", 0)
        e = self.cam.meta.get("escala", 9)
        return tb.Grade(e * s, e * s, round(-corte * s), 0)

    def graduadas(self, fase: tb.Fase) -> dict:
        n = self.cam.np
        cx = self.cam.meta["camadas"]["ceu"]["caixa"]
        out = {"ceu": tb.graduar(n["ceu"], fase.looks, 0.5, (cx[1], cx[3]))}
        for c in ("cidade", "cidade_apagada"):
            out[c] = tb.graduar(n[c], fase.looks, 0.3, (cx[1], cx[3]), gradiente=False)
        return out

    def reiniciar(self, mono: float) -> None:
        f = self.fase
        self.janelas.iniciar(f.luzes, mono)
        self.piscas.iniciar(mono, f.noite)
        self.vento.rajadas = []
        self.balanco.niveis = (0, 0, 0)

    def estado(self, mono: float, magui: str | None) -> list[QRect]:
        """Pose e subtítulo pelo estado comum da Condessa (``condessa_estado``, o mesmo do palco e do
        overlay): dormindo → ``dormindo-sentada`` ("pegou no sono"); cochilando → ``cochilar``
        ("cochilou um pouquinho"); acordada → ``sentada`` ("de olho, quietinha", ou a fala: ouvindo,
        pensando, falando). O humor dá a cor do pontinho do subtítulo."""
        self.magui = magui
        e = self.estado_condessa(magui)
        self._estado_aplicado = (e.atividade, e.fala, e.humor)
        self.humor = e.humor
        self.cochilando = e.atividade == "dormindo"
        if e.fala != "nada":
            self.sub = {"ouvindo": "listening", "pensando": "thinking", "falando": "speaking"}[e.fala]
        else:
            self.sub = {"dormindo": "dormindo", "cochilando": "cochilando"}.get(e.atividade, "parada")
        if self.grade is None:
            return []
        ap = self.cam.meta["apoio"]
        k = K_ATORES * self.s
        pose = {"dormindo": DORMINDO, "cochilando": "cochilar"}.get(e.atividade, "sentada")
        sujos = self.condessa.definir(pose, k, self.pt(*ap["condessa"]["tela"]), mono)
        f = self.fase
        gata = "gato-sentado" if f.dia and e.atividade == "acordada" else "gato-deitado"
        sujos += self.gata.definir(gata, k, self.pt(*ap["gata"]["tela"]), mono)
        return sujos

    def planta_rect(self) -> QRect:
        return self.cel((PLANTA_X[0], self.faixas[2][0], PLANTA_X[1], self.faixas[0][1]))

    def particula_rect(self, i: int, dy: int) -> QRect:
        return self.cel(self.particulas[i], 0, dy)

    def tick(self, mono: float) -> tuple[list[QRect], float]:
        f = self.fase
        sujos, prazo = self.tick_atores(mono)
        trocas, t = self.janelas.tick(mono, f.luzes)
        prazo = min(prazo, t)
        sujos += [self.cel(self.janelas.caixas[i]) for i in trocas]
        mud, t = self.piscas.tick(mono, f.noite)
        prazo = min(prazo, t)
        for i, _, dy0, _, dy1 in mud:
            sujos += [self.particula_rect(i, dy0), self.particula_rect(i, dy1)]
        antes = self.balanco.niveis
        _, t = self.balanco.tick(mono)
        prazo = min(prazo, t)
        if self.balanco.niveis != antes:
            sujos.append(self.planta_rect())
        sujos += self.estado_mudou(mono)  # o estado comum (palco, Discreto e overlay iguais)
        return tb.unir(sujos), min(prazo, mono + 1.0)

    def ops(self) -> list[Op]:
        f = self.fase
        out: list[Op | None] = [self.op("ceu")]
        if f.lua:
            out.append(self.op("lua"))
        out.append(self.op("cidade_apagada"))
        for i in sorted(self.janelas.acesas):
            out.append(self.op("cidade", clip=self.cel(self.janelas.caixas[i])))
        out += [self.op("quarto"), self.op("chao_brilho"), self.op("livros")]
        for (y0, y1), n in zip(self.faixas, self.balanco.niveis, strict=True):
            clip = self.cel((PLANTA_X[0] - 1, y0, PLANTA_X[1] + 1, y1))
            out.append(self.op("planta", n, 0, clip=clip))
        out += self.atores_ops()
        if f.noite:
            for i, c in enumerate(self.particulas):
                if self.piscas.vis[i]:
                    dy = self.piscas.dy[i]
                    out.append(self.op("particulas", 0, dy, clip=self.cel(c, 0, dy)))
        return [o for o in out if o is not None]

    def sobre(self) -> list[Sobre]:
        x0, y0, _, _ = self.textos["rotulo_modo"]["rect"]
        _, _, x1, y1 = self.textos["aviso"]["rect"]
        r = self.rect(x0 - 10, y0 - 10, x1 - x0 + 40, y1 - y0 + 20)
        return [Sobre(r, lambda p: tt.discreto_fixos(p, round(tb.TELA_W * self.s), self.textos))]

    def subtitulo(self) -> str:
        return SUBTITULOS[self.sub]


# ====================================================================== a tela (view idle)


class _SemAnim:
    """A ``Screen`` cria um ``SceneAnimator``; esta tela não usa (o cenário é o dela)."""

    def set_sky(self, sky) -> None:
        pass


def _base(r: QRect | QRectF, k: float) -> QRectF:
    """Retângulo do espaço 2560 → base 1920 (k = 0,75)."""
    return QRectF(r.x() * k, r.y() * k, r.width() * k, r.height() * k)


B = 1920 / tb.TELA_W  # espaço 2560 → base 1920
# grupos ao vivo (espaço 2560): fala dela e os cartões
FALA = QRectF(256, 970, 842, 108)
SUMARIO = QRectF(256, 1106, 586, 133)
SUMARIO_PX, SUMARIO_LH = 13, 20.0


class TelaDiscreta(Screen):
    """A tela da view ``idle``: o Modo Discreto (ver o módulo)."""

    SCENE_KIND = "standby"
    summary = None  # () -> dict | None: resumo visível agora (o WiredUI liga, LM4.6)
    pairing = None  # () -> dict | None: card do código de pareamento (Y6.6c)

    def __init__(self, mascot=None, cena: Discreto | None = None, relogio=time.monotonic) -> None:
        super().__init__(mascot, anim=_SemAnim())
        self.cena = cena
        self.relogio = relogio
        self.fase: tb.Fase | None = None
        self._fase_min: tuple | None = None
        self._img: QImage | None = None
        self._img_chave: tuple | None = None
        self._txt: tuple | None = None  # (tamanho, textos fixos pré-desenhados)
        self.MASCOT_RECT = QRectF()
        self.SUMMARY_RECT = _base(SUMARIO, B)
        self._magui: str | None = "sleeping"

    # ---------------------------------------------------------------- hora

    def set_time(self, now: datetime) -> None:
        chave = (now.year, now.month, now.day, now.hour, now.minute)
        if chave == self._fase_min:
            return
        self._fase_min = chave
        self.sky = _sky.sky_at(now)
        self.fase = tb.fase_em(now, cartao=False)

    # ---------------------------------------------------------------- camada estática

    def _sobre(self, size: QSize) -> list[Sobre]:
        w = size.width()
        return [Sobre(tt.topo_rect(w), lambda p: tt.topo(p, w)),
                Sobre(tt.rodape_rect(w), lambda p: tt.rodape(p, w))] + self.cena.sobre()

    def _textos(self, size: QSize) -> list[Op]:
        """Moldura do HUD e textos fixos pré-desenhados (uma vez por tamanho) em imagens
        transparentes coladas como as camadas: o texto do Qt desenhado direto não sai sempre igual
        pixel a pixel entre uma composição e outra; uma imagem pronta sai."""
        chave = (size.width(), size.height())
        if self._txt is not None and self._txt[0] == chave:
            return self._txt[1]
        ops = []
        for so in self._sobre(size):
            r = so.rect.intersected(QRect(0, 0, size.width(), size.height()))
            if r.isEmpty():
                continue
            img = QImage(r.size(), QImage.Format.Format_ARGB32_Premultiplied)
            img.fill(0)
            q = QPainter(img)
            q.translate(-r.x(), -r.y())
            so.desenhar(q)
            q.end()
            ops.append(Op(img, r.topLeft()))
        self._txt = (chave, ops)
        return ops

    def _compor(self, rects: list[QRect], size: QSize) -> None:
        if self._img is None:
            return
        cena = self.cena
        ops = cena.ops() + self._textos(size)
        fundo = QColor(cena.FUNDO)
        p = QPainter(self._img)
        full = self._img.rect()
        for r in rects:
            tb.compor(p, r.intersected(full), fundo, ops)
        p.end()

    def _chave(self, size: QSize) -> tuple:
        return (size.width(), size.height(), self.fase.grad if self.fase else None)

    def _garantir(self, size: QSize, mono: float, magui: str | None = None) -> bool:
        """Camada estática em dia com tamanho e hora; True se foi refeita inteira (``magui``: o estado
        dela a usar se refizer)."""
        if self.fase is None:
            self.set_time(datetime.now())
        chave = self._chave(size)
        if self._img is not None and chave == self._img_chave:
            return False
        if magui is not None:
            self._magui = magui
        cena = self.cena
        cena.preparar(size, self.fase, mono)
        cena.estado(mono, self._magui)
        self._img = QImage(size, QImage.Format.Format_ARGB32_Premultiplied)
        self._img_chave = chave
        self._keys.clear()
        self._compor([self._img.rect()], size)
        self._mascote(size)
        return True

    def _mascote(self, size: QSize) -> None:
        r = self.cena.mascote_rect()
        s = self.scale(size)
        self.MASCOT_RECT = QRectF(r.x() / s, r.y() / s, r.width() / s, r.height() / s)

    def static_pixmap(self, size: QSize) -> QImage:
        self._garantir(size, self.relogio())
        return self._img

    def imagem(self) -> QImage | None:
        """A camada estática atual (testes e conferência)."""
        return self._img

    def _aplicar(self, snap: Snapshot, size: QSize, mono: float) -> list[QRect]:
        """Estado dela (dormindo, ouvindo…) → atores; refaz o que mudou na camada estática."""
        self._magui = snap.magui_state
        sujos = self.cena.estado(mono, snap.magui_state)
        if sujos:
            sujos = tb.unir(sujos)
            self._compor(sujos, size)
            self._mascote(size)
        return sujos

    # ---------------------------------------------------------------- Screen

    def groups(self) -> dict[str, list[QRectF]]:
        return {
            "clock": [mq(*tt.CLOCK)],
            "estado": [self._estado_rect()],
            "talk": [_base(FALA, B)],
            "learning_rodape": [self.learning_rect()],  # (2026-12-06) o clique do Learning Mode no rodapé
            "lm_summary": [self.SUMMARY_RECT],
            "pairing": [self.SUMMARY_RECT],
        }

    def learning_rect(self) -> QRectF:
        """(2026-12-06) O "LEARNING · " antes do "META+M · CONDESSA · LOW PROFILE" (base 1920)."""
        r = learning_rodape_caixa(tt.FOOT_RIGHT, tt.RODAPE_Y + 25)[1]
        return mq(r.x(), r.y(), r.width(), r.height())

    def _estado_rect(self) -> QRectF:
        x0, y0, x1, y1 = self.cena.textos["subtitulo"]["rect"]
        return QRectF(x0 * B, (y0 - 6) * B, (x1 - x0 + 380) * B, (y1 - y0 + 12) * B)

    def estado_texto(self) -> str:
        return self.cena.subtitulo()

    def group_key(self, name: str, snap: Snapshot, now: datetime) -> tuple:
        if name == "clock":
            return (now.strftime("%Y%m%d%H%M%S"),)
        if name == "estado":
            return (self.estado_texto(), self.cena.humor)
        if name == "talk":
            return (snap.caption,)
        if name == "lm_summary":
            return lsum.card_key(self.summary() if self.summary else None)
        if name == "pairing":
            return pcard.card_key(self.pairing() if self.pairing else None)
        if name == "learning_rodape":
            return (learning_rodape_cor(self.learning, self.learning.ultimo),)
        return ()

    def draw_group(self, name: str, p: QPainter, snap: Snapshot, now: datetime, s: float) -> None:
        if name == "clock":
            tt.relogio(p, now)
        elif name == "estado":
            from .condessa_estado import cor_humor
            tt.subtitulo(p, self.cena.textos["subtitulo"]["rect"], self.estado_texto(), SUB_REF,
                         cor_humor(self.cena.humor))
        elif name == "talk":
            if snap.caption:
                r = _base(FALA, B)
                wrapped(p, r, snap.caption, key="mono", px=15, line_h=22,
                        max_lines=max(1, int(r.height() // 22)), color_="#d6c4e8")
        elif name == "lm_summary":
            cur = self.summary() if self.summary else None
            if cur is not None:
                lsum.paint_card(p, self.SUMMARY_RECT, cur, px=SUMARIO_PX, line_h=SUMARIO_LH)
        elif name == "pairing":
            cur = self.pairing() if self.pairing else None
            if cur is not None:
                pcard.paint_card(p, self.SUMMARY_RECT, cur, px=SUMARIO_PX)
        elif name == "learning_rodape":
            p.save()
            p.scale(F, F)  # o rodapé é do espaço do mockup (``tela_texto.rodape``)
            draw_learning_rodape(p, tt.FOOT_RIGHT, tt.RODAPE_Y + 25,
                                 learning_rodape_cor(self.learning, self.learning.ultimo))
            p.restore()

    def hit_rects(self, snap: Snapshot | None = None) -> dict[str, QRectF]:
        # sem o botão LEARNING no topo: o do rodapé (2026-12-06); o clique nela é o "face" (``WiredUI.hit``)
        return {LR.ALVO: self.learning_rect()}

    def paint(self, p: QPainter, size: QSize, snap: Snapshot, now: datetime | None = None,
              mono: float | None = None, region: QRect | None = None) -> None:
        now = now or datetime.now()
        mono = self.relogio() if mono is None else mono
        self.set_time(now)
        if not self._garantir(size, mono, snap.magui_state) and snap.magui_state != self._magui:
            self._aplicar(snap, size, mono)
        self._snap = snap
        s = self.scale(size)
        full = QRect(0, 0, size.width(), size.height())
        dev = full if region is None else region.intersected(full)
        p.save()
        p.setClipRect(dev)
        p.drawImage(dev, self._img, dev)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.scale(s, s)
        for name, rects in self.groups().items():
            drs = [dev_rect(r, s) for r in rects]
            if not any(dev.intersects(d) for d in drs):
                continue
            self.draw_group(name, p, snap, now, s)
            if all(dev.contains(d.intersected(full)) for d in drs):
                self._keys[name] = self.group_key(name, snap, now)
        p.restore()

    def dirty_regions(self, snap: Snapshot, now: datetime | None = None,
                      size: QSize | None = None) -> list[QRect]:
        now = now or datetime.now()
        size = size or QSize(1920, 1080)
        self.set_time(now)
        mono = self.relogio()
        if self._garantir(size, mono, snap.magui_state):
            return [QRect(0, 0, size.width(), size.height())]
        out = self._aplicar(snap, size, mono) if snap.magui_state != self._magui else []
        s = self.scale(size)
        for name, rects in self.groups().items():
            if self._keys.get(name) != self.group_key(name, snap, now):
                out += [dev_rect(r, s) for r in rects]
        return out

    def mascot_tick(self, mono: float | None = None, size: QSize | None = None) -> tuple[QRect | None, float]:
        """O retrato não aparece aqui: o mascote segue vivo para as outras telas, sem pedir repintura
        (nem acordar o timer por ele)."""
        mono = self.relogio() if mono is None else mono
        self.mascot.tick(mono)
        return None, mono + 60.0

    def scene_tick(self, mono: float | None = None, size: QSize | None = None) -> tuple[list[QRect], float]:
        mono = self.relogio() if mono is None else mono
        size = size or QSize(1920, 1080)
        if self._img is None or self.fase is None or self._img_chave != self._chave(size):
            return [], mono + 0.5
        sujos, prazo = self.cena.tick(mono)
        full = QRect(0, 0, size.width(), size.height())
        sujos = [r.intersected(full) for r in sujos if not r.intersected(full).isEmpty()]
        if sujos:
            self._compor(sujos, size)
        learn, p2 = self._learning_tick(mono, size)  # o LEARNING do rodapé: só repinta (não recompõe)
        return sujos + learn, max(min(prazo, p2), mono + 0.02)


# ====================================================================== fábrica


def criar(mascot=None, rng: random.Random | None = None, relogio=time.monotonic) -> TelaDiscreta | None:
    """A tela do Modo Discreto, ou None se a arte faltar (o ``WiredUI`` cai na tela de espera antiga)."""
    if os.environ.get("MAGI_NO_TELAS") == "1" or not tb.ok("ocioso"):
        return None
    try:
        condessa, gata = tb.Folha("condessa"), tb.Folha("gata")
        rng = rng or random.Random()
        ocioso = Discreto(tb.Camadas("ocioso"), condessa, gata, random.Random(rng.random()))
    except Exception:  # noqa: BLE001 - arte faltando ou quebrada: fica a tela antiga
        log.exception("tela do Modo Discreto: arte não carregou; fica a tela de espera")
        return None
    return TelaDiscreta(mascot, ocioso, relogio)


__all__ = ["Discreto", "SUBTITULOS", "TelaDiscreta", "criar"]
