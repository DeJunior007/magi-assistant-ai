import importlib.util
import json
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "magi_tray", Path(__file__).resolve().parents[2] / "hud" / "magi_tray.py")
tray = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tray)


def test_rgb_ligado_le_settings(tmp_path):
    cfg = tmp_path / "settings.json"
    assert tray.rgb_ligado(cfg) is True            # sem arquivo: padrão do HUD
    cfg.write_text(json.dumps({"rgb_sync": False}))
    assert tray.rgb_ligado(cfg) is False
    cfg.write_text("lixo")
    assert tray.rgb_ligado(cfg) is True


def test_uma_instancia(tmp_path):
    lock = tmp_path / "tray.lock"
    primeira = tray.travar(lock)
    assert primeira is not None
    assert tray.travar(lock) is None
    primeira.close()
    assert tray.travar(lock) is not None
