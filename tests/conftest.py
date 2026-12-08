"""Vale para todos os testes: leitores em thread do HUD que chamam programas do sistema ficam
desligados (os testes de cada leitor injetam o subprocesso falso)."""

import os

for _var in ("MAGI_NO_VOLUME", "MAGI_NO_NOTIF", "MAGI_NO_EXTRAS", "MAGI_NO_STEAM"):
    os.environ.setdefault(_var, "1")

# o estado comum da Condessa (wired/condessa_estado.py) nunca vai para o ~/.local/state real
import tempfile  # noqa: E402

os.environ.setdefault("MAGI_CONDESSA_ESTADO_FILE",
                      os.path.join(tempfile.mkdtemp(prefix="magi-teste-"), "condessa-atividade.json"))

# o cache em disco da abertura do HUD (wired/cache_disco.py) nunca vai para o ~/.cache/magi real
os.environ.setdefault("MAGI_HUD_CACHE_DIR", os.path.join(tempfile.mkdtemp(prefix="magi-teste-cache-"), "hud"))

# a marca do disjuntor da luz na GPU (wired/santuario_gpu_vigia.py) nunca vai para o ~/.local/state real: um
# teste que esqueça a pasta dele cai aqui, numa pasta temporária
os.environ.setdefault("MAGI_HUD_LUZ_MARCA",
                      os.path.join(tempfile.mkdtemp(prefix="magi-teste-luz-"), "hud-luz-gpu.marca"))
