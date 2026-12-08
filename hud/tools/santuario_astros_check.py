"""Prévias do sol e da lua (``santuario_astros``): a tela de verdade com a luz na GPU, sem janela.

    LIBGL_ALWAYS_SOFTWARE=1 /usr/bin/python3 -B hud/tools/santuario_astros_check.py PASTA [opções]

Grava ``PASTA/HHMM.png`` (o recorte da luz, 1:1) de ``--desde`` a ``--ate`` horas, de ``--passo`` em
``--passo`` minutos, e ``PASTA/info.json`` com o sol, a lua e a sombra de cada quadro. Com
``LIBGL_ALWAYS_SOFTWARE=1`` nada usa a placa. ``--sem-astros`` grava o de antes (a lua parada) para comparar.
``--tema`` monta um cenário inteiro (de ``--temas``, uma pasta de teste); ``--fundo``, um tema de fundo.
``--ate`` acima de 24 segue a noite no dia seguinte. As travas são as do ``santuario_gpu_check`` (sem jogo
aberto na placa, a marca do disjuntor numa pasta temporária); o ``offscreen`` não tem OpenGL.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import santuario_gpu_check as gc  # noqa: E402  (as variáveis de ambiente das prévias vêm junto)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pasta", type=Path)
    ap.add_argument("--data", default="2026-12-03", help="o dia (a fase da lua sai dele)")
    ap.add_argument("--fase", type=float, help="força a fase da lua (0 nova, 0,5 cheia)")
    ap.add_argument("--desde", type=float, default=0.0)
    ap.add_argument("--ate", type=float, default=24.0, help="horas; mais de 24 segue no dia seguinte")
    ap.add_argument("--passo", type=float, default=15.0, help="minutos")
    ap.add_argument("--arco", default="janela", choices=("janela", "alto", "luz"))
    ap.add_argument("--lua", default="noite", choices=("noite", "real"))
    ap.add_argument("--sombra", default="suave", choices=("suave", "dura"))
    ap.add_argument("--hemisferio", default="sul", choices=("sul", "norte"))
    ap.add_argument("--sem-sombra-ela", action="store_true")
    ap.add_argument("--chuva", type=float, default=0.0, help="a força da chuva (0 = seco)")
    ap.add_argument("--trovoada", action="store_true")
    ap.add_argument("--modo-chuva", default="intensidade", choices=("intensidade", "apaga", "igual"))
    ap.add_argument("--sem-astros", action="store_true")
    ap.add_argument("--estilo", default="suave", choices=("suave", "pixel"))
    ap.add_argument("--profundidade", action="store_true", help="liga a luz_profundidade (§10)")
    ap.add_argument("--fundo", default="", help="um tema de fundo")
    ap.add_argument("--tema", default="", help="um cenário inteiro")
    ap.add_argument("--temas", type=Path, help="a pasta dos temas (uma de teste)")
    ap.add_argument("--ponto", default="casa")
    a = ap.parse_args()
    if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        sys.exit("precisa da plataforma real do Qt (só cria uma superfície fora da tela)")
    gc.trava(time.strftime("%Y-%m-%d %H:%M:%S"))  # na placa: nada com jogo aberto nem com erro no journal
    _app = gc.QGuiApplication.instance() or gc.QGuiApplication([])  # noqa: F841

    from wired import santuario_astros as astros
    from wired import santuario_gpu as gpu
    from wired import santuario_gpu_horas as horas
    from wired import santuario_luz
    from wired import santuario_pecas as pc

    horas.TRANSICAO_S = 1e-3  # cada quadro já é a hora pedida
    a.pasta.mkdir(parents=True, exist_ok=True)
    t = gc.Tela(a.estilo, fundo=a.fundo, temas=a.temas, profundidade=a.profundidade)
    if a.tema:
        m = pc.resolver(pc.ConfigPecas(tema=a.tema), [a.temas] if a.temas else None)
        if not m.inteiro:
            sys.exit(f"o cenário {a.tema!r} não montou inteiro")
        t.tela.definir_montagem(m)
    op = astros.Opcoes(
        arco=a.arco,
        lua=a.lua,
        hemisferio=a.hemisferio,
        sombra_ela=not a.sem_sombra_ela,
        penumbra=astros.PENUMBRA[a.sombra],
        chuva=a.modo_chuva,
    )
    if not a.sem_astros:
        t.luz.astros_op = op
    t.tela.palco.ator.diretor = None
    t.check.por(t.tela, t.ator, a.ponto)
    dia = datetime.fromisoformat(a.data)
    agora = {"dt": dia + timedelta(hours=a.desde)}
    t.luz.relogio = lambda: agora["dt"]
    if a.fase is not None:
        em = astros.em
        astros.em = lambda now, o=op, fase=None, arco=None: em(now, o, a.fase, arco)
    t.luz.tempo = horas.cheio(a.chuva, a.trovoada) if a.chuva > 0 else horas.SEM_CHUVA
    h0 = santuario_luz.hora_em(agora["dt"])
    t.luz.hora = lambda: h0
    mono = t.ate(100.0, 102.0)  # a GPU entra misturada com a pintura de sempre: as prévias esperam ela entrar
    info, ms = [], []
    minuto = a.desde * 60
    while minuto <= a.ate * 60 + 1e-6:
        # ``--ate 24`` fecha no fim do dia; além de 24 a noite segue no dia seguinte (a fase vira à 0h)
        dt = dia + timedelta(minutes=minuto if a.ate > 24 else min(minuto, 24 * 60 - 1))
        agora["dt"] = dt
        h = santuario_luz.hora_em(dt)
        t.luz.hora = lambda h=h: h
        t.ms.clear()
        mono = t.ate(mono, mono + 2.5)  # o deslize dos astros (até 2 s) e a transição da hora
        if t.luz.morta:
            sys.exit(f"a luz caiu: {t.luz.morta}")
        t.pintar(None, mono)
        nome = f"{int(minuto // 60) % 24:02}{int(minuto % 60):02}"
        t.img.copy(*gpu.REC).save(str(a.pasta / f"{nome}.png"))
        s = astros.em(dt, op, a.fase, t.luz._arco)
        info.append({"hora": nome, **{k: getattr(s, k) for k in s.__dataclass_fields__}})
        ms += [x for x, _ in t.ms]
        minuto += a.passo
    m = t.luz.motor
    ms.sort()
    resumo = {
        "quadros": len(info),
        "arco": str(t.luz._arco or astros.ARCOS[a.arco]),
        "refeitos": getattr(m, "refeitos", {}),
        "luz_ms_p50": round(ms[len(ms) // 2], 1) if ms else 0,
        "luz_ms_p95": round(ms[int(len(ms) * 0.95)], 1) if ms else 0,
        "placa": getattr(m, "placa", "?"),
        "quando": time.strftime("%Y-%m-%d %H:%M"),
    }
    (a.pasta / "info.json").write_text(json.dumps({"resumo": resumo, "quadros": info}, indent=1, default=str))
    print(json.dumps(resumo))
    t.tela.fechar_luz()
    return 0


if __name__ == "__main__":
    sys.exit(main())
