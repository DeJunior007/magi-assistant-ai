#!/usr/bin/env python3
"""Vigia do MAGI Gamer: abre o HUD sozinho quando um jogo começa e fecha quando
ele termina (só se foi o vigia que abriu; se você fechar no meio do jogo, ele
não reabre até o próximo jogo).

O overlay da Condessa nunca fica ligado junto de um jogo: com jogo em andamento o
vigia derruba o processo (antes de abrir o HUD e de novo se alguém religar) e, se
derrubou, religa quando o jogo termina. O SIGTERM não é seco: o overlay sai com magia
(1,6 s) e só então fecha; o vigia abre o HUD na mesma volta (a capa do HUD não espera),
não manda outro SIGTERM a quem está saindo e só passado ``OVERLAY_SAIDA_S`` manda SIGKILL.
Para religar, espera o overlay velho acabar de sair.

Detecta jogos da Steam pelo processo `reaper SteamLaunch AppId=N`, o Minecraft pela
linha de comando do cliente (`java … --gameDir … --assetsDir …`) e qualquer outro jogo
pelo log em tempo real do MangoHud (o log `java_*` é do TLauncher quando não há cliente).
Config em ~/.config/gamerhud/settings.json: "auto_open" e "auto_close" (true/false).

Rede de segurança do papel de parede: no login e a cada RESCUE_S, se o HUD não está rodando
e alguma tela ficou presa num print de ~/.cache/gamerhud/stills/ (lido do appletsrc, só
leitura), chama `gamerhud.py --restore`, que devolve o plugin do Wallpaper Engine.
"""
import fcntl
import glob
import json
import os
import re
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
HUD = os.path.join(HERE, "gamerhud.py")
OVERLAY = os.path.join(HERE, "condessa_overlay.py")
CACHE = os.path.expanduser("~/.cache/gamerhud")
FPS_DIR = os.path.join(CACHE, "fps")
# MangoHud de apps flatpak (home só leitura no sandbox) — igual ao gamerhud.py
FLATPAK_FPS_GLOB = os.path.expanduser("~/.var/app/*/cache/gamerhud/fps")
SETTINGS = os.path.expanduser("~/.config/gamerhud/settings.json")
PLUGIN_QML = os.path.expanduser(
    "~/.local/share/plasma/wallpapers/com.github.catsout.wallpaperEngineKde/contents/ui/main.qml")
APPLETSRC = os.path.expanduser("~/.config/plasma-org.kde.plasma.desktop-appletsrc")
STILLS = os.path.join(CACHE, "stills")
IGNORE_APPIDS = {"228980"}   # Steamworks Common Redistributables (roda na instalação)
POLL_S = 2
GRACE_S = 15                 # espera depois do jogo fechar (cobre launchers que reiniciam)
RESCUE_S = 30                # intervalo da checagem de wallpaper preso
OVERLAY_SAIDA_S = 3.5        # o overlay sai com magia (1,6 s; prazo 2,4 s; thread 3,4 s); depois, SIGKILL


def settings():
    try:
        with open(SETTINGS) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def cmdlines():
    for e in os.scandir("/proc"):
        if e.name.isdigit():
            try:
                with open(f"/proc/{e.name}/cmdline", "rb") as f:
                    yield int(e.name), f.read()
            except OSError:
                continue


def hud_pid():
    for pid, raw in cmdlines():
        args = raw.split(b"\0")
        if len(args) >= 2 and args[1].endswith(b"gamerhud.py") and b"--" not in raw:
            return pid
    return None


_volta = None   # as linhas de comando desta volta do vigia; None = cada busca lê o /proc


def linhas():
    """As linhas de comando: as da volta em curso (``jogo_agora``) ou o /proc lido agora."""
    return cmdlines() if _volta is None else _volta


def jogo_agora():
    """O jogo aberto, ou None. Uma leitura só do /proc para todas as buscas (antes, uma por busca)."""
    global _volta
    _volta = list(cmdlines())
    try:
        return steam_game() or minecraft_game() or mango_game()
    finally:
        _volta = None


def steam_game():
    """`reaper SteamLaunch AppId=N -- jogo`: argumentos separados, não texto solto
    (um terminal com `grep SteamLaunch` não conta como jogo)."""
    for _pid, raw in linhas():
        if b"SteamLaunch" not in raw:
            continue
        args = raw.split(b"\0")
        if b"SteamLaunch" not in args:
            continue
        for a in args:
            m = re.fullmatch(rb"AppId=(\d+)", a)
            if m and m.group(1).decode() not in IGNORE_APPIDS:
                return f"steam:{m.group(1).decode()}"
    return None


def minecraft_game():
    """Cliente do Minecraft (vanilla, Forge, NeoForge, Fabric): `java` com `--gameDir` e
    `--assetsDir`; o TLauncher também é `java`, mas não leva esses argumentos."""
    for _pid, raw in linhas():
        if b"--assetsDir" not in raw:
            continue
        args = raw.split(b"\0")
        if os.path.basename(args[0]) == b"java" and b"--gameDir" in args and b"--assetsDir" in args:
            return "minecraft"
    return None


def mango_game():
    entries = []
    for folder in [FPS_DIR] + glob.glob(FLATPAK_FPS_GLOB):
        try:
            entries.extend(e for e in os.scandir(folder)
                           if e.name.endswith(".csv") and not e.name.endswith("_summary.csv"))
        except OSError:
            pass
    try:
        newest = max(entries, key=lambda e: e.stat().st_mtime, default=None)
    except OSError:
        return None
    if newest and newest.name.startswith("java_"):
        return None   # TLauncher (OpenGL) com o MangoHud herdado; o jogo vem do minecraft_game
    if newest and time.time() - newest.stat().st_mtime < 5:
        return "mango:" + re.sub(r"_\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}\.csv$", "", newest.name)
    return None


def overlay_pids():
    """`python3 …/condessa_overlay.py` sem argumentos (como o padrão do condessa-overlay)."""
    pids = []
    for pid, raw in cmdlines():
        args = raw.rstrip(b"\0").split(b"\0")
        if (len(args) == 2 and os.path.basename(args[0]).startswith(b"python3")
                and args[1].endswith(b"/condessa_overlay.py")):
            pids.append(pid)
    return pids


def kill_overlay(saindo=None, agora=None):
    """SIGTERM no overlay da Condessa, que sai com magia e fecha sozinho. ``saindo`` ({pid: prazo}) guarda
    quem já recebeu: não manda de novo e, passado o prazo (``OVERLAY_SAIDA_S``), SIGKILL. True se havia
    algum rodando (saindo ou não)."""
    saindo = {} if saindo is None else saindo
    agora = time.monotonic() if agora is None else agora
    pids = overlay_pids()
    for pid in list(saindo):
        if pid not in pids:
            del saindo[pid]   # já saiu
    for pid in pids:
        sinal = None
        if pid not in saindo:
            sinal, saindo[pid] = signal.SIGTERM, agora + OVERLAY_SAIDA_S
        elif agora >= saindo[pid]:
            sinal = signal.SIGKILL   # travou na saída
        if sinal is not None:
            try:
                os.kill(pid, sinal)
            except OSError:
                pass
    return bool(pids)


def wait_overlay_gone(timeout=OVERLAY_SAIDA_S, step=0.1, sleep=time.sleep, clock=time.monotonic):
    """Espera o overlay que está saindo (a magia dele) fechar; passado ``timeout``, SIGKILL. True se não
    sobrou nenhum."""
    fim = clock() + timeout
    while overlay_pids():
        if clock() >= fim:
            for pid in overlay_pids():
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass
            sleep(step)
            return not overlay_pids()
        sleep(step)
    return True


def start_overlay():
    if overlay_pids() and not wait_overlay_gone():   # o velho ainda saindo: espera ele fechar
        return
    try:
        subprocess.Popen(["python3", OVERLAY], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def stuck_stills(path=None):
    """Containments do Plasma em org.kde.image com a imagem dentro de ~/.cache/gamerhud/stills/."""
    plugin, image, sec = {}, {}, []
    try:
        with open(path or APPLETSRC, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError:
        return []
    for line in lines:
        line = line.strip()
        if line.startswith("["):
            sec = re.findall(r"\[([^\]]*)\]", line)
            continue
        if len(sec) < 2 or sec[0] != "Containments" or "=" not in line:
            continue
        key, _, val = line.partition("=")
        if len(sec) == 2 and key == "wallpaperplugin":
            plugin[sec[1]] = val
        elif sec[2:] == ["Wallpaper", "org.kde.image", "General"] and key == "Image":
            image[sec[1]] = val
    return sorted(c for c, p in plugin.items() if p == "org.kde.image" and STILLS in image.get(c, ""))


def rescue_wallpaper():
    """HUD fechado + tela presa num print = restaura. True se chamou o --restore."""
    if hud_pid() is not None or not stuck_stills():
        return False
    try:
        subprocess.run(["python3", HUD, "--restore"], timeout=60,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        pass
    return True


def ensure_plugin_patch():
    """O plugin do Wallpaper Engine pausa 5 s toda vez que carrega uma cena; deixa em 0,5 s.
    Reaplica se uma atualização do plugin desfizer (vale a partir do próximo login)."""
    try:
        with open(PLUGIN_QML) as f:
            src = f.read()
    except OSError:
        return
    new, n = re.subn(r"(id: playTimer\s*\n\s*running: false\s*\n\s*repeat: false\s*\n\s*interval: )5000",
                     r"\g<1>500", src)
    if n:
        with open(PLUGIN_QML, "w") as f:
            f.write(new)


def main():
    os.makedirs(CACHE, exist_ok=True)
    lock = open(os.path.join(CACHE, "watch.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit(0)   # já tem um vigia rodando
    ensure_plugin_patch()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))

    current = None        # jogo em andamento
    gone_since = None
    child = None          # HUD que o vigia abriu
    overlay_down = False  # o vigia derrubou o overlay neste jogo: religa no fim
    saindo = {}           # overlays que receberam SIGTERM e estão saindo com magia: {pid: prazo}
    next_rescue = 0.0     # 0 = já no login
    while True:
        if child and child.poll() is not None:
            child = None  # HUD fechou (pelo usuário ou por nós)
            next_rescue = 0.0
        if time.monotonic() >= next_rescue:
            rescue_wallpaper()
            next_rescue = time.monotonic() + RESCUE_S
        cfg = settings()
        game = jogo_agora()
        if game:
            gone_since = None
            if kill_overlay(saindo):   # SIGTERM: a magia dele roda junto da capa do HUD, que abre já
                overlay_down = True
            if game != current:
                current = game
                if cfg.get("auto_open", True) and hud_pid() is None:
                    child = subprocess.Popen(["python3", HUD], start_new_session=True,
                                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif current:
            gone_since = gone_since or time.monotonic()
            if time.monotonic() - gone_since >= GRACE_S:
                current = gone_since = None
                if child and cfg.get("auto_close", True):
                    child.terminate()   # SIGTERM: o HUD restaura o wallpaper ao sair
                    try:
                        child.wait(10)
                    except subprocess.TimeoutExpired:
                        pass
                    child = None
                if overlay_down:
                    overlay_down = False
                    start_overlay()
        time.sleep(POLL_S)


if __name__ == "__main__":
    main()
