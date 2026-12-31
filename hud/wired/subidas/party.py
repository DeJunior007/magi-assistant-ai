"""party: os balões levam ela (``specs/condessa-companhia/subidas.md``).

Subir: os balões enchem um a um na mão dela até ela sair do chão; lá no alto eles batem no teto e estouram na
ordem, o último não aguenta, estoura também, e ela fica um instante parada no ar antes de cair no meio do
confete. Descer: de um balão só, de guarda-chuva, balançando como folha; perto do chão ele escapa e sai
soltando ar em volta dela até murchar. Cada balão é recortado do cacho pela cor; o que estava na frente leva o
contorno."""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

from . import _pancada as p
from .base import Cena, Ctx, Peca, arte

CACHO = (116, 174)
NO = 56  # o x do nó dos fios
#: cada balão: o meio dele no cacho e de onde sai o fio; na ordem em que enchem (ao contrário, estouram)
BALOES = {
    "laranja": ((57, 76), (57, 108)),
    "amarelo": ((88, 48), (69, 100)),
    "verde": ((92, 90), (78, 116)),
    "ouro": ((26, 48), (42, 92)),
    "azul": ((22, 90), (36, 116)),
    "vermelho": ((57, 24), (57, 108)),
}
OVO = (57.5, 75.0, 24.0, 27.5)  # o de laranja, que está na frente e aparece sozinho: meio e raios
FIOS = 108  # daqui para baixo, só fio (e os bicos)
PUNHO = (57, -221)  # o punho do ``pulinho``, dos pés
DEDOS = (-56, -167)  # os dedos juntos do ``terreno:petala`` 12
TETO = 174  # onde o painel começa: o teto do quarto
CORRIMAO = 98


@lru_cache(maxsize=2)
def _ler(dados: bytes) -> _Arte:
    return _Arte(np.frombuffer(dados, np.uint8).reshape(CACHO[1], CACHO[0], 4))


def _separar(px: np.ndarray) -> dict[str, np.ndarray]:
    """O cacho em balões: cada px vai para a cor dele; o contorno e o fio, para o balão mais perto."""
    c = px[..., :3].astype(int)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    op, cor = px[..., 3] > 0, c.max(2) - c.min(2) > 60
    y, x = np.mgrid[: px.shape[0], : px.shape[1]]
    dono = np.full(px.shape[:2], -1)
    nomes = list(BALOES)
    e = {
        "laranja": (r > 190) & (g > 60) & (g < 165) & (b < 90) & (abs(x - 57) < 25) & (y > 46),
        "verde": (g > r + 10) & (g > b + 20) & (x > 57),
        "azul": (b > r + 30) & (x < 57),
        "amarelo": (r > 150) & (g > 120) & (b < 200) & (x > 57) & (y < 80),
        "ouro": (r > 150) & (g > 120) & (b < 200) & (x <= 57) & (y < 80),
        "vermelho": (r > 120) & (g < 90) & (y < 50),
    }
    for n in ("vermelho", "ouro", "amarelo", "azul", "verde", "laranja"):
        dono[op & cor & e[n] & (y < 116)] = nomes.index(n)
    meio = np.array([BALOES[n][0] for n in nomes])
    raio = np.array([{"azul": 24, "verde": 24}.get(n, 22) for n in nomes])
    for yy, xx in zip(*np.nonzero(op & (dono < 0) & (y < FIOS + 9)), strict=True):  # contorno e sombra
        v = dono[max(0, yy - 3) : yy + 4, max(0, xx - 3) : xx + 4]
        v = v[v >= 0]
        if len(v):
            d = [
                abs(math.hypot(*(meio[k] - (xx, yy))) - raio[k]) if k in v else 1e9 for k in range(len(nomes))
            ]
            dono[yy, xx] = int(np.argmin(d))
    ox, oy, rx, ry = OVO
    ovo = ((x - ox) / rx) ** 2 + ((y - oy) / ry) ** 2 <= 1
    bico = (abs(x - ox) <= 6) & (y >= oy + ry - 3) & (y < FIOS)
    dono[(dono == 0) & (y < FIOS)] = nomes.index("vermelho")
    dono[op & (ovo | bico)] = 0
    fio = op & (y >= FIOS) & ((dono < 0) | (c.max(2) - c.min(2) < 40) & (c.min(2) > 90))
    for yy, xx in zip(*np.nonzero(fio | op & (dono < 0)), strict=True):
        f = min(1.0, max(0.0, (yy - 100) / 52))
        d = [abs(xx - p.entre(BALOES[n][1][0], NO, f)) + (3 if n == "vermelho" else 0) for n in nomes]
        dono[yy, xx] = 0 if yy > 150 else int(np.argmin(d))
    out = {}
    for k, n in enumerate(nomes):
        q = px.copy()
        q[dono != k] = 0
        out[n] = q
    dentro = np.pad(ovo, 1)
    beira = ovo & ~(dentro[:-2, 1:-1] & dentro[2:, 1:-1] & dentro[1:-1, :-2] & dentro[1:-1, 2:])
    traco = p.cores(px[:FIOS], 40)[-1]  # o contorno é o preto da própria arte
    out["laranja"][beira & op] = (*traco, 255)
    return out


def _encurtar(px: np.ndarray) -> np.ndarray:
    """O cacho com os fios mais curtos (as linhas de fio repetidas somem)."""
    h = px.shape[0]
    linhas = [*range(FIOS + 8), *range(FIOS + 8, 152, 3), *range(152, h, 2)]
    return px[linhas]


class _Arte:
    def __init__(self, px: np.ndarray) -> None:
        so = _separar(px)
        self.curto = {n: _encurtar(q) for n, q in so.items()}
        self.alto = next(iter(self.curto.values())).shape[0]
        self.um = so["laranja"]
        self.cor = {}
        for n, q in so.items():
            c = q[:FIOS][..., :3].astype(int)
            vivo = q[:FIOS][(q[:FIOS][..., 3] > 0) & (c.max(2) - c.min(2) > 60)]
            self.cor[n] = p.cores(vivo[None], 4) if len(vivo) else p.cores(px, 4)
        self.branco = p.cores(px[20:80, 8:22], 12)[0]
        fios = px[118:]
        self.po = tuple(p.cores(fios, 4))


class _Party(p.CenaDela):
    usa = ("baloes",)

    def __init__(self, ctx: Ctx, t0: float, a: _Arte, **tempos: float) -> None:
        super().__init__(ctx, t0, **tempos)
        self.arte = a
        self.lado = -1 if ctx.lado < 0 else 1
        self.graos: list[p.Grao] = []

    def confete(self, t: float, x: float, y: float, cores, n: int, v: float) -> list[p.Grao]:
        rng, out = self.ctx.rng, []
        for k in range(n):
            g, f = float(rng.uniform(0, math.tau)), float(rng.uniform(0.3, 1.0))
            c = cores[k % len(cores)]
            out.append(
                p.Grao(
                    t,
                    x,
                    y,
                    math.cos(g) * v * f,
                    math.sin(g) * v * f - v * 0.35,
                    min(self.duracao - 0.05 - t, float(rng.uniform(0.8, 1.6))),
                    2.4 if k % 3 else 3.4,
                    1.2,
                    (c, c),
                    g=300,
                    freio=2.4,
                )
            )
        return out


class Subir(_Party):
    ENCHE, CADA, LEVA, BATE = 0.12, 0.1, 0.85, 2.05
    ESTOURA = {"vermelho": 2.1, "ouro": 2.26, "azul": 2.36, "amarelo": 2.54, "verde": 2.64, "laranja": 3.1}
    SOLTA, POUSA = 3.28, 3.52

    def __init__(self, ctx: Ctx, t0: float, a: _Arte) -> None:
        self.fim = self.POUSA + 0.85
        super().__init__(
            ctx, t0, a, duracao=self.fim + 0.08, entra=self.POUSA, some=self.LEVA + 0.05, volta_ate=self.LEVA
        )
        b, rng = ctx.b, ctx.rng
        # os pés quando o balão de cima encosta no teto, e o mais alto que ela chega
        self.encosta = max(b[1] - 90, TETO + a.alto - PUNHO[1] + 13)
        self.alto = min(self.encosta - 40, b[1] - CORRIMAO - 14)
        for nome, q in self.ESTOURA.items():
            x, y = self._balao(nome, q)
            self.graos += self.confete(q, x, y, a.cor[nome][:3], 18, 330)
        todas = [c[k] for k in (0, 1) for c in a.cor.values()]
        for lado in (-1, 1):  # dois canhões de confete
            self.graos += self.confete(self.POUSA, b[0] + lado * 70, b[1] - 150, todas, 44, 620)
        self.graos += p.poeira(rng, self.POUSA, b[0], b[1], a.po, 14, 0.9)

    def _pes(self, t: float) -> tuple[float, float]:
        a, b = self.ctx.a, self.ctx.b
        if t < self.LEVA:  # cada balão a mais puxa um pouco
            return a[0], a[1]
        f = p.trecho(t, self.LEVA, self.BATE)
        x = p.entre(a[0], b[0], p.suave(f)) + 9 * math.sin(math.tau * 0.75 * (t - self.LEVA)) * (1 - f)
        if t < self.BATE:
            return x, p.entre(a[1], self.encosta, f**1.35)
        if t < 2.6:
            return b[0], p.entre(self.encosta, self.alto, p.freia(p.trecho(t, self.BATE, 2.5)))
        # um balão só não segura
        tranco = 7 * p.trecho(t, 2.6, 2.7) + 7 * p.trecho(t, 2.75, 2.85)
        return b[0], self.alto + tranco + 26 * p.acelera(p.trecho(t, 2.8, self.ESTOURA["laranja"]))

    def _canto(self, t: float) -> tuple[float, float]:
        """O canto de cima do cacho: o nó fica no punho dela."""
        x, y = self._pes(t)
        return x + PUNHO[0] - NO, y + PUNHO[1] + 6 - self.arte.alto

    def _balao(self, nome: str, t: float) -> tuple[float, float]:
        x, y = self._canto(t)
        (mx, my), _fio = BALOES[nome]
        return x + mx, max(TETO + 14, y + my)

    def _cacho(self, t: float) -> list[Peca]:
        x, y = self._canto(t)
        out = []
        for k, nome in reversed(list(enumerate(BALOES))):
            nasce = self.ENCHE + 0.1 + self.CADA * k
            if not nasce <= t < self.ESTOURA[nome]:
                continue
            q, dx, dy = self.arte.curto[nome], 0, 0
            f = p.trecho(t, nasce, nasce + 0.16)
            if f < 1:  # enche a partir do nó
                e = round((0.35 + 0.65 * p.freia(f)) * 8) / 8
                q = p.escalar(q, e)
                dx, dy = round(NO * (1 - e)), self.arte.alto - q.shape[0]
            else:  # cada um balança no seu tempo
                dx = round(1.4 * math.sin(3.1 * t + 1.7 * k))
                dy = round(1.4 * math.sin(2.3 * t + k))
            out.append(Peca(q, round(x) + dx, round(y) + dy))
        for nome, q in self.ESTOURA.items():
            if q <= t < q + 0.14:
                c = self.arte.cor[nome]
                out.append(
                    p.no_meio(
                        p.estrela(26 if t < q + 0.07 else 17, self.arte.branco, c[0]), *self._balao(nome, q)
                    )
                )
        return out

    def _ela(self, t: float) -> list[Peca]:
        a, b = self.ctx.a, self.ctx.b
        if t < self.ENCHE:
            return [self.ela(self.ctx.parada, a)]
        if t < self.ESTOURA["laranja"]:
            x, y = self._pes(t)
            if t < self.LEVA:
                i = 3 if t < self.ENCHE + 0.08 else 4 if t < 0.5 else 5
            else:
                i = 6 + int((t - self.LEVA) / 0.2) % 6 if t < self.ESTOURA["vermelho"] else 4
            frente = t >= self.LEVA and t < 2.5
            return [self.ela(self.corpo("pulinho", i), (x, y), 1.0, frente)]
        y = self._pes(self.ESTOURA["laranja"] - 0.001)[1] - 5
        if t < self.SOLTA:  # parada no ar: ela percebe antes de cair
            return [self.ela(self.corpo("expr2:surpresa", 6), (b[0], y))]
        if t < self.POUSA:
            f = p.trecho(t, self.SOLTA, self.POUSA)
            return [self.ela(self.corpo("expr2:surpresa", 8), (b[0], p.entre(y, b[1], p.acelera(f))))]
        dt = t - self.POUSA
        if dt < 0.12:
            return [self.ela(self.corpo(self.para_la("fogueira:sentar"), 4), b)]
        c = self.tocar(
            (
                (0.0, "expr2:rindo", 2),
                (0.1, "expr2:rindo", 5),
                (0.25, "expr2:rindo", 11),
                (0.4, "expr2:rindo", 14),
                (0.6, "expr2:rindo", 18),
                (0.7, "", 0),
            ),
            dt - 0.12,
        )
        return [self.ela(c, b)]

    def pecas(self, t: float) -> list[Peca]:
        return [*self._ela(t), *self._cacho(t), *p.graos(self.graos, t)]


class Descer(_Party):
    ENCHE, SOBE, PASSA, ESCAPA, POUSA, MURCHA = 0.2, 0.75, 1.3, 2.85, 3.1, 3.95

    def __init__(self, ctx: Ctx, t0: float, a: _Arte) -> None:
        self.fim = self.MURCHA + 0.45
        super().__init__(
            ctx, t0, a, duracao=self.fim + 0.05, entra=self.POUSA, some=self.SOBE + 0.1, volta_ate=self.SOBE
        )
        de, para, rng = ctx.a, ctx.b, ctx.rng
        self.alto = p.entre(de[0], para[0], 0.12), de[1] - CORRIMAO - 14
        self.solta = para[0], para[1] - 78
        self.graos = p.poeira(rng, self.POUSA, para[0], para[1], a.po, 14, 0.9)
        for k in range(26):  # o ar que ele solta
            q = self.ESCAPA + (self.MURCHA - self.ESCAPA) * k / 26
            (x, y), g = self._fuga(q), self._rumo(q)
            self.graos.append(
                p.Grao(
                    q,
                    x - 20 * math.cos(g),
                    y - 20 * math.sin(g),
                    -90 * math.cos(g),
                    -90 * math.sin(g),
                    0.3,
                    1.5,
                    4.0,
                    a.po,
                    freio=3.0,
                )
            )
        x, y = self._fuga(self.MURCHA)
        self.graos += self.confete(self.MURCHA, x, y, a.cor["laranja"][:3], 10, 150)

    def _fuga(self, t: float) -> tuple[float, float]:
        """O balão solto: voltas cada vez mais curtas em cima da cabeça dela."""
        f = p.trecho(t, self.ESCAPA, self.MURCHA)
        g = -math.pi / 2 + self.lado * math.tau * 2.1 * f
        raio = 120 * math.sin(math.pi * min(1.0, 0.08 + f * 0.92)) ** 0.7
        x0, y0 = self.solta[0] - self.lado * 56, self.solta[1] - 235
        x1, y1 = self.ctx.b[0], self.ctx.b[1] - 270
        k = p.trecho(f, 0, 0.3)
        return p.entre(x0, x1, k) + raio * math.cos(g), p.entre(y0, y1, k) + 0.42 * raio * math.sin(g)

    def _rumo(self, t: float) -> float:
        (x0, y0), (x1, y1) = self._fuga(t - 0.03), self._fuga(t + 0.03)
        return math.atan2(y1 - y0, x1 - x0) if t > self.ESCAPA + 0.03 else -math.pi / 2

    def _pes(self, t: float) -> tuple[float, float]:
        a = self.ctx.a
        if t < self.SOBE:
            return a
        if t < self.PASSA:
            f = p.suave(p.trecho(t, self.SOBE, self.PASSA))
            return p.entre(a[0], self.alto[0], f), p.entre(a[1], self.alto[1], f)
        f = p.trecho(t, self.PASSA, self.ESCAPA)
        g = math.tau * 1.5 * f  # como folha: para nas pontas, afunda no meio
        x = (
            p.entre(self.alto[0], self.solta[0], p.suave(f))
            + self.lado * 34 * math.sin(g) * math.sin(math.pi * f) ** 0.5
        )
        return x, p.entre(self.alto[1], self.solta[1], f + 0.035 * math.sin(2 * g))

    def _dedos(self):
        """Ela de dedos juntos na altura do rosto, sem a pétala."""
        chave = "dedos", 0
        if chave not in self._corpos:
            c = self.corpo("terreno:petala", 12)
            px, (rx, ry) = c.px.copy(), c.ref
            px[: max(0, ry - 170), : max(0, rx - 46)] = 0
            if self.lado > 0:
                px, rx = px[:, ::-1], px.shape[1] - rx
            self._corpos[chave] = type(c)(px, (rx, ry))
        return self._corpos[chave]

    def _balao(self, t: float) -> list[Peca]:
        q = self.arte.um
        if t < self.ENCHE:
            return []
        if t < self.ESCAPA:
            x, y = self._pes(t)
            f = p.trecho(t, self.ENCHE, self.ENCHE + 0.4)
            e = round((0.25 + 0.75 * p.freia(f)) * 10) / 10
            q = p.escalar(q, e) if e < 1 else q
            vx = self._pes(t + 0.05)[0] - self._pes(t - 0.05)[0] if t > self.SOBE + 0.05 else 0
            puxa = round(max(-7.0, min(7.0, vx * 0.8)))  # o balão vai um pouco à frente de quem pendura
            if puxa:
                linhas = np.arange(len(q))
                q2 = np.zeros((len(q), q.shape[1] + 14, 4), np.uint8)
                for yy in linhas:
                    d = 7 + round(puxa * (1 - yy / len(q)))
                    q2[yy, d : d + q.shape[1]] = q[yy]
                return [
                    Peca(q2, round(x - self.lado * DEDOS[0] - NO * e) - 7, round(y + DEDOS[1] + 6) - len(q2))
                ]
            return [Peca(q, round(x - self.lado * DEDOS[0] - NO * e), round(y + DEDOS[1] + 6) - len(q))]
        if t < self.MURCHA:
            f = p.trecho(t, self.ESCAPA, self.MURCHA)
            x, y = self._fuga(t)
            corpo = q[44:124]
            e = round((1 - 0.72 * f) * 12) / 12
            g = self.girada(f"solto{e}", p.escalar(corpo, e), math.degrees(self._rumo(t)) + 90)
            return [p.no_meio(g, x, y)]
        return []

    def _ela(self, t: float) -> list[Peca]:
        a, b = self.ctx.a, self.ctx.b
        if t < self.ENCHE:
            return [self.ela(self.ctx.parada if t < 0.1 else self.corpo(self.para_la("virar"), 3), a)]
        if t < self.ESCAPA:
            x, y = self._pes(t)
            sobe = 4 * math.sin(math.pi * p.trecho(t, 0.6, self.SOBE)) if t < self.SOBE else 0
            return [self.ela(self._dedos(), (x, y - sobe), 1.0, t >= self.PASSA - 0.05)]
        if t < self.POUSA:
            f = p.trecho(t, self.ESCAPA + 0.08, self.POUSA)
            return [
                self.ela(
                    self.corpo("expr2:surpresa", 6),
                    (b[0], p.entre(self.solta[1], b[1], p.acelera(f))),
                    1.0,
                    True,
                )
            ]
        dt = t - self.POUSA
        if dt < 0.12:
            return [self.ela(self.corpo(self.para_la("fogueira:sentar"), 4), b)]
        fuga = self.MURCHA - self.POUSA - 0.12
        c = self.tocar(
            (
                (0.0, "expr2:surpresa", 9),
                (0.35, "confused", 2),
                (0.5, "confused", 6),
                (fuga, "expr2:rindo", 2),
                (fuga + 0.1, "expr2:rindo", 5),
                (fuga + 0.32, "expr2:rindo", 18),
                (fuga + 0.42, "", 0),
            ),
            dt - 0.12,
        )
        return [self.ela(c, b)]

    def pecas(self, t: float) -> list[Peca]:
        return [*self._balao(t), *self._ela(t), *p.graos(self.graos, t)]


def criar(ctx: Ctx, t0: float) -> Cena | None:
    cacho = arte("party", "baloes")
    if not cacho or cacho[0].shape[:2] != CACHO[::-1]:
        return None
    return (Subir if ctx.sobe else Descer)(ctx, t0, _ler(cacho[0].tobytes()))
