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
uniform vec2 sol;        // onde fica o sol redondo (cabe inteiro no vão)
uniform float raio_sol, sol_k;  // sol_k: 0 = a lua da arte, 1 = o sol no lugar dela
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
    r = mix(r, mix(1.0, r, smoothstep(210.0, 300.0, ds)), sol_k);
    float v = smoothstep(0.0, 700.0, p.y);
    vec3 c = mix(topo, horizonte, v);
    c = mix(c, mix(predio, horizonte, 0.30), smoothstep(0.97, 0.66, r) * smoothstep(340.0, 400.0, p.y));
    c = mix(c, mix(horizonte, disco, 0.35), smoothstep(1.15, 1.6, r) * 0.6);
    c = mix(c, disco, smoothstep(2.5, 3.1, r));
    if (sol_k > 0.0) {  // o clarão, em anéis, e o disco
        c = mix(c, disco, sol_k * 0.62 * exp(-pow(max(ds - raio_sol, 0.0) / 95.0, 1.15)));
        c = mix(c, disco * 1.04, sol_k * smoothstep(raio_sol + 1.5, raio_sol - 1.5, ds));
    }
    c = mix(c, janela, smoothstep(0.12, 0.30, s.r - s.g) * smoothstep(340.0, 400.0, p.y));
    return mix(s.rgb, c, mistura);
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
    if (d < 0.1) { c = ceu_em(p); d = 0.0; }
    vec4 e = texture(ela, (p + M) / tt);
    // a sombra pintada dos itens é translúcida
    bool chao = achou == 1 && texture(prof, (q + M) / tt).b > 0.9;  // os pés podem passar da linha de 0.79
    if (e.a > 0.0 && (d < 0.79 || chao)) { c = e.rgb + c * (1.0 - e.a); if (e.a > 0.85) d = DELA; }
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
uniform float nuvens, clarao, teto;  // o céu fechado e a trovoada
uniform float t, pixel, molhado, nevoa, deslav, frestas, contorno, min_ela, vidro, ceu_k, relevo, tem_vivo;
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
        cor *= mix(ceu_k, 1.0, smoothstep(0.52, 0.80, lum(cor)));  // a lua não apaga
        if (nuvens > 0.0 || clarao > 0.0) {  // nuvens só no vão de cima: no de baixo há cidade
            float alto = smoothstep(380.0, 250.0, c.y);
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
            if (ator[i].z <= 0.0) continue;
            // a sombra deitada nasce na sola mais alta do quadro de agora e clareia e amolece com a
            // distância. Com o
            // pé no ar o chão não sobe junto: a silhueta é que começa mais alta, e a sombra se solta do pé
            float alto = pes[i].y, colada = clamp(1.0 - alto / 9.0, 0.0, 1.0);
            float dy = c.y - pes[i].x;
            vec2 q = vec2(c.x - ator[i].w * dy, pes[i].x - dy * 4.6);
            if (dy > -1.0 && abs(q.x - ator[i].x) < ator[i].z + 12.0) {
                float a = 0.0, l = 0.6 + dy * 0.16 + alto * 0.10;
                for (int y = -1; y <= 1; y++) for (int x = -2; x <= 2; x++) {
                    vec2 o = q + vec2(float(x) * l, float(y) * (2.0 + dy * 0.25));
                    // só a dona da sombra: a vizinha tem a dela
                    if (abs(o.x - ator[i].x) < ator[i].z) a += step(0.85, ela_em(o));
                }
                a /= 15.0;
                if (pixel > 0.5) a = step(0.5, a);  // contorno limpo, sem fiapo
                som = max(som, 0.52 * a * mix(1.0, 0.35, clamp(dy / 28.0, 0.0, 1.0)));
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
        luz *= 1.0 - degrau(som, 16.0);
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
    if (piso && molhado > 0.0) {  // o piso espelha o que está em pé nele e as lanternas
        float o = floor(sin(floor(p.y / 4.0) * 1.1 + t * 2.0) * 1.4 + 0.5) * 2.0;
        vec4 e = texture(cena, vec2(p.x + o, 2.0 * 775.0 - p.y - 2.0) / tam);
        if (abs(e.a - DELA) < 0.002)  // ela tem o reflexo dela, mais embaixo: aqui vai o fundo do lado
            e = texture(cena, vec2(p.x - 135.0, 2.0 * 775.0 - p.y - 2.0) / tam);
        // a água quase não pega a cor do quarto (de dia ela puxaria para o verde)
        vec3 r = e.rgb * (mix(amb_cor, vec3(lum(amb_cor)), 0.8) * 0.7 + 0.35);
        for (int i = 0; i < 6; i++) {
            vec2 q = vec2(p.x + o, 2.0 * pes[i].x - p.y);
            if (ator[i].z > 0.0 && p.y > pes[i].x && abs(q.x - ator[i].x) < ator[i].z && ela_em(q) >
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
void main() {
    vec2 p = uv * tam;
    vec2 b = pixel > 0.5 ? (floor(p / 2.0) + 0.5) * 2.0 / tam : uv;
    vec3 g = texture(brilho, b).rgb * forca;
    if (pixel > 0.5) g = floor(g * 22.0 + 0.5) / 22.0;
    vec4 s = texture(cena, uv);
    vec3 c = 1.0 - (1.0 - clamp(s.rgb, 0.0, 1.0)) * (1.0 - clamp(g, 0.0, 1.0));
    if (chuva > 0.0 && s.a < 0.2) {  // só do lado de fora, em duas distâncias
        vec2 q = pixel > 0.5 ? (floor(p / 3.0) + 0.5) * 3.0 : p;
        float g1 = gotas(q + cam * 0.5, 6.0, 110.0, 5.0) * 0.16;
        float g2 = gotas(q + cam * 0.3, 14.0, 190.0, 6.5) * 0.30;
        c += vec3(0.55, 0.62, 0.85) * (g1 + g2) * min(chuva * 1.6, 0.25 + 0.88 * chuva);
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

PASSES = {"cena": CENA, "luz": LUZ, "brilho": BRILHO, "borra": BORRA, "fim": FIM}
