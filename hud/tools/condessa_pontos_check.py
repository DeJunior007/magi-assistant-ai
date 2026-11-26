"""Confere os pontos novos da Condessa (fogueira, computador, parapeito, pétala, comer, expressões) e a gata.

Uso (fora da tela, sem mexer no HUD que está rodando):

    .venv/bin/python hud/tools/condessa_pontos_check.py PASTA_DE_SAIDA [SEGUNDOS] [--sem-gif]

Grava, em 2560×1440 (o monitor 2), com o cenário vivo inteiro (``cenario_*``) e a Condessa com o diretor
de verdade (rotinas ligadas, semente fixa):

- ``tela_{manha,tarde,noite}.png``: o painel inteiro (de noite, dormindo na fogueira, a fogueira acesa);
  ``ponto_<nome>.png``: o recorte de cada ponto ampliado 2× (vizinho mais próximo);
- ``rotina_<nome>.gif``: o laço do HUD simulado (``scene_tick`` → ``paint(region=...)``) recortado em
  volta da rotina, com o tempo real de cada quadro (as esperas das rotinas encurtadas 10×; sem o cenário
  vivo, só ela, a gata e a fogueira; parapeito, pétala, onigiri e chá rodam mesmo com
  ``PONTES_DISSOLVE`` desligado, para o Pedro decidir);
- ``trocas_<nome>.png``: tiras ampliadas 3× dos quadros em volta de cada troca de tag (para conferir
  que não há pulo).

E mede (SEGUNDOS simulados, padrão 120): repinturas/s, px por repintura, mediana e p95 do ``paint``
por repintura, ``tick`` e o total em ms por segundo (≈ % de um núcleo × 10), em quatro cenas: de dia
parada em casa (com a gata), de noite dormindo na fogueira, andando e no computador. Para comparar,
a mesma medida só com a folha oficial (sem os temas, sem fogueira/gata).
"""

from __future__ import annotations

import os
import random
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtCore import QRect, QSize, Qt  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter  # noqa: E402

TAM = QSize(2560, 1440)
HORAS = {"manha": (8, 30), "tarde": (15, 30), "noite": (23, 0)}


def _quando(h: int, m: int) -> datetime:
    return datetime(2026, 11, 11, h, m)


def dev_arte(u: float, v: float) -> tuple[int, int]:
    """Pixel das camadas guardadas → pixel da tela em 2560×1440."""
    from wired import condessa_pontos as cp

    x, y = cp.arte_base(u, v)
    s = TAM.width() / 1920
    return round(x * s), round(y * s)


def caixa(u0: float, v0: float, u1: float, v1: float) -> QRect:
    x0, y0 = dev_arte(u0, v0)
    x1, y1 = dev_arte(u1, v1)
    return QRect(x0, y0, x1 - x0, y1 - y0)


#: recortes (px das camadas) de cada rotina
RECORTES = {
    "noite": (520, 330, 1330, 720), "pc": (560, 60, 1500, 720), "parapeito": (300, 380, 900, 720),
    "petala": (430, 380, 960, 720), "onigiri": (480, 380, 900, 720), "cha": (520, 380, 1330, 720),
    "expr2": (520, 400, 900, 720), "gata": (300, 380, 1330, 720),
}


class Cena:
    """MainScreen + o ator de verdade com um diretor de rotinas na hora ``hm`` (mutável)."""

    def __init__(self, hm: tuple[int, int], semente: int = 7, ficar_k: float = 1.0, temas=None,
                 cenario: bool = True):
        from wired import condessa_ator as ca
        from wired.diretor import Diretor
        from wired.main_screen import MainScreen

        self.hm = list(hm)
        self.sc = MainScreen()
        if not cenario:
            self.sc.palco.elementos = []
        kw = {} if temas is None else {"temas": temas}
        self.ator = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, **kw)
        self.d = Diretor(rng=random.Random(semente), rotinas=self.ator.rotinas_disponiveis(),
                         hora=lambda: self.hm[0] * 60 + self.hm[1], ficar_k=ficar_k)
        self.ator.diretor = self.d
        self.sc.palco.ator = self.ator
        for e in self.ator.elementos():
            if hasattr(e, "rng"):
                e.rng = random.Random(semente)
        self.img = QImage(TAM, QImage.Format.Format_RGB32)
        self.agora = 0.0
        self.pintar()

    @property
    def quando(self) -> datetime:
        return _quando(*self.hm)

    def pintar(self, regioes=None) -> float:
        from nova_ui_pixel_check import snapshot_do_mockup

        snap = Cena.snap = getattr(Cena, "snap", None) or snapshot_do_mockup()
        t0 = time.perf_counter()
        p = QPainter(self.img)
        for r in (regioes if regioes is not None else [None]):
            self.sc.paint(p, TAM, snap, self.quando, mono=self.agora, region=r)
        p.end()
        return (time.perf_counter() - t0) * 1000

    def rodar(self, ate: float, gravar: QRect | None = None, quadros: list | None = None,
              medir: dict | None = None,
              parar=None) -> None:
        """O laço do HUD até ``ate`` (s simulados): ``scene_tick`` e repintura só dos retângulos."""
        ultimo = self.agora
        while self.agora < ate:
            t0 = time.perf_counter()
            rects, prazo = self.sc.scene_tick(self.agora, TAM)
            tk = (time.perf_counter() - t0) * 1000
            if rects:
                pm = self.pintar(rects)
                if medir is not None:
                    medir.setdefault("paint", []).append(pm)
                    medir["area"] = medir.get("area", 0) + sum(r.width() * r.height() for r in rects)
                if gravar is not None and quadros is not None and any(gravar.intersects(r) for r in rects):
                    if quadros:
                        quadros[-1][1] = self.agora - ultimo
                    quadros.append([self.img.copy(gravar), 0.1])
                    ultimo = self.agora
            if medir is not None:
                medir.setdefault("tick", []).append(tk)
            if parar is not None and parar():
                break
            self.agora = max(self.agora + 0.001, min(prazo, ate))


def zoom(img: QImage, f: int) -> QImage:
    return img.scaled(img.width() * f, img.height() * f, Qt.AspectRatioMode.IgnoreAspectRatio,
                      Qt.TransformationMode.FastTransformation)


def _pil(img: QImage):
    from PIL import Image

    img = img.convertToFormat(QImage.Format.Format_RGB888)
    return Image.frombuffer("RGB", (img.width(), img.height()), bytes(img.constBits()), "raw", "RGB",
                            img.bytesPerLine(), 1).copy()


def gif(quadros: list, caminho: Path, f: int = 1, max_quadros: int = 700) -> None:
    if not quadros:
        return
    from PIL import Image

    q = quadros[:max_quadros]
    ims = [_pil(zoom(i, f) if f > 1 else i) for i, _ in q]
    durs = [max(20, round(d * 1000)) for _, d in q]
    # uma paleta só para o GIF inteiro (tirada de uma amostra dos quadros), sem pontilhar: os quadros
    # seguintes viram só a diferença (paleta por quadro faz cada quadro mudar inteiro)
    amostra = ims[:: max(1, len(ims) // 12)]
    w, h = amostra[0].size
    mosaico = Image.new("RGB", (w, h * len(amostra)))
    for i, im in enumerate(amostra):
        mosaico.paste(im, (0, h * i))
    pal = mosaico.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    ps = [im.quantize(palette=pal, dither=Image.Dither.NONE) for im in ims]
    ps[0].save(caminho, save_all=True, append_images=ps[1:], duration=durs, loop=0, optimize=False)


def lado(imgs: list[QImage], gap: int = 4) -> QImage:
    w = sum(i.width() for i in imgs) + gap * (len(imgs) - 1)
    out = QImage(w, max(i.height() for i in imgs), QImage.Format.Format_RGB32)
    out.fill(QColor("#000000"))
    p = QPainter(out)
    x = 0
    for i in imgs:
        p.drawImage(x, 0, i)
        x += i.width() + gap
    p.end()
    return out


def rotina(nome: str, out: Path, sem_gif: bool) -> list[str]:
    """Roda a rotina ``nome`` do começo ao fim e grava o GIF; devolve o log das tags tocadas."""
    hm = {"noite": (23, 0), "cha": (16, 0), "petala": (10, 0)}.get(nome, (15, 0))
    # sem o cenário vivo: o GIF fica só com ela, a gata e o fogo; a gata precisa do tempo de verdade
    c = Cena(hm, ficar_k=1.0 if nome == "gata" else 0.1, cenario=False)
    d, a = c.d, c.ator
    rec = caixa(*RECORTES[nome])
    quadros: list = []
    tags: list[str] = []
    p = a.player
    ant = [p.tag]

    def ver():
        if p.tag != ant[0]:
            tags.append(p.tag)
            ant[0] = p.tag
        return False

    if nome == "gata":
        # ela vai para o computador e fica: a gata sai da casa e aparece perto dela no deck
        c.rodar(1.0)
        d.iniciar_rotina("pc")
        d.rotina_s = (1e9, 1e9)
        g = next(e for e in a.elementos() if type(e).__name__ == "Gata")
        c.rodar(400.0, gravar=caixa(560, 60, 1500, 720), quadros=quadros,
                parar=lambda: g.estado == "gato:sentado" and g.piso == "deck" and not g.player.ocupado())
        tags[:] = [f"gata em ({g.x:.0f}, {g.piso})"]
    elif nome == "expr2":
        c.rodar(1.0)
        for t in [n for n in a.folha.tags if n.startswith("expr2:")]:
            a.aplicar([("tocar", t, False)])
            c.rodar(c.agora + 4.0, gravar=rec, quadros=quadros, parar=ver)
    else:
        c.rodar(1.0)
        d.rotina_s = (1e9, 1e9)
        d._prox_noite = 1e9
        d.iniciar_rotina(nome)
        fim = c.agora + 400

        def acabou():
            ver()
            if nome == "noite" and d._rotina and d._rotina[0][0] == "ficar" and len(d._rotina[0]) > 3 \
                    and d._passo_ini is not None and c.agora - d._passo_ini > 12:
                c.hm[:] = [6, 10]  # amanhece: ela acorda
            return d.rotina is None and not a.ocupado

        c.rodar(fim, gravar=rec, quadros=quadros, parar=acabou)
    if not sem_gif:
        gif(quadros, out / f"rotina_{nome}.gif")
    # tiras ampliadas das trocas: 3 quadros antes e 3 depois de cada troca de tag (área dela)
    return tags


def trocas_png(nome: str, out: Path) -> int:
    """Tira ampliada 3×: para cada troca de tag numa rotina, os quadros em volta (recorte nela)."""
    hm = {"noite": (23, 0), "cha": (16, 0), "petala": (10, 0)}.get(nome, (15, 0))
    c = Cena(hm, ficar_k=0.05, cenario=False)
    d, a = c.d, c.ator
    p = a.player
    c.rodar(1.0)
    d.rotina_s = (1e9, 1e9)
    d._prox_noite = 1e9
    d.iniciar_rotina(nome)
    hist: list[tuple[str, QImage]] = []  # (tag, recorte nela) a cada quadro novo
    tiras: list[QImage] = []
    ant = [p.tag, p.indice]
    pend = []

    def ver():
        if p.indice != ant[1]:
            r = a.rect_dispositivo(TAM.width() / 1920)
            r = r.united(QRect(r.center().x() - 140, r.bottom() - 280, 280, 284))
            c.pintar([r])
            hist.append((p.tag, c.img.copy(r)))
            if p.tag != ant[0]:
                pend.append(len(hist) - 1)
            ant[:] = [p.tag, p.indice]
        if nome == "noite" and d._rotina and d._rotina[0][0] == "ficar" and len(d._rotina[0]) > 3 \
                and d._passo_ini is not None and c.agora - d._passo_ini > 8:
            c.hm[:] = [6, 10]
        return d.rotina is None and not a.ocupado

    c.rodar(c.agora + 400, parar=ver)
    for i in pend:
        ims = [im for _, im in hist[max(0, i - 3):i + 3]]
        if ims:
            w = max(x.width() for x in ims)
            ims = [x if x.width() == w else x.scaled(w, x.height()) for x in ims]
            tiras.append(zoom(lado(ims), 2))
    if tiras:
        h = sum(t.height() + 6 for t in tiras[:24])
        w = max(t.width() for t in tiras[:24])
        img = QImage(w, h, QImage.Format.Format_RGB32)
        img.fill(QColor("#000000"))
        q = QPainter(img)
        y = 0
        for t in tiras[:24]:
            q.drawImage(0, y, t)
            y += t.height() + 6
        q.end()
        img.save(str(out / f"trocas_{nome}.png"))
    return len(pend)


def medir(nome: str, seg: float, temas=None, cenario=True) -> dict:
    hm = {"dia": (15, 0), "noite": (23, 0), "andando": (15, 0), "pc": (15, 0)}[nome]
    c = Cena(hm, temas=temas, cenario=cenario)
    d, a = c.d, c.ator
    c.rodar(1.0)
    d.rotina_s = (1e9, 1e9)
    if nome == "noite" and "fogueira" in d.rotinas:
        d._prox_noite = 0.0
        c.rodar(400.0, parar=lambda: d._rotina is not None and d._rotina[0][0] == "ficar"
                and len(d._rotina[0]) > 3)
    elif nome == "pc" and "pc" in d.rotinas:
        d.iniciar_rotina("pc")
        c.rodar(c.agora + 120, parar=lambda: a.player.loop_final == "costas2:digitando")
    elif nome == "dia":
        d._prox_noite = 1e9
    m: dict = {}
    t0 = c.agora
    if nome == "andando" and "andar" in d.rotinas:
        # ida e volta casa ↔ parapeito sem parar
        fim = t0 + seg
        while c.agora < fim:
            alvo = "parapeito" if a.lugar == "casa" else "casa"
            a.aplicar([("ir", alvo)])
            c.rodar(min(fim, c.agora + 30), medir=m, parar=lambda: not a.andando)
            c.rodar(min(fim, c.agora + 1.5), medir=m)
    else:
        c.rodar(t0 + seg, medir=m)
    dur = c.agora - t0
    pm, tk = m.get("paint", []), m.get("tick", [])
    n = len(pm)
    return {"repinturas_s": n / dur, "px_repintura": m.get("area", 0) / max(1, n),
            "paint_med_ms": statistics.median(pm) if pm else 0.0,
            "paint_p95_ms": sorted(pm)[int(n * 0.95)] if pm else 0.0,
            "tick_med_ms": statistics.median(tk) if tk else 0.0,
            "ms_por_s": (sum(pm) + sum(tk)) / dur}


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith("--")]
    if len(args) not in (1, 2):
        print(__doc__)
        return 2
    sem_gif = "--sem-gif" in argv
    out = Path(args[0])
    out.mkdir(parents=True, exist_ok=True)
    seg = float(args[1]) if len(args) == 2 else 120.0
    _app = QGuiApplication.instance() or QGuiApplication([])

    # telas por hora: de dia em casa; de noite dormindo na fogueira
    for nome, hm in HORAS.items():
        c = Cena(hm)
        c.rodar(2.0)
        if nome == "noite":
            c.d._prox_noite = 0.0
            c.d.ficar_k = 0.05
            c.rodar(400.0, parar=lambda c=c: c.d._rotina is not None and c.d._rotina[0][0] == "ficar"
                    and len(c.d._rotina[0]) > 3 and c.ator.player.loop_final.startswith("fogueira:dormindo"))
            c.rodar(c.agora + 3.0)
        c.pintar()
        c.img.save(str(out / f"tela_{nome}.png"))
        if nome == "noite":
            zoom(c.img.copy(caixa(560, 380, 1260, 720)), 2).save(str(out / "ponto_fogueira.png"))
        if nome == "tarde":
            zoom(c.img.copy(caixa(300, 380, 960, 720)), 2).save(str(out / "ponto_casa_parapeito.png"))
    print("telas ok")
    for nome in ("noite", "pc", "parapeito", "petala", "onigiri", "cha", "expr2", "gata"):
        tags = rotina(nome, out, sem_gif)
        print(f"rotina {nome}: {' → '.join(t for i, t in enumerate(tags) if i == 0 or tags[i - 1] != t)}")
    for nome in ("noite", "pc", "parapeito", "petala", "onigiri", "cha"):
        print(f"trocas {nome}: {trocas_png(nome, out)}")
    for nome in ("dia", "noite", "andando", "pc"):
        m = medir(nome, seg)
        print(f"custo {nome} ({seg:.0f} s, 2560×1440): " + ", ".join(f"{k}={v:.3f}" for k, v in m.items())
              + f"  ≈ {m['ms_por_s'] / 10:.3f} % de um núcleo")
    m = medir("dia", seg, temas=())
    print("referência (só a folha oficial, dia): " + ", ".join(f"{k}={v:.3f}" for k, v in m.items())
          + f"  ≈ {m['ms_por_s'] / 10:.3f} % de um núcleo")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
