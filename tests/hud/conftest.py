"""O HUD não é pacote (o gamerhud importa módulos irmãos): põe `hud/` no sys.path."""

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["GAMERHUD_NO_WALLPAPER"] = "1"   # testes nunca tocam no papel de parede real (U5)
os.environ["MAGI_PORTRAIT_DIR"] = "/nonexistent/magi-portrait"  # sem a arte real do PC: mascote vetorial
os.environ["MAGI_NO_CLAUDE_STATS"] = "1"  # sem ler o ~/.claude real
os.environ["MAGI_NO_VOLUME"] = "1"  # sem a thread do wpctl real (R2.D)
os.environ["MAGI_PIKACHU_DIR"] = "/nonexistent/magi-pikachu"  # sem a arte do Pikachu do PC (fora do repo)
os.environ["MAGI_NO_EMULADOR"] = "1"  # sem ler os emuladores abertos no PC
os.environ["MAGI_SONO"] = "0"  # sem abrir o magi-ocioso nem ouvir o D-Bus real (sono_hud)
os.environ["MAGI_HUD_TELA"] = "pixel"  # T3: a tela antiga nos testes antigos (sem ler o config.toml real)
os.environ["MAGI_SANTUARIO_TEMA"] = "base"  # santuário no tema padrão (sem os temas do config.toml real)
os.environ["MAGI_HUD_LUZ"] = "cpu"  # a luz na GPU nunca liga nos testes (sem ler o config.toml real)
os.environ["MAGI_SANTUARIO_ESCOLHA"] = "/nonexistent/santuario-temas.json"  # sem a escolha real do menu
os.environ["MAGI_NO_ENERGIA"] = "1"  # sem ler o RAPL/hwmon do PC (os testes da energia: /sys de mentira)
os.environ["MAGI_HUD_GRAFICOS"] = "/nonexistent/hud-graficos.json"  # nunca os gráficos gravados do PC
os.environ["MAGI_ENERGIA_ESTADO"] = "/nonexistent/energia.json"
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud"))

# QApplication (não só QGuiApplication): o gamerhud.HUD é um QWidget. Criada aqui, antes de
# qualquer módulo de teste, ela também serve aos testes que pedem `QGuiApplication.instance()`.
from PySide6.QtWidgets import QApplication  # noqa: E402

_app = QApplication.instance() or QApplication([])
os.environ["MAGI_NO_NINHO"] = "1"  # os testes não leem o ninho instalado no PC (``santuario_ninho``)


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _reacoes_isoladas(tmp_path, monkeypatch):
    """As reações da Condessa nunca leem nem gravam os arquivos reais (gosto, artistas, faxina)."""
    # o estado comum da Condessa: um arquivo por teste (um teste não lê o que o outro gravou)
    monkeypatch.setenv("MAGI_CONDESSA_ESTADO_FILE", str(tmp_path / "condessa-atividade.json"))
    monkeypatch.setenv("MAGI_CLIQUES_ESTADO", str(tmp_path / "condessa-cliques.json"))  # o clique nela
    monkeypatch.setenv("MAGI_COMPANHIA_ESTADO", str(tmp_path / "companhia"))  # falas, teto, vínculo
    monkeypatch.setenv("MAGI_CONDESSA_VINCULO", str(tmp_path / "vinculo.json"))
    monkeypatch.setenv("MAGI_PROJETOS_DELE", str(tmp_path / "projetos-dele.txt"))
    monkeypatch.setenv("MAGI_PIKACHU_ESTADO", str(tmp_path / "pikachu.json"))  # habituação do Pikachu
    monkeypatch.setenv("MAGI_HUD_GRAFICOS", str(tmp_path / "hud-graficos.json"))  # os gráficos do HUD
    monkeypatch.setenv("MAGI_ENERGIA_ESTADO", str(tmp_path / "energia.json"))  # a conta da energia
    monkeypatch.setenv("MAGI_ENFEITES_NIVEIS", str(tmp_path / "enfeites-niveis.json"))  # os que crescem
    from wired import reactions

    for name in ("GENRES_FILE", "CLEANUP_FILE", "TASTE_FILE", "SEEN_FILE", "FAVORITES_FILE", "SPEECH_FILE"):
        monkeypatch.setattr(reactions, name, tmp_path / "reacoes" / name.lower())
    from wired.reacoes import atividade, registro

    monkeypatch.setattr(registro, "REGISTRO_FILE", tmp_path / "reacoes" / "reacoes.jsonl")
    monkeypatch.setattr(atividade, "ESTADO_FILE", tmp_path / "reacoes" / "atividade.json")
    from wired.reacoes import estado

    monkeypatch.setattr(estado, "ESTADO_FILE", tmp_path / "reacoes" / "condessa-estado.json")
    from wired.reacoes import sem_sentido

    monkeypatch.setattr(sem_sentido, "SEM_SENTIDO_FILE", tmp_path / "reacoes" / "sem-sentido.jsonl")
    from wired.reacoes import det_tempo

    monkeypatch.setattr(det_tempo, "GIT", lambda: None)  # nunca o git do repositório real
    monkeypatch.setattr(det_tempo, "_CACHE", {})
    from wired import santuario_clima

    def _sem_rede(*_a, **_k):
        raise AssertionError("teste não usa a rede (santuario_clima)")

    monkeypatch.setattr(santuario_clima, "_abrir_url", _sem_rede)
    from wired import overlay

    for name, rel in (
        ("CONFIG_FILE", "overlay.toml"),
        ("LOCK_FILE", "overlay.lock"),
        ("HUD_LOCK", "hud.lock"),
        ("REGISTRO_FILE", "reacoes-overlay.jsonl"),
        ("ATIVIDADE_FILE", "atividade-overlay.json"),
        ("POS_FILE", "overlay-pos.json"),
    ):
        monkeypatch.setattr(overlay, name, tmp_path / "overlay" / rel)
