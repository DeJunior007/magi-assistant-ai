"""A troca de tema e a luz por hora do santuário, fora da tela: prévias e o custo de cada quadro.

    QT_QPA_PLATFORM=offscreen .venv/bin/python hud/tools/santuario_troca_check.py PASTA [PREFIXO] [--tema T
    --temas DIR]

Sem ``--tema`` usa o tema SINTÉTICO (``santuario_tema_sintetico``), numa pasta temporária. Grava em PASTA, com
PREFIXO (número da 1ª prévia, padrão 2):

- ``NN-padrao-antes-depois.png``: a tela padrão, e ela de novo depois de ir ao tema e voltar (têm de ser
  iguais);
- ``NN-troca-magia.gif``: a troca das três camadas (a tela a 3/8);
- ``NN-luz-por-hora.png``: o mesmo tema em 8 horas.

Mede em QHD, com a arte carregando na outra thread como no HUD: o pior e a média de ``scene_tick`` +
``paint`` da região
que o ``gamerhud`` repinta, e quanto a linha do desenho ficou presa durante a carga.
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("MAGI_PIKACHU_DIR", "/nonexistent/magi-pikachu")  # prévia sem arte de terceiros
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ / "hud"), str(RAIZ / "hud" / "tools")]

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
from PySide6.QtCore import QRect, QSize  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage, QPainter  # noqa: E402

QHD = QSize(2560, 1440)
HORAS = ("03:00", "06:00", "06:40", "13:00", "17:40", "18:35", "19:00", "22:00")


def _pil(img: QImage) -> Image.Image:
    img = img.convertToFormat(QImage.Format.Format_RGB888)
    a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())
    return Image.fromarray(a[:, : img.width() * 3].reshape(img.height(), img.width(), 3).copy())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pasta", type=Path)
    ap.add_argument("prefixo", type=int, nargs="?", default=2)
    ap.add_argument("--tema")
    ap.add_argument("--temas", type=Path)
    a = ap.parse_args()
    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841
    import santuario_tela_check as tc
    import santuario_tema_sintetico as sint
    from wired import santuario
    from wired import santuario_pecas as pc

    a.pasta.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        raizes = [a.temas] if a.temas else pc.pastas_temas()
        tema = a.tema
        if tema is None:
            tema, raizes = sint.instalar(Path(tmp)), [Path(tmp)]
        tela, ator = tc.montar()
        tc.por(tela, ator, "casa")
        tela._camera_tick = lambda *_: False
        sn, _ = tc.snap()
        agora = datetime(2026, 12, 2, 21, 0)
        img = QImage(QHD, QImage.Format.Format_RGB32)

        def pintar(mono: float, region: QRect | None = None, quando: datetime = agora) -> None:
            p = QPainter(img)
            tela.paint(p, QHD, sn, quando, mono=mono, region=region)
            p.end()

        def trocar(
            cfg: pc.ConfigPecas, mono: float, quadros: list | None
        ) -> tuple[list[float], list[float], float]:
            """(ms por quadro da animação, ms dos ticks durante a carga, s de carga)."""
            anim, carga = [], []
            t0 = time.perf_counter()
            tela.trocar_tema(cfg, QHD, raizes)
            carregou = 0.0
            while tela.troca is not None:
                troca = tela.troca
                i = time.perf_counter()
                rects, _ = tela.scene_tick(mono, QHD)
                if rects:
                    r = QRect()
                    for x in rects:
                        r = r.united(x)
                    pintar(mono, r)  # o ``gamerhud`` repinta a caixa que junta os retângulos
                ms = (time.perf_counter() - i) * 1000
                if troca.passo < 0:
                    carga.append(ms)
                    time.sleep(0.004)
                else:
                    carregou = carregou or time.perf_counter() - t0
                    anim.append(ms)
                    mono += 0.05
                    if quadros is not None:
                        quadros.append(_pil(img).resize((960, 540), Image.Resampling.BOX))
            return anim, carga, carregou

        tela.palco.tick = lambda mono: (False, mono + 1)  # ela parada: só a troca aparece e só ela é medida
        pintar(0.0)
        antes = _pil(img)
        quadros = [antes.resize((960, 540), Image.Resampling.BOX)]
        anim, carga, seg = trocar(pc.ConfigPecas(tema), 10.0, quadros)
        volta = trocar(pc.ConfigPecas(), 20.0, None)
        pintar(30.0)
        depois = _pil(img)
        for nome, (an, ca, sg) in (("ida", (anim, carga, seg)), ("volta", volta)):
            an_ = sorted(an)
            print(
                f"{nome}: {len(an)} quadros, pior {an_[-1]:.1f} ms, "
                f"p95 {an_[int(len(an) * 0.95)]:.1f}, média "
                f"{sum(an) / len(an):.1f}; 1º quadro {an[0]:.1f}; carga {sg:.2f} s em outra "
                f"thread, com a linha do "
                f"desenho presa no máximo {max(ca, default=0):.1f} ms"
            )
        igual = bool((np.asarray(antes) == np.asarray(depois)).all())
        print("padrão depois de ir e voltar:", "igual" if igual else "DIFERENTE")
        n = a.prefixo
        par = Image.new("RGB", (2560, 720))
        par.paste(antes.resize((1280, 720), Image.Resampling.BOX))
        par.paste(depois.resize((1280, 720), Image.Resampling.BOX), (1280, 0))
        par.save(a.pasta / f"{n:02d}-padrao-antes-depois.png")
        quadros = quadros[:1] * 6 + quadros[1:] + quadros[-1:] * 14
        quadros = [q.quantize(128) for q in quadros]
        quadros[0].save(
            a.pasta / f"{n + 1:02d}-troca-magia.gif",
            save_all=True,
            append_images=quadros[1:],
            duration=50,
            loop=0,
        )
        # a luz por hora
        tela.definir_montagem(pc.resolver(pc.ConfigPecas(tema), raizes))
        folha = Image.new("RGB", (4 * 900, 2 * 600))
        for i, hora in enumerate(HORAS):
            tela._static = None
            hh, mm = map(int, hora.split(":"))
            pintar(40.0, None, datetime(2026, 12, 2, hh, mm))
            q = _pil(img).crop((700, 130, 2100, 1063)).resize((900, 600), Image.Resampling.BOX)
            ImageDraw.Draw(q).text(
                (12, 8), hora, fill=(255, 255, 255), font_size=34, stroke_width=3, stroke_fill=(0, 0, 0)
            )
            folha.paste(q, (i % 4 * 900, i // 4 * 600))
        folha.save(a.pasta / f"{n + 2:02d}-luz-por-hora.png")
        # o degrau de hora (sem magia), na linha do desenho
        tela.set_time(datetime(2026, 12, 2, 18, 20))
        tela._static = None
        pintar(50.0, None, datetime(2026, 12, 2, 18, 20))
        tela.set_time(datetime(2026, 12, 2, 18, 22))
        tela.scene_tick(51.0, QHD)
        if tela.troca is not None:
            tela.troca.pronta.wait(30)
            i = time.perf_counter()
            tela.scene_tick(52.0, QHD)
            pintar(52.0, None, datetime(2026, 12, 2, 18, 22))
            print(
                f"degrau da hora: {(time.perf_counter() - i) * 1000:.1f} ms na linha do "
                f"desenho (com a tela inteira)"
            )
        santuario.definir_montagem(pc.PADRAO)
    return 0 if igual else 1


if __name__ == "__main__":
    raise SystemExit(main())
