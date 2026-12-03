"""Voz sintetizada (specs/condessa-voz, T2): altura e timbre medidos, sem abrir áudio nem usar a rede."""

from __future__ import annotations

import ast
import time
from pathlib import Path
from statistics import median
from typing import NamedTuple

import numpy as np
import pytest

from magi.core import sintese as s
from magi.core.sintese import timbre as tb

SILABA = 0.11
PAUSAS = {",": 0.16, ".": 0.30, "!": 0.30, "?": 0.30, "…": 0.36}


class Pulso(NamedTuple):
    t: float
    letra: int
    silaba: str
    tom: str
    forte: bool = False


def lista(marcado: str) -> tuple[str, list[Pulso]]:
    """``"Bo-a NOI-te."``: hífen separa, maiúscula é a forte. A lista real vem de ``fala_texto``."""
    texto, t, ps = "", 0.0, []
    for palavra in marcado.split(" "):
        texto += " " if texto else ""
        nua = palavra.rstrip(".,!?…")
        for sil in nua.split("-"):
            ps.append(Pulso(t, len(texto), sil.lower(), "normal", sil.isupper()))
            texto += sil.lower()
            t += SILABA
        if sinal := palavra[len(nua):]:
            ps.append(Pulso(t, len(texto), "", "pausa"))
            texto += sinal
            t += PAUSAS[sinal[0]]
    return texto, ps


CALMA = "bo-a NOI-te. o san-tu-Á-rio es-TÁ qui-E-to, co-mo eu GOS-to."
PERGUNTA = "vo-CÊ vai jo-GAR a-GO-ra, ou só VEI-o me VER?"
FESTA = "vi-TÓ-ria! eu sa-BI-a que vo-CÊ con-se-GUI-a!"


def notas(marcado: str, expressao: str | None = None, ritmo: float = 1.0) -> tuple[list[s.Nota], float]:
    texto, ps = lista(marcado)
    ns = s.notas(texto, ps, s.emocao(texto, expressao), SILABA, ritmo)
    return ns, (ps[-1].t + 0.3) * ritmo


def som(marcado: str) -> np.ndarray:
    return s.cantar(s.VOCAL_75, *notas(marcado))


def altura(x: np.ndarray) -> float:
    """Mediana da altura por autocorrelação, em quadros de 50 ms."""
    n, out = int(0.05 * s.TAXA), []
    piso = np.sqrt((x**2).mean()) * 0.5
    w = np.hanning(n)
    jan = np.fft.irfft(np.abs(np.fft.rfft(w, 2 * n)) ** 2)[:n]
    for i in range(0, len(x) - n, n // 2):
        q = x[i: i + n]
        if np.sqrt((q**2).mean()) < piso:
            continue
        ac = np.fft.irfft(np.abs(np.fft.rfft(q * w, 2 * n)) ** 2)[:n]
        ac = ac / ac[0] / (jan / jan[0])
        a, b = s.TAXA // 900, s.TAXA // 150
        topo = ac[a:b].max()
        if topo > 0.5:
            picos = (k for k in range(a, b) if ac[k] > 0.9 * topo and ac[k - 1] <= ac[k] >= ac[k + 1])
            out.append(s.TAXA / next(picos))
    return float(np.median(out))


def test_o_tempo_vem_da_lista_e_o_ritmo_multiplica():
    _, ps = lista(CALMA)
    ns, _ = notas(CALMA)
    assert [n.t for n in ns] == [p.t for p in ps if p.silaba]
    lentas, _ = notas(CALMA, ritmo=1.2)
    assert [n.t for n in lentas] == pytest.approx([n.t * 1.2 for n in ns])
    assert [n.tom for n in lentas] == [n.tom for n in ns]
    assert [n.fim for n in ns].count(True) == 3  # um por trecho


def test_pergunta_sobe_e_afirmacao_desce():
    ns, _ = notas(PERGUNTA)
    ultimo = ns[[n.fim for n in ns].index(True) + 1:]
    assert ultimo[-1].tom >= median(n.tom for n in ultimo[:-1]) + 4
    ns, _ = notas(CALMA)
    ultimo = ns[-5:]
    assert ultimo[-1].tom <= median(n.tom for n in ultimo[:-1]) - 2


def test_emocao_pelo_fim_da_frase_e_pela_expressao():
    assert s.emocao("Vitória!").tom > s.emocao("Você vem?").tom > s.emocao("Boa noite.").tom
    assert s.emocao("Que surpresa... de novo.").tom < 0
    assert s.emocao('"Vamos!"') == s.emocao("Vamos!")
    for texto in ("Oi.", "Oi?", "Oi!", "Oi..."):
        for e in (None, "happy", "confused", "alert", "speaking"):
            assert abs(s.emocao(texto, e).tom) <= 5
    assert s.emocao("Oi.", "happy").tom > s.emocao("Oi.").tom


def test_mesma_frase_mesmos_bytes():
    ns, total = notas(PERGUNTA)
    a, b = (s.frase_pcm(s.VOCAL_75, ns, total, 0.5) for _ in range(2))
    assert a == b and len(a) == 2 * round(total * s.TAXA)


@pytest.mark.parametrize("marcado", [CALMA, PERGUNTA, FESTA, "ah.", "sim!", "xis FE-chou, zás."])
def test_sem_estalo(marcado):
    ns, total = notas(marcado)
    x = np.frombuffer(s.frase_pcm(s.VOCAL_75, ns, total), "<i2") / 32768
    assert np.abs(x).max() <= tb.PICO + 1e-4
    assert x[0] == x[-1] == 0 and np.abs(x[:24]).max() < 0.003 and np.abs(x[-24:]).max() < 0.003
    d = np.abs(np.diff(x, 2))
    m = d[: len(d) // 120 * 120].reshape(-1, 120).max(1)
    perto = np.array([np.median(m[max(0, i - 6): i + 7]) for i in range(len(m))])
    assert not ((m > 0.05) & (m > 10 * np.maximum(perto, 1e-3))).any()


def test_cada_silaba_comeca_no_instante_da_lista():
    """R3, numa frase com vão entre as sílabas (com elas coladas não há começo para medir)."""
    silabas = enumerate(("bo", "a", "noi", "te"))
    ns = [s.Nota(0.1 + 0.4 * k, SILABA, sil, 0.0, False, True) for k, sil in silabas]
    x = np.abs(s.cantar(s.VOCAL_75, ns, 1.9))
    nivel = np.convolve(x, np.ones(48) / 48, "same")
    for n in ns:
        i = int((n.t - 0.05) * s.TAXA)
        comeca = i + int(np.argmax(nivel[i: i + int(0.2 * s.TAXA)] > 0.1 * nivel.max()))
        assert abs(comeca / s.TAXA - n.t) <= 0.040, n.silaba


def test_o_timbre_aprovado():
    """O ``32``: mediana perto de 334 Hz na calma, brilho em 3 a 5 kHz e quase nada abaixo de 200 Hz."""
    x = np.concatenate([som(CALMA), som(PERGUNTA), som(FESTA)])
    assert 240 <= altura(x) <= 440
    e, f = np.abs(np.fft.rfft(x)) ** 2, np.fft.rfftfreq(len(x), 1 / s.TAXA)
    assert e[f < 200].sum() / e.sum() <= 0.05
    assert -14 <= 10 * np.log10(e[(f > 3000) & (f < 5000)].sum() / e.sum()) <= -7


def test_vazio_so_pausa_e_letras_de_fora_nao_quebram():
    assert len(s.cantar(s.VOCAL_75, [], 0.0)) == 0
    assert not s.cantar(s.VOCAL_75, [], 0.5).any()
    for silaba in ("7", "ß", "brr", "日", "w", "y", "q", "qu", "ñ"):
        assert np.abs(s.cantar(s.VOCAL_75, [s.Nota(0.0, SILABA, silaba, 0.0, False, True)], 0.4)).max() > 0.01


def test_custo_de_cpu():
    ns, total = notas(CALMA)
    s.cantar(s.VOCAL_75, ns, total)  # a resposta da sala fica guardada
    custo = []
    for _ in range(5):
        c = time.process_time()
        s.cantar(s.VOCAL_75, ns, total)
        custo.append(time.process_time() - c)
    assert min(custo) <= 0.08 * total  # R16
    assert min(custo) <= 0.25  # R7


def test_so_numpy_e_biblioteca_padrao():
    """R26 e R18: nada de rede, arquivo do jogo ou provedor."""
    for arq in Path(s.__file__).parent.glob("*.py"):
        for no in ast.walk(ast.parse(arq.read_text(encoding="utf-8"))):
            nomes = [a.name for a in no.names] if isinstance(no, ast.Import) else (
                [no.module] if isinstance(no, ast.ImportFrom) else [])
            for nome in nomes:
                assert nome.split(".")[0] not in ("socket", "httpx", "urllib", "requests", "openai"), arq.name
                assert "pokemon" not in nome and "provider" not in nome, arq.name
