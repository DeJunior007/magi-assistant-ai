"""Prévias das nuvens do céu de verdade (``santuario_nuvens``): a tela de verdade, na GPU e na CPU, sem
janela.

    LIBGL_ALWAYS_SOFTWARE=1 /usr/bin/python3 -B hud/tools/santuario_nuvens_check.py grade SAIDA.png \
        [--tema night-city --temas PASTA] [--coberturas 0,40,70,100]
    LIBGL_ALWAYS_SOFTWARE=1 /usr/bin/python3 -B hud/tools/santuario_nuvens_check.py gif SAIDA.gif

``grade``: o recorte da luz em meia escala, uma coluna por cobertura (%), e as linhas GPU de dia, GPU de
noite, CPU de dia e CPU de noite. ``gif``: o quarto de dia com a cobertura mudando (0 → 40 → 100 → 0%), a
GPU e a CPU lado a lado, acelerado (cada quadro anda ``--passo`` s do relógio).

O clima é de mentira (a ``Leitura`` vem de uma função, sem rede): com 70% ou mais o clima fecha o céu e põe a
garoa rala, como no HUD. Na grade a chuva e a cobertura já chegam assentadas; no gif andam pelas rampas.
Precisa da plataforma real do Qt (o ``offscreen`` não tem OpenGL); as travas são as do
``santuario_gpu_check`` (sem jogo aberto na placa, a marca do disjuntor numa pasta temporária).
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import santuario_gpu_check as gc  # noqa: E402  (as variáveis de ambiente das prévias vêm junto)

HORAS = {"dia": datetime(2026, 12, 20, 12, 30), "noite": datetime(2026, 12, 20, 22, 30)}
ESCALA = 0.5


def _leitura(pct: float):
    from wired import santuario_clima as cl

    codigo = 0 if pct < 20 else (2 if pct < 60 else 3)  # céu limpo, parcialmente nublado, encoberto
    return cl.Leitura(codigo, 0.0, float(pct))


class Clima:
    """Um ``santuario_clima.Clima`` sem rede: ``ler(pct)`` faz uma leitura com essa cobertura."""

    def __init__(self) -> None:
        from wired import santuario_clima as cl

        self.pct = 0.0
        self.c = cl.Clima(cl.Lugar(0.0, 0.0), fonte=lambda _l: _leitura(self.pct))

    def ler(self, pct: float, vezes: int = 1) -> None:
        self.pct = pct
        for _ in range(vezes):  # a chuva só para com duas leituras secas seguidas
            self.c.consultar()


def _assentar(rampas, clima) -> None:
    """A chuva e a cobertura já no lugar (a grade mostra o estado parado)."""
    from wired import santuario_gpu_horas as horas

    chuva = clima.c.agora()
    t = horas.cheio(chuva.forca, chuva.trovoada) if chuva.fechado else horas.SEM_CHUVA
    chuva_r, nuvens_r = rampas
    chuva_r._v, chuva_r._s, chuva_r._mono = list(t), list(t), None
    nuvens_r._v = nuvens_r._s = clima.c.cobertura()
    nuvens_r._mono = None


class Gpu:
    def __init__(self, montagem, clima: Clima) -> None:
        from wired import santuario_astros as astros

        self.t = gc.Tela("suave", profundidade=montagem is None)  # o quarto com a profundidade (§10)
        if montagem is not None:
            self.t.tela.definir_montagem(montagem)
        self.t.luz.astros_op = astros.Opcoes()
        self.t.luz.clima = self.t.tela.clima = clima.c
        self.t.tela.palco.ator.diretor = None
        self.t.check.por(self.t.tela, self.t.ator, "casa")
        self.agora = HORAS["dia"]
        self.t.luz.relogio = lambda: self.agora
        self.mono = 100.0

    def hora(self, nome: str) -> None:
        from wired import santuario_luz

        self.agora = HORAS[nome]
        h = santuario_luz.hora_em(self.agora)
        self.t.luz.hora = lambda: h

    def quadro(self, segundos: float = 0.4):
        self.mono = self.t.ate(self.mono, self.mono + segundos)
        if self.t.luz.morta:
            sys.exit(f"a luz caiu: {self.t.luz.morta}")
        self.t.pintar(None, self.mono)
        return self.t.img.copy(*self._rec())

    @staticmethod
    def _rec():
        from wired import santuario_gpu as gpu

        return gpu.REC

    def rampas(self):
        return self.t.tela.chuva.rampa, self.t.tela.nuvens.rampa


class Cpu:
    def __init__(self, montagem, clima: Clima) -> None:
        self.tela, self.ator = self._montar()
        if montagem is not None:
            self.tela.definir_montagem(montagem)
        self.tela.clima = clima.c
        self.tela.nuvens.sincrona = True
        self.tela.camera_k = 0.0
        self.tela.palco.ator.diretor = None
        import santuario_tela_check as check

        check.por(self.tela, self.ator, "casa")
        self.sn, _ = check.snap()
        self.sn.gaming = False  # sem jogo aberto: as nuvens andam
        self.agora = HORAS["dia"]
        self.img = gc.QImage(gc.TAM, gc.QImage.Format.Format_RGB32)
        self.mono = 100.0

    @staticmethod
    def _montar():
        import santuario_tela_check as check

        return check.montar()

    def hora(self, nome: str) -> None:
        from wired import santuario, santuario_luz

        self.agora = HORAS[nome]
        # a hora já posta (sem a troca animada de hora dos temas com luz: a prévia é do estado parado)
        santuario.definir_hora(santuario_luz.hora_em(self.agora))
        self.tela._static = None

    def _pintar(self) -> None:
        p = gc.QPainter(self.img)
        self.tela.paint(p, gc.TAM, self.sn, self.agora, mono=self.mono)
        p.end()

    def quadro(self, segundos: float = 0.4):
        from wired import santuario_gpu as gpu

        self._pintar()
        fim = self.mono + segundos
        while self.mono < fim or (self.tela.troca is not None and self.mono < fim + 30):  # a troca da hora
            self.tela.scene_tick(self.mono, gc.TAM)
            self.mono += 0.1
        self._pintar()
        return self.img.copy(*gpu.REC)

    def rampas(self):
        return self.tela.chuva.rampa, self.tela.nuvens.rampa


def _pil(img):
    from PIL import Image

    q = img.convertToFormat(gc.QImage.Format.Format_RGB888)
    tam = (q.width(), q.height())
    return Image.frombytes("RGB", tam, bytes(q.constBits()), "raw", "RGB", q.bytesPerLine())


def _montagem(a):
    if not a.tema:
        return None
    from wired import santuario_pecas as pc

    # a conferência do hash fica de fora como na troca pelos jogos (``santuario_jogo``)
    m = pc.resolver(pc.ConfigPecas(tema=a.tema), [a.temas] if a.temas else None, conferir_hash=False)
    if not m.inteiro:
        sys.exit(f"o cenário {a.tema!r} não montou inteiro")
    return m


def grade(a) -> int:
    from PIL import Image, ImageDraw, ImageFont

    covs = [float(v) for v in a.coberturas.split(",")]
    clima = Clima()
    linhas = []
    for modo in ("gpu", "cpu"):
        m = _montagem(a)
        r = (Gpu if modo == "gpu" else Cpu)(m, clima)
        for hora in ("dia", "noite"):
            r.hora(hora)
            fila = []
            for pct in covs:
                clima.ler(pct, 2)
                _assentar(r.rampas(), clima)
                fila.append(_pil(r.quadro(2.5 if not fila or modo == "cpu" else 0.4)))
                print(modo, hora, pct, flush=True)
            linhas.append((f"{modo.upper()} {hora}", fila))
        if modo == "gpu":
            r.t.tela.fechar_luz()
    w, h = (round(v * ESCALA) for v in linhas[0][1][0].size)
    topo, lado = 44, 150
    out = Image.new("RGB", (lado + w * len(covs), topo + h * len(linhas)), (16, 12, 28))
    d = ImageDraw.Draw(out)
    fonte = ImageFont.load_default(size=28)
    for i, pct in enumerate(covs):
        d.text((lado + i * w + 10, 8), f"{pct:.0f}% de nuvens", fill=(240, 230, 250), font=fonte)
    for j, (nome, fila) in enumerate(linhas):
        d.text((10, topo + j * h + h // 2 - 14), nome, fill=(240, 230, 250), font=fonte)
        for i, im in enumerate(fila):
            out.paste(im.resize((w, h), Image.Resampling.LANCZOS), (lado + i * w, topo + j * h))
    a.saida.parent.mkdir(parents=True, exist_ok=True)
    out.save(a.saida)
    print(a.saida, out.size)
    return 0


def gif(a) -> int:
    from PIL import Image, ImageDraw, ImageFont

    clima = Clima()
    clima.ler(0.0, 2)
    g, c = Gpu(None, clima), Cpu(None, clima)
    for r in (g, c):
        r.hora("dia")
        _assentar(r.rampas(), clima)
    g.quadro(2.5)
    c.quadro(0.2)
    # (quadro em que a leitura muda, a cobertura nova %)
    roteiro = {2: 40.0, 22: 100.0, 46: 0.0}
    fonte = ImageFont.load_default(size=18)
    quadros = []
    for n in range(a.quadros):
        if n in roteiro:
            clima.ler(roteiro[n], 2)
        ig, ic = _pil(g.quadro(a.passo)), _pil(c.quadro(a.passo))
        w, h = (round(v * a.escala) for v in ig.size)
        im = Image.new("RGB", (w * 2, h + 28), (16, 12, 28))
        im.paste(ig.resize((w, h), Image.Resampling.LANCZOS), (0, 28))
        im.paste(ic.resize((w, h), Image.Resampling.LANCZOS), (w, 28))
        cob = g.t.tela.nuvens.rampa.agora * 100
        texto = f"clima {clima.pct:.0f}%  ·  na tela {cob:.0f}%  ·  {n * a.passo:.0f} s"
        d = ImageDraw.Draw(im)
        d.text((8, 5), "GPU  " + texto, fill=(240, 230, 250), font=fonte)
        d.text((w + 8, 5), "CPU", fill=(240, 230, 250), font=fonte)
        quadros.append(im.quantize(127, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE))
        print(n, round(cob), flush=True)
    g.t.tela.fechar_luz()
    a.saida.parent.mkdir(parents=True, exist_ok=True)
    quadros[0].save(a.saida, save_all=True, append_images=quadros[1:], duration=120, loop=0, optimize=False)
    print(a.saida, len(quadros), "quadros", a.saida.stat().st_size // 1024, "KB")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="o_que", required=True)
    gr, gi = sub.add_parser("grade"), sub.add_parser("gif")
    gr.add_argument("saida", type=Path)
    gr.add_argument("--tema", default="", help="um cenário inteiro")
    gr.add_argument("--temas", type=Path, help="a pasta dos temas")
    gr.add_argument("--coberturas", default="0,40,70,100")
    gi.add_argument("saida", type=Path)
    gi.add_argument("--quadros", type=int, default=80)
    gi.add_argument("--passo", type=float, default=3.0, help="segundos do relógio por quadro")
    gi.add_argument("--escala", type=float, default=0.3)
    a = ap.parse_args()
    if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        sys.exit("precisa da plataforma real do Qt (só cria uma superfície fora da tela)")
    gc.trava(time.strftime("%Y-%m-%d %H:%M:%S"))
    _app = gc.QGuiApplication.instance() or gc.QGuiApplication([])  # noqa: F841
    from wired import santuario_gpu_horas as horas

    horas.TRANSICAO_S = 1e-3  # cada quadro já é a hora pedida
    return {"grade": grade, "gif": gif}[a.o_que](a)


if __name__ == "__main__":
    sys.exit(main())
