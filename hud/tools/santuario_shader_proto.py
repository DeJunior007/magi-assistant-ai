"""PROTÓTIPO da luz do santuário na GPU (aprovação de 2026-12-02): nada do HUD usa este arquivo.

    .venv/bin/python hud/tools/santuario_profundidade.py MAPAS     # antes: gera o mapa de profundidade
    nice -n 19 .venv/bin/python hud/tools/santuario_shader_proto.py MAPAS PASTA [--estilo pixel|suave|ambos]
        [--hora noite] [--medir SEGUNDOS] [--fps 10,20,30]

Pinta o quarto de hoje (céu, ambiente, a Condessa e a gata) fora da tela, em OpenGL 3.3, em cinco passes:

1. **cena**: cada ponto anda com a câmera conforme a profundidade (``mapa-profundidade.png``). O plano dos
pés dela
   fica parado, o que está na frente vai para um lado e o fundo para o outro;
   o que aparece atrás das silhuetas vem
   de ``mapa-atras.png`` (nunca um buraco). O céu sai um pouco fora de foco;
2. **luz**: multiplica a arte (1 = a arte de hoje;
a luz pintada não é escurecida de novo). Lanternas com sombra em
   relevo, luz de fora entrando pelos vãos, contorno de luz nas silhuetas, sombras dela e da gata deitadas
   no piso,
   piso molhado, névoa por distância. Nela e nos pets há um piso de luz: continuam legíveis à noite;
3. **brilho** (bloom) e os raios da lua ou do sol, em 1/4 do tamanho; 4. **borrão**;
5. **fim**: cor, chuva e poeira.

``pixel``: luz presa à célula da arte, em degraus. ``suave``: contínua. ``--medir`` lê em
``/proc/self/fdinfo`` o
tempo de GPU e a VRAM **deste processo**. Tetos do Pedro: 2% de GPU e 400 MB. Pare se houver jogo aberto.
"""

from __future__ import annotations

import argparse
import glob
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

HUD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HUD))

from PySide6.QtCore import QSize, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QGuiApplication,
    QImage,
    QOffscreenSurface,
    QOpenGLContext,
    QPainter,
    QSurfaceFormat,
    QVector2D,
    QVector3D,
    QVector4D,
)
from PySide6.QtOpenGL import (  # noqa: E402
    QOpenGLFramebufferObject,
    QOpenGLFramebufferObjectFormat,
    QOpenGLShader,
    QOpenGLShaderProgram,
    QOpenGLTexture,
    QOpenGLVertexArrayObject,
)
from wired import santuario  # noqa: E402
from wired import santuario_pontos as sp  # noqa: E402

REC = (690, 150, 1420, 870)  # o quarto visível (px QHD)
MARGEM = 48  # as texturas têm isto a mais de cada lado (igual ao ``santuario_profundidade``)
TEX = (REC[0] - MARGEM, REC[1] - MARGEM, REC[2] + 2 * MARGEM, REC[3] + 2 * MARGEM)
W, H = REC[2], REC[3]
TETO_GPU, TETO_VRAM_MB = 2.0, 400.0
CAM = (34.0, 10.0)  # px entre o céu e a frente, nos extremos da câmera (hoje: 8 e 5 entre o céu e o quarto)
RGBA = QImage.Format.Format_RGBA8888

VS = """#version 330 core
out vec2 uv;
void main() {
    vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    uv = p;
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}"""

#: o passe final recebe os 18 grãos de poeira prontos do vértice: uma conta por quadro, não por pixel
VS_FIM = """#version 330 core
out vec2 uv; flat out vec4 po[9];
uniform vec2 tam, cam; uniform float t;
float ruido(vec2 p) {
    p = fract(p * vec2(0.1031, 0.1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x);
}
vec2 grao(float k) {
    float z = floor(mod(k, 3.0));
    return vec2(ruido(vec2(k, 1.0)) * tam.x + 26.0 * sin(t * 0.3 + k),
                fract(ruido(vec2(k, 2.0)) - t * 0.012 * (1.0 + z)) * tam.y) + cam * (z - 1.0) * 0.5;
}
void main() {
    vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    uv = p;
    for (int i = 0; i < 9; i++) po[i] = vec4(grao(float(i * 2)), grao(float(i * 2 + 1)));
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}"""

#: as coordenadas são px do recorte, com y para baixo (a textura guarda a 1ª linha em v = 0)
COMUM = """#version 330 core
in vec2 uv; out vec4 col;
uniform vec2 tam;
const float PIVO = 0.71875;   // 23/32: a profundidade dos pés dela, que não sai do lugar
const float DELA = 0.7255;    // o alfa que marca "é ela ou um pet" na cena (185/255)
const float M = 48.0;
const float SOLA = 4.0;       // a sola mais alta fica estes px acima do ponto dos pés
float ruido(vec2 p) { p = fract(p * vec2(0.1031, 0.1030)); p += dot(p, p.yx + 33.33);
return fract((p.x + p.y) * p.x); }
float vnoise(vec2 p) {
    vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(ruido(i), ruido(i + vec2(1, 0)), f.x),
               mix(ruido(i + vec2(0, 1)), ruido(i + vec2(1, 1)), f.x), f.y);
}
"""

#: 1: a cena deslocada pela profundidade. rgb = cor, a = profundidade (0 longe, 1 perto)
CENA = (
    COMUM
    + """
uniform sampler2D ceu, amb, prof, atras, ela;
uniform vec2 cam;        // px entre o céu e a frente
uniform float foco, pixel;
uniform vec3 topo, horizonte, predio, disco, janela;
uniform float mistura;   // quanto o céu da noite vira o da hora
uniform vec2 sol;
uniform float raio_sol;  // > 0: some a lua da arte e entra um sol redondo, que cabe inteiro no vão
vec4 ceu_px(vec2 q) { return texture(ceu, (q + M) / (tam + 2.0 * M)); }
vec3 ceu_em(vec2 p) {
    vec2 q = p + cam * PIVO;
    vec4 s = vec4(0.0);
    if (pixel > 0.5) q = (floor(q / 3.0) + 0.5) * 3.0;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++)
        s += ceu_px(q + vec2(x, y) * foco) * (x == 0 && y == 0 ? 4.0 : (x * y == 0 ? 2.0 : 1.0));
    s /= 16.0;
    if (mistura <= 0.0) return s.rgb;
    float r = s.a * 4.0;  // o brilho contra o céu liso daquela linha: prédio < 1 < lua e nuvem
    float ds = length(q - sol);
    if (raio_sol > 0.0) r = mix(1.0, r, smoothstep(210.0, 300.0, ds));
    float v = smoothstep(0.0, 700.0, p.y);
    vec3 c = mix(topo, horizonte, v);
    c = mix(c, mix(predio, horizonte, 0.30), smoothstep(0.97, 0.66, r) * smoothstep(340.0, 400.0, p.y));
    c = mix(c, mix(horizonte, disco, 0.35), smoothstep(1.15, 1.6, r) * 0.6);
    c = mix(c, disco, smoothstep(2.5, 3.1, r));
    if (raio_sol > 0.0) {  // o clarão, em anéis, e o disco
        c = mix(c, disco, 0.62 * exp(-pow(max(ds - raio_sol, 0.0) / 95.0, 1.15)));
        c = mix(c, disco * 1.04, smoothstep(raio_sol + 1.5, raio_sol - 1.5, ds));
    }
    c = mix(c, janela, smoothstep(0.12, 0.30, s.r - s.g) * smoothstep(340.0, 400.0, p.y));
    return mix(s.rgb, c, mistura);
}
void main() {
    vec2 p = uv * tam, tt = tam + 2.0 * M;
    vec3 c = vec3(0.0); float d = 0.0;
    // do mais perto para o mais longe, nos 32 degraus do mapa: a primeira superfície que cai neste ponto
    // ganha
    vec2 q, antes = vec2(0.0), reserva = vec2(0.0); float rd = 0.0, erro = 1.0; int achou = 0;
    for (int i = 29; i >= 12 && achou == 0; i--) {
        float nivel = float(i) / 32.0;
        q = p - cam * (nivel - PIVO);
        vec2 pr = texture(prof, (q + M) / tt).rg;
        bool cruzou = antes.x > 0.0 && antes.x < nivel + 0.0313 && pr.r > nivel && abs(pr.r - antes.x) < 0.06;
        if (abs(pr.r - nivel) < 0.019 || cruzou) {
            vec2 q2 = p - cam * (pr.r - PIVO);  // piso e paredes inclinadas: o valor exato
            if (abs(texture(prof, (q2 + M) / tt).r - pr.r) < 0.02) q = q2;
            d = pr.r; achou = 1;
        } else if (pr.r > nivel && pr.g > 0.1) {  // atrás da silhueta que andou
            float f = abs(pr.g - nivel);
            if (f < 0.019) { d = pr.g; achou = 2; }
            else if (f < erro) { erro = f; reserva = q; rd = pr.g; }
        }
        antes = pr;
    }
    if (achou == 0 && erro < 0.07) { q = reserva; d = rd; achou = 2; }  // entre dois degraus: o mais perto
    if (achou == 1) { vec4 a = texture(amb, (q + M) / tt); c = a.rgb / max(a.a, 0.01); }
    if (achou == 2) c = texture(atras, (q + M) / tt).rgb;
    if (d < 0.1) { c = ceu_em(p); d = 0.0; }
    vec4 e = texture(ela, (p + M) / tt);
    // a sombra pintada dos itens é translúcida
    if (e.a > 0.0 && d < 0.79) { c = e.rgb + c * (1.0 - e.a); if (e.a > 0.85) d = DELA; }
    col = vec4(c, d);
}"""
)

#: 2: luz, sombra, névoa e reflexo
LUZ = (
    COMUM
    + """
uniform sampler2D cena, ela, pintada, prof;
uniform vec3 amb_cor, amb_ela, amb_piso, sol_cor, lamp_cor, nevoa_cor, base;
uniform vec4 lamp[6];    // x, y, raio, força
uniform vec4 ator[2];    // x do pé, y do pé, meia largura, inclinação da sombra
uniform vec2 sol;        // px
uniform float t, pixel, molhado, nevoa, deslav, frestas, contorno, min_ela, vidro, ceu_k;
const vec3 L3 = vec3(0.299, 0.587, 0.114);
float prof_em(vec2 p) { return texture(cena, p / tam).a; }
// a profundidade do cenário: ela e os pets não fazem relevo (a sombra deles é a do piso, lá embaixo)
float movel(vec2 p) { float d = prof_em(p); return abs(d - DELA) < 0.002 ? 0.0 : d; }
float lum(vec3 c) { return dot(c, L3); }
float degrau(float v, float n) { return pixel > 0.5 ? floor(v * n + 0.5) / n : v; }
float ela_em(vec2 q) { return texture(ela, (q + M) / (tam + 2.0 * M)).a; }
void main() {
    vec2 p = uv * tam;
    vec4 s = texture(cena, uv);
    vec3 cor = s.rgb; float d = s.a;
    bool dela = abs(d - DELA) < 0.002 && ela_em(p) > 0.85;
    if (d < 0.2) {  // o céu já vem na cor da hora: só a névoa, mais densa rente ao chão da cidade
        vec2 c = pixel > 0.5 ? (floor(p / 5.0) + 0.5) * 5.0 : p;
        float nv = nevoa * (0.15 + 0.85 * smoothstep(470.0, 760.0, c.y) * step(400.0, c.y));
        nv *= 0.65 + 0.35 * vnoise(c / vec2(170.0, 46.0) + vec2(t * 0.05, 0.0));
        cor = mix(cor, nevoa_cor, clamp(degrau(nv, 14.0), 0.0, 0.8));
        col = vec4(cor * mix(ceu_k, 1.0, smoothstep(0.52, 0.80, lum(cor))), d);  // a lua não apaga
        return;
    }
    float cel = dela ? 4.0 / 3.0 : 2.0;  // a grade da arte: 4/3 px nela, 2 px no cenário
    vec2 c = pixel > 0.5 ? (floor(p / cel) + 0.5) * cel : p;  // onde a luz é medida
    float mat = dela ? 0.0 : texture(prof, (p + M) / (tam + 2.0 * M)).b;
    bool piso = mat > 0.9 && d < 0.88 && d != DELA;
    // a luz pintada na arte: tirada em parte quando a hora não é a noite da arte
    vec3 pt = max(texture(pintada, (c + M) / (tam + 2.0 * M)).rgb, 0.04);
    bool aceso = abs(mat - 0.5) < 0.1;  // vidro de lanterna ou tela
    if (!dela && !aceso) cor *= mix(vec3(1.0), clamp(base / pt, 0.62, 2.0), deslav);
    // a normal: nela, o volume da silhueta; no cenário, o relevo do desenho
    vec2 g = vec2(0.0);
    if (dela) {
        for (int i = 0; i < 4; i++) {
            float r = 3.0 + float(i) * 5.0;
            g += vec2(ela_em(c - vec2(r, 0)) - ela_em(c + vec2(r, 0)), ela_em(c - vec2(0, r)) - ela_em(c
                + vec2(0, r)));
        }
        g *= 0.30;
    } else {
        float e = 2.5;
        g = vec2(lum(texture(cena, (c - vec2(e, 0)) / tam).rgb) - lum(texture(cena, (c + vec2(e,
            0)) / tam).rgb),
                 lum(texture(cena, (c - vec2(0, e)) / tam).rgb) - lum(texture(cena, (c + vec2(0,
                     e)) / tam).rgb)) * -0.8;
    }
    vec3 n = normalize(vec3(-g, 1.0));
    if (piso) n = normalize(vec3(-g.x, -0.75, 0.65));

    vec3 luz = dela ? amb_ela : (piso ? amb_piso : amb_cor);
    // perto da câmera menos luz do quarto (a moldura escura), no fundo a cor de fora
    luz *= mix(1.0, 0.78, smoothstep(0.82, 0.91, d) * (piso ? 0.3 : 1.0));
    if (!dela) luz = mix(luz, luz * (0.72 + 0.5 * sol_cor), smoothstep(0.62, 0.42, d) * (piso ? 0.2 : 0.45));
    for (int i = 0; i < 6; i++) {
        vec2 v = lamp[i].xy - c;
        float r = length(v) / lamp[i].z;
        if (r > 1.0 || lamp[i].w <= 0.0) continue;
        float f = (1.0 - r) * (1.0 - r) * lamp[i].w;
        float nl = clamp(dot(n, normalize(vec3(v / lamp[i].z, 0.40))), 0.0, 1.0);
        float sb = 0.0;  // a sombra em relevo: o que está mais perto da câmera tampa o que está atrás
        vec2 dir = v / max(length(v), 1.0);
        if (!dela) for (int k = 1; k <= 5; k++) {
            float q = movel(c + dir * float(k) * 6.0);
            sb = max(sb, step(d + 0.035 * float(k) + 0.03, q) * (1.0 - float(k) * 0.12) * step(q, 0.84));
        }
        luz += lamp_cor * degrau(f * (0.30 + 0.70 * nl) * (1.0 - 0.75 * sb), 12.0);
    }
    // a luz de fora (lua, sol ou céu nublado)
    vec2 vs = normalize(sol - c);
    luz += sol_cor * degrau(clamp(dot(n, normalize(vec3(vs, 0.5))), 0.0, 1.0) * 0.30, 10.0);
    // contato e sombra projetada no que está atrás (mais comprida quanto maior a distância entre os dois)
    if (!dela) {
        float ac = 0.0;
        for (int i = 1; i <= 4; i++) {
            float k = float(i) * 5.0;
            ac += step(d + 0.02 * float(i) + 0.02, movel(c + vec2(-0.45 * k, -k)));
            ac += 0.5 * step(d + 0.05, movel(c + vec2(k * 0.8, 0.0)));
        }
        luz *= 1.0 - degrau(min(0.085 * ac, 0.42), 12.0);
    }
    if (piso) {
        if (frestas > 0.0) {  // a luz de fora cai no piso pelos vãos do guarda-corpo, abrindo em leque
            float k = (c.y - 775.0) / 80.0;
            float x = c.x - (c.x - sol.x) * k * 0.16;
            float vao = smoothstep(0.16, 0.26, abs(fract((x - 284.0) / 55.6) - 0.5) * -1.0 + 0.5);
            float poste = smoothstep(26.0, 34.0, abs(x - 820.0)) * smoothstep(240.0, 262.0, x)
                * smoothstep(960.0, 930.0, x);
            luz += sol_cor * degrau(vao * poste * frestas * (1.0 - 0.75 * k), 8.0);
        }
        float som = 0.0;  // ela e a gata: a sombra vem para a frente, longe da lanterna que está atrás
        for (int i = 0; i < 2; i++) {
            if (ator[i].z <= 0.0) continue;
            // a sombra deitada nasce na sola mais alta e clareia e amolece com a distância
            float dy = c.y - (ator[i].y - SOLA);
            vec2 q = vec2(c.x - ator[i].w * dy, ator[i].y - SOLA - dy * 4.6);
            if (dy > -1.0 && abs(q.x - ator[i].x) < ator[i].z + 12.0) {
                float a = 0.0, l = 0.6 + dy * 0.16;
                for (int y = -1; y <= 1; y++) for (int x = -2; x <= 2; x++) {
                    vec2 o = q + vec2(float(x) * l, float(y) * (2.0 + dy * 0.25));
                    // só a dona da sombra: a vizinha tem a dela
                    if (abs(o.x - ator[i].x) < ator[i].z) a += step(0.85, ela_em(o));
                }
                a /= 15.0;
                if (pixel > 0.5) a = step(0.5, a);  // contorno limpo, sem fiapo
                som = max(som, 0.52 * a * mix(1.0, 0.35, clamp(dy / 28.0, 0.0, 1.0)));
            }
            vec2 pe = (c - ator[i].xy + vec2(0.0, 1.0)) / vec2(ator[i].z * 0.55, 8.0);
            som = max(som, 0.27 * exp(-dot(pe, pe)));  // o escurinho que junta os dois pés
            // o contato: colado na sola e nas patas, some em poucos px
            for (int k = 0; k < 6; k++) for (int x = -1; x <= 1; x++) {
                vec2 o = c + vec2(float(x) * (1.0 + float(k) * 1.4), -1.0 - float(k) * 1.2);
                if (o.y > ator[i].y - 9.0 && abs(o.x - ator[i].x) < ator[i].z)
                    som = max(som, (0.64 - 0.085 * float(k)) * step(0.85, ela_em(o)));
            }
        }
        luz *= 1.0 - degrau(som, 16.0);
    }
    // contorno de luz: a borda que dá para o céu (e a dela, do lado da lanterna mais perto)
    float rim = 0.0;
    if (dela) {
        vec2 l = vec2(0.0); float peso = 0.0;
        for (int i = 0; i < 6; i++) {
            vec2 v = lamp[i].xy - c; float f = max(0.0, 1.0 - length(v) / 420.0) * lamp[i].w;
            l += normalize(v) * f; peso += f;
        }
        vec2 a = l / max(length(l), 0.001);
        float borda = 1.0 - ela_em(p + a * 3.0);
        luz = max(luz, vec3(min_ela) * mix(vec3(1.0), amb_ela / max(lum(amb_ela), 0.1), 0.8));
        cor *= luz;
        cor += (lamp_cor * borda * min(peso, 1.0) * 0.42 + sol_cor * (1.0 - ela_em(p + vec2(0.0, -3.0)))
            * 0.22) * (cor + 0.12);
    } else {
        vec2 a = normalize(sol - c) * 3.5;
        // só onde a peça é grossa: corrente e folha fina não viram traço branco
        rim = step(prof_em(p + a), 0.2) * step(0.2, prof_em(p - a * 1.6))
            + 0.5 * step(prof_em(p + vec2(0.0, -3.5)), 0.2) * step(0.2, prof_em(p + vec2(0.0, 6.0)));
        cor *= aceso ? vec3(vidro) : luz;
        cor += sol_cor * min(rim, 1.0) * contorno * (cor + 0.10);
    }
    if (piso && molhado > 0.0) {  // o piso espelha o que está em pé nele e as lanternas
        float o = floor(sin(floor(p.y / 4.0) * 1.1 + t * 2.0) * 1.4 + 0.5) * 2.0;
        vec4 e = texture(cena, vec2(p.x + o, 2.0 * 775.0 - p.y - 2.0) / tam);
        if (abs(e.a - DELA) < 0.002)  // ela tem o reflexo dela, mais embaixo: aqui vai o fundo do lado
            e = texture(cena, vec2(p.x - 135.0, 2.0 * 775.0 - p.y - 2.0) / tam);
        vec3 r = e.rgb * (amb_cor * 0.7 + 0.35);
        for (int i = 0; i < 2; i++) {
            vec2 q = vec2(p.x + o, 2.0 * (ator[i].y - SOLA) - p.y);
            if (ator[i].z > 0.0 && p.y > ator[i].y - SOLA && abs(q.x - ator[i].x) < ator[i].z && ela_em(q) >
            0.85)
                r = texture(cena, q / tam).rgb * 0.9;
        }
        for (int i = 2; i < 6; i++)
            r += lamp_cor * lamp[i].w * 0.9 * exp(-abs(c.x + o * 2.0 - lamp[i].x) / 15.0) * (1.0 - 0.5
                * (c.y - 775.0) / 80.0);
        float poca = smoothstep(0.40, 0.56, vnoise(c / vec2(85.0, 20.0) + 3.0));
        // anéis das gotas que entram pela beirada
        vec2 cz = floor(c / vec2(64.0, 16.0)); float h = ruido(cz + floor(t * 0.9 + ruido(cz)));
        vec2 rr = (fract(c / vec2(64.0, 16.0)) - 0.5) * vec2(4.0, 1.0) * vec2(1.0, 2.6);
        float an = fract(t * 0.9 + ruido(cz));
        float anel = smoothstep(0.16, 0.0, abs(length(rr) - an * 1.3)) * (1.0 - an) * step(0.55, h);
        cor = mix(cor, r, degrau(poca * 0.72 + 0.10, 8.0) * molhado) + anel * poca * molhado * 0.16;
    }
    // a névoa por distância dentro do quarto
    float nv = nevoa * pow(clamp(1.0 - d, 0.0, 1.0), 1.8) * (0.75 + 0.5 * vnoise(c / vec2(150.0,
        60.0) - vec2(t * 0.04, 0.0)));
    if (!dela) cor = mix(cor, nevoa_cor, clamp(degrau(nv, 16.0), 0.0, 0.6));
    col = vec4(cor, d);
}"""
)

#: 3: o que brilha (1/4 do tamanho), mais os raios da lua ou do sol
BRILHO = (
    COMUM
    + """
uniform sampler2D cena;
uniform vec2 sol; uniform float raios, t, limiar; uniform vec3 raio_cor;
void main() {
    vec2 p = uv * tam;
    vec4 s = texture(cena, uv);
    float l = max(s.r, max(s.g, s.b));
    vec3 c = s.rgb * smoothstep(limiar, limiar + 0.30, l) * (s.a < 0.2 ? 0.35 : 1.0);
    float r = 0.0;
    vec2 passo = (sol - p) / 20.0, q = p;
    for (int i = 0; i < 20; i++) {  // a luz só atravessa o que é céu
        r += step(texture(cena, clamp(q / tam, 0.0, 1.0)).a, 0.2) * (1.0 - float(i) / 26.0);
        q += passo;
    }
    float feixe = 0.45 + 0.55 * vnoise(vec2(atan(p.y - sol.y, p.x - sol.x) * 13.0, t * 0.12));
    c += raio_cor * pow(r / 13.0, 2.0) * feixe * raios * exp(-length(p - sol) / 620.0);
    col = vec4(c, 1.0);
}"""
)

BORRA = (
    COMUM
    + """
uniform sampler2D src; uniform vec2 dir;
void main() {
    vec3 s = texture(src, uv).rgb * 0.227;
    s += (texture(src, uv + dir * 1.385).rgb + texture(src, uv - dir * 1.385).rgb) * 0.316;
    s += (texture(src, uv + dir * 3.231).rgb + texture(src, uv - dir * 3.231).rgb) * 0.070;
    col = vec4(s, 1.0);
}"""
)

#: 4: soma o brilho, a chuva e a poeira, e faz a cor
FIM = (
    COMUM
    + """
uniform sampler2D cena, brilho;
flat in vec4 po[9];
uniform float pixel, forca, t, chuva, poeira;
uniform vec2 cam;
uniform vec3 tom;
float gotas(vec2 p, float larg, float alt, float vel) {
    p.x += p.y * 0.10;
    float c = floor(p.x / larg);
    float y = p.y / alt + t * vel * (0.85 + 0.3 * ruido(vec2(c, 7.0))) * -1.0 + ruido(vec2(c, 1.0)) * 9.0;
    float k = ruido(vec2(c, floor(y)));
    return step(0.72, k) * step(fract(p.x / larg), 0.5) * smoothstep(0.0, 0.35, fract(y)) * step(fract(y),
        0.38);
}
void main() {
    vec2 p = uv * tam;
    vec2 b = pixel > 0.5 ? (floor(p / 2.0) + 0.5) * 2.0 / tam : uv;
    vec3 g = texture(brilho, b).rgb * forca;
    if (pixel > 0.5) g = floor(g * 22.0 + 0.5) / 22.0;
    vec4 s = texture(cena, uv);
    vec3 c = 1.0 - (1.0 - clamp(s.rgb, 0.0, 1.0)) * (1.0 - clamp(g, 0.0, 1.0));
    if (chuva > 0.0 && s.a < 0.2) {  // só do lado de fora, em duas distâncias
        vec2 q = pixel > 0.5 ? (floor(p / 3.0) + 0.5) * 3.0 : p;
        c += vec3(0.55, 0.62, 0.85) * chuva * (gotas(q + cam * 0.5, 6.0, 110.0, 5.0) * 0.16 + gotas(q
            + cam * 0.3, 14.0, 190.0, 6.5) * 0.30);
    }
    if (poeira > 0.0) for (int i = 0; i < 18; i++) {  // poeira nos raios, três distâncias
        float z = float(i % 3);
        vec2 q = i % 2 == 0 ? po[i / 2].xy : po[i / 2].zw;
        vec2 dd = abs(floor(p / (2.0 + z)) - floor(q / (2.0 + z)));
        if (max(dd.x, dd.y) < 1.0) c += (dot(g, vec3(1.0)) + 0.01) * poeira;
    }
    c *= tom;
    c = mix(vec3(dot(c, vec3(0.299, 0.587, 0.114))), c, 1.06);
    vec2 v = uv - 0.5;
    c *= 1.0 - dot(v, v) * 0.30;
    col = vec4(clamp(c, 0.0, 1.0), 1.0);
}"""
)

#: hora → cores e forças. ``amb`` 1 = a arte de hoje; ``deslav``: quanto da luz pintada sai antes
HORAS = {
    "dia": dict(
        mistura=1.0,
        topo=(0.30, 0.55, 0.90),
        horizonte=(0.80, 0.90, 0.96),
        predio=(0.47, 0.60, 0.76),
        disco=(1.0, 0.99, 0.93),
        janela=(0.80, 0.92, 1.0),
        amb=(1.32, 1.72, 1.12),
        ela=(1.06, 1.06, 1.0),
        piso=(1.30, 1.50, 1.05),
        sol=(1.0, 0.94, 0.76),
        lamp=(1.0, 0.66, 0.36),
        forca=0.0,
        deslav=0.62,
        nevoa=0.16,
        ncor=(0.80, 0.88, 0.96),
        raios=0.30,
        frestas=0.62,
        contorno=0.50,
        molhado=0.0,
        chuva=0.0,
        tom=(1.02, 1.0, 0.97),
        brilho=0.55,
        limiar=0.95,
        min_ela=1.0,
        vidro=0.86,
        poeira=0.35,
        raio_sol=40.0,
        sol_em=(786, 67),
    ),
    "tarde": dict(
        mistura=1.0,
        topo=(0.36, 0.28, 0.58),
        horizonte=(1.0, 0.62, 0.42),
        predio=(0.46, 0.28, 0.46),
        disco=(1.0, 0.86, 0.58),
        janela=(1.0, 0.82, 0.48),
        amb=(1.12, 0.96, 0.78),
        ela=(1.04, 0.90, 0.80),
        piso=(1.12, 0.98, 0.76),
        sol=(1.0, 0.56, 0.30),
        lamp=(1.0, 0.60, 0.28),
        forca=0.50,
        deslav=0.35,
        nevoa=0.26,
        ncor=(0.96, 0.58, 0.46),
        raios=0.62,
        frestas=0.80,
        contorno=0.95,
        molhado=0.0,
        chuva=0.0,
        tom=(1.04, 0.99, 0.94),
        brilho=0.75,
        limiar=0.80,
        min_ela=0.95,
        vidro=1.0,
        poeira=0.9,
        raio_sol=40.0,
        sol_em=(786, 67),
    ),
    "noite": dict(
        mistura=0.0,
        topo=(0.0, 0.0, 0.0),
        horizonte=(0.0, 0.0, 0.0),
        predio=(0.0, 0.0, 0.0),
        disco=(0.0, 0.0, 0.0),
        janela=(0.0, 0.0, 0.0),
        amb=(0.84, 0.84, 0.98),
        ela=(0.78, 0.78, 0.92),
        piso=(1.0, 0.95, 0.84),
        sol=(0.56, 0.60, 1.0),
        lamp=(1.0, 0.64, 0.34),
        forca=0.95,
        deslav=0.0,
        nevoa=0.26,
        ncor=(0.38, 0.33, 0.70),
        raios=0.50,
        frestas=0.34,
        contorno=0.80,
        molhado=0.0,
        chuva=0.0,
        tom=(1.0, 0.99, 1.03),
        brilho=0.80,
        limiar=0.78,
        min_ela=0.86,
        vidro=1.08,
        poeira=0.8,
    ),
    "chuva": dict(
        mistura=0.85,
        topo=(0.17, 0.19, 0.33),
        horizonte=(0.40, 0.42, 0.58),
        predio=(0.22, 0.24, 0.38),
        disco=(0.46, 0.48, 0.62),
        janela=(0.98, 0.74, 0.52),
        amb=(0.70, 0.84, 0.92),
        ela=(0.76, 0.82, 0.92),
        piso=(0.84, 0.90, 0.86),
        sol=(0.36, 0.44, 0.66),
        lamp=(1.0, 0.66, 0.36),
        forca=1.05,
        deslav=0.15,
        nevoa=0.48,
        ncor=(0.40, 0.43, 0.60),
        raios=0.0,
        frestas=0.0,
        contorno=0.60,
        molhado=1.0,
        chuva=1.0,
        tom=(0.97, 1.0, 1.04),
        brilho=0.85,
        limiar=0.78,
        min_ela=0.86,
        vidro=1.08,
        poeira=0.0,
    ),
}

#: a noite com mais contraste (prévia 11): paredes e teto mais fundos, lanterna mais quente.
#: Ela e o piso ficam iguais ou mais claros
HORAS["noite-forte"] = HORAS["noite"] | dict(
    amb=(0.36, 0.36, 0.60),
    ela=(0.74, 0.74, 0.90),
    piso=(0.98, 0.90, 0.86),
    lamp=(1.0, 0.62, 0.26),
    forca=2.1,
    ceu_k=0.70,
    nevoa=0.18,
    raios=0.62,
    contorno=1.0,
    brilho=1.0,
    min_ela=0.88,
)


def _np(img: QImage) -> np.ndarray:
    """(h, w, 4) da imagem, cópia."""
    return (
        np.frombuffer(img.constBits(), np.uint8)
        .reshape(img.height(), img.bytesPerLine())[:, : 4 * img.width()]
        .reshape(img.height(), img.width(), 4)
        .copy()
    )


def _qi(a: np.ndarray) -> QImage:
    a = np.ascontiguousarray(a)
    return QImage(a.data, a.shape[1], a.shape[0], a.shape[1] * 4, RGBA).copy()


class Proto:
    """O contexto, as texturas e os passes. ``fechar()`` no fim (as texturas precisam do contexto)."""

    def __init__(self, mapas: Path) -> None:
        f = QSurfaceFormat()
        f.setVersion(3, 3)
        f.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
        self.ctx = QOpenGLContext()
        self.ctx.setFormat(f)
        if not self.ctx.create():
            raise RuntimeError("sem contexto OpenGL")
        self.surf = QOffscreenSurface()
        self.surf.setFormat(self.ctx.format())
        self.surf.create()
        if not self.ctx.makeCurrent(self.surf):
            raise RuntimeError("makeCurrent falhou")
        self.gl = self.ctx.functions()
        self.placa = self.gl.glGetString(0x1F01)
        self.vao = QOpenGLVertexArrayObject()
        self.vao.create()
        self.vao.bind()
        self._locs: dict[tuple, int] = {}
        self.versao, self._cena, self._n = 0, None, 0
        self.progs = {
            n: self._prog(fs, VS_FIM if n == "fim" else VS)
            for n, fs in (("cena", CENA), ("luz", LUZ), ("brilho", BRILHO), ("borra", BORRA), ("fim", FIM))
        }
        self.amb = QImage(str(santuario.AMBIENTE_PATH)).convertToFormat(
            QImage.Format.Format_RGBA8888_Premultiplied
        )
        self.ceu = QImage(str(santuario.CEU_PATH)).convertToFormat(RGBA)
        self.mold = QImage(str(santuario.MOLDURAS_PATH)).convertToFormat(
            QImage.Format.Format_ARGB32_Premultiplied
        )
        prof = QImage(str(mapas / "mapa-profundidade.png")).convertToFormat(RGBA)
        atras = QImage(str(mapas / "mapa-atras.png")).convertToFormat(RGBA)
        if (prof.width(), prof.height()) != TEX[2:]:
            raise RuntimeError(f"{mapas}: gere os mapas com santuario_profundidade.py")
        amb = self.amb.copy(*TEX)
        # a luz pintada na arte: ela mesma em 1/24, bem borrada (só Qt, sem scipy)
        peq = amb.convertToFormat(QImage.Format.Format_RGB888).convertToFormat(RGBA)
        pq = peq.scaled(TEX[2] // 24, TEX[3] // 24, mode=Qt.TransformationMode.SmoothTransformation)
        self.base = tuple(
            float(v) for v in np.median(_np(amb)[_np(amb)[..., 3] > 200][:, :3], axis=0) / 255 * 1.25
        )
        self.tex = {
            "ceu": self._tex(self._ceu_relativo()),
            "amb": self._tex(amb, nitida=True),
            "prof": self._tex(prof, nitida=True),
            "atras": self._tex(atras, nitida=True),
            "pintada": self._tex(pq),
        }
        self.atores: list[tuple[float, float, float]] = []
        self.ela = self._ela()
        self.tex["ela"] = self._tex(self.ela, nitida=True)
        self.fbo = {
            "cena": self._fbo(W, H, 0x8058),
            "luz": self._fbo(W, H, 0x881A),  # RGBA16F: a luz passa de 1 antes do brilho
            "b1": self._fbo(W // 4, H // 4, 0x881A),
            "b2": self._fbo(W // 4, H // 4, 0x881A),
            "fim": self._fbo(W, H, 0x8058),
        }

    def fechar(self) -> None:
        """Solta tudo com o contexto ligado (sem isto o Qt avisa de textura destruída sem contexto)."""
        self.ctx.makeCurrent(self.surf)
        for t in self.tex.values():
            t.destroy()
        self.vao.release()
        self.vao.destroy()
        self.tex.clear()
        self.fbo.clear()
        self.progs.clear()
        self.ctx.doneCurrent()

    @staticmethod
    def _prog(fs: str, vs: str = VS) -> QOpenGLShaderProgram:
        p = QOpenGLShaderProgram()
        if not (
            p.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Vertex, vs)
            and p.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Fragment, fs)
            and p.link()
        ):
            raise RuntimeError(p.log())
        return p

    @staticmethod
    def _tex(img: QImage, nitida: bool = False) -> QOpenGLTexture:
        t = QOpenGLTexture(QOpenGLTexture.Target.Target2D)  # os bytes como estão: sem conversão e sem mipmaps
        t.setFormat(QOpenGLTexture.TextureFormat.RGBA8_UNorm)
        t.setSize(img.width(), img.height())
        t.setMipLevels(1)
        t.allocateStorage()
        t.setData(QOpenGLTexture.PixelFormat.RGBA, QOpenGLTexture.PixelType.UInt8, img.constBits())
        f = QOpenGLTexture.Filter.Nearest if nitida else QOpenGLTexture.Filter.Linear
        t.setMinMagFilters(f, f)
        t.setWrapMode(QOpenGLTexture.WrapMode.ClampToEdge)
        return t

    @staticmethod
    def _fbo(w: int, h: int, formato: int) -> QOpenGLFramebufferObject:
        ff = QOpenGLFramebufferObjectFormat()
        ff.setAttachment(QOpenGLFramebufferObject.Attachment.NoAttachment)
        ff.setInternalTextureFormat(formato)
        fb = QOpenGLFramebufferObject(QSize(w, h), ff)
        if not fb.isValid():
            raise RuntimeError(f"FBO {w}x{h} inválido")
        return fb

    def _ceu_relativo(self) -> QImage:
        """O céu com o brilho relativo no alfa (0,25 = o céu liso daquela linha): prédio, nuvem e lua se
        separam, e o shader refaz as cores da hora sem arte nova."""
        a = _np(self.ceu.copy(*TEX))
        lum = a[..., :3].astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
        # o céu liso: a mediana da linha no alto; embaixo os prédios tomam a linha, então o percentil alto
        ys = np.arange(len(lum)) + TEX[1]
        liso = np.where(ys < 600, np.median(lum, axis=1), np.percentile(lum, 88, axis=1))
        liso = np.convolve(np.pad(liso, 20, mode="edge"), np.ones(41) / 41, mode="valid")
        r = np.clip(lum / np.maximum(liso, 8)[:, None], 0, 4)
        fino = r.copy()  # as estrelas (menos de 11 px) saem: de dia e na chuva não há estrela
        for op in (np.minimum, np.maximum):
            for k in (1, 2, 4, 5, -1, -2, -4, -5):
                fino = op(fino, np.roll(fino, k, 1)) if abs(k) < 5 else fino
        alto = ys < 620
        r[alto] = np.minimum(r, fino + 0.02)[alto]
        a[..., 3] = np.clip(r * 63.75, 1, 255)
        return _qi(a)

    def _ela(self) -> QImage:
        """A Condessa, a gata e os itens do cenário (parados, na casa), pintados pelos desenhos do HUD."""
        from wired import condessa_ator as ca
        from wired import geometria

        a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=geometria.SANTUARIO)
        out = QImage(TEX[2], TEX[3], QImage.Format.Format_ARGB32_Premultiplied)
        out.fill(0)
        p = QPainter(out)
        p.translate(-TEX[0], -TEX[1])
        p.scale(1 / sp.BASE_K, 1 / sp.BASE_K)
        for e in a.elementos():
            if type(e).__name__ in ("Gata", "Braseiro"):
                e.paint(p, 0.0, None)
        a.paint(p, 0.0)
        p.end()
        px = TEX[:2]
        # o braseiro fica de fora: a sombra dele já vem no desenho
        for x, meia in ((sp.PONTOS["casa"][0], 66), (sp.GATA_PONTOS["casa"][0], 46)):
            self.atores.append((x - px[0] - MARGEM, sp.PISO_BAIXO - px[1] - MARGEM, meia))
        return out.convertToFormat(QImage.Format.Format_RGBA8888_Premultiplied)

    def _loc(self, nome: str, u: str) -> int:
        if (nome, u) not in self._locs:
            self._locs[nome, u] = self.progs[nome].uniformLocation(u)
        return self._locs[nome, u]

    def _passe(self, nome: str, alvo: str, texs: dict, vals: dict) -> None:
        fb, p = self.fbo[alvo], self.progs[nome]
        fb.bind()
        self.gl.glViewport(0, 0, fb.width(), fb.height())
        p.bind()
        for n, (u, t) in enumerate(texs.items()):
            self.gl.glActiveTexture(0x84C0 + n)
            if isinstance(t, QOpenGLTexture):
                t.bind()
            else:
                self.gl.glBindTexture(0x0DE1, t)
                filtro = 0x2600 if u == "cena" and nome == "luz" else 0x2601
                for par, v in ((0x2801, filtro), (0x2800, filtro), (0x2802, 0x812F), (0x2803, 0x812F)):
                    self.gl.glTexParameteri(0x0DE1, par, v)
            p.setUniformValue1i(self._loc(nome, u), n)
        for u, v in {"tam": (W, H), **vals}.items():
            loc = self._loc(nome, u)
            if isinstance(v, (int, float)):
                p.setUniformValue1f(loc, float(v))
            else:
                p.setUniformValue(loc, {2: QVector2D, 3: QVector3D, 4: QVector4D}[len(v)](*v))
        self.gl.glDrawArrays(0x0004, 0, 3)

    def enviar_ela(self) -> None:
        """O que o HUD faria quando ela muda de quadro: a camada dela inteira de novo para a GPU."""
        self.versao += 1
        self.tex["ela"].setData(
            QOpenGLTexture.PixelFormat.RGBA, QOpenGLTexture.PixelType.UInt8, self.ela.constBits()
        )

    def desenhar(
        self, estilo: str, hora: str, t: float, cam: tuple[float, float], continuo: bool = False
    ) -> None:
        """``cam``: −1…1 por eixo (a posição da câmera). ``continuo``: é o próximo quadro da mesma cena."""
        h, px = HORAS[hora], 1.0 if estilo == "pixel" else 0.0
        f = {n: fb.texture() for n, fb in self.fbo.items()}
        sol = h.get("sol_em") or (sp.LUA["centro"][0] - REC[0], sp.LUA["centro"][1] - REC[1])
        # o mesmo sinal do HUD de hoje: o céu anda para o lado de ``cam``; a frente, para o outro
        cam = (-cam[0] * CAM[0], -cam[1] * CAM[1])
        if px:
            cam = (round(cam[0] / 2) * 2, round(cam[1] / 2) * 2)
            t = round(t * 12) / 12  # a luz anda em 12 degraus por segundo
        self.gl.glDisable(0x0BE2)
        chave = (estilo, hora, cam, self.versao)
        if chave != self._cena:  # com a câmera parada e ela no mesmo quadro, a cena é a do quadro anterior
            self._cena = chave
            self._passe(
                "cena",
                "cena",
                {k: self.tex[k] for k in ("ceu", "amb", "prof", "atras", "ela")},
                {
                    "cam": cam,
                    "foco": 3.0 if px else 2.4,
                    "pixel": px,
                    "mistura": h["mistura"],
                    "topo": h["topo"],
                    "horizonte": h["horizonte"],
                    "predio": h["predio"],
                    "disco": h["disco"],
                    "janela": h["janela"],
                    "sol": sol,
                    "raio_sol": h.get("raio_sol", 0.0),
                },
            )
        lamps = {}
        for n, lt in enumerate(sp.LANTERNAS.values()):
            x, y = lt["chama"]
            treme = 1 + 0.06 * math.sin(t * 7.3 + n * 2.1) + 0.04 * math.sin(t * 12.7 + n)
            lamps[f"lamp[{n}]"] = (x - REC[0], y - REC[1], 320.0, h["forca"] * treme)
        atores = {}
        for n, (x, y, meia) in enumerate(self.atores):  # a inclinação vem da lanterna de poste mais perto
            lx = (
                min(
                    (v["chama"][0] - REC[0] for k, v in sp.LANTERNAS.items() if k.startswith("poste")),
                    key=lambda v: abs(v - x),
                )
                if h["forca"] > 0.3
                else sol[0]
            )
            atores[f"ator[{n}]"] = (x, y, meia, max(-2.0, min(2.0, (x - lx) / 45)))
        self._passe(
            "luz",
            "luz",
            {
                "cena": f["cena"],
                "ela": self.tex["ela"],
                "pintada": self.tex["pintada"],
                "prof": self.tex["prof"],
            },
            {
                "amb_cor": h["amb"],
                "amb_ela": h["ela"],
                "amb_piso": h["piso"],
                "sol_cor": h["sol"],
                "lamp_cor": h["lamp"],
                "nevoa_cor": h["ncor"],
                "base": self.base,
                "sol": sol,
                "t": t,
                "pixel": px,
                "molhado": h["molhado"],
                "nevoa": h["nevoa"],
                "deslav": h["deslav"],
                "frestas": h["frestas"],
                "contorno": h["contorno"],
                "min_ela": h["min_ela"],
                "vidro": h["vidro"],
                "ceu_k": h.get("ceu_k", 1.0),
                **lamps,
                **atores,
            },
        )
        self._n += 1
        if self._n % 2 or not continuo:  # o brilho e os raios mudam devagar: quadro sim, quadro não
            self._passe(
                "brilho",
                "b1",
                {"cena": f["luz"]},
                {"sol": sol, "raios": h["raios"], "t": t, "raio_cor": h["sol"], "limiar": h["limiar"]},
            )
            for larg in (1.0, 2.0):
                self._passe("borra", "b2", {"src": f["b1"]}, {"dir": (larg * 4 / W, 0.0)})
                self._passe("borra", "b1", {"src": f["b2"]}, {"dir": (0.0, larg * 4 / H)})
        self._passe(
            "fim",
            "fim",
            {"cena": f["luz"], "brilho": f["b1"]},
            {
                "pixel": px,
                "forca": h["brilho"],
                "t": t,
                "tom": h["tom"],
                "chuva": h["chuva"],
                "poeira": h["poeira"],
                "cam": cam,
            },
        )

    def imagem(self, molduras: bool = True) -> QImage:
        """O quadro pronto; ``molduras``: com os painéis do HUD por cima, como na tela."""
        out = self.fbo["fim"].toImage(False).convertToFormat(QImage.Format.Format_RGB32)
        if molduras:
            p = QPainter(out)
            p.drawImage(0, 0, self.mold, *REC)
            p.end()
        return out

    def hoje(self, cam: tuple[float, float] = (0.0, 0.0)) -> QImage:
        """O HUD de hoje, pintado na CPU como ele pinta: céu, ambiente e ela (±3 px, o céu 3,6 vezes isso)."""
        dx, dy = round(3 * cam[0]), round(2 * cam[1])
        out = QImage(W, H, QImage.Format.Format_RGB32)
        p = QPainter(out)
        k = santuario.FRACAO_CEU
        p.drawImage(0, 0, self.ceu, REC[0] - round(k * dx), REC[1] - round(k * dy), W, H)
        p.drawImage(0, 0, self.amb, REC[0] - dx, REC[1] - dy, W, H)
        p.drawImage(dx - MARGEM, dy - MARGEM, self.ela)
        p.drawImage(0, 0, self.mold, *REC)
        p.end()
        return out


# ---------------------------------------------------------------- medida


def gpu_processo() -> tuple[float, float, float]:
    """(ns de GPU, MB de VRAM, ns só do motor de cópia) deste processo, do ``fdinfo`` do amdgpu."""
    vistos, ns, kib, copia = set(), 0, 0, 0
    for c in glob.glob("/proc/self/fdinfo/*"):
        try:
            linhas = dict(x.split(":", 1) for x in Path(c).read_text().splitlines() if ":" in x)
        except OSError:
            continue
        cli = linhas.get("drm-client-id")
        if cli is None or cli in vistos:
            continue
        vistos.add(cli)
        ns += sum(int(v.split()[0]) for k, v in linhas.items() if k.startswith("drm-engine-"))
        copia += int(linhas.get("drm-engine-dma", "0").split()[0])
        kib += int(linhas.get("drm-memory-vram", "0").split()[0])
    return ns, kib / 1024, copia


def medir(pr: Proto, estilo: str, hora: str, seg: float, fps: float, ler: bool, anda: bool = True) -> dict:
    """``seg`` s a ``fps``, com ela mudando de quadro 8 vezes por segundo (``anda``: e a câmera andando)."""
    pr.desenhar(estilo, hora, 0.0, (0, 0))
    pr.gl.glFinish()
    time.sleep(0.2)
    (g0, _, d0), c0, t0, n, vram, ela = gpu_processo(), time.process_time(), time.perf_counter(), 0, 0.0, 0
    piores: list[float] = []
    while (t := time.perf_counter() - t0) < seg:
        a = time.perf_counter()
        if int(t * 8) != ela:
            ela = int(t * 8)
            pr.enviar_ela()
        pr.desenhar(estilo, hora, t, (math.sin(t), math.sin(t * 0.7)) if anda else (0.3, 0.1), continuo=True)
        if ler:
            pr.imagem(molduras=False)
        else:
            pr.gl.glFlush()
        piores.append(time.perf_counter() - a)
        n += 1
        if n % 10 == 1:
            vram = max(vram, gpu_processo()[1])
        time.sleep(max(0.0, n / fps - (time.perf_counter() - t0)))
    pr.gl.glFinish()
    dt = time.perf_counter() - t0
    cpu = (time.process_time() - c0) / dt * 100
    time.sleep(0.2)
    g1, _, d1 = gpu_processo()
    return {
        "fps": n / dt,
        "gpu": (g1 - g0) / dt / 1e7,
        "copia": (d1 - d0) / dt / 1e7,
        "ms": (g1 - g0) / n / 1e6,
        "vram": vram,
        "cpu": cpu,
        "p95": sorted(piores)[int(len(piores) * 0.95)] * 1000,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mapas", type=Path)
    ap.add_argument("pasta", type=Path)
    ap.add_argument("--estilo", default="ambos", choices=("pixel", "suave", "ambos"))
    ap.add_argument("--hora", default="", choices=("", *HORAS))
    ap.add_argument("--cam", default="0,0", help="a câmera, -1 a 1: x,y")
    ap.add_argument("--medir", type=float, default=0.0)
    ap.add_argument("--parada", action="store_true", help="mede com a câmera parada (o normal no HUD)")
    ap.add_argument("--fps", default="10,20,30")
    a = ap.parse_args()
    if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        print("precisa da plataforma real (só cria uma superfície fora da tela)")
        return 2
    a.pasta.mkdir(parents=True, exist_ok=True)
    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841
    pr = Proto(a.mapas)
    print("placa:", pr.placa)
    estilos = ("pixel", "suave") if a.estilo == "ambos" else (a.estilo,)
    try:
        if a.medir:
            for e in estilos:
                for fps in (float(v) for v in a.fps.split(",")):
                    for ler in (False, True):
                        r = medir(pr, e, "chuva", a.medir, fps, ler, not a.parada)
                        ok = "DENTRO" if r["gpu"] <= TETO_GPU and r["vram"] <= TETO_VRAM_MB else "FORA"
                        modo = "lendo de volta" if ler else "só GPU"
                        print(
                            f"{e:5} {fps:2.0f} fps {modo:14} | {r['fps']:.1f} fps | "
                            f"GPU {r['gpu']:.2f}% ({r['ms']:.2f} ms) | VRAM {r['vram']:.0f} MB | "
                            f"cópia {r['copia']:.2f}% | CPU {r['cpu']:.1f}% de um núcleo"
                            f" | quadro p95 {r['p95']:.1f} ms | {ok}",
                            flush=True,
                        )
            return 0
        cam = tuple(float(v) for v in a.cam.split(","))
        pr.hoje(cam).save(str(a.pasta / "hoje.png"))
        for e in estilos:
            for h in [a.hora] if a.hora else HORAS:
                pr.desenhar(e, h, 3.0, cam)
                pr.imagem().save(str(a.pasta / f"{e}-{h}.png"))
    finally:
        pr.fechar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
