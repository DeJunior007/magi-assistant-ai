"""O ritmo da fala por texto (``fala_texto``): as sílabas, os tons, as pausas e a boca."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import fala_texto as ft
import pytest
from speech_caption import PENDING_S, SpeechCaption, atraso_da_voz

from .test_wired_integration import make_hud  # noqa: F401 - fixture do HUD real

FALA = "Oi, Pedro! Quer ver 24 chefes às 12:30? Pode ser. Sim — vou (agora)."


@pytest.mark.parametrize("separada", [
    "a-ra-nha", "his-tó-ria", "sa-í-da", "que-ro", "gui-tar-ra", "á-gua", "trans-por-te", "mão", "põe",
    "po-e-ta", "cons-tru-ção", "pes-so-a", "ba-ú", "di-fí-ceis", "rit-mo", "oi", "hmm"])
def test_silabas(separada):
    assert "-".join(ft.silabas(separada.replace("-", ""))) == separada


@pytest.mark.parametrize("palavra, qual", [
    ("história", "tó"), ("aranha", "ra"), ("jardim", "dim"), ("depois", "pois"), ("energia", "gia"),
    ("segue", "se"), ("ontem", "on"), ("também", "bém"), ("órgão", "ór"), ("feijão", "jão"),
    ("falar", "lar"), ("falam", "fa"), ("difíceis", "fí"), ("chefes", "che"), ("homens", "ho"),
    ("sim", "sim"), ("de", None), ("que", None), ("com", None)])
def test_silaba_forte(palavra, qual):
    fortes = [p.silaba for p in ft.pulsos(palavra) if p.forte]
    assert fortes == ([qual] if qual else [])


def test_serve_ao_nucleo_sem_hud_nem_qt():
    """Importar o módulo não traz nada além da biblioteca padrão."""
    codigo = (f"import sys; sys.path.insert(0, {str(Path(ft.__file__).parent)!r}); antes = set(sys.modules); "
              "import fala_texto; print(*(m.split('.')[0] for m in set(sys.modules) - antes))")
    r = subprocess.run([sys.executable, "-I", "-c", codigo], capture_output=True, text=True, check=True)
    assert set(r.stdout.split()) - {"fala_texto"} <= set(sys.stdlib_module_names)


def test_o_hud_e_o_nucleo_usam_a_mesma_lista():
    from magi.common import fala_texto

    assert ft is fala_texto  # um módulo só: a boca e o som nunca divergem


def test_o_calco_do_hud_acha_o_nucleo_sozinho():
    """Só ``hud/`` no caminho e nada instalado, como o HUD aberto pelo Python do sistema."""
    hud = Path(__file__).resolve().parents[2] / "hud"
    codigo = (f"import sys; sys.path.insert(0, {str(hud)!r}); import fala_texto; "
              "print(fala_texto.__name__, len(fala_texto.pulsos('Oi, tudo bem?')))")
    r = subprocess.run([sys.executable, "-I", "-S", "-c", codigo], capture_output=True, text=True, check=True)
    assert r.stdout.split() == ["magi.common.fala_texto", "6"]


def test_lista_em_ordem_com_o_indice_da_letra():
    ps = ft.pulsos(FALA)
    assert ps == tuple(sorted(ps, key=lambda p: p.t)) and ps[0].t == 0.0
    for p in ps:
        if p.tom != ft.PAUSA:
            assert FALA[p.letra:].startswith(p.silaba) and p.silaba
        else:
            assert FALA[p.letra] in ft.PAUSAS and p.silaba == ""
    assert "".join(p.silaba for p in ps) == "".join(c for c in FALA if c.isalnum())


def test_o_tom_e_o_da_frase():
    tons = {p.silaba: p.tom for p in ft.pulsos(FALA)}
    assert tons["Oi"] == tons["Pe"] == ft.EXCLAMACAO
    assert tons["Quer"] == tons["fes"] == ft.PERGUNTA
    assert tons["ser"] == tons["vou"] == ft.NORMAL
    assert ft.pulsos("Sério?!")[0].tom == ft.PERGUNTA


def test_a_pausa_atrasa_a_proxima_silaba_e_so_no_fim_da_palavra():
    for sinal in (",", ".", "?", "…"):
        _, pausa, b = ft.pulsos(f"vou{sinal} sim")
        assert pausa.tom == ft.PAUSA and pausa.t == pytest.approx(ft.SILABA_S)
        assert b.t == pytest.approx(ft.SILABA_S + ft.PAUSAS[sinal])
    assert ft.PAUSAS[","] < ft.PAUSAS["."]
    assert ft.PAUSA not in [p.tom for p in ft.pulsos("3.5 12:30 a,b")]


def test_as_letras_aparecem_uma_a_uma_ate_o_fim():
    q = ft.instantes(FALA)
    assert len(q) == len(FALA) and all(a <= b for a, b in zip(q, q[1:], strict=False))
    n = [ft.letras(FALA, i / 200) for i in range(int(ft.duracao(FALA) * 200) + 2)]
    assert n[0] >= 1 and n[-1] == len(FALA) and all(0 <= b - a <= 3 for a, b in zip(n, n[1:], strict=False))
    t, vistos = 0.0, 0
    while (prox := ft.proxima(FALA, t)) is not None:
        assert prox > t
        t, vistos = prox, vistos + 1
    assert vistos > len(FALA) * .6
    assert 12 <= len(FALA) / ft.duracao(FALA) <= 30  # letras por segundo: dá para ler junto


@pytest.mark.parametrize("texto", ["", "   ", "—", "...", "😀 !", "\n\n", "a", "İİ ß"])
def test_textos_esquisitos(texto):
    assert ft.letras(texto, ft.duracao(texto)) == len(texto) == len(ft.instantes(texto))
    assert ft.boca(texto, ft.duracao(texto)) == 0.0 == ft.boca(texto, -1)


def test_a_boca_abre_na_silaba_e_fecha_na_pausa_e_no_fim():
    for p in ft.pulsos(FALA):
        v = ft.boca(FALA, p.t + 1e-3)
        assert v == 0.0 if p.tom == ft.PAUSA else v >= .4
        assert p.tom == ft.PAUSA or ft.boca(FALA, p.t + ft.SILABA_S * .9) < .3
    assert ft.boca("a", .01) > ft.boca("o", .01) > ft.boca("i", .01)
    assert ft.boca(FALA, ft.duracao(FALA) + .01) == 0.0 and ft.proxima_boca(FALA, 99) is None


# ---------------------------------------------------------------- na legenda


def por_texto() -> SpeechCaption:
    sc = SpeechCaption(ritmo=True)
    sc.texto_manda = True
    return sc


def test_resposta_sem_voz_se_escreve_no_tempo_da_lista():
    sc = por_texto()
    sc.on_state("thinking", 0.0)
    sc.on_subtitle(FALA, 10.0)
    ini = 10.0 + PENDING_S
    assert sc.text(10.1) == "" and not sc.escrevendo(10.1)
    for t in (0.0, .5, 1.3, 2.2):
        assert sc.escrevendo(ini + t) and sc.inicio_do_texto() == pytest.approx(ini)
        assert sc.text(ini + t) == FALA[:ft.letras(FALA, ini + t - sc.inicio_do_texto())].rstrip()
        assert sc.boca(ini + t) == ft.boca(FALA, ini + t - sc.inicio_do_texto())
        assert ini + t < sc.deadline(ini + t) < ini + t + .5
    fim = ini + ft.duracao(FALA) + .01
    assert sc.text(fim) == FALA and not sc.escrevendo(fim) and sc.deadline(fim) is None


def test_com_voz_vale_a_voz_e_a_legenda_nao_se_escreve_de_novo():
    sc = por_texto()
    sc.on_subtitle(FALA, 10.0)
    sc.on_state("speaking", 10.1)
    sc.on_speech(FALA, 3.0, 10.5)
    assert not sc.escrevendo(11.0) and sc.boca(11.0) == 0.0
    sc.on_state("idle", 14.0)
    assert sc.text(14.0) == FALA
    sc.on_subtitle(FALA, 14.1)  # a mesma legenda chega atrasada
    assert sc.text(15.0) == FALA and not sc.escrevendo(15.0)
    sc.on_state("listening", 20.0)
    sc.on_subtitle(FALA, 21.0)  # outro turno, sem voz: agora sim
    sc.on_state("idle", 21.1)
    assert sc.escrevendo(21.2)


def test_desligado_a_resposta_so_em_texto_aparece_inteira_como_antes():
    sc = SpeechCaption(ritmo=True)
    sc.on_subtitle(FALA, 10.0)
    assert sc.text(10.0 + PENDING_S) == FALA and not sc.escrevendo(10.7)


def test_gamerhud_a_boca_segue_o_texto_no_santuario(make_hud, monkeypatch):  # noqa: F811 - fixture
    import gamerhud

    clock = [100.0]
    monkeypatch.setattr(gamerhud.time, "monotonic", lambda: clock[0])
    w = make_hud()
    if not hasattr(w.wired.main, "por_fala"):
        monkeypatch.setattr(type(w.wired.main), "por_fala", lambda self, snap, txt: None, raising=False)
    w.on_face_state("thinking")
    w.on_face_subtitle("Cheguei agora.", "")
    w.on_face_state("sleeping")
    bocas, textos = [], []
    for _ in range(60):
        clock[0] += 1 / 30
        w.caption_tick()
        bocas.append(w.wired.mouth_level)
        textos.append(w.wired.snap.caption or "")
    assert max(bocas) > .7 and len(set(bocas)) >= 3 and bocas[-1] == 0.0 and not w.fala_texto
    assert len(set(textos)) > 8 and textos[-1] == "Cheguei agora."
    w.on_face_state("listening")  # o núcleo cai no meio de outra fala: a boca fecha
    w.on_face_subtitle("Outra resposta comprida, com várias palavras.", "")
    w.on_face_state("sleeping")
    clock[0] += .02
    w.caption_tick()
    assert w.fala_texto and w.wired.mouth_level > 0
    w.on_bridge_connected(False)
    assert not w.fala_texto and w.wired.mouth_level == 0.0


# -- a voz sintetizada (``speech`` com ``ritmo``) ----------------------------------------------


@pytest.mark.parametrize("ritmo, atraso", [(1.0, 0.0), (1.2, 0.15)])
def test_no_pulso_letra_e_boca_seguem_a_lista_e_nao_o_volume(ritmo, atraso):
    frase, sc = "Oi, Pedro! Quer jogar?", SpeechCaption(ritmo=True, atraso=atraso)
    sc.on_state("speaking", 9.9)
    sc.on_speech(frase, 3.0, 10.0, ritmo)
    assert sc.no_pulso() and sc.text(10.0 + atraso - .001) == ""
    for p in ft.pulsos(frase):
        agora = 10.0 + atraso + p.t * ritmo + 1e-3
        sc.on_mouth(agora, 0.0)  # mudo: o volume não manda
        assert sc.text(agora) == frase[:ft.letras(frase, p.t + 1e-3 / ritmo)].rstrip()
        assert sc.boca(agora) == ft.boca(frase, p.t + 1e-3 / ritmo)
        assert (sc.boca(agora) > 0) == bool(p.silaba)
        if p.t < ft.duracao(frase):  # na pausa do fim não há mais nada a mudar
            assert agora < sc.deadline(agora) < agora + .5
    fim = 10.0 + atraso + ft.duracao(frase) * ritmo + .01
    assert sc.text(fim) == frase and sc.boca(fim) == 0.0 and sc.deadline(fim) is None


def test_no_pulso_interrompida_o_resto_corre():
    sc = SpeechCaption(ritmo=True)
    sc.on_subtitle(FALA, 9.8)
    sc.on_state("speaking", 9.9)
    sc.on_speech(FALA, 6.0, 10.0, 1.0)
    antes = sc.text(11.0)
    sc.on_state("listening", 11.0)
    meio = sc.text(11.1)
    assert len(antes) < len(meio) < len(FALA) and sc.deadline(11.1) is not None
    assert sc.text(11.21) == FALA and sc.deadline(11.21) is None and not sc.no_pulso()


def test_atraso_vem_do_config(tmp_path):
    f = tmp_path / "config.toml"
    for texto, s in (("", 0.0), ("[voz]\natraso_ms = 150\n", .15), ("[voz]\natraso_ms = 9000\n", .4),
                     ("[voz]\natraso_ms = 'a'\n", 0.0), ("[voz", 0.0)):
        f.write_text(texto, encoding="utf-8")
        assert atraso_da_voz(f) == s
    assert atraso_da_voz(tmp_path / "nada.toml") == 0.0


def test_gamerhud_com_a_voz_sintetizada_a_boca_segue_a_lista(make_hud, monkeypatch):  # noqa: F811 - fixture
    import gamerhud

    clock = [100.0]
    monkeypatch.setattr(gamerhud.time, "monotonic", lambda: clock[0])
    w = make_hud()
    w.on_face_state("thinking")
    w.on_face_subtitle("Cheguei agora.", "")
    w.on_face_state("speaking")
    w.on_face_speech("Cheguei agora.", 1.2, 0, 1.0)
    bocas, textos = [], []
    for _ in range(30):
        clock[0] += 1 / 30
        w.on_face_mouth(.6)  # o RMS do satélite não vale
        w.caption_tick()
        bocas.append(w.wired.mouth_level)
        textos.append(w.wired.snap.caption or "")
    assert .6 not in bocas and max(bocas) > .7 and bocas[-1] == 0.0
    assert len(set(textos)) > 8 and textos[-1] == "Cheguei agora."
    w.on_face_state("sleeping")
    assert w.wired.mouth_level == 0.0 and not w.fala_texto
    w.on_face_state("speaking")
    w.on_face_speech("Voz de sempre.", 1.2, 0)
    w.on_face_mouth(.6)
    assert w.wired.mouth_level == .6  # sem ``ritmo``, como antes
