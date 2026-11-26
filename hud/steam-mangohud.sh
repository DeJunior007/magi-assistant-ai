#!/bin/bash
# Abre a Steam com o MangoHud (overlay invisível) pré-carregado: todo jogo que a
# Steam iniciar herda, inclusive OpenGL nativo, sem opção de inicialização por jogo.
# A interface da Steam (steam/steamwebhelper) fica na lista de exclusões do MangoHud.
#
# Pré-carrega libMangoHud_opengl.so, não o libMangoHud_shim.so do wrapper `mangohud`:
# a Steam põe o gameoverlayrenderer.so depois do que herdou, e shim + overlay (a partir
# da Steam de 13/10/2026) trava o lançamento do jogo a 100% de CPU dentro do dlopen do
# overlay. Proton/Vulkan pegam o FPS pela camada Vulkan, que só precisa de MANGOHUD=1.
MANGOHUD_LIB='/usr/$LIB/mangohud/libMangoHud_opengl.so'

preload=
IFS=: read -ra libs <<< "${LD_PRELOAD-}"
for lib in "${libs[@]}"; do
    case "$lib" in
        ''|*/mangohud/libMangoHud*) ;;
        *) preload="${preload:+$preload:}$lib" ;;
    esac
done

export MANGOHUD=1
export LD_PRELOAD="${preload:+$preload:}$MANGOHUD_LIB"
exec /usr/bin/steam "$@"
