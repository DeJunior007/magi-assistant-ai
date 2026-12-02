"""Pokébola no lugar do Pochita (acessório ``pokemon``, APROVACAO 2026-11-29 do SDD condessa-acessorios).

``criar()`` devolve a ``fn(QImage) -> QImage`` do ``CondessaAtor.definir_visual``. Em cada quadro:

1. **Acha o Pochita** pela família laranja da paleta da Condessa (a mesma regra de cor das rampas por
   material do sprite: matiz 5–22°, saturação ≥ 0,62, valor ≥ 0,10). Vale o maior pedaço laranja (8
   vizinhos) com ``PX_MIN``…``PX_MAX`` px, mais os pedacinhos a ≤ 2 px da caixa dele (pernas soltas no
   sentar). Quadro sem o Pochita (costas, comer, deitada, só 6 px à vista): nada muda.
2. **Apaga o Pochita**: o laranja, o contorno e o olho (o laranja dilatado ``APAGAR_R`` px, com os
   buracos fechados), a serra (cinza-azulada, ligada a ele, nas linhas dele) e o contorno vinho que
   ainda encosta nisso (o da língua, a 2 px do laranja); e a lâmina da serra **acima** da cabeça
   (prata com dentes pretos, até ``SERRA_ACIMA`` linhas acima), que sai do quadro mas não entra na conta
   do tamanho da bola: fora dela, o vestido preenche. A escolha: cada pixel
   apagado **recebe a cor do vizinho do corpo** (de fora para dentro, em camadas; o de cima/baixo antes
   do lado, porque o vestido tem pregas verticais), e só vira transparente quando os vizinhos são todos
   transparentes (Pochita na borda da silhueta). Deixar tudo transparente abriria um buraco no vestido
   em volta da bola; a cor vizinha fica limpa porque o anel que sobra fora da bola é de 1–2 px e
   continua as pregas.
3. **Cola a Pokébola de frente, pendurada na corrente** (protótipo 68, revisão 2026-11-30: "fora de
   ângulo e menor do que deveria"). O lado mínimo é o maior lado da caixa apagada + ``MARGEM``; o
   centro horizontal é o da caixa e o topo da bola fica no topo do que foi apagado (onde a corrente
   encontra o Pochita), subindo até ``SUBIR_MAX`` px pela corrente quando o alto estreito do círculo
   não cobre os cantos de cima. Vale o **menor tamanho** cuja parte opaca cobre todos os pixels
   apagados (``posicionar``): primeiro os arquivos do tamanho certo, depois o maior ampliado por vizinho
   mais próximo (até lado mínimo + ``ESCALAR_ATE``). Assim nada do Pochita sobra fora da bola. O
   vermelho de uma Pokébola cai na família laranja: a fn vale para os quadros originais (o cache do
   ator), não para um quadro já trocado. No parapeito de lado a figura é cortada numa reta (a grade passa na
   frente): ali a bola é recortada na silhueta original (``cortado``).

O sprite é arte de IP de terceiros e fica **fora do repo**: ``<$MAGI_ACESSORIOS_DIR>/pokemon/pokebola.png``
(padrão ``~/.local/share/magi/acessorios/pokemon/``), mais os outros tamanhos ao lado como
``pokebola-<lado>.png`` (ex.: ``pokebola-16.png``, ``pokebola-20.png``). Enquanto a arte aprovada não
existe, o placeholder sai de ``hud/tools/pokebola_placeholder.py``. Sem o arquivo, ``disponivel()`` é
falso e a fn devolve o quadro como veio.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

from .acessorio_camada import pastas_padrao

log = logging.getLogger(__name__)

ARQUIVO = "pokebola.png"
PX_MIN = 20       # menos que isto à vista não é o Pochita (deitada: 6 px por baixo do braço)
PX_MAX = 400      # mais que isto é outra coisa laranja (o fogo tem ~190 px numa folha própria)
JUNTAR = 2        # pedacinho laranja a até 2 px da caixa do maior entra junto
APAGAR_R = 1      # o contorno do Pochita tem 1 px
SERRA_R = 3       # a serra (cinza-azulada) sai até 3 px do laranja, na altura dele
SERRA_ACIMA = 5   # ... e a lâmina de frente fica em cima da cabeça, até 5 linhas acima do laranja
ESCURO_MAX = 64   # contorno e dentes da lâmina: canal mais claro < 64 (a corrente dourada não entra)
MARGEM = 2        # lado mínimo da bola = maior lado da caixa apagada + 2 (o contorno dela por fora)
SUBIR_MAX = 4     # a bola sobe até 4 px pela corrente (o alto do círculo é estreito para os cantos)
ESCALAR_ATE = 8   # sem arquivo do tamanho, o maior sprite ampliado até lado mínimo + 8
PALIDO_PX = (60, 140)      # px do Pochita desbotado do comer/chá
PALIDO_ANEL = (0.15, 0.1)  # o contorno dele (2 px): ≥ 15 % vestido e ≥ 10 % traço escuro
LADO_MAX = 18     # a bola do idle: nunca maior que ela (Pedro: na escada/acordar ela crescia até 22)
CORTE_MIN = 5     # px seguidos do laranja encostados no vazio numa coluna: desenho cortado (parapeito)
_FMT = QImage.Format.Format_RGBA8888


def caminho() -> Path:
    """Onde o sprite da Pokébola é procurado (a primeira pasta de ``pastas_padrao``: a de fora do repo)."""
    return pastas_padrao()[0] / "pokemon" / ARQUIVO


def disponivel(arquivo: Path | None = None) -> bool:
    return (arquivo or caminho()).is_file()


def arquivos(arquivo: Path | None = None) -> list[Path]:
    """O sprite principal e os outros tamanhos ao lado (``<nome>-<lado>.png``; ``-v1``/``-v2`` não)."""
    arquivo = arquivo or caminho()
    if not arquivo.is_file():
        return []
    padrao = re.compile(rf"{re.escape(arquivo.stem)}-\d+{re.escape(arquivo.suffix)}")
    outros = sorted(p for p in arquivo.parent.iterdir() if padrao.fullmatch(p.name) and p.is_file())
    return [arquivo, *outros]


# ---------------------------------------------------------------- cor (família laranja da paleta)


def mascara_laranja(a: np.ndarray) -> np.ndarray:
    """``a`` RGBA (H, W, 4) uint8 → máscara da família "laranja" (HSV como ``colorsys``), só opacos."""
    rgb = a[..., :3].astype(np.float32) / 255.0
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx, mn = rgb.max(-1), rgb.min(-1)
    d = mx - mn
    s = np.where(mx > 0, d / np.maximum(mx, 1e-9), 0.0)
    dd = np.maximum(d, 1e-9)
    h = np.where(mx == r, ((g - b) / dd) % 6.0, np.where(mx == g, (b - r) / dd + 2.0, (r - g) / dd + 4.0))
    h = np.where(d == 0, 0.0, h) * 60.0
    return (a[..., 3] > 0) & (mx >= 0.10) & (h >= 5.0) & (h <= 22.0) & (s >= 0.62)


# ---------------------------------------------------------------- máscaras


def _dilatar(m: np.ndarray, r: int = 1) -> np.ndarray:
    out = m.copy()
    for _ in range(r):
        p = np.pad(out, 1)
        out = np.zeros_like(m)
        for dy in (0, 1, 2):
            for dx in (0, 1, 2):
                out |= p[dy:dy + m.shape[0], dx:dx + m.shape[1]]
    return out


def _componentes(m: np.ndarray) -> list[np.ndarray]:
    """Pedaços 8-conexos de ``m`` (poucos pixels: busca simples), cada um como array (n, 2) de (y, x)."""
    H, W = m.shape
    visto = np.zeros_like(m)
    comps = []
    for y0, x0 in zip(*np.nonzero(m), strict=True):
        if visto[y0, x0]:
            continue
        pilha, comp = [(y0, x0)], []
        visto[y0, x0] = True
        while pilha:
            y, x = pilha.pop()
            comp.append((y, x))
            for ny in (y - 1, y, y + 1):
                for nx in (x - 1, x, x + 1):
                    if 0 <= ny < H and 0 <= nx < W and m[ny, nx] and not visto[ny, nx]:
                        visto[ny, nx] = True
                        pilha.append((ny, nx))
        comps.append(np.array(comp))
    return comps


def _fechar_buracos(m: np.ndarray) -> np.ndarray:
    """``m`` mais o que ele cerca (o olho do Pochita): o que não chega à borda por fora de ``m``."""
    fora = ~m
    alcance = np.zeros_like(m)
    for borda in ((0, slice(None)), (-1, slice(None)), (slice(None), 0), (slice(None), -1)):
        alcance[borda] = fora[borda]
    while True:
        p = np.pad(alcance, 1)
        novo = (alcance | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]) & fora
        if (novo == alcance).all():
            return m | ~alcance
        alcance = novo


def mascara_morna(a: np.ndarray) -> np.ndarray:
    """Tons mornos apagados (matiz 0–35°, saturação 0,2–0,62, valor 0,3–0,85): a pele, o rubor e o Pochita
    desbotado do comer e do chá."""
    rgb = a[..., :3].astype(np.float32) / 255.0
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx, mn = rgb.max(-1), rgb.min(-1)
    d = mx - mn
    s = np.where(mx > 0, d / np.maximum(mx, 1e-9), 0.0)
    dd = np.maximum(d, 1e-9)
    h = np.where(mx == r, ((g - b) / dd) % 6.0, np.where(mx == g, (b - r) / dd + 2.0, (r - g) / dd + 4.0))
    h = np.where(d == 0, 0.0, h) * 60.0
    return (a[..., 3] > 0) & ((h <= 35.0) | (h >= 355.0)) & (s >= 0.2) & (s < 0.62) & (mx >= 0.3) & (mx <= 0.85)


def _saia(a: np.ndarray) -> np.ndarray:
    """O vestido claro (cinza-bege de pouca saturação, claro ou médio)."""
    rgb = a[..., :3].astype(np.int32)
    mx, mn = rgb.max(-1), rgb.min(-1)
    return (a[..., 3] > 0) & (mx >= 90) & (mx - mn <= 0.2 * np.maximum(mx, 1))


def achar_palido(a: np.ndarray) -> tuple[np.ndarray, tuple[int, int, int, int]] | None:
    """O Pochita desbotado (comer, chá: desenhado em tons de pele dentro do vestido): um pedaço morno de
    ``PALIDO_PX`` px, compacto (lados até 1,9:1, ≥ 55 % da caixa), cercado de traço escuro e de vestido
    (``PALIDO_ANEL``), entre 55 % e 85 % da altura da figura e perto do meio dela na horizontal (abaixo do
    rosto e das mãos no peito, acima dos joelhos). O de mais vestido em volta."""
    al = a[..., 3] > 0
    fy = np.nonzero(al)[0]
    if not len(fy):
        return None
    alto, base = fy.min() + 0.55 * (fy.max() - fy.min()), fy.min() + 0.85 * (fy.max() - fy.min())
    fx = np.nonzero(al)[1]
    meio, larg = (fx.min() + fx.max()) / 2, fx.max() - fx.min()
    saia = _saia(a)
    escuro = al & (a[..., :3].max(-1) < ESCURO_MAX)
    melhor, nota = None, 0.0
    for c in _componentes(mascara_morna(a)):
        if not PALIDO_PX[0] <= len(c) <= PALIDO_PX[1]:
            continue
        (y0, x0), (y1, x1) = c.min(0), c.max(0)
        h, w = y1 - y0 + 1, x1 - x0 + 1
        if max(h, w) > 1.9 * min(h, w) or len(c) < 0.55 * h * w or not alto <= (y0 + y1) / 2 <= base \
                or abs((x0 + x1) / 2 - meio) > 0.2 * larg:   # pendurado na frente, no meio
            continue
        m = np.zeros(a.shape[:2], bool)
        m[c[:, 0], c[:, 1]] = True
        anel = _dilatar(m, 2) & ~m & al
        n = max(1, int(anel.sum()))
        f_saia, f_escuro = (anel & saia).sum() / n, (anel & escuro).sum() / n
        if f_saia >= PALIDO_ANEL[0] and f_escuro >= PALIDO_ANEL[1] and f_saia > nota:
            melhor, nota = m, f_saia
    if melhor is None:
        return None
    ys, xs = np.nonzero(melhor)
    return melhor, (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))


def achar_pochita(a: np.ndarray) -> tuple[np.ndarray, tuple[int, int, int, int]] | None:
    """(máscara do laranja do Pochita, caixa (x0, y0, x1, y1) inclusiva) ou None (não está à vista); sem o
    laranja, o Pochita desbotado (``achar_palido``)."""
    comps = _componentes(mascara_laranja(a))
    if not comps:
        return achar_palido(a)
    maior = max(comps, key=len)
    if not PX_MIN <= len(maior) <= PX_MAX:
        return None
    y0, x0 = maior.min(0)
    y1, x1 = maior.max(0)
    m = np.zeros(a.shape[:2], bool)
    for c in comps:
        cy0, cx0 = c.min(0)
        cy1, cx1 = c.max(0)
        perto = cx1 >= x0 - JUNTAR and cx0 <= x1 + JUNTAR and cy1 >= y0 - JUNTAR and cy0 <= y1 + JUNTAR
        if c is maior or perto:
            m[c[:, 0], c[:, 1]] = True
    ys, xs = np.nonzero(m)
    return m, (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))


def mascara_apagar(a: np.ndarray, m: np.ndarray) -> np.ndarray:
    """O que sai junto com o laranja ``m`` e a bola cobre: o contorno (``APAGAR_R``), o olho (buracos) e a
    serra e a cauda (pixels cinza-azulados a até ``SERRA_R`` px, nas linhas do Pochita, ligados ao resto).
    A lâmina acima dele sai à parte (``mascara_serra_acima``)."""
    base = _fechar_buracos(_dilatar(m, APAGAR_R))
    ys = np.nonzero(m.any(1))[0]
    linhas = np.zeros_like(m)
    linhas[ys.min():ys.max() + 1, :] = True
    rgb = a[..., :3].astype(np.int16)
    azulado = (a[..., 3] > 0) & (rgb[..., 2] > rgb[..., 0] + 8)
    serra = _dilatar(m, SERRA_R) & linhas & azulado & ~base
    for c in _componentes(serra):
        if _dilatar(base, 1)[c[:, 0], c[:, 1]].any():
            base[c[:, 0], c[:, 1]] = True
    # o contorno vinho que ainda encosta (4 vizinhos) no apagado, nas linhas dele: o da língua (rosa, fora
    # do laranja) fica a 2 px; o casaco (verde-escuro) e as pregas (cinza) não são vinho
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    vinho = (a[..., 3] > 0) & (rgb.max(-1) < 100) & (r >= g + 15) & (r >= b)
    p = np.pad(base, 1)
    encosta = p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    return base | (encosta & vinho & linhas)


def mascara_serra_acima(a: np.ndarray, m: np.ndarray, base: np.ndarray) -> np.ndarray:
    """A lâmina da serra **acima** do Pochita (idle, andar: barra de prata com dentes pretos em cima da
    cabeça; não é um fecho): os cinza-azulados nas ``SERRA_ACIMA`` linhas acima do laranja ``m``, a até
    ``SERRA_R`` px dele, ligados ao ``base`` (o apagado), e o contorno e os dentes escuros encostados neles
    (2 camadas, nas mesmas linhas). Só entra no apagar: a bola não precisa cobrir, o vestido preenche."""
    ys = np.nonzero(m.any(1))[0]
    acima = np.zeros_like(m)
    acima[max(0, ys.min() - SERRA_ACIMA):ys.min(), :] = True
    rgb = a[..., :3].astype(np.int16)
    opaco = a[..., 3] > 0
    azulado = opaco & (rgb[..., 2] > rgb[..., 0] + 8)
    perto = _dilatar(m, SERRA_R) & acima & azulado & ~base
    serra = np.zeros_like(m)
    encosta = _dilatar(base, 1)
    for c in _componentes(perto):
        if encosta[c[:, 0], c[:, 1]].any():
            serra[c[:, 0], c[:, 1]] = True
    if not serra.any():
        return serra
    escuro = opaco & (rgb.max(-1) < ESCURO_MAX) & acima & ~base
    for _ in range(2):
        serra |= _dilatar(serra, 1) & escuro
    return serra


# ---------------------------------------------------------------- apagar e colar


def apagar(a: np.ndarray, m: np.ndarray) -> np.ndarray:
    """Os pixels de ``m`` recebem a cor do vizinho do corpo (cima, baixo, esquerda, direita), em camadas
    de fora para dentro; sem vizinho opaco (só transparente), viram transparentes."""
    a = a.copy()
    falta = m & (a[..., 3] > 0)
    H, W = falta.shape
    vizinhos = ((-1, 0), (1, 0), (0, -1), (0, 1))
    while falta.any():
        conhecido = ~falta
        pegou = np.zeros_like(falta)
        novo = a.copy()
        for y, x in zip(*np.nonzero(falta), strict=True):
            cor = None
            tem_vizinho = False
            for dy, dx in vizinhos:
                ny, nx = y + dy, x + dx
                if 0 <= ny < H and 0 <= nx < W and conhecido[ny, nx]:
                    tem_vizinho = True
                    if a[ny, nx, 3] > 0:
                        cor = a[ny, nx]
                        break
            if cor is not None:
                novo[y, x] = cor
                pegou[y, x] = True
            elif tem_vizinho:
                novo[y, x] = 0
                pegou[y, x] = True
        if not pegou.any():   # ilha sem vizinho nenhum (não acontece numa máscara dilatada): transparente
            novo[falta] = 0
            pegou = falta
        a, falta = novo, falta & ~pegou
    return a


def _ampliar(sprite: np.ndarray, lado: int) -> np.ndarray:
    """Vizinho mais próximo (pixel art) para ``lado``×``lado``."""
    iy = np.arange(lado) * sprite.shape[0] // lado
    ix = np.arange(lado) * sprite.shape[1] // lado
    return sprite[iy][:, ix]


def _candidatas(bolas: list[np.ndarray], minimo: int) -> list[np.ndarray]:
    """Os sprites com lado ≥ ``minimo`` (do menor ao maior), depois o maior ampliado até
    ``minimo + ESCALAR_ATE``."""
    bolas = sorted(bolas, key=lambda b: b.shape[0])
    out = [b for b in bolas if b.shape[0] >= minimo]
    maior = bolas[-1]
    lados = range(max(minimo, maior.shape[0] + 1), minimo + ESCALAR_ATE + 1)
    out += [_ampliar(maior, lado) for lado in lados]
    teto = [b for b in out if b.shape[0] <= LADO_MAX]
    if len(teto) < len(out) or not teto:   # nunca maior que a do idle: a de LADO_MAX fica por último
        exata = [b for b in bolas if b.shape[0] == LADO_MAX]
        teto.append(exata[0] if exata else _ampliar(maior, LADO_MAX))
    return teto


def posicionar(apagado: np.ndarray, bolas: list[np.ndarray]) -> tuple[np.ndarray, int, int]:
    """(sprite, x, y do canto) da bola que cobre ``apagado`` com a parte opaca: a menor que cobre, centrada
    na horizontal, com o topo no topo do apagado (a corrente) e subindo até ``SUBIR_MAX`` px. Nenhuma
    cobre (o Pochita maior que a bola do idle, ``LADO_MAX``, na escada): a de ``LADO_MAX``, centrada na
    caixa; o que ela não cobre já foi apagado com a cor do vestido em volta."""
    ys, xs = np.nonzero(apagado)
    x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())
    cands = _candidatas(bolas, max(x1 - x0 + 1, y1 - y0 + 1) + MARGEM)
    for sprite in cands:
        lado = sprite.shape[0]
        opaco = sprite[..., 3] > 0
        ox = (x0 + x1 + 1 - lado) // 2
        for subir in range(SUBIR_MAX + 1):
            oy = y0 - subir
            sy, sx = ys - oy, xs - ox
            if (sy >= 0).all() and (sy < lado).all() and (sx >= 0).all() and (sx < lado).all() \
                    and opaco[sy, sx].all():
                return sprite, ox, oy
    sprite = cands[-1]
    lado = sprite.shape[0]
    log.debug("pokébola: nenhum tamanho cobre a caixa %s; a maior (%d) centrada", (x0, y0, x1, y1), lado)
    return sprite, (x0 + x1 + 1 - lado) // 2, (y0 + y1 + 1 - lado) // 2


def colar(a: np.ndarray, sprite: np.ndarray, ox: int, oy: int) -> np.ndarray:
    """``sprite`` RGBA com o canto em (``ox``, ``oy``) (alfa por cima, recortado no quadro)."""
    h, w = sprite.shape[:2]
    H, W = a.shape[:2]
    sx0, sy0 = max(0, -ox), max(0, -oy)
    dx0, dy0 = max(0, ox), max(0, oy)
    dx1, dy1 = min(W, ox + w), min(H, oy + h)
    if dx1 <= dx0 or dy1 <= dy0:
        return a
    a = a.copy()
    src = sprite[sy0:sy0 + dy1 - dy0, sx0:sx0 + dx1 - dx0].astype(np.float32)
    dst = a[dy0:dy1, dx0:dx1].astype(np.float32)
    al = src[..., 3:4] / 255.0
    out_a = al + dst[..., 3:4] / 255.0 * (1 - al)
    rgb = (src[..., :3] * al + dst[..., :3] * (dst[..., 3:4] / 255.0) * (1 - al)) / np.maximum(out_a, 1e-6)
    a[dy0:dy1, dx0:dx1, :3] = np.clip(np.rint(rgb), 0, 255).astype(np.uint8)
    a[dy0:dy1, dx0:dx1, 3] = np.clip(np.rint(out_a[..., 0] * 255), 0, 255).astype(np.uint8)
    return a


def cortado(a: np.ndarray, m: np.ndarray) -> bool:
    """O corpo do Pochita ``m`` acaba num corte reto vertical da figura (no parapeito de lado a grade fica na
    frente dela): ``CORTE_MIN`` px seguidos de uma coluna encostam no transparente, sem contorno."""
    vazio = np.pad(a[..., 3] == 0, ((0, 0), (1, 1)))
    for lado in (vazio[:, :-2], vazio[:, 2:]):
        toca = m & lado
        for x in np.flatnonzero(toca.sum(0) >= CORTE_MIN):
            linhas = np.flatnonzero(~np.pad(toca[:, x], 1))
            if np.diff(linhas).max() - 1 >= CORTE_MIN:
                return True
    return False


# ---------------------------------------------------------------- QImage


def _np(im: QImage) -> np.ndarray:
    im = im.convertToFormat(_FMT)
    a = np.frombuffer(im.constBits(), np.uint8, count=im.sizeInBytes())
    a = a.reshape(im.height(), im.bytesPerLine())
    return a[:, :im.width() * 4].reshape(im.height(), im.width(), 4).copy()


def _qimage(a: np.ndarray, fmt: QImage.Format) -> QImage:
    h, w = a.shape[:2]
    return QImage(np.ascontiguousarray(a).tobytes(), w, h, w * 4, _FMT).copy().convertToFormat(fmt)


def trocar(a: np.ndarray, bolas: list[np.ndarray]) -> np.ndarray | None:
    """O quadro RGBA com a Pokébola no lugar do Pochita (``bolas``: os sprites RGBA quadrados, um por
    tamanho), ou None quando ele não está à vista."""
    achado = achar_pochita(a)
    if achado is None:
        return None
    m = mascara_apagar(a, achado[0])
    sprite, ox, oy = posicionar(m, bolas)
    out = colar(apagar(a, m | mascara_serra_acima(a, achado[0], m)), sprite, ox, oy)
    if cortado(a, achado[0]):   # a grade está na frente: a bola acaba no mesmo corte que o vestido
        out[a[..., 3] == 0] = a[a[..., 3] == 0]
    return out


def _carregar(arquivo: Path) -> list[np.ndarray]:
    bolas = []
    for p in arquivos(arquivo):
        im = QImage(str(p))
        if im.isNull():
            continue
        if im.width() != im.height():   # quadrada: a escolha do tamanho mede um lado só
            lado = max(im.width(), im.height())
            im = im.scaled(lado, lado, Qt.AspectRatioMode.IgnoreAspectRatio,
                           Qt.TransformationMode.FastTransformation)
        bolas.append(_np(im))
    return bolas


def criar(arquivo: Path | None = None):
    """A ``fn(QImage) -> QImage`` do ``definir_visual``. Sem o sprite (ou ilegível), a fn não troca nada."""
    arquivo = arquivo or caminho()
    bolas = _carregar(arquivo)
    if not bolas:
        log.info("pokébola: sem o sprite em %s, o Pochita fica", arquivo)

    def pokebola(img: QImage) -> QImage:
        if not bolas or img.isNull():
            return img
        out = trocar(_np(img), bolas)
        return img if out is None else _qimage(out, img.format())

    def pontos(img: QImage) -> list[tuple[int, int]]:
        """(M2) Onde a Pokébola fica no quadro (o meio da caixa do Pochita, o botão dela), para a estrelinha
        do tcham; [] sem o sprite ou sem o Pochita à vista."""
        if not bolas or img.isNull():
            return []
        achado = achar_pochita(_np(img))
        if achado is None:
            return []
        x0, y0, x1, y1 = achado[1]
        return [((x0 + x1) // 2, (y0 + y1) // 2)]

    pokebola.arquivo = arquivo   # para log e testes
    pokebola.pontos = pontos
    return pokebola


__all__ = ["achar_pochita", "apagar", "arquivos", "caminho", "colar", "criar", "disponivel", "mascara_apagar", "mascara_serra_acima",
           "mascara_laranja", "posicionar", "trocar"]
