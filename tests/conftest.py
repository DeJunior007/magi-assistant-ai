"""Vale para todos os testes: leitores em thread do HUD que chamam programas do sistema ficam
desligados (os testes de cada leitor injetam o subprocesso falso)."""

import os

for _var in ("MAGI_NO_VOLUME", "MAGI_NO_NOTIF", "MAGI_NO_EXTRAS", "MAGI_NO_STEAM"):
    os.environ.setdefault(_var, "1")

# o estado comum da Condessa (wired/condessa_estado.py) nunca vai para o ~/.local/state real
import tempfile  # noqa: E402

os.environ.setdefault("MAGI_CONDESSA_ESTADO_FILE",
                      os.path.join(tempfile.mkdtemp(prefix="magi-teste-"), "condessa-atividade.json"))
