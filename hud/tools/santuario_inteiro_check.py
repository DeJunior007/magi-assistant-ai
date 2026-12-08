"""A conferência de um cenário INTEIRO (I4 do SDD ``santuario-cenario-inteiro``, §5), sem Qt: o que a T1
(``santuario_pecas_tema.py``) roda no lugar do contrato das 19 peças quando o ``tema.toml`` diz
``[cenario] inteiro = true``.

| o quê | falha / aviso |
|---|---|
| a estrutura existe, 2560×1440, alfa 0/255 | falha |
| fundo nos vãos: cada plano, onde aparece num vão, desce até a borda dele + ``FOLGA_CAMERA`` | falha |
| (o ``longe`` fica de fora: atrás dele só há o céu, ``PLANOS_COM_CEU``) | |
| ``por-cima``: alfa ⊆ o da estrutura, com as mesmas cores (é um recorte) | falha |
| pisos: a linha dos pés pousa sobre a estrutura opaca em ≥ 98% das colunas do limite | falha |
| a ``[geometria]`` (``geometria_tema.ler``: pontos, limites, ocupados, vagas Q1) | falha |
| borda dos pets: o pet inteiro atrás das molduras (α ≥ 230) no x da borda, em cada piso | aviso |
| luzes, vagas e poleiros: dentro da tela e sobre a estrutura opaca | aviso |
| ``[[fundo.animado]]`` no plano ``frente`` com o fundo de outro tema | aviso |
| elementos (I7): folha do tamanho da caixa, tags, ponto ligado existe, luz aponta um elemento | falha |
| voos: grupo com intervalo, folha legível (quadros iguais), a faixa pega algum vão | falha |

``previa`` desenha a geometria por cima da cena (a Condessa em cada ponto, na pose da rotina dele, com o
``por-cima`` na frente lá em cima), para o Pedro ver antes de instalar.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "hud"))
sys.path.insert(0, str(RAIZ / "hud" / "tools"))

from santuario_pecas_check import Resultado  # noqa: E402
from wired import geometria_tema as gt  # noqa: E402
from wired import santuario_pecas as pc  # noqa: E402
from wired import santuario_pontos as sp  # noqa: E402

FOLGA_CAMERA = 34    # px QHD: o quanto a câmera (parallax) pode mostrar abaixo da borda de um vão
PISO_MIN = 0.98      # fração das colunas do limite em que o pé pousa no opaco
DEGRAU_FUNDO = 6     # (I10b) px QHD abaixo do pé de cada degrau que têm de ser opacos
PLANO_MIN = 0.99     # fração das colunas de vão em que o plano desce sem buraco
MOLDURA_OPACA = 230
#: os planos que podem deixar o céu aparecer nos vãos (Pedro, 2026-12-08): atrás do ``longe`` só há o céu, e
#: um buraco nele (o vão entre as pontas de uma coroa, o céu ao lado de uma antena) mostra o céu de verdade
PLANOS_COM_CEU = tuple(n for n in pc.CEUS_PLANOS if n.startswith("ceu-longe"))
#: (px QHD) a caixa de um pet parado na borda, em volta do x dela: esquerda, direita e altura (as metades da
#: gata e do lobo, com folga; o quarto de sempre passa)
PET_NA_BORDA = (40, 40, 120)
CONDESSA = RAIZ / "hud" / "images" / "condessa"


def vaos(est: np.ndarray) -> np.ndarray:
    """Onde a estrutura é transparente (o fundo aparece)."""
    return est[..., 3] < 128


def plano_nos_vaos(plano_alfa: np.ndarray, vao: np.ndarray, folga: int = FOLGA_CAMERA) -> tuple[int, int]:
    """(colunas de vão conferidas, colunas com buraco): em cada coluna e em cada vão dela, o plano, onde
    aparece, tem de descer opaco da borda de baixo do vão até ela mais ``folga`` (o que a câmera mostra). Um
    vão de céu no meio do plano (entre dois prédios, na torre) é da arte e anda junto com ele (I10)."""
    h = vao.shape[0]
    conferidas = ruins = 0
    op = plano_alfa >= 128
    for x in np.flatnonzero(vao.any(0)):
        col = vao[:, x]
        d = np.diff(np.concatenate(([0], col.astype(np.int8), [0])))
        for y0, y1 in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1), strict=True):
            seg = op[y0:min(h, y1 + folga), x]
            if not seg.any():
                continue
            conferidas += 1
            if not seg[max(int(seg.argmax()), y1 - 1 - y0):].all():
                ruins += 1
    return conferidas, ruins


def por_cima_ok(pc_img: np.ndarray, xy: tuple[int, int], est: np.ndarray) -> list[str]:
    """O ``por-cima`` é um recorte da estrutura: alfa ⊆ o dela e as mesmas cores onde é opaco."""
    x, y = xy
    h, w = pc_img.shape[:2]
    if x < 0 or y < 0 or x + w > est.shape[1] or y + h > est.shape[0]:
        return [f"por-cima fora da tela ({x}, {y}, {w}, {h})"]
    rec = est[y:y + h, x:x + w]
    op = pc_img[..., 3] >= 128
    out = []
    fora = int((op & (rec[..., 3] < 128)).sum())
    if fora:
        out.append(f"por-cima com {fora} px fora do alfa da estrutura")
    dif = int((op & (np.abs(pc_img[..., :3].astype(int) - rec[..., :3]).max(-1) > 2)).sum())
    if dif:
        out.append(f"por-cima com {dif} px de outra cor (não é recorte da estrutura)")
    if not op.any():
        out.append("por-cima vazio")
    return out


def recortar(img: np.ndarray) -> tuple[np.ndarray, int, int]:
    """A imagem de tela inteira recortada à caixa do alfa: (recorte, x, y)."""
    ys, xs = np.nonzero(img[..., 3] >= 128)
    if not len(ys):
        return img[:0, :0], 0, 0
    return img[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy(), int(xs.min()), int(ys.min())


def borda_aparece(x: int, y: int, molduras: list[np.ndarray]) -> bool:
    """O pet parado na borda (``x``, pés em ``y``) aparece por fora de alguma das molduras?"""
    esq, dir_, alto = PET_NA_BORDA
    for m in molduras:
        caixa = m[max(0, y - alto):y, max(0, x - esq):x + dir_]
        if caixa.size and (caixa < MOLDURA_OPACA).any():
            return True
    return False


def _q(v: float) -> int:
    """base 1920 → px QHD (inteiro)."""
    return round(v / sp.BASE_K)


def conferir(nome: str, tabelas: dict, est: np.ndarray | None, planos: dict[str, np.ndarray],
             por_cima: dict[str, tuple[np.ndarray, int, int]], molduras: list[np.ndarray],
             res_planos: dict | None = None, pasta: Path | None = None,
             elementos: Path | None = None) -> tuple[Resultado, object]:
    """A conferência do §5. ``tabelas``: ``cenario``, ``geometria``, ``vaga`` e ``fundo`` do ``tema.toml``;
    ``planos``: peça → imagem (os planos do fundo deste tema); ``por_cima``: piso → (imagem recortada, x, y);
    ``molduras``: os alfas das molduras a conferir com a borda (as de hoje e as do tema). ``res_planos``: peça
    → resultado da T1 (um plano que falha nos vãos cai). ``elementos``: a pasta de onde as ``folha`` dos
    ``[[cenario.elemento]]`` são lidas (``None``: não confere os elementos). Devolve (resultado do
    cenário, geometria ou None)."""
    r = Resultado()
    cen = tabelas.get("cenario") or {}
    if est is None:
        r.falha("sem a estrutura (cenario/estrutura.png)")
        return r, None
    if est.shape[:2] != (pc.TELA[1], pc.TELA[0]):
        r.falha(f"estrutura {est.shape[1]}×{est.shape[0]}: tem de ser {pc.TELA[0]}×{pc.TELA[1]}")
        return r, None
    meio = (est[..., 3] > 0) & (est[..., 3] < 255)
    if meio.any():
        r.falha(f"estrutura com {int(meio.sum())} px de alfa entre 0 e 255")
    vao = vaos(est)
    if not vao.any():
        r.aviso("a estrutura não tem vão: o fundo não aparece")
    for peca, img in planos.items():
        if peca in PLANOS_COM_CEU:
            continue
        n, ruins = plano_nos_vaos(img[..., 3], vao)
        if n and ruins > (1 - PLANO_MIN) * n:
            msg = f"{peca}: {ruins} de {n} colunas de vão com buraco abaixo do plano"
            r.falha(msg)
            if res_planos is not None and peca in res_planos:
                res_planos[peca].falha("não desce até a borda dos vãos do cenário")
    frentes = {}
    for piso, (img, x, y) in por_cima.items():
        for m in por_cima_ok(img, (x, y), est):
            r.falha(f"por-cima {piso}: {m}")
        frentes[piso] = gt.frente_do_arquivo((pasta or Path("/")) / f"por-cima-{piso}.png", x, y)
    pedidos = set((cen.get("por_cima") or {}).keys())
    for piso in pedidos - set(por_cima):
        r.falha(f"por-cima {piso}: o tema.toml pede e não veio o arquivo")
    geo, erros = gt.ler(tabelas.get("geometria"), nome, vagas=tabelas.get("vaga") or (), frentes=frentes)
    for e in erros:
        r.falha(f"geometria: {e}")
    if geo is None:
        return r, None
    op = est[..., 3] >= 128
    for piso, yb in geo.pisos.items():
        y = _q(yb)
        lo, hi = (_q(v) for v in geo.limites[piso])
        if not 0 <= y < op.shape[0]:
            r.falha(f"piso {piso}: y {y} fora da tela")
            continue
        linha = op[y, max(0, lo):hi + 1]
        if linha.size and linha.mean() < PISO_MIN:
            r.falha(f"piso {piso}: os pés pousam no opaco em {linha.mean():.0%} do limite {lo}–{hi} (y {y})")
    dg = geo.degraus
    if dg is not None:   # (I10b) cada degrau e as duas pontas pousam no opaco
        for x, y in (*dg.passos, (dg.pe[0], geo.pisos[dg.pe[1]]), (dg.topo[0], geo.pisos[dg.topo[1]])):
            xq, yq = _q(x), _q(y)
            pe = op[yq:yq + DEGRAU_FUNDO, max(0, xq - 2):xq + 3] if 0 <= yq < op.shape[0] else op[:0]
            if not pe.size or pe.mean() < 0.5:
                r.falha(f"degraus: os pés em ({xq}, {yq}) não pousam no opaco")
    for x, piso in sorted({(_q(b.x), p) for b in geo.bordas.values() if b.x is not None
                           for p in (b.pisos or tuple(geo.pisos))}):
        if borda_aparece(x, _q(geo.pisos[piso]), molduras):
            r.aviso(f"borda dos pets: em x {x}, no piso {piso}, o pet aparece fora das molduras")
    for luz in cen.get("luz") or ():
        x, y = int(luz.get("x", -1)), int(luz.get("y", -1))
        if not (0 <= x < op.shape[1] and 0 <= y < op.shape[0]):
            r.aviso(f"luz {luz.get('nome', '?')}: fora da tela")
    for nome_v, (x, y, w, h) in geo.vagas.items():
        x, y, w, h = (_q(v) for v in (x, y, w, h))
        c = op[max(0, y):y + h, max(0, x):x + w]
        if not c.size or c.mean() < 0.5:
            r.aviso(f"vaga {nome_v}: fora da tela ou sobre o vão")
    for nome_p, _g, x, y in geo.poleiros or ():
        x, y = int(x), int(y)
        if not (0 <= x < op.shape[1] and 0 <= y < op.shape[0]) or not op[y, x]:
            r.aviso(f"poleiro {nome_p}: as patas não pousam na estrutura ({x}, {y})")
    _conferir_elementos(r, cen, geo, elementos, op)
    _conferir_voos(r, cen, elementos, op)
    _conferir_poses(r, cen, geo, elementos)
    fundo = cen.get("fundo") or nome
    anim = ((tabelas.get("fundo") or {}).get("animado") or ())
    if fundo != nome and any(isinstance(a, dict) and a.get("plano") == "frente" for a in anim):
        r.aviso("[[fundo.animado]] no plano frente com o fundo de outro tema")
    return r, geo


def _conferir_poses(r: Resultado, cen: dict, geo, pasta: Path | None) -> None:
    """(netrunner) Cada ``[[cenario.pose]]``: bem formada, as folhas legíveis e do mesmo tamanho, as tags dos
    passos, da saída e do rastro na folha, e a rotina dela com ponto na geometria."""
    if pasta is None:
        return
    from wired import pose_tema

    for e in cen.get("pose") or ():
        n = e.get("nome", "?") if isinstance(e, dict) else "?"
        lidas = pose_tema.ler_poses([e], pasta)
        if not lidas:
            r.falha(f"pose {n}: nome, rotina, arquivos, passos ou saída inválidos")
            continue
        p = lidas[0]
        for m in pose_tema.conferir(p):
            r.falha(m)
        if geo.rotinas.get(p.rotina) not in geo.pontos:
            r.falha(f"pose {n}: a rotina {p.rotina!r} não tem ponto na geometria")


def _conferir_voos(r: Resultado, cen: dict, pasta: Path | None, op: np.ndarray | None = None) -> None:
    """Cada ``[[cenario.voo]]``: bem formado, com o grupo em ``[cenario.voos]``, a folha legível (quadros do
    mesmo tamanho) e a faixa ``altura`` pegando algum vão (``op``: o opaco da estrutura): todo atrás dela,
    nunca apareceria."""
    if pasta is None:
        return
    from wired import santuario_elementos as se

    brutos = cen.get("voo") or ()
    grupos = cen.get("voos")
    lidos = {v.nome: v for v in pc.ler_voos(brutos, grupos, pasta)[0]}
    for e in brutos:
        n = e.get("nome", "?") if isinstance(e, dict) else "?"
        v = lidos.get(n)
        if v is None:
            r.falha(f"voo {n}: nome, grupo (com o intervalo em [cenario.voos]), folha, altura, travessia ou "
                    "onda inválidos")
            continue
        if not v.folha.is_file() or not v.folha.with_suffix(".json").is_file():
            r.falha(f"voo {n}: sem a folha ({e.get('folha')}) e o .json dela")
            continue
        try:
            f = se.Folha(v.folha)
        except (OSError, ValueError, KeyError, TypeError) as ex:
            r.falha(f"voo {n}: folha ilegível ({ex})")
            continue
        if len({(q.width(), q.height()) for q in f.quadros}) != 1:
            r.falha(f"voo {n}: quadros de tamanhos diferentes")
        if op is not None:
            h = f.tamanho()[1]
            y0, y1 = max(0, v.altura[0] - h // 2), min(op.shape[0], v.altura[1] + h // 2)
            if y1 <= y0 or op[y0:y1].all():
                r.falha(f"voo {n}: a faixa {v.altura[0]}–{v.altura[1]} não pega nenhum vão")


def _conferir_elementos(r: Resultado, cen: dict, geo, pasta: Path | None,
                        op: np.ndarray | None = None) -> None:
    """(I7, §5) Cada elemento: a folha bate com a caixa, as tags existem e o ponto ligado (``rotina:<nome>``)
    existe; cada luz com ``elemento`` aponta um elemento que existe. Um elemento do plano ``longe`` precisa
    pegar algum vão (``op``: o opaco da estrutura): todo atrás dela, nunca apareceria."""
    if pasta is None:
        return
    from wired import santuario_elementos as se

    nomes = set()
    for e in cen.get("elemento") or ():
        if not isinstance(e, dict):
            r.falha("[[cenario.elemento]] estranho")
            continue
        n = e.get("nome", "?")
        nomes.add(n)
        lidos = pc.ler_elementos([e], pasta)
        if not lidos:
            r.falha(f"elemento {n}: nome, folha, caixa, plano ou quando inválido")
            continue
        d = lidos[0]
        if not d.folha.is_file() or not d.folha.with_suffix(".json").is_file():
            r.falha(f"elemento {n}: sem a folha ({e.get('folha')}) e o .json dela")
            continue
        for m in se.conferir_folha(d.folha, d.caixa):
            r.falha(f"elemento {n}: {m}")
        if d.plano == "longe" and op is not None:
            x, y, w, h = d.caixa
            sub = op[max(0, y):max(0, y + h), max(0, x):max(0, x + w)]
            if not sub.size or sub.all():
                r.falha(f"elemento {n}: no plano longe, mas a caixa não pega nenhum vão")
        for q in d.quando.split("|"):
            rot = q.removeprefix("rotina:")
            if q.startswith("rotina:") and geo.rotinas.get(rot) not in geo.pontos:
                r.falha(f"elemento {n}: a rotina {rot!r} não tem ponto na geometria")
    for v in cen.get("luz") or ():
        el = v.get("elemento", "") if isinstance(v, dict) else ""
        if el and el not in nomes:
            r.falha(f"luz {v.get('nome', '?')}: o elemento {el!r} não existe")


# ---------------------------------------------------------------- a prévia


def _quadro(folha: Path, tag: str, i: int = 0) -> Image.Image | None:
    try:
        d = json.loads(folha.read_text(encoding="utf-8"))
        t = next(t for t in d["meta"]["frameTags"] if t["name"] == tag)
        f = d["frames"][t["from"] + i]["frame"]
        im = Image.open(folha.with_name(d["meta"]["image"])).convert("RGBA")
    except (OSError, ValueError, KeyError, StopIteration, IndexError):
        return None
    return im.crop((f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]))


def _pes(im: Image.Image) -> tuple[int, int]:
    a = np.asarray(im)[..., 3] > 0
    ys, xs = np.nonzero(a)
    return (int((xs.min() + xs.max() + 1) // 2), int(ys.max() + 1)) if len(ys) else (im.width // 2, im.height)


def previa(cena: Image.Image, geo, por_cima: dict[str, tuple[np.ndarray, int, int]], saida: Path) -> Path:
    """A geometria desenhada sobre a ``cena`` (o fundo e a estrutura já montados, px QHD): os pisos e os
    limites, a Condessa em cada ponto (sentada nos da noite e do chá), o ``por-cima`` por cima dela lá em
    cima, a gata nos pontos dela, os ocupados, a borda dos pets e as vagas."""
    im = cena.convert("RGBA").copy()
    idle = _quadro(CONDESSA / "condessa-sheet.json", "idle", 7)
    sentada = _quadro(CONDESSA / "fogueira" / "fogueira-sheet.json", "sentada")
    gata = _quadro(CONDESSA / "gato" / "gato-sheet.json", "gato-sentado")
    sentar = {p for r, p in geo.rotinas.items() if r in ("cha", "noite")}
    for nome_p, (xb, piso) in geo.pontos.items():
        q = sentada if nome_p in sentar and sentada is not None else idle
        if q is None:
            continue
        px, py = _pes(q)
        im.alpha_composite(q, (_q(xb) - px, _q(geo.pisos[piso]) - py))
    if gata is not None:
        for xb, piso in set(geo.gata_pontos.values()):
            px, py = _pes(gata)
            im.alpha_composite(gata, (_q(xb) - px, _q(geo.pisos[piso]) - py))
    for _piso, (img, x, y) in por_cima.items():
        im.alpha_composite(Image.fromarray(img), (x, y))
    d = ImageDraw.Draw(im)
    for piso, yb in geo.pisos.items():
        lo, hi = (_q(v) for v in geo.limites[piso])
        d.line((lo, _q(yb), hi, _q(yb)), fill=(90, 240, 255, 255), width=3)
    for nome_o, (lo, hi, pisos) in geo.ocupados.items():
        for piso in pisos:
            y = _q(geo.pisos[piso])
            d.rectangle((_q(lo), y - 40, _q(hi), y), outline=(255, 80, 80, 255), width=3)
            d.text((_q(lo) + 4, y - 38), nome_o, fill=(255, 120, 120, 255))
    for nome_p, (xb, piso) in geo.pontos.items():
        d.text((_q(xb) - 20, _q(geo.pisos[piso]) + 6), nome_p, fill=(255, 255, 255, 255))
    if geo.degraus is not None:   # (I10b) o caminho dos pés na escada de degraus
        tr = geo.degraus.trilha(geo.pisos, True)
        d.line([(_q(x), _q(y)) for x, y in tr], fill=(120, 255, 140, 255), width=3)
        for x, y in tr:
            d.ellipse((_q(x) - 5, _q(y) - 5, _q(x) + 5, _q(y) + 5), outline=(120, 255, 140, 255), width=2)
    b = next((b for b in geo.bordas.values() if b.x is not None), None)
    if b is not None:
        d.line((_q(b.x), 0, _q(b.x), im.height), fill=(255, 120, 220, 200), width=2)
    for nome_v, (x, y, w, h) in geo.vagas.items():
        d.rectangle((_q(x), _q(y), _q(x + w), _q(y + h)), outline=(255, 200, 60, 255), width=2)
        d.text((_q(x) + 4, _q(y) + 4), nome_v, fill=(255, 200, 60, 255))
    saida.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(saida)
    return saida


__all__ = ["FOLGA_CAMERA", "Resultado", "conferir", "plano_nos_vaos", "por_cima_ok", "previa", "recortar",
           "borda_aparece", "vaos"]
