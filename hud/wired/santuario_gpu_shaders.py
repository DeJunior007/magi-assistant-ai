"""O GLSL da luz do santuário na GPU (SDD ``specs/santuario-luz``). Só texto; quem compila é o
``santuario_gpu``.

Veio do protótipo aprovado (``hud/tools/santuario_shader_proto.py``), com o que o HUD precisa a mais: a hora
entra por
peso (a lua vira sol sem corte), a sombra segue a sola do quadro atual (``ator``/``pes``), o fogo do
braseiro é a 7ª
lanterna, o que tem luz própria vem numa camada à parte (``vivo``) e a sombra em relevo tem força
(``relevo``: a escada
de proteção a desliga aos poucos). As coordenadas são px do recorte, com y para baixo.
"""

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

COMUM = """#version 330 core
in vec2 uv; out vec4 col;
uniform vec2 tam;
const float PIVO = 0.71875;   // 23/32: a profundidade dos pés dela, que não sai do lugar
const float DELA = 0.7255;    // o alfa que marca "é ela ou um pet" na cena (185/255)
const float M = 48.0;
const float NAO_AR = 0.05;  // nuvens: a cena guarda (1 - ar) × isto no alfa do fundo (0 = céu aberto)
float ruido(vec2 p) { p = fract(p * vec2(0.1031, 0.1030)); p += dot(p, p.yx + 33.33);
return fract((p.x + p.y) * p.x); }
float vnoise(vec2 p) {
    vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(ruido(i), ruido(i + vec2(1, 0)), f.x),
               mix(ruido(i + vec2(0, 1)), ruido(i + vec2(1, 1)), f.x), f.y);
}
// (2026-12-10, ``[fundo] neon``) a cidade de neon de noite: a névoa, a noite e a chuva só no que não brilha
uniform float neon;
// o quanto um ponto da cidade brilha por conta própria (a janela acesa, o letreiro, o neon): claro e de cor,
// ou bem claro. O corpo escuro dos prédios e o céu dão 0
float propria(vec3 c) {
    float mx = max(c.r, max(c.g, c.b)), cr = mx - min(c.r, min(c.g, c.b));
    return max(smoothstep(0.30, 0.58, mx) * smoothstep(0.20, 0.42, cr), smoothstep(0.62, 0.86, mx));
}
"""

#: o céu de hoje recolorido e o dos temas: a cena e o passe do fundo (§10) usam
CEU = """
uniform sampler2D ceu;
uniform vec2 cam;        // px entre o céu e a frente
uniform float foco, pixel;
uniform vec3 topo, horizonte, predio, disco, janela;
uniform float mistura;   // quanto o céu da noite vira o da hora
uniform vec2 sol;        // onde fica o sol redondo (cabe inteiro no vão)
uniform float raio_sol, sol_k;  // sol_k: 0 = a lua da arte, 1 = o sol no lugar dela (com astros: o disco)
// sol e lua: a lua da arte (``lua_tex``, 1:1) anda pelo arco com a fase do dia; o céu da arte vem sem ela.
// ``astro_on`` 0 = como antes (a lua parada na arte)
uniform sampler2D lua_tex;
uniform vec2 lua_em;
uniform float lua_k, fase, hemi, acesa, astro_on;
uniform float lua_brilho;  // o brilho curto da primeira lua cheia do mês (0 a 1, em degraus)
const vec3 LUA_HALO = vec3(0.60, 0.46, 0.80);
float AR_PLANO = 1.0;  // o passe do fundo diz se o ponto é ar (0 atrás de qualquer plano da cidade)
float HALO_PLANO = 0.0;  // atrás da cidade de longe o disco some, mas o clarão ainda passa pela bruma
// nuvens (``santuario_nuvens``): quanto o último ponto de céu lido é ar (0 atrás de prédio, plano ou torre)
float AR_NUVEM = 1.0;
vec4 ceu_px(vec2 q) { return texture(ceu, (q + M) / (tam + 2.0 * M)); }
// o céu da hora sobre o da arte (``r``: o brilho relativo); ``ks``: o sol de antes, que fica no lugar da lua
vec3 ceu_hora(vec4 s, vec2 p, vec2 q, float r, float ks) {
    float ds = length(q - sol);
    r = mix(r, mix(1.0, r, smoothstep(210.0, 300.0, ds)), ks);
    float v = smoothstep(0.0, 700.0, p.y);
    vec3 c = mix(topo, horizonte, v);
    c = mix(c, mix(predio, horizonte, 0.30), smoothstep(0.97, 0.66, r) * smoothstep(340.0, 400.0, p.y));
    c = mix(c, mix(horizonte, disco, 0.35), smoothstep(1.15, 1.6, r) * 0.6);
    c = mix(c, disco, smoothstep(2.5, 3.1, r));
    if (ks > 0.0) {  // o clarão, em anéis, e o disco
        c = mix(c, disco, ks * 0.62 * exp(-pow(max(ds - raio_sol, 0.0) / 95.0, 1.15)));
        c = mix(c, disco * 1.04, ks * smoothstep(raio_sol + 1.5, raio_sol - 1.5, ds));
    }
    return mix(c, janela, smoothstep(0.12, 0.30, s.r - s.g) * smoothstep(340.0, 400.0, p.y));
}
// o sol e a lua por cima do céu, só onde é ar (``ar``: 0 atrás de prédio); ``ks``, ``kl``: quanto cada um
// aparece
vec3 astros(vec3 c, vec2 q, float ar, float ks, float kl) {
    float ah = max(ar, HALO_PLANO);
    if (ah <= 0.0) return c;
    if (ks > 0.0) {  // o clarão, em anéis, e o disco
        float ds = length(q - sol);
        c = mix(c, disco, ah * ks * 0.62 * exp(-pow(max(ds - raio_sol, 0.0) / 95.0, 1.15)));
        c = mix(c, disco * 1.04, ar * ks * smoothstep(raio_sol + 1.5, raio_sol - 1.5, ds));
    }
    if (kl > 0.0) {
        vec2 l = floor(q - lua_em);
        float dl = length(l + 0.5);
        float halo = 0.30 * (0.2 + 0.8 * acesa) * (1.0 + 1.2 * lua_brilho);
        float queda = exp(-max(dl - 113.0, 0.0) / (46.0 + 30.0 * lua_brilho));
        c = mix(c, LUA_HALO, min(1.0, ah * kl * halo * queda));
        if (dl < 119.0 && ar > 0.0) {
            vec4 m = texelFetch(lua_tex, ivec2(l) + ivec2(120), 0);
            if (m.a > 0.0) {  // o terminador em elipse, medido na grade de 5 px da arte
                vec2 e = (floor(l / 5.0) + 0.5) * 5.0 / 113.0;
                float w = sqrt(max(0.0, 1.0 - e.y * e.y)), k = cos(6.2831853 * fase) * w;
                float x = clamp(e.x * hemi, -w, w);
                bool aceso = fase < 0.5 ? x > k : x < -k;
                vec3 cor = aceso ? mix(m.rgb, c, 0.45 * mistura) : mix(m.rgb * 0.55, c, 0.86);
                if (aceso) cor *= 1.0 + 0.18 * lua_brilho;
                c = mix(c, cor, ar * kl * m.a);
            }
        }
    }
    return c;
}
vec3 ceu_em(vec2 p) {
    vec2 q = p + cam * PIVO, q0 = q;
    vec4 s = vec4(0.0);
    if (pixel > 0.5) q = (floor(q / 3.0) + 0.5) * 3.0;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++)
        s += ceu_px(q + vec2(x, y) * foco) * (x == 0 && y == 0 ? 4.0 : (x * y == 0 ? 2.0 : 1.0));
    s /= 16.0;
    float r = s.a * 4.0;  // o brilho contra o céu liso daquela linha: prédio < 1 < lua e nuvem
    AR_NUVEM = min(AR_PLANO, 1.0 - smoothstep(0.95, 0.80, r) * smoothstep(380.0, 430.0, q.y));
    if (astro_on > 0.5) {  // os prédios da arte (embaixo) e os planos da cidade tampam o disco
        float ar = min(AR_PLANO, 1.0 - smoothstep(0.95, 0.80, r) * smoothstep(380.0, 430.0, q.y));
        if (mistura <= 0.0) return astros(s.rgb, q0, ar, sol_k, lua_k);
        return astros(mix(s.rgb, ceu_hora(s, p, q, r, 0.0), mistura), q0, ar, sol_k, lua_k);
    }
    if (mistura <= 0.0) return s.rgb;
    return mix(s.rgb, ceu_hora(s, p, q, r, sol_k), mistura);
}
// o céu de um tema de fundo: os três céus dele pelos pesos da hora; o alfa do da noite é a profundidade
uniform sampler2D tema_dia, tema_tarde, tema_noite;
uniform sampler2D tema_luz;  // as luzes do longe (rgb pré-multiplicado): acendem com o tempo escuro
uniform float tema, tem_sol, tem_lua, fecha, escuro, luz_tempo;
// (2026-12-09) ``[fundo] nitido``: os planos em pixel art. ``tema_ar``: a cor do céu atrás de cada linha
// (x = a hora); ``nit_planos``: onde começam o longe e o perto (profundidade); ``nit_cel``: a célula (px) de
// cada um;
// ``nit_nevoa``: a névoa do longe e do perto, e com o céu fechado
uniform sampler2D tema_ar;
uniform float nitido;
uniform vec2 nit_planos, nit_cel;
uniform vec4 nit_nevoa;
uniform vec3 pesos, ncor;
const float PERTO = 0.28;  // o mais perto que o fundo chega (o quarto começa em 12/32)
const vec2 LUA = vec2(815.0, 73.0);
vec3 tema_px(vec2 q) {
    vec2 u = (q + M) / (tam + 2.0 * M);
    vec3 c = vec3(0.0);
    if (pesos.x > 0.0) c += texture(tema_dia, u).rgb * pesos.x;
    if (pesos.y > 0.0) c += texture(tema_tarde, u).rgb * pesos.y;
    if (pesos.z > 0.0) c += texture(tema_noite, u).rgb * pesos.z;
    return c;
}
float tema_prof(vec2 q) { return texture(tema_noite, (q + M) / (tam + 2.0 * M)).a * PERTO; }
vec3 ar_em(float y) {  // a cor do céu atrás da linha ``y`` (px do recorte), pelos pesos da hora
    int l = clamp(int(y + M), 0, int(tam.y + 2.0 * M) - 1);
    return texelFetch(tema_ar, ivec2(0, l), 0).rgb * pesos.x
        + texelFetch(tema_ar, ivec2(1, l), 0).rgb * pesos.y
        + texelFetch(tema_ar, ivec2(2, l), 0).rgb * pesos.z;
}
// a chuva: cor da névoa, menos contraste e mais escuro; de noite o neon fica
vec3 fechado(vec3 c) {
    float l = dot(c, vec3(0.299, 0.587, 0.114)), ln = max(dot(ncor, vec3(0.299, 0.587, 0.114)), 0.01);
    float viva = smoothstep(0.35, 0.60, max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b))) * pesos.z;
    vec3 f = mix(mix(c, ncor * l / ln, 0.72), ncor, 0.16 + 0.10 * escuro);
    if (neon > 0.5) {  // a cidade de neon: nada de cinza. O que não brilha perde um pouco de cor, esfria e afunda
        vec3 fria = mix(c, l * vec3(0.90, 0.97, 1.12), 0.30);
        vec3 d = mix(c, fria * (1.0 - 0.32 - 0.16 * escuro), fecha);
        return mix(d, c, propria(c));
    }
    return mix(c, f * (1.0 - 0.10 - 0.30 * escuro), fecha * (1.0 - 0.75 * viva));
}
// ``nitido``: o plano lido na grade da arte (célula 1: o pixel inteiro; 2 ou mais: a média da célula,
// chapada) e sumindo na cor do céu atrás dele, mais com o céu fechado. Sem borrão: o contraste é que cai
// com a distância
vec3 tema_nitido(vec2 q, float d) {
    int i = d < nit_planos.x ? 0 : (d < nit_planos.y ? 1 : 2);
    float cel = i == 1 ? nit_cel.x : (i == 2 ? nit_cel.y : 1.0);
    vec3 c;
    if (cel >= 1.5) {
        vec2 m = (floor(q / cel) + 0.5) * cel, o = vec2(cel * 0.25);
        c = (tema_px(m - o) + tema_px(m + o) + tema_px(m + vec2(o.x, -o.y))
            + tema_px(m + vec2(-o.x, o.y))) * 0.25;
    } else c = tema_px(floor(q) + 0.5);
    if (i == 0) return c;
    float k = i == 1 ? mix(nit_nevoa.x, nit_nevoa.z, fecha) : mix(nit_nevoa.y, nit_nevoa.w, fecha);
    if (neon > 0.5) k *= 1.0 - 0.85 * propria(c);  // a janela acesa atravessa a distância
    return mix(c, ar_em(q.y), k);
}
vec3 tema_em(vec2 p) {
    float d = 0.0;  // do mais perto para o mais longe; no último degrau sempre há o que mostrar
    for (int i = 6; i >= 0; i--) {
        float nivel = PERTO * float(i) / 6.0;
        d = tema_prof(p + cam * (PIVO - nivel));
        if (d >= nivel - PERTO / 12.0) break;
    }
    vec2 q = p + cam * (PIVO - d);
    float longe = smoothstep(0.03, 0.01, tema_prof(q));  // só o que está bem longe fica atrás do sol e da lua
    AR_NUVEM = longe;  // e na frente das nuvens
    vec3 c = vec3(0.0);
    if (nitido > 0.5) c = tema_nitido(q, d);
    else {
        if (pixel > 0.5) q = (floor(q / 3.0) + 0.5) * 3.0;
        for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++)
            c += tema_px(q + vec2(x, y) * foco) * (x == 0 && y == 0 ? 4.0 : (x * y == 0 ? 2.0 : 1.0));
        c /= 16.0;
    }
    float aberto = longe * (1.0 - 0.6 * fecha);
    if (astro_on > 0.5) {  // os dois andam; atrás da cidade de longe do tema só o clarão passa
        float hp = HALO_PLANO;
        HALO_PLANO = max(hp, 0.5 * smoothstep(0.20, 0.14, tema_prof(q)) * (1.0 - 0.6 * fecha));
        c = astros(c, q, aberto, tem_sol, tem_lua);
        HALO_PLANO = hp;
    } else if (tem_sol > 0.0) {
        float ds = length(q - sol);
        c = mix(c, disco, aberto * tem_sol * 0.55 * exp(-pow(max(ds - raio_sol, 0.0) / 80.0, 1.15)));
        c = mix(c, disco * 1.04, aberto * tem_sol * smoothstep(raio_sol + 1.5, raio_sol - 1.5, ds));
    }
    if (astro_on < 0.5 && tem_lua > 0.0) {  // a lua do quarto de sempre, recortada pelo brilho dela
        float dl = length(q - LUA);
        vec4 l = ceu_px(q);
        c = mix(c, ncor * 1.5, aberto * tem_lua * 0.30 * exp(-max(dl - 114.0, 0.0) / 46.0));
        c = mix(c, l.rgb, aberto * tem_lua * smoothstep(1.7, 2.3, l.a * 4.0) * step(dl, 118.0));
    }
    if (fecha > 0.0) c = fechado(c);
    if (luz_tempo > 0.0) {  // as luzes do longe com o céu fechado: luz própria, a névoa da chuva não apaga
        vec4 l = vec4(0.0);
        if (nitido > 0.5) l = texture(tema_luz, (floor(q) + 0.5 + M) / (tam + 2.0 * M));  // na grade
        else {
            for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++)
                l += texture(tema_luz, (q + vec2(x, y) * foco + M) / (tam + 2.0 * M))
                    * (x == 0 && y == 0 ? 4.0 : (x * y == 0 ? 2.0 : 1.0));
            l /= 16.0;
        }
        c = c * (1.0 - l.a * luz_tempo) + l.rgb * luz_tempo;
    }
    return c;
}
"""

#: 1: a cena deslocada pela profundidade. rgb = cor, a = profundidade (0 longe, 1 perto)
CENA = (
    COMUM
    + CEU
    + """
uniform sampler2D amb, prof, atras, ela, fundo;
uniform float prof3d;  // §10: o céu vem do passe do fundo, em planos (alfa = o plano, 0 longe)
uniform float ar_ate;  // o alfa do fundo em que começa o plano de longe (abaixo dele é ar)
vec3 fundo_em(vec2 p) {
    vec2 tt = tam + 2.0 * M;
    float v = texture(fundo, (p + cam * PIVO + M) / tt).a;
    vec2 f = p + cam * (PIVO - v * PERTO);
    vec4 s = texture(fundo, (f + M) / tt);
    // as nuvens: só no ar, e no céu de hoje também não nos prédios da arte (como o sol e a lua)
    AR_NUVEM = step(s.a, ar_ate - 0.001) * (tema > 0.5 ? smoothstep(0.03, 0.01, s.a * PERTO)
        : 1.0 - smoothstep(0.95, 0.80, ceu_px(f).a * 4.0) * smoothstep(380.0, 430.0, f.y));
    return s.rgb;
}
void main() {
    vec2 p = uv * tam, tt = tam + 2.0 * M;
    vec3 c = vec3(0.0); float d = 0.0;
    // do mais perto para o mais longe, nos 32 degraus do mapa: a primeira superfície que cai neste ponto
    // ganha
    vec2 q = p, antes = vec2(0.0), reserva = vec2(0.0); float rd = 0.0, erro = 1.0; int achou = 0;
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
    bool ceu = d < 0.1;
    if (ceu) { c = prof3d > 0.5 ? fundo_em(p) : (tema > 0.5 ? tema_em(p) : ceu_em(p)); d = 0.0; }
    vec4 e = texture(ela, (p + M) / tt);
    // a sombra pintada dos itens é translúcida
    bool chao = achou == 1 && texture(prof, (q + M) / tt).b > 0.9;  // os pés podem passar da linha de 0.79
    // (2026-12-30) o enfeite de plano "frente" (no corrimão) vem com o alfa 249: nada do quarto o tampa
    bool na_frente = abs(e.a * 255.0 - 249.0) < 1.5;
    if (e.a > 0.0 && (d < 0.79 || chao || na_frente)) {
        c = e.rgb + c * (1.0 - e.a);
        if (e.a > 0.85) d = DELA;
    }
    // o fundo diz à luz quanto é ar (as nuvens passam só ali, e não na frente dela)
    if (ceu && d < 0.1) d = (1.0 - AR_NUVEM * (1.0 - e.a)) * NAO_AR;
    col = vec4(c, d);
}"""
)

#: 2: luz, sombra, névoa e reflexo
LUZ = (
    COMUM
    + """
uniform sampler2D cena, ela, pintada, prof, vivo;
uniform vec3 amb_cor, amb_ela, amb_piso, sol_cor, lamp_cor, nevoa_cor, base;
uniform vec4 lamp[7];    // x, y, raio, força; a 7ª é o fogo do braseiro
uniform vec4 ator[6];    // x do meio, y da sola mais baixa no chão, meia largura, inclinação da sombra
// y da sola mais alta, altura do pé no ar (px), x do meio dos pés, meia largura deles
uniform vec4 pes[6];
uniform vec2 sol;        // px
uniform float nevoa_ceu, nuvens, clarao, teto;  // o céu fechado e a trovoada
// as nuvens do céu de verdade (``santuario_nuvens.forma``): o corte do ruído e a presença (0 = nenhuma)
uniform vec2 nuvem_k;
uniform vec4 espelho;    // a linha de cada piso (y do recorte, até 4; -1e4 = nenhuma): onde a poça espelha
uniform float t, pixel, molhado, nevoa, deslav, frestas, contorno, min_ela, vidro, ceu_k, relevo, tem_vivo;
// §10: a luz parada do quarto (multiplica e soma), quem está fora do piso de baixo e a força das sombras
uniform sampler2D quarto_m, quarto_a;
uniform vec4 modo[6];    // 1 = escada ou andar de cima; o deslocamento (px) da sombra dela na parede
uniform vec2 cam;
uniform float prof3d, q_somb, q_jan;
// sol e lua: a sombra da luz de fora (``inclina``, ``achata``, força, penumbra), quanto as lanternas mandam
// na sombra principal (``k_lamp``) e se ela e os pets fazem a sombra do sol (``sol_ela``)
uniform vec4 sombra_sol;
uniform float k_lamp, sol_ela, astro_on;
uniform float nitido;  // (2026-12-09) ``[fundo] nitido``: a névoa do céu em células de 4 px, mais rala
const vec3 L3 = vec3(0.299, 0.587, 0.114);
float prof_em(vec2 p) { return texture(cena, p / tam).a; }
// a profundidade do cenário: ela e os pets não fazem relevo (a sombra deles é a do piso, lá embaixo)
float movel(vec2 p) { float d = prof_em(p); return abs(d - DELA) < 0.002 ? 0.0 : d; }
float lum(vec3 c) { return dot(c, L3); }
float degrau(float v, float n) { return pixel > 0.5 ? floor(v * n + 0.5) / n : v; }
float ela_em(vec2 q) { return texture(ela, (q + M) / (tam + 2.0 * M)).a; }
// a linha do piso de quem está em ``y``: a mais baixa que ainda fica acima dele (o quarto: 775)
float linha_piso(float y) {
    float l = -1.0e4;
    for (int i = 0; i < 4; i++) if (espelho[i] > l && espelho[i] <= y + 0.5) l = espelho[i];
    return l < -1.0e3 ? espelho.x : l;
}
bool no_piso(vec2 q) { return texture(prof, (q + M) / (tam + 2.0 * M)).b > 0.9; }
// a linha onde a poça espelha em ``q``: o pé de quem está em pé logo acima (o PC, um vaso, a coluna), achado
// subindo a coluna até sair do piso (passos de 6 px e 3 de refino); sem ninguém, a linha do piso ``lp``
float pe_acima(vec2 q, float lp) {
    float lo = 0.0, ate = q.y - lp;
    for (int k = 1; k <= 14; k++) {
        float hi = float(k) * 6.0;
        if (hi > ate) break;
        if (!no_piso(q - vec2(0.0, hi))) {
            for (int j = 0; j < 3; j++) {
                float m = (lo + hi) * 0.5;
                if (no_piso(q - vec2(0.0, m))) lo = m; else hi = m;
            }
            return floor(q.y - lo + 0.5);
        }
        lo = hi;
    }
    return lp;
}
// a sombra deitada no piso de quem está em ``i``: nasce na sola mais alta do quadro de agora e clareia e
// amolece com a distância. Com o pé no ar o chão não sobe junto: a silhueta é que começa mais alta, e a
// sombra se solta do pé. ``incl``: para que lado ela cai; ``achata``: px de silhueta por px de piso (4,6: a
// das lanternas); ``pen``: a penumbra (1 = a de sempre)
float deitada(int i, vec2 c, float incl, float achata, float pen) {
    float alto = pes[i].y, k = achata / 4.6;
    float dy = c.y - pes[i].x;
    vec2 q = vec2(c.x - incl * dy, pes[i].x - dy * achata);
    if (dy <= -1.0 || abs(q.x - ator[i].x) >= ator[i].z + 12.0) return 0.0;
    float a = 0.0, l = (0.6 + dy * 0.16 * k + alto * 0.10) * pen;
    for (int y = -1; y <= 1; y++) for (int x = -2; x <= 2; x++) {
        vec2 o = q + vec2(float(x) * l, float(y) * (2.0 + dy * 0.25 * k) * pen);
        // só a dona da sombra: a vizinha tem a dela
        if (abs(o.x - ator[i].x) < ator[i].z) a += step(0.85, ela_em(o));
    }
    a /= 15.0;
    if (pixel > 0.5) a = step(0.5, a);  // contorno limpo, sem fiapo
    return 0.52 * a * mix(1.0, 0.35, clamp(dy * k / 28.0, 0.0, 1.0));
}
// §10: o pé mais fundo que a cabeça, nos últimos 70 px de quem está em ``i``
float pe_fundo(int i, vec2 c) {
    return 0.16 * smoothstep(ator[i].y - 70.0, ator[i].y, c.y) * step(c.y, ator[i].y + 2.0);
}
void main() {
    vec2 p = uv * tam;
    vec4 s = texture(cena, uv);
    vec3 cor = s.rgb; float d = s.a;
    bool dela = abs(d - DELA) < 0.002 && ela_em(p) > 0.85;
    if (d < 0.2) {  // o céu já vem na cor da hora: só a névoa, mais densa rente ao chão da cidade
        vec2 c = nitido > 0.5 ? (floor(p / 4.0) + 0.5) * 4.0
            : (pixel > 0.5 ? (floor(p / 5.0) + 0.5) * 5.0 : p);
        float nv = nevoa * nevoa_ceu * (0.15 + 0.85 * smoothstep(470.0, 760.0, c.y) * step(400.0, c.y));
        nv *= 0.65 + 0.35 * vnoise(c / vec2(170.0, 46.0) + vec2(t * 0.05, 0.0));
        // no ``nitido`` a distância já some na cor do céu (no passe da cena): aqui fica só um véu em degraus
        if (nitido > 0.5) nv = floor(nv * 0.5 * 8.0 + 0.5) / 8.0;
        float viva = neon > 0.5 ? propria(cor) : 0.0;  // (neon) a janela acesa e o letreiro: nem névoa nem noite
        cor = mix(cor, nevoa_cor, clamp(degrau(nv, 14.0), 0.0, 0.8) * (1.0 - viva));
        cor *= mix(mix(ceu_k, 1.0, smoothstep(0.52, 0.80, lum(cor))), 1.0, viva);  // a lua não apaga
        float ar = 1.0 - clamp(d / NAO_AR, 0.0, 1.0);  // atrás de prédio, plano e torre não há nuvem
        if (nuvem_k.y > 0.0 && ar > 0.0) {  // as nuvens que passam, mais e maiores com a cobertura
            vec2 cn = c + cam * PIVO;  // no plano do céu
            vec2 qn = vec2(cn.x / 340.0 + t * 0.012, cn.y / 95.0);
            float f = 0.55 * vnoise(qn) + 0.30 * vnoise(qn * 2.1 + vec2(t * 0.007, 3.0))
                + 0.15 * vnoise(qn * 4.3 + vec2(0.0, 7.0));
            float a = smoothstep(nuvem_k.x, nuvem_k.x + 0.10, f) * smoothstep(940.0, 600.0, c.y) * nuvem_k.y;
            float l = lum(cor);
            vec3 nvc = mix(vec3(0.62 + 0.38 * l),
                           nevoa_cor / max(lum(nevoa_cor), 0.01) * (0.35 + 0.6 * l), 0.5);
            nvc *= 0.92 + 0.16 * smoothstep(0.4, 0.9, f);
            cor = mix(cor, nvc, degrau(a * 0.88, 10.0) * ar);
        }
        if (nuvens > 0.0 || clarao > 0.0) {  // nuvens só no vão de cima: no de baixo há cidade
            float alto = smoothstep(380.0, 250.0, c.y) * ar;  // também atrás dos planos e das torres
            vec2 q = vec2(c.x / 210.0 + t * 0.013, c.y / 62.0);
            float n = 0.62 * vnoise(q) + 0.38 * vnoise(q * 2.3 + vec2(t * 0.011, 5.0));
            float l = max(lum(cor), 0.01), por_tras = min(l, teto + (l - teto) * 0.18);  // a lua e o sol
            vec3 nuvem = nevoa_cor / max(lum(nevoa_cor), 0.01);  // o disco perde a cor dele atrás da nuvem
            vec3 baco = por_tras * mix(cor / l, nuvem, smoothstep(teto * 0.9, teto * 1.5, l));
            cor = mix(cor, baco, min(nuvens * 1.1, 1.0) * alto);
            cor *= 1.0 + nuvens * alto * degrau((n - 0.5) * 0.62, 14.0);
            cor += vec3(0.80, 0.88, 1.0) * clarao * (0.035 + 0.055 * alto * smoothstep(0.35, 0.75, n));
        }
        if (tem_vivo > 0.5) {
            vec4 v = texture(vivo, (p + M) / (tam + 2.0 * M));
            cor = cor * (1.0 - v.a) + v.rgb;
        }
        col = vec4(cor, d);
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
    for (int i = 0; i < 7; i++) {
        vec2 v = lamp[i].xy - c;
        float r = length(v) / lamp[i].z;
        if (r > 1.0 || lamp[i].w <= 0.0) continue;
        float f = (1.0 - r) * (1.0 - r) * lamp[i].w;
        float nl = clamp(dot(n, normalize(vec3(v / lamp[i].z, 0.40))), 0.0, 1.0);
        float sb = 0.0;  // a sombra em relevo: o que está mais perto da câmera tampa o que está atrás
        vec2 dir = v / max(length(v), 1.0);
        if (!dela && relevo > 0.0) for (int k = 1; k <= 5; k++) {
            float q = movel(c + dir * float(k) * 6.0);
            sb = max(sb, step(d + 0.035 * float(k) + 0.03, q) * (1.0 - float(k) * 0.12) * step(q, 0.84));
        }
        luz += lamp_cor * degrau(f * (0.30 + 0.70 * nl) * (1.0 - 0.75 * sb * relevo), 12.0);
    }
    // a luz de fora (lua, sol ou céu nublado)
    vec2 vs = normalize(sol - c);
    luz += sol_cor * degrau(clamp(dot(n, normalize(vec3(vs, 0.5))), 0.0, 1.0) * 0.30, 10.0);
    // contato e sombra projetada no que está atrás (mais comprida quanto maior a distância entre os dois)
    if (!dela && relevo > 0.0) {
        float ac = 0.0;
        for (int i = 1; i <= 4; i++) {
            float k = float(i) * 5.0;
            ac += step(d + 0.02 * float(i) + 0.02, movel(c + vec2(-0.45 * k, -k)));
            ac += 0.5 * step(d + 0.05, movel(c + vec2(k * 0.8, 0.0)));
        }
        luz *= 1.0 - degrau(min(0.085 * ac, 0.42) * relevo, 12.0);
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
        float som = 0.0;  // ela, os pets e o assento: a sombra vem para a frente, longe da lanterna de trás
        for (int i = 0; i < 6; i++) {
            if (ator[i].z <= 0.0 || modo[i].x > 0.5) continue;
            float alto = pes[i].y, colada = clamp(1.0 - alto / 9.0, 0.0, 1.0);
            if (astro_on > 0.5) {  // a das lanternas e a do sol (ou da lua), cada uma com a força dela
                som = max(som, deitada(i, c, ator[i].w, 4.6, 1.0) * k_lamp);
                float s_sol = deitada(i, c, sombra_sol.x, sombra_sol.y, sombra_sol.w);
                som = max(som, s_sol * sombra_sol.z * sol_ela * 1.25);
            } else {
                som = max(som, deitada(i, c, ator[i].w, 4.6, 1.0));
                if (prof3d > 0.5) {  // §10: a segunda, da luz de fora pela janela, mais curta e reta
                    float incl = clamp((pes[i].z - sol.x) / 45.0, -2.0, 2.0) * 0.5;
                    som = max(som, deitada(i, c, incl, 4.6, 1.0) * min(1.0, 0.25 + q_jan * 0.6));
                }
            }
            // o escurinho que junta os dois pés: no pulo ele abre e clareia
            vec2 pe = (c - vec2(pes[i].z, ator[i].y - 1.0)) / vec2(pes[i].w + 8.0 + alto, 8.0 + alto * 0.2);
            som = max(som, mix(0.12, 0.27, colada) * exp(-dot(pe, pe)));
            // o contato: colado na sola e nas patas, some em poucos px (e some com o pé no ar)
            if (colada > 0.0) for (int k = 0; k < 6; k++) for (int x = -1; x <= 1; x++) {
                vec2 o = c + vec2(float(x) * (1.0 + float(k) * 1.4), -1.0 - float(k) * 1.2);
                if (o.y > pes[i].x - 5.0 && abs(o.x - ator[i].x) < ator[i].z)
                    som = max(som, colada * (0.64 - 0.085 * float(k)) * step(0.85, ela_em(o)));
            }
        }
        luz *= 1.0 - degrau(min(som * (prof3d > 0.5 ? q_somb * 1.4 : 1.0), 0.8), 16.0);
    }
    if (prof3d > 0.5) {
        if (!dela) {  // a luz parada do quarto (o passe ``quarto``), no ponto da arte que está aqui
            vec2 u = (p - cam * (d - PIVO) + M) / (tam + 2.0 * M);
            luz = luz * texture(quarto_m, u).rgb + texture(quarto_a, u).rgb;
        }
        float so = 0.0;  // quem está na escada ou lá em cima: contato no degrau e a sombra na parede de trás
        for (int i = 0; i < 6; i++) {
            if (ator[i].z <= 0.0 || modo[i].x < 0.5 || abs(c.x - ator[i].x) > ator[i].z + 30.0) continue;
            if (dela) {  // o pé mais fundo que a cabeça
                so = max(so, pe_fundo(i, c));
                continue;
            }
            if (c.y < ator[i].y - 260.0 || c.y > ator[i].y + 14.0) continue;
            // o que tampa ela (o guarda-corpo da frente, a moldura) não recebe a sombra dela: a regra da cena
            if (d >= 0.79 && !piso) continue;
            for (int k = 0; k < 4; k++) for (int x = -1; x <= 1; x++) {
                vec2 o = c + vec2(float(x) * (1.0 + float(k) * 1.4), -1.0 - float(k) * 1.6);
                if (o.y > pes[i].x - 6.0 && abs(o.x - ator[i].x) < ator[i].z)
                    so = max(so, (0.55 - 0.1 * float(k)) * step(0.85, ela_em(o)));
            }
            if (d < 0.79 && c.y < ator[i].y - 2.0) so = max(so, 0.36 * step(0.85, ela_em(c - modo[i].yz)));
        }
        for (int i = 0; i < 6; i++)  // e o pé mais fundo de quem está no piso de baixo
            if (dela && ator[i].z > 0.0 && modo[i].x < 0.5 && abs(c.x - ator[i].x) < ator[i].z)
                so = max(so, pe_fundo(i, c));
        luz *= 1.0 - degrau(so * q_somb, 12.0);
    }
    // contorno de luz: a borda que dá para o céu (e a dela, do lado da lanterna mais perto)
    float rim = 0.0;
    if (dela) {
        vec2 l = vec2(0.0); float peso = 0.0;
        for (int i = 0; i < 7; i++) {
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
    // o quanto este piso molha (o alfa do mapa: o de baixo de uma janela ou ao ar livre; o quarto, todo)
    float molha = piso ? molhado * texture(prof, (p + M) / (tam + 2.0 * M)).a : 0.0;
    if (molha > 0.0) {  // o piso espelha o que está em pé nele e as lanternas
        float lp = linha_piso(p.y);
        float o = floor(sin(floor(p.y / 4.0) * 1.1 + t * 2.0) * 1.4 + 0.5) * 2.0;
        // espelha no pé do que está logo acima, e não na linha do guarda-corpo: senão a base do PC e dos
        // vasos vira o meio deles de cabeça para baixo (o teclado embaixo do pé) ou o que está atrás deles
        float pe = pe_acima(vec2(p.x + o, p.y), lp), dz = p.y - pe;  // dz: o quanto longe do pé
        float ry = 2.0 * pe - p.y - 2.0;
        vec4 e = texture(cena, vec2(p.x + o, ry) / tam);
        if (abs(e.a - DELA) < 0.002)  // ela tem o reflexo dela, mais embaixo: aqui vai o fundo do lado
            e = texture(cena, vec2(p.x - 135.0, ry) / tam);
        // a água quase não pega a cor do quarto (de dia ela puxaria para o verde)
        vec3 r = e.rgb * (mix(amb_cor, vec3(lum(amb_cor)), 0.8) * 0.7 + 0.35);
        for (int i = 0; i < 6; i++) {
            vec2 q = vec2(p.x + o, 2.0 * pes[i].x - p.y);
            if (ator[i].z > 0.0 && p.y > pes[i].x && abs(q.x - ator[i].x) < ator[i].z && ela_em(q) >
            0.85) {
                r = texture(cena, q / tam).rgb * 0.9;
                dz = p.y - pes[i].x;
            }
        }
        for (int i = 2; i < 6; i++)
            r += lamp_cor * lamp[i].w * 0.9 * exp(-abs(c.x + o * 2.0 - lamp[i].x) / 15.0) * (1.0 - 0.5
                * (c.y - lp) / 80.0);
        float poca = smoothstep(0.40, 0.56, vnoise(c / vec2(85.0, 20.0) + 3.0));
        // anéis das gotas que entram pela beirada
        vec2 cz = floor(c / vec2(64.0, 16.0)); float h = ruido(cz + floor(t * 0.9 + ruido(cz)));
        vec2 rr = (fract(c / vec2(64.0, 16.0)) - 0.5) * vec2(4.0, 1.0) * vec2(1.0, 2.6);
        float an = fract(t * 0.9 + ruido(cz));
        float anel = smoothstep(0.16, 0.0, abs(length(rr) - an * 1.3)) * (1.0 - an) * step(0.55, h);
        // o reflexo é forte colado no pé e esmaece longe dele (a ponta de cima do que espelha)
        float longe = 1.0 - 0.55 * smoothstep(8.0, 56.0, dz);
        cor = mix(cor, r, degrau((poca * 0.72 + 0.10) * longe, 8.0) * molha) + anel * poca * molha * 0.16;
    }
    // a névoa por distância dentro do quarto
    float nv = nevoa * pow(clamp(1.0 - d, 0.0, 1.0), 1.8) * (0.75 + 0.5 * vnoise(c / vec2(150.0,
        60.0) - vec2(t * 0.04, 0.0)));
    if (!dela) cor = mix(cor, nevoa_cor, clamp(degrau(nv, 16.0), 0.0, 0.6));
    if (tem_vivo > 0.5) {  // o que tem luz própria (fogo, vagalumes, pétalas): por cima, sem a luz do quarto
        vec4 v = texture(vivo, (p + M) / (tam + 2.0 * M));
        cor = cor * (1.0 - v.a) + v.rgb;
    }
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
    vec3 c = s.rgb * smoothstep(limiar, limiar + 0.30, l) * (s.a < 0.2 ? (neon > 0.5 ? 0.7 : 0.35) : 1.0);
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

#: 4: o borrão do brilho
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

#: 5: soma o brilho, a chuva e a poeira, e faz a cor
FIM = (
    COMUM
    + """
uniform sampler2D cena, brilho, amb;
flat in vec4 po[9];
uniform float pixel, forca, t, chuva, poeira;
uniform float nitido, nit_gota;  // (2026-12-09) ``[fundo] nitido``: os riscos na grade, misturados ao fundo
// (2026-12-10, ``[fundo] vidro_molhado``) as gotas no vidro das janelas quando chove: grudadas (aparecem,
// ficam uns segundos e somem) e escorrendo aos trancos, deixando rastro. Na grade de 2 px; o vidro é o da
// estrutura, que não anda com a câmera
uniform float vmolhado;
uniform vec2 cam;
uniform vec3 tom;
// ``chuva`` 0,85 é a chuva aprovada; mais rala, menos riscos e mais curtos. Nada muda a fase: não há salto
float gotas(vec2 p, float larg, float alt, float vel) {
    p.x += p.y * 0.10;
    float c = floor(p.x / larg);
    float y = p.y / alt + t * vel * (0.85 + 0.3 * ruido(vec2(c, 7.0))) * -1.0 + ruido(vec2(c, 1.0)) * 9.0;
    float k = ruido(vec2(c, floor(y)));
    float corte = mix(0.95, 0.68, chuva), risco = mix(0.16, 0.42, chuva);
    return smoothstep(corte, corte + 0.04, k) * step(fract(p.x / larg), 0.5) * smoothstep(0.0, risco * 0.92,
        fract(y)) * step(fract(y), risco);
}
// (``nitido``) um risco de 2 px de largura por coluna de ``larg``: a cabeça cheia e a cauda em 3 degraus
float riscos(vec2 p, float larg, float alt, float vel) {
    p.x += floor(p.y * 0.10 / 2.0) * 2.0;
    float c = floor(p.x / larg);
    float y = p.y / alt + t * vel * (0.85 + 0.3 * ruido(vec2(c, 7.0))) * -1.0 + ruido(vec2(c, 1.0)) * 9.0;
    float k = ruido(vec2(c, floor(y)));
    float corte = mix(0.95, 0.66, chuva), risco = mix(0.16, 0.40, chuva);
    float f = fract(y) / risco;
    return smoothstep(corte, corte + 0.04, k) * step(mod(p.x, larg), 2.0) * step(f, 1.0)
        * (floor(f * 3.0) + 1.0) / 3.0;
}
// o que uma gota mostra (``d``: -1 a 1 dentro dela; ``raio`` 1 = a gota de 2 px): a cidade de cima,
// invertida e juntando a luz (o neon perto acende a gota), o reflexo claro no alto e a sombra embaixo
vec3 lente(vec2 centro, vec2 d, float raio) {
    vec2 fonte = clamp(centro - d * raio * 3.0 + vec2(0.0, -10.0), vec2(1.0), tam - 1.0);
    vec3 c = texture(cena, fonte / tam).rgb * 0.95 + texture(brilho, centro / tam).rgb * 1.4 + 0.035;
    if (raio < 1.5) return mix(c, vec3(0.70, 0.78, 0.95), 0.28);   // a de 2 px: um ponto de luz
    if (d.y < -0.1 && d.x < 0.1) c = mix(c, vec3(0.82, 0.88, 1.0), 0.55);
    else if (d.y > 0.1 && d.x > 0.1) c *= 0.55;
    return c;
}
// as gotas grudadas: no máximo uma por célula de 14 × 12 px, de 2 ou 4 px, que vive uns segundos
// (``mascara``, ``centro``, ``lado``)
vec4 conta(vec2 q) {
    vec2 L = vec2(14.0, 12.0), cel = floor(q / L);
    float vida = 3.0 + 6.0 * ruido(cel + 3.1);
    float ep = floor(t / vida + ruido(cel + 7.7));
    if (ruido(cel + ep * 13.1) < mix(0.95, 0.72, chuva)) return vec4(0.0);
    vec2 o = floor(vec2(ruido(cel + ep + 1.3), ruido(cel + ep + 5.9)) * (L - 4.0) / 2.0) * 2.0;
    float r = ruido(cel + ep + 9.4) > 0.72 ? 4.0 : 2.0;
    vec2 d = q - (cel * L + o);
    if (min(d.x, d.y) < 0.0 || max(d.x, d.y) >= r) return vec4(0.0);
    return vec4(1.0, cel * L + o + r * 0.5, r);
}
// as que escorrem: uma por coluna de 22 px de vez em quando, descendo aos trancos (a velocidade oscila) e
// deixando gotinhas atrás, que somem com a idade. (``cabeça``, ``rastro``)
vec2 escorre(vec2 q, out vec2 cab) {
    float L = 22.0, col = floor(q.x / L);
    float per = 6.0 + 9.0 * ruido(vec2(col, 2.2));
    float f = t / per + ruido(vec2(col, 4.4)), n = floor(f), u = fract(f);
    cab = vec2(0.0);
    if (ruido(vec2(col, n * 3.3)) > mix(0.20, 0.75, chuva)) return vec2(0.0);
    float x = col * L + floor(ruido(vec2(col, n + 0.7)) * (L - 4.0) / 2.0) * 2.0;
    float y0 = floor(ruido(vec2(col, n + 8.8)) * tam.y * 0.6 / 2.0) * 2.0;
    float y = y0 + floor(520.0 * (u - 0.0048 * sin(75.4 * u)) / 2.0) * 2.0;
    cab = vec2(x + 1.0, y + 2.0);
    if (q.x < x || q.x >= x + 2.0 || q.y < y0) return vec2(0.0);
    if (q.y < y + 4.0 && q.y >= y) return vec2(1.0, 0.0);   // a cabeça: 2 × 4 px
    float idade = (y - q.y) / 160.0;
    if (q.y > y || idade > 1.0) return vec2(0.0);
    float fica = step(0.55, ruido(vec2(col * 7.0 + n, floor(q.y / 2.0))));   // o rastro em gotinhas
    return vec2(0.0, fica * (1.0 - idade));
}
void main() {
    vec2 p = uv * tam;
    vec2 b = pixel > 0.5 ? (floor(p / 2.0) + 0.5) * 2.0 / tam : uv;
    vec3 g = texture(brilho, b).rgb * forca;
    if (pixel > 0.5) g = floor(g * 22.0 + 0.5) / 22.0;
    vec4 s = texture(cena, uv);
    vec3 c = 1.0 - (1.0 - clamp(s.rgb, 0.0, 1.0)) * (1.0 - clamp(g, 0.0, 1.0));
    if (chuva > 0.0 && s.a < 0.2 && nitido > 0.5) {  // na grade de 2 px: riscos de 1 célula, cauda em degraus
        vec2 q = (floor(p / 2.0) + 0.5) * 2.0;
        float g1 = riscos(q + cam * 0.5, 8.0, 70.0, 5.0), g2 = riscos(q + cam * 0.3, 18.0, 120.0, 6.5);
        float a = (g1 * 0.45 + g2 * 0.80) * nit_gota * min(1.0, 0.35 + chuva);
        // clareia o que está atrás, sem passar de um tom acima dele: o risco não estoura no escuro
        vec3 gota = mix(c, vec3(0.66, 0.72, 0.90), 0.38) + 0.04;
        c = mix(c, gota, clamp(a, 0.0, 1.0));
    } else if (chuva > 0.0 && s.a < 0.2) {  // só do lado de fora, em duas distâncias
        vec2 q = pixel > 0.5 ? (floor(p / 3.0) + 0.5) * 3.0 : p;
        float g1 = gotas(q + cam * 0.5, 6.0, 110.0, 5.0) * 0.16;
        float g2 = gotas(q + cam * 0.3, 14.0, 190.0, 6.5) * 0.30;
        c += vec3(0.55, 0.62, 0.85) * (g1 + g2) * min(chuva * 1.6, 0.25 + 0.88 * chuva);
    }
    if (vmolhado > 0.0 && chuva > 0.0 && s.a < 0.2) {  // as gotas no vidro: na frente da chuva de fora
        vec2 q = (floor(p / 2.0) + 0.5) * 2.0;
        vec2 cab;
        vec2 e = escorre(q, cab);
        vec4 g4 = conta(q);
        float forca = vmolhado * min(1.0, 0.45 + chuva);
        if (e.x > 0.0) c = mix(c, lente(cab, (q - cab) / vec2(1.0, 2.0), 2.0) + 0.06, forca);
        else if (g4.x > 0.0) c = mix(c, lente(g4.yz, (q - g4.yz) / (g4.w * 0.5), g4.w * 0.5), forca);
        else if (e.y > 0.0) {  // o rastro: o vidro limpo, a cidade um pouco deslocada e mais clara
            vec3 r = texture(cena, clamp(q + vec2(2.0, -2.0), vec2(1.0), tam - 1.0) / tam).rgb * 1.3 + 0.07;
            c = mix(c, r, min(1.0, e.y * 1.4) * forca * 0.85);
        }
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
    // onde o quarto continua fora do recorte (a parede da direita, a beirada de baixo) a luz se desfaz na
    // arte parada
    float resto = min(smoothstep(0.0, 90.0, tam.x - p.x), smoothstep(1.0, 17.0, tam.y - p.y));
    if (resto < 1.0) c = mix(texture(amb, (p + M) / (tam + 2.0 * M)).rgb, c, resto);
    col = vec4(clamp(c, 0.0, 1.0), 1.0);
}"""
)

#: §10, parados (refeitos só quando a hora, a chuva ou o tema mudam). O céu em planos: cada um com a névoa,
#: o foco e o tom dele; alfa = o plano (0 ar, 1 perto)
FUNDO = (
    COMUM
    + CEU
    + """
uniform sampler2D planos;  // B: os planos da cidade de hoje
uniform vec4 pl[4];        // ar, longe, meio, perto: onde começa (o alfa), névoa, foco (px)
uniform vec3 nv_cor;
uniform float q_nevoa, q_bruma, q_meio, q_perto, nevoa_ceu;
const vec3 MEIO = vec3(0.80, 0.76, 0.90), FRENTE = vec3(0.50, 0.46, 0.62);
vec3 ceu_de(vec2 p) { return tema > 0.5 ? tema_em(p) : ceu_em(p); }
void main() {
    vec2 tt = tam + 2.0 * M, p = uv * tt - M;
    float v = tema > 0.5 ? texture(tema_noite, uv).a : texture(planos, uv).b;
    int i = v >= pl[3].x ? 3 : (v >= pl[2].x ? 2 : (v >= pl[1].x ? 1 : 0));
    AR_PLANO = i == 0 ? 1.0 : 0.0;
    HALO_PLANO = i == 1 ? 0.5 : 0.0;
    vec3 c = ceu_de(p);
    if (pl[i].z > 0.25 && nitido < 0.5) {  // o foco: mais longe, mais macio (no ``nitido``, o tema_em já fez)
        vec2 e = vec2(pl[i].z, 0.0);
        c = (c * 4.0 + ceu_de(p + e) + ceu_de(p - e) + ceu_de(p + e.yx) + ceu_de(p - e.yx)) / 8.0;
    }
    float alto = i == 0 ? clamp((p.y - 270.0) / 260.0, 0.0, 1.0) : 1.0;  // a lua e o céu alto sem névoa
    float apaga = neon > 0.5 ? 1.0 - propria(c) : 1.0;  // (neon) o que brilha não some na névoa
    c = mix(c, nv_cor, clamp(pl[i].y * q_nevoa * nevoa_ceu * alto * (1.0 - nitido), 0.0, 0.85) * apaga);
    if (i == 2) c *= mix(vec3(1.0), MEIO, q_meio * apaga);
    if (i == 3) c *= mix(vec3(1.0), FRENTE, q_perto * apaga);
    if (i < 3)  // a bruma que sobe do pé da cidade; o perto fica na frente dela
        c = mix(c, min(nv_cor * 1.15, vec3(1.0)),
                clamp((uv.y - 0.62) / 0.3, 0.0, 1.0) * 0.28 * q_bruma * nevoa_ceu * apaga);
    col = vec4(c, v);
}"""
)

#: §10: a luz parada do quarto, em meia resolução. ``qual`` 0: o que multiplica (o fundo que recua, a sombra
#: da varanda, a viga, o canto do piso, as sombras dos objetos); 1: o que soma (a janela no piso e as poças
#: das lanternas). A geometria vem assada no ``mapa-quarto.png`` (``santuario_assar_luz``)
QUARTO = (
    COMUM
    + """
uniform sampler2D prof, mapa, amb;
uniform vec4 lamp[6];  // x, y, raio da poça, força (sem tremer)
uniform vec3 sol_cor, lamp_cor;
uniform float qual, q_fundo, q_teto, q_canto, q_viga, q_jan, q_lamp, q_somb;
// sol e lua: a sombra dos objetos parados sai daqui, com o sol de agora, no lugar da assada (o G do mapa).
// ``obj``: caixa (px QHD); ``obj_i``: y do pé (QHD), a faixa de profundidade e a inclinação da sombra das
// lanternas (px de lado por px de piso, a mesma regra da dela)
uniform vec4 obj[4], obj_i[4], sombra_sol;
uniform float k_lamp, astro_on;
float objeto(int j, vec2 h) {  // h em px QHD: 1 se ali é o objeto ``j``
    if (h.x < obj[j].x || h.x > obj[j].z || h.y < obj[j].y || h.y > obj[j].w) return 0.0;
    vec2 u = (h - vec2(690.0, 150.0) + M) / (tam + 2.0 * M);
    float d = texture(prof, u).r;
    return step(obj_i[j].y, d) * step(d, obj_i[j].z) * step(0.5, texture(amb, u).a);
}
float sombras_paradas(vec2 h) {
    float s = 0.0;
    for (int j = 0; j < 4; j++) {
        float pe = obj_i[j].x, dy = h.y - pe, alto = pe - obj[j].y;
        float incl = mix(sombra_sol.x, obj_i[j].w, k_lamp), ach = mix(sombra_sol.y, 5.0, k_lamp);
        float forca = mix(sombra_sol.z, 1.0, k_lamp);
        if (dy > -1.0 && dy * ach < alto) {  // deitada: para a frente e para o lado, sumindo
            float t = dy * ach / alto, a = 0.0, l = (1.2 + dy * ach * 0.02) * sombra_sol.w;
            vec2 q = vec2(h.x - incl * dy, pe - dy * ach);
            for (int x = -2; x <= 2; x++) a += objeto(j, q + vec2(float(x) * l, 0.0));
            s = max(s, 0.62 * forca * a / 5.0 * (1.0 - 0.75 * t));
        }
        if (abs(dy - 1.0) < 6.0) {  // o contato, colado no pé
            float a = 0.0;
            for (int k = 0; k < 5; k++) a = max(a, objeto(j, vec2(h.x, pe - 2.0 - float(k) * 3.0)));
            s = max(s, 0.75 * a * (1.0 - abs(dy - 1.0) / 6.0));
        }
    }
    return s;
}
void main() {
    vec2 p = uv * (tam + 2.0 * M) - M;
    vec3 pr = texture(prof, uv).rgb, mq = texture(mapa, uv).rgb;
    float d = pr.r, y = p.y + 150.0;  // y em px QHD, como as medidas do quarto
    bool piso = pr.b > 0.9, baixo = y > 600.0 && d < 0.86;
    float k = clamp((d - 0.42) / 0.42, 0.0, 1.0);
    vec3 m = vec3(1.0), a = vec3(0.0);
    if (baixo) {  // o fundo recua, mais frio e escuro; e a varanda de cima faz sombra no que está atrás dela
        m *= mix(vec3(1.0), mix(vec3(0.42, 0.42, 0.70), vec3(1.04, 1.0, 0.98), pow(k, 0.8)), q_fundo);
        m *= 1.0 - 0.58 * pow(clamp(1.0 - (y - 612.0) / 120.0, 0.0, 1.0), 1.3) * (1.0 - k * 0.95) * q_teto;
    }
    if (y > 585.0 && y < 650.0 && d > 0.8)  // a viga tem volume: borda de cima clara, barriga escura
        m *= 1.0 - 0.45 * clamp((y - 590.0) / 40.0, 0.0, 1.0) * q_viga;
    if (piso) {  // o canto com a parede do fundo, e a janela que entra em perspectiva
        m *= (1.0 - 0.42 * exp(-max(y - 925.0, 0.0) / 9.0) * q_canto) * mix(1.0, 0.72, q_jan);
        if (astro_on > 0.5) {  // a janela no piso anda com o sol: os vãos caem de lado, como a sombra
            vec2 uj = (p + vec2(-sombra_sol.x * max(y - 925.0, 0.0) * 0.5, 0.0) + M) / (tam + 2.0 * M);
            a += texture(mapa, uj).r * sol_cor * 1.5 * q_jan * (0.35 + 0.65 * sombra_sol.z);
        } else a += mq.r * sol_cor * 1.5 * q_jan;
    }
    for (int i = 0; i < 6; i++) {  // as poças das lanternas: quentes, com queda de verdade
        if (lamp[i].w <= 0.0) continue;
        vec2 v = (p - lamp[i].xy) * vec2(1.0, 1.05);
        float r = lamp[i].z * 0.62;
        float onde = baixo || y < 600.0 ? 1.0 : 0.35;  // na frente da viga, só um pouco
        a += exp(-dot(v, v) / (2.0 * r * r)) * lamp[i].w * lamp_cor * onde * q_lamp;
        if (lamp[i].y + 150.0 > 600.0 && piso) {
            vec2 w = vec2((p.x - lamp[i].x) / 150.0, (y - 950.0) / 34.0);
            a += exp(-dot(w, w)) * 0.34 * lamp[i].w * lamp_cor * q_lamp;
        }
    }
    if (astro_on > 0.5) {
        bool frente = y > 985.0 && y < 1030.0;
        m *= 1.0 - (piso || frente ? sombras_paradas(vec2(p.x + 690.0, y)) : 0.0) * q_somb;
    } else m *= 1.0 - mq.g * q_somb;
    col = qual > 0.5 ? vec4(a, 1.0) : vec4(m, 1.0);
}"""
)

#: (2026-12-10) o vento (``santuario_vento``): copia ``src`` (o ambiente ou o mapa de profundidade, no recorte
#: das texturas) com as peças da máscara deslocadas, linha a linha, em px inteiros. Só os px da peça andam; o
#: buraco que ela deixa é tapado pelo fundo do lado de onde ela saiu. Fora das caixas, a cópia exata
VENTO = """#version 330 core
out vec4 col;
uniform sampler2D src, masc;
uniform float n;
uniform vec4 vbox[16];  // x0, y0, x1, y1 (px do recorte, com a folga)
uniform vec4 vpiv[16];  // pivô x, y; tipo (0 pêndulo, 1 pano, 2 planta); comprimento
uniform vec4 vmov[16];  // inclinação e balanço (px na ponta), fase (rad)
int dono(ivec2 q) { return int(texelFetch(masc, q, 0).r * 255.0 + 0.5); }
void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    col = texelFetch(src, p, 0);
    for (int k = 0; k < 16; k++) {
        if (float(k) >= n) break;
        vec4 b = vbox[k];
        if (float(p.x) < b.x || float(p.x) >= b.z || float(p.y) < b.y || float(p.y) >= b.w) continue;
        vec4 pv = vpiv[k], mv = vmov[k];
        float v;
        if (pv.z > 2.5) {         // galho: a copa anda mais quanto mais longe do pivô
            float s = clamp(length(vec2(p) - pv.xy) / pv.w, 0.0, 1.0);
            v = pow(s, 1.5) * (mv.x + mv.y * sin(mv.z + float(p.x) * 0.03 - 1.2 * s));
        } else if (pv.z > 1.5) {  // planta: presa embaixo; a copa balança com a ponta, cada folha um pouco
            float s = clamp((pv.y - float(p.y)) / pv.w, 0.0, 1.0);
            v = pow(s, 1.6) * (mv.x + mv.y * sin(mv.z + float(p.x) * 0.045 - 1.5 * s));
        } else if (pv.z > 0.5) {  // pano: preso na barra; a onda desce até a ponta
            float s = clamp((float(p.y) - pv.y) / pv.w, 0.0, 1.0);
            v = pow(s, 1.3) * (mv.x + mv.y * sin(mv.z - 3.0 * s));
        } else {                  // pêndulo: inteiro, do gancho para baixo
            float s = clamp((float(p.y) - pv.y) / pv.w, 0.0, 1.0);
            v = s * (mv.x + mv.y * sin(mv.z));
        }
        int d = int(floor(v + 0.5));
        if (d == 0) { if (dono(p) == k + 1) break; continue; }
        ivec2 s = p - ivec2(d, 0);
        if (dono(s) == k + 1) { col = texelFetch(src, s, 0); break; }
        if (dono(p) == k + 1) {   // a peça saiu daqui: o fundo do lado de onde ela veio
            int sg = d > 0 ? 1 : -1;
            for (int j = 1; j <= 12; j++) {
                ivec2 q = p - ivec2(sg * j, 0);
                if (dono(q) != k + 1) { col = texelFetch(src, q, 0); break; }
            }
            break;
        }
        // nem é dela nem chega a ela aqui: a caixa de outra peça pode cobrir este px (a copa e a haste)
    }
}"""

PASSES = {
    "cena": CENA,
    "luz": LUZ,
    "brilho": BRILHO,
    "borra": BORRA,
    "fim": FIM,
    "fundo": FUNDO,
    "quarto": QUARTO,
    "vento": VENTO,
}
