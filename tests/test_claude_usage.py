"""Leitor de consumo do Claude Code com registros falsos (sem o ~/.claude real)."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from magi.maintenance.claude_usage import UsageReader, human

NOW = datetime(2026, 10, 6, 22, 0, tzinfo=UTC)  # 19:00 em São Paulo


def line(ts: str, cwd: str, usage: dict | None = None, model: str = "claude-opus-5-5") -> str:
    d: dict = {"timestamp": ts, "cwd": cwd, "type": "assistant" if usage else "user"}
    if usage:
        d["message"] = {"model": model, "usage": usage}
    return json.dumps(d) + "\n"


U = {"input_tokens": 10, "output_tokens": 100, "cache_read_input_tokens": 1000,
     "cache_creation_input_tokens": 50}


def test_soma_o_dia_e_sessoes_ativas(tmp_path):
    proj = tmp_path / "-home-x-magi"  # aberta em /home/x/magi
    proj.mkdir()
    s1 = proj / "s1.jsonl"
    s1.write_text(
        line("2026-10-06T02:00:00Z", "/home/x/magi", U)  # 23:00 do dia 5 em SP: fica fora
        + line("2026-10-06T21:55:00Z", "/home/x/magi", U)
        + line("2026-10-06T21:58:00Z", "/home/x/magi", U, model="claude-haiku-4-5-20251001")
    )
    old = proj / "s2.jsonl"
    old.write_text(line("2026-10-06T15:00:00Z", "/home/x/outro", U))
    r = UsageReader(tmp_path, now=lambda: NOW, running_cwds=lambda: {"/home/x/magi"})  # processo aberto lá
    s = r.summary()
    assert s.day == "2026-10-06" and s.tokens.replies == 3 and s.tokens.output == 300
    assert set(s.by_model) == {"claude-opus-5-5", "claude-haiku-4-5-20251001"}
    assert [x.id for x in s.active] == ["s1"] and s.active[0].running and s.running == 1
    assert s.active[0].project == "magi"

    # incremental: só as linhas novas entram; linha incompleta espera a próxima leitura
    with s1.open("a") as f:
        f.write(line("2026-10-06T21:59:00Z", "/home/x/magi", U) + '{"timestamp": "2026-10-06T21:59')
    assert r.summary().tokens.replies == 4
    with s1.open("a") as f:
        f.write(':30Z", "cwd": "/home/x/magi"}\n')
    assert r.summary().tokens.replies == 4


def test_vira_o_dia_e_zera(tmp_path):
    proj = tmp_path / "p"
    proj.mkdir()
    (proj / "s.jsonl").write_text(line("2026-10-06T21:00:00Z", "/a", U))
    now = [NOW]
    r = UsageReader(tmp_path, now=lambda: now[0], running_cwds=set)
    assert r.summary().tokens.replies == 1
    now[0] = datetime(2026, 10, 7, 12, 0, tzinfo=UTC)
    s = r.summary()
    assert s.day == "2026-10-07" and s.tokens.replies == 0 and s.active == []


def test_sem_pasta_e_human(tmp_path):
    assert UsageReader(tmp_path / "nada", now=lambda: NOW, running_cwds=set).summary().tokens.total == 0
    assert human(950) == "950" and human(1234) == "1,2 mil" and human(3_400_000) == "3,4 mi"


def test_janela_de_5h():
    from datetime import timedelta

    from magi.maintenance.claude_usage import current_window

    t = datetime(2026, 10, 6, 14, 37, tzinfo=UTC)
    start, end, _ = current_window([t, t + timedelta(hours=1)], t + timedelta(hours=2))
    assert start == datetime(2026, 10, 6, 14, 0, tzinfo=UTC) and end == start + timedelta(hours=5)
    # resposta depois do fim abre outra janela, na hora cheia dela
    later = t + timedelta(hours=6)
    start, end, _ = current_window([t, later], later + timedelta(minutes=5))
    assert start == datetime(2026, 10, 6, 20, 0, tzinfo=UTC)
    # janela já fechada e nenhuma resposta nova: nada em curso
    assert current_window([t], t + timedelta(hours=6))[0] is None


def test_janela_soma_so_o_que_esta_dentro(tmp_path):
    proj = tmp_path / "p"
    proj.mkdir()
    (proj / "s.jsonl").write_text(
        line("2026-10-06T15:30:00Z", "/a", U)  # janela anterior (15:00-20:00)
        + line("2026-10-06T20:10:00Z", "/a", U)  # abre a janela 20:00-01:00
        + line("2026-10-06T21:50:00Z", "/a", U)
    )
    s = UsageReader(tmp_path, now=lambda: NOW, running_cwds=set).summary()
    assert s.window_start == datetime(2026, 10, 6, 20, 0, tzinfo=UTC)
    assert s.window.replies == 2 and s.window.fresh == 2 * 160 and s.window.cache_read == 2000


def test_registro_parado_antes_do_dia_nem_e_aberto(tmp_path):
    """Arquivo sem escrita desde antes do dia e das janelas não conta: pular é igual a ler (abrir o HUD)."""
    import os

    from magi.maintenance import claude_usage as cu

    proj = tmp_path / "-home-x-magi"
    proj.mkdir()
    hoje = proj / "hoje.jsonl"
    hoje.write_text(line("2026-10-06T21:55:00Z", "/home/x/magi", U))
    velho = proj / "velho.jsonl"
    velho.write_text(line("2026-10-01T12:00:00Z", "/home/x/velho", U) * 3)
    ontem = datetime(2026, 10, 5, 12, 0, tzinfo=UTC).timestamp()
    os.utime(velho, (ontem, ontem))
    lidos = []

    class Leitor(cu.UsageReader):
        def _read(self, path, day, piso=None):
            antes = self._offsets.get(path)
            super()._read(path, day, piso)
            if self._offsets.get(path) != antes:
                lidos.append(path.name)

    r = Leitor(tmp_path, now=lambda: NOW, running_cwds=set)
    s = r.summary()
    tudo = UsageReader(tmp_path, now=lambda: NOW, running_cwds=set)
    tudo._read = lambda path, day, piso=None: UsageReader._read(tudo, path, day, None)
    assert s == tudo.summary() and lidos == ["hoje.jsonl"]
    assert s.tokens.replies == 1 and [x.id for x in s.active] == ["hoje"]

    # alguém escreve no arquivo velho: agora ele é lido inteiro, e a linha nova entra
    with velho.open("a") as f:
        f.write(line("2026-10-06T21:57:00Z", "/home/x/velho", U))
    s = r.summary()
    assert lidos == ["hoje.jsonl", "velho.jsonl"] and s.tokens.replies == 2
    assert [x.id for x in s.active] == ["velho", "hoje"]


def test_piso_tem_folga_e_respeita_o_dia_local(tmp_path):
    """Escrito há pouco antes da meia-noite de São Paulo (dentro da folga) ainda é lido."""
    import os

    from magi.maintenance import claude_usage as cu

    proj = tmp_path / "p"
    proj.mkdir()
    f = proj / "s.jsonl"
    f.write_text(line("2026-10-06T02:30:00Z", "/a", U))  # 23:30 do dia 5 em SP
    t = datetime(2026, 10, 6, 2, 30, tzinfo=UTC).timestamp()  # 30 min antes do dia local
    os.utime(f, (t, t))
    noite = datetime(2026, 10, 7, 2, 0, tzinfo=UTC)  # 23:00 do dia 6 em SP: o horizonte de 10 h já passou
    r = cu.UsageReader(tmp_path, now=lambda: noite, running_cwds=set)
    r.summary()
    assert f in r._offsets  # 30 min < FOLGA_MTIME_S: lido (a linha cai fora do dia, mas ele foi aberto)


def test_registro_enorme_e_lido_linha_a_linha(tmp_path):
    """(2026-12-30) um registro de 620 MB lido inteiro deixava o HUD com quase 1 GB no swap."""
    import tracemalloc

    proj = tmp_path / "-home-x-magi"
    proj.mkdir()
    s = proj / "s1.jsonl"
    lixo = json.dumps({"timestamp": "2026-10-06T21:00:00Z", "cwd": "/home/x/magi", "t": "a" * 4000}) + "\n"
    with s.open("w") as f:
        f.write(line("2026-10-06T21:00:00Z", "/home/x/magi", U))
        for _ in range(5000):  # ~20 MB
            f.write(lixo)
        f.write(line("2026-10-06T21:58:00Z", "/home/x/magi", U))
    r = UsageReader(tmp_path, now=lambda: NOW, running_cwds=lambda: {"/home/x/magi"})
    tracemalloc.start()
    try:
        assert r.summary().tokens.replies == 2
        assert tracemalloc.get_traced_memory()[1] < 5_000_000
    finally:
        tracemalloc.stop()
