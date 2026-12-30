# MAGI Gamer (HUD)

Painel estilo NERV/MAGI que cobre o monitor secundário enquanto eu jogo. É a "tela" onde o
assistente Magui vai morar (ver `specs/magi-assistant/`).

## O que faz

- FPS do jogo (via log em tempo real do MangoHud), CPU/GPU/VRAM/RAM, controles conectados,
  specs do PC, gráfico de histórico.
- Clique em MELCHIOR / BALTHASAR / CASPER: consumo por aplicativo (CPU, GPU, memória).
- Tema segue a cor da placa-mãe no OpenRGB (botão RGB SYNC liga/desliga).
- Tela de ociosidade estilo title card do Evangelion (Meta+M alterna, com cortina animada).
- Troca as cenas do Wallpaper Engine por um print delas enquanto aberto (libera ~580 MB de VRAM).
  A volta é garantida: ao fechar (sinais, closeEvent), pelo `gamerhud` bin e pelo vigia, que roda
  `--restore` se o HUD não está aberto e alguma tela ficou presa num print, mesmo sem
  `wallpaper_state.json`. `GAMERHUD_NO_WALLPAPER=1` (ou offscreen) não toca no papel de parede.
- Vigia (`gamerhud-watch.py`) abre o HUD quando um jogo começa e fecha quando termina.

## Arquivos

| Arquivo | Papel |
| --- | --- |
| `gamerhud.py` | O HUD (PySide6, desenhado na CPU). `--restore`, `--toggle-rgb`, `--install-icons` |
| `gamerhud-watch.py` | Vigia de jogos (Steam `reaper SteamLaunch` + logs do MangoHud) |
| `orgb.py` | Cliente mínimo do SDK do OpenRGB (só leitura de cores) |
| `magi-view.py` | Meta+M: abre o HUD ou alterna painel completo / tela de ociosidade |
| `alternar.py` | Lógica dos atalhos Meta+M e Meta+O (`condessa-alternar`) |
| `steam-mangohud.sh` | Abre a Steam com o MangoHud pré-carregado |
| `system/` | Templates de config do sistema (`@HOME@` vira a home no install) |
| `install.sh` | Instala tudo: link do código, menu, autostart, MangoHud, regra do KWin, atalho |

## Instalar

```bash
./hud/install.sh
```

`~/.local/share/gamerhud` vira um link para esta pasta, então editar aqui já vale.

## Overlay da Condessa

- Card pequeno com o rosto dela por cima do desktop (`condessa_overlay.py`): moldura na cor do
  humor e placa `CONDESSA` + estado; sobe sozinho no login (autostart).
- Ligar/desligar: `condessa-overlay` (ou "Condessa (overlay)" no menu); de vez: `ligado = false`.
- Mover: arraste com o **botão esquerdo** (no card) ou do meio; clique simples continua reação.
  Ao soltar ela **gruda** no ponto de encaixe mais perto (4 cantos + meio de cada borda, em
  qualquer monitor, margem 24 px, sem cobrir o painel). Botão direito → "Grudar em ▸" faz o mesmo
  sem arrastar. O ponto fica em `~/.local/state/magi/overlay-pos.json` (`{"tela", "ancora"}`).
- Plataforma: roda no **XWayland** por padrão (o app se posiciona; o Wayland nativo não deixa).
  Para o nativo: `MAGI_OVERLAY_WAYLAND=1` ou `plataforma = "wayland"` (sem encaixe; o KWin lembra
  a posição pela regra `condessa-overlay-rule`).
- Config: `~/.config/magi/overlay.toml`, tabela `[overlay]` (canto, margem, tamanho, fundo,
  `estilo = "card" | "solto"`, `plataforma`, `encaixe = true`, `ancoras = [...]` para limitar os
  pontos, ligado). `solto` = só o rosto, sem moldura (o antigo).
- O que ela fala aparece numa caixa ao lado do cartão, no ritmo da voz, e fecha sozinha depois do tempo
  de ler (o clique atravessa a caixa). `fala = false` desliga; só no estilo `cartao`.
- Some em até 1 s com o HUD aberto (vê a trava `hud.lock` na hora) e, em jogo, vai para o mesmo
  ponto no outro monitor; com um monitor só, some até o jogo fechar.

### Atalhos HUD ↔ overlay

- **Meta+M**: HUD fechado → abre o HUD; aberto → alterna painel completo ↔ tela de ociosidade.
- **Meta+O** (`condessa-alternar`): HUD aberto → fecha o HUD e mostra o overlay (uma instância só);
  HUD fechado → liga/desliga o overlay. Lógica em `alternar.py`.
- O Meta+O vem do `X-KDE-Shortcuts=Meta+O` de `condessa-alternar.desktop` (sem D-Bus): rode
  `hud/install.sh` e relogue. Se não pegar: Configurações do Sistema → Teclado → Atalhos →
  "Adicionar novo" → Aplicativo → "Condessa: alternar HUD e overlay" (busque `condessa-alternar`)
  → defina Meta+O.

## Ajustes manuais fora do repo

- Plugin do Wallpaper Engine para KDE: a pausa de 5 s ao carregar cena vira 0,5 s
  (o vigia reaplica sozinho; backup em `main.qml.orig-gamerhud`).
- Dead Cells: `deadcells.sh` mantém só o MangoHud no `LD_PRELOAD`
  (backup `deadcells.sh.orig-gamerhud`; a Steam desfaz se verificar os arquivos).

## Configuração

`~/.config/gamerhud/settings.json`: `ui` (`wired` | `eva`), `rgb_sync`, `view` (`full` | `idle`),
`transition`, `wallpaper` (`still` | `pause` | `off`), `auto_open`, `auto_close`.

## Tema "wired" (padrão) e tema eva

`"ui": "wired"` (ou ausente) desenha o redesign do `docs/design/MAGI-HANDOFF.md` (módulos em
`hud/wired/`); `"ui": "eva"` volta ao painel NERV antigo. A troca vale na hora (o HUD relê o
settings.json pelo mtime). Meta+M alterna Painel completo ↔ Tela de espera nos dois temas, com a
mesma cortina.

No wired o HUD não tem quadros de animação: um batimento por segundo coleta os dados e redesenha
só as regiões que mudaram, e o mascote pede quadros sozinho (até 30/s acordada, 1 a cada 4 s
dormindo). Medido offscreen por 60 s: ~1,5% de um núcleo no painel completo e ~0,3% na espera
(~2,6% / ~1,0% com a Magui falando); meta do R23.8: 10% / 3%.

Cliques no Painel completo:

- **LED** (消灯 OFF / 点灯 ON): liga/desliga o RGB Sync (`rgb_sync`, persistido). Ligado, as
  unidades MAGI, o rubor do mascote e o trilho da espera usam a cor atual do OpenRGB; sem resposta
  do OpenRGB volta ao visual off e avisa no rodapé.
- **Anterior / tocar-pausar / próxima** no Now playing: Spotify por MPRIS.
- **Cards CPU / GPU / RAM**: painel de consumo por processo sobre o "cam 01"; clique nele fecha.
- **Mascote**: push-to-talk da Magui.

A Magui (socket do HUD) muda a expressão, a boca, a legenda e o termômetro de humor (0–4, ao
lado do mascote; discreto na tela de espera). O rodapé mostra jogo detectado/fechado, troca de
faixa, Magui ativada e alertas.

`hud/tools/wired_hud.py shots|bench` monta o HUD real offscreen (sem gravar settings) para gerar
PNGs em `~/.cache/gamerhud/wired-demo/` e medir a CPU.
