"""Os protótipos do final da magia (``wired.santuario_finais``): um GIF de cada e o custo em QHD.

    QT_QPA_PLATFORM=offscreen .venv/bin/python hud/tools/santuario_finais_check.py PASTA [a b c] [--quadros D]

Troca o padrão pelo tema SINTÉTICO, como em ``santuario_troca_check``, com a Condessa viva (sem diretor). O
final ``c`` mostra um tipo atrás do outro (o primeiro com a magia inteira). ``--quadros`` grava também cada
quadro do final em PNG, para olhar um a um.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from PySide6.QtCore import QRect
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from santuario_troca_check import QHD, _pil  # (também põe os caminhos e o ambiente)

NOMES = {
    "a": ["a"],
    "b": ["b"],
    "ab": ["ab"],
    "c": ["c:neon", "c:petalas", "c:folhas", "c:morcegos", "c:gatinhos"],
}
NUMERO = {"a": 5, "b": 6, "c": 7, "ab": 8}
ROTULO = {
    "c:neon": "futurista: neon",
    "c:petalas": "templo: pétalas",
    "c:folhas": "estufa: folhas",
    "c:morcegos": "gótico: morcegos",
    "c:gatinhos": "sem final próprio: gatinhos",
}
TAM = (960, 540)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pasta", type=Path)
    ap.add_argument("finais", nargs="*", default=list(NOMES))
    ap.add_argument("--quadros", type=Path)
    a = ap.parse_args()
    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841
    import santuario_tela_check as tc
    import santuario_tema_sintetico as sint
    from wired import santuario
    from wired import santuario_pecas as pc
    from wired import santuario_troca as st

    agora = datetime(2026, 12, 2, 21, 0)
    ultimo = st._N_VARREDURA + len(st.BRILHO) - 1
    img = QImage(QHD, QImage.Format.Format_RGB32)
    with tempfile.TemporaryDirectory() as tmp:
        tema = sint.instalar(Path(tmp))
        for letra in a.finais:
            quadros: list[Image.Image] = []
            for parte, nome in enumerate(NOMES[letra]):
                santuario.definir_montagem(pc.PADRAO)
                tela, ator = tc.montar()
                tc.por(tela, ator, "casa")
                tela._camera_tick = lambda *_: False
                tela.final_magia = nome
                sn, _ = tc.snap()

                def pintar(mono: float, region: QRect | None = None, tela=tela, sn=sn) -> None:
                    p = QPainter(img)
                    tela.paint(p, QHD, sn, agora, mono=mono, region=region)
                    p.end()

                def guardar(k: int | None, nome=nome, quadros=quadros) -> None:
                    q = _pil(img)
                    if a.quadros and k is not None:
                        a.quadros.mkdir(parents=True, exist_ok=True)
                        q.save(a.quadros / f"{nome.replace(':', '-')}-{k:02d}.png")
                    q = q.resize(TAM, Image.Resampling.BOX)
                    if nome in ROTULO:
                        ImageDraw.Draw(q).text(
                            (TAM[0] // 2, 12), ROTULO[nome], fill=(255, 255, 255), font_size=22, anchor="ma",
                            stroke_width=3, stroke_fill=(0, 0, 0),
                        )  # fmt: skip
                    quadros.append(q)

                mono = 0.0
                for _ in range(10):
                    tela.scene_tick(mono, QHD)
                    mono += 0.05
                pintar(mono)
                if parte == 0:
                    guardar(None)
                    quadros.extend(quadros[:1] * 7)
                tela.trocar_tema(pc.ConfigPecas(tema), QHD, [Path(tmp)])
                tela.troca.pronta.wait(60)
                var, fim = [], []
                depois = 22
                while depois:
                    t = tela.troca
                    i = time.perf_counter()
                    rects, _ = tela.scene_tick(mono, QHD)
                    r = QRect()
                    for x in rects:
                        r = r.united(x)
                    if rects:
                        pintar(mono, r)
                    ms = (time.perf_counter() - i) * 1000
                    mono += 0.05
                    if t is None:
                        depois -= 1
                        guardar(None)
                        continue
                    k = t.passo - ultimo
                    (fim if k >= 0 else var).append((ms, k))
                    if parte == 0 or k >= -6:
                        guardar(k if k >= -3 else None)
                # o quadro repintado por regiões é o mesmo da tela inteira?
                parcial = img.copy()
                pintar(mono)
                igual = parcial == img
                media = sum(m for m, _ in fim) / len(fim)
                print(
                    f"{nome}: varredura pior {max(var)[0]:.1f} ms | final {len(fim)} passos, "
                    f"pior {max(fim)[0]:.1f} ms (passo {max(fim)[1]}), média {media:.1f} | "
                    f"pose {ator.player.tag} | "
                    f"última repintura {'igual' if igual else 'DIFERENTE'} à tela inteira"
                )
            saida = a.pasta / f"{NUMERO[letra]:02d}-magia-final-{letra}.gif"
            # uma paleta de 256 cores feita de uma amostra de quadros: fiel, e sem a parede tremer de cor
            amostra = quadros[:: max(1, len(quadros) // 24)]
            mural = Image.new("RGB", (TAM[0], TAM[1] * len(amostra)))
            for n, q in enumerate(amostra):
                mural.paste(q, (0, n * TAM[1]))
            paleta = mural.quantize(256, method=Image.Quantize.MAXCOVERAGE, kmeans=2)
            cheios = quadros
            quadros = [q.quantize(palette=paleta, dither=Image.Dither.NONE) for q in cheios]
            erro = max(
                float(np.abs(np.asarray(q, int) - np.asarray(g.convert("RGB"), int)).mean())
                for q, g in zip(cheios, quadros, strict=True)
            )
            print(f"erro médio de cor do GIF: {erro:.1f} de 255 no pior quadro")
            quadros[0].save(
                saida, save_all=True, append_images=quadros[1:], duration=50, loop=0, optimize=False
            )
            print(saida, len(quadros), "quadros", round(saida.stat().st_size / 1e6, 1), "MB")
        santuario.definir_montagem(pc.PADRAO)
    return 0


if __name__ == "__main__":
    sys.exit(main())
