"""A gata do cartão do overlay sai e chega andando (pedido do Pedro, 2026-12-05: os pets chegam e saem
andando).

O cartão (``tela_cartao``) só tem a gata parada (sentada, deitada, dormindo). Para andar, usa a folha da gata
do HUD (``images/condessa/gato/gato-sheet.json``): é a mesma gata, no mesmo tamanho (o quadro 73×67 do cartão
é o 96×84 da folha recortado, e o apoio dos dois é o mesmo ponto dos pés), então os quadros entram 1:1 no
lugar dela (× a escala do cartão, por vizinho mais próximo, como o próprio cartão faz).

- **Saída**: ela levanta (erguer/levantar; dormindo, acorda antes), parte, anda alguns passos até a Condessa e
  para, a tempo de sumir no brilho junto com ela (``GATA_SAI_MAX``).
- **Entrada**: depois que a Condessa surge, ela entra pela direita (de trás da moldura do quarto), anda até o
  lugar dela, para e deita/senta/enrola como estava.

O x anda pelo ``avanco`` da folha (px do sprite por quadro: os pés não escorregam). Sem Qt de janela aqui.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QImage

from .tela_base import Op

FOLHA = Path(__file__).resolve().parents[1] / "images" / "condessa" / "gato" / "gato-sheet.json"
#: o tempo máximo da gata na saída (s): ela para antes de a magia a apagar
GATA_SAI_MAX = 1.0
#: na entrada ela começa a andar quando a Condessa já surgiu (s desde o começo da entrada)
GATA_ENTRA_T0 = 1.0
ANDAR_ENTRA_S = 0.68  # s por volta do andar na entrada (a folha anda a 0,72)
#: na saída, o teto de cada quadro por fase (o erguer da folha segura 0,54 s no último quadro)
TETO_SAI = {"gato-acordar": 0.05, "gato-erguer": 0.1, "gato-levantar": 0.1, "gato-partir": 0.07,
            "gato-parar": 0.06}
ANDAR_SAI_S = 0.56  # na saída, o teto de uma volta do andar
#: pose do cartão → como ela levanta (saída) e como se acomoda (entrada)
LEVANTA = {"gato-deitado": ("gato-erguer",), "gato-sentado": ("gato-levantar",),
           "gato-dormindo": ("gato-acordar", "gato-erguer")}
ACOMODA = {"gato-deitado": ("gato-deitar",), "gato-sentado": ("gato-sentar",),
           "gato-dormindo": ("gato-deitar", "gato-enrolar")}


def _caixa(img: QImage) -> tuple[int, int, int, int] | None:
    """(x0, y0, x1, y1) dos pixels visíveis."""
    im = img.convertToFormat(QImage.Format.Format_ARGB32)
    w, h = im.width(), im.height()
    a = np.frombuffer(im.constBits(), np.uint8, count=im.bytesPerLine() * h)
    a = a.reshape(h, im.bytesPerLine())[:, : w * 4].reshape(h, w, 4)[:, :, 3]
    ys, xs = np.nonzero(a)
    if not len(xs):
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


class FolhaGato:
    """A folha da gata do HUD: os quadros por tag, a duração, o ``avanco`` e o ponto dos pés (``ref``)."""

    def __init__(self, json_path: Path = FOLHA) -> None:
        d = json.loads(Path(json_path).read_text(encoding="utf-8"))
        self.sheet = QImage(str(Path(json_path).with_name(d["meta"]["image"])))
        if self.sheet.isNull():
            raise OSError(f"sem a folha da gata: {json_path}")
        self.frames = d["frames"]
        self.tags = {t["name"]: list(range(t["from"], t["to"] + 1)) for t in d["meta"]["frameTags"]}
        self.avanco = d["meta"].get("magi", {}).get("avanco", {})
        self._cache: dict[tuple, tuple[QImage, QPoint]] = {}

    def duracao(self, i: int) -> float:
        return self.frames[i]["duration"] / 1000

    def quadro(self, i: int, kx: float = 1.0, ky: float = 1.0) -> tuple[QImage, QPoint]:
        """O quadro ``i`` recortado aos pixels visíveis e ampliado (vizinho mais próximo): (imagem, canto dela
        em relação ao ponto dos pés). Mesma conta do ``tela_base.Folha.imagem`` e do ``Ator.rect``."""
        chave = (i, kx, ky)
        got = self._cache.get(chave)
        if got is None:
            f = self.frames[i]
            r = f["frame"]
            img = self.sheet.copy(r["x"], r["y"], r["w"], r["h"])
            cx = _caixa(img)
            rx, ry = f.get("ref", (r["w"] // 2, r["h"]))
            if cx is None:
                got = (QImage(), QPoint(0, 0))
            else:
                x0, y0, x1, y1 = cx
                base = img.copy(x0, y0, x1 - x0 + 1, y1 - y0 + 1)
                ox, oy = round(x0 * kx), round(y0 * ky)
                w, h = round((x1 + 1) * kx) - ox, round((y1 + 1) * ky) - oy
                if (w, h) != (base.width(), base.height()):
                    base = base.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio,
                                       Qt.TransformationMode.FastTransformation)
                got = (base, QPoint(ox - round(rx * kx), oy - round(ry * ky)))
            self._cache[chave] = got
        return got


_folha: FolhaGato | None = None


def folha() -> FolhaGato | None:
    """A folha (carregada uma vez); None se faltar (a gata some e aparece com o cartão, como antes)."""
    global _folha
    if _folha is None:
        try:
            _folha = FolhaGato()
        except (OSError, ValueError, KeyError):
            return None
    return _folha


@dataclass
class Passo:
    i: int  # quadro da folha
    t0: float  # s desde o começo da passagem
    dur: float
    x: int  # x do ponto dos pés (dispositivo)


class GataAndando:
    """O roteiro da gata numa passagem: ``op(t)`` dá a cópia de pixels dela no instante ``t`` (s desde o
    começo)."""

    def __init__(self, f: FolhaGato, passos: list[Passo], y: int, kx: float, ky: float,
                 clip: QRect | None = None, some_antes: bool = False) -> None:
        self.f = f
        self.passos = passos
        self.y = y
        self.kx, self.ky = kx, ky
        self.clip = clip
        self.some_antes = some_antes  # entrada: antes do 1º passo ela não está no quarto
        self.fim = passos[-1].t0 + passos[-1].dur if passos else 0.0

    def passo(self, t: float) -> Passo | None:
        if not self.passos or (self.some_antes and t < self.passos[0].t0):
            return None
        atual = self.passos[0]
        for p in self.passos:
            if p.t0 > t:
                break
            atual = p
        return atual

    def op(self, t: float) -> Op | None:
        p = self.passo(t)
        if p is None:
            return None
        img, off = self.f.quadro(p.i, self.kx, self.ky)
        if img.isNull():
            return None
        return Op(img, QPoint(p.x + off.x(), self.y + off.y()), self.clip)

    def andando(self, t: float) -> bool:
        return self.passo(t) is not None and t < self.fim


def _tags(f: FolhaGato, nomes) -> list[tuple[str, int]]:
    return [(n, i) for n in nomes for i in f.tags.get(n, [])]


def _dx(f: FolhaGato, nome: str, j: int) -> float:
    av = f.avanco.get(nome)
    return float(av[j]) if av is not None and j < len(av) else 0.0


def da_saida(f: FolhaGato, pose: str | None, apoio: QPoint, kx: float, ky: float) -> GataAndando | None:
    """Levanta, anda meia volta do ciclo para a esquerda (até a Condessa) e para, em até ``GATA_SAI_MAX``."""
    if pose not in LEVANTA:
        return None
    volta = f.tags.get("gato-andar", [])
    andar = volta[:len(volta) // 2]
    teto = {**TETO_SAI, "gato-andar": ANDAR_SAI_S / max(1, len(volta))}
    seq = _tags(f, LEVANTA[pose]) + _tags(f, ("gato-partir",)) + [("gato-andar", i) for i in andar] \
        + _tags(f, ("gato-parar",))
    durs = [min(f.duracao(i), teto.get(n, 0.1)) for n, i in seq]
    k = min(1.0, GATA_SAI_MAX / max(1e-6, sum(durs)))
    passos, t, x = [], 0.0, float(apoio.x())
    contagem: dict[str, int] = {}
    for (n, i), d in zip(seq, durs, strict=True):
        j = contagem.get(n, 0)
        contagem[n] = j + 1
        x -= _dx(f, n, j) * kx  # o passo do quadro vale quando ele entra (pés plantados)
        passos.append(Passo(i, t, d * k, round(x)))
        t += d * k
    return GataAndando(f, passos, apoio.y(), kx, ky)


def da_entrada(f: FolhaGato, pose: str | None, apoio: QPoint, kx: float, ky: float, clip: QRect,
               t0: float = GATA_ENTRA_T0) -> GataAndando | None:
    """Entra pela direita de ``clip`` (o quarto: some atrás da moldura), anda até ``apoio``, para e se
    acomoda."""
    if pose not in ACOMODA or not f.tags.get("gato-andar"):
        return None
    partir = f.tags.get("gato-partir", [])
    i0 = partir[0] if partir else f.tags["gato-andar"][0]
    img, off = f.quadro(i0, kx, ky)
    x_ini = clip.right() + 1 - off.x()  # o corpo todo fora do quarto
    dist = x_ini - apoio.x()
    if dist <= 0:
        return None
    fixos = sum(_dx(f, "gato-partir", j) for j in range(len(partir))) + sum(
        _dx(f, "gato-parar", j) for j in range(len(f.tags.get("gato-parar", []))))
    andar = f.tags["gato-andar"]
    seq = _tags(f, ("gato-partir",))
    soma, j = fixos * kx, 0
    while soma < dist or j % len(andar) not in (0, len(andar) // 2):  # termina num apoio do passo
        seq.append(("gato-andar", andar[j % len(andar)]))
        soma += _dx(f, "gato-andar", j % len(andar)) * kx
        j += 1
        if j > 400:
            break
    seq += _tags(f, ("gato-parar",))
    escala = dist / soma if soma > 0 else 1.0  # o passo ajustado para parar exatamente no lugar dela
    passos, t, x = [], t0, float(x_ini)
    contagem: dict[str, int] = {}
    for n, i in seq:
        jn = contagem.get(n, 0)
        contagem[n] = jn + 1
        x -= _dx(f, n, jn % max(1, len(f.tags.get(n, [1])))) * kx * escala
        d = ANDAR_ENTRA_S / len(andar) if n == "gato-andar" else f.duracao(i)
        passos.append(Passo(i, t, d, round(x)))
        t += d
    passos[-1].x = apoio.x()
    for _n, i in _tags(f, ACOMODA[pose]):
        passos.append(Passo(i, t, f.duracao(i), apoio.x()))
        t += f.duracao(i)
    return GataAndando(f, passos, apoio.y(), kx, ky, clip, some_antes=True)


def pose_do_cartao(viva) -> tuple[str | None, QPoint, float, float]:
    """(tag, apoio, kx, ky) da gata do cartão agora."""
    g = viva.c.gata
    return g.tag, QPoint(g.apoio), g.kx, g.ky


def quarto(viva) -> QRect:
    """O retângulo do quarto (a gata entra de trás da moldura, nunca fora do cartão)."""
    d = viva.c.dev.get("quarto")
    return QRect(d[1], d[0].size()) if d is not None else QRect(QPoint(0, 0), viva.size)


__all__ = ["FolhaGato", "GATA_ENTRA_T0", "GATA_SAI_MAX", "GataAndando", "Passo", "da_entrada", "da_saida",
           "folha", "pose_do_cartao", "quarto"]
