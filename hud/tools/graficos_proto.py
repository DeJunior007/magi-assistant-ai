"""Prévia dos gráficos do santuário (SDD specs/hud-graficos): mede a tela de hoje e desenha propostas.

    QT_QPA_PLATFORM=offscreen .venv/bin/python hud/tools/graficos_proto.py medir  PASTA
    QT_QPA_PLATFORM=offscreen .venv/bin/python hud/tools/graficos_proto.py imagens PASTA
    QT_QPA_PLATFORM=offscreen .venv/bin/python hud/tools/graficos_proto.py gifs    PASTA
    QT_QPA_PLATFORM=offscreen .venv/bin/python hud/tools/graficos_proto.py papel   PASTA

**Não altera ``hud/wired``**: troca tabela e paleta só em memória (``Variante``) e recolore em memória a
moldura das unidades a partir da arte oficial. A PASTA fica fora do repo (a tela pode mostrar o papel da
rádio, que é de terceiros; com ``MAGI_SANTUARIO_DIR`` vazia ele não aparece). A capa do player é sintética.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("MAGI_PIKACHU_DIR", "/nonexistent/magi-pikachu")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ / "hud" / "tools"), str(RAIZ / "hud")]

import numpy as np  # noqa: E402
import santuario_tela_check as tc  # noqa: E402
from PySide6.QtCore import QRect, QSize  # noqa: E402
from PySide6.QtGui import QFontMetrics, QGuiApplication, QImage, QPainter  # noqa: E402
from scipy import ndimage  # noqa: E402
from wired import fonts  # noqa: E402
from wired import santuario_layout as L  # noqa: E402
from wired import santuario_textos as ST  # noqa: E402

QHD = QSize(2560, 1440)

# ------------------------------------------------------------------ cor (OKLab, WCAG, daltonismo)

_M1 = np.array([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566],
                [.0883024619, .2817188376, .6299787005]])
_M2 = np.array([[.2104542553, .7936177850, -.0040720468], [1.9779984951, -2.4285922050, .4505937099],
                [.0259040371, .7827717662, -.8086757660]])
#: Machado et al. 2009, severidade 1,0 (sobre RGB linear)
CVD = {
    "protanopia": np.array([[.152286, 1.052583, -.204868], [.114503, .786281, .099216],
                            [-.003882, -.048116, 1.051998]]),
    "deuteranopia": np.array([[.367322, .860646, -.227968], [.280085, .672501, .047413],
                              [-.011820, .042940, .968881]]),
    "tritanopia": np.array([[1.255528, -.076749, -.178779], [-.078411, .930809, .147602],
                            [.004733, .691367, .303900]]),
}


def hexa(h: str) -> np.ndarray:
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


def linear(rgb: np.ndarray) -> np.ndarray:
    c = np.asarray(rgb, float) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def srgb(lin: np.ndarray) -> np.ndarray:
    lin = np.clip(lin, 0, 1)
    return np.round(255 * np.where(lin <= .0031308, 12.92 * lin, 1.055 * lin ** (1 / 2.4) - .055))


def oklab(rgb: np.ndarray) -> np.ndarray:
    return np.cbrt(linear(rgb) @ _M1.T) @ _M2.T


def de_oklab(lab: np.ndarray) -> np.ndarray:
    return srgb((lab @ np.linalg.inv(_M2).T) ** 3 @ np.linalg.inv(_M1).T)


def lum(rgb: np.ndarray) -> np.ndarray:
    return linear(rgb) @ np.array([.2126, .7152, .0722])


def contraste(a, b):
    la, lb = lum(a), lum(b)
    return (np.maximum(la, lb) + .05) / (np.minimum(la, lb) + .05)


def dist(a: str, b: str, cvd: str | None = None) -> float:
    """Distância OKLab × 100 entre dois hex, com daltonismo simulado se ``cvd``."""
    pa, pb = hexa(a), hexa(b)
    if cvd:
        pa, pb = (srgb(linear(v) @ CVD[cvd].T) for v in (pa, pb))
    return float(100 * np.linalg.norm(oklab(pa) - oklab(pb)))


def array(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format.Format_RGB888)
    a = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(img.height(), img.bytesPerLine())
    return a[:, :img.width() * 3].reshape(img.height(), img.width(), 3).copy()


def imagem(a: np.ndarray) -> QImage:
    a = np.ascontiguousarray(np.clip(a, 0, 255).astype(np.uint8))
    return QImage(a.data, a.shape[1], a.shape[0], 3 * a.shape[1], QImage.Format.Format_RGB888).copy()


# ------------------------------------------------------------------ a tela de verdade


def fundo_tela(tam: QSize = QHD) -> QImage:
    """A tela real sem texto, barra nem gráfico (o que fica por baixo deles)."""
    tela, ator = tc.montar()
    tc.por(tela, ator, "casa")
    sn, agora = tc.snap()
    guarda, ST.desenhar = ST.desenhar, lambda *a, **k: []
    try:
        return tc.pintar(tela, tam, sn, agora)
    finally:
        ST.desenhar = guarda


def dados_cheios() -> dict:
    """Os dados de exemplo mais duas manchetes e os três eventos que o HUD mostra de verdade."""
    d = ST.dados_exemplo()
    d["news"] = [("16:41", "Kernel 7.3 sai com escalonador novo para jogos"),
                 ("15:02", "Chuva forte à noite")]
    d["net_mac"] = d["net_ping"] = d["net_series_up"] = None  # o HUD ainda não preenche
    d["events"] = ["[16:41:07] magui ativada", "[16:52:10] jogo detectado: Hades II"]
    return d


@dataclass
class Medida:
    caixa: str
    texto: str
    rect: QRect
    pontos: int
    cor: str
    cortado: bool
    pedido: str
    tipo: str = "texto"
    extra: dict = field(default_factory=dict)


def desenhar_medindo(img: QImage, dados: dict) -> list[Medida]:
    """Pinta os textos em ``img`` e devolve o que saiu, com a cor, o tamanho e o corte de cada um."""
    out: list[Medida] = []
    original = ST._Tela.texto

    def texto(self, it, s, cor, x=None):
        n = len(self.regs)
        original(self, it, s, cor, x)
        if len(self.regs) > n:
            r = self.regs[-1]
            out.append(Medida(it.caixa, r.texto, r.rect, it.pontos, L.cor(cor or it.cor, L.CAIXAS[it.caixa]),
                              r.texto.endswith("…"), s))

    ST._Tela.texto = texto
    p = QPainter(img)
    s = img.width() / 1920
    p.scale(s, s)
    try:
        regs = ST.desenhar(p, s, dados)
    finally:
        ST._Tela.texto = original
        p.end()
    out += [Medida(r.caixa, "", r.rect, 0, "", False, "", r.tipo) for r in regs if r.tipo != "texto"]
    return out


def miolo(fundo: np.ndarray, nome: str) -> np.ndarray:
    """A máscara do miolo pintado da moldura onde está a caixa: o liso perto da cor do meio dela."""
    x0, y0, x1, y1 = L.caixa_tela(L.CAIXAS[nome], fundo.shape[1], fundo.shape[0])
    lab = oklab(ndimage.uniform_filter(fundo.astype(float), (3, 3, 1)))
    med = np.median(lab[y0:y1, x0:x1].reshape(-1, 3), axis=0)
    m = np.linalg.norm(lab - med, axis=2) < .075
    m = ndimage.binary_opening(m, iterations=2)
    rot, _ = ndimage.label(m)
    cont = np.bincount(rot[y0:y1, x0:x1].ravel())
    cont[0] = 0
    return ndimage.binary_closing(rot == int(cont.argmax()), iterations=2)


def folgas(m: np.ndarray, r: QRect) -> dict[str, int]:
    """Distância (px) da tinta até o miolo acabar em cada lado (≥ 25% da faixa fora do miolo)."""
    x0, y0, x1, y1 = r.left(), r.top(), r.right(), r.bottom()
    h, w = m.shape
    out = {}
    for lado in ("esq", "dir", "cima", "baixo"):
        n = 0
        while True:
            if lado == "esq":
                pos, f = x0 - n, m[y0:y1 + 1, max(0, x0 - n)]
            elif lado == "dir":
                pos, f = x1 + n, m[y0:y1 + 1, min(w - 1, x1 + n)]
            elif lado == "cima":
                pos, f = y0 - n, m[max(0, y0 - n), x0:x1 + 1]
            else:
                pos, f = y1 + n, m[min(h - 1, y1 + n), x0:x1 + 1]
            lim = w if lado in ("esq", "dir") else h
            if pos <= 0 or pos >= lim - 1 or (f.size and f.mean() < .75):
                break
            n += 1
        out[lado] = n
    return out


def ocupacao(caixa: str, ms_: list[Medida], larg: int = 2560, alt: int = 1440) -> float:
    """Área coberta pelos retângulos de tinta / área da caixa."""
    x0, y0, x1, y1 = L.caixa_tela(L.CAIXAS[caixa], larg, alt)
    m = np.zeros((alt, larg), bool)
    for r in (x.rect for x in ms_ if x.caixa == caixa):
        m[max(0, r.top()):r.bottom() + 1, max(0, r.left()):r.right() + 1] = True
    return float(m[y0:y1, x0:x1].mean())


def medir(dados: dict, fundo: QImage) -> tuple[list[Medida], dict]:
    img = QImage(fundo)
    ms_ = desenhar_medindo(img, dados)
    base, com = array(fundo), array(img)
    tinta = (base != com).any(axis=2)
    miolos: dict[str, np.ndarray] = {}
    caixas: dict[str, dict] = {}
    for m in ms_:
        if m.caixa not in miolos:
            miolos[m.caixa] = miolo(base, m.caixa)
        m.extra["folga"] = folgas(miolos[m.caixa], m.rect)
        if m.tipo != "texto":
            continue
        r = m.rect.adjusted(-1, -1, 1, 1)
        viz = base[r.top():r.bottom() + 1, r.left():r.right() + 1].reshape(-1, 3)
        c = contraste(hexa(m.cor), viz)
        m.extra["med"], m.extra["pior"] = float(np.median(c)), float(np.percentile(c, 5))
    for n in L.CAIXAS:
        x0, y0, x1, y1 = L.caixa_tela(L.CAIXAS[n], 2560, 1440)
        caixas[n] = {"px": (x1 - x0, y1 - y0), "tinta": float(tinta[y0:y1, x0:x1].mean()),
                     "ocupa": ocupacao(n, ms_)}
    return ms_, caixas


def cmd_medir(out: Path) -> None:
    fundo = fundo_tela()
    rel: dict = {"caixas": {}, "textos": {}}
    for nome, dados in (("normal", dados_cheios()), ("extremo", ST.dados_extremos())):
        ms_, caixas = medir(dados, fundo)
        rel["caixas"][nome] = caixas
        rel["textos"][nome] = [
            dict(caixa=m.caixa, tipo=m.tipo, texto=m.texto, pontos=m.pontos, cor=m.cor, cortado=m.cortado,
                 rect=[m.rect.x(), m.rect.y(), m.rect.width(), m.rect.height()], **m.extra) for m in ms_]
    (out / "medidas-hoje.json").write_text(json.dumps(rel, ensure_ascii=False, indent=1), encoding="utf-8")
    print(out / "medidas-hoje.json")


# ------------------------------------------------------------------ as propostas

#: cores de MELCHIOR, BALTHASAR e CASPER: frias e pastéis, com a distância conferida (``medir``)
UNIDADES_COR = {
    "hoje": ("#b080d0", "#b0b070", "#7070d0"),
    "A brejo e gelo": ("#c690db", "#68be83", "#a2dbff"),
    "B aurora": ("#fbbaf2", "#34c1a6", "#9d96e5"),
    "C névoa": ("#ebc8ff", "#a6c690", "#62a2c7"),
}
#: o resto da tela: rótulos lavanda-acinzentados (longe do lilás do MELCHIOR), estado bom calmo, alerta quente
NEUTRAS = {"tx": "#f4f2fb", "mu": "#b8b4d8", "pk": "#f0a0d0", "cr": "#ffe2c4", "dr": "#ecc8a4",
           "fundo": "#352c6c", "grade": "#443c80",
           "ok": "#b8b4d8", "alerta": "#f4c078", "perigo": "#ff9a8c", "ti": "#f0b8dc"}


@dataclass(frozen=True)
class TextoP(L.Texto):
    """Um ``Texto`` que pode descer para 13 px se não couber (``desce``)."""

    desce: bool = False


def X(px: float) -> float:
    return px * L.MOCK_W / 2560


def Y(px: float) -> float:
    return px * L.MOCK_H / 1440


def t(caixa: str, x: float, y: float, pontos: int, fixo: str = "", chave: str | None = None, cor: str = "tx",
      alinha: str = "l", ate: float | None = None, desce: bool = False) -> TextoP:
    """Um texto com as coordenadas em px QHD (a tabela guarda no quadro do mockup)."""
    return TextoP(caixa, X(x), Y(y), pontos, fixo, chave, cor, alinha, None if ate is None else X(ate), desce)


def _caixa(nome: str, x0: float, y0: float, x1: float, y1: float, madeira: bool = False) -> L.Caixa:
    return L.Caixa(nome, X(x0), Y(y0), X(x1), Y(y1), madeira)


@dataclass
class Variante:
    paleta: dict
    caixas: dict
    textos: list
    barras: list
    graficos: list
    unidades: tuple[str, str, str] | None = None  # recolore as molduras das unidades
    relogio: str = "B"
    extras: bool = True
    limpar_placa: bool = True


def recomendada(cores: str = "A brejo e gelo", relogio: str = "A") -> Variante:
    """O conjunto recomendado: 26 px nos dados, 13 px só no que não cabe, a grade de cada caixa refeita."""
    uni = UNIDADES_COR[cores]
    pal = {**L.PALETA, **NEUTRAS, "vi": uni[0], "gr": uni[1], "bl": uni[2]}
    cx = dict(L.CAIXAS)
    for c in (_caixa("cabecalho", 166, 12, 880, 148), _caixa("relogio", 2036, 14, 2552, 148),
              _caixa("melchior-nome", 46, 296, 240, 410), _caixa("melchior", 264, 298, 708, 408),
              _caixa("balthasar-nome", 46, 450, 240, 566), _caixa("balthasar", 264, 450, 706, 562),
              _caixa("casper-nome", 46, 596, 240, 716), _caixa("casper", 264, 594, 708, 714),
              _caixa("atividade", 72, 784, 692, 966), _caixa("rede", 80, 1096, 698, 1298),
              _caixa("historico", 790, 1044, 1560, 1294), _caixa("spec", 1650, 1042, 2130, 1328),
              _caixa("player", 2106, 222, 2504, 430), _caixa("radio", 2122, 608, 2520, 896, True),
              _caixa("rodape-meio", 600, 1394, 2100, 1438)):
        cx[c.nome] = c
    tx: list = [
        t("cabecalho", 194, 56, 3, "汎用監視システム"),
        t("cabecalho", 194, 112, 2, "MAGI GAMER // GENERAL PURPOSE MONITORING SYSTEM", cor="mu", desce=True),
        t("centro", 1274, 60, 2, "私は、ここにいる。", alinha="c"),
        t("centro", 1274, 104, 2, "I AM HERE. · NODE 01 ONLINE", cor="mu", alinha="c"),
        t("learning", 1754, 62, 2, chave="learning", cor="ti"),
        t("learning", 1864, 62, 2, "学習", cor="mu"),
        t("learning", 1754, 100, 2, chave="learning_sub", cor="mu", desce=True),
        t("placa", 1080, 291, 2, "CONDESSA", cor="pk"),
        t("placa", 1184, 291, 2, chave="momento", cor="tx", ate=1346, desce=True),
        t("placa", 1448, 291, 2, chave="chip", cor="mu", alinha="r", ate=1352, desce=True),
        t("magi", 56, 237, 2, "MAGI SYSTEM", cor="ti"),
        t("led", 606, 239, 2, chave="led", cor="mu", alinha="c", desce=True),
    ]
    if relogio == "A":  # moldura própria, cópia da do LEARNING
        tx += [t("relogio", 2266, 58, 2, chave="dia_jp", alinha="r"),
               t("relogio", 2266, 98, 2, chave="data", cor="mu", alinha="r"),
               t("relogio", 2288, 79, 6, chave="hora"), t("relogio", 2496, 92, 3, chave="segundos", cor="pk",
                                                           alinha="r")]
    else:  # sem moldura nova: data à esquerda do poste pintado, hora à direita dele
        tx += [t("relogio", 2276, 58, 2, chave="dia_jp", alinha="r"),
               t("relogio", 2276, 98, 2, chave="data", cor="mu", alinha="r"),
               t("relogio", 2340, 79, 6, chave="hora"), t("relogio", 2544, 92, 3, chave="segundos", cor="pk",
                                                           alinha="r")]
    ba: list = []
    unis = (("melchior", 353, "CPU", "vi"), ("balthasar", 505, "GPU", "gr"), ("casper", 655, "MEMÓRIA", "bl"))
    for u, (nome, y0, papel, cor) in enumerate(unis):
        tx += [t(f"{nome}-nome", 58, y0 - 20, 3, nome.upper(), cor=cor),
               t(f"{nome}-nome", 58, y0 + 24, 2, papel, cor="tx"),
               t(nome, 668, y0, 2, chave=f"estado.{u}", cor="ok", alinha="c")]
        for j in range(3):
            y = y0 + 33 * (j - 1)
            tx += [t(nome, 278, y, 2, chave=f"rotulo.{u}.{j}", cor="mu"),
                   t(nome, 626, y, 2, chave=f"unidade.{u}.{j}.v", alinha="r", ate=486, desce=True)]
            ba.append(L.Barra(nome, X(352), Y(y), X(128), f"unidade.{u}.{j}.barra", cor, 3, .02))
    # SYSTEM ACTIVITY: o FPS grande com mínimo, média e máximo; o uso da MAGI à direita
    tx += [t("atividade", 92, 808, 2, "SYSTEM ACTIVITY", cor="ti"),
           t("atividade", 90, 882, 6, chave="fps", ate=242),
           t("atividade", 92, 945, 2, chave="sinal", cor="mu"), t("atividade", 250, 846, 2, "FPS", cor="mu"),
           t("atividade", 418, 808, 2, "USO DA MAGI", cor="ti")]
    for j, ch in enumerate(("min", "avg", "max")):
        tx.append(t("atividade", 250, 879 + 33 * j, 2, chave=f"fps_{ch}", cor="mu"))
    for j, rot in enumerate(("CPU", "GPU", "RAM", "VRAM")):
        y = 846 + 33 * j
        tx += [t("atividade", 418, y, 2, rot, cor="mu"),
               t("atividade", 682, y, 2, chave=f"proprio.{j}.v", alinha="r", ate=606)]
        ba.append(L.Barra("atividade", X(480), Y(y), X(112), f"proprio.{j}.barra", "mu", 3, .02))
    # NETWORK: só o que tem dado; MAC e PING voltam quando o HUD medir
    tx += [t("rede-titulo", 62, 1066, 2, "NETWORK", cor="ti"),
           t("rede-titulo", 694, 1068, 2, chave="rede_estado", cor="ok", alinha="r")]
    for j, (rot, ch) in enumerate((("IP", "net_ip"), ("GATEWAY", "net_gateway"), ("DNS", "net_dns"))):
        tx += [t("rede", 92, 1122 + 34 * j, 2, rot, cor="mu"),
               t("rede", 188, 1122 + 34 * j, 2, chave=ch, ate=384)]
    tx += [t("rede", 92, 1236, 2, chave="rede_down"), t("rede", 92, 1270, 2, chave="rede_up"),
           t("rede", 396, 1122, 2, chave="pico_rede", cor="mu"), t("rede", 396, 1278, 2, "60 S", cor="mu"),
           t("rede", 684, 1278, 2, "AGORA", cor="mu", alinha="r")]
    # LOAD HISTORY: a legenda vira o valor de agora; eixos em 26 px
    tx += [t("historico", 804, 1066, 2, "LOAD HISTORY", cor="ti"),
           t("historico", 964, 1068, 2, "負荷履歴", cor="mu")]
    for j, (n, c) in enumerate((("cpu", "vi"), ("gpu", "gr"), ("ram", "bl"))):
        tx += [t("historico", 1195 + 122.67 * j, 1066, 2, "■", cor=c),
               t("historico", 1216 + 122.67 * j, 1066, 2, chave=f"agora.{n}", cor="tx")]
    tx += [t("historico", 804, 1100, 2, "100%", cor="mu"), t("historico", 804, 1172, 2, "50%", cor="mu"),
           t("historico", 804, 1244, 2, "0%", cor="mu")]
    tx += [t("historico", 0, 1277, 2, chave=f"eixo.{i}", cor="mu", alinha="c") for i in range(5)]
    # UNIT SPEC e PILOTS
    tx += [t("spec", 1662, 1064, 2, "UNIT SPEC", cor="ti"), t("spec", 1782, 1067, 2, "動作情報", cor="mu")]
    for i in range(5):
        tx += [t("spec", 1662, 1097 + 29 * i, 2, chave=f"spec.{i}.k", cor="mu", ate=1708),
               t("spec", 1712, 1097 + 29 * i, 2, chave=f"spec.{i}.v", ate=2126, desce=True)]
    tx += [t("spec", 1662, 1248, 2, "PILOTS", cor="ti"), t("spec", 1746, 1249, 2, "操縦者", cor="mu")]
    for i, y in enumerate((1280, 1309)):
        tx += [t("spec", 1662, y, 2, f"{i + 1:02d}", cor="mu"),
               t("spec", 2112, y, 2, chave=f"piloto.{i}.bateria", cor="tx", alinha="r", ate=2000),
               t("spec", 1700, y, 2, chave=f"piloto.{i}.nome", ate=1996, desce=True)]
    tx += [t("player", 2114, 241, 2, "NOW PLAYING", cor="ti"),
           t("player", 2496, 241, 2, chave="spotify", cor="mu", alinha="r")]
    tx += [t("radio", 2134, 637, 2, "RÁDIO AYANAMI", cor="ti"),
           t("radio", 2508, 637, 2, chave="live", cor="pk", alinha="r")]
    tx += [t("rodape", 128, 1416, 2, "MAGI"),
           t("rodape", 190, 1416, 2, "// MULTI AGENT GUIDANCE INTERFACE", cor="mu"),
           t("rodape-meio", 1350, 1416, 2, chave="eventos", cor="tx", alinha="c", desce=True),
           t("rodape", 2512, 1416, 2, "META+M · CONDESSA · PIXEL EDITION", cor="mu", alinha="r")]
    gr = [L.Grafico("historico", X(864), Y(1100), X(676), Y(146),
                    (("history.ram", "bl"), ("history.gpu", "gr"), ("history.cpu", "vi")), 4),
          L.Grafico("rede", X(396), Y(1142), X(288), Y(118),
                    (("net_series", "bl"), ("net_series_up", "pk")), 2)]
    return Variante(pal, cx, tx, ba, gr, uni, relogio)


def hoje(cores: str | None = None, relogio: str = "hoje") -> Variante:
    """A tabela de hoje; com ``cores``, só as três unidades mudam."""
    v = Variante(dict(L.PALETA), dict(L.CAIXAS), list(L.TEXTOS), list(L.BARRAS), list(L.GRAFICOS), None,
                 relogio, False, False)
    if cores:
        v.unidades = UNIDADES_COR[cores]
        v.paleta.update(zip(("vi", "gr", "bl"), v.unidades, strict=True))
    return v


class Aplicada:
    """``with Aplicada(v):`` troca a tabela e a pintura em memória e devolve tudo na saída."""

    def __init__(self, v: Variante):
        self.v = v

    def __enter__(self):
        v = self.v
        self.guarda = (L.PALETA, L.CAIXAS, L.TEXTOS, L.BARRAS, L.GRAFICOS, ST.valor, ST._Tela.texto,
                       ST._Tela.radio, ST._Tela.grafico, ST.desenhar)
        L.PALETA, L.CAIXAS = v.paleta, v.caixas
        L.TEXTOS, L.BARRAS, L.GRAFICOS = tuple(v.textos), tuple(v.barras), tuple(v.graficos)
        if not v.extras:
            return self
        velho_valor, velho_texto, velho_desenhar = ST.valor, ST._Tela.texto, ST.desenhar

        def valor(chave, snap, dados, agora):
            return valor_novo(chave, snap, dados, agora, velho_valor)

        def texto(tela, it, s, cor, x=None):
            if getattr(it, "desce", False) and s and not _cabe(tela, it, s):
                it = replace(it, pontos=1)
            velho_texto(tela, it, s, cor, x)

        def desenhar(p, s, dados, caixas=None):
            regs = velho_desenhar(p, s, dados, caixas)
            tr = p.worldTransform()
            p.save()
            p.resetTransform()
            p.translate(round(tr.dx()), round(tr.dy()))
            tela = ST._Tela(p, round(1920 * s), round(1080 * s), regs)
            pintar_extras(tela, ST.snapshot(dados), caixas)
            p.restore()
            return regs

        ST.valor, ST._Tela.texto, ST._Tela.radio, ST._Tela.grafico = valor, texto, radio_novo, grafico_novo
        ST.desenhar = desenhar
        return self

    def __exit__(self, *_):
        (L.PALETA, L.CAIXAS, L.TEXTOS, L.BARRAS, L.GRAFICOS, ST.valor, ST._Tela.texto, ST._Tela.radio,
         ST._Tela.grafico, ST.desenhar) = self.guarda


def _cabe(tela, it, s: str) -> bool:
    fm = QFontMetrics(fonts.font("pixel", L.px_fonte(it.pontos, tela.w)))
    x0, _, x1, _ = tela.caixa(it.caixa)
    ax = L.grade_x(it.x, tela.w)
    lim = None if it.ate is None else L.tela_x(it.ate, tela.w)
    larg = {"l": (lim or x1) - ax, "r": ax - (lim or x0), "c": x1 - x0}[it.alinha]
    return fm.horizontalAdvance(ST.limpar(s.upper())) <= larg


def alerta_unidade(u: int, snap) -> str:
    """"ok", "alerta" ou "perigo" da unidade (hoje a tela escreve 正常 NORMAL sempre). Limites: D6."""
    carga = (snap.cpu, snap.gpu, snap.ram)[u]
    temp = (snap.cpu_temp, snap.gpu_temp, None)[u]
    if (temp or 0) >= 90 or (u == 2 and (carga or 0) >= 95):
        return "perigo"
    return "alerta" if (temp or 0) >= 80 or (u == 2 and (carga or 0) >= 88) else "ok"


def valor_novo(chave, snap, dados, agora, velho):
    nome, _, resto = chave.partition(".")
    if nome == "estado":
        n = alerta_unidade(int(resto), snap)
        return {"ok": "正常", "alerta": "異常", "perigo": "異常"}[n], n
    if nome == "rotulo":
        u, j = (int(v) for v in resto.split("."))
        return velho(f"unidade.{u}.{j}.k", snap, dados, agora)[0].split()[-1], None
    if nome == "agora":
        return f"{resto} {ST.ms.num(getattr(snap, resto), suffix='%')}", None
    if nome.startswith("fps_"):
        rot = {"min": "MÍN", "avg": "MÉD", "max": "MÁX"}[nome[4:]]
        return f"{rot} {ST.ms.num(getattr(snap, nome))}", None
    if nome == "pico_rede":
        vs = [v for v in snap.net_series if v is not None]
        return (f"PICO {ST.ms.rate(max(vs))}" if vs else ""), None
    if nome == "piloto" and resto.endswith("bateria"):
        s, _ = velho(chave, snap, dados, agora)
        i = int(resto.split(".")[0])
        if i >= len(snap.pilots):
            return s, "mu"
        pl = snap.pilots[i]
        baixa = isinstance(pl.battery, int | float) and pl.battery < 30
        return s, "alerta" if baixa and not pl.charging else None
    if nome == "piloto" and resto.endswith("nome") and int(resto.split(".")[0]) >= len(snap.pilots):
        return "VAZIO", "mu"
    s, c = velho(chave, snap, dados, agora)
    return s, "ok" if c == "gr" else c  # o verde do BALTHASAR não é mais cor de estado


def bloco(tela, caixa: str, x: float, ys: list[float], ate: float, s: str, cor: str) -> int:
    """``s`` quebrado em até ``len(ys)`` linhas de 26 px; se sobrar texto, 13 px em linhas de 17 px."""
    px = [L.px_fonte(n, tela.w) for n in (2, 1)]
    for pontos in (2, 1) if px[0] != px[1] else (2,):
        fm = QFontMetrics(fonts.font("pixel", px[2 - pontos]))
        larg = int(L.tela_x(X(ate), tela.w)) - L.grade_x(X(x), tela.w)
        yy = ys if pontos == 2 else list(range(round(ys[0]) - 5, round(ys[-1]) + 6, 17))
        linhas = ST._quebrar(ST.limpar(s.upper()), fm, larg, len(yy))
        if not any(v.endswith("…") for v in linhas):
            break
    for y, v in zip(yy, linhas, strict=False):
        tela.texto(t(caixa, x, y, pontos, cor=cor, ate=ate), v, None)
    return len(linhas)


def radio_novo(tela, news) -> None:
    if not news:
        bloco(tela, "radio", 2130, [704, 732, 760, 788], 2288, "Nenhuma notícia ainda", "tx")
        tela.texto(t("radio", 2130, 864, 2, cor="mu"), 'DIGA "NOVIDADES"', None)
        return
    for k, (hora, ttl) in enumerate(news[:2]):
        if k == 0:
            tela.texto(t("radio", 2130, 676, 2, cor="pk"), hora, None)
            bloco(tela, "radio", 2130, [706, 734, 762, 790, 818], 2290, ttl, "tx")
        else:
            bloco(tela, "radio", 2130, [855, 881], 2512, f"{hora} {ttl}", "mu")


def grafico_novo(tela, g, series) -> None:
    """Linhas de 3 px, grade pontilhada na célula da arte e o ponto de agora marcado."""
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QPen

    cx, w = L.CAIXAS[g.caixa], tela.w
    x0, x1 = L.grade_x(g.x, w), L.grade_x(g.x + g.w, w)
    y0, y1 = round(L.tela_y(g.y, tela.h)), round(L.tela_y(g.y + g.h, tela.h))
    p, cel = tela.p, max(2, round(w / L.GRADE_W))
    p.save()
    p.setClipRect(QRect(x0, y0, x1 - x0, y1 - y0))
    for i in range(g.grade + 1):
        yy = y0 + round(i * (y1 - y0 - 2) / g.grade)
        forte = i in (0, g.grade) or i * 2 == g.grade
        for xx in range(x0, x1, cel if forte else 3 * cel):
            p.fillRect(QRect(xx, yy, cel, 1 if not forte else 2), QColor(L.cor("grade", cx)))
    hist = g.caixa == "historico"
    vmax = 100. if hist else max([1.] + [v for vs, _ in series for v in vs if v is not None]) * 1.1
    folga = 2 * cel
    for vals, c in series:
        n = max(120 if hist else 60, len(vals))
        if sum(v is not None for v in vals) < 2:
            continue
        dx = (x1 - x0 - 1 - folga) / (n - 1)
        xs = x1 - 1 - folga - dx * (len(vals) - 1)
        pen = QPen(QColor(L.cor(c, cx)), max(2, round(3 * w / 2560)))
        pen.setCapStyle(Qt.PenCapStyle.SquareCap)
        p.setPen(pen)
        tr: list = []
        for i, v in enumerate([*vals, None]):
            if v is None:
                if len(tr) > 1:
                    p.drawPolyline(tr)
                fim = tr[-1] if tr else None
                tr = []
                continue
            f = min(1., max(0., v / vmax))
            tr.append(QPointF(round(xs + i * dx), round(y1 - 3 - f * (y1 - y0 - 6))))
        if fim is not None:  # o ponto de agora, com um anel da cor do miolo
            q = QRect(round(fim.x()) - cel, round(fim.y()) - cel, 2 * cel, 2 * cel)
            p.fillRect(q.adjusted(-2, -2, 2, 2), QColor("#1a1245"))
            p.fillRect(q, QColor(L.cor(c, cx)))
    p.restore()
    tela.regs.append(ST.Registro(g.caixa, QRect(x0, y0, x1 - x0, y1 - y0), "", "grafico"))


def pintar_extras(tela, snap, caixas=None) -> None:
    """O player: título em 2 linhas, artista, barra de progresso e tempo."""
    from PySide6.QtGui import QColor

    if caixas is not None and "player" not in caixas:
        return
    tr = snap.track
    x, ate = 2268, 2496
    if tr is None or not tr.title:
        tela.texto(t("player", x, 320, 2), "NADA TOCANDO", None)
        tela.texto(t("player", x, 354, 2, cor="mu", ate=ate), "ABRA O SPOTIFY", None)
        return
    n = bloco(tela, "player", x, [296, 324], ate, tr.title, "tx")
    tela.texto(t("player", x, 354 if n > 1 else 330, 2, cor="mu", ate=ate, desce=True), tr.artist or "", None)
    f = min(1., (tr.position or 0) / tr.length) if tr.length else 0.
    cel = max(2, round(tela.w / L.GRADE_W))
    bx0, bx1, by = L.grade_x(X(x), tela.w), L.grade_x(X(ate - 8), tela.w), round(L.tela_y(Y(380), tela.h))
    r = QRect(bx0, by, bx1 - bx0, 2 * cel)
    tela.p.fillRect(r, QColor(L.PALETA["fundo"]))
    tela.p.fillRect(QRect(bx0, by, round(r.width() * f / cel) * cel, 2 * cel), QColor(L.PALETA["pk"]))
    tela.regs.append(ST.Registro("player", r, "", "barra"))
    tela.texto(t("player", x, 412, 2, cor="mu"), ST.ms.mmss(tr.position), None)
    tela.texto(t("player", ate - 8, 412, 2, cor="mu", alinha="r"), ST.ms.mmss(tr.length), None)


# ------------------------------------------------------------------ arte em memória (a partir da oficial)

UNIDADES_RECT = ((20, 279, 742, 429), (20, 432, 742, 578), (20, 579, 742, 739))


def tingir(a: np.ndarray, rect: tuple, cor: str, forca: float = 1.) -> None:
    """Recolore a moldura dentro de ``rect`` para o matiz de ``cor``: a luz de cada pixel da arte fica, o
    musgo e os rebites também; o miolo escuro ganha só um fio do matiz."""
    x0, y0, x1, y1 = rect
    rec = a[y0:y1, x0:x1]
    lab = oklab(rec.astype(float))
    alvo = oklab(hexa(cor))
    c = np.hypot(lab[..., 1], lab[..., 2])
    hh = np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) % 360
    calvo = float(np.hypot(alvo[1], alvo[2]))
    u = alvo[1:] / calvo
    musgo = ndimage.binary_opening((hh > 95) & (hh < 150) & (c > .055) & (lab[..., 0] > .35))
    # o croma sobe com a luz da pedra (sombra quase neutra, brilho na cor), para ficar pastel e caber no sRGB
    brilho = np.clip(1.2 * lab[..., 0] / alvo[0], 0, 1)
    novo_c = np.where(lab[..., 0] < .27, np.clip(c, 0, .075), .95 * calvo * brilho)
    novo_c *= np.clip((lab[..., 0] - .08) / .12, 0, 1) * forca
    out = np.dstack([lab[..., 0], u[0] * novo_c, u[1] * novo_c])
    for _ in range(6):  # o que não cabe no sRGB perde croma, não muda de matiz
        lin = (out @ np.linalg.inv(_M2).T) ** 3 @ np.linalg.inv(_M1).T
        out[((lin < -.0005) | (lin > 1)).any(axis=2), 1:] *= .85
    liso = lab[..., 0] < .27  # o miolo: 40% do matiz da unidade, o resto o azul-noite de hoje
    out[liso, 1:] = .4 * out[liso, 1:] + .6 * lab[liso, 1:]
    fica = musgo | (lab[..., 0] > .9)
    r = 12
    h, w = rec.shape[:2]
    yy, xx = np.mgrid[:h, :w]
    dx = np.maximum(np.maximum(r - xx, xx - (w - 1 - r)), 0)
    dy = np.maximum(np.maximum(r - yy, yy - (h - 1 - r)), 0)
    fica |= np.hypot(dx, dy) > r
    rec[~fica] = de_oklab(out)[~fica]


def moldura_relogio(a: np.ndarray) -> None:
    """A moldura do relógio: a do LEARNING (x 1634–2030), copiada e alargada repetindo o meio dela."""
    y0, y1, x0, x1 = 14, 140, 1634, 2032
    org = a[y0:y1, x0:x1].copy()
    org[18:-18, 24:-24] = org[60:61, 240:241]  # o livro e o texto saem: miolo liso
    org[:, :30] = org[:, :-31:-1]  # os losangos da emenda: o lado esquerdo é o direito espelhado
    larg, ponta = 506, 60
    meio = org[:, ponta:-ponta]
    rep = np.concatenate([meio, meio[:, ::-1]], axis=1)[:, :larg - 2 * ponta]
    nova = np.concatenate([org[:, :ponta], rep, org[:, -ponta:]], axis=1)
    a[y0:y1, 2046:2046 + larg] = nova


def limpar_placa(a: np.ndarray) -> None:
    """A placa do NETWORK: o rabisco pintado (resto do texto apagado da arte) vira miolo liso."""
    x0, y0, x1, y1 = 52, 1044, 706, 1090
    rec = a[y0:y1, x0:x1]
    rec[:] = a[1200, 350]
    rec[:4], rec[-4:], rec[:, :5], rec[:, -5:] = ((58, 40, 104),) * 4
    rec[4:6, 5:-5] = (14, 8, 40)


def chapa_radio(a: np.ndarray) -> None:
    """Duas chapas de madeira escura (a própria tábua, mais funda) atrás das manchetes."""
    for x0, y0, x1, y1 in ((2120, 658, 2290, 836), (2120, 841, 2520, 892)):
        rec = a[y0:y1, x0:x1]
        novo = rec * .42 + np.array([20, 8, 22]) * .58
        novo[:3] *= .6
        novo[-3:] = rec[-3:] * .9 + 22
        for m in (np.s_[:5, :5], np.s_[:5, -5:], np.s_[-5:, :5], np.s_[-5:, -5:]):
            novo[m] = rec[m]
        rec[:] = novo.astype(np.uint8)


def vestir(base: np.ndarray, v: Variante) -> np.ndarray:
    a = base.copy()
    if v.unidades:
        for r, c in zip(UNIDADES_RECT, v.unidades, strict=True):
            tingir(a, r, c)
    if v.relogio == "A":
        moldura_relogio(a)
    if v.limpar_placa:
        limpar_placa(a)
        chapa_radio(a)
    return a


# ------------------------------------------------------------------ montar, conferir, rotular


def dados_previa() -> dict:
    """``dados_cheios`` com uma música inventada, o FPS com mínimo e máximo e a rede numa escala comum."""
    d = dados_cheios()
    d["net_series"] = [v * 220 for v in (*d["net_series"][:20], *d["net_series"])]
    d.update(fps=58, fps_min=41, fps_avg=57, fps_max=60,
             track={"title": "Cidade de Vidro", "artist": "Lua de Papel", "album": "Noite 1", "position": 83,
                    "length": 225, "playing": True})
    return d


def tela(v: Variante, dados: dict, base: np.ndarray, capa: QImage | None = None) -> QImage:
    img = imagem(vestir(base, v))
    with Aplicada(v):
        p = QPainter(img)
        p.scale(4 / 3, 4 / 3)
        ST.desenhar(p, 4 / 3, dados)
        p.end()
    return img


def conferir(v: Variante) -> list[str]:
    """O ``santuario_check.conferir`` com a tabela da variante: dados comuns, extremos e nenhum."""
    import santuario_check as sc

    erros = []
    with Aplicada(v):
        for nome, d in (("prévia", dados_previa()), ("extremos", ST.dados_extremos()),
                        ("vazio", {"agora": dados_previa()["agora"]})):
            for w, h in ((2560, 1440), (1920, 1080)):
                erros += [f"[{nome}] {e}" for e in sc.conferir(w, h, d)]
    return erros


def rotulo(img: QImage, texto: str, alto: int = 40) -> QImage:
    from PySide6.QtGui import QColor

    out = QImage(img.width(), img.height() + alto, QImage.Format.Format_RGB888)
    out.fill(QColor("#0e0a20"))
    p = QPainter(out)
    p.drawImage(0, alto, img)
    f = fonts.font("pixel", 26)
    p.setFont(f)
    p.setPen(QColor("#ffffff"))
    s = ST._cortar(ST.limpar(texto.upper()), QFontMetrics(f), img.width() - 16)
    p.drawText(8, alto - 11, s)
    p.end()
    return out


def pilha(imgs: list[QImage], horizontal: bool = False, vao: int = 16) -> QImage:
    from PySide6.QtGui import QColor

    ls, hs = [i.width() for i in imgs], [i.height() for i in imgs]
    n = vao * (len(imgs) - 1)
    out = QImage(sum(ls) + n if horizontal else max(ls), max(hs) if horizontal else sum(hs) + n,
                 QImage.Format.Format_RGB888)
    out.fill(QColor("#0e0a20"))
    p, c = QPainter(out), 0
    for i in imgs:
        p.drawImage(c if horizontal else 0, 0 if horizontal else c, i)
        c += (i.width() if horizontal else i.height()) + vao
    p.end()
    return out


def recorte(img: QImage, r: tuple, k: int = 2) -> QImage:
    x0, y0, x1, y1 = r
    c = img.copy(x0, y0, x1 - x0, y1 - y0)
    return c.scaled(c.width() * k, c.height() * k)  # vizinho mais próximo


def antes_depois(pares: list[tuple[str, QImage]], r: tuple, k: int = 2) -> QImage:
    """Uma linha por versão: o recorte em 1:1 e ampliado ``k``× ao lado."""
    return pilha([rotulo(pilha([recorte(i, r, 1), recorte(i, r, k)], True), n) for n, i in pares])


AREAS = {"unidades": (16, 190, 760, 745), "relogio": (2010, 0, 2560, 170),
         "historico": (756, 1018, 1606, 1336),
         "rede": (16, 1010, 746, 1334), "atividade": (16, 750, 746, 1004), "spec": (1618, 1018, 2176, 1350),
         "player": (2070, 190, 2544, 580), "radio": (2080, 590, 2548, 920), "rodape": (0, 1380, 2560, 1440),
         "topo": (0, 0, 2560, 170), "placa": (1010, 240, 1512, 350)}


def cmd_imagens(out: Path) -> None:
    base = array(fundo_tela())
    d = dados_previa()
    agora, rec = tela(hoje(), d, base), tela(recomendada(), d, base)
    rec_b = tela(recomendada(relogio="B"), d, base)
    ext = ST.dados_extremos()
    ext_hoje, ext_rec = tela(hoje(), ext, base), tela(recomendada(), ext, base)

    def salvar(nome: str, img: QImage) -> None:
        img.save(str(out / nome))
        print(nome, f"{img.width()}×{img.height()}")

    salvar("01-tela-de-hoje.png", rotulo(agora, "01 · hoje · tela inteira 1:1"))
    pal = [("hoje", agora)] + [(f"paleta {n}", tela(recomendada(n), d, base)) for n in list(UNIDADES_COR)[1:]]
    r = AREAS["unidades"]
    grade = [rotulo(recorte(i, r, 2), n) for n, i in pal]
    salvar("02-unidades-paletas.png", pilha([pilha(grade[:2], True), pilha(grade[2:], True)]))
    salvar("03-unidades-recomendada.png",
           antes_depois([("hoje", agora), ("recomendada: paleta A, dados em 26 px", rec)], r))
    salvar("04-relogio.png", antes_depois([("relógio: hoje", agora), ("opção A: moldura própria", rec),
                                           ("opção B: respeitando o poste", rec_b)], AREAS["relogio"]))
    for i, (n, titulo) in enumerate((("historico", "load history"), ("rede", "network"),
                                     ("atividade", "system activity"), ("spec", "unit spec e pilots"),
                                     ("player", "now playing"), ("radio", "rádio ayanami")), 5):
        salvar(f"{i:02d}-{n}.png", antes_depois([(f"{titulo}: hoje", agora), (f"{titulo}: proposta", rec),
                                                 ("proposta com os valores mais longos", ext_rec)], AREAS[n]))
    r = AREAS["rodape"]
    salvar("11-rodape.png", pilha([rotulo(recorte(i, r, 1), n) for n, i in (("rodapé: hoje", agora),
                                                                         ("rodapé: proposta", rec))]
                                  + [rotulo(recorte(i, (0, r[1], 1280, r[3]), 2), n) for n, i in (
                                      ("rodapé: hoje 2x", agora), ("rodapé: proposta 2x", rec))]))
    salvar("12-cabecalho-e-placa.png", pilha([rotulo(recorte(i, AREAS["topo"], 1), n) for n, i in (
        ("cabeçalho: hoje", agora), ("cabeçalho: proposta", rec))] + [rotulo(recorte(i, AREAS["placa"], 2), n)
                                                                    for n, i in (("placa: hoje", agora),
                                                                                 ("placa: proposta", rec))]))
    salvar("13-tela-recomendada.png", rotulo(rec, "13 · conjunto recomendado · tela inteira 1:1"))
    salvar("14-tela-recomendada-extremos.png", rotulo(ext_rec, "14 · recomendado com os valores mais longos"))
    salvar("15-tela-de-hoje-extremos.png", rotulo(ext_hoje, "15 · hoje com os valores mais longos"))
    for nome, v in (("A", recomendada()), ("B", recomendada(relogio="B"))):
        for e in conferir(v):
            print("ERRO", nome, e)


# ------------------------------------------------------------------ exemplos animados (capa sintética)

FPS_GIF = 10


def capa_sintetica(n: int, lado: int = 320) -> np.ndarray:
    """Duas capas inventadas, feitas por conta: uma lua sobre ondas e um sol listrado sobre uma cidade."""
    yy, xx = np.mgrid[:lado, :lado] / lado
    if n == 0:
        a = np.dstack([40 + 120 * yy, 30 + 60 * yy, 110 + 90 * yy])
        a[np.hypot(xx - .62, yy - .32) < .17] = (250, 226, 240)
        a[np.hypot(xx - .55, yy - .28) < .14] = (70, 48, 134)
        for k in range(5):
            m = yy > .58 + .08 * k + .03 * np.sin(9 * xx + 1.7 * k)
            a[m] = (30 + 22 * k, 60 + 34 * k, 130 + 22 * k)
    else:
        a = np.dstack([230 - 120 * yy, 110 - 40 * yy, 150 + 20 * yy])
        m = (np.hypot(xx - .5, yy - .46) < .27) & ~((yy > .46) & ((yy * 26).astype(int) % 2 == 0))
        a[m] = (255, 214, 150)
        for k, h in enumerate((.72, .6, .78, .66, .8, .57, .7, .64)):
            a[(xx >= k / 8) & (xx < (k + .86) / 8) & (yy > h)] = (36, 22, 74)
    return np.clip(a, 0, 255).astype(np.uint8)


def paleta_do_quarto(base: np.ndarray, n: int = 28):
    from PIL import Image

    return Image.fromarray(base[160:1010, 780:2100]).quantize(n, method=Image.Quantize.MEDIANCUT)


def pixelar(a: np.ndarray, celulas: int, escala: int, pal) -> np.ndarray:
    """``a`` em ``celulas``² na paleta do quarto, sem pontilhado, ampliada por vizinho mais próximo."""
    from PIL import Image

    i = Image.fromarray(a).resize((celulas, celulas), Image.Resampling.BOX).quantize(
        palette=pal, dither=Image.Dither.NONE).convert("RGB")
    return np.asarray(i.resize((celulas * escala,) * 2, Image.Resampling.NEAREST))


def girar(a: np.ndarray, graus: float) -> np.ndarray:
    from PIL import Image

    return np.asarray(Image.fromarray(a).rotate(-graus, Image.Resampling.BILINEAR))


def estrela(a: np.ndarray, cx: int, cy: int, r: int, cor=(255, 240, 250)) -> None:
    """Um losango em cruz de células de 4 px: o "tcham" da casa."""
    for d in range(-r, r + 1):
        e = 4 if abs(d) < r else 2
        for x, y in ((cx + 4 * d, cy), (cx, cy + 4 * d)):
            a[max(0, y - e // 2):y + e // 2, max(0, x - e // 2):x + e // 2] = cor


CAPA_XY = (2114, 285, 133)  # o lugar da capa (px QHD)


def _moldura_capa(a: np.ndarray, x: int, y: int, n: int) -> None:
    """O chanfro em volta da capa: canto cortado, luz em cima e à esquerda, sombra embaixo, 4 rebites."""
    claro, medio, escuro, vao = (176, 150, 214), (104, 78, 160), (46, 30, 92), (20, 12, 52)
    a[y - 4:y + n + 4, x - 4:x + n + 4][:4] = claro
    a[y:y + n + 4, x - 4:x] = medio
    a[y + n:y + n + 4, x - 4:x + n + 4] = escuro
    a[y - 4:y + n + 4, x + n:x + n + 4] = escuro
    for cx, cy in ((x, y), (x + n, y), (x, y + n), (x + n, y + n)):
        a[cy - 6:cy + 6, cx - 6:cx + 6] = medio
        a[cy - 2:cy + 2, cx - 2:cx + 2] = claro
    for sx, sy in ((x - 6, y - 6), (x + n + 2, y - 6), (x - 6, y + n + 2), (x + n + 2, y + n + 2)):
        a[sy:sy + 4, sx:sx + 4] = vao


def _equalizador(a: np.ndarray, x: int, y: int, larg: int, n: int, i: int, ligado: float) -> None:
    """Barrinhas de 8 px em degraus de 4 (sorteadas com semente: nada lê o som)."""
    for k in range(n):
        alvo = .25 + .75 * abs(np.sin(.9 * i + 1.9 * k) * np.cos(.37 * i + .8 * k))
        alt = 4 * max(1, round(8 * alvo * ligado))
        bx = x + round(k * larg / n)
        for d in range(0, alt, 4):
            a[y - d - 3:y - d, bx:bx + round(larg / n) - 3] = (240, 160, 208) if d >= 24 else (162, 219, 255)


def _nota(a: np.ndarray, x: int, y: int, cor=(162, 219, 255)) -> None:
    """A nota musical em células de 2 px (o ♫ da fonte fica fino e duro)."""
    des = ("..#######", "..#######", "..#.....#", "..#.....#", "..#.....#", "###...###", "###...###",
           ".#.....#.")
    for j, lin in enumerate(des):
        for k, c in enumerate(lin):
            if c == "#":
                a[y + 2 * j:y + 2 * j + 2, x + 2 * k:x + 2 * k + 2] = cor


def quadros_player(versao: str, base: np.ndarray) -> list[np.ndarray]:
    """5 s: toca, troca de faixa (com tcham), toca, pausa. ``versao``: "disco", "cristal" ou "tv"."""
    pal = paleta_do_quarto(base)
    capas = [capa_sintetica(0), capa_sintetica(1)]
    v = recomendada()
    vest = vestir(base, v)
    faixas = [("Cidade de Vidro", "Lua de Papel", 83, 225), ("Sol Listrado", "Trem das Seis", 0, 198)]
    cx, cy, n = CAPA_XY
    x0, y0, x1, y1 = AREAS["player"]
    n4 = 132
    fotos = [pixelar(c, 44, 3, pal) for c in capas]
    out = []
    total = 5 * FPS_GIF
    for i in range(total):
        s = i / FPS_GIF
        troca = min(1., max(0., (s - 2.) / 1.))  # 0..1 de 2,0 a 3,0 s
        faixa = 0 if troca < .5 else 1
        parar = min(1., max(0., (s - 4.2) / .4))
        toca = 1 - parar
        d = dados_previa()
        ti, ar, pos, dur = faixas[faixa]
        seg = int(s if faixa == 0 else max(0, s - 2.5))
        d["track"] = {"title": ti, "artist": ar, "album": "", "position": pos + seg, "length": dur,
                      "playing": toca > .5}
        img = imagem(vest)
        with Aplicada(v):
            p = QPainter(img)
            p.scale(4 / 3, 4 / 3)
            ST.desenhar(p, 4 / 3, d, ["player"])
            p.end()
        a = array(img)
        if 0 < troca < 1:  # o texto sai e entra em blocos, da esquerda para a direita
            f = abs(2 * troca - 1)
            corte = 2264 + round(236 * f / 11) * 11
            a[284:372, corte:2500] = vest[284:372, corte:2500]
        gir = 360 * .22 * (s - max(0, s - 4.4))
        if versao == "disco":
            a[cy - 6:cy + n + 6, cx - 6:cx + n + 6] = (33, 22, 78)
            lado = 44
            yy, xx = np.mgrid[:lado, :lado] - (lado - 1) / 2
            r = np.hypot(xx, yy)
            foto = girar(capas[faixa], gir)
            disco = np.zeros((lado, lado, 3), np.uint8)
            disco[:] = (33, 22, 78)
            disco[r < 21.8] = (24, 16, 44)
            disco[(r < 21) & (r.astype(int) % 3 == 0)] = (44, 32, 78)
            ang = np.degrees(np.arctan2(yy, xx)) % 180
            disco[(abs(ang - 45) < 9) & (r < 21) & (r > 11)] = (92, 74, 140)
            mini = pixelar(foto, 22, 1, pal)
            mm = np.zeros_like(disco)
            mm[11:33, 11:33] = mini
            disco[r < 10.5] = mm[r < 10.5]
            disco[r < 1.5] = (240, 230, 250)
            if 0 < troca < 1:  # o disco desliza para cima e o novo desce
                f = round(44 * (1 - abs(2 * troca - 1)))
                cor = np.zeros_like(disco)
                cor[:] = (33, 22, 78)
                if f < 44:
                    cor[:44 - f] = disco[f:]
                disco = cor
            a[cy:cy + n4, cx:cx + n4] = np.kron(disco, np.ones((3, 3, 1), np.uint8))
            _moldura_capa(a, cx, cy, n4)
            levanta = parar if troca in (0, 1) else 1 - abs(2 * troca - 1)  # o braço sobe na troca e na pausa
            for k in range(14):
                bx, by = cx + 122 - round(k * (2.6 - 2.0 * levanta)), cy + 8 + 4 * k
                a[by:by + 4, bx:bx + 5] = (214, 200, 236) if k < 12 else (240, 160, 208)
        elif versao == "cristal":
            foto = fotos[faixa].copy()
            if 0 < troca < 1:  # a capa nova aparece bloco a bloco
                g = np.random.default_rng(7).random((11, 11))
                m = np.kron(g < troca, np.ones((12, 12), bool))
                foto = np.where(m[..., None], fotos[1], fotos[0])
            f = (s * .9) % 2.5 if s < 2.0 else 9
            if troca == 1:
                f = (s - 3.) * 2.2
            yy, xx = np.mgrid[:n4, :n4] // 3 * 3
            brilho = abs((xx + yy) / (2 * n4) - f) < .05
            foto = foto.astype(int)
            foto[brilho] += 60
            foto = (foto * (1 - .35 * parar)).clip(0, 255).astype(np.uint8)
            a[cy:cy + n4, cx:cx + n4] = foto
            faixa_eq = a[cy + 92:cy + n4, cx:cx + n4]
            faixa_eq[:] = (faixa_eq * .38 + np.array([20, 12, 52]) * .62).astype(np.uint8)
            _equalizador(a, cx + 5, cy + n4 - 4, n4 - 8, 10, i, toca)
            _moldura_capa(a, cx, cy, n4)
        else:
            foto = fotos[faixa].astype(float)
            foto[::3] *= .62
            yy, xx = np.mgrid[:n4, :n4] / n4 - .5
            foto *= (1 - .9 * np.maximum(abs(xx), abs(yy))[..., None] ** 2)
            foto[(np.arange(n4) // 3 * 3 == (i * 12) % n4)] += 26
            foto *= 1 - .45 * parar
            if 0 < troca < 1:  # a TV fecha numa linha e abre na faixa nova
                h = max(2, round(n4 / 2 * abs(2 * troca - 1)))
                m = abs(np.arange(n4) - n4 / 2) > h
                foto[m] = (14, 8, 34)
                foto[abs(np.arange(n4) - n4 / 2) <= min(h, 2)] = (236, 232, 255)
            foto[(np.maximum(abs(xx), abs(yy)) > .47) & (abs(xx) + abs(yy) > .9)] = (20, 12, 52)
            a[cy:cy + n4, cx:cx + n4] = foto.clip(0, 255).astype(np.uint8)
            _moldura_capa(a, cx, cy, n4)
            _equalizador(a, 2386, 541, 116, 14, i, toca * .5)  # no visor pintado do aparelho
        if .45 < troca < 1 or 3. <= s < 3.3:  # o tcham da faixa nova
            r = 2 + int((s * 10) % 3)
            estrela(a, cx + 18, cy + 16, r)
            estrela(a, cx + n4 - 14, cy + n4 - 26, r - 1, (162, 219, 255))
        # a nota no lugar do ♫ da fonte: pula de leve no compasso, some devagar na pausa
        a[226:256, 2366:2412] = vest[226:256, 2366:2412]
        _nota(a, 2374, 232 - (2 if toca > .5 and i % 5 < 2 else 0),
              (162, 219, 255) if toca > .5 else (110, 104, 160))
        out.append(a[y0:y1, x0:x1].copy())
    return out


def _perimetro(h: int, w: int) -> np.ndarray:
    """0..1 ao longo da borda do retângulo, em sentido horário, para o ponto da borda mais perto."""
    yy, xx = np.mgrid[:h, :w] // 5 * 5
    d = np.stack([yy, w - 1 - xx, h - 1 - yy, xx])
    lado = d.argmin(0)
    per = 2 * (h + w)
    pos = np.choose(lado, [xx, w + yy, w + h + (w - xx), 2 * w + h + (h - yy)])
    return pos / per


def quadros_moldura(base: np.ndarray) -> list[np.ndarray]:
    """6 s: a luz corre uma vez em cada unidade e para; a GPU esquenta e a moldura avisa."""
    v = recomendada()
    vest = vestir(base, v)
    x0, y0, x1, y1 = AREAS["unidades"]
    caixas = ["magi", "led"] + [n + f for n in ("melchior", "balthasar", "casper") for f in ("-nome", "")]
    out = []
    for i in range(6 * FPS_GIF):
        s = i / FPS_GIF
        d = dados_previa()
        sobe = min(1., max(0., (s - 3.) / .8))
        d["gpu_temp"] = round(49 + 35 * sobe)
        d["gpu"] = round(67 + 30 * sobe)
        a = vest.copy()
        for u, (r, cor) in enumerate(zip(UNIDADES_RECT, v.unidades, strict=True)):
            rec = a[r[1]:r[3], r[0]:r[2]].astype(float)
            pedra = lum(rec) > .035
            per = _perimetro(*rec.shape[:2])
            cabeca = (s - .25 * u) / 1.1
            if 0 < cabeca < 1.25:
                atras = cabeca - per
                f = np.where((atras > 0) & (atras < .22), 1 - atras / .22, 0) * pedra
                rec += f[..., None] * (hexa(cor) * .5 + 40)
            if u == 1 and s >= 3.4:  # o alerta: dois pulsos quentes e depois só um tom
                pulso = max(0., np.sin((s - 3.4) * np.pi / .5)) if s < 4.4 else .5
                k = round(pulso * 4) / 4
                quente = hexa("#f4c078") * lum(rec)[..., None] ** .5 * .75
                rec = np.where(pedra[..., None], rec * (1 - .45 * k) + quente * k, rec)
            a[r[1]:r[3], r[0]:r[2]] = rec.clip(0, 255)
        img = imagem(a)
        with Aplicada(v):
            p = QPainter(img)
            p.scale(4 / 3, 4 / 3)
            ST.desenhar(p, 4 / 3, d, caixas)
            p.end()
        a = array(img)
        if 3.8 <= s < 4.4:
            estrela(a, 700, 486, 2 + i % 3, (255, 226, 170))
            estrela(a, 640, 534, 1 + i % 2, (255, 226, 170))
        out.append(a[y0:y1, x0:x1].copy())
    return out


def quadros_historico(base: np.ndarray) -> list[np.ndarray]:
    """6 s: as linhas entram da esquerda; um ponto novo empurra tudo um passo; um pico marca com bandeira."""
    import math

    v = recomendada()
    vest = vestir(base, v)
    limpa = array(tela(v, {**dados_previa(), "history": {}}, base))
    x0, y0, x1, y1 = AREAS["historico"]
    gx0, gx1, gy0, gy1 = 864, 1540, 1100, 1246
    rng = np.random.default_rng(3)
    ruido = rng.normal(0, 3, (3, 140))
    hist = {"cpu": [22 + 8 * math.sin(i / 9) + ruido[0, i] for i in range(140)],
            "gpu": [52 + 14 * math.sin(i / 14) + ruido[1, i] for i in range(140)],
            "ram": [38 + i / 16 + ruido[2, i] / 5 for i in range(140)]}
    hist["gpu"][122:126] = [78, 92, 97, 84]
    out = []
    for i in range(6 * FPS_GIF):
        s = i / FPS_GIF
        novos = 0 if s < 2 else min(6, int((s - 2) / .4) + 1)
        d = dados_previa()
        d["history"] = {k: w[novos:120 + novos] for k, w in hist.items()}
        for k in ("cpu", "gpu", "ram"):  # o número rola até o valor do ponto novo
            ant, at = hist[k][118 + novos], hist[k][119 + novos]
            fr = 1. if s < 2 or s > 4.4 else min(1., ((s - 2) % .4) / .3)
            d[k] = round(ant + (at - ant) * fr)
        img = imagem(vest)
        with Aplicada(v):
            p = QPainter(img)
            p.scale(4 / 3, 4 / 3)
            ST.desenhar(p, 4 / 3, d, ["historico"])
            if s >= 3.2:  # a bandeira do pico
                px_ = gx1 - 11 - round((gx1 - gx0 - 11) / 119 * (119 - (124 - novos)))
                p.resetTransform()
                tl = ST._Tela(p, 2560, 1440, [])
                tl.texto(t("historico", min(px_ - 16, 1538), 1118, 2, cor="tx", alinha="r"), "PICO 97%", None)
            p.end()
        a = array(img)
        if s < 1.6:
            f = gx0 + round((gx1 - gx0) * s / 1.5 / 11) * 11
            a[gy0:gy1, max(gx0, f):gx1] = limpa[gy0:gy1, max(gx0, f):gx1]
            if f < gx1:
                a[gy0:gy1, f:f + 3] = (a[gy0:gy1, f:f + 3] * .5 + np.array([90, 100, 127])).astype(np.uint8)
        if 3.2 <= s < 3.9:
            estrela(a, px_, 1106, 1 + i % 3)
        out.append(a[y0:y1, x0:x1].copy())
    return out


def salvar_gif(caminho: Path, quadros: list[np.ndarray], titulo: str, k: int = 1) -> None:
    """GIF em laço com o rótulo em cima; ``k`` > 1 põe a versão ampliada ao lado da 1:1."""
    from PIL import Image

    ims = []
    for q in quadros:
        im = imagem(q)
        if k > 1:
            gr = im.scaled(im.width() * k, im.height() * k)
            im = pilha([im, gr], True)
        ims.append(Image.fromarray(array(rotulo(im, titulo))))
    ref = Image.new("RGB", (ims[0].width, ims[0].height * 3))
    for j, n in enumerate((0, len(ims) // 2, 3 * len(ims) // 4)):
        ref.paste(ims[n], (0, j * ims[0].height))
    pal = ref.quantize(256, method=Image.Quantize.MEDIANCUT)
    ims = [i.quantize(palette=pal, dither=Image.Dither.NONE) for i in ims]
    ims[0].save(caminho, save_all=True, append_images=ims[1:], duration=1000 // FPS_GIF, loop=0)
    print(caminho.name, ims[0].size, f"{caminho.stat().st_size / 1e6:.1f} MB")


def cmd_gifs(out: Path) -> None:
    base = array(fundo_tela())
    for n, (v, tit) in enumerate((("disco", "player vivo A: disco girando"),
                                  ("cristal", "player vivo B: capa em pixel com equalizador"),
                                  ("tv", "player vivo C: tela de tubo")), 16):
        salvar_gif(out / f"{n}-player-{v}.gif", quadros_player(v, base), f"{n} · {tit}", 2)
    salvar_gif(out / "19-moldura-viva.gif", quadros_moldura(base), "19 · moldura viva: abre, para e só avisa")
    salvar_gif(out / "20-grafico-vivo.gif", quadros_historico(base), "20 · gráfico vivo: entra, rola, pico")


# ------------------------------------------------------------------ o papel da rádio (só fora do repo)


def nitidez(a: np.ndarray) -> tuple[int, float]:
    """(cores diferentes, % de pixels iguais ao vizinho da direita): arte nítida tem poucas e muitos."""
    a = a[..., :3].astype(int)
    cores = len(np.unique(a.reshape(-1, 3), axis=0))
    return cores, float(100 * (abs(np.diff(a, axis=1)).max(axis=2) == 0).mean())


def cmd_papel(out: Path) -> None:
    """Compara o papel de hoje com o que dá para tirar só reamostrando e quantizando (nada é gerado)."""
    from PIL import Image
    from wired import santuario

    pasta = santuario.papel_dir()
    if not (pasta / "papel.png").exists():
        print("sem papel em", pasta)
        return
    pos = json.loads((pasta / "papel.json").read_text(encoding="utf-8"))
    papel = Image.open(pasta / "papel.png").convert("RGB")
    cena = fundo_tela()
    r = (pos["x"] - 24, pos["y"] - 24, pos["x"] + pos["w"] + 24, pos["y"] + pos["h"] + 24)

    def colar(im) -> QImage:
        a = array(cena)
        a[pos["y"]:pos["y"] + pos["h"], pos["x"]:pos["x"] + pos["w"]] = np.asarray(im.convert("RGB"))
        return pilha([recorte(imagem(a), r, 3), recorte(imagem(a), r, 1)], True)

    def grade(im, cel: int, n: int):
        w, h = pos["w"] // cel + 1, pos["h"] // cel + 1
        m = im.resize((w, h), Image.Resampling.BOX).quantize(n, method=Image.Quantize.MEDIANCUT,
                                                          dither=Image.Dither.NONE).convert("RGB")
        return m.resize((w * cel, h * cel), Image.Resampling.NEAREST).crop((0, 0, pos["w"], pos["h"]))

    versoes = [("hoje", papel), ("só quantizado em 10 cores", grade(papel, 1, 10)),
               ("grade de 2 px, 10 cores", grade(papel, 2, 10)),
               ("grade de 3 px, 8 cores", grade(papel, 3, 8))]
    for nome, env in (("traço antigo da rádio, tinta no papel", "MAGI_PAPEL_TRACO"),
                      ("locutora descartada, reduzida", "MAGI_PAPEL_LOCUTORA")):
        f = os.environ.get(env)
        if not f:
            continue
        im = Image.open(Path(f).expanduser()).convert("RGB")
        mold = Image.open(santuario.MOLDURAS_PATH).convert("RGB")
        liso = mold.crop((pos["x"], pos["y"], pos["x"] + pos["w"], pos["y"] + pos["h"]))
        if env.endswith("TRACO"):
            g = np.asarray(im.convert("L")).astype(float)[:-13, :-9]  # sem o fio da moldura antiga
            g = np.clip((g - np.percentile(g, 60)) / (np.percentile(g, 99) - np.percentile(g, 60)), 0, 1)
            g = np.round(np.asarray(Image.fromarray((g * 255).astype(np.uint8))) / 255 * 3) / 3
            a = np.asarray(liso).astype(float).copy()
            h, w = g.shape
            oy, ox = (pos["h"] - h) // 2 + 2, (pos["w"] - w) // 2
            g = g[..., None]
            a[oy:oy + h, ox:ox + w] = a[oy:oy + h, ox:ox + w] * (1 - g) + np.array([52, 26, 84]) * g
            liso = Image.fromarray(a.round().astype(np.uint8))
        else:
            lado = 166
            m = im.crop((60, 60, im.width - 60, im.height - 90))
            m = m.resize((lado // 2,) * 2, Image.Resampling.BOX)
            m = m.quantize(14, dither=Image.Dither.NONE).convert("RGB")
            m = m.resize((lado, lado), Image.Resampling.NEAREST)
            liso = liso.copy()
            liso.paste(m, ((pos["w"] - lado) // 2 - 6, (pos["h"] - lado) // 2))
        versoes.append((nome, liso))
    ims = []
    for nome, im in versoes:
        cores, igual = nitidez(np.asarray(im.convert("RGB")))
        print(f"{nome}: {cores} cores, {igual:.0f}% iguais ao vizinho")
        ims.append(rotulo(colar(im), f"{nome}"))
    linhas = [pilha(ims[i:i + 3], True) for i in range(0, len(ims), 3)]
    pilha(linhas).save(str(out / "21-papel-ayanami-nitido-x-borrado.png"))


COMANDOS = {"medir": cmd_medir, "imagens": cmd_imagens, "gifs": cmd_gifs, "papel": cmd_papel}


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[1] not in COMANDOS:
        print(__doc__)
        return 2
    out = Path(argv[2]).expanduser()
    if out.resolve().is_relative_to(RAIZ):
        raise SystemExit("a prévia pode ter arte de terceiros: use uma pasta fora do repo")
    out.mkdir(parents=True, exist_ok=True)
    QGuiApplication.instance() or QGuiApplication([])
    COMANDOS[argv[1]](out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
