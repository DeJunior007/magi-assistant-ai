/* magi-ocioso: avisa quando ninguém mexe no PC (frente C2 do specs/pc-leve-ayanami/PLANO.md).
 *
 * Uso: magi-ocioso [segundos]  (padrão 300)
 * Escreve uma linha por mudança em stdout: "ocioso" depois de N segundos sem teclado nem mouse,
 * "ativo" quando alguém volta a mexer. Usa o ext-idle-notify-v1 do compositor (KWin 6), versão 1:
 * os inibidores valem (vídeo tocando, jogo aberto), então nessas horas nunca fica ocioso.
 * Sem o protocolo, escreve "sem-suporte" e sai com 2. O HUD lê as linhas; nada de polling. */
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <unistd.h>
#include <wayland-client.h>
#include "ext-idle-notify-v1-client-protocol.h"

static struct wl_seat *seat;
static struct ext_idle_notifier_v1 *notifier;

static void global_add(void *data, struct wl_registry *reg, uint32_t name, const char *iface, uint32_t ver) {
    (void)data; (void)ver;
    if (strcmp(iface, wl_seat_interface.name) == 0 && seat == NULL)
        seat = wl_registry_bind(reg, name, &wl_seat_interface, 1);
    else if (strcmp(iface, ext_idle_notifier_v1_interface.name) == 0)
        notifier = wl_registry_bind(reg, name, &ext_idle_notifier_v1_interface, 1);
}

static void global_remove(void *data, struct wl_registry *reg, uint32_t name) {
    (void)data; (void)reg; (void)name;
}

static const struct wl_registry_listener reg_listener = { global_add, global_remove };

static void idled(void *data, struct ext_idle_notification_v1 *n) {
    (void)data; (void)n;
    puts("ocioso");
    fflush(stdout);
}

static void resumed(void *data, struct ext_idle_notification_v1 *n) {
    (void)data; (void)n;
    puts("ativo");
    fflush(stdout);
}

static const struct ext_idle_notification_v1_listener idle_listener = { idled, resumed };

int main(int argc, char **argv) {
    /* morre junto com o HUD que o abriu (sem isso, sobra uma cópia solta a cada HUD que fecha) */
    pid_t pai = getppid();
    prctl(PR_SET_PDEATHSIG, SIGTERM);
    if (getppid() != pai) return 0;  /* o HUD já tinha fechado antes do prctl */
    long segundos = argc > 1 ? strtol(argv[1], NULL, 10) : 300;
    if (segundos < 1) segundos = 1;
    struct wl_display *dpy = wl_display_connect(NULL);
    if (dpy == NULL) {
        puts("sem-wayland");
        return 2;
    }
    struct wl_registry *reg = wl_display_get_registry(dpy);
    wl_registry_add_listener(reg, &reg_listener, NULL);
    wl_display_roundtrip(dpy);
    if (seat == NULL || notifier == NULL) {
        puts("sem-suporte");
        return 2;
    }
    struct ext_idle_notification_v1 *n =
        ext_idle_notifier_v1_get_idle_notification(notifier, (uint32_t)(segundos * 1000), seat);
    ext_idle_notification_v1_add_listener(n, &idle_listener, NULL);
    puts("ativo");
    fflush(stdout);
    while (wl_display_dispatch(dpy) != -1) {
    }
    return 0;  /* o compositor fechou (fim da sessão) */
}
