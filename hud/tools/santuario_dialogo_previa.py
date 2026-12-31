"""Prévia da caixa da conversa (``santuario_dialogo``) dentro do HUD inteiro, fora da tela.

    QT_QPA_PLATFORM=offscreen python3 -B hud/tools/santuario_dialogo_previa.py PASTA [TEMA]

Lê a arte instalada (``~/.local/share/magi``, só leitura) e grava em PASTA, em 2560×1440:

- ``hud_<ponto>.png``: ela na casa, na varanda e no parapeito, com a caixa (um jeito em cada);
- ``hud_menu.png``: o menu do duplo clique; ``hud_falando.png``: a fala no meio, só com a saída;
- ``estado_<nome>.png``: cada estado das teclas e do X, 3×; ``jeitos.png``: as quatro bordas;
- ``filme.png``: abrir, trocar de tela e fechar, quadro a quadro.

Sai com 1 se a caixa cobre ela ou sai do quarto.
"""

from __future__ import annotations

import os
import sys
import time
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ / "hud"), str(RAIZ / "hud" / "tools")]

TAM = (2560, 1440)
PONTOS = (("casa", "rainha"), ("varanda", "experimento"), ("parapeito", "trilha"))


def telas():
    from wired import santuario_dialogo as sd

    longa = sd.Menu(("Trabalhei, comi mal e dormi pior", "Conta você primeiro, a minha é curta",
                     "Estava aqui o tempo todo, você que não viu", "Agora não, volto depois"),
                    texto="Você sumiu o dia inteiro e reapareceu agora, com essa cara. Explica… "
                          "ou inventa uma versão boa, eu não conto.")
    curta = sd.Menu(("Então me ensina", "Tchau por hoje"),
                    texto="Não é mágica. É só atenção, coisa rara aqui.")
    return longa, curta


def corpo_de(ator, k: float) -> tuple[float, float, float, float]:
    """A silhueta dela no quadro de agora (sem a folga do quadro), em px do dispositivo."""
    from PySide6.QtGui import QBitmap, QImage, QRegion

    img: QImage = ator.quadros.imagem(ator.player.indice)
    b = QRegion(QBitmap.fromImage(img.createAlphaMask())).boundingRect()
    d = ator.rect_dispositivo(k)
    kx, ky = d.width() / img.width(), d.height() / img.height()
    return d.x() + b.x() * kx, d.y() + b.y() * ky, b.width() * kx, b.height() * ky


def ate(caixa, mono: float, fim: float) -> float:
    while mono < fim:
        mono += 1 / 30
        caixa.avancar(mono)
    return mono


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ["MAGI_HUD_LUZ_MARCA"] = str(out / ".marca")
    os.environ["MAGI_SANTUARIO_ESCOLHA"] = str(out / ".temas.json")

    from PySide6.QtCore import QPoint, QRect, QSize, Qt
    from PySide6.QtGui import QGuiApplication, QImage, QPainter

    app = QGuiApplication.instance() or QGuiApplication([])
    import santuario_tela_check as check
    from wired import santuario
    from wired import santuario_dialogo as sd
    from wired import santuario_pecas as pc

    if len(sys.argv) > 2:
        santuario.definir_montagem(pc.resolver(pc.ConfigPecas(tema=sys.argv[2])))
    tam, k = QSize(*TAM), TAM[0] / 1920
    tela, ator = check.montar()
    sn, agora = check.snap()
    fim = time.monotonic() + 5  # a arte entra aos poucos
    while time.monotonic() < fim:
        tela.scene_tick(time.monotonic(), tam)
        app.processEvents()
        time.sleep(.03)
    erros = []

    def quarto(ponto: str) -> QImage:
        check.por(tela, ator, ponto)
        img = QImage(tam, QImage.Format.Format_RGB32)
        p = QPainter(img)
        tela.paint(p, tam, sn, agora, mono=time.monotonic())
        p.end()
        return img

    def com(img: QImage, caixa) -> QImage:
        img = img.copy()
        p = QPainter(img)
        caixa.pintar(p)
        p.end()
        return img

    def abrir(tela_da_vez, mono: float = 0.0):
        c = sd.CaixaDialogo()
        c.situar(TAM[0], tuple(v * k for v in ator.cabeca_rect()), corpo_de(ator, k))
        c.mostrar(tela_da_vez, mono)
        return c

    def conferir(nome: str, c) -> None:
        r, (x, y, w, h) = c.toda(), c.corpo_dela
        a = sd.AREA
        if c.corpo().intersects(QRect(round(x), round(y), round(w), round(h))):
            erros.append(f"{nome}: a caixa cobre ela")
        if not QRect(*a).adjusted(-10, -10, 10, 10).contains(c.corpo()):
            erros.append(f"{nome}: fora do quarto {c.corpo()}")
        print(f"{nome}: lado {c.lado}, corpo {c.corpo().getRect()}, toda {r.getRect()}, ela {c.corpo_dela}")

    longa, curta = telas()
    for ponto, jeito in PONTOS:
        fundo = quarto(ponto)
        c = abrir(replace(longa, jeito=jeito))
        mono = ate(c, 0.0, 9.0)
        c.sobre(c.corpo().topLeft() + c._planta.teclas[1].center())
        c.avancar(mono + .03)
        conferir(ponto, c)
        com(fundo, c).save(str(out / f"hud_{ponto}.png"))

    fundo = quarto("casa")
    c = abrir(replace(longa, jeito="rainha"))
    ate(c, 0.0, 1.4)
    com(fundo, c).save(str(out / "hud_falando.png"))
    m = abrir(sd.menu())
    ate(m, 0.0, 1.0)
    conferir("menu", m)
    com(fundo, m).save(str(out / "hud_menu.png"))

    # cada estado das teclas, 3×
    def ampliar(img: QImage, r: QRect, nome: str) -> None:
        q = img.copy(r)
        q.scaled(q.width() * 3, q.height() * 3, Qt.AspectRatioMode.IgnoreAspectRatio,
                 Qt.TransformationMode.FastTransformation).save(str(out / f"estado_{nome}.png"))

    c = abrir(replace(longa, jeito="rainha"))
    mono = ate(c, 0.0, 1.4)
    o = c.corpo().topLeft()

    def tecla(i: int) -> QRect:
        return c._planta.teclas[i].translated(o)

    ampliar(com(fundo, c), tecla(1).adjusted(-10, -10, 10, 10), "vazia")
    mono = ate(c, mono, 9.0)
    for nome, i in (("opcao", 1), ("saida", 3)):
        longe, em = c.corpo().topLeft() + QPoint(30, 30), tecla(i).center()
        for estado in ("normal", "sobre", "apertada"):
            c.sobre(longe if estado == "normal" else em)
            if estado == "apertada":
                c.apertar(em, mono)
            c.avancar(mono := mono + .03)
            ampliar(com(fundo, c), tecla(i).adjusted(-10, -10, 10, 10), f"{nome}_{estado}")
        c.soltar(longe, mono)
    for estado in ("normal", "sobre", "apertada"):
        c.sobre(None if estado == "normal" else c._x().center())
        if estado == "apertada":
            c.apertar(c._x().center(), mono)
        c.avancar(mono := mono + .03)
        ampliar(com(fundo, c), c._x().adjusted(-60, -15, 25, 40), f"x_{estado}")
    c.soltar(QPoint(0, 0), mono)

    # as quatro bordas
    folha = QImage(1320, 860, QImage.Format.Format_RGB32)
    folha.fill(0x3a2a6a)
    p = QPainter(folha)
    for i, jeito in enumerate((None, *sd.JEITOS)):
        c = abrir(replace(longa if i % 2 else curta, jeito=jeito))
        ate(c, 0.0, 9.0)
        p.save()
        p.translate(QPoint(40 + i % 2 * 650, 40 + i // 2 * 420) - c.corpo().topLeft())
        c.pintar(p)
        p.restore()
    p.end()
    folha.save(str(out / "jeitos.png"))

    # abrir, trocar e fechar
    c = abrir(replace(longa, jeito="rainha"))
    r = c.toda().adjusted(-20, -20, 20, 20)
    quadros, mono = [], 0.0

    def rodar(n: int) -> None:
        nonlocal mono
        for _ in range(n):
            mono += 1 / 30
            c.avancar(mono)
            quadros.append(com(fundo, c).copy(r))

    rodar(8)
    mono = ate(c, mono, 9.0)
    c.marcar(1)
    c.mostrar(replace(curta, jeito="rainha"), mono)
    rodar(8)
    mono = ate(c, mono, 14.0)
    c.fechar(mono)
    rodar(6)
    filme = QImage(8 * r.width() // 2, 3 * r.height() // 2, QImage.Format.Format_RGB32)
    filme.fill(0)
    p = QPainter(filme)
    for i, q in enumerate(quadros):
        lin, col = (0, i) if i < 8 else (1, i - 8) if i < 16 else (2, i - 16)
        p.drawImage(QRect(col * r.width() // 2, lin * r.height() // 2, r.width() // 2, r.height() // 2), q)
    p.end()
    filme.save(str(out / "filme.png"))
    for e in erros:
        print("ERRO", e)
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
