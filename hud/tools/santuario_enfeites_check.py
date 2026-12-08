"""Enfeites por gênero (2026-12-08): a arte sintética, as prévias de layout e o custo.

    QT_QPA_PLATFORM=offscreen .venv/bin/python hud/tools/santuario_enfeites_check.py --vagas PASTA
    QT_QPA_PLATFORM=offscreen .venv/bin/python hud/tools/santuario_enfeites_check.py --sintetico RAIZ
    QT_QPA_PLATFORM=offscreen .venv/bin/python hud/tools/santuario_enfeites_check.py --custo [GENERO]

- ``--vagas PASTA``: ``01-vagas-quarto.png`` (o quarto padrão com as vagas numeradas) e
  ``02-generos-por-vaga.png`` (um painel por gênero, com a tela de verdade montando os enfeites
  **sintéticos** de ``PLANO``: caixas com o nome, não é arte) e ``03-generos-com-extras.png`` (o mesmo, com
  os extras aprovados em amarelo). Só layout, para aprovar antes da arte.
- ``--sintetico RAIZ``: grava ``RAIZ/<gênero>/enfeites.toml`` e as folhas sintéticas de todos os gêneros
  (os testes e as prévias usam).
- ``--custo [GENERO]``: ticks com pintura/s, retângulos/s e ms por retângulo, parada, 20 s de relógio
  falso, com os enfeites do gênero (padrão ``rpg``, que tem o céu) já à vista, contra o quarto sem eles.

``PLANO`` é a proposta de vaga e tamanho (px QHD) de cada enfeite aprovado; os nomes são genéricos (a arte
de verdade, de jogos de terceiros, mora fora do repo).
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from datetime import timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("MAGI_PIKACHU_DIR", "/nonexistent/magi-pikachu")  # prévia sem arte de terceiros
RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "hud"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtCore import QRect, QSize, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QFontMetrics, QGuiApplication, QImage, QPainter, QPen  # noqa: E402

#: gênero → [(nome, vaga, w, h, extras)]; extras: ``vez`` (tags), ``brilho``, ``luz`` (cor), ``rota`` e
#: ``extra`` (um dos extras aprovados na tarde de 2026-12-08, que somam aos itens do gênero)
PLANO: dict[str, list[tuple[str, str, int, int, dict]]] = {
    "luta": [
        ("saco-de-pancada", "parede", 70, 170, {"vez": ["soco"]}),
        ("cinturao", "pano", 140, 64, {}),
        ("placa-ko", "teto", 120, 64, {"brilho": True, "luz": "#ff4060", "vez": ["pisca"]}),
        ("luvas", "varal", 64, 92, {"vez": ["balanca"]}),
    ],
    "fps": [
        ("alvo", "parede", 72, 150, {"vez": ["tiro"]}),
        ("mapa-tatico", "pano", 140, 110, {"brilho": True}),
        ("dog-tags", "varal", 40, 80, {"vez": ["reflexo"]}),
    ],
    "party": [
        ("baloes", "pano", 120, 190, {}),
        ("globo-de-luz", "teto", 64, 120, {"brilho": True, "luz": "#ff9cf0"}),
        ("bolo", "corrimao-esq", 64, 58, {"brilho": True, "luz": "#ffc070"}),
    ],
    "jrpg": [
        ("pocoes", "corrimao-dir", 96, 56, {"brilho": True}),
        ("cristal-de-save", "parede", 64, 120, {"brilho": True, "luz": "#80e0ff", "vez": ["gira"]}),
        ("bau", "chao-meio", 96, 72, {"vez": ["abre"]}),
        ("slime", "chao-esq", 60, 46, {"vez": ["pula"]}),
        ("pelucia-ave", "corrimao-esq", 70, 66, {"vez": ["asas"], "extra": True}),
        ("pelucia-alada", "varal", 60, 92, {"vez": ["acorda"], "extra": True}),
        ("marcador-de-missao", "teto", 44, 80,
         {"brilho": True, "luz": "#ffd84a", "vez": ["pula"], "extra": True}),
    ],
    "cartas": [
        ("mesa-de-cartas", "chao-meio", 140, 90, {"vez": ["vira"]}),
        ("dado", "corrimao-esq", 120, 48, {"vez": ["rola"]}),
        ("mapa-de-caminhos", "pano", 140, 120, {"brilho": True}),
        ("vela-e-caveira", "corrimao-dir", 70, 60, {"brilho": True, "luz": "#ffb050"}),
        ("carta-coringa", "parede", 72, 110, {"brilho": True, "vez": ["brilha"], "extra": True}),
        ("arminho", "chao-esq", 72, 64, {"vez": ["fala"], "extra": True}),
    ],
    "fazenda": [
        ("horta", "chao-meio", 150, 80, {"vez": ["cresce"]}),
        ("regador-e-caixa", "corrimao-dir", 100, 56, {}),
        ("espantalho", "parede", 72, 150, {"vez": ["vento"]}),
        ("galinha", "chao-esq", 48, 46, {"vez": ["cacareja"]}),
    ],
    "sobrevivencia": [
        ("barraca-e-mochila", "chao-meio", 150, 98, {}),
        ("machado-no-toco", "chao-esq", 80, 70, {}),
        ("bancada", "parede", 80, 110, {"vez": ["martela"]}),
        ("lanterna-a-gas", "varal", 44, 84, {"brilho": True, "luz": "#ffd27a"}),
    ],
    "narrativa": [
        ("livros", "corrimao-esq", 100, 62, {"vez": ["pagina"]}),
        ("maquina-de-escrever", "chao-meio", 120, 90, {"vez": ["datilografa"]}),
        ("diario-e-pena", "corrimao-dir", 80, 50, {"vez": ["escreve"]}),
        ("gramofone", "parede", 76, 120, {"vez": ["notas"], "extra": True}),
    ],
    "esporte": [
        ("bola", "chao-esq", 60, 80, {"vez": ["quica"]}),
        ("trofeu", "corrimao-dir", 52, 60, {"brilho": True, "vez": ["reflexo"]}),
        ("bandeira-quadriculada", "pano", 130, 180, {}),
    ],
    "rpg": [
        ("espada-e-escudo", "parede", 80, 150, {}),
        ("mapa-do-mundo", "pano", 140, 120, {}),
        ("grimorio", "corrimao-esq", 64, 56, {"brilho": True, "vez": ["pagina"]}),
        ("orbe", "corrimao-dir", 50, 60, {"brilho": True, "luz": "#b080ff"}),
        ("dado-d20", "chao-esq", 60, 60, {"brilho": True, "luz": "#ffd060", "vez": ["rola"], "extra": True}),
        ("dragao", "ceu-alto", 160, 96, {"rota": [[640, 330], [1500, 250], [2160, 290]]}),
    ],
    "aventura": [
        ("mapa-do-tesouro", "pano", 130, 110, {}),
        ("bussola", "corrimao-dir", 48, 48, {"vez": ["gira"]}),
        ("mochila-e-corda", "chao-esq", 80, 76, {}),
        ("idolo", "corrimao-esq", 48, 64, {"brilho": True, "vez": ["reflexo"]}),
    ],
}

CORES = ("#e85a71", "#4fb0e0", "#f2c14e", "#6fd08c", "#c58cf0")


# ---------------------------------------------------------------- a arte sintética


def folha(png: Path, w: int, h: int, cor: str, rotulo: str, tags: dict[str, int],
          brilho: bool = False) -> None:
    """Uma folha sintética: os quadros na horizontal (um retângulo com o rótulo, que muda de tom por quadro) e
    o ``.json`` com as ``tags`` (nome → quantos quadros). ``brilho``: só um miolo claro (a luz própria)."""
    n = sum(tags.values())
    img = QImage(w * n, h, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    frames, tag_json, i = [], [], 0
    for nome, k in tags.items():
        tag_json.append({"name": nome, "from": i, "to": i + k - 1})
        for j in range(k):
            r = QRect(i * w, 0, w, h)
            if brilho:
                p.fillRect(r.adjusted(w // 3, h // 3, -w // 3, -h // 3), QColor("#fff6c0"))
            else:
                c = QColor(cor).lighter(100 + 12 * j)
                p.fillRect(r.adjusted(1, 1, -1, -1), c)
                p.setPen(QPen(QColor("#1a1030"), 2))
                p.drawRect(r.adjusted(1, 1, -2, -2))
                p.setFont(QFont("DejaVu Sans", 9 if w >= 60 else 7, QFont.Weight.Bold))
                p.drawText(r.adjusted(3, 3, -3, -3), Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignCenter,
                           rotulo.replace("-", " "))
            frames.append({"frame": {"x": i * w, "y": 0, "w": w, "h": h}, "duration": 160})
            i += 1
    p.end()
    img.save(str(png))
    png.with_suffix(".json").write_text(json.dumps({"frames": frames, "meta": {"frameTags": tag_json}}),
                                        encoding="utf-8")


def plano(g: str, extras: bool = True) -> list[tuple[str, str, int, int, dict]]:
    """Os enfeites do gênero ``g`` no ``PLANO`` (sem os extras, se ``extras`` for falso)."""
    return [i for i in PLANO[g] if extras or not i[4].get("extra")]


def sintetico(raiz: Path, generos: list[str] | None = None, extras: bool = True) -> None:
    """``raiz/<gênero>/enfeites.toml`` com as folhas sintéticas do ``PLANO``."""
    for g in generos or list(PLANO):
        pasta = raiz / g
        pasta.mkdir(parents=True, exist_ok=True)
        linhas = []
        for n, (nome, vaga, w, h, ex) in enumerate(plano(g, extras)):
            tags = {"entrar": 2, "laco": 2, **{v: 2 for v in ex.get("vez", ())}, "sair": 2}
            folha(pasta / f"{nome}.png", w, h, CORES[n % len(CORES)], nome, tags)
            linhas += ["[[enfeite]]", f'nome = "{nome}"', f'vaga = "{vaga}"', f'folha = "{nome}.png"']
            if ex.get("brilho"):
                folha(pasta / f"{nome}-brilho.png", w, h, "#ffffff", nome, tags, brilho=True)
                linhas.append(f'brilho = "{nome}-brilho.png"')
            if "luz" in ex:
                from wired import santuario_generos as sg

                x, y, ww, hh = sg.caixa_na_vaga(sg.VAGAS[vaga], w, h)
                cx, cy = x + ww // 2, y + hh // 2
                linhas.append(f'luz = {{ x = {cx}, y = {cy}, raio = 110, cor = "{ex["luz"]}" }}')
            if "rota" in ex:
                linhas += [f"rota = {ex['rota']}", "velocidade = 170", "intervalo = [120, 360]",
                           "primeira = 20"]
            for v in ex.get("vez", ()):
                linhas += ["[[enfeite.vez]]", f'tag = "{v}"', "intervalo = [30, 90]"]
            linhas.append("")
        (pasta / "enfeites.toml").write_text("\n".join(linhas), encoding="utf-8")


# ---------------------------------------------------------------- a tela


def _tela(raiz: Path | None):
    import santuario_tela_check as tc
    from wired import santuario_enfeites as se

    tela, ator = tc.montar()
    tc.por(tela, ator, "casa")
    tela.palco.ator.diretor = None
    tela.enfeites = se.Gerente(raiz=raiz, sincrono=True)
    return tela, ator


def _pintar(tela, tam: QSize, mono: float, img: QImage | None = None, region: QRect | None = None) -> QImage:
    import santuario_tela_check as tc

    sn, agora = tc.snap()
    img = img or QImage(tam, QImage.Format.Format_RGB32)
    tela._larg = tam.width()
    tela._balao_tick(sn)
    p = QPainter(img)
    tela.paint(p, tam, sn, agora + timedelta(seconds=mono), mono=mono, region=region)
    p.end()
    return img


def _ate(tela, tam: QSize, fim: float, mono: float = 0.0) -> float:
    while mono < fim:
        _r, nxt = tela.scene_tick(mono, tam)
        mono = max(mono + 0.001, min(nxt, fim, mono + 1.0))
    tela.scene_tick(mono, tam)
    return mono


QUARTO = QRect(760, 160, 1340, 850)   # o recorte das prévias (px QHD)


def vagas(out: Path) -> None:
    from wired import santuario_generos as sg

    out.mkdir(parents=True, exist_ok=True)
    tam = QSize(2560, 1440)
    tela, _ator = _tela(None)
    base = _pintar(tela, tam, 0.0).copy(QUARTO)
    linha = 24
    img = QImage(base.width(), base.height() + 16 + linha * len(sg.VAGAS), QImage.Format.Format_ARGB32)
    img.fill(QColor("#120a24"))
    p = QPainter(img)
    p.drawImage(0, 0, base)
    fonte = QFont("DejaVu Sans", 13, QFont.Weight.Bold)
    p.setFont(fonte)
    fm = QFontMetrics(fonte)
    for n, v in enumerate(sg.VAGAS.values(), 1):
        r = QRect(*v.caixa).translated(-QUARTO.topLeft())
        cor = QColor(CORES[n % len(CORES)])
        fundo = QColor(cor)
        fundo.setAlpha(60)
        p.fillRect(r, fundo)
        p.setPen(QPen(cor, 3, Qt.PenStyle.DashLine if v.nome == "ceu-alto" else Qt.PenStyle.SolidLine))
        p.drawRect(r)
        rot = f"V{n} {v.nome}  {v.caixa[2]}×{v.caixa[3]}"
        w = fm.horizontalAdvance(rot) + 10
        x = min(r.x() + 4, base.width() - w - 2)
        caixa = QRect(x, r.y() + 4, w, 22)
        p.fillRect(caixa, QColor(20, 10, 40, 210))
        p.setPen(QColor("#ffffff"))
        p.drawText(caixa.adjusted(5, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, rot)
        p.setPen(cor)
        p.drawText(QRect(10, base.height() + 8 + (n - 1) * linha, img.width() - 20, linha),
                   Qt.AlignmentFlag.AlignVCenter,
                   f"V{n} {v.nome} ({', '.join(map(str, v.caixa))}; {v.plano}): {v.nota}")
    p.end()
    img.save(str(out / "01-vagas-quarto.png"))

    _grade(out / "02-generos-por-vaga.png", extras=False)
    _grade(out / "03-generos-com-extras.png", extras=True)
    print(f"prévias em {out}")


def _grade(arq: Path, extras: bool) -> None:
    """Um painel por gênero com a tela de verdade montando os enfeites sintéticos; os extras em amarelo."""
    tam = QSize(2560, 1440)
    with tempfile.TemporaryDirectory(prefix="magi-enfeites-") as tmp:
        raiz = Path(tmp)
        sintetico(raiz, extras=extras)
        paineis = []
        n_max = max(len(plano(g, extras)) for g in PLANO)
        for g in PLANO:
            tela, _ator = _tela(raiz)
            tela.pedir_enfeites(g)
            mono = _ate(tela, tam, 45.0 if g == "rpg" else 8.0)   # o dragão passa aos 20 s
            if g == "rpg":   # no meio da passagem
                drag = next(e for e in tela.enfeites.elementos if e.d.ceu)
                mono = drag._prox_voo if drag._voo is None else mono
                mono = _ate(tela, tam, mono + 4.0, mono)
            quadro = _pintar(tela, tam, mono).copy(QUARTO).scaled(
                QUARTO.width() // 2, QUARTO.height() // 2, Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation)
            rodape = 8 + 20 * n_max
            pn = QImage(quadro.width(), 30 + quadro.height() + rodape, QImage.Format.Format_ARGB32)
            pn.fill(QColor(20, 10, 40))
            q = QPainter(pn)
            q.drawImage(0, 30, quadro)
            q.setPen(QColor("#ffffff"))
            q.setFont(QFont("DejaVu Sans", 13, QFont.Weight.Bold))
            q.drawText(QRect(8, 0, pn.width(), 30), Qt.AlignmentFlag.AlignVCenter, g.upper())
            q.setFont(QFont("DejaVu Sans", 10))
            for k, (nome, vaga, w, h, ex) in enumerate(plano(g, extras)):
                q.setPen(QColor("#ffd84a" if ex.get("extra") else "#ffffff"))
                q.drawText(QRect(8, 34 + quadro.height() + 20 * k, pn.width(), 20),
                           Qt.AlignmentFlag.AlignVCenter,
                           f"{'+ ' if ex.get('extra') else ''}{nome} → {vaga} ({w}×{h})")
            q.end()
            paineis.append(pn)
    cols = 3
    w, h = paineis[0].width(), paineis[0].height()
    linhas = (len(paineis) + cols - 1) // cols
    grade = QImage(cols * w + (cols + 1) * 8, linhas * h + (linhas + 1) * 8, QImage.Format.Format_RGB32)
    grade.fill(QColor("#120a24"))
    p = QPainter(grade)
    for i, pn in enumerate(paineis):
        p.drawImage(8 + (i % cols) * (w + 8), 8 + (i // cols) * (h + 8), pn)
    p.end()
    grade.save(str(arq))


def custo(genero: str = "rpg") -> None:
    tam = QSize(2560, 1440)
    with tempfile.TemporaryDirectory(prefix="magi-enfeites-") as tmp:
        raiz = Path(tmp)
        sintetico(raiz, [genero])
        for rot, g in (("sem enfeites", None), (f"com {genero}", genero)):
            tela, _ator = _tela(raiz)
            tela.pedir_enfeites(g)
            inicio = _ate(tela, tam, 10.0)
            img = _pintar(tela, tam, inicio)
            mono, fim, n, gasto, ticks = inicio, inicio + 20.0, 0, 0.0, 0
            while mono < fim:
                rects, nxt = tela.scene_tick(mono, tam)
                ticks += bool(rects)   # o Qt junta os update() de um tick numa pintura só
                for r in rects:
                    t0 = time.perf_counter()
                    _pintar(tela, tam, mono, img, r)
                    gasto += time.perf_counter() - t0
                    n += 1
                mono = max(mono + 0.001, min(nxt, mono + 1.0))
            print(f"{rot}: {ticks / 20:.1f} ticks com pintura/s, {n / 20:.1f} retângulos/s, "
                  f"{1000 * gasto / max(1, n):.2f} ms por retângulo")


def main() -> int:
    QGuiApplication.instance() or QGuiApplication([])
    args = sys.argv[1:]
    if "--sintetico" in args:
        sintetico(Path(args[args.index("--sintetico") + 1]))
        return 0
    if "--vagas" in args:
        vagas(Path(args[args.index("--vagas") + 1]))
        return 0
    if "--custo" in args:
        i = args.index("--custo")
        custo(args[i + 1] if len(args) > i + 1 else "rpg")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
