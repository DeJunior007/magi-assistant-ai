"""Prepara as camadas do palco (roda uma vez; o palco chama sozinho se faltar).

Entradas (as imagens do Pedro na pasta de ``PET2D_NOVA_UI``; sem ela, ``~/Downloads/nova-ui/``; só lidas):
  - fundo: cidade, lua e sakuras (JPEG 2752×1536, opaco);
  - frente: ponte de pedra, estandarte e computador (JPEG 2752×1536) sobre um fundo quase preto
    liso (≈ #110a21), sem canal alfa.

Saída em ``hud/pet2d/assets/``: ``fundo.png`` (RGB) e ``frente.png`` (RGBA) já na escala da tela
e recortados no retângulo do palco, mais ``camadas.json`` com o retângulo e os parâmetros (se o
retângulo mudar, o palco refaz).

Chroma key da frente (o fundo é liso: desvio ≈ 1 nível por canal, mas a arte também tem tons
escuros, então um corte global comeria sombras e contornos):
  1. cor de fundo = mediana da borda da imagem;
  2. ``d`` = distância euclidiana de cada pixel até ela;
  3. candidatos = ``d < ALTO``; só vira transparente o candidato **ligado à borda** da imagem
     (preenchimento por dilatação geodésica numa grade 4× menor, depois volta à resolução cheia
     e é cortado de novo pelos candidatos). Assim o vão sob a ponte some (vê-se a cidade), mas
     o interior escuro da porta e das janelas fica;
  4. nessa região (mais uma faixa de ``FAIXA`` px com ``d < TOPO``, que pega o brilho da
     lanterna), alfa em rampa ``(d - BAIXO) / (TOPO - BAIXO)`` e a cor é "desmisturada"
     (``(I - (1 - a)·bg) / a``) para não deixar halo escuro no contorno nem no brilho da
     lanterna;
  5. redução para a escala da tela com alfa pré-multiplicado (sem franja escura).

Uso: ``/usr/bin/python3 hud/pet2d/preparar.py [--rect x,y,w,h]`` (precisa de Pillow e numpy).
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image

AQUI = Path(__file__).resolve().parent
ASSETS = AQUI / "assets"
NOVA_UI = Path(os.environ.get("PET2D_NOVA_UI", "~/Downloads/nova-ui")).expanduser()
FUNDO_SRC = NOVA_UI / "Generated Image November 09, 2026 - 3_09PM.jpg"
FRENTE_SRC = NOVA_UI / "Generated Image November 09, 2026 - 3_12PM.jpg"

TELA = (2560, 1440)  # DP-1
# Palco = centro vazio do HUD, medido no mockup (image.png, 1672×941): x 488..1360, y 107..647.
MOCKUP = (1672, 941)
PALCO_MOCKUP = (488, 107, 1360, 647)
# No mockup as duas camadas ocupam a largura da tela inteira; o palco é uma janela para elas.
# Deslocamento vertical (px da tela) medido pela lua (fundo) e pela lanterna/estandarte (frente).
DY_FUNDO = -8
DY_FRENTE = 26

BAIXO = 9.0  # d abaixo disso: transparente
ALTO = 34.0  # d abaixo disso e ligado à borda: região de fundo
TOPO = 52.0  # d acima disso: opaco (rampa de BAIXO a TOPO)
FAIXA = 16  # px além da região de fundo onde a rampa ainda vale
GRADE = 4  # fator da grade grossa da conectividade
RAIO = 7  # erosão: frestas mais finas que 2·RAIO px não ligam regiões
VERSAO = 3  # muda quando o algoritmo muda (força refazer)


def rect_padrao(tela: tuple[int, int] = TELA) -> tuple[int, int, int, int]:
    """Retângulo do palco na tela, pela proporção do mockup."""
    x0, y0, x1, y1 = PALCO_MOCKUP
    sx, sy = tela[0] / MOCKUP[0], tela[1] / MOCKUP[1]
    x, y = round(x0 * sx), round(y0 * sy)
    return x, y, round(x1 * sx) - x, round(y1 * sy) - y


def _caixa(m: np.ndarray, r: int) -> np.ndarray:
    """Quantos pixels verdadeiros há na janela (2r+1)² em volta de cada pixel (imagem integral)."""
    pad = np.pad(m.astype(np.int32), r, mode="edge")
    pad = np.pad(pad, ((1, 0), (1, 0)))  # linha/coluna zero da imagem integral
    ii = pad.cumsum(0).cumsum(1)
    k = 2 * r + 1
    return ii[k:, k:] - ii[:-k, k:] - ii[k:, :-k] + ii[:-k, :-k]


def _erode(m: np.ndarray, r: int) -> np.ndarray:
    return _caixa(m, r) == (2 * r + 1) ** 2


def _dilate(m: np.ndarray, r: int) -> np.ndarray:
    return _caixa(m, r) > 0


def _ligado_a_borda(cand: np.ndarray) -> np.ndarray:
    """Pixels de ``cand`` (bool HxW) na região de fundo ligada à borda da imagem.

    Abertura por reconstrução: erode ``cand`` por ``RAIO`` (somem os rejuntes entre as pedras e
    outras frestas escuras com menos de 2·RAIO px, por onde o preenchimento vazaria para dentro
    da porta etc.), preenche a partir da borda numa grade ``GRADE``× menor (dilatação geodésica
    até parar), volta à resolução cheia, dilata ``RAIO + GRADE`` e corta pelos candidatos.
    """
    h, w = cand.shape
    ero = _erode(cand, RAIO)
    hg, wg = h // GRADE, w // GRADE
    blocos = ero[: hg * GRADE, : wg * GRADE].reshape(hg, GRADE, wg, GRADE).all(axis=(1, 3))
    sem = np.zeros_like(blocos)
    sem[0, :], sem[-1, :], sem[:, 0], sem[:, -1] = blocos[0, :], blocos[-1, :], blocos[:, 0], blocos[:, -1]
    while True:
        d = sem.copy()
        d[1:, :] |= sem[:-1, :]
        d[:-1, :] |= sem[1:, :]
        d[:, 1:] |= sem[:, :-1]
        d[:, :-1] |= sem[:, 1:]
        d &= blocos
        if (d == sem).all():
            break
        sem = d
    cheio = np.zeros((h, w), dtype=bool)
    cheio[: hg * GRADE, : wg * GRADE] = np.repeat(np.repeat(sem, GRADE, 0), GRADE, 1)
    cheio[hg * GRADE :, :] |= cheio[hg * GRADE - 1 : hg * GRADE, :]
    cheio[:, wg * GRADE :] |= cheio[:, wg * GRADE - 1 : wg * GRADE]
    return _dilate(cheio, RAIO + GRADE) & cand


def chroma(img: Image.Image) -> Image.Image:
    """RGB com fundo liso escuro → RGBA com o fundo transparente (ver docstring do módulo)."""
    a = np.asarray(img.convert("RGB"), dtype=np.float32)
    borda = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    bg = np.median(borda, axis=0)
    d = np.sqrt(((a - bg) ** 2).sum(axis=2))
    regiao = _ligado_a_borda(d < ALTO)
    # faixa de transição: até FAIXA px da região de fundo e d < TOPO (brilho da lanterna, contornos)
    regiao = regiao | (_dilate(regiao, FAIXA) & (d < TOPO))
    alfa = np.ones(d.shape, dtype=np.float32)
    alfa[regiao] = np.clip((d[regiao] - BAIXO) / (TOPO - BAIXO), 0.0, 1.0)
    seguro = np.maximum(alfa, 1e-3)[..., None]
    cor = np.clip((a - (1.0 - alfa[..., None]) * bg) / seguro, 0, 255)
    out = np.dstack([cor, alfa * 255.0]).round().astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def _escala_recorta(img: Image.Image, rect: tuple[int, int, int, int], dy: int, tela: tuple[int, int]) -> Image.Image:
    """Escala a camada para a largura da tela (alfa pré-multiplicado) e recorta o palco."""
    s = tela[0] / img.width
    tam = (tela[0], round(img.height * s))
    if img.mode == "RGBA":
        img = img.convert("RGBa").resize(tam, Image.LANCZOS).convert("RGBA")
    else:
        img = img.resize(tam, Image.LANCZOS)
    x, y, w, h = rect
    return img.crop((x, y - dy, x + w, y - dy + h))  # fora da imagem: preto/transparente


def preparar(rect: tuple[int, int, int, int] | None = None, tela: tuple[int, int] = TELA,
             fundo: Path = FUNDO_SRC, frente: Path = FRENTE_SRC, saida: Path = ASSETS) -> dict:
    rect = tuple(rect or rect_padrao(tela))
    saida.mkdir(parents=True, exist_ok=True)
    f = _escala_recorta(Image.open(fundo).convert("RGB"), rect, DY_FUNDO, tela)
    f.save(saida / "fundo.png", optimize=True)
    fr = _escala_recorta(chroma(Image.open(frente)), rect, DY_FRENTE, tela)
    fr.save(saida / "frente.png", optimize=True)
    meta = {"versao": VERSAO, "rect": list(rect), "tela": list(tela),
            "fundo": fundo.name, "frente": frente.name,  # só o nome: o caminho é pessoal
            "baixo": BAIXO, "alto": ALTO, "topo": TOPO}
    (saida / "camadas.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return meta


def atualizado(rect: tuple[int, int, int, int], saida: Path = ASSETS) -> bool:
    try:
        meta = json.loads((saida / "camadas.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return (meta.get("versao") == VERSAO and meta.get("rect") == list(rect)
            and (saida / "fundo.png").exists() and (saida / "frente.png").exists())


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--rect", help="x,y,w,h do palco na tela (padrão: proporção do mockup)")
    p.add_argument("--chroma-teste", metavar="PNG", help="só grava a frente inteira com chroma sobre magenta")
    a = p.parse_args()
    if a.chroma_teste:
        fr = chroma(Image.open(FRENTE_SRC))
        base = Image.new("RGBA", fr.size, (255, 0, 255, 255))
        base.alpha_composite(fr)
        base.convert("RGB").save(a.chroma_teste)
        return
    rect = tuple(int(v) for v in a.rect.split(",")) if a.rect else None
    print(preparar(rect))


if __name__ == "__main__":
    main()
