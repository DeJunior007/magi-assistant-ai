"""A Condessa e a gata do Cartão Noturno do overlay, vivas: as poses sentadas e deitadas que já existem,
ligadas por clipes de passagem e gestos raros (``tela_cartao``).

- ``FolhaViva``: os quadros de ``images/condessa/<tema>`` por tag, comprimidos (só os últimos abertos), com
  o mesmo contrato da ``tela_base.Folha`` (``tags``, ``ids``, ``imagem``, ``apoio``). **``pixels`` é o ponto
  único por onde o cartão pega um quadro**: corpo, variante do cabelo (``cabelo``), boca da fala e dissolve
  saem de lá, e a luz (``cartao_luz.ator``) só entra depois.
- ``AtorVivo``: ``tag`` é o repouso de destino (``sentada``, ``dormindo-deitada``, ``gato-deitado``…) e muda
  na hora; o que aparece vai por uma fila de quadros (o clipe da passagem, ou o dissolve pontilhado de
  ``folhas.ponte`` quando não há clipe) até o laço do repouso. ``gesto`` toca um clipe e volta.
- ``VidaDela`` e ``VidaGata`` escolhem os gestos e o tempo deles.
"""

from __future__ import annotations

import json
import random
import zlib
from collections import OrderedDict
from collections.abc import Callable
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QImage

from . import cabelo_solto
from . import tela_base as tb
from .folhas import BAYER4

DIR = tb.IMAGES / "condessa"
PONTE = ((0.25, 70), (0.5, 70), (0.75, 70))  # o dissolve entre poses sem clipe: fração do novo, ms
BOCA_DX = 51  # do rosto virado da folha oficial ao rosto da fogueira sentada (o mesmo, pixel a pixel)
BOCA_DY = range(78, 84)
CABELO_CARONA_S = 0.08  # o cabelo muda junto com a chama; só acorda o cartão sozinho depois disto
CABELO_VAIVEM_MS = 160  # o passo do cabelo num quadro segurado além do tempo dele na folha


class FolhaViva:
    CACHE_MB = 8  # quadros prontos (com luz e boca) guardados: o laço dela dormindo × os níveis da chama
    CACHE_Z_MB = 3  # os que saíram dali, comprimidos (uns 6 KB cada): abrir custa 1/10 de refazer
    CACHE_PX = 12  # quadros crus abertos

    def __init__(self, json_path: Path, apoio: tuple[int, int], tags: tuple[str, ...], derivadas: dict,
                 bocas: bool = False) -> None:
        d = json.loads(json_path.read_text(encoding="utf-8"))
        img = tb.ler_png(json_path.parent / d["meta"]["image"])
        if img is None:
            raise FileNotFoundError(json_path)
        fr = d["frames"]
        faixas = {t["name"]: range(t["from"], t["to"] + 1) for t in d["meta"]["frameTags"]}
        usados = sorted({i for t in tags for i in faixas[t]})
        recortes, self._ref = {}, tuple(fr[usados[0]]["ref"])
        for i in usados:
            r = fr[i]["frame"]
            q = img[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]]
            anda = (self._ref[1] - fr[i]["ref"][1], self._ref[0] - fr[i]["ref"][0])
            recortes[i] = np.roll(q, anda, (0, 1))
        # o cabelo solto (``cabelo_solto``): os mapas de cada quadro e o tempo dele na folha
        self.mapas = cabelo_solto.Mapas()
        self._cabelos: dict[int, tuple[int, ...]] = {}
        self._dur = {i: int(fr[i]["duration"]) for i in usados}
        for t, quadros in self.mapas.carregar(json_path, {t: len(r) for t, r in faixas.items()}).items():
            self._cabelos.update(zip(faixas.get(t, ()), quadros, strict=False))
        cxs = [tb.caixa_alfa(q) for q in recortes.values()]
        for i in usados:  # as pontas passam um pouco do corpo parado
            for x, y, w, h in filter(None, (self.mapas.caixa(n, 0) for n in self._cabelos.get(i, ()))):
                cxs.append((x, y, x + w - 1, y + h - 1))
        x0, y0 = min(c[0] for c in cxs), min(c[1] for c in cxs)
        x1, y1 = max(c[2] for c in cxs) + 1, max(c[3] for c in cxs) + 1
        self.w, self.h = x1 - x0, y1 - y0
        self.apoio = (self._ref[0] - x0 + apoio[0], self._ref[1] - y0 + apoio[1])
        self._z: dict[int, bytes] = {}
        self._igual: dict[int, int] = {}
        vistos: dict[bytes, int] = {}
        for i, q in recortes.items():
            q = np.ascontiguousarray(q[y0:y1, x0:x1])
            k = self._igual[i] = vistos.setdefault(q.tobytes(), i)
            if k == i:
                self._z[i] = zlib.compress(q.tobytes(), 1)
        self.quadros = {t: [(i, int(fr[i]["duration"])) for i in faixas[t]] for t in tags}
        for nome, passos in derivadas.items():  # (tag, posição na tag, ms) de quadros que já existem
            self.quadros[nome] = [(self.quadros[t][n][0], ms or self.quadros[t][n][1]) for t, n, ms in passos]
        self.tags = self.quadros
        self.ids = {t: [self._igual[i] for i, _ in q] for t, q in self.quadros.items()}
        self._abertos: OrderedDict = OrderedDict()
        self._prontos: OrderedDict = OrderedDict()
        self._bytes = 0
        self._guardados: OrderedDict = OrderedDict()  # chave → (w, h, zlib dos pixels, x, y)
        self._bytes_z = 0
        self.corte = (x0, y0)  # onde o recorte daqui começa no canvas da folha
        self._bocas: dict[int, tuple[np.ndarray, int, int]] = {}
        self._rosto: dict[int, int] = {}
        if bocas:
            self._ler_bocas()

    def _ler_bocas(self) -> None:
        """A boca da fala é a da folha oficial; aqui se acha a altura do rosto em cada quadro sentado."""
        b = json.loads((DIR / "condessa-bocas.json").read_text(encoding="utf-8"))
        a = tb.ler_png(DIR / b["imagem"])
        o = json.loads((DIR / "condessa-sheet.json").read_text(encoding="utf-8"))
        folha = tb.ler_png(DIR / o["meta"]["image"])
        if a is None or folha is None:
            return
        for n in b["bocas"]["virada"]:
            if "folha" in n:
                f = n["folha"]
                self._bocas[n["nivel"]] = (a[f["y"]:f["y"] + f["h"], f["x"]:f["x"] + f["w"]].copy(),
                                           n["pos"]["x"] + BOCA_DX - self.corte[0], n["pos"]["y"] -
                                           self.corte[1])
        ini = next(t["from"] for t in o["meta"]["frameTags"] if t["name"] == "idle-virada")
        r = o["frames"][ini + 7]["frame"]
        alvo = folha[r["y"] + 86:r["y"] + 96, r["x"] + 50:r["x"] + 64]
        for i in self._z:
            q = self._cru(i)
            x, y = 50 + BOCA_DX - self.corte[0], 86 - self.corte[1]
            for dy in BOCA_DY:
                if np.array_equal(q[y + dy:y + dy + 10, x:x + 14], alvo):
                    self._rosto[i] = dy
                    break

    def _cru(self, i: int) -> np.ndarray:
        i = self._igual[i]
        a = self._abertos.get(i)
        if a is None:
            a = np.frombuffer(zlib.decompress(self._z[i]), np.uint8).reshape(self.h, self.w, 4)
            self._abertos[i] = a
            if len(self._abertos) > self.CACHE_PX:
                self._abertos.popitem(last=False)
        else:
            self._abertos.move_to_end(i)
        return a

    def dur(self, i: int) -> int:
        """O tempo do quadro ``i`` na folha, em ms."""
        return self._dur[i]

    def cabelo_em(self, i: int, ms: float, dur: float) -> tuple[int, float]:
        """(o mapa do cabelo do quadro ``i`` a ``ms`` do começo dele, em quantos ms muda); -1 = como é.

        No tempo da folha, os passos cobrem o quadro. Segurado bem além dele (as poses que o cartão demora),
        eles vão e voltam devagar: senão o cabelo ficaria parado."""
        cab = self._cabelos.get(i, ())
        n = len(cab)
        if n == 0:
            return -1, float("inf")
        if n > 1 and dur > 1.5 * self._dur[i]:
            k = int(ms / CABELO_VAIVEM_MS + 1e-6)
            v = k % (2 * n - 2)
            return cab[v if v < n else 2 * n - 2 - v], (k + 1) * CABELO_VAIVEM_MS - ms
        k = max(0, min(n - 1, int(ms * n / dur + 1e-6)))
        return cab[k], (k + 1) * dur / n - ms

    def tem_boca(self, i) -> bool:
        return isinstance(i, int) and self._igual[i] in self._rosto

    def pixels(self, q, boca: int = 0, cabelo: int = -1, iluminar=None) -> np.ndarray:
        """**O quadro dela** (h, w, 4 RGBA, sem luz): ``q`` = o quadro da folha, ou ``(a, b, t)`` = o dissolve
        pontilhado de ``a`` para ``b``; ``boca`` 0..4; ``cabelo`` = o mapa do cabelo (−1 = como é), que num
        dissolve é o de ``a`` (o de ``b`` é o primeiro dele: é de lá que ele segue)."""
        if isinstance(q, tuple):
            a, b, t = q
            ys, xs = np.mgrid[0:self.h, 0:self.w]
            usa_b = (BAYER4[(ys - self.apoio[1]) % 4, (xs - self.apoio[0]) % 4] + 0.5) / 16.0 < t
            lado = iluminar or (lambda x: x)  # luz antes do dissolve: o fio é do corpo, não dos furos
            cb = self.cabelo_em(b, 0.0, self._dur[b])[0]
            return np.where(usa_b[..., None], lado(self.pixels(b, cabelo=cb)),
                            lado(self.pixels(a, cabelo=cabelo)))
        a = self._cru(q)
        a = self.mapas.aplicar(a, cabelo, corte=self.corte)
        if boca and self.tem_boca(q) and boca in self._bocas:
            im, x, y = self._bocas[boca]
            y += self._rosto[self._igual[q]]
            a = a.copy()
            v = a[y:y + im.shape[0], x:x + im.shape[1]]
            v[im[..., 3] > 0] = im[im[..., 3] > 0]
        return a

    def chave(self, q):
        return (self.chave(q[0]), self.chave(q[1]), q[2]) if isinstance(q, tuple) else self._igual[q]

    def pronta(self, q, k: float, boca: int = 0, cabelo: int = -1, luz: tuple | None = None,
               iluminar: Callable[[np.ndarray], np.ndarray] | None = None) -> tuple[QImage, QPoint]:
        """O quadro na luz (``iluminar``, com a chave ``luz``), ampliado ``k`` vezes por vizinho mais
        próximo."""
        chave = (self.chave(q), k, boca if self.tem_boca(q) else 0, cabelo, luz)
        got = self._prontos.get(chave)
        if got is not None:
            self._prontos.move_to_end(chave)
            return got
        got = self._reabrir(chave)
        if got is None:
            got = self._montar(q, k, boca, cabelo, iluminar)
        self._prontos[chave] = got
        self._bytes += got[0].sizeInBytes()
        while self._bytes > self.CACHE_MB * 2**20 * max(1.0, k):
            velha, (img, pos) = self._prontos.popitem(last=False)
            self._bytes -= img.sizeInBytes()
            self._guardar(velha, img, pos)
        return got

    def _montar(self, q, k: float, boca: int, cabelo: int,
                iluminar: Callable[[np.ndarray], np.ndarray] | None) -> tuple[QImage, QPoint]:
        """A conta inteira de um quadro: abrir, cabelo, boca, luz e ampliação."""
        a = self.pixels(q, boca, cabelo, iluminar)
        if isinstance(q, tuple):
            iluminar = None  # os dois lados já vieram na luz
        c = tb.caixa_alfa(a)
        if c is None:
            got = (QImage(), QPoint(0, 0))
        else:
            x0, y0, x1, y1 = c
            a = a[y0:y1 + 1, x0:x1 + 1]
            img = tb.para_qimage(a if iluminar is None else iluminar(a))
            ox, oy = round(x0 * k), round(y0 * k)
            w, h = round((x1 + 1) * k) - ox, round((y1 + 1) * k) - oy
            if (w, h) != (img.width(), img.height()):
                img = img.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio,
                                 Qt.TransformationMode.FastTransformation)
            got = (img, QPoint(ox, oy))
        return got

    def _guardar(self, chave: tuple, img: QImage, pos: QPoint) -> None:
        """O quadro que saiu do cache aberto fica comprimido: o laço dela volta nele com a mesma luz."""
        if chave in self._guardados:
            self._guardados.move_to_end(chave)
            return
        if img.isNull():
            return
        z = zlib.compress(img.constBits(), 1)
        self._guardados[chave] = (img.width(), img.height(), z, pos.x(), pos.y())
        self._bytes_z += len(z)
        while self._bytes_z > self.CACHE_Z_MB * 2**20:
            self._bytes_z -= len(self._guardados.popitem(last=False)[1][2])

    def _reabrir(self, chave: tuple) -> tuple[QImage, QPoint] | None:
        g = self._guardados.get(chave)
        if g is None:
            return None
        self._guardados.move_to_end(chave)
        w, h, z, x, y = g
        img = QImage(zlib.decompress(z), w, h, w * 4, QImage.Format.Format_ARGB32_Premultiplied).copy()
        return img, QPoint(x, y)

    def imagem(self, tag: str, i: int, kx: float, ky: float) -> tuple[QImage, QPoint]:
        return self.pronta(self.quadros[tag][i][0], kx)


def folha_dela() -> FolhaViva:
    """Só as poses que cabem no quarto: sentada e deitada (em pé e no chá ela entraria na placa do estado)."""
    f = "fogueira"
    S, D, A = "sentada", "deitar", "acordar"
    de = {
        "erguer": [(D, i, 0) for i in range(9, -1, -1)],
        # os joelhos no queixo, de olho aberto: pensando
        "pensar": [(A, i, ms) for i, ms in ((2, 2600), (1, 130), (0, 90), (1, 110), (2, 1900), (1, 240),
                                            (2, 1500))],
        # vira o rosto para quem está na tela
        "olhar": [(D, 1, 90), (D, 2, 120), (D, 3, 2600), (D, 2, 120), (D, 1, 90)],
        "olhar-longo": [(D, 1, 90), (D, 2, 120), (D, 3, 5200), (D, 2, 120), (D, 1, 90)],
        "pernas": [(A, i, ms) for i, ms in ((14, 140), (13, 140), (12, 6500), (11, 420), (12, 3800),
                                            (13, 140), (14, 140))],
        "espreguicar": [(A, 14, 120), (A, 13, 120), *[(A, i, 0) for i in range(5, 16)]],
        "suspiro": [("cochilar", i, ms) for i, ms in ((1, 300), (2, 260), (3, 240), (4, 900), (3, 160),
                                                      (2, 200))],
        "piscar": [(S, i, ms) for i, ms in ((3, 40), (4, 120), (5, 80), (6, 200), (3, 40), (4, 110),
                                            (5, 80))],
    }
    tags = (S, "cochilar", D, "dormindo-deitada", "virar-dormindo", A)
    return FolhaViva(DIR / f / f"{f}-sheet.json", (-6, 1), tags, de, bocas=True)


def folha_gata() -> FolhaViva:
    L, V, E, T = "gato-levantar", "gato-virar", "gato-espreguicar", "gato-sentar"
    de = {
        "volta": [*[(L, i, 0) for i in range(4)], *[(V, i, 110) for i in range(5)], (V, 5, 2400),
                  *[(V, i, 110) for i in range(4, -1, -1)], *[(T, i, 0) for i in range(4)]],
        "estica": [*[(L, i, 0) for i in range(4)], *[(E, i, 0) for i in range(8)], *[(T, i, 0) for i in
        range(4)]],
    }
    tags = ("gato-sentado", "gato-deitado", "gato-dormindo", "gato-deitar", "gato-erguer", "gato-enrolar",
            "gato-acordar", L, V, E, T)
    return FolhaViva(DIR / "gato" / "gato-sheet.json", (0, 0), tags, de)


#: os clipes entre repousos (sem um deles: o dissolve)
CLIPES = {
    ("sentada", "dormindo-deitada"): ("deitar",), ("cochilar", "dormindo-deitada"): ("deitar",),
    ("dormindo-deitada", "sentada"): ("erguer",), ("dormindo-deitada", "cochilar"): ("erguer",),
    ("sentada", "cochilar"): (), ("cochilar", "sentada"): (),
    ("dormindo-deitada", "pensar"): ("erguer", None),
    ("gato-sentado", "gato-deitado"): ("gato-deitar",), ("gato-deitado", "gato-sentado"): ("gato-erguer",),
    ("gato-deitado", "gato-dormindo"): ("gato-enrolar",),
    ("gato-dormindo", "gato-deitado"): ("gato-acordar",),
    ("gato-sentado", "gato-dormindo"): ("gato-deitar", "gato-enrolar"),
    ("gato-dormindo", "gato-sentado"): ("gato-acordar", "gato-erguer"),
}


class AtorVivo(tb.Ator):
    """Um ``tela_base.Ator`` com passagens: ver o docstring do módulo."""

    def __init__(self, folha: FolhaViva) -> None:
        super().__init__(folha)
        self.fila: list[tuple] = []  # (quadro, ms) até o laço
        self.t_fila = 0.0
        self.q = None  # o quadro na tela
        self.boca = 0
        self._op: tuple | None = None
        self.gesto_atual: str | None = None
        self.cabelo = -1  # o mapa do cabelo solto na tela (``FolhaViva.cabelo_em``)
        self._cabelo_t = float("-inf")  # quando ele mudou
        self._cabelo_prox = float("-inf")  # quando muda de novo (nunca antes da carona)
        self.luz: tuple | None = None  # chave da luz e a conta (``tela_cartao`` põe)
        self.iluminar: Callable[[np.ndarray], np.ndarray] | None = None

    def _ponte(self, de, para) -> list[tuple]:
        if de is None or isinstance(de, tuple) or self.folha.chave(de) == self.folha.chave(para):
            return []
        return [((de, para, t), ms) for t, ms in PONTE]

    def _tocar(self, passos: list[tuple], mono: float) -> None:
        if passos and self.q is not None:
            passos = self._ponte(self._base(), passos[0][0]) + passos
        elif self.q is not None:
            passos = self._ponte(self._base(), self.folha.quadros[self.tag][0][0])
        self.fila, self.t_fila = passos, mono
        self.t0 = mono + sum(ms for _, ms in passos) / 1000
        self.i = 0

    def _base(self):
        """O quadro inteiro que está na tela (de um dissolve, o lado que já domina)."""
        q = self.q
        return (q[1] if q[2] >= 0.5 else q[0]) if isinstance(q, tuple) else q

    def definir(self, tag: str | None, k: float, apoio: QPoint, mono: float) -> list[QRect]:
        if (tag, k, apoio) == (self.tag, self.kx, self.apoio):
            return []
        antes, de = self.rect(), self.tag
        self.kx = self.ky = k
        lugar = QPoint(apoio) != self.apoio
        self.apoio = QPoint(apoio)
        if tag != de:
            self.tag = tag
            clipes = CLIPES.get((de, tag), ()) if self.gesto_atual is None else ()
            passos = [p for c in clipes if c for p in self.folha.quadros[c]]
            self.gesto_atual = None
            if self.q is None or lugar and de is None:
                self.fila, self.t0 = [], mono
            else:
                if passos and None in clipes:
                    passos += self._ponte(passos[-1][0], self.folha.quadros[tag][0][0])
                self._tocar(passos, mono)
        self._andar(mono)
        return [r for r in (antes, self.rect()) if not r.isEmpty()]

    def assentar(self, mono: float) -> None:
        """Direto no repouso, sem passagem (o cartão inteiro vai ser refeito)."""
        self.fila, self.t0, self.i, self.gesto_atual = [], mono, 0, None
        self._andar(mono)

    def gesto(self, tag: str, mono: float) -> None:
        self._tocar(list(self.folha.quadros[tag]), mono)
        fim = self._ponte(self.folha.quadros[tag][-1][0], self.folha.quadros[self.tag][0][0])
        self.fila += fim
        self.t0 += sum(ms for _, ms in fim) / 1000
        self.gesto_atual = tag
        self._andar(mono)

    def ocupado(self, mono: float) -> bool:
        return mono < self.t0

    def _andar(self, mono: float) -> float:
        """Acerta ``q`` para ``mono``; devolve quando muda de novo."""
        if self.tag is None:
            return mono + 3600
        antes = self.q
        if mono < self.t0 and self.fila:
            acc = self.t_fila
            for q, ms in self.fila:
                acc += ms / 1000
                self.q = q
                if mono < acc - 1e-9:
                    break
            dur, fim = ms / 1000, acc
        else:
            self.fila, self.gesto_atual = [], None
            self.i, fim = self._indice(mono)
            self.q, ms = self.folha.quadros[self.tag][self.i]
            dur = ms / 1000
        if isinstance(self.q, tuple):  # o dissolve parte do cabelo como ele estava
            de = self.q[0]
            if de != (antes[0] if isinstance(antes, tuple) else antes):
                self.cabelo = self.folha.cabelo_em(de, 0.0, self.folha.dur(de))[0]
            return fim
        if self.q == antes and 0 <= mono - self._cabelo_t < CABELO_CARONA_S - 0.005:
            return min(fim, self._cabelo_prox)  # acabou de mudar: a boca ou a chama acordou
        n, falta = self.folha.cabelo_em(self.q, (dur - max(0.0, fim - mono)) * 1000, dur * 1000)
        if n != self.cabelo or self.q != antes:
            self.cabelo, self._cabelo_t = n, mono
        self._cabelo_prox = max(self._cabelo_t + CABELO_CARONA_S, mono + falta / 1000)
        return min(fim, self._cabelo_prox)

    def tick(self, mono: float) -> tuple[bool, float]:
        antes = (self.q, self.cabelo)
        fim = self._andar(mono)
        return (self.q, self.cabelo) != antes, max(fim, mono + 0.005)

    def op(self) -> tb.Op | None:
        if self.tag is None or self.q is None:
            return None
        img, off = self.folha.pronta(self.q, self.kx, self.boca, self.cabelo, self.luz, self.iluminar)
        if img.isNull():
            return None
        chave = (id(img), self.apoio.x(), self.apoio.y())
        if self._op is None or self._op[0] != chave:  # cópia igual = o mesmo objeto (``mudancas``)
            self._op = (chave, tb.Op(img, self.rect().topLeft() + off))
        return self._op[1]


class VidaDela:
    """Os gestos dela por estado: raros parada, atentos ouvindo, um olhar no meio da fala."""

    PARADA = (("piscar", 5), ("olhar", 3), ("suspiro", 2), ("pernas", 2), ("espreguicar", 1))
    INTERVALO = {"parada": (18.0, 50.0), "ouvindo": (1.2, 3.5), "falando": (6.0, 14.0),
                 "dormindo": (90.0, 240.0)}

    def __init__(self, rng: random.Random) -> None:
        self.rng = rng
        self.modo = ""
        self.prox = 0.0
        self.ultimo = ""

    def tick(self, a: AtorVivo, modo: str, mono: float) -> float:
        if modo != self.modo:
            self.modo = modo
            espera = self.rng.uniform(*self.INTERVALO.get(modo, (9e3, 9e3)))
            self.prox = mono + (0.05 if modo == "ouvindo" else espera)
        if modo not in self.INTERVALO:
            return mono + 3600
        if a.ocupado(mono):
            self.prox = max(self.prox, a.t0 + self.rng.uniform(*self.INTERVALO[modo]))
        elif mono >= self.prox:
            if modo == "parada":
                nomes = [(n, p) for n, p in self.PARADA if n != self.ultimo]
                g = self.rng.choices([n for n, _ in nomes], [p for _, p in nomes])[0]
            else:
                g = {"ouvindo": "olhar-longo", "falando": "piscar", "dormindo": "virar-dormindo"}[modo]
            self.ultimo = g
            a.gesto(g, mono)
            self.prox = a.t0 + self.rng.uniform(*self.INTERVALO[modo])
        return self.prox


class VidaGata:
    """A gata decide a própria vida: ``base`` é a pose da hora; de vez em quando troca, dorme, dá a volta."""

    TROCA = (45.0, 130.0)

    def __init__(self, rng: random.Random) -> None:
        self.rng = rng
        self.base = ""
        self.pose = ""
        self.prox = 0.0

    def tick(self, a: AtorVivo, base: str, mono: float) -> tuple[str, float]:
        """(a pose de agora, quando pensa de novo)."""
        if base != self.base:
            self.base = self.pose = base
            self.prox = mono + self.rng.uniform(*self.TROCA)
        elif mono >= self.prox and base != "gato-dormindo" and not a.ocupado(mono):
            r = self.rng.random()
            if self.pose != base:
                self.pose = base
            elif r < 0.35 and base == "gato-sentado":
                a.gesto(self.rng.choice(("volta", "estica")), mono)
            elif r < 0.6:
                self.pose = "gato-dormindo"
            else:
                self.pose = "gato-deitado" if base == "gato-sentado" else "gato-sentado"
            self.prox = mono + self.rng.uniform(*self.TROCA)
        return self.pose, max(self.prox, mono + 0.05)


__all__ = ["AtorVivo", "CLIPES", "FolhaViva", "PONTE", "VidaDela", "VidaGata", "folha_dela", "folha_gata"]
