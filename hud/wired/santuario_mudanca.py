"""A troca de cenário com **geometria nova** (SDD ``santuario-cenario-inteiro``, §3 e I5, com as decisões D1 e
D2 do Pedro): ela e os pets mudam de lugar **dentro da magia**, nunca secos.

Só vale quando a geometria muda (quarto ↔ cenário inteiro). Quem chama é a tela (``TelaSantuario``), no
``_troca_tick``, com a montagem nova já carregada (``Troca.para``):

1. **De pé** (antes da magia, até ``ESPERA_S``): ela sai do repouso (o diretor encerra a ação, como numa
   conversa) e o assento some com a animação dele; dormindo, não acorda. Os pets ficam.
2. **Areia** (a magia sai do peito dela, ``Troca.passo == ABRE``): se o lugar dela existe no mesmo canto, ela
   fica; senão vira areia e se remonta no lugar novo (``CondessaAtor.trocar_geometria``). Os pets à vista
   viram areia e se remontam na vaga deles; o que não tem lugar no cenário novo só some no ar.
3. **Tcham** (o fim da areia): o tcham da areia de cada um; a pose do final da magia espera ela chegar.

A cor da areia é a da magia (lilás, ``glitch_areia.LILAS``); a de glitch só com a roupa do Cyberpunk vestida
(``CondessaAtor.cores_da_areia``). Os pets e os elementos dela (a fogueira, o assento, a licença) são refeitos
na geometria nova (``condessa_pontos.criar``); o pet novo fica fora do palco até a areia dele chegar
(``AreiaPet``). O pet que não sabe pousar (o corvo, que vive nos poleiros) só some, e o novo entra sozinho,
como sempre.
"""

from __future__ import annotations

import logging

from PySide6.QtCore import QRect, QRectF
from PySide6.QtGui import QImage, QPainter

from . import glitch_areia as areia

log = logging.getLogger(__name__)

ESPERA_S = 4.0   # fase 1: quanto a magia espera ela ficar de pé


def visivel(pet) -> bool:
    """O pet está à vista (não saiu pela borda, não está escondido entrando)."""
    if getattr(pet, "_oculto", False):
        return False
    if hasattr(pet, "visivel"):
        return bool(pet.visivel)
    aqui = getattr(pet, "aqui", None)
    return aqui is not None and aqui() is not None


def _pets(elementos) -> list:
    """Os pets de chão (ou de poleiro): os que têm ``NOME``, desenho e lugar."""
    return [e for e in elementos if getattr(e, "NOME", "") and hasattr(e, "_imagem") and hasattr(e, "disp")]


def _foto(pet, s: float, o: tuple[float, float]) -> tuple[QImage, QRect] | None:
    try:
        img, r = pet._imagem(), pet.disp(s, o)
    except Exception:  # noqa: BLE001 - um pet estranho só não vira areia
        log.exception("mudança: a foto de %s falhou", getattr(pet, "NOME", pet))
        return None
    return (img, r) if not img.isNull() and not r.isEmpty() else None


class AreiaPet:
    """Um pet em areia (um ``palco.Elemento``): de onde ele estava até a vaga nova; no fim, o pet novo
    (``pet``) volta ao palco no lugar da areia. ``pet=None``: só some."""

    camada = "frente"
    plano = "ambiente"

    def __init__(self, ator, tp: areia.Teleporte, palco, pet=None, nome: str = "") -> None:
        self.ator, self.tp, self.palco, self.pet, self.NOME_AREIA = ator, tp, palco, pet, nome
        self._s, self._o = ator.escala_atual
        self._mono = tp.t0
        self._rect: QRectF | None = None
        self._rects: list[QRectF] = []
        self._visto = -1

    def _quadro_rect(self, mono: float) -> QRect | None:
        s, o = self.ator.escala_atual
        k = self.ator.escala_inteira(s)
        qd = self.tp.quadro(mono)
        if qd.imagem.isNull():
            return None
        x0, y0, x1, y1 = qd.caixa
        return QRect(round(o[0]) + (qd.x + x0) * k, round(o[1]) + (qd.y + y0) * k, max(1, (x1 - x0) * k),
                     max(1, (y1 - y0) * k))

    def _base(self, r: QRect | None) -> QRectF | None:
        if r is None:
            return None
        s, o = self.ator.escala_atual
        return QRectF((r.x() - o[0]) / s, (r.y() - o[1]) / s, r.width() / s, r.height() / s)

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        self._mono = mono
        if self.tp.acabou(mono):
            self._chegar()
            antes = [self._rect] if self._rect is not None else []
            self._rects, self._rect = antes, None
            return bool(antes), mono + 1.0
        r = self._base(self._quadro_rect(mono))
        q = self.tp.quadro_n(mono)
        mudou = q != self._visto
        self._visto = q
        self._rects = [x for x in (self._rect, r) if x is not None]
        self._rect = r
        return mudou, self.tp.prazo(mono)

    def _chegar(self) -> None:
        els = self.palco.elementos
        if self not in els:
            return
        i = els.index(self)
        els.remove(self)
        # só o pet da geração de agora (uma troca nova no meio refez os pets: este já não vale)
        if self.pet is not None and any(self.pet is x for x in getattr(self.palco, "_do_ator", ())):
            els.insert(i, self.pet)

    def rects(self) -> list[QRectF]:
        return list(self._rects)

    def paint(self, p: QPainter, mono: float, sky) -> None:
        t = p.worldTransform()
        s = t.m11() or 1.0
        o = (t.dx(), t.dy())
        k = self.ator.escala_inteira(s)
        qd = self.tp.quadro(mono)
        if qd.imagem.isNull():
            return
        p.save()
        p.resetTransform()
        dst = QRect(round(o[0]) + qd.x * k, round(o[1]) + qd.y * k, qd.imagem.width() * k,
                    qd.imagem.height() * k)
        p.drawImage(dst, qd.imagem)
        p.restore()


class Mudanca:
    """A mudança de uma troca: ``pronta`` (fase 1) e ``fazer`` (fase 2). Relógio injetado."""

    def __init__(self, palco, ator, geo, mono: float, espera: float = ESPERA_S) -> None:
        self.palco, self.ator, self.geo = palco, ator, geo
        self.ate = mono + espera
        self.feita = False
        self.destino: str | None = None
        self.areias: list[AreiaPet] = []
        d = getattr(ator, "diretor", None)
        if d is not None and hasattr(d, "sair_do_repouso"):
            d.sair_do_repouso()
        a = getattr(ator, "assento", None)
        if a is not None:
            a.pedir(False)

    def pronta(self, mono: float) -> bool:
        """Ela já pode virar areia: de pé (ou dormindo), ou passou a espera."""
        if self.feita or mono >= self.ate:
            return True
        try:
            return bool(self.ator.pronta_para_mudar())
        except Exception:  # noqa: BLE001
            log.exception("mudança: pronta_para_mudar falhou; segue")
            return True

    def fazer(self, mono: float) -> None:
        """(fase 2) Ela e os pets viram areia rumo à geometria nova; os elementos são refeitos nela."""
        if self.feita:
            return
        self.feita = True
        a, pc = self.ator, self.palco
        s, o = a.escala_atual
        velhos = [(p, _foto(p, s, o)) for p in _pets(pc.elementos) if visivel(p)]
        try:
            self.destino = a.trocar_geometria(self.geo, mono)
        except Exception:  # noqa: BLE001 - a vida dela segue na geometria de antes
            log.exception("mudança: trocar_geometria falhou")
            return
        pc.ator = a   # refaz os elementos dela (pets, fogueira, assento) na geometria nova
        lugar = a.destino_na(self.geo) if self.destino is None else self.destino
        novos = {p.NOME: p for p in _pets(pc.elementos)}
        cores = a.cores_da_areia()
        for velho, foto in velhos:
            if foto is None:
                continue
            novo = novos.get(velho.NOME)
            pousou = False
            if novo is not None and hasattr(novo, "pousar"):
                try:
                    pousou = bool(novo.pousar(lugar, mono))
                except Exception:  # noqa: BLE001
                    log.exception("mudança: %s não pousou", velho.NOME)
            self._areia(velho.NOME, foto, novo if pousou else None, mono, cores, s, o)

    def _areia(self, nome: str, foto, novo, mono: float, cores, s, o) -> None:
        a, pc = self.ator, self.palco
        k = a.escala_inteira(s)
        img, r = foto

        def canto(q: QRect) -> tuple[int, int]:
            return round((q.x() - o[0]) / k), round((q.y() - o[1]) / k)

        depois = b = None
        if novo is not None:
            f = _foto(novo, s, o)
            if f is None:
                novo = None
            else:
                depois, b = f[0], canto(f[1])
        try:
            semente = hash((nome, round(mono * 10))) & 0xffff
            tp = areia.Teleporte(img, canto(r), depois, b, mono, semente=semente, cores=cores)
        except ValueError:
            return
        el = AreiaPet(a, tp, pc, novo, nome)
        i = pc.elementos.index(novo) if novo is not None and novo in pc.elementos else len(pc.elementos)
        if novo is not None and novo in pc.elementos:
            pc.elementos.remove(novo)
        pc.elementos.insert(i, el)
        self.areias.append(el)


__all__ = ["ESPERA_S", "AreiaPet", "Mudanca", "visivel"]
