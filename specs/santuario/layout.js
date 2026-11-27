// Layout dos textos do santuário, copiado do artefato 'Santuário em Camadas' v8 (2026-11-26).
// Coordenadas no quadro do mockup 1672×941. Fonte da tabela da tarefa T2 (specs/santuario/tasks.md).
(() => {
  const W = 1672, H = 941;
  const stage = document.getElementById('stage');
  const box = document.getElementById('box');
  const hud = document.getElementById('hud');
  const poster = document.getElementById('poster');

  /* ---------- sample HUD text (positions in the 1672x941 mock-up) ---------- */
  /* Inner boxes measured on the frames layer (1672x941 frame):
     center plate 619-1046 x 20-88 · learning 1079-1315 x 20-84 · clock band 1319-1672 x 7-99
     LED plate 321-472 x 138-171 · Condessa sign 692-957 x 176-204
     MELCHIOR 25-164 | 169-463 x 191-265 · BALTHASAR 25-164 | 172-464 x 290-370 · CASPER 26-164 | 171-470 x 384-470
     SYSTEM ACTIVITY 38-464 x 509-636 · NETWORK 40-464 x 713-853 (title plate above)
     LOAD HISTORY 509-1027 x 682-851 · UNIT SPEC + PILOTS 1069-1405 x 678-870
     player 1364-1645 x 137-291 · radio card 1361-1656 x 392-591 (paper 1500-1622 x 432-548) · footer 62-1672 x 908-941 */
  // [x, y(center), size, kind, text, color, align]
  const T = [
    // header
    [127, 38, 30, 'j', '汎用監視システム'],
    [127, 74, 11, 'm', 'MAGI GAMER // GENERAL PURPOSE MONITORING SYSTEM', 'mu'],
    [832, 43, 17, 'j', '私は、ここにいる。', '', 'c'],
    [832, 69, 11, 'm', '// I AM HERE. · NODE 01 ONLINE', 'mu', 'c'],
    [1145, 42, 17, 't', 'LEARNING'], [1222, 43, 12, 'j', '学習', 'mu'],
    [1145, 66, 11, 'm', 'ENGLISH · B2', 'mu'],
    [1490, 40, 15, 'j', '木曜日', '', 'r'],
    [1490, 67, 11, 'm', 'QUI 26 NOV 2026', 'mu', 'r'],
    [1500, 54, 52, 'c', '16:59'], [1662, 66, 22, 'c', '52', 'pk', 'r'],

    // Condessa sign
    [706, 190, 15, 't', 'CONDESSA', 'pk'], [786, 191, 10, 'm', '· PILOTANDO', 'mu'], [946, 191, 9, 'm', 'ACTIVE', 'gr badge', 'r'],

    // MAGI SYSTEM row
    [40, 155, 20, 't', 'MAGI SYSTEM'], [160, 156, 11, 'j', '● システム監視中', 'gr'],
    [396, 155, 11, 'm', '● 消灯 LED OFF', 'mu', 'c'],

    // MAGI units: name + role in the left box
    [37, 218, 20, 't', 'MELCHIOR', 'vi'], [37, 244, 11, 'm', 'CPU', 'mu'],
    [37, 318, 20, 't', 'BALTHASAR', 'gr'], [37, 344, 11, 'm', 'GPU', 'mu'],
    [37, 415, 20, 't', 'CASPER', 'bl'], [37, 441, 11, 'm', 'MEMORY', 'mu'],

    // SYSTEM ACTIVITY (title inside the box)
    [52, 524, 18, 't', 'SYSTEM ACTIVITY'], [200, 525, 10, 'j', 'システム動作状況', 'mu'],
    [52, 548, 11, 'm', 'FPS', 'mu'], [52, 572, 26, 't', '30'],
    [52, 597, 11, 'm', '↓ 1.4 KB/S  ↑ 508 B/S'],
    [52, 620, 15, 't', 'SIGNAL OK', 'gr'], [140, 621, 10, 'j', 'ゲーム検出', 'mu'],
    [270, 548, 11, 'm', 'MAGI 自己 · USO PRÓPRIO', 'mu'],

    // NETWORK (title on the plate above the box)
    [40, 695, 18, 't', 'NETWORK'], [130, 696, 10, 'j', 'ネットワーク接続', 'mu'], [458, 696, 10, 'j', '接続中 ●', 'gr', 'r'],
    [54, 735, 11, 'm', 'IP', 'mu'], [118, 735, 11, 'm', '192.168.0.212'],
    [54, 755, 11, 'm', 'GATEWAY', 'mu'], [118, 755, 11, 'm', '192.168.0.1'],
    [54, 775, 11, 'm', 'DNS', 'mu'], [118, 775, 11, 'm', '100.100.100.100'],
    [54, 795, 11, 'm', 'MAC', 'mu'], [118, 795, 11, 'm', '3C:7C:3F:A1:09:52'],
    [54, 815, 11, 'm', 'PING', 'mu'], [118, 815, 11, 'm', '12 MS', 'gr'],
    [270, 735, 11, 'm', '↓ 1.4 KB/S', 'gr'], [455, 735, 11, 'm', '↑ 508 B/S', 'pk', 'r'],

    // LOAD HISTORY (title inside the box)
    [522, 698, 18, 't', 'LOAD HISTORY'], [650, 699, 10, 'j', '負荷履歴', 'mu'],
    [880, 698, 10, 'm', '■ CPU', 'vi'], [933, 698, 10, 'm', '■ GPU', 'gr'], [986, 698, 10, 'm', '■ RAM', 'bl'],
    [524, 718, 9, 'm', '100%', 'mu'], [524, 770, 9, 'm', '50%', 'mu'], [524, 822, 9, 'm', '0%', 'mu'],
    [560, 839, 10, 'm', '16:00', 'mu', 'c'], [672, 839, 10, 'm', '16:14', 'mu', 'c'], [784, 839, 10, 'm', '16:29', 'mu', 'c'], [896, 839, 10, 'm', '16:44', 'mu', 'c'], [1000, 839, 10, 'm', '16:59', 'mu', 'r'],

    // UNIT SPEC + PILOTS (one box)
    [1082, 694, 18, 't', 'UNIT SPEC'], [1172, 695, 10, 'j', '動作情報', 'mu'],
    [1082, 714, 10, 'm', 'CPU', 'mu'], [1130, 714, 10, 'm', 'INTEL CORE I5-11400F · 6C/12T'],
    [1082, 729, 10, 'm', 'GPU', 'mu'], [1130, 729, 10, 'm', 'AMD RADEON RX 9060 XT · 16 GB'],
    [1082, 744, 10, 'm', 'M/B', 'mu'], [1130, 744, 10, 'm', 'GIGABYTE Z490 AORUS PRO AX'],
    [1082, 759, 10, 'm', 'RAM', 'mu'], [1130, 759, 10, 'm', '32 GB'],
    [1082, 774, 10, 'm', 'OS', 'mu'], [1130, 774, 10, 'm', 'NOBARA LINUX 44 · 7.2.9'],
    [1082, 801, 18, 't', 'PILOTS'], [1146, 802, 10, 'j', '操縦者', 'mu'],
    [1082, 826, 10, 'm', '01', 'mu'], [1106, 826, 10, 'm', 'DUALSENSE BT'], [1392, 826, 10, 'm', '⚡100% ●', 'gr', 'r'],
    [1082, 848, 10, 'm', '02', 'mu'], [1106, 848, 10, 'm', '未接続 · EMPTY', 'mu'], [1392, 848, 10, 'm', '○', 'mu', 'r'],

    // NOW PLAYING (player)
    [1380, 157, 18, 't', 'NOW PLAYING'], [1632, 158, 10, 'm', '♫ SPOTIFY', 'gr', 'r'],
    [1488, 200, 11, 'm', '— —', 'mu'], [1488, 220, 11, 'm', 'NADA TOCANDO'], [1488, 240, 10, 'm', '00:00 / 00:00', 'mu'],

    // RÁDIO AYANAMI (wooden card): title band on top, news to the left of the paper
    [1378, 414, 17, 't', 'RÁDIO AYANAMI'], [1640, 414, 10, 'm', '◆ LIVE 16:59', 'pk', 'r'],
    [1378, 450, 10, 'm', '◆ ÚLTIMAS', 'pk'],
    [1378, 472, 11, 'm', 'NENHUMA'], [1378, 488, 11, 'm', 'NOTÍCIA AINDA'],
    [1378, 550, 10, 'm', 'DIGA', 'mu'], [1378, 566, 10, 'm', '"NOVIDADES"', 'mu'],

    // footer
    [84, 924, 16, 't', 'MAGI'], [128, 925, 11, 'm', '// MULTI AGENT GUIDANCE INTERFACE', 'mu'],
    [1640, 925, 11, 'm', 'META+M · CONDESSA · PIXEL EDITION', 'mu', 'r'],
  ];
  // MAGI unit stat rows, inside each right box: [box y0, box y1, rows, color]
  const STATS = [
    [191, 265, [['負荷 LOAD', '15%', .15], ['温度 TEMP', '44°C', .44], ['周波 CLOCK', '4.2GHZ', .7]], '#c88bff'],
    [292, 363, [['負荷 LOAD', '67%', .67], ['温度 TEMP', '49°C', .49], ['映像 VRAM', '5.8/16G', .36]], '#6cf08a'],
    [384, 463, [['主記 RAM', '12.6/32G', .39], ['交換 SWAP', '3.1/17G', .18], ['記憶 DISK', '63%', .63]], '#74b9ff'],
  ];
  const SELF = [['CPU', '1%', .01], ['GPU', '6%', .06], ['RAM', '960M', .3], ['VRAM', '0M', 0]];

  const pct = (v, d) => (v / d * 100) + '%';
  const fs = s => (s / W * 100) + 'cqw';
  function put(x, y, size, kind, text, color = '', align = '') {
    const el = document.createElement('div');
    el.className = kind + ' ' + color;
    el.textContent = text;
    el.style.left = pct(x, W); el.style.top = pct(y, H);
    el.style.setProperty('--fs', fs(size));
    el.style.transform = `translate(${align === 'r' ? '-100%' : align === 'c' ? '-50%' : '0'}, -50%)`;
    hud.appendChild(el);
    return el;
  }
  function bar(x, y, w, size, v, color) {
    const bg = document.createElement('div');
    bg.className = 'barx barbg';
    Object.assign(bg.style, { left: pct(x, W), top: pct(y, H), width: pct(w, W), transform: 'translateY(-50%)' });
    bg.style.setProperty('--fs', fs(size));
    const fg = document.createElement('div');
    fg.className = 'barx';
    Object.assign(fg.style, { left: pct(x, W), top: pct(y, H), width: pct(w * v, W), transform: 'translateY(-50%)' });
    fg.style.setProperty('--fs', fs(size)); fg.style.setProperty('--bc', color);
    hud.append(bg, fg);
  }
  T.forEach(a => put(...a));
  STATS.forEach(([y0, y1, rows, color]) => {
    const step = (y1 - y0) / 3.6, top = y0 + step * .9;
    rows.forEach(([lab, val, v], i) => {
      const y = top + i * step;
      put(184, y, 10, 'm', lab, 'mu');
      bar(266, y, 62, 12, Math.max(v, .08), color);
      put(398, y, 10, 'm', val, '', 'r');
    });
    const mid = (y0 + y1) / 2;
    put(432, mid - 9, 14, 'j', '正常', 'gr', 'c'); put(432, mid + 11, 8, 'm', 'NORMAL', 'gr', 'c');
  });
  SELF.forEach(([lab, val, v], i) => {
    const y = 568 + i * 19;
    put(270, y, 10, 'm', lab, 'mu'); bar(315, y, 92, 11, Math.max(v, .04), '#c88bff'); put(455, y, 10, 'm', val, '', 'r');
  });
  // load history chart, inside 509-1027 x 682-851, leaving room for title, y labels and x labels
  const svgNS = 'http://www.w3.org/2000/svg';
  function chart(x, y, w, h, vb, lines, grid) {
    const svg = document.createElementNS(svgNS, 'svg');
    svg.setAttribute('viewBox', `0 0 ${vb[0]} ${vb[1]}`); svg.setAttribute('preserveAspectRatio', 'none');
    Object.assign(svg.style, { left: pct(x, W), top: pct(y, H), width: pct(w, W), height: pct(h, H) });
    for (let g = 0; g <= grid; g++) {
      const l = document.createElementNS(svgNS, 'line');
      const gy = g * vb[1] / grid;
      l.setAttribute('x1', 0); l.setAttribute('x2', vb[0]); l.setAttribute('y1', gy); l.setAttribute('y2', gy);
      l.setAttribute('stroke', '#3b2f5f'); l.setAttribute('stroke-width', '1'); l.setAttribute('vector-effect', 'non-scaling-stroke');
      svg.appendChild(l);
    }
    lines.forEach(([c, d]) => {
      const p = document.createElementNS(svgNS, 'polyline');
      const dx = vb[0] / (d.length - 1);
      p.setAttribute('points', d.map((v, i) => `${i * dx},${vb[1] - v / 100 * vb[1]}`).join(' '));
      p.setAttribute('fill', 'none'); p.setAttribute('stroke', c); p.setAttribute('stroke-width', '2');
      p.setAttribute('vector-effect', 'non-scaling-stroke'); p.setAttribute('stroke-linejoin', 'round');
      svg.appendChild(p);
    });
    hud.appendChild(svg);
  }
  chart(556, 718, 452, 104, [480, 100], [
    ['#6cf08a', [55,40,48,30,62,58,25,30,52,48,60,35,30,72,20,22,28,70,64,26,25,60,58,62,30,34,66,25,22,20,58]],
    ['#74b9ff', [42,41,42,41,40,41,42,41,40,41,40,40,41,40,40,41,40,41,40,41,40,40,41,40,40,41,40,41,40,40,41]],
    ['#c88bff', [18,16,17,15,16,22,24,20,18,17,19,22,25,28,26,15,14,15,16,15,17,16,15,16,17,16,15,16,15,16,17]],
  ], 2);
  // network traffic sparkline, right half of the NETWORK box
  chart(270, 752, 185, 84, [200, 100], [
    ['#6cf08a', [6,5,7,6,5,6,8,6,5,7,6,5,9,7,6,5,6,70,12,6,5,6,7,6,5,8,6,5,6,7,6,5,6,22,8,6,5,6,7,6]],
    ['#ff6ad0', [3,3,4,3,3,3,4,3,3,4,3,3,5,4,3,3,3,20,5,3,3,3,4,3,3,4,3,3,3,4,3,3,3,9,4,3,3,3,4,3]],
  ], 1);

  /* ---------- fonts ---------- */
  const sel = { title: document.getElementById('s-title'), mono: document.getElementById('s-mono'), jp: document.getElementById('s-jp'), clock: document.getElementById('s-clock') };
  const PRESETS = {
    propria:   { title: 'MAGI Pixel', mono: 'MAGI Pixel', jp: 'DotGothic16', clock: 'Jersey 10' },
    atual:     { title: 'Barlow Condensed', mono: 'JetBrains Mono', jp: 'Zen Kaku Gothic New', clock: 'DSEG7 Classic' },
    tudopixel: { title: 'MAGI Pixel', mono: 'VT323', jp: 'DotGothic16', clock: 'MAGI Pixel' },
    google:    { title: 'Jersey 10', mono: 'VT323', jp: 'DotGothic16', clock: 'Jersey 10' },
  };
  function apply() {
    for (const [k, s] of Object.entries(sel)) {
      const [fam, scale, w] = s.value.split('|');
      stage.style.setProperty('--f-' + k, `"${fam}"`);
      stage.style.setProperty('--s-' + k, scale);
      if (k === 'clock') stage.style.setProperty('--w-clock', w || 400);
    }
    const match = Object.entries(PRESETS).find(([, p]) => Object.entries(p).every(([k, f]) => sel[k].value.startsWith(f + '|')));
    document.querySelectorAll('#presets button').forEach(b => b.setAttribute('aria-pressed', String(!!match && b.dataset.p === match[0])));
  }
  document.querySelectorAll('#presets button').forEach(b => b.addEventListener('click', () => {
    const p = PRESETS[b.dataset.p];
    for (const [k, f] of Object.entries(p)) {
      const opt = [...sel[k].options].find(o => o.value.startsWith(f + '|'));
      if (opt) sel[k].value = opt.value;
    }
    apply();
  }));
  Object.values(sel).forEach(s => s.addEventListener('change', apply));
  apply();

  /* ---------- specimen ---------- */
  const SPEC = [
    ['MAGI Pixel', 'Própria, rascunho', 'mine', 400, 1, 'MAGI SYSTEM · RÁDIO AYANAMI · <span>16:59</span> · NOTÍCIAS 100%', true],
    ['Barlow Condensed', 'Títulos do HUD hoje', 'now', 600, 1.05, 'MAGI SYSTEM · RÁDIO AYANAMI · <span>16:59</span> · NOTÍCIAS 100%'],
    ['DSEG7 Classic', 'Relógio do HUD hoje', 'now', 700, .8, '<span>16:59</span> 52 · 26.11.2026'],
    ['Jersey 10', 'Pixel condensada (Google)', 'px', 400, 1.3, 'MAGI SYSTEM · RÁDIO AYANAMI · <span>16:59</span> · Notícias 100%'],
    ['Pixelify Sans', 'Pixel arredondada (Google)', 'px', 500, .95, 'MAGI SYSTEM · RÁDIO AYANAMI · <span>16:59</span> · Notícias 100%'],
    ['Silkscreen', 'Pixel larga (Google)', 'px', 400, .78, 'MAGI SYSTEM · RÁDIO AYANAMI · <span>16:59</span>'],
    ['JetBrains Mono', 'Textos do HUD hoje', 'now', 400, .62, 'IP 192.168.0.212 · nada tocando · diga "novidades" · ↓ 1.4 KB/s'],
    ['VT323', 'Terminal pixel (Google)', 'px', 400, .85, 'IP 192.168.0.212 · nada tocando · diga "novidades" · ↓ 1.4 KB/s'],
    ['Zen Kaku Gothic New', 'Japonês do HUD hoje', 'now', 500, .8, '汎用監視システム · 私は、ここにいる。 · 正常'],
    ['DotGothic16', 'Japonês pixel (Google)', 'px', 400, .8, '汎用監視システム · 私は、ここにいる。 · 正常'],
  ];
  const tagTxt = { mine: 'própria', now: 'atual', px: 'pixel' };
  const spec = document.getElementById('spec');
  SPEC.forEach(([fam, note, tag, w, s, html, mine]) => {
    const r = document.createElement('div');
    r.className = 'row' + (mine ? ' mine' : '');
    r.innerHTML = `<div class="who"><b>${fam}<span class="tag ${tag}">${tagTxt[tag]}</span></b><small>${note}</small></div><div class="sample" style="font-family:'${fam}',monospace;font-weight:${w};font-size:calc(${s} * clamp(20px, 2.6vw, 39px))">${html}</div>`;
    spec.appendChild(r);
  });

  /* ---------- modes, layers, parallax ---------- */
  const l1 = document.getElementById('l1'), l2 = document.getElementById('l2');
  const modes = { montado: document.getElementById('m-montado'), explodido: document.getElementById('m-explodido'), comparar: document.getElementById('m-comparar') };
  const wipeRow = document.getElementById('wiperow'), wipe = document.getElementById('wipe');
  const hint = document.getElementById('hint'), par = document.getElementById('cpar');
  let mode = 'montado';
  const hints = {
    montado: 'Troque as fontes acima e veja no HUD inteiro. Os textos são exemplos do HUD atual; no app eles vêm ao vivo.',
    explodido: 'Céu atrás, ambiente no meio, molduras na frente e o texto por cima de tudo.',
    comparar: 'Arraste para comparar com a imagem original, a que veio com o texto pintado.'
  };
  function setMode(m) {
    mode = m;
    for (const [k, b] of Object.entries(modes)) b.setAttribute('aria-pressed', String(k === m));
    stage.classList.toggle('exploded', m === 'explodido');
    stage.classList.toggle('compare', m === 'comparar');
    wipeRow.classList.toggle('on', m === 'comparar');
    hint.textContent = hints[m];
    resetPar();
  }
  for (const [k, b] of Object.entries(modes)) b.addEventListener('click', () => setMode(k));
  [['c1', 'l1'], ['c2', 'l2'], ['c3', 'l3'], ['c4', 'hud'], ['c4', 'poster']].forEach(([c, l]) => {
    document.getElementById(c).addEventListener('change', e => document.getElementById(l).classList.toggle('off', !e.target.checked));
  });

  function setWipe() { box.style.setProperty('--wipe', wipe.value + '%'); stage.style.setProperty('--wipe', wipe.value + '%'); }
  wipe.addEventListener('input', setWipe); setWipe();
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  function resetPar() { l1.style.transform = ''; l2.style.transform = ''; }
  box.addEventListener('pointermove', e => {
    if (mode !== 'montado' || !par.checked || reduce) return;
    const r = box.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width - .5, y = (e.clientY - r.top) / r.height - .5;
    l1.style.transform = `scale(1.03) translate(${-x * .9}%, ${-y * .5}%)`;
    l2.style.transform = `translate(${-x * .25}%, ${-y * .15}%)`;
  });
  box.addEventListener('pointerleave', resetPar);
  par.addEventListener('change', resetPar);
})();
