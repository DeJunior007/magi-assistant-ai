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


def test_caminho_da_surda_igual_ao_do_satelite():
    from magi.satellite import surda

    for env in ({"XDG_RUNTIME_DIR": "/run/user/7"}, {"XDG_RUNTIME_DIR": ""}, {}):
        assert tray.caminho_surda(env) == surda.caminho(env)


def _controle(caminho):
    from PySide6.QtGui import QAction, QIcon, QPixmap
    from PySide6.QtWidgets import QSystemTrayIcon

    def icone(cor):
        p = QPixmap(8, 8)
        p.fill(cor)
        return QIcon(p)

    normal, mudo = icone("green"), icone("red")
    bandeja, acao = QSystemTrayIcon(normal), QAction("surda", checkable=True)
    return tray.ControleSurda(bandeja, acao, normal, mudo, caminho), bandeja, acao


def _vermelho(bandeja):
    return bandeja.icon().pixmap(8, 8).toImage().pixelColor(4, 4).red() > 200


def test_surda_pelo_menu_e_pelo_clique_do_meio(tmp_path):
    arq = tmp_path / "magi" / "surda"  # a pasta ainda não existe
    c, bandeja, acao = _controle(arq)
    assert not acao.isChecked() and not _vermelho(bandeja) and "ouvindo" in bandeja.toolTip()
    acao.trigger()
    assert arq.exists() and acao.isChecked() and _vermelho(bandeja) and "surda" in bandeja.toolTip()
    c.alternar()  # clique do meio
    assert not arq.exists() and not acao.isChecked() and not _vermelho(bandeja)


def test_surda_acompanha_mudanca_feita_pelo_atalho(tmp_path):
    from magi.satellite import surda

    arq = tmp_path / "magi" / "surda"
    c, bandeja, acao = _controle(arq)
    surda.aplicar("alternar", arq)
    c.atualizar()
    assert acao.isChecked() and _vermelho(bandeja)


def test_surda_que_nao_gravou_nao_finge(tmp_path):
    (tmp_path / "magi").write_text("é arquivo, não pasta")
    _, bandeja, acao = _controle(tmp_path / "magi" / "surda")
    acao.trigger()
    assert not acao.isChecked() and not _vermelho(bandeja) and "ouvindo" in bandeja.toolTip()
