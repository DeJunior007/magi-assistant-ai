#!/usr/bin/env python3
"""Gera as folhas do cabelo solto da Condessa (``<folha>-cabelo.{png,json}``; quem lê:
``wired/cabelo_solto.py``).

Em cada quadro das folhas de ``images/condessa`` acha o cabelo (``visual_recolor.mascaras`` mais o contorno e
os fios finos) e o divide em passos de ~80 ms. Em cada passo o cabelo sai do lugar em pixels inteiros: a
raiz fica
parada e a ponta leva uma onda e o atraso de uma mola presa à cabeça. Nada é pintado: a folha guarda de
onde vem
cada pixel.

**Emendas.** A onda anda por uma fase, e a fase é amarrada nas trocas de tag pelas regras do próprio ator: uma
transição começa na fase do quadro do loop em que entra e acaba na fase do quadro em que devolve, e todo
quadro
idêntico a um do loop (onde a pressa corta) leva a fase dele. O atraso da mola parte do loop de origem e
chega ao de destino. O que é ligado por dissolve (``folhas.ponte``) fica livre.

    .venv/bin/python hud/tools/condessa_cabelo.py                  # grava as folhas
    .venv/bin/python hud/tools/condessa_cabelo.py --contato DIR    # tiras ampliadas para olhar
    .venv/bin/python hud/tools/condessa_cabelo.py --gifs DIR       # antes/depois de cada tag

Precisa de scipy e Pillow (só aqui; o HUD não usa). Rode de novo quando uma folha dela mudar.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from scipy import ndimage as nd  # noqa: E402
from wired import cabelo_solto as cs  # noqa: E402
from wired import condessa_ator as ator  # noqa: E402
from wired import visual_recolor as vr  # noqa: E402

PASSO_MS = 80
LAG_MAX, LAG_PASSO = 4.5, 2.0     # o maior atraso das pontas e o quanto ele muda por passo (px)
PERIODO_S = 2.8              # o tempo de uma onda inteira, no ritmo natural
VIZ = np.ones((3, 3), bool)
#: loop -> quadro em que a fase é zero (o de entrada); nos outros loops, o 0
FASE_ZERO = {"idle": 7, "idle-virada": 7}
LADO = {"idle-virada", "andar", "comecar", "parar", "virar", "desvirar", "adormecer", "dormindo", "acordar"}
#: ajuste por tag (``folha:tag``): amp = força da onda (px na ponta), ganho = quanto do atraso da mola entra
AJUSTE: dict[str, dict] = {
    "andar3:andar": {"amp": 2.0}, "pcsentada:em-pe": {"amp": 2.4}, "costas2:digitando": {"amp": 2.4},
    "fogueira:deitar": {"amp": 1.5, "ganho": .3}, "fogueira:erguer": {"amp": 1.5, "ganho": .3},
    "fogueira:dormindo-deitada": {"amp": 1.5, "ganho": .3}, "fogueira:virar-dormindo": {"amp": 1.5,
    "ganho": .3},
}
#: tags que não tocam por uma regra própria: (fase no começo, fase no fim); None = livre (dissolve) e
#: "loop:quadro" = a fase desse quadro do loop. As outras saem das regras do ator
PONTAS: dict[str, tuple] = {
    "comecar": ("idle:7", None), "parar": (None, "idle:7"), "falar": ("idle:7", "idle:7"),
    "terreno:parapeito-chegar": (None, "terreno:parapeito:0"),
    "terreno:parapeito-sair": ("terreno:parapeito:0", None), "terreno:petala": (None, None),
    "comer:comer-onigiri": (None, None), "comer:comer-mastigar": (0.0, 0.0), "comer:cha-segurar": (0.0, 0.0),
    "comer:tomar-cha": (0.0, 0.0), "fogueira:adormecer-sentada": ("fogueira:sentada:0", None),
    "fogueira:acordar": (None, "fogueira:sentada:1"), "escada:subir-escada": ("costas2:costas:1", 0.0),
    "escada:chegar-topo": (0.0, None), "escada:descer-escada": (None, 0.0),
    "escada:sair-escada": (0.0, "costas2:costas:5"),
}
#: loops sem regra (o ciclo da escada é curto: a onda fica parada e só a mola mexe)
CICLOS = {"escada:subir-escada-ciclo": 0, "escada:descer-escada-ciclo": 0}
FORA = {"fogueira:dormindo-sentada"}       # já tem cabelo ao vento próprio (``cabelo_dormindo``)
PARADAS = {"bocas"}                        # poses seguradas do plano B da fala: uma variante só


def mascara_cabelo(q: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(cabelo com o contorno e os fios, o que nunca sai do lugar: pele e olho)."""
    m = vr.mascaras(q)
    H, op = m["cabelo"], q[..., 3] > 0
    rgb = q[..., :3].astype(int)
    cores, inv = np.unique(q[..., :3].reshape(-1, 3), axis=0, return_inverse=True)
    pele = np.array([vr.familia(tuple(int(v) for v in c)) in ("pele", "rubor") for c in cores])
    fixo = pele[inv.reshape(op.shape)] & op | m["olho"]
    if not H.any():
        return H, fixo
    verde = m["verde"] | m["acabamento"] | m["emblema"]
    fora = nd.binary_dilation(~op, iterations=3)
    fio = op & ~m["olho"] & ~verde & (rgb.sum(2) < 260) & (rgb[..., 1] <= rgb[..., 0] + 6) & fora
    fio[np.nonzero(H.any(1))[0].max() + 3:] = False
    G = nd.binary_dilation(H, VIZ, iterations=10, mask=H | fio)
    lab, _n = nd.label(fio & ~H, VIZ)
    perto = nd.binary_dilation(H, iterations=4)
    for k in np.unique(lab[perto & (lab > 0)]):
        if (lab == k).sum() < 60:
            G |= lab == k
    # o contorno de 1-2 px entre o cabelo e o fundo, de qualquer cor escura (o da folha oficial é
    # esverdeado): sem
    # ele, a ponta recua e a linha fica para trás. O corpo (grosso) não entra
    resto = op & ~G
    fino = resto & ~nd.binary_opening(resto, VIZ) & ~fixo & (rgb.sum(2) < 200)
    for _ in range(2):
        G |= fino & nd.binary_dilation(G, VIZ) & nd.binary_dilation(~op, VIZ, iterations=2)
    return G, fixo


def raiz(H: np.ndarray) -> tuple[float, float]:
    ys = np.nonzero(H.any(1))[0]
    return float(np.nonzero(H[ys.min():ys.min() + 45])[1].mean()), float(ys.min())


def mola(P: np.ndarray, dur: list[int], laco: bool, L0=(0., 0.), L1=(0., 0.),
         f=1.5, z=.32) -> list[np.ndarray]:
    """O atraso das pontas (px) no meio de cada passo de cada quadro: uma mola presa à cabeça (``f`` em
    Hz)."""
    dt, w = .004, 2 * np.pi * f
    T = np.r_[0, np.cumsum(dur)] / 1000
    tot, c = T[-1], (T[:-1] + T[1:]) / 2
    tt = np.arange(0, tot, dt)
    if laco:
        X = np.stack([np.interp(tt, np.r_[c[-1] - tot, c, c[0] + tot], np.r_[P[-1:, k], P[:, k], P[:1, k]])
                      for k in (0, 1)], 1)
    else:
        X = np.stack([np.interp(tt, c, P[:, k]) for k in (0, 1)], 1)
    x, v, out = X[0] + np.asarray(L0, float), np.zeros(2), np.zeros_like(X)
    for _ in range(3 if laco else 1):
        for i, p in enumerate(X):
            v += (w * w * (p - x) - 2 * z * w * v) * dt
            x = x + v * dt
            out[i] = x - p
    if not laco:                       # chega ao atraso do loop seguinte, sem sumir de uma vez
        jan = min(.35, tot * .45)
        k = np.clip((tt - (tot - jan)) / jan, 0, 1)
        k = (k * k * (3 - 2 * k))[:, None]
        out = out * (1 - k) + np.asarray(L1, float) * k
    r = [np.array([out[min(len(out) - 1, int(t / dt))] for t in _passos(T[i], dur[i])])
         for i in range(len(dur))]
    # a pose às vezes salta de um quadro para o outro: a ponta não vai junto de uma vez, nem passa de LAG_MAX
    v = LAG_MAX * np.tanh(np.concatenate(r) / LAG_MAX)
    ant = v[-1] if laco else np.asarray(L0, float)
    for _ in range(2 if laco else 1):
        for i in range(len(v)):
            ant = v[i] = ant + np.clip(v[i] - ant, -LAG_PASSO, LAG_PASSO)
    return np.split(v, np.cumsum([len(x) for x in r])[:-1])


def _passos(t0: float, ms: int) -> np.ndarray:
    n = max(1, round(ms / PASSO_MS))
    return t0 + np.arange(n) * ms / 1000 / n


class Fases:
    """A fase da onda (em voltas) e a força dela em cada passo, amarradas nas emendas."""

    def __init__(self, mt: ator.Montagem) -> None:
        self.mt = mt
        # tag da folha -> os quadros dela (``QuadroM``), como estão no json
        self.fonte: dict[str, list] = {}
        self.lag: dict[str, list[np.ndarray]] = {}

    def durs(self, tag: str) -> list[int]:
        return [q.dur for q in self.quadros(tag)]

    def quadros(self, tag: str) -> list:
        return self.fonte.get(tag) or [self.mt.folha.quadros[i] for i in self.mt.folha.tags[tag].sequencia()]

    def ciclos(self, loop: str) -> int:
        return CICLOS.get(loop, max(1, round(sum(self.durs(loop)) / 1000 / PERIODO_S)))

    def do_loop(self, loop: str, i: int) -> float:
        d = self.durs(loop)
        t = np.r_[0, np.cumsum(d)]
        return self.ciclos(loop) * (t[i % len(d)] - t[FASE_ZERO.get(loop, 0)]) / t[-1]

    def amp(self, tag: str) -> float:
        return AJUSTE.get(tag, {}).get("amp", 4.0)

    def _ponta(self, v) -> tuple[float | None, float | None, np.ndarray]:
        """(fase, força, atraso) de uma ponta de ``PONTAS``."""
        if v is None:
            return None, None, np.zeros(2)
        if not isinstance(v, str):
            return v, None, np.zeros(2)
        loop, i = v.rsplit(":", 1)
        lag = self.lag[loop][int(i)][0] if loop in self.lag else np.zeros(2)
        return self.do_loop(loop, int(i)), self.amp(loop), lag

    def pontas(self, tag: str) -> tuple:
        if tag in PONTAS:
            return PONTAS[tag]
        r = self.mt.regras[tag]
        o, d = next(iter(r.de.items()))
        return f"{o}:{r.quadro_entrada % len(self.durs(o))}", f"{d}:{r.quadro_saida % len(self.durs(d))}"

    def tag(self, tag: str) -> tuple[list[np.ndarray], list[np.ndarray], np.ndarray, np.ndarray]:
        """(fase de cada passo de cada quadro, força, atraso no começo, atraso no fim)."""
        d = self.durs(tag)
        T = np.r_[0, np.cumsum(d)] / 1000
        A = self.amp(tag)
        if tag in self.mt.loops or tag in CICLOS:
            c, f0 = self.ciclos(tag), self.do_loop(tag, 0)
            return ([f0 + c * _passos(T[i], d[i]) / T[-1] for i in range(len(d))],
                    [np.full(len(_passos(T[i], d[i])), A) for i in range(len(d))], np.zeros(2), np.zeros(2))
        ini, fim = self.pontas(tag)
        (f0, a0, l0), (f1, a1, l1) = self._ponta(ini), self._ponta(fim)
        am = [(0., f0, a0)] if f0 is not None else []
        if isinstance(fim, str):       # os quadros idênticos aos do loop de destino levam a fase deles
            dest = fim.rsplit(":", 1)[0]
            seq = self.mt.folha.tags[tag].sequencia() if tag in self.mt.folha.tags else []
            for j, i in enumerate(seq if len(seq) == len(d) else []):
                n = self.mt.equivalentes.get(i, {}).get(dest)
                if n is not None and j and T[-1] - T[j] < 2.4:
                    am.append((T[j], self.do_loop(dest, n), a1))
        if f1 is not None:
            am.append((T[-1], f1, a1))
        if not am:
            am = [(0., 0., None)]
        t, f = [am[0][0]], [am[0][1]]              # os nós da fase
        ta, a = [am[0][0]], [am[0][2] or A]        # e os da força
        for k, (tk, fk, ak) in enumerate(am[1:], 1):
            if k == len(am) - 1 and len(t) > 1:      # a ponta manda: sai a âncora que faria a onda correr
                volta = (fk - f[-1] + .5) % 1 - .5
                if abs(volta) > 3 * (tk - t[-1]) / PERIODO_S + .03:
                    corta = t.pop()
                    f.pop()
                    a = [y for x, y in zip(ta, a, strict=True) if x < corta - .31]
                    ta = [x for x in ta if x < corta - .31]
            dt = tk - t[-1]
            fk = fk + round(f[-1] + dt / PERIODO_S - fk)
            volta = abs(fk - f[-1])
            if k < len(am) - 1 and volta > 2 * dt / PERIODO_S + .02:
                continue               # essa âncora faria a onda correr: só as pontas mandam
            if dt > .7:                # no meio do trecho, a força da própria tag (menor se a onda corre)
                ta += [t[-1] + .3, tk - .3]
                a += [A / max(1., volta * PERIODO_S / dt / 1.3)] * 2
            t.append(tk)
            f.append(fk)
            ta.append(tk)
            a.append(ak or A)

        def fase(x):
            y = np.interp(x, t, f)
            y = np.where(x < t[0], f[0] + (x - t[0]) / PERIODO_S, y)
            return np.where(x > t[-1], f[-1] + (x - t[-1]) / PERIODO_S, y)
        ps = [_passos(T[i], d[i]) for i in range(len(d))]
        return [fase(p) for p in ps], [np.interp(p, ta, a) for p in ps], l0, l1


def vista(tag: str) -> str:
    v = AJUSTE.get(tag, {}).get("vista")
    if v:
        return v
    if tag.startswith(("costas2:", "pcsentada:", "escada:")):
        return "costas"
    lado = tag in LADO or tag.startswith(("fogueira:", "terreno:", "comer:", "andar3:"))
    return "lado" if lado else "frente"


def deslocar(q: np.ndarray, H: np.ndarray, fixo: np.ndarray, vis: str, fase: float, amp: float, lag, ganho=.9,
             lim=7.) -> tuple[np.ndarray, np.ndarray]:
    """(o quadro com o cabelo fora do lugar, os códigos do mapa no canvas inteiro)."""
    h, w = H.shape
    cod = np.zeros((h, w), np.uint8)
    if not H.any():
        return q, cod
    ys, xs = np.nonzero(H.any(1))[0], np.nonzero(H.any(0))[0]
    y0, y1 = ys.min() + 48, ys.max()
    Y, X = np.mgrid[:h, :w].astype(float)
    s = np.clip((Y - y0) / max(y1 - y0, 30), 0, 1)
    s = s * s * (3 - 2 * s) * .6 + s * .4
    u = (X - xs.min()) / (np.ptp(xs) + 1)
    f = 2 * np.pi * fase
    dx = s * amp * (.75 * np.sin(f - 2.4 * s + 1.5 * u) + .35 * np.sin(2 * f - 3.6 * s + 5 * u))
    # de costas o cabelo é uma massa só: as mechas de dentro andam entre si
    if vis == "costas":
        dx += np.sqrt(s) * amp * .25 * np.sin(f - 3 * s + 9 * u)
    dx += np.clip(lag[0] * ganho, -lim, lim) * s
    dy = s * amp * .22 * np.sin(f - 2 * s + 3 * u) + np.clip(lag[1] * ganho * .8, -lim, lim) * s
    op = q[..., 3] > 0
    corpo = op & ~H
    claro = corpo & (q[..., :3].astype(int).sum(2) > 230)
    # encostado na mão ou na saia ele quase não anda: a ponta não se parte ali
    if claro.any():
        k = np.clip(.4 + nd.distance_transform_edt(~claro) / 32, .4, 1)
        dx, dy = dx * k, dy * k
    dx = np.clip(np.rint(dx), -cs.DX, cs.DX).astype(int)
    dy = np.clip(np.rint(dy), -cs.DY, cs.DY).astype(int)
    iy, ix = np.mgrid[:h, :w]
    sy, sx = iy - dy, ix - dx
    dentro = (sy >= 0) & (sy < h) & (sx >= 0) & (sx < w)
    sy, sx = np.clip(sy, 0, h - 1), np.clip(sx, 0, w - 1)
    sh, peg = H[sy, sx], fixo[sy, sx]
    troca = (H & ~peg) | (~op & sh)
    if vis != "frente":
        troca |= op & ~H & sh & ~nd.binary_dilation(fixo)
    # o cabelo que recua descobre o fundo, ou o casaco escuro sob a mecha que cai no peito; na beirada do
    # corpo (mão,
    # manga, saia) ele não arrasta o vizinho: fica encostado, sem fresta nem pontinho solto
    beira = nd.binary_dilation(~op, VIZ, iterations=10)
    troca &= ~claro[sy, sx] & ~(corpo[sy, sx] & beira) & dentro & ((dx != 0) | (dy != 0))
    o = q.copy()
    o[troca] = q[sy, sx][troca]
    cod[troca] = cs.codigo(dx, dy)[troca]
    lab, n = nd.label(o[..., 3] > 0, VIZ)        # o pontinho que se soltou do cabelo some
    if n > 1:
        c = np.bincount(lab.ravel())
        l0, _n0 = nd.label(op, VIZ)
        c0 = np.bincount(l0.ravel())
        for k in range(1, n + 1):
            if c[k] >= 14:
                continue
            z = lab == k
            if (c0[l0[z]] * (l0[z] > 0)).max() != c[k] and nd.binary_dilation(z, iterations=9)[H].any():
                o[z] = 0
                cod[z] = cs.FURO
    return o, cod


class Folha:
    """Os mapas de uma folha, sem repetir, empacotados em prateleiras numa PNG com paleta."""

    def __init__(self) -> None:
        self.mapas: list[tuple[int, int, np.ndarray]] = []
        self._n: dict[bytes, int] = {}
        self.tags: dict[str, list[list[int]]] = {}

    def mapa(self, cod: np.ndarray) -> int:
        ys, xs = np.nonzero(cod)
        if not len(ys):
            return -1
        y0, x0 = int(ys.min()), int(xs.min())
        c = cod[y0:ys.max() + 1, x0:xs.max() + 1]
        k = repr((y0, x0, c.shape)).encode() + c.tobytes()
        if k not in self._n:
            self._n[k] = len(self.mapas)
            self.mapas.append((x0, y0, c.copy()))
        return self._n[k]

    def gravar(self, folha_json: Path) -> None:
        larg, x, y, alt, lugar = 1024, 0, 0, 0, {}
        for i in sorted(range(len(self.mapas)), key=lambda i: -self.mapas[i][2].shape[0]):
            h, w = self.mapas[i][2].shape
            if x + w > larg:
                x, y, alt = 0, y + alt, 0
            lugar[i] = (x, y)
            x, alt = x + w, max(alt, h)
        im = np.zeros((y + alt or 1, larg), np.uint8)
        lista = []
        for i, (ox, oy, c) in enumerate(self.mapas):
            (sx, sy), (h, w) = lugar[i], c.shape
            im[sy:sy + h, sx:sx + w] = c
            lista.append([sx, sy, w, h, ox, oy])
        p = cs.ao_lado(folha_json)
        img = Image.fromarray(im, "P")
        d = cs._DESL                         # as cores só servem para olhar: vermelho = dx, verde = dy
        pal = np.stack([128 + d[:, 0] * 11, 128 + d[:, 1] * 25, np.full(256, 128)], 1)
        pal[cs.IGUAL], pal[cs.FURO] = (0, 0, 0), (255, 255, 255)
        img.putpalette(pal.astype(np.uint8).tobytes())
        img.save(p.with_suffix(".png"), optimize=True)
        p.write_text(json.dumps({"versao": cs.VERSAO, "imagem": p.with_suffix(".png").name,
                                 "passo_ms": PASSO_MS,
                                 "mapas": lista, "tags": self.tags}, separators=(",", ":")) + "\n",
                     encoding="utf-8")


def _tags_da_folha(p: Path, pref: str) -> tuple[dict[str, list], np.ndarray]:
    from wired.folhas import Montador
    m = Montador()
    m.add_folha(p, pref)
    return {t: m.tag(t) for t in m.tags}, np.array(Image.open(m.quadros[0].img).convert("RGBA"))


def gerar(so: str | None = None):
    """Rende (folha json, prefixo, tag, quadros, [[imagem de cada passo]], [[mapa de cada passo]])."""
    # a montagem de base, sem o cabelo
    orig, cs.ao_lado = cs.ao_lado, lambda p: Path(p).with_name("sem-cabelo")
    try:
        fs = Fases(ator.Montagem(str(ator.FOLHA_JSON), ator.TEMAS))
    finally:
        cs.ao_lado = orig
    folhas = {"": ator.FOLHA_JSON, **{f"{t}:": ator.FOLHA_DIR / t / f"{t}-sheet.json" for t in ator.TEMAS}}
    img, dono = {}, {}
    for pref, p in folhas.items():
        tags, img[pref] = _tags_da_folha(p, pref)
        if pref == "fogueira:":
            tags["fogueira:erguer"] = tags["fogueira:deitar"][::-1]     # (sintética) levanta da deitada
        fs.fonte.update(tags)
        dono.update(dict.fromkeys(tags, pref))
    memo: dict = {}

    def corpo(pref, q):
        k = (pref, q.x, q.y, q.w, q.h)
        if k not in memo:
            a = img[pref][q.y:q.y + q.h, q.x:q.x + q.w].copy()
            a[a[..., 3] == 0] = 0
            memo[k] = a, *mascara_cabelo(a)
        return memo[k]

    def loop(t):
        return t in fs.mt.loops or t in CICLOS or t == "andar3:andar"

    # os loops antes: a mola das transições parte deles
    for t in sorted(dono, key=lambda t: not loop(t)):
        if t in FORA or so and so not in t:
            if not (so and loop(t) and t not in FORA):
                continue
        pref, qs = dono[t], fs.quadros(t)
        cs_ = [corpo(pref, q) for q in qs]
        P = np.array([raiz(H) if H.any() else (0, 0) for _a, H, _f in cs_], float)
        if t in PARADAS:
            fases, amps = [np.zeros(1)] * len(qs), [np.full(1, 4.)] * len(qs)
            lags = [np.zeros((1, 2))] * len(qs)
        else:
            if t == "andar3:andar":
                fs.mt.loops.add(t)
            fases, amps, l0, l1 = fs.tag(t)
            lags = mola(P, [q.dur for q in qs], loop(t), l0, l1)
        if loop(t):
            fs.lag[t] = lags
        aj = AJUSTE.get(t, {})
        ims, cods = [], []
        for (a, H, f), fa, am, lg in zip(cs_, fases, amps, lags, strict=True):
            r = [deslocar(a, H, f, vista(t), x, y, z, aj.get("ganho", .9))
                 for x, y, z in zip(fa, am, lg, strict=True)]
            ims.append([o for o, _c in r])
            cods.append([c for _o, c in r])
        if not so or so in t:
            yield folhas[pref], pref, t, qs, cs_, ims, cods


FUNDO = (52, 46, 78)


def _sobre(a: np.ndarray, z: int) -> Image.Image:
    im = Image.fromarray(a)
    b = Image.new("RGB", im.size, FUNDO)
    b.paste(im, (0, 0), im)
    return b.resize((b.width * z, b.height * z), 0)


def _tira(cs_, ims, cods, z: int = 3) -> Image.Image:
    """Os três passos em que o cabelo mais sai do lugar (um de cada terço da tag), só a parte do cabelo."""
    todos = [(i, j) for i, r in enumerate(ims) for j in range(len(r))]
    peso = [float(np.abs(cs._DESL[cods[i][j]]).sum()) for i, j in todos]
    n, tira = len(todos), []
    for k in range(3):
        a, b = k * n // 3, max(k * n // 3 + 1, (k + 1) * n // 3)
        i, j = todos[a + int(np.argmax(peso[a:b]))]
        ys, xs = np.nonzero(cs_[i][1]) if cs_[i][1].any() else np.nonzero(cs_[i][0][..., 3])
        o = ims[i][j]
        tira.append(_sobre(o[max(0, ys.min() + 20):ys.max() + 8, max(0, xs.min() - 6):xs.max() + 7], z))
    W = Image.new("RGB", (sum(b.width + 4 for b in tira), max(b.height for b in tira)))
    x = 0
    for b in tira:
        W.paste(b, (x, 0))
        x += b.width + 4
    return W


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--contato", type=Path)
    ap.add_argument("--gifs", type=Path)
    ap.add_argument("--so", help="só as tags com este texto (não grava as folhas)")
    a = ap.parse_args(argv)
    saida: dict[Path, Folha] = {}
    for p, pref, t, qs, cs_, ims, cods in gerar(a.so):
        nome = t.replace(":", "-")
        if a.contato:
            a.contato.mkdir(parents=True, exist_ok=True)
            W = _tira(cs_, ims, cods)
            W.save(a.contato / f"{nome}.png")
        if a.gifs:
            a.gifs.mkdir(parents=True, exist_ok=True)
            fs, du = [], []
            alt, lar = max(c.shape[0] for c, _H, _f in cs_), max(c.shape[1] for c, _H, _f in cs_)
            for q, (c, _H, _f), r in zip(qs, cs_, ims, strict=True):
                for o in r:
                    par = np.zeros((alt, 2 * lar, 4), np.uint8)
                    par[:c.shape[0], :c.shape[1]], par[:c.shape[0], lar:lar + c.shape[1]] = c, o
                    fs.append(_sobre(par, 2))
                    du.append(max(20, round(q.dur / len(r))))
            fs[0].save(a.gifs / f"{nome}-antes-depois.gif", save_all=True, append_images=fs[1:],
                       duration=du, loop=0)
        f = saida.setdefault(p, Folha())
        f.tags[t[len(pref):]] = [[f.mapa(c) for c in r] for r in cods]
        print(f"{t}: {len(qs)} quadros, {sum(map(len, cods))} passos", flush=True)
    if not (a.so or a.contato):
        for p, f in saida.items():
            f.gravar(p)
            png = cs.ao_lado(p).with_suffix(".png")
            print(f"{png.name}: {len(f.mapas)} mapas, {png.stat().st_size} bytes "
                  f"+ json {cs.ao_lado(p).stat().st_size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
