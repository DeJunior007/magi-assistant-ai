"""M0 do santuário vivo: mede nas camadas o que vai se mexer, a folga do parallax e o custo da tela.

    QT_QPA_PLATFORM=offscreen .venv/bin/python -I hud/tools/santuario_vivo_medir.py \
        [--previa scratch/santuario-vivo/m0/caixas.png] [--sem-custo]

Lê ``hud/images/santuario/{ceu,ambiente,molduras}.webp`` (QHD) e imprime o bloco "vivo" de
``hud/wired/santuario_pontos.py`` (px QHD), medido pelos pixels, não chutado:

- **lanternas**: numa janela em volta de cada uma, os pixels quentes e claros do vidro aceso dão a caixa do
  vidro; o centróide dos 10% mais claros dá a chama; o halo é o vidro com ``HALO_MARGEM`` px a mais;
- **tela do quiosque**: os pixels roxos claros da tela dentro da janela do terminal;
- **estandarte**: os pixels magenta do pano;
- **vasos**: o verde das folhas mais o vaso de terracota embaixo dele;
- **copa da sakura**: os pixels rosa;
- **flores e musgo**: componentes rosa/vermelho e verde da camada das molduras (opaca), agrupados;
- **lua**: o disco claro do céu (centro pelo centróide, raio pela área).

A folga do parallax é o maior deslocamento do ambiente em cada sentido que não deixa aparecer, fora das
molduras, pixel de fora da camada nem buraco do ambiente que fica escondido em repouso. A do céu é quanto a
camada do céu teria de crescer em cada borda para o céu andar ``FRACAO_CEU`` vezes isso.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "hud"))

from wired import santuario_pontos as sp  # noqa: E402

CAMADAS = RAIZ / "hud/images/santuario"
FRACAO_CEU = 3.6  # D1 do SDD (o santuario.py ganha este valor na V0)
HALO_MARGEM = 20  # px QHD em volta do vidro
PAD_FOLHAS = 3  # px QHD em volta das folhas medidas (as pontas claras escapam da máscara verde)
OPACO = 230  # alfa a partir do qual a moldura esconde (os vidros escuros dos painéis têm 240 = 94%)

#: janelas de busca (x0, y0, x1, y1) em px QHD, uma por peça
JANELAS_LANTERNA = {
    "cima-esq": (960, 270, 1021, 360),  # a placa começa em x 1022
    "cima-dir": (1510, 270, 1580, 360),
    "poste-esq": (800, 670, 860, 750),
    "poste-meio": (1480, 670, 1540, 750),
    "poste-dir": (1815, 690, 1850, 745),  # meio escondida pelo trilho da escada (x ≥ 1851)
    "parede-dir": (2010, 670, 2070, 750),
}
JANELA_QUIOSQUE = (1640, 755, 1750, 835)
JANELA_ESTANDARTE = (1570, 150, 1740, 410)
JANELAS_VASO = {  # justas em volta de cada planta (as vizinhas e as trepadeiras ficam de fora)
    "cima-esq": (790, 310, 935, 440),
    "cima-meio": (1575, 395, 1695, 545),  # quase toda atrás do guarda-corpo de cima
    "cima-dir": (1850, 245, 1995, 450),
    "baixo-esq": (850, 745, 975, 880),
    "baixo-dir": (1755, 760, 1860, 910),
}
JANELA_SAKURA = (700, 150, 1010, 330)
JANELA_LUA = (1250, 0, 1750, 450)
#: o canto de baixo à direita (é do **ambiente**: a moldura é transparente ali) e a planta florida dele
JANELA_FLORES = (2300, 900, 2560, 1440)
JANELA_PLANTA_FLORIDA = (2440, 960, 2560, 1110)


def carregar(pasta: Path = CAMADAS) -> dict[str, np.ndarray]:
    return {
        n: np.asarray(Image.open(pasta / f"{n}.webp").convert("RGBA")).astype(np.int32)
        for n in ("ceu", "ambiente", "molduras")
    }


def composto(c: dict[str, np.ndarray]) -> Image.Image:
    img = Image.fromarray(c["ceu"].astype(np.uint8))
    for n in ("ambiente", "molduras"):
        img = Image.alpha_composite(img, Image.fromarray(c[n].astype(np.uint8)))
    return img


def _canais(rgb: np.ndarray, janela):
    x0, y0, x1, y1 = janela
    w = rgb[y0:y1, x0:x1]
    r, g, b = w[..., 0], w[..., 1], w[..., 2]
    return r, g, b, (299 * r + 587 * g + 114 * b) // 1000


def _caixa(m: np.ndarray, janela, minimo: int = 1) -> tuple[int, int, int, int] | None:
    """Caixa (x, y, w, h) dos componentes de ``m`` com pelo menos ``minimo`` px."""
    lab, n = nd.label(m)
    if n == 0:
        return None
    tam = nd.sum(m, lab, range(1, n + 1))
    keep = np.isin(lab, [i + 1 for i, t in enumerate(tam) if t >= minimo])
    ys, xs = np.nonzero(keep)
    if len(xs) == 0:
        return None
    return (
        int(xs.min() + janela[0]),
        int(ys.min() + janela[1]),
        int(xs.max() - xs.min() + 1),
        int(ys.max() - ys.min() + 1),
    )


def _maior(m: np.ndarray) -> np.ndarray:
    lab, n = nd.label(m)
    if n == 0:
        return m
    return lab == (int(np.argmax(nd.sum(m, lab, range(1, n + 1)))) + 1)


def lanternas(rgb: np.ndarray, mold_a: np.ndarray) -> dict[str, dict]:
    out = {}
    for nome, jan in JANELAS_LANTERNA.items():
        r, g, b, lum = _canais(rgb, jan)
        quente = (r > 200) & (r - b > 60) & (lum > 140)
        lab, n = nd.label(quente)  # os painéis acesos são altos; os filetes do chapéu e da base, não
        altos = [i + 1 for i, o in enumerate(nd.find_objects(lab)) if o[0].stop - o[0].start >= 8]
        quente = np.isin(lab, altos)
        vidro = _caixa(quente, jan, minimo=6)
        assert vidro, nome
        top = quente & (lum >= np.percentile(lum[quente], 90))
        ys, xs = np.nonzero(top)
        chama = (int(round(xs.mean())) + jan[0], int(round(ys.mean())) + jan[1])
        x, y, w, h = vidro
        halo = (x - HALO_MARGEM, y - HALO_MARGEM, w + 2 * HALO_MARGEM, h + 2 * HALO_MARGEM)
        coberto = float((mold_a[y : y + h, x : x + w] >= OPACO).mean())
        out[nome] = {"vidro": vidro, "chama": chama, "halo": halo, "coberto": round(coberto, 2)}
    return out


def quiosque_tela(rgb: np.ndarray):
    """O vidro roxo da tela (sem a moldura do monitor nem as janelas da cidade atrás)."""
    r, g, b, lum = _canais(rgb, JANELA_QUIOSQUE)
    m = (b > 150) & (b - g > 60) & (r > 70)
    m = _maior(nd.binary_opening(m, iterations=2))  # some com os filetes de 1–3 px da moldura
    return _caixa(m, JANELA_QUIOSQUE)


def estandarte(rgb: np.ndarray):
    r, g, b, lum = _canais(rgb, JANELA_ESTANDARTE)
    m = (r - g > 60) & (r > b - 10) & (r > 90)
    return _caixa(_maior(nd.binary_closing(m, iterations=2)), JANELA_ESTANDARTE)


def vasos(rgb: np.ndarray) -> dict[str, dict]:
    """Por vaso: a caixa das folhas (o que balança, com ``PAD_FOLHAS`` de margem) e o pé, (x do meio,
    y da boca do vaso), o pivô do balanço."""
    out = {}
    for nome, jan in JANELAS_VASO.items():
        r, g, b, lum = _canais(rgb, jan)
        folha = ((g > r + 8) & (b < g + 30) & (g > 30)) | ((g > 90) & (abs(r - g) < 25) & (b < g - 20))
        folha = nd.binary_opening(folha)  # tira os pixels soltos do musgo e das trepadeiras
        fx, fy, fw, fh = _caixa(folha, jan, minimo=15)
        p = PAD_FOLHAS
        folhas = (fx - p, fy - p, fw + 2 * p, fh + 2 * p)
        # boca do vaso: a 1ª linha abaixo do meio das folhas com ≥ 60% de terracota no terço central
        terra = (r > 110) & (r - g > 40) & (r - b > 10) & (lum < 200)
        c0, c1 = fx + fw // 3 - jan[0], fx + 2 * fw // 3 - jan[0]
        ys = np.nonzero(folha)[0]
        boca = None
        for y in range(int(ys.mean()), terra.shape[0]):
            if terra[y, c0:c1].mean() >= 0.6:
                boca = y + jan[1]
                break
        out[nome] = {"folhas": folhas, "pe": (fx + fw // 2, boca)}
    return out


def sakura(amb: np.ndarray, mold_a: np.ndarray):
    """A copa rosa, na camada do ambiente e só onde a moldura não cobre (o resto não aparece)."""
    r, g, b, lum = _canais(amb, JANELA_SAKURA)
    x0, y0, x1, y1 = JANELA_SAKURA
    m = (r > 140) & (b > 110) & (r - g > 70) & (mold_a[y0:y1, x0:x1] < OPACO)
    return _caixa(nd.binary_closing(m, iterations=3), JANELA_SAKURA, minimo=40)


def planta_florida(rgb: np.ndarray):
    """As folhas e os botões da planta florida do canto (o que balança), acima dos cachos roxos."""
    r, g, b, lum = _canais(rgb, JANELA_PLANTA_FLORIDA)
    folha = ((g > r + 8) & (b < g + 30) & (g > 30)) | ((g > 90) & (abs(r - g) < 25) & (b < g - 20))
    return _caixa(nd.binary_opening(folha), JANELA_PLANTA_FLORIDA, minimo=15)


def flores(rgb: np.ndarray, minimo: int = 80) -> list[tuple]:
    """Os cachos rosa e roxos do canto de baixo à direita (caixas por cacho, juntando os vizinhos)."""
    r, g, b, lum = _canais(rgb, JANELA_FLORES)
    rosa = (r > 140) & (b > 110) & (r - g > 60) & (b - g > 50)  # b − g tira a madeira laranja
    roxo = (b > 170) & (b - g > 110) & (r > 60)
    m = nd.binary_opening(rosa | roxo, iterations=2)  # sem os filetes rosa da pedra e da linha de baixo
    lab, n = nd.label(nd.binary_dilation(m, iterations=6))
    out = []
    for i, sl in enumerate(nd.find_objects(lab)):
        sub = m[sl] & (lab[sl] == i + 1)
        ys, xs = np.nonzero(sub)
        if sub.sum() >= minimo and min(np.ptp(xs), np.ptp(ys)) >= 14:  # o filete da pedra tem ~11 px
            x0, y0 = sl[1].start + xs.min() + JANELA_FLORES[0], sl[0].start + ys.min() + JANELA_FLORES[1]
            out.append((int(x0), int(y0), int(np.ptp(xs) + 1), int(np.ptp(ys) + 1)))
    return sorted(out)


def musgo(mold: np.ndarray, minimo: int = 150, juntar: int = 6) -> list[tuple]:
    """Tufos de musgo verde na camada das molduras (opaca), agrupados a ``juntar`` px."""
    r, g, b, a = (mold[..., i] for i in range(4))
    m = (a >= 200) & (g > r + 12) & (g > b + 5) & (g > 70)
    lab, n = nd.label(nd.binary_dilation(m, iterations=juntar))
    out = []
    for i, sl in enumerate(nd.find_objects(lab)):
        sub = m[sl] & (lab[sl] == i + 1)
        if sub.sum() < minimo:
            continue
        ys, xs = np.nonzero(sub)
        out.append(
            (
                int(sl[1].start + xs.min()),
                int(sl[0].start + ys.min()),
                int(xs.max() - xs.min() + 1),
                int(ys.max() - ys.min() + 1),
            )
        )
    return sorted(out)


def lua(ceu: np.ndarray):
    """Centro e raio do disco (lum > 200, buracos fechados) e o raio do brilho em volta: onde a média do
    anel fica a menos de 4 níveis da do anel de 2,4 raios."""
    r, g, b, lum = _canais(ceu, JANELA_LUA)
    m = _maior(nd.binary_fill_holes(lum > 200))
    ys, xs = np.nonzero(m)
    cx, cy = xs.mean(), ys.mean()
    raio = float(np.sqrt(m.sum() / np.pi))
    yy, xx = np.indices(lum.shape)
    dist = np.hypot(xx - cx, yy - cy).astype(int)
    anel = lambda k: float(lum[dist == k].mean())  # noqa: E731
    fundo = anel(int(raio * 2.4))
    brilho = next((k for k in range(int(raio) + 2, int(raio * 2.4)) if anel(k) - fundo < 4), int(raio * 2.4))
    return {
        "centro": (int(round(cx)) + JANELA_LUA[0], int(round(cy)) + JANELA_LUA[1]),
        "raio": int(round(raio)),
        "brilho": brilho,
    }


# ------------------------------------------------------------------ parallax


def _deslocar(m: np.ndarray, dx: int, dy: int, fora: bool) -> np.ndarray:
    """``m`` andando (dx, dy): o pixel (x, y) da tela mostra o (x−dx, y−dy) da camada; ``fora`` onde sai."""
    h, w = m.shape
    out = np.full_like(m, fora)
    ys = slice(max(dy, 0), h + min(dy, 0))
    xs = slice(max(dx, 0), w + min(dx, 0))
    out[ys, xs] = m[max(-dy, 0) : h - max(dy, 0), max(-dx, 0) : w - max(dx, 0)]
    return out


def problemas(amb_a: np.ndarray, mold_a: np.ndarray, dx: int, dy: int, borda: int = 0) -> int:
    """Pixels visíveis (fora das molduras) que, com o ambiente em (dx, dy), mostram o que não devia: fora da
    camada (além de ``borda`` px de borda estendida), ou um buraco do ambiente que em repouso fica todo
    escondido sob as molduras."""
    visivel = mold_a < OPACO
    furo = amb_a < 128
    lab, n = nd.label(furo)
    vistos = np.unique(lab[furo & visivel])
    escondidos = furo & ~np.isin(lab, vistos)
    ruim = _deslocar(escondidos, dx, dy, fora=False)
    h, w = amb_a.shape
    fx, fy = max(abs(dx) - borda, 0), max(abs(dy) - borda, 0)  # faixa que sai até da borda estendida
    if fx:
        ruim[:, :fx] |= dx > 0
        ruim[:, w - fx :] |= dx < 0
    if fy:
        ruim[:fy, :] |= dy > 0
        ruim[h - fy :, :] |= dy < 0
    return int((ruim & visivel).sum())


def folga_parallax(amb_a: np.ndarray, mold_a: np.ndarray, ate: int = 80, borda: int = 0) -> dict[str, int]:
    """Em cada sentido, o maior deslocamento (até ``ate``) sem ``problemas``."""
    out = {}
    for nome, (ux, uy) in {"+x": (1, 0), "-x": (-1, 0), "+y": (0, 1), "-y": (0, -1)}.items():
        k = 0
        while k < ate and problemas(amb_a, mold_a, ux * (k + 1), uy * (k + 1), borda) == 0:
            k += 1
        out[nome] = k
    return out


def borda_para(amb_a: np.ndarray, mold_a: np.ndarray, amplitude: int = 3) -> int:
    """A menor borda estendida (px, replicando a beira) que deixa o ambiente andar ±``amplitude``."""
    return next(
        e
        for e in range(amplitude + 1)
        if min(folga_parallax(amb_a, mold_a, ate=amplitude, borda=e).values()) >= amplitude
    )


def folga_ceu(amb_a: np.ndarray, mold_a: np.ndarray, amplitude: int = 3, fracao: float = FRACAO_CEU):
    """Onde o céu aparece (buracos do ambiente fora das molduras), a caixa (x0, y0, x1, y1) disso com o
    ambiente andando até ``amplitude`` em x e y, a margem até a beira da camada em cada borda, e quanto o céu
    teria de crescer em cada borda (esq, dir, topo, base) para andar ``fracao`` vezes a amplitude."""
    h, w = amb_a.shape
    x0, y0, x1, y1 = w, h, 0, 0
    for dx in (-amplitude, 0, amplitude):
        for dy in (-amplitude, 0, amplitude):
            ys, xs = np.nonzero((_deslocar(amb_a, dx, dy, fora=255) < 250) & (mold_a < OPACO))
            x0, y0 = min(x0, int(xs.min())), min(y0, int(ys.min()))
            x1, y1 = max(x1, int(xs.max())), max(y1, int(ys.max()))
    margem = {"esq": x0, "dir": w - 1 - x1, "topo": y0, "base": h - 1 - y1}
    s = round(amplitude * fracao)
    precisa = {k: max(0, s - v) for k, v in margem.items()}
    return {"caixa": (x0, y0, x1, y1), "margem": margem, "precisa": precisa, "passo_ceu": s}


# ------------------------------------------------------------------ custo


def custo_tela(n: int = 60) -> dict[str, float]:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QGuiApplication, QImage, QPainter
    from wired import santuario as st

    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841
    s = sp.QHD[0] / st.BASE_W
    img = QImage(sp.QHD[0], sp.QHD[1], QImage.Format.Format_ARGB32_Premultiplied)
    out = {}
    antes = st.deslocamento()
    try:
        for nome, d in (("parado", (0, 0)), ("deslocado", (3, 0))):
            st.definir_deslocamento(*d)
            tempos = []
            for i in range(n + 5):
                t0 = time.perf_counter()
                p = QPainter(img)
                p.scale(s, s)
                st.paint_fundo(p, s, fracao_ceu=FRACAO_CEU)
                st.paint_molduras(p, s)
                p.end()
                if i >= 5:  # as 5 primeiras aquecem o cache das camadas
                    tempos.append((time.perf_counter() - t0) * 1000)
            out[nome] = round(float(np.median(tempos)), 2)
            out[nome + "_media"] = round(float(np.mean(tempos)), 2)
    finally:
        st.definir_deslocamento(*antes)
    return out


# ------------------------------------------------------------------ saída


def medir(com_custo: bool = True) -> dict:
    c = carregar()
    tela = np.asarray(composto(c).convert("RGB")).astype(np.int32)
    amb_a, mold_a = c["ambiente"][..., 3], c["molduras"][..., 3]
    folga = folga_parallax(amb_a, mold_a)
    m = {
        "lanternas": lanternas(tela, mold_a),
        "quiosque_tela": quiosque_tela(tela),
        "estandarte": estandarte(tela),
        "vasos": vasos(tela),
        "sakura": sakura(c["ambiente"], mold_a),
        "lua": lua(c["ceu"]),
        "folga": folga,
        "borda_para_3": borda_para(amb_a, mold_a, 3),
        "folga_ceu": folga_ceu(amb_a, mold_a),
        "flores": flores(tela),
        "planta_florida": planta_florida(tela),
        "musgo": musgo(c["molduras"]),
    }
    if com_custo:
        m["custo"] = custo_tela()
    return m


def previa(m: dict, saida: Path) -> None:
    img = composto(carregar()).convert("RGB")
    d = ImageDraw.Draw(img)

    def caixa(r, cor, rot=None, w=2):
        x, y, cw, ch = r
        d.rectangle([x, y, x + cw - 1, y + ch - 1], outline=cor, width=w)
        if rot:
            d.text((x + 2, y - 11), rot, fill=cor)

    for nome, lt in m["lanternas"].items():
        caixa(lt["halo"], (255, 200, 0), None, 1)
        caixa(lt["vidro"], (255, 90, 0), nome)
        cx, cy = lt["chama"]
        d.line([(cx - 5, cy), (cx + 5, cy)], fill=(255, 255, 255), width=1)
        d.line([(cx, cy - 5), (cx, cy + 5)], fill=(255, 255, 255), width=1)
    caixa(m["quiosque_tela"], (0, 255, 255), "tela")
    caixa(m["estandarte"], (255, 0, 255), "estandarte")
    for nome, v in m["vasos"].items():
        caixa(v["folhas"], (0, 255, 0), nome)
        px, py = v["pe"]
        d.ellipse([px - 4, py - 4, px + 4, py + 4], outline=(0, 255, 0), width=2)
    caixa(m["sakura"], (255, 120, 200), "sakura")
    for r in m["flores"]:
        caixa(r, (255, 60, 160))
    caixa(m["planta_florida"], (0, 255, 0), "florida")
    for r in m["musgo"]:
        caixa(r, (120, 255, 120), None, 1)
    (cx, cy), raio, rb = m["lua"]["centro"], m["lua"]["raio"], m["lua"]["brilho"]
    d.ellipse([cx - raio, cy - raio, cx + raio, cy + raio], outline=(255, 255, 255), width=2)
    d.ellipse([cx - rb, cy - rb, cx + rb, cy + rb], outline=(200, 200, 255), width=1)
    # folga do parallax: o retângulo que o ambiente pode andar, desenhado nos cantos da tela
    f = m["folga"]
    d.text((20, 1400), f"folga ambiente {f}  ceu precisa {m['folga_ceu']['precisa']}", fill=(255, 255, 255))
    x0, y0, x1, y1 = m["folga_ceu"]["caixa"]
    d.rectangle([x0, y0, x1, y1], outline=(120, 160, 255), width=1)  # onde o céu aparece (±amplitude)
    saida.parent.mkdir(parents=True, exist_ok=True)
    img.save(saida)
    print("prévia:", saida)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--previa", type=Path)
    ap.add_argument("--sem-custo", action="store_true")
    a = ap.parse_args()
    m = medir(com_custo=not a.sem_custo)
    for k, v in m.items():
        if isinstance(v, dict):
            print(k)
            for kk, vv in v.items():
                print("   ", kk, vv)
        else:
            print(k, v)
    if a.previa:
        previa(m, a.previa)
    return 0


if __name__ == "__main__":
    sys.exit(main())
