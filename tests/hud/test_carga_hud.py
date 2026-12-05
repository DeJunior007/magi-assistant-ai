"""Abertura mais rápida do HUD (2026-12-05): a Favorita do Dia sem reler o gosto por artista e o painel do
Claude Code lendo depois da foto da abertura."""

from __future__ import annotations

import json
import time

from wired import reactions
from wired.data import ClaudeStats
from wired.reactions import Taste

GENRES = {f"artista {i}": {"genres": ["pop" if i % 3 else "metal"]} for i in range(300)}
GOSTO = '[generos]\npop = 1\nmetal = -2\n[artistas]\n"artista 7" = 2\n"outro" = -1\n'


def _taste(tmp_path):
    g = tmp_path / "genres.json"
    g.write_text(json.dumps(GENRES), encoding="utf-8")
    t = tmp_path / "gosto.toml"
    t.write_text(GOSTO, encoding="utf-8")
    return Taste(g, t, council_file=tmp_path / "c.toml", favorites_file=tmp_path / "f.json",
                 speech_file=tmp_path / "s.toml")


def test_candidatos_iguais_e_com_um_reload(tmp_path, monkeypatch):
    t = _taste(tmp_path)
    t._reload()
    assert len(t.genres) == 300
    for piso in (-2, -1, 0, 1, 2):
        esperado = sorted(k for k in set(t.artists) | set(t.genres) if t.base(k) >= piso)
        n = [0]
        orig = Taste._reload

        def contar(self, _o=orig, n=n):
            n[0] += 1
            return _o(self)

        monkeypatch.setattr(Taste, "_reload", contar)
        assert t.candidates(piso) == esperado
        assert n[0] == 1  # antes: 1 + um por artista (~3 mil stat() a cada batida do HUD)
        monkeypatch.setattr(Taste, "_reload", orig)
    assert "artista 7" in t.candidates(2) and "artista 3" not in t.candidates(0)


def test_candidatos_seguem_o_arquivo(tmp_path):
    t = _taste(tmp_path)
    assert "artista 3" not in t.candidates(0)
    (tmp_path / "gosto.toml").write_text(GOSTO.replace("metal = -2", "metal = 1") + "\n", encoding="utf-8")
    assert "artista 3" in t.candidates(0)


def test_favorita_do_dia_igual(tmp_path):
    r = reactions.Reactor(_taste(tmp_path), cleanup_file=tmp_path / "x.json", seen_file=tmp_path / "s.json",
                          clock=lambda: 1_800_000_000.0, detectores=(), sortear=lambda *a: None)
    r._day = "20261205"
    pool = sorted(k for k in set(r.taste.artists) | set(r.taste.genres) if r.taste.base(k) >= -1)
    import hashlib

    assert r.favorite_of_day() == pool[int(hashlib.sha1(b"20261205").hexdigest(), 16) % len(pool)]


class _Leitor:
    def __init__(self):
        self.vezes = []

    def summary(self):
        from types import SimpleNamespace

        self.vezes.append(time.monotonic())
        tok = SimpleNamespace(fresh=1, output=2, replies=3, cache_read=0)
        return SimpleNamespace(tokens=tok, active=[], running=0, window_end=None, window=tok)


def test_claude_le_depois_do_atraso(tmp_path):
    leitor = _Leitor()
    st = ClaudeStats(reader=leitor, events_file=tmp_path / "ev.jsonl", autofix_state=tmp_path / "a.json",
                     atraso=0.3, every=60)
    t0 = time.monotonic()
    st.start()
    time.sleep(0.1)
    assert leitor.vezes == []  # ainda na abertura: nada lido
    fim = time.monotonic() + 3
    while not leitor.vezes and time.monotonic() < fim:
        time.sleep(0.02)
    st.stop()
    assert leitor.vezes and leitor.vezes[0] - t0 >= 0.29


def test_claude_sem_atraso_le_na_hora(tmp_path):
    leitor = _Leitor()
    st = ClaudeStats(reader=leitor, events_file=tmp_path / "ev.jsonl", autofix_state=tmp_path / "a.json",
                     every=60)
    st.start()
    fim = time.monotonic() + 3
    while not leitor.vezes and time.monotonic() < fim:
        time.sleep(0.01)
    st.stop()
    assert leitor.vezes


def test_parar_durante_o_atraso_nao_le(tmp_path):
    leitor = _Leitor()
    st = ClaudeStats(reader=leitor, events_file=tmp_path / "ev.jsonl", autofix_state=tmp_path / "a.json",
                     atraso=5.0)
    st.start()
    st.stop()
    st._thread.join(2)
    assert not st._thread.is_alive() and leitor.vezes == []


def test_hud_atrasa_o_claude(monkeypatch):
    from types import SimpleNamespace

    import gamerhud

    criados = []

    class Falso:
        def __init__(self, **kw):
            criados.append(kw)

        def start(self):
            pass

    monkeypatch.delenv("MAGI_NO_CLAUDE_STATS", raising=False)
    monkeypatch.setattr(gamerhud, "ClaudeStats", Falso)
    hud = SimpleNamespace(wired=SimpleNamespace(), claude_stats=None)
    gamerhud.HUD.attach_claude(hud)
    assert criados == [{"atraso": gamerhud.CLAUDE_ATRASO_S}] and gamerhud.CLAUDE_ATRASO_S > 0
    assert isinstance(hud.wired.claude, Falso)
