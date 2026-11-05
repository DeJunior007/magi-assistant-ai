"""R4.1: o HUD para e volta a comentar música assim que a voz grava o gosto, sem reiniciar."""

from __future__ import annotations

import json
import os
import random
from dataclasses import replace

from wired.main_screen import Snapshot, Track
from wired.reactions import Reactor, Taste

from magi.core.actions.falas import gravar_musica

GENRES = {"ado": {"genres": ["j-rock", "anime"]}}
#: Sem o ritmo da Vida (como em ``test_wired_reactions``): a reação sai no tick da faixa.
SEM_RITMO = ("\n[vida]\ncoalescencia_s = 0\nmin_entre_expressoes_s = 0\npausa_apos_cena_s = 0\n"
             "familia_musica_s = 0\nfamilia_absorve_s = 0\ncenas_hora = 1000\nde_novo_min = 0\n")
GOSTO = f"# meu gosto\n[falas]\nmusica = true   # comentário do Pedro\ngeral = true\n{SEM_RITMO}"


def _reactor(tmp_path) -> Reactor:
    g = tmp_path / "genres.json"
    g.write_text(json.dumps(GENRES), encoding="utf-8")
    t = tmp_path / "gosto.toml"
    t.write_text(GOSTO, encoding="utf-8")
    r = Reactor(Taste(g, t), cleanup_file=tmp_path / "cleanup.json", seen_file=tmp_path / "seen.json",
                clock=lambda: 1_800_000_000.0, rng=random.Random(1), detectores=(), sortear=lambda *a: None)
    r.favorite_of_day = lambda: ""
    return r


def _tocar(r: Reactor, titulo: str, now: float) -> None:
    r.until = 0.0
    r.diretor.atual = None
    r.observe(replace(Snapshot(), track=Track(titulo, "Ado")), now, 15)


def _mtime_novo(caminho, passo: int) -> None:
    """O teste é mais rápido que a resolução do mtime; ao vivo o tick do HUD é de 1 s."""
    st = caminho.stat()
    os.utime(caminho, (st.st_atime, st.st_mtime + passo))


def test_voz_desliga_e_religa_sem_reiniciar(tmp_path) -> None:
    r = _reactor(tmp_path)
    gosto = r.taste.taste_file
    r.observe(Snapshot(), 0.0, 15)
    assert r.taste.lines["musica"] is True

    gravar_musica(gosto, False)
    _mtime_novo(gosto, 10)
    _tocar(r, "Usseewa", 1.0)
    assert r.taste.lines["musica"] is False
    assert r.active(1.0).name == "music_love"  # o rosto continua reagindo
    assert r.caption(1.0) is None  # o texto não

    gravar_musica(gosto, True)
    _mtime_novo(gosto, 20)
    _tocar(r, "Odo", 2.0)
    assert r.taste.lines["musica"] is True
    assert r.active(2.0).name == "music_love"
    assert r.caption(2.0)  # voltou a comentar, sem reiniciar nada
    assert "# comentário do Pedro" in gosto.read_text(encoding="utf-8")
