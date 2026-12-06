"""As camadas animadas de um tema de fundo (``wired.santuario_animados``): conferir, ver e medir.

    .venv/bin/python hud/tools/santuario_animados.py conferir TEMA
    .venv/bin/python hud/tools/santuario_animados.py previa TEMA --quarto QUARTO.png --saida PASTA
        [--segundos 24] [--fps 12] [--inicio 0] [--zoom x,y,w,h] [--largura 1280]
    .venv/bin/python hud/tools/santuario_animados.py medir TEMA --quarto QUARTO.png [--segundos 120]
    .venv/bin/python hud/tools/santuario_animados.py linha TEMA [--segundos 600]

``TEMA`` é a pasta do tema (``tema.toml``, ``ceu*.png``, ``animados/``), fora do repo. ``conferir`` grava a
conferência dos ``animados/*.png`` no ``conferencia.json`` dele (pixel art na grade da célula, tamanho, hash):
sem ela o HUD não pinta nenhum. ``QUARTO`` é o quarto (QHD, com alfa nas aberturas) que vai por cima.

``previa`` pinta com o mesmo ``Animados.pintar`` do HUD (o céu e os planos do tema atrás, o quarto na
frente) e grava ``tela.gif`` (a tela inteira reduzida a ``--largura``) e ``zoom.gif`` (o ``--zoom`` 1:1).
``medir`` simula ``--segundos`` como o HUD (só os retângulos sujos, no prazo pedido) e diz o tempo de CPU por
quadro, quantos quadros, a área repintada por segundo e a memória dos quadros prontos. ``linha`` diz,
segundo a segundo, quando passa cada voo (os da mesma ``agenda`` nunca juntos) e quando troca cada coluna
de capturas (as da mesma roda nunca no mesmo segundo).
"""

from __future__ import annotations

import argparse
import sys
import time
import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "hud"))

from PySide6.QtCore import QRect, QSize  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage, QPainter, QPixmap  # noqa: E402
from wired import santuario_animados as sa  # noqa: E402
from wired import santuario_pecas as pc  # noqa: E402

QHD = QSize(2560, 1440)


def ler_tema(pasta: Path) -> tuple[sa.Animado, ...]:
    bruto = tomllib.loads((pasta / "tema.toml").read_text(encoding="utf-8"))
    return pc.ler_fundo(bruto.get("fundo"), pasta.name).animados


def conferir(pasta: Path) -> int:
    feitas = sa.gravar_conferencia(pasta, ler_tema(pasta))
    ruins = 0
    for chave, v in feitas.items():
        print(f"{chave:24} {v['resultado']:6} {'; '.join(v['motivos'])}")
        ruins += v["resultado"] != "ok"
    return 1 if ruins else 0


def montar(pasta: Path, quarto: Path) -> sa.Animados:
    """O ``Animados`` do tema, ligado a um céu (o ``ceu.png`` com os planos) e ao ``quarto``, em QHD."""
    anims = ler_tema(pasta)
    a = sa.Animados.do_tema(anims, pasta, pc.ler_conferencia(pasta))
    ceu = QImage(str(pasta / "ceu.png")).convertToFormat(sa.ARGB)
    p = QPainter(ceu)
    for n in ("ceu-longe", "ceu-perto"):
        if (pasta / f"{n}.png").is_file():
            p.drawImage(0, 0, QImage(str(pasta / f"{n}.png")))
    p.end()
    arq_perto = pasta / "ceu-perto.png"
    perto = QPixmap.fromImage(QImage(str(arq_perto))) if arq_perto.is_file() else None
    ceu_pm, quarto_pm = QPixmap.fromImage(ceu), QPixmap.fromImage(QImage(str(quarto)))
    a.fundo_px = lambda tam: ceu_pm
    a.quarto_px = lambda tam: (quarto_pm, 0)
    a.perto_px = lambda tam: perto
    return a


def quadro_inteiro(a: sa.Animados, base: QImage) -> QImage:
    img = base.copy()
    p = QPainter(img)
    a.pintar(p, QRect(0, 0, QHD.width(), QHD.height()), QHD)
    p.end()
    return img


def _paleta(im):
    from PIL import Image

    return im.quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)


def previa(pasta: Path, quarto: Path, saida: Path, segundos: float, fps: float, inicio: float,
           zoom: tuple[int, int, int, int], largura: int) -> None:
    from PIL import Image

    a = montar(pasta, quarto)
    base = QImage(QHD, sa.ARGB)
    p = QPainter(base)
    p.drawPixmap(0, 0, a.fundo_px(QHD))
    p.drawPixmap(0, 0, a.quarto_px(QHD)[0])
    p.end()
    saida.mkdir(parents=True, exist_ok=True)
    telas, zooms = [], []
    a.tick(0.0)
    a.relogio = inicio
    n = int(segundos * fps)
    for i in range(n):
        a.tick(i / fps)
        img = quadro_inteiro(a, base)
        b = img.convertToFormat(QImage.Format.Format_RGB888)
        im = Image.frombuffer("RGB", (b.width(), b.height()), bytes(b.constBits()), "raw", "RGB",
                              b.bytesPerLine())
        # cada quadro já vai para a paleta (1 byte por px): a prévia longa não enche a memória
        telas.append(_paleta(im.resize((largura, round(largura * 1440 / 2560)), Image.Resampling.LANCZOS)))
        zooms.append(_paleta(im.crop((zoom[0], zoom[1], zoom[0] + zoom[2], zoom[1] + zoom[3]))))
        if i == n // 2:
            im.save(saida / "quadro-meio.png")
        del im, b, img
    dur = round(1000 / fps)
    for nome, fs in (("tela.gif", telas), ("zoom.gif", zooms)):
        fs[0].save(saida / nome, save_all=True, append_images=fs[1:], duration=dur, loop=0, optimize=True)
    print("ok", saida)


def medir(pasta: Path, quarto: Path, segundos: float) -> None:
    a = montar(pasta, quarto)
    alvo = QImage(QHD, sa.ARGB)
    alvo.fill(0)
    mono, quadros, area, gasto, pior, repinturas = 0.0, 0, 0, 0.0, 0.0, 0
    a.tick(0.0)
    while mono < segundos:
        t0 = time.perf_counter()
        rects, prazo = a.tick(mono)
        if rects:
            p = QPainter(alvo)
            for r in rects:
                a.pintar(p, r, QHD)
                area += r.width() * r.height()
                repinturas += 1
            p.end()
            quadros += 1
        dt = time.perf_counter() - t0
        gasto, pior = gasto + dt, max(pior, dt)
        mono = max(mono + 1 / 120, min(prazo, mono + 0.5))
    print(f"{segundos:.0f} s simulados: {quadros} quadros com repintura ({quadros / segundos:.1f}/s), "
          f"{repinturas} retângulos")
    print(f"CPU: {gasto * 1000:.0f} ms no total = {100 * gasto / segundos:.2f}% de um núcleo; "
          f"média {1000 * gasto / max(1, quadros):.2f} ms por quadro, pior {1000 * pior:.1f} ms")
    fracao = 100 * area / segundos / (2560 * 1440 * 60)
    print(f"área repintada: {area / segundos / 1e6:.2f} Mpx/s ({fracao:.2f}% "
          f"de repintar a tela QHD inteira a 60 quadros/s)")
    print(f"memória dos quadros prontos: {a.bytes / 2**20:.1f} MB em {len(a.camadas)} camadas")
    for cam in a.camadas:  # as colunas de capturas: quanto custa decodificar uma (na thread delas, na troca)
        if isinstance(cam, sa.Coluna) and cam.arquivos_capturas:
            cfg, tempos = cam.cfg, []
            for arq in cam.arquivos_capturas[:6]:
                t0 = time.perf_counter()
                sa.recorte_retrato(arq, cfg.w // cfg.celula, cam._alturas()[0], cfg.celula)
                tempos.append(time.perf_counter() - t0)
            print(f"coluna {cfg.nome}: {len(cam.arquivos_capturas)} capturas na roda, decodificar uma: média "
                  f"{1000 * sum(tempos) / len(tempos):.0f} ms, pior {1000 * max(tempos):.0f} ms (uma a cada "
                  f"{cfg.troca:.0f} s, fora da thread do HUD)")
    a.fechar()


def linha(pasta: Path, segundos: float) -> None:
    a = sa.Animados.do_tema(ler_tema(pasta), pasta, pc.ler_conferencia(pasta))
    voos = [c for c in a.camadas if isinstance(c, sa.Voo)]
    for v in voos:
        partes = []
        for t in range(int(segundos) + 1):
            p = v.passagem(float(t))
            if p is not None and (not partes or partes[-1][0] != p[0]):
                partes.append((p[0], t))
        cabeca = f"agenda {v.cfg.agenda!r}" if v.cfg.agenda else "sozinho"
        print(f"{v.cfg.nome:10} ({cabeca}, {v.duracao:.1f} s por passagem): começa em "
              + ", ".join(f"{t} s" for _, t in partes))
    for c in a.camadas:
        if isinstance(c, sa.Coluna) and c.roda is not None and c.roda.colunas[0] is c:
            trocas = c.roda.trocas(segundos)
            print(f"roda de {len(c.roda.colunas)} colunas, {c.n} capturas: "
                  + ", ".join(f"{t:.0f} s {c.roda.colunas[j].cfg.nome}" for t, j in trocas))
    a.fechar()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("acao", choices=("conferir", "previa", "medir", "linha"))
    ap.add_argument("tema", type=Path)
    ap.add_argument("--quarto", type=Path)
    ap.add_argument("--saida", type=Path)
    ap.add_argument("--segundos", type=float, default=24.0)
    ap.add_argument("--fps", type=float, default=12.0)
    ap.add_argument("--inicio", type=float, default=0.0)
    ap.add_argument("--zoom", default="880,240,1100,700")
    ap.add_argument("--largura", type=int, default=1280)
    args = ap.parse_args(argv)
    _app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841 - QPixmap precisa dela
    if args.acao == "conferir":
        return conferir(args.tema)
    if args.acao == "linha":
        linha(args.tema, args.segundos)
        return 0
    if args.quarto is None:
        ap.error("--quarto é obrigatório")
    if args.acao == "medir":
        medir(args.tema, args.quarto, args.segundos)
        return 0
    if args.saida is None:
        ap.error("--saida é obrigatório")
    zoom = tuple(int(v) for v in args.zoom.split(","))
    previa(args.tema, args.quarto, args.saida, args.segundos, args.fps, args.inicio, zoom, args.largura)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
