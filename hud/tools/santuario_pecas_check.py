"""X1 do santuário em peças: a conferência de um tema (design §4) e o ``conferencia.json`` que o HUD lê.

    .venv/bin/python -I hud/tools/santuario_pecas_check.py --tema futurista [--peca escada] \\
        [--base hud/images/santuario/pecas] [--previa scratch/santuario-pecas/futurista]
    .venv/bin/python -I hud/tools/santuario_pecas_check.py --pasta <pasta do tema> [...]

Cada ``<peça>.png`` do tema tem o tamanho da caixa da tabela (``santuario_pecas.POR_NOME``) e é comparado
com a peça da base (``pecas/<peça>.png``; se a base foi recortada à bbox, o canto vem de ``pecas.json``,
``{"<peça>": {"canto": [x, y]}}``). As âncoras são medidas **nas duas imagens pelo mesmo método** e a
diferença tem de caber na tolerância da âncora:

- **silhueta** (alfa ≥ 128): ``travada``, o alfa é o da base (nenhum pixel diferente); ``livre`` e ``mista``,
  IoU ≥ ``LIVRE["iou"]`` e a bbox cabe na bbox da base + ``LIVRE["folga"]`` px;
- **linha_y** (degraus, pisos, topo/pé dos guarda-corpos, barra, borda do braseiro, pé do quiosque): a
  borda horizontal mais forte numa janela de ± 10 px, no perfil por linha entre x0 e x1 — o alfa se a base
  tem borda de alfa ali, senão a luminância (com a mesma polaridade da base);
- **caixa** (trilhos, tela do quiosque, vidro, folhas, copa, faixa da viga): as 4 bordas, cada uma como a
  linha acima (uma borda que a base não tem é pulada), e a cobertura do alfa dentro dela: ≥ a da base − 2%
  (tol 0, a faixa da viga: ≥ a da base, e a posição usa ± ``LIVRE["ancora"]``); nas peças travadas e
  mistas, também o conteúdo da caixa não pode andar (o deslocamento de melhor correlação em ± 6 px);
- **ponto**: ``chama``, o centróide dos 10% mais claros dentro do vidro (lanternas, e tem de ficar no vidro)
  ou em ± 12 px; ``gancho``, o topo do alfa nas colunas em volta; os outros (pé do vaso, onde ela digita),
  a borda horizontal e a vertical em volta do ponto;
- **cobertura** do guarda-corpo de cima (a oclusão dela lá em cima): por blocos de 64 colunas dentro de
  ``LIMITES["cima"]``, ± 5% da base;
- **luz** (só aviso): a luminância média dentro de ± ``LUZ_AVISO`` da base.

Resultado por peça: ``ok``, ``aviso`` (só a luz) ou ``falha`` (com os motivos). Grava
``<pasta>/conferencia.json`` = ``{"tema", "base", "pecas": {peça: {"resultado", "motivos", "sha256",
"caixa", "modo", "iou", "ancoras"}}}``; com ``--peca``, só aquela entrada muda. A prévia (``--previa``) é a
base e o tema lado a lado com as âncoras; as prévias com a Condessa nos pontos e na subida ficam para a T1.
Sai com 1 se alguma peça falhou.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "hud"))

from wired import santuario_pecas as pc  # noqa: E402
from wired import santuario_pontos as sp  # noqa: E402

OPACO = 128
JANELA = 10  # ± px em volta de cada borda
JANELA_PONTO = 12
LIMIAR_ALFA = 32  # borda de alfa na base (por linha, média 0–255) que vale como borda
LIMIAR_LUZ = 10  # idem, de luminância
BUSCA = 6  # ± px do alinhamento das caixas das peças travadas e mistas
DOMINIO = 0.6  # a borda da base só vale se a 2ª mais forte (mesma polaridade, a > 1 px) for ≤ 60% dela
COBERTURA = {"guarda-corpo-cima": (sp.LIMITES["cima"], 64, 0.05)}  # peça → ((x0, x1), bloco, tolerância)


@dataclass
class Resultado:
    resultado: str = "ok"
    motivos: list[str] = field(default_factory=list)
    iou: float = 1.0
    ancoras: dict[str, float] = field(default_factory=dict)  # âncora → maior desvio medido (px)

    def falha(self, motivo: str) -> None:
        self.resultado = "falha"
        self.motivos.append(motivo)

    def aviso(self, motivo: str) -> None:
        if self.resultado == "ok":
            self.resultado = "aviso"
        self.motivos.append(motivo)


# ---------------------------------------------------------------- imagens


def carregar(caminho: Path) -> np.ndarray:
    with Image.open(caminho) as im:
        return np.asarray(im.convert("RGBA")).copy()


def base_da_peca(nome: str, pasta_base: Path) -> np.ndarray | None:
    """A peça da base no tamanho da caixa (a recortada à bbox volta ao lugar pelo canto do ``pecas.json``)."""
    caminho = pasta_base / f"{nome}.png"
    if not caminho.is_file():
        return None
    img = carregar(caminho)
    x, y, w, h = pc.POR_NOME[nome].caixa
    if img.shape[:2] == (h, w):
        return img
    try:
        canto = json.loads((pasta_base / "pecas.json").read_text(encoding="utf-8"))[nome]["canto"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    out = np.zeros((h, w, 4), np.uint8)
    cx, cy = int(canto[0]) - x, int(canto[1]) - y
    ih, iw = img.shape[:2]
    if cx < 0 or cy < 0 or cx + iw > w or cy + ih > h:
        return None
    out[cy : cy + ih, cx : cx + iw] = img
    return out


def _alfa(img: np.ndarray) -> np.ndarray:
    return img[..., 3].astype(np.float64)


def _luz(img: np.ndarray) -> np.ndarray:
    """Luminância pré-multiplicada pelo alfa (0–255)."""
    rgb = img[..., :3].astype(np.float64)
    lum = rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114
    return lum * img[..., 3] / 255.0


def _bbox(m: np.ndarray) -> tuple[int, int, int, int] | None:
    ys, xs = np.nonzero(m)
    if len(ys) == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


# ---------------------------------------------------------------- medidas


def _perfil(canal: np.ndarray, eixo: str, a0: int, a1: int, b0: int, b1: int) -> np.ndarray:
    """Média por linha (eixo ``y``: linhas a0..a1 nas colunas b0..b1) ou por coluna (eixo ``x``)."""
    if eixo == "y":
        return canal[a0 : a1 + 1, b0 : b1 + 1].mean(axis=1)
    return canal[b0 : b1 + 1, a0 : a1 + 1].mean(axis=0)


def _borda_em(canal: np.ndarray, eixo: str, pos: int, b0: int, b1: int, sinal: float | None, janela: int):
    """A borda mais forte perto de ``pos`` (coord. da imagem): (posição, degrau com sinal, a 2ª mais forte da
    mesma polaridade a > 1 px) ou None. A posição é a 1ª linha/coluna do lado novo. Com ``sinal``, só bordas
    dessa polaridade."""
    n = canal.shape[0] if eixo == "y" else canal.shape[1]
    lim = canal.shape[1] if eixo == "y" else canal.shape[0]
    b0, b1 = max(0, b0), min(lim - 1, b1)
    a0, a1 = max(0, pos - janela - 1), min(n - 1, pos + janela)
    if b1 < b0 or a1 - a0 < 1:
        return None
    d = np.diff(_perfil(canal, eixo, a0, a1, b0, b1))
    forca = d * sinal if sinal is not None else np.abs(d)
    i = int(np.argmax(forca))
    resto = d * np.sign(d[i])
    resto[max(0, i - 1) : i + 2] = 0
    return a0 + 1 + i, float(d[i]), float(max(0.0, resto.max(initial=0.0)))


def _medir_borda(base: np.ndarray, cand: np.ndarray, eixo: str, pos: int, b0: int, b1: int, janela=JANELA):
    """Desvio (px) da borda da candidata em relação à da base, ou None se a base não tem uma borda clara ali
    (fraca, ou com outra quase tão forte na janela)."""
    for canal, limiar in ((_alfa, LIMIAR_ALFA), (_luz, LIMIAR_LUZ)):
        rb = _borda_em(canal(base), eixo, pos, b0, b1, None, janela)
        if rb is None:
            return None
        if abs(rb[1]) >= limiar:
            if rb[2] > DOMINIO * abs(rb[1]):
                return None
            rc = _borda_em(canal(cand), eixo, pos, b0, b1, np.sign(rb[1]), janela)
            if rc is None or rc[1] * np.sign(rb[1]) <= 0:
                return float("inf")
            return float(abs(rc[0] - rb[0]))
    return None


def _alinhamento(base: np.ndarray, cand: np.ndarray, x: int, y: int, w: int, h: int, busca: int = BUSCA):
    """Desvio (px) do conteúdo da caixa: o (dx, dy) em ± ``busca`` que maximiza a correlação normalizada da
    luminância (pré-multiplicada) da base na caixa com a da candidata deslocada. None se a caixa é lisa."""
    H, W = base.shape[:2]
    x0, y0 = max(x, busca), max(y, busca)
    x1, y1 = min(x + w, W - busca), min(y + h, H - busca)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return None
    lb, lc = _luz(base), _luz(cand)
    ref = lb[y0:y1, x0:x1]
    ref = ref - ref.mean()
    nr = np.sqrt((ref * ref).sum())
    if ref.std() < 2 or nr == 0:
        return None
    melhor, desvio = -2.0, None
    for dy in range(-busca, busca + 1):
        for dx in range(-busca, busca + 1):
            reg = lc[y0 + dy : y1 + dy, x0 + dx : x1 + dx]
            reg = reg - reg.mean()
            nc = np.sqrt((reg * reg).sum())
            ncc = float((ref * reg).sum() / (nr * nc)) if nc else -1.0
            if ncc > melhor + 1e-9 or (abs(ncc - melhor) <= 1e-9 and max(abs(dx), abs(dy)) < desvio):
                melhor, desvio = ncc, max(abs(dx), abs(dy))
    return float(desvio)


def _cobertura(img: np.ndarray, x: int, y: int, w: int, h: int) -> float:
    reg = img[max(0, y) : max(0, y + h), max(0, x) : max(0, x + w), 3]
    return float((reg >= OPACO).mean()) if reg.size else 0.0


def _chama(img: np.ndarray, x: int, y: int, w: int, h: int) -> tuple[float, float] | None:
    """O centróide dos 10% mais claros (opacos) na região."""
    x0, y0 = max(0, x), max(0, y)
    reg = img[y0 : max(0, y + h), x0 : max(0, x + w)]
    if reg.size == 0:
        return None
    lum = _luz(reg)
    opaco = reg[..., 3] >= OPACO
    if not opaco.any():
        return None
    corte = np.percentile(lum[opaco], 90)
    ys, xs = np.nonzero(opaco & (lum >= corte))
    return x0 + float(xs.mean()), y0 + float(ys.mean())


def _topo_alfa(img: np.ndarray, x: int, y: int) -> int | None:
    """O topo do alfa nas colunas x ± 2, procurado de y − 6 para baixo."""
    cols = img[:, max(0, x - 2) : x + 3, 3]
    if cols.size == 0:
        return None
    linhas = np.nonzero((cols >= OPACO).any(axis=1)[max(0, y - 6) :])[0]
    return int(linhas[0]) + max(0, y - 6) if len(linhas) else None


def conferir_peca(peca: pc.Peca, cand: np.ndarray, base: np.ndarray) -> Resultado:
    """Mede a candidata contra a base (as duas no tamanho da caixa da peça)."""
    r = Resultado()
    x, y, w, h = peca.caixa
    if cand.shape[:2] != (h, w):
        r.falha(f"tamanho {cand.shape[1]}×{cand.shape[0]} ≠ caixa {w}×{h}")
        return r
    mb, mc = base[..., 3] >= OPACO, cand[..., 3] >= OPACO

    # silhueta
    uniao = int((mb | mc).sum())
    r.iou = round(float((mb & mc).sum()) / uniao, 4) if uniao else 1.0
    if peca.modo == "travada":
        dif = int((mb != mc).sum())
        if dif:
            r.falha(f"silhueta: {dif} px fora do alfa da base (travada)")
    else:
        if r.iou < pc.LIVRE["iou"]:
            r.falha(f"silhueta: IoU {r.iou:.3f} < {pc.LIVRE['iou']}")
        bb, bc = _bbox(mb), _bbox(mc)
        f = pc.LIVRE["folga"]
        if bc is not None and bb is not None:
            fora = bc[0] < bb[0] - f or bc[1] < bb[1] - f or bc[2] > bb[2] + f or bc[3] > bb[3] + f
            if fora:
                r.falha(f"silhueta: bbox {bc} sai da bbox da base {bb} + {f} px")

    # âncoras (coord. locais da caixa)
    def anotar(nome: str, desvio: float | None, tol: int) -> None:
        if desvio is None:
            return
        r.ancoras[nome] = max(r.ancoras.get(nome, 0.0), round(desvio, 2))
        if desvio > tol:
            txt = "sem a borda" if desvio == float("inf") else f"{desvio:.0f} px"
            r.falha(f"âncora {nome}: {txt} (± {tol})")

    vidros = {a.nome: a.valor for a in peca.ancoras if a.tipo == "caixa"}
    for a in peca.ancoras:
        tol = a.tol if a.tol > 0 else pc.LIVRE["ancora"]
        if a.tipo == "linha_y":
            ay, ax0, ax1 = a.valor
            anotar(a.nome, _medir_borda(base, cand, "y", ay - y, ax0 - x, ax1 - x), tol)
        elif a.tipo == "linha_x":
            ax, ay0, ay1 = a.valor
            anotar(a.nome, _medir_borda(base, cand, "x", ax - x, ay0 - y, ay1 - y), tol)
        elif a.tipo == "caixa":
            cx, cy, cw, ch = a.valor[0] - x, a.valor[1] - y, a.valor[2], a.valor[3]
            jan = max(2, min(JANELA, cw // 2, ch // 2))
            for eixo, pos, b0, b1 in (
                ("y", cy, cx, cx + cw - 1),
                ("y", cy + ch, cx, cx + cw - 1),
                ("x", cx, cy, cy + ch - 1),
                ("x", cx + cw, cy, cy + ch - 1),
            ):
                anotar(a.nome, _medir_borda(base, cand, eixo, pos, b0, b1, jan), tol)
            if peca.modo != "livre":  # a textura é a da base por construção: o conteúdo não pode andar
                anotar(a.nome, _alinhamento(base, cand, cx, cy, cw, ch), tol)
            cob_b, cob_c = _cobertura(base, cx, cy, cw, ch), _cobertura(cand, cx, cy, cw, ch)
            folga = 0.0 if a.tol == 0 else 0.02
            if cob_c < cob_b - folga - 1e-9:
                r.falha(f"âncora {a.nome}: cobertura {cob_c:.1%} < {cob_b:.1%} da base")
        elif a.tipo == "ponto":
            px, py = a.valor[0] - x, a.valor[1] - y
            if a.nome == "chama":
                v = vidros.get("vidro")
                reg = (
                    (v[0] - x, v[1] - y, v[2], v[3]) if v else (px - JANELA_PONTO, py - JANELA_PONTO, 25, 25)
                )
                cb, cc = _chama(base, *reg), _chama(cand, *reg)
                if cb is not None:
                    anotar(
                        a.nome,
                        float("inf") if cc is None else max(abs(cc[0] - cb[0]), abs(cc[1] - cb[1])),
                        tol,
                    )
                if (
                    v
                    and cc is not None
                    and not (reg[0] <= cc[0] < reg[0] + reg[2] and reg[1] <= cc[1] < reg[1] + reg[3])
                ):
                    r.falha(f"âncora {a.nome}: fora do vidro")
            elif a.nome == "gancho":
                tb, tc = _topo_alfa(base, px, py), _topo_alfa(cand, px, py)
                if tb is not None:
                    anotar(a.nome, float("inf") if tc is None else float(abs(tc - tb)), tol)
            else:
                j = JANELA_PONTO
                anotar(a.nome, _medir_borda(base, cand, "y", py, px - j, px + j, j), tol)
                anotar(a.nome, _medir_borda(base, cand, "x", px, py - j, py + j, j), tol)

    # cobertura por blocos (oclusão)
    if peca.nome in COBERTURA:
        (gx0, gx1), bloco, tolc = COBERTURA[peca.nome]
        for b0 in range(max(0, gx0 - x), min(w, gx1 - x + 1), bloco):
            b1 = min(b0 + bloco, gx1 - x + 1, w)
            cb, cc = float(mb[:, b0:b1].mean()), float(mc[:, b0:b1].mean())
            if abs(cc - cb) > tolc:
                r.falha(f"cobertura x {x + b0}–{x + b1 - 1}: {cc:.1%} × {cb:.1%} da base (± {tolc:.0%})")
                break

    # luz (aviso)
    lb, lc = _luz(base)[mb], _luz(cand)[mc]
    if lb.size and lc.size and lb.mean() > 0:
        razao = lc.mean() / lb.mean()
        if abs(razao - 1) > pc.LUZ_AVISO:
            r.aviso(f"luz: {razao:.0%} da base (± {pc.LUZ_AVISO:.0%})")
    return r


# ---------------------------------------------------------------- pasta e json


def _sha256(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def conferir_arquivo(nome: str, caminho: Path, pasta_base: Path) -> dict:
    """A entrada do ``conferencia.json`` para ``<pasta>/<nome>.png``."""
    peca = pc.POR_NOME[nome]
    base = base_da_peca(nome, pasta_base)
    if base is None:
        r = Resultado()
        r.falha(f"sem a peça base em {pasta_base}")
    else:
        try:
            cand = carregar(caminho)
        except (OSError, ValueError) as e:
            r = Resultado()
            r.falha(f"ilegível: {e}")
        else:
            r = conferir_peca(peca, cand, base)
    return {
        "resultado": r.resultado,
        "motivos": r.motivos,
        "sha256": _sha256(caminho),
        "caixa": list(peca.caixa),
        "modo": peca.modo,
        "iou": r.iou,
        "ancoras": r.ancoras,
    }


def conferir_pasta(
    pasta: Path, pasta_base: Path = pc.PASTA_BASE, pecas: list[str] | None = None, gravar: bool = True
) -> dict[str, dict]:
    """Confere as peças da pasta do tema (todas, ou só ``pecas``) e grava o ``conferencia.json`` (as entradas
    das outras peças, de uma conferência anterior, ficam)."""
    nomes = (
        pecas if pecas is not None else sorted(p.stem for p in pasta.glob("*.png") if p.stem in pc.POR_NOME)
    )
    feito = {
        n: conferir_arquivo(n, pasta / f"{n}.png", pasta_base)
        for n in nomes
        if (pasta / f"{n}.png").is_file()
    }
    if gravar:
        anteriores = (pc.ler_conferencia(pasta) or {}) if pecas is not None else {}
        todas = {k: v for k, v in anteriores.items() if k in pc.POR_NOME and (pasta / f"{k}.png").is_file()}
        todas.update(feito)
        doc = {"tema": pasta.name, "base": str(pasta_base), "pecas": dict(sorted(todas.items()))}
        (pasta / "conferencia.json").write_text(
            json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
    return feito


def previa(pasta: Path, pasta_base: Path, conf: dict[str, dict], destino: Path) -> None:
    """Base e tema lado a lado, por peça, com as âncoras (verde = ok, vermelho = falha)."""
    destino.mkdir(parents=True, exist_ok=True)
    for nome, e in conf.items():
        peca = pc.POR_NOME[nome]
        base = base_da_peca(nome, pasta_base)
        if base is None:
            continue
        x, y, w, h = peca.caixa
        tela = Image.new("RGBA", (2 * w + 8, h), (20, 16, 32, 255))
        tela.alpha_composite(Image.fromarray(base))
        try:
            tela.alpha_composite(Image.open(pasta / f"{nome}.png").convert("RGBA"), (w + 8, 0))
        except (OSError, ValueError):
            pass
        d = ImageDraw.Draw(tela)
        ruins = " ".join(e.get("motivos", []))
        for a in peca.ancoras:
            cor = (255, 60, 60, 255) if f"âncora {a.nome}:" in ruins else (60, 255, 120, 255)
            for dx in (0, w + 8):
                if a.tipo == "linha_y":
                    d.line(
                        (a.valor[1] - x + dx, a.valor[0] - y, a.valor[2] - x + dx, a.valor[0] - y), fill=cor
                    )
                elif a.tipo == "caixa":
                    cx, cy = a.valor[0] - x + dx, a.valor[1] - y
                    d.rectangle((cx, cy, cx + a.valor[2] - 1, cy + a.valor[3] - 1), outline=cor)
                elif a.tipo == "ponto":
                    px, py = a.valor[0] - x + dx, a.valor[1] - y
                    d.ellipse((px - 2, py - 2, px + 2, py + 2), outline=cor)
        tela.save(destino / f"{nome}.png")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    grupo = ap.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--tema", help="nome do tema (procurado como no HUD)")
    grupo.add_argument("--pasta", type=Path, help="a pasta do tema")
    ap.add_argument("--peca", action="append", help="só esta peça (repetível)")
    ap.add_argument("--base", type=Path, default=pc.PASTA_BASE, help="a pasta das peças base")
    ap.add_argument("--previa", type=Path, help="pasta das prévias lado a lado")
    a = ap.parse_args(argv)
    if a.tema:
        tema = pc.carregar_tema(a.tema)
        if tema is None or tema.nome == pc.BASE:
            print(f"tema {a.tema!r} não encontrado (ou é a base)", file=sys.stderr)
            return 2
        pasta = tema.pasta
    else:
        pasta = a.pasta
    for n in a.peca or ():
        if n not in pc.POR_NOME:
            print(f"peça desconhecida: {n}", file=sys.stderr)
            return 2
    conf = conferir_pasta(pasta, a.base, a.peca)
    for nome, e in conf.items():
        print(f"{e['resultado'].upper():6} {nome:22} IoU {e['iou']:.3f}  " + "; ".join(e["motivos"]))
    if a.previa:
        previa(pasta, a.base, conf, a.previa)
    print(f"{len(conf)} peça(s) → {pasta / 'conferencia.json'}")
    return 1 if any(e["resultado"] == "falha" for e in conf.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
