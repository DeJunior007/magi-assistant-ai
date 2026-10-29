# Brainstorm — Condessa como *desktop pet* (corpo em camadas de verdade)

Data: 2026-10-29 · Estado: **ideias para o Pedro aprovar** (nada implementado; sem SDD ainda).
Pedido: o overlay da Condessa vira um *desktop pet* no estilo da Capri AI, e o corpo é refeito
como um **bonecão zero** (corpo base neutro) com roupas, cabelo e feições por cima como peças
independentes, mais braços e cabeça recortados com pivô para **mudar de postura**. Acréscimo do
Pedro: *"talvez até mudássemos pra ela ser mais chibi pra facilitar"*.

---

## 1. Onde estamos hoje (o que se aproveita)

- **Arte**: `~/.local/share/magi/condessa/` tem 17 camadas em `parts/` (back, tail, arm_l/r, body,
  head, bangs, clip…), 26 olhos e 20 bocas (IDs da checklist B*/C*/F*), todas **PNG 1024² de
  quadro inteiro**. Foram fatiadas de uma arte única de IA: cada camada é um recorte "clonado" da
  mesma pintura, então **o que fica atrás de outra peça não existe** (ombro sob o cabelo, tronco
  sob o braço). Por isso girar um braço mais que poucos graus abre buraco.
- **Enquadramento**: é **meio corpo**. `body.png` vai de y≈594 até a borda de baixo, e `arm_l`
  também é cortado na borda (bbox até y=1017). **Não há pernas nem mãos inteiras.** Sentar,
  pendurar, deitar ou dançar exige arte nova de corpo inteiro. A arte atual serve de **referência
  de personagem** (cores, cabelo, roupa, rosto), não de peça.
- **Código que fica**: a máquina de estados e o `portrait.toml` (estados → olhos/boca/piscada,
  boca pela voz, olhares), os efeitos (`_fx_sweat`, `_fx_zz`…), o renderer GL com malhas
  (`renderer = "gl"`), a janela sem moldura com `setMask` da silhueta e o `decidir_lugar` com
  hud/jogo (`hud/condessa_overlay.py`), a regra do KWin por `kwriteconfig6` (`hud/install.sh`),
  e no Android o módulo `retrato` (`Manifesto.kt`, `PortraitToml.kt`, `Animador.kt`) alimentado
  pelo pacote que a Ayanami publica (`PUT /v1/retrato`, WebP 512/768).
- **Ambiente conferido**: Nobara/Fedora 44, Qt 6.11.2, `python3-pyside6` 6.11.2 do sistema (mesma
  versão do Qt do sistema), **`layer-shell-qt` 6.7.4 instalado, com o módulo QML
  `org.kde.layershell`** e o plugin `wayland-shell-integration/liblayer-shell.so`; GPU Radeon RX
  9060 XT.

## 2. A referência: Capri AI (sigmasheron)

- Companheira de desktop **grátis / pague quanto quiser**, para **Windows, macOS e Linux**
  (`.tar.xz` de ~95 MB, roda o binário `asistente-escritorio`). A página não diz o motor nem o
  formato do modelo.
- Visual: menina **3D low-poly de polígonos vermelhos** com efeito *glitch* retrô.
- Comportamentos: **flutua** pela tela, **pendura na borda de cima**, **senta**, **dança**,
  **deita**, **troca de roupa** (banho de espuma, cyberpunk, líder de torcida…).
- **Modo jogo**: vai para um canto e fica **calada** em jogo/tela cheia; pode ficar visível por
  cima do jogo ou ser presa num ponto.
- **Comenta a tela** quando pedido, toca/pausa mídia, abre páginas e pesquisa; funciona com LLM
  local (Ollama) e outros; vozes em vários idiomas.
- Comentário de usuário: no Linux, **clique direito e arrastar deram problema**, justamente o
  ponto difícil no Wayland (§6).

O que tiramos dela: o **repertório de posturas** e o **modo jogo**. O resto (voz, LLM, olhar a
tela, ações) a Magui já tem ou tem melhor.

## 3. Chibi muda a conta (acréscimo do Pedro)

Proporção chibi/SD = **2 a 3 cabeças** de altura (a atual é ~6–7). Num pet de **200–320 px** de
altura, isso pesa muito:

| Aspecto | Proporção normal | Chibi (2–3 cabeças) |
|---|---|---|
| Rosto no tamanho de pet | olhos de ~6 px, expressão some | rosto ≈ 40% da altura, expressão legível |
| Rig 2D | cotovelo, joelho, pulso, mão: ~18 ossos | membros **rígidos de uma peça**: ~10 ossos |
| Posturas 2D | dobrar membro com malha (difícil) | **trocar a peça** (perna "sentada", braço "pendurado") |
| Roupa por *outfit* | 12–20 peças casando com ombro/cotovelo | **6–8 peças** (tronco, saia, 2 mangas, sapatos, acessório) |
| Arte com IA | anatomia erra fácil | folhas de modelo chibi saem bem; erro pequeno não aparece |
| Encomenda | meio corpo Live2D US$ 300–1000+ | chibi US$ 50–500 (ex.: 500 € com rig) |
| 3D VRM | VRoid nativo, poses VRMA funcionam | VRoid **não faz chibi bem** (base de "bodysuit", roupa pintada, animações prontas quebram); precisa Blender |

Conclusão: **chibi simplifica muito o 2D e complica o 3D.** Chibi + 2D recortado é o caminho mais
barato para ter **todas** as posturas da Capri. Um "semi-chibi" (4–5 cabeças) é o meio-termo se
for 3D.

Ferramentas/referências de chibi: Shimeji (o clássico de pet que anda pelas bordas, 100% troca de
quadro), folhas de "chibi model sheet" para pedir à IA (frente, 3/4, costas, mãos), bases chibi
para VRoid no Booth (pagas) e o **V-Chibi Studio** (Windows, converte um VRM para ~3 cabeças com
um botão, VRM 0.x e 1.0).

## 4. Comparação das tecnologias

Legenda de trabalho de arte do Pedro: **B** baixo (≤ 15 h), **M** médio (15–40 h), **A** alto
(> 40 h ou exige aprender ferramenta profissional).

| | 1. Rig 2D recortado próprio (Qt) | 2. Live2D Cubism | 3. Inochi2D | 4. Spine / DragonBones | 5. 3D VRM (VRoid) |
|---|---|---|---|---|---|
| Ideia | peças PNG + ossos com pivô + troca de peças, formato nosso (TOML/JSON) | malhas deformadas por parâmetros; padrão dos VTubers | "Live2D livre" | esqueleto 2D com malhas e *skins* | modelo 3D glTF com corpo/cabelo/roupa/rosto separados |
| Licença | nossa | Editor PRO por assinatura (indie: < ¥10 mi/ano; 2024: a partir de ¥2.280/mês). SDK grátis para indivíduo/pequena empresa | BSD-2; Creator US$ 30 no itch (fonte aberta) | Spine: Essential US$ 69–99 / Pro US$ 369–439, compra única, runtime incluso. DragonBones: grátis, **abandonado** | VRoid Studio grátis; three-vrm MIT; formato VRM aberto |
| Editor no Linux | não precisa (TOML + ferramenta nossa de pivôs) | **não** (Windows/macOS; Wine sem garantia) | **sim**, nativo | Spine **sim** (Java). DragonBones não | VRoid: Windows/macOS (Steam/Proton possível); Blender nativo |
| Runtime PC Qt/Wayland | **QPainter/portrait_gl já existentes** | SDK Native C++ (sem Python; precisaria *binding*) ou SDK Web em QtWebEngine | lib em D; inox2d (Rust) **protótipo**, MeshGroup não renderiza | spine-cpp (C++ → *binding*) ou spine-ts em QtWebEngine | three-vrm em QtWebEngine/QML, ou Godot (Wayland sem *passthrough* confiável) |
| Android/TV | Compose Canvas (transformações afins; `drawVertices` p/ malha), estende o `retrato` | SDK for Java/Android oficial | nada maduro | spine-android oficial | three-vrm em WebView (mesmo JS do PC) ou Filament (sem MToon/SpringBone, teria que fazer) |
| Posturas (sentar, pendurar, deitar) | **sim, com chibi + troca de peça** | difícil: Live2D é feito para busto de frente; corpo inteiro = rig enorme | idem Live2D | **sim**, é o forte do Spine | **sim**, nativo (ossos humanoides + VRMA/Mixamo) |
| Troca de roupa | *slots*/skins nossos | por parâmetro de visibilidade; cada roupa é rig extra | idem | *skins* nativos | nativo no VRoid; roupa nova = textura/malha |
| Física cabelo/roupa | mola simples por mecha (fazemos) | física embutida (boa) | embutida | física embutida (4.2) | **SpringBone** embutido no VRM |
| Expressões/lip-sync | trocar olho/boca (já temos) | parâmetros (o melhor do 2D) | parâmetros | anexos/malha | *blendshapes* padrão: blink, aa/ih/ou/ee/oh, happy… |
| Reaproveita arte atual | como **referência**; peças, não (meio corpo, clonadas) | não | não | não | não (só como referência) |
| Arte do Pedro | **M** (chibi: 35–50 PNGs com IA + repintar ocultos) | **A** (80–150 camadas + rig profissional) | **A** | M/A (peças + rig no editor) | **M** no VRoid (sliders + texturas); **A** se chibi custom em Blender |
| Encomenda (média) | arte chibi em camadas US$ 150–600 | chibi 500 €, corpo inteiro US$ 600–3000, roupa extra ~US$ 300 | rara | rigger Spine US$ 200–1000 | VRoid custom US$ 50–300; 3D anime Blender US$ 500–2000+ |
| Combina com a Capri | 2D, mas todas as posturas | não (estático de frente) | não | sim | **sim** (é o que ela é) |
| Risco | escrevemos o motor (pequeno) | licença + Linux + C++ | projeto parado/imaturo | C++/web, custo | motor web dentro do Qt, peso, chibi ruim no VRoid |

**Eliminados**: DragonBones (abandonado), Inochi2D (runtime imaturo, sem Android). **Live2D** é a
melhor animação facial 2D que existe, mas é feita para busto de frente, não para pet que senta e
pendura, o editor não roda no Linux e o rig é o item mais caro de encomendar. **Spine** é bom e
barato, mas a vantagem dele (malhas, editor) pesa pouco se for chibi com troca de peças.

## 5. Recomendação — dois caminhos

### Caminho rápido: "Chibi recortada" (2D cutout próprio, ~3–4 semanas de código)

1. **Arte nova chibi (2,5–3 cabeças) em camadas de verdade**, todas pintadas **inteiras**, sem
   buraco atrás de nada:
   - *Bonecão zero* (corpo neutro, roupa colante/"pele" neutra): cabeça, pescoço, tronco, quadril,
     braço ×2, mão ×2 (aberta, punho, apontando), perna ×2 (em pé, sentada, balançando).
   - Rosto por cima: olhos (aberto, meio, fechado, feliz ^^, susto, sono…), sobrancelha (5),
     boca (6 visemas + 4 expressões), *blush*.
   - Cabelo: trás, franja, 2 laterais, 2–4 mechas soltas (para física).
   - Roupa = *outfit* de 6–8 peças que casam com os mesmos pivôs (tronco, saia/short, manga ×2,
     sapato ×2, acessório). Começa com **1 roupa padrão + 1 pijama** (dormir).
   - 3 ângulos de cabeça (frente, 3/4 esq, 3/4 dir), reaproveitando a ideia do `condessa-angulos`.
2. **Formato `rig.toml`**: ossos (pai, pivô, ângulo de repouso), *slots* com ordem Z, *skins*
   (roupas) e *clips* de animação por chaves (rotação/deslocamento/troca de peça, *easing*).
   Atlas WebP gerado por script. Pivôs marcados numa ferramentinha nossa (clicar no PNG).
3. **Renderer**: o `PartsPortrait`/`portrait_gl` vira um *player* de esqueleto (transformações afins
   por osso; malha só onde precisar, ex.: saia). Mola amortecida por mecha de cabelo/fita.
4. **Janela pet** pela camada *layer-shell* (§6), monitor inteiro, entrada só na silhueta.
5. **Android/TV**: o mesmo `rig.toml` + atlas viajam no pacote da Ayanami (manifesto §4.1 ganha
   versão nova); o `Animador.kt` ganha o *player* em Compose Canvas.

Por que primeiro: usa tudo o que já existe (estados, efeitos, voz, GL, pacote, Android), não tem
licença, roda nativo no Wayland, e o chibi deixa a arte ao alcance do Pedro com IA.

### Caminho definitivo: "Condessa VRM" (3D, ~6–10 semanas, só se ele quiser o visual Capri)

1. Modelo **VRoid Studio** (corpo base + cabelo + roupas + rosto nativamente separados; roupas
   trocáveis), proporção **semi-chibi 4–5 cabeças** (no VRoid, com sliders; chibi extremo exige
   Blender ou o V-Chibi Studio).
2. **Um único motor web** (three.js + `@pixiv/three-vrm`, MIT): SpringBone para cabelo/roupa,
   *expressions* para olhos/boca/emoções, `lookAt`, clipes **VRMA** e Mixamo retargetados.
3. PC: página local num `WebEngineView` QML transparente dentro da janela *layer-shell*; o Python
   manda estado/visema por `QWebChannel`. Android e TV: a **mesma página** num `WebView`
   transparente. Uma base de código de animação para os três.
4. Custo: QtWebEngine (~Chromium, +150–250 MB RAM), GPU sempre ligada, chibi pior que no 2D.
   Godot (godot-vrm) foi descartado como janela porque o *passthrough* do mouse no Wayland não é
   confiável e ele não fala *layer-shell*.

Se o Pedro escolher chibi 2D (pergunta 1), **o caminho rápido pode ser o definitivo**; aí a
"evolução" é só malha nas peças e mais roupas, não trocar de motor.

## 6. Pet no KDE Plasma 6 Wayland, sem D-Bus no KWin

- **Janela**: usar o protocolo **wlr-layer-shell** (o mesmo dos painéis do Plasma) pelo
  `layer-shell-qt` já instalado. Com `python3-pyside6` do sistema dá para carregar o QML
  `org.kde.layershell` (`LayerShell.Window.layer: LayerOverlay`, âncoras nas 4 bordas,
  `keyboardInteractivity: None`, `exclusionZone: -1`, `scope: "condessa-pet"`). Isso dá: sem
  moldura, **nunca pega foco**, fica **acima de tudo, inclusive jogo em tela cheia** (camada
  *overlay*), e não aparece na barra de tarefas. Exemplo real: KOverlay (Qt 6 + LayerShellQt,
  testado em Fedora KDE). **Atenção**: o PySide6 do `uv` (pip) traz Qt próprio e não carrega o
  plugin do sistema; o processo do pet tem que rodar no Python do sistema (ou compilar o
  layer-shell-qt contra o Qt do pip). Validar num *spike* de 1 dia.
- **Mover pela tela**: no Wayland comum (xdg-shell) o app **não escolhe a própria posição**; por
  isso o overlay de hoje depende da regra do KWin. Solução: a superfície cobre **o monitor
  inteiro, transparente**, e a Condessa anda **dentro dela**. Bordas da tela = bordas da
  superfície, então flutuar, andar no rodapé, sentar na barra e **pendurar no topo** são só
  coordenadas. Alternativa: superfície pequena movida por `margins` do layer-shell (também sem
  D-Bus; mais leve, mas cada passo é um *configure*).
- **Clicar através**: `QWindow::setMask` no Wayland vira **região de entrada** (o overlay atual já
  faz isso, ≤ 1×/s). Para pet que anda, atualizar a máscara a cada ~100 ms com o *bbox* da pose
  (não por pixel). Cuidado conhecido: chamar antes do `show()` falha.
- **Ficar acima dos jogos**: camada *overlay* resolve; a regra `above=true` atual **não** passa por
  cima de tela cheia ativa. Por cima do jogo o KWin perde o *direct scanout* (custo pequeno de
  latência); por isso o **modo jogo** encolhe para um canto, baixa para ~10–15 fps e cala, como na
  Capri, e há opção de sumir em jogo competitivo. O `jogo_aberto`/`decidir_lugar` atual decide.
- **O que o Wayland não deixa (e não vamos contornar com D-Bus)**:
  - **Posição global do mouse** fora da silhueta: o cliente só recebe o ponteiro quando ele está
    sobre a região de entrada. "Olhar o cursor" pela tela toda **não dá**; ela olha para o
    cursor só quando ele chega perto/em cima dela, e no resto olha para eventos (painel do HUD,
    notificação, para baixo quando "lê").
  - **Geometria das outras janelas** (sentar em cima da barra de título, estilo Shimeji): só um
    script do KWin saberia, e carregá-lo/conversar com ele cai em D-Bus. Fora do MVP; só bordas
    da tela.
  - **Arrastar**: com o ponteiro sobre ela, arrastar dentro da superfície é nosso (não é *move*
    de janela), então funciona; só não atravessa monitores sem trocar de superfície.
- **Desempenho**: superfície 2560×1440 transparente redesenhando inteira a 60 fps é desperdício.
  Redesenhar só o retângulo da pose (QWidget `update(rect)` ou cena QML pequena), 30 fps parada,
  60 fps em movimento, 10–15 fps em jogo. Meta herdada do overlay: ≤ 3% de CPU parada.

## 7. Animação: física, lip-sync, piscada, olhar, estados

- **Física**: 2D = mola amortecida (ou cadeia Verlet de 2–3 segmentos) por mecha de cabelo, fita
  e barra da saia, movida pela aceleração da cabeça/corpo; ao ser arrastada e solta, a física dá
  o "balanço" de graça. 3D = SpringBone do VRM.
- **Lip-sync com Kokoro**: hoje a boca vem do volume (3 bocas C1–C3). Próximo passo:
  **visemas A/I/U/E/O/fechada** a partir dos fonemas que o Kokoro já gera (ele prevê duração por
  fonema; em inglês o pacote expõe *timestamps*, em pt-BR teríamos que expor o `pred_dur` na
  nossa chamada). Plano B: Rhubarb Lip Sync no WAV (offline, modelo acústico inglês; aceitável).
  Mistura: forma pelo fonema, abertura pelo volume. Os mesmos visemas servem para VRM
  (`aa/ih/ou/ee/oh`).
- **Piscada**: intervalo aleatório 2–6 s, 10% de piscada dupla, piscada ao virar a cabeça.
- **Olhar**: ver limite do Wayland acima; *saccades* pequenas aleatórias em *idle*.
- **Estados** (os do `portrait.toml` + os de pet): `dormindo`, `idle`, `ouvindo`, `pensando`,
  `falando`, `feliz/confusa/alerta` (efeitos atuais), e o *overlay* de lugar `jogo`, `arrastada`,
  `caindo`.

## 8. MVP de poses e animações

Poses (chave = troca de peças + ossos):
1. **Flutuando em pé** (idle: respiração, balanço senoidal, mechas balançando).
2. **Sentada na borda de baixo** (pernas balançando).
3. **Pendurada no topo** pelas mãos (corpo balança, pernas soltas).
4. **Deitada de bruços** no rodapé (pés batendo), vira a pose de sono com `zz`.
5. **Pensando**: mão no queixo, olhos para cima (`B13`).
6. **Falando**: gesto de mão leve + visemas.
7. **Arrastada**: segura pelo mouse, cara de susto, pernas balançando; ao soltar, cai e quica.
8. **Modo jogo**: encolhida no canto, sentada, quieta, olhos semicerrados.

Animações de transição/ação: andar flutuando de um ponto a outro; subir até o topo e se pendurar;
dancinha de 4–8 s (2 *loops*, toca quando há música pelo MPRIS do player, que é D-Bus de sessão,
não do KWin); troca de roupa com "puf" de fumaça; acordar/espreguiçar; aceno quando o Pedro chega
(login/volta da tela bloqueada).

Comportamento autônomo: a cada 30–120 s sem fala, sorteia uma micro-ação (mudar de lugar, sentar,
deitar, olhar em volta), nunca durante fala/escuta; à noite dorme deitada.

## 9. Como gerar as peças

- **Chibi 2D com IA + retoque (Pedro)**: gerar uma *model sheet* chibi da Condessa a partir da arte
  atual; depois gerar/repintar **cada peça separada e inteira** (inpainting das áreas que ficavam
  ocultas), em pose T neutra; acertar no Krita (nativo no Linux). ~15–30 h. É a diferença em
  relação ao "clonar": cada peça é desenhada inteira, não recortada da pintura pronta.
- **Encomenda 2D**: artista de chibi em camadas para rig (pedir PSD com peças inteiras, pivôs e
  sem sombra "assada" entre peças): US$ 150–600 base, roupa extra US$ 50–300.
- **VRoid manual (Pedro)**: corpo, rosto, cabelo por mechas, roupas com editor de textura; IA só
  para texturas de roupa. ~10–25 h, roda no Windows/macOS (Proton é tentativa).
- **Encomenda 3D**: VRoid customizado US$ 50–300; modelo anime em Blender (chibi de verdade, com
  *blendshapes* e física) US$ 500–2000+.

## 10. Android e TV

- O rig (2D) ou o VRM (3D) é **um artefato só**, publicado pela Ayanami como o retrato hoje
  (`PUT /v1/retrato` → pacote versionado), consumido pelo `retrato` do app e pela TV.
- 2D: `rig.toml` + atlas WebP 512/768; *player* em Compose Canvas (afim por peça); o
  `Animador.kt` atual vira o controlador de estados do *player*.
- 3D: `WebView` transparente com a mesma página three-vrm do PC; ou Filament, que exigiria
  implementar MToon e SpringBone (não vale).
- Pet no celular (balão flutuante por cima de apps, `SYSTEM_ALERT_WINDOW`) fica para depois.

## 11. Perguntas para o Pedro (sim/não)

Estilo
1. Ela vira **chibi** (2,5–3 cabeças)?
2. Se não for chibi total, aceita **semi-chibi** (4–5 cabeças)?
3. O pet é **2D** (desenho recortado, como hoje)? (Não = 3D estilo Capri/VRM.)
4. Topa **abandonar a arte atual como peça** e usá-la só como referência para a arte nova?
5. Quer manter os **3 ângulos de cabeça** (frente e 3/4) no MVP?

Quem faz a arte
6. **Você mesmo** faz as peças com IA + retoque no Krita?
7. Topa **pagar um artista** (2D chibi ~US$ 150–600, ou 3D VRoid ~US$ 50–300)?
8. Se for 3D: você faria o modelo no **VRoid Studio** (Windows/macOS ou Proton)?
9. Aceita **assinatura do Live2D** se um artista entregar nesse formato? (Recomendo não.)

Roupas
10. **Troca de roupa** entra no MVP?
11. Começa com **2 roupas** (padrão + pijama para dormir)?
12. Roupa troca **sozinha** por contexto (noite → pijama, jogo → "gamer", data → festiva)?

Comportamento de pet
13. Ela **anda sozinha** pela tela (muda de lugar sem ser chamada)?
14. Pode **pendurar no topo** e **sentar no rodapé/barra**?
15. Pode ser **arrastada** com o mouse (e cair ao soltar)?
16. **Dança** quando tocar música?
17. Fica **por cima dos jogos** num canto (modo jogo), em vez de sumir?
18. Em jogo, fica **calada** (só fala se você chamar)?
19. Ela **comenta a tela** por conta própria às vezes? (Não = só quando você pedir.)
20. O pet aparece **só no monitor principal**?
21. O app **Android/TV** usa o mesmo corpo novo já no MVP? (Não = continua com o retrato atual por
    enquanto.)

Decisão de caminho
22. Aprova o **caminho rápido (chibi 2D recortada)** como próximo SDD?
23. Aprova um **spike de 1 dia** da janela *layer-shell* (Python do sistema + QML), antes de tudo?

## 12. Riscos

- **Arte é o caminho crítico**: sem peças inteiras e consistentes, qualquer motor fica com cara de
  recorte. Mitigar com *model sheet* aprovada antes de gerar peças.
- **layer-shell pelo Python**: depende do PySide6 do sistema casar com o Qt do sistema (hoje casa:
  6.11.2); uma atualização do Fedora pode descasar do `uv`. Isolar o pet em processo próprio.
- **Por cima de jogo**: perde *direct scanout*/VRR em alguns jogos; anti-cheat não deve se importar
  (é composição do KWin, não injeção), mas o modo jogo precisa de "sumir" como saída.
- **Limites do Wayland**: sem cursor global e sem geometria de janelas, o pet é menos "esperto"
  que um Shimeji no X11. Não contornar com D-Bus no KWin (regra do projeto).
- **3D**: QtWebEngine transparente no Wayland tem histórico de bugs de fundo/alfa; peso de RAM;
  chibi no VRoid é limitado; animações prontas quebram em proporção chibi.
- **Live2D**: licença/assinatura, editor fora do Linux, SDK C++ sem Python; preços de rig altos.
- **Inochi2D**: runtime em protótipo (inox2d), sem Android.
- **Escopo**: pet é um poço sem fundo de comportamentos; travar o MVP nas 8 poses do §8.
- **Desempenho**: superfície do monitor inteiro precisa redesenhar só o retângulo dela.

## Fontes

- Capri AI: https://sigmasheron.itch.io/capri-ai
- Live2D licença: https://help.live2d.com/en/?p=2181 · https://help.live2d.com/en/?p=2172 ·
  preço 2024: https://ascii.jp/elem/000/004/009/4009274/
- Inochi2D: https://github.com/Inochi2D/inox2d · https://kitsunebi-games.itch.io/inochi-creator/devlog/783583/announcing-pricing-change
- Spine: https://esotericsoftware.com/spine-purchase · https://esotericsoftware.com/forum/d/29824-spine-43--2d-animation-buy-form
- Preços de encomenda Live2D: https://shiralive2d.com/live2d/how-much-does-a-live2d-model-cost/ ·
  https://www.shiralive2d.com/live2d-pricing/ · https://pachikko.carrd.co/
- Chibi/VRoid: https://docs.channel.io/cinev/en/articles/VRM-Character-Upload-Guide-d0c2d97f ·
  https://booth.pm/en/items/8698259 · https://booth.pm/ko/items/8071790
- Mate Engine (pet VRM, Windows; port Linux só X11): https://www.sourcepulse.org/projects/32067404
- Wayland/Qt: https://discuss.kde.org/t/custom-desktop-panel-placement-in-kwin-with-wayland/3064/9 ·
  https://github.com/erik96/koverlay · https://bugreports-test.qt.io/browse/QTBUG-69906 ·
  https://invent.kde.org/plasma/libplasma/-/merge_requests/1023 ·
  https://discuss.kde.org/t/kwin-click-trough-transparent-support/41706
- Godot passthrough/VRM: https://forum.godotengine.org/t/need-help-visual-glitch-of-windows-tool-bar-and-dark-screen-using-transparent-and-passthrough-windows/116526 ·
  https://zff.dev/terrehbyte/godot-vrm
- Lip-sync: https://huggingface.co/datasets/aavi21458/rhubarb-visemes/blob/main/README.md ·
  https://cdn.jsdelivr.net/npm/lip-sync-engine@1.0.3/README.md
