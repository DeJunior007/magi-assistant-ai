#!/usr/bin/env bash
# Compila o magi-ocioso (precisa de gcc, wayland-scanner e os headers do wayland-client).
# Uso: build.sh [destino]  (padrão ~/.local/share/gamerhud/magi-ocioso)
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
DEST="${1:-$HOME/.local/share/gamerhud/magi-ocioso}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
wayland-scanner client-header "$AQUI/ext-idle-notify-v1.xml" "$TMP/ext-idle-notify-v1-client-protocol.h"
wayland-scanner private-code "$AQUI/ext-idle-notify-v1.xml" "$TMP/ext-idle-notify-v1-protocol.c"
gcc -O2 -Wall -Wextra -I"$TMP" -o "$TMP/magi-ocioso" "$AQUI/ocioso.c" "$TMP/ext-idle-notify-v1-protocol.c" \
    $(pkg-config --cflags --libs wayland-client)
install -D -m 755 "$TMP/magi-ocioso" "$DEST"
echo "magi-ocioso -> $DEST"
