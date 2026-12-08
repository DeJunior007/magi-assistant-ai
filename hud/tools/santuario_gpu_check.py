"""Confere e mede a luz do santuário na GPU (SDD ``specs/santuario-luz``) com a ``TelaSantuario`` de verdade,
sem janela.

    /usr/bin/python3 -B hud/tools/santuario_gpu_check.py imagens PASTA [--horas dia,tarde,noite,chuva]
    /usr/bin/python3 -B hud/tools/santuario_gpu_check.py gif PASTA [--horas noite] [--zoom 2]
    /usr/bin/python3 -B hud/tools/santuario_gpu_check.py medir SEGUNDOS [--fps 10,15] [--leitura pbo,direta]
        [--astros parado|mudando] [--profundidade] [--cobertura 40]

Precisa da plataforma real do Qt (o ``offscreen`` não tem OpenGL), mas nunca abre janela. Com
``LIBGL_ALWAYS_SOFTWARE=1`` as imagens saem sem usar a placa (``medir`` aí não vale nada).

Travas: não roda com jogo aberto, cada medida dura no máximo ``MAX_S`` s com pausa entre elas, e para no
primeiro erro do amdgpu no journal. A marca do disjuntor vai para uma pasta temporária, nunca para a do HUD.
"""

from __future__ import annotations

import argparse
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

for _nome in ("PIKACHU", "ACESSORIOS", "SANTUARIO"):  # sem arte de terceiros
    os.environ[f"MAGI_{_nome}_DIR"] = "/nonexistent/magi"
os.environ["MAGI_SANTUARIO_TEMA"] = "base"
os.environ["MAGI_SANTUARIO_ESCOLHA"] = "/nonexistent/santuario-temas.json"
os.environ["MAGI_HUD_LUZ_MARCA"] = str(Path(tempfile.gettempdir()) / f"magi-luz-check-{os.getpid()}.marca")
os.environ["MAGI_CONFIG"] = "/nonexistent/config.toml"
os.environ["MAGI_HUD_LUZ"] = "gpu"
RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "hud"))
sys.path.insert(0, str(RAIZ / "hud" / "tools"))

from PySide6.QtCore import QRect, QSize  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage, QPainter  # noqa: E402

TAM = QSize(2560, 1440)
MAX_S = 8.0
DE_SOFTWARE = os.environ.get("LIBGL_ALWAYS_SOFTWARE") == "1"
ERROS = ("reset", "devicelost", "device lost", "timeout", "timed out", "hang")


def jogo_aberto() -> bool:
    r = subprocess.run(
        ["pgrep", "-f", "[s]teamapps/common|[p]roton"], capture_output=True, text=True, check=False
    )
    return bool(r.stdout.strip())


def erro_da_placa(desde: str) -> str:
    r = subprocess.run(
        ["journalctl", "--since", desde, "--no-pager", "-o", "cat", "-k"],
        capture_output=True,
        text=True,
        check=False,
    )
    ruins = [
        x
        for x in r.stdout.splitlines()
        if ("amdgpu" in x or "drm" in x) and any(e in x.lower() for e in ERROS)
    ]
    return "\n".join(ruins[:5])


def trava(desde: str) -> None:
    if DE_SOFTWARE:
        return
    if jogo_aberto():
        sys.exit("jogo aberto: não uso a placa")
    if e := erro_da_placa(desde):
        sys.exit(f"erro da placa no journal, parei:\n{e}")


def hora(nome: str):
    """A ``santuario_luz.Hora`` no meio de cada hora (a chuva é a noite com chuva forte)."""
    from datetime import datetime

    from wired import santuario_luz

    h = {"manha": 7, "dia": 12, "tarde": 18.25, "noite": 22, "chuva": 22, "chuva-dia": 12}[nome]
    return santuario_luz.hora_em(datetime(2026, 12, 3, int(h), round(h % 1 * 60)))


class Tela:
    """A tela de verdade com a luz ligada; ``andar(mono)`` é um ``scene_tick`` e a pintura que ele pediu."""

    def __init__(
        self,
        estilo: str = "suave",
        pbo: bool = True,
        fundo: str = "",
        temas: Path | None = None,
        profundidade: bool = False,
    ) -> None:
        import santuario_tela_check as check
        from wired import santuario_pecas as pc

        self.check = check
        self.tela, self.ator = check.montar()
        if fundo:
            m = pc.resolver(pc.ConfigPecas(fundo=fundo), [temas] if temas else None)
            if m.ceu is None:
                sys.exit(f"o fundo {fundo!r} não montou")
            self.tela.definir_montagem(m)
        self.tela.ligar_luz()
        self.luz = self.tela.luz
        self.luz.sincrona = True
        self.luz.clima = None  # aqui a chuva é pedida à mão
        self.luz.pbo = pbo
        self.luz.escada.fixa = True  # aqui ninguém baixa os efeitos (por software a conta do tempo não vale)
        self.luz.cfg = type(self.luz.cfg)("gpu", estilo, profundidade=profundidade)
        self.tela.camera_k = 0.0  # a câmera parada (o padrão): as prévias não dependem do config.toml
        self.sn, self.agora = check.snap()
        self.img = QImage(TAM, QImage.Format.Format_RGB32)
        self.ms: list[tuple[float, float]] = []  # (tick, pintura)

    def por(self, nome: str, forca: float | None = None) -> None:
        h = hora(nome)
        self.luz.hora = lambda: h
        from wired import santuario_gpu_horas as horas

        forca = 1.0 if nome.startswith("chuva") and forca is None else forca
        self.luz.tempo = horas.SEM_CHUVA if forca is None else horas.cheio(forca)

    def pintar(self, r: QRect | None = None, mono: float = 0.0) -> None:
        p = QPainter(self.img)
        self.tela.paint(p, TAM, self.sn, self.agora, mono=mono, region=r)
        p.end()

    def andar(self, mono: float) -> float:
        t0 = time.perf_counter()
        antes = self.luz.quadros
        rects, prazo = self.tela.scene_tick(mono, TAM)
        t1 = time.perf_counter()
        for r in rects:
            self.pintar(r, mono)
        if self.luz.quadros != antes:  # os outros ``tick`` só andam o palco
            self.ms.append(((t1 - t0) * 1000, (time.perf_counter() - t1) * 1000))
        return prazo

    def ate(self, mono: float, fim: float) -> float:
        while mono < fim:
            mono = max(mono + 0.002, min(self.andar(mono), fim, mono + 0.1))
        return mono


def imagens(a) -> int:
    a.pasta.mkdir(parents=True, exist_ok=True)
    t = Tela(a.estilo, fundo=a.fundo, temas=a.temas, profundidade=a.profundidade)
    t.tela.palco.ator.diretor = None
    t.check.por(t.tela, t.ator, "escada-pe" if a.ponto == "escada" else a.ponto)
    mono = 100.0
    if a.ponto == "escada":  # no meio do lance: sobe para a varanda e para ali
        t.ator.ir("varanda")
        fim = mono + 30.0
        while not t.ator.na_escada and mono < fim:
            mono = t.ate(mono, mono + 0.1)
        mono = t.ate(mono, mono + a.subida)
        t.ator.tick = lambda m: (False, math.inf)
    for nome in a.horas.split(","):
        t.por(nome)
        t.pintar(None, mono)
        mono = t.ate(mono, mono + 3.0)  # a mistura e a transição entre horas
        if t.luz.morta:
            sys.exit(f"a luz caiu: {t.luz.morta}")
        t.pintar(None, mono)
        t.img.save(str(a.pasta / f"{a.estilo}-{nome}.png"))
        print(nome, "k", t.luz.k, "quadros", t.luz.quadros, flush=True)
    t.tela.fechar_luz()
    return 0


def gif(a) -> int:
    """``sombra.gif`` e os quadros: ela pula, anda até o computador, senta e se levanta."""
    from PIL import Image
    from wired import rotinas_vida as rv

    quadros = a.pasta / "quadros"
    quadros.mkdir(parents=True, exist_ok=True)
    t = Tela(a.estilo)
    ator, x, y, w, h = t.ator, *a.recorte
    t.tela.palco.ator.diretor = None
    t.por(a.horas.split(",")[0])
    t.check.por(t.tela, ator, "casa")
    mono, imgs = 100.0, []
    t.pintar(None, mono)
    mono = t.ate(mono, mono + 1.2)

    def gravar(seg: float, ate=None, mostra: bool = True) -> None:
        nonlocal mono
        fim = mono + seg
        while mono < fim and not (ate and ate()):
            mono = t.ate(mono, mono + 1 / 15)
            if not mostra:
                continue
            pm = t.img.copy(x, y, w, h).convertToFormat(QImage.Format.Format_RGB888)
            im = Image.frombytes("RGB", (w, h), bytes(pm.constBits()), "raw", "RGB", pm.bytesPerLine())
            im.save(quadros / f"{len(imgs):03}-{ator.player.tag.replace(':', '_')}.png")
            imgs.append(im.resize((w * a.zoom, h * a.zoom), Image.Resampling.NEAREST))

    gravar(0.4)
    ator.aplicar([("tocar", "pulinho")])
    gravar(1.5)
    ator.ir("teclado")
    gravar(8, lambda: ator.lugar == "teclado" and not ator.ocupado)
    ator.assento.pedir(True)
    ator.aplicar([("loop", rv.EM_PE)])
    # o assento surgindo fica fora: o GIF é da sombra
    gravar(8, lambda: ator.assento.pronto and ator.player.tag == rv.EM_PE, mostra=False)
    gravar(0.3)
    ator.aplicar([("tocar", rv.PS + "sentar"), ("loop", rv.SENTADA)])
    gravar(a.sentada)
    ator.aplicar([("tocar", rv.PS + "levantar")])
    gravar(1.2)
    if t.luz.morta:
        sys.exit(f"a luz caiu: {t.luz.morta}")
    t.tela.fechar_luz()
    ps = [im.quantize(255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for im in imgs]
    ps[0].save(
        a.pasta / "sombra.gif", save_all=True, append_images=ps[1:], duration=70, loop=0, optimize=False
    )
    print(len(imgs), "quadros", (a.pasta / "sombra.gif").stat().st_size // 1024, "KB")
    return 0


#: (sol e lua) ``medir --astros mudando``: o relógio corre 1 h por segundo, e o sol dá um degrau de grade a
#: cada quadro (o pior caso: os passes parados refeitos todo quadro)
CORRE = 3600.0


def _astros(t, modo: str, hora_nome: str):
    """Liga o sol e a lua na ``t`` (``modo``: ``nao``, ``parado`` ou ``mudando``). Volta o que acerta o
    relógio a cada quadro (``mono``)."""
    if modo == "nao":
        return lambda _m: None
    from datetime import datetime, timedelta

    from wired import santuario_astros as astros

    h0 = {"manha": 7, "dia": 12, "tarde": 17, "noite": 22, "chuva": 12, "chuva-dia": 12}.get(hora_nome, 12)
    base = datetime(2026, 12, 20, h0) if modo == "parado" else datetime(2026, 12, 20, 6)
    agora = {"dt": base, "t0": None}
    t.luz.astros_op = astros.Opcoes()
    t.luz.relogio = lambda: agora["dt"]

    def acertar(m: float) -> None:
        if modo == "mudando":
            agora["t0"] = m if agora["t0"] is None else agora["t0"]
            agora["dt"] = base + timedelta(seconds=((m - agora["t0"]) * CORRE) % (12 * 3600))

    return acertar


def medir(a) -> int:
    import math

    from wired import santuario_gpu_vigia as vg

    if DE_SOFTWARE:
        sys.exit("medir só na placa")
    seg, desde = min(a.segundos, MAX_S), time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"carga da máquina: {os.getloadavg()[0]:.1f}; cena: {a.cena}; hora: {a.horas}")
    for leitura in a.leitura.split(","):
        for fps in (float(v) for v in a.fps.split(",")):
            trava(desde)
            t = Tela(a.estilo, leitura == "pbo", a.fundo, a.temas, profundidade=a.profundidade)
            t.por(a.horas.split(",")[0])
            t.luz.cobertura = a.cobertura / 100  # as nuvens do céu de verdade, já assentadas
            t.luz.nuvens._v = t.luz.nuvens._s = t.luz.cobertura
            relogio = _astros(t, a.astros, a.horas.split(",")[0])
            t.check.por(t.tela, t.ator, "casa")
            if a.cena == "parada":
                t.tela.palco.ator.diretor = None
            degraus = vg.DEGRAUS
            vg.DEGRAUS = (vg.Degrau(fps), *degraus[1:])
            t.pintar(None, time.monotonic())
            fim = time.monotonic() + 1.2
            while time.monotonic() < fim:  # abrir o contexto e a mistura ficam fora da conta
                time.sleep(max(0.0, min(0.1, t.andar(time.monotonic()) - time.monotonic())))
            t.ms.clear()
            relogio(time.monotonic())
            g0, c0, t0, q0, proximo_s = (
                vg.processo()[0],
                time.process_time(),
                time.monotonic(),
                t.luz.quadros,
                0,
            )
            vram, ida = 0.0, 0
            while (m := time.monotonic()) - t0 < seg:
                if a.cena != "parada":  # a câmera sempre andando: o pior caso (a cena é refeita todo quadro)
                    t.tela.camera.mouse(math.sin((m - t0) * 0.9), math.sin((m - t0) * 0.7), m)
                    if int((m - t0) / 3) != ida:  # e ela indo e voltando
                        ida = int((m - t0) / 3)
                        t.ator.ir("teclado" if ida % 2 else "casa")
                relogio(m)
                prazo = t.andar(m)
                if int(m - t0) >= proximo_s:  # o relógio e os dados, como o HUD: 1 vez por segundo
                    proximo_s += 1
                    vram = max(vram, vg.processo()[1])
                    for r in t.tela.dirty_regions(t.sn, t.agora, TAM):
                        t.pintar(r, m)
                time.sleep(max(0.0, min(0.1, prazo - time.monotonic())))
            dt = time.monotonic() - t0
            cpu, g1, n = (time.process_time() - c0) / dt * 100, vg.processo()[0], t.luz.quadros - q0
            vg.DEGRAUS = degraus
            tick, pint = sorted(x for x, _ in t.ms), sorted(y for _, y in t.ms)
            tot = sorted(x + y for x, y in t.ms)

            def p(v, f):
                return v[min(len(v) - 1, int(len(v) * f))] if v else 0.0

            gpu = (g1 - g0) / dt / 1e7
            cabe = gpu <= vg.TETO_GPU and vram <= vg.TETO_VRAM_MB
            por_quadro = (g1 - g0) / max(1, n) / 1e6
            print(
                f"{a.estilo} {leitura:6} {fps:2.0f} q/s pedidos, {n / dt:4.1f} feitos | "
                f"GPU {gpu:.2f}% ({por_quadro:.2f} ms/q) | VRAM {vram:.0f} MB | "
                f"CPU {cpu:.1f}% de um núcleo | "
                f"luz p50/p95/máx {p(tick, 0.5):.1f}/{p(tick, 0.95):.1f}/{p(tick, 1):.1f} ms | "
                f"pintura {p(pint, 0.5):.1f}/{p(pint, 0.95):.1f} ms | "
                f"juntos {p(tot, 0.5):.1f}/{p(tot, 0.95):.1f} ms | "
                f"{'DENTRO' if cabe else 'FORA'} {t.luz.morta} | astros {a.astros}"
                f" | nuvens {a.cobertura:.0f}%"
                f"{' ' + str(getattr(t.luz.motor, 'refeitos', '')) if a.astros != 'nao' else ''}",
                flush=True,
            )
            t.tela.fechar_luz()
            time.sleep(4)
    trava(desde)
    print("journal sem erro da placa; com jogo aberto NÃO foi medido")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="o_que", required=True)
    i, g, m = sub.add_parser("imagens"), sub.add_parser("gif"), sub.add_parser("medir")
    i.add_argument("pasta", type=Path)
    i.add_argument("--ponto", default="casa", help="um ponto dela, ou escada: no meio do lance")
    i.add_argument("--subida", type=float, default=1.5, help="com --ponto escada: segundos já subidos")
    i.add_argument("--profundidade", action="store_true", help="liga a luz_profundidade (§10)")
    g.add_argument("pasta", type=Path)
    g.add_argument("--zoom", type=int, default=2)
    g.add_argument("--sentada", type=float, default=2.0)
    g.add_argument(
        "--recorte", type=lambda v: tuple(int(n) for n in v.split(",")), default=(1370, 780, 400, 230)
    )
    m.add_argument("segundos", type=float)
    m.add_argument("--fps", default="10,15")
    m.add_argument("--leitura", default="direta,pbo")
    m.add_argument("--cena", default="andando", choices=("andando", "parada"))
    m.add_argument("--astros", default="nao", choices=("nao", "parado", "mudando"), help="o sol e a lua")
    m.add_argument("--profundidade", action="store_true", help="liga a luz_profundidade (§10)")
    m.add_argument("--cobertura", type=float, default=0.0, help="as nuvens do céu (%%, 0 = céu limpo)")
    for x, horas in ((i, "dia,tarde,noite,chuva"), (g, "noite"), (m, "chuva")):
        x.add_argument("--horas", default=horas)
        x.add_argument("--fundo", default="", help="um tema de fundo (menos no gif)")
        x.add_argument("--temas", type=Path, help="a pasta dos temas, se não for a do HUD")
        x.add_argument("--estilo", default="suave", choices=("suave", "pixel"))
    a = ap.parse_args()
    if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        sys.exit("precisa da plataforma real do Qt (só cria uma superfície fora da tela)")
    trava(time.strftime("%Y-%m-%d %H:%M:%S"))
    _app = QGuiApplication.instance() or QGuiApplication([])
    return {"imagens": imagens, "gif": gif, "medir": medir}[a.o_que](a)


if __name__ == "__main__":
    sys.exit(main())
