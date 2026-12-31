"""Tela principal do santuário (SDD specs/santuario, T3): a tela padrão do HUD desde 2026-11-27 (D1).

Subclasse do ``MainScreen``: herda os dados (``Snapshot``), o typewriter e a rolagem da fala, os cartões
LAST SESSION e de pareamento e o protocolo que o ``WiredUI``/``gamerhud`` usam (``paint``,
``dirty_regions``, ``group_rects``, ``scene_tick``, ``hit_test``, ``caption_*``, ``MASCOT_RECT``). Troca o
desenho do fundo, dos cards e do balão pelos do santuário.

Ordem da pintura (de trás para a frente), sempre só na região pedida:

1. o fundo (``santuario.paint_fundo``: céu + ambiente), em cache por tamanho (``static_pixmap``);
2. os elementos do cenário (os do SDD ``santuario-vivo``: por ora as pétalas, ``santuario_particulas``,
   na camada "cima") e os do ator (a gata, o Pikachu), a
   Condessa no meio, tudo recortado a ``QUARTO``;
3. as molduras (``santuario.paint_molduras``), recortadas à região (escondem quem passa atrás delas), e, num
   tema com fita de LED (§12.7), a fita por cima delas com o nível de ``self.fita`` (``santuario_molduras``);
4. os textos, barras e gráficos das caixas que tocam a região (``santuario_textos.desenhar``), nas cores do
   tema (§12.8, ``santuario_layout.definir_cores``);
5. o balão de fala (``santuario_balao``: segue a cabeça dela, no ritmo da voz), em px de tela;
6. os cartões LAST SESSION / pareamento (os do ``MainScreen``, por cima do UNIT SPEC).

Parallax (SDD ``santuario-vivo``, V0): ``santuario.deslocamento()`` = ``(dx, dy)`` do plano do ambiente
em px do dispositivo. Cada elemento do palco declara o plano (``plano``: ``"ambiente"``, o padrão, ou
``"molduras"``); a Condessa é do ambiente. A cena do ambiente é pintada com o painter transladado por
``(dx, dy)``; os ``rects()`` ficam no plano deles e a tela os translada (repintura, ``scene_rects``,
``scene_tick``). O clique na silhueta (``MASCOT_RECT``) e o balão somam o deslocamento; molduras, textos e
caixas não. Quando o deslocamento muda, o fundo em cache é refeito e a tela repinta inteira uma vez.

Grupos de repintura: ``scene`` (o ator e os elementos), um por caixa do ``santuario_layout``
(``cx:<nome>``, chave = os valores pintados nela), ``talk`` (o balão, no lugar de agora e no anterior),
``pairing``. Parada, só o relógio (1/s) e o quadro da Condessa repintam.

Temas (SDD ``santuario-pecas``): ``ligar_temas()`` (o HUD chama ao abrir) põe os temas escolhidos e passa a
vigiar a
escolha gravada (``santuario_pecas.gravar_escolha``: o menu da bandeja, o pedido à Condessa);
``trocar_tema(cfg)``
troca com a tela aberta, como magia dela (``santuario_troca``). Quando a escolha muda mais de uma
camada, vai tudo junto, numa magia só (Pedro, 2026-12-03). ``pedir_jogo`` (``santuario_jogo``): o jogo
aberto com tema troca as camadas dele por cima da escolha e, ao fechar, volta a ela. Enquanto o tema do
jogo vale, a troca à mão fica travada (``santuario_jogo.gravar_ativo``); se a escolha mudar mesmo assim, ela
espera o jogo fechar.

Hora: o fundo em cache **não** depende dela no tema padrão (a luz está pintada; antes ele era refeito igual
57 vezes por
dia). Num tema que traz a luz, ``santuario_luz.hora_em`` manda: cada degrau é montado noutra thread e entra
de uma
vez; um salto grande (o HUD ficou parado) vem com a magia. Aí ela e os pets são pintados numa camada à
parte, que
recebe o véu e a luz das lanternas (``_pintar_iluminado``).

Luz na GPU (SDD ``santuario-luz``): ``ligar_luz()`` lê ``[hud] luz``; só com ``"gpu"`` existe ``self.luz``
(``santuario_gpu_luz.LuzGpu``), que cola o quarto iluminado no lugar do fundo e da cena. Com ``"cpu"`` (o
padrão) ou se a GPU falhar, a pintura é a de sempre.

Clima no topo (2026-12-06): a moldura à direita do centro mostra o tempo de fora
(``santuario_clima_topo``). ``ligar_luz()`` cria o ``self.clima`` (``santuario_clima``, o mesmo que a luz
consulta para a chuva) em qualquer modo de luz; a thread dele nasce com a tela à vista e morre no
``fechar_luz``.

Chuva na CPU (2026-12-06): sem a GPU mandando (luz na CPU, ou a placa caída pelo disjuntor) a chuva do quarto
é a do ``santuario_chuva_cpu`` (``self.chuva``): o piso molhado e as gotas atrás dela, o véu e o clarão na
frente. A rampa e o clarão são os mesmos da ``LuzGpu`` (``ligar_luz`` empresta os dela): a troca entre as
duas não faz a chuva pular.

Nuvens (2026-12-08): a cobertura do céu de verdade (``Clima.cobertura``) passa como nuvens no céu. Na CPU são
as do ``santuario_nuvens`` (``self.nuvens``), logo depois do céu e do ambiente (atrás dos animados, dela e
da chuva); a rampa também é emprestada à ``LuzGpu``.

A escolha da tela (``escolher_tela``) vem de ``[hud] tela`` no ``config.toml`` (``"santuario"`` |
``"pixel"``, padrão ``"santuario"``) ou de ``MAGI_HUD_TELA``; sem as camadas cai na ``"pixel"``.
"""

from __future__ import annotations

import logging
import math
import os
import time
import tomllib
import weakref
from collections import OrderedDict
from dataclasses import fields, replace
from datetime import datetime
from functools import partial
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, QUrl
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QFontMetrics,
    QImage,
    QPainter,
    QPainterPath,
    QPixmap,
    QRegion,
    QTransform,
)

from . import energia as EN
from . import (
    enfeites_pets,
    gym_hoje,
    learn_hoje,
    palco,
    radio_dial,
    radio_visao,
    santuario,
    santuario_animados,
    santuario_balao,
    santuario_bandeiras,
    santuario_cartaz,
    santuario_chuva_cpu,
    santuario_clima,
    santuario_clima_topo,
    santuario_dialogo,
    santuario_enfeites,
    santuario_estado,
    santuario_gato,
    santuario_gpu,
    santuario_gpu_luz,
    santuario_jogo,
    santuario_letreiro,
    santuario_lider,
    santuario_luz,
    santuario_molduras,
    santuario_neon,
    santuario_nuvens,
    santuario_particulas,
    santuario_player,
    santuario_telas,
    santuario_troca,
    santuario_vento_canto,
    santuario_vento_musgo,
    vivo_tecnica,
)
from . import main_screen as ms
from . import santuario_camera as camera
from . import santuario_gpu_horas as horas
from . import santuario_layout as L
from . import santuario_pecas as PC
from . import santuario_pontos as SP
from . import santuario_textos as ST
from .companhia import alvos
from .main_screen import F, H, MainScreen, Snapshot, W, dev_rect, mq
from .santuario_luz_genero import genero_da_tela

log = logging.getLogger(__name__)

# ---------------------------------------------------------------- escolha da tela (D1)

TELAS = ("santuario", "pixel")
PADRAO = "santuario"
ENV_TELA = "MAGI_HUD_TELA"  # sobrepõe o config.toml (os testes usam)


def config_path() -> Path:
    env = os.environ.get("MAGI_CONFIG")
    if env:
        return Path(env).expanduser()
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "magi" / "config.toml"


def tela_config(caminho: Path | None = None) -> str:
    """``[hud] tela`` do config.toml (ou ``MAGI_HUD_TELA``); ausente ou inválida → ``PADRAO``."""
    valor = os.environ.get(ENV_TELA)
    if not valor:
        try:
            bruto = tomllib.loads((caminho or config_path()).read_text(encoding="utf-8"))
        except FileNotFoundError:
            bruto = {}
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
            log.warning("config.toml ilegível (%s): tela %s", e, PADRAO)
            bruto = {}
        hud = bruto.get("hud")
        valor = hud.get("tela", PADRAO) if isinstance(hud, dict) else PADRAO
    if valor not in TELAS:
        log.warning("[hud] tela = %r desconhecida: usando %s", valor, PADRAO)
        valor = PADRAO
    return str(valor)


def graficos_animados(caminho: Path | None = None) -> bool:
    """``[hud] graficos_animados`` do config.toml (padrão: ligado). Desligado, o player vai direto ao fim."""
    try:
        bruto = tomllib.loads((caminho or config_path()).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return True
    hud = bruto.get("hud")
    return not isinstance(hud, dict) or hud.get("graficos_animados", True) is not False


def pokemon_equipe(caminho: Path | None = None) -> bool:
    """``[hud] pokemon_equipe`` do config.toml (padrão: ligado, decisão do Pedro em 2026-12-03): só ``false``
    desliga a leitura do save e as bandeiras."""
    try:
        bruto = tomllib.loads((caminho or config_path()).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return True
    hud = bruto.get("hud")
    return not isinstance(hud, dict) or hud.get("pokemon_equipe", True) is not False


def escolher_tela(caminho: Path | None = None) -> str:
    """A tela principal a abrir: a do config, mas a ``"pixel"`` se as camadas do santuário faltarem."""
    tela = tela_config(caminho)
    if tela == "santuario" and not santuario.camadas_ok():
        log.warning("santuário sem as camadas (%s): usando a tela pixel", santuario.SANTUARIO_DIR)
        return "pixel"
    return tela


# ---------------------------------------------------------------- geometria (mockup 1672×941 / base 1920)

#: onde a Condessa e os pets aparecem (base 1920): o quarto, da borda dos painéis à parede da direita
QUARTO = QRectF(SP.base(700), SP.base(170), SP.base(1400), SP.base(860))
#: botões (mockup): os pintados nas molduras (medidos em ``molduras.webp``)
B_BTNS = {k: (1381.0 + i * 46.5, 318.0, 38.0, 36.0) for i, k in enumerate(("prev", "playpause", "next"))}
BTNS = {k: mq(*b) for k, b in B_BTNS.items()}
LED_BTN = mq(300, 134, 172, 46)  # a placa do LED, com o parafuso
UNIDADES = {"card:cpu": ("melchior-nome", "melchior"), "card:gpu": ("balthasar-nome", "balthasar"),
            "card:ram": ("casper-nome", "casper")}


def _caixa_mq(nome: str) -> QRectF:
    c = L.CAIXAS[nome]
    return mq(c.x0 - 1, c.y0 - 1, c.x1 - c.x0 + 2, c.y1 - c.y0 + 2)


def _uniao(*rs: QRectF) -> QRectF:
    out = QRectF(rs[0])
    for r in rs[1:]:
        out = out.united(r)
    return out


CAIXAS_RECT = {nome: _caixa_mq(nome) for nome in L.CAIXAS}

#: (2026-12-10) a visão geral da academia: o retângulo do painel do MELCHIOR (``integration.DETAIL_RECT``)
VISAO_RECT = ms.SCENE.adjusted(1, 1, -1, -1)

#: o ícone do clima com o brilho do tcham (base 1920): o que as gotas caindo repintam
_ix, _iy, _iw, _ih = santuario_clima_topo.area(2560, 1440)
CLIMA_ICONE = QRectF(_ix * 0.75, _iy * 0.75, _iw * 0.75, _ih * 0.75)


#: (§12.8) degraus da troca das cores do tema (cada um repinta as caixas de texto)
CORES_DEGRAUS = 6

#: o valor do STEAM no NETWORK: o que a troca de estado dele repinta
STEAM_RECT = _caixa_mq("rede")
for _it in L.TEXTOS:
    if _it.chave == "steam":
        STEAM_RECT = mq(_it.x - 1, _it.y - 12, _it.ate - _it.x + 2, 24)

#: a linha da energia no NETWORK: o que a rolagem dos números, a aparição e a troca do pedaço da direita repintam
ENERGIA_RECT: QRectF | None = None
for _it in L.TEXTOS:
    if _it.chave and _it.chave.startswith("energia."):
        _c = L.CAIXAS[_it.caixa]
        _r = mq(_c.x0, _it.y - 12, _c.x1 - _c.x0, 24)
        ENERGIA_RECT = _r if ENERGIA_RECT is None else ENERGIA_RECT.united(_r)

#: a coluna do estado de cada unidade: o que a troca dele repinta
ESTADO_RECTS = [mq(it.x - L.qx(44), it.y - L.qy(18), L.qx(88), L.qy(70))
                for it in L.TEXTOS if it.chave and it.chave.startswith("estado.") and it.chave.endswith(".k")]


def _itens_por_caixa() -> dict[str, tuple]:
    out: dict[str, list] = {n: [] for n in L.CAIXAS}
    for it in L.TEXTOS:
        if it.chave is not None:
            out[it.caixa].append(("t", it.chave))
    for b in L.BARRAS:
        out[b.caixa].append(("b", b.chave))
    for g in L.GRAFICOS:
        out[g.caixa] += [("g", k) for k, _ in g.series]
    return {n: tuple(v) for n, v in out.items()}


ITENS = _itens_por_caixa()


PULSO_S = 0.35  # o contorno aceso de quem acabou de levar um clique


def _rgba(img: QImage) -> np.ndarray:
    q = img.convertToFormat(QImage.Format.Format_RGBA8888)
    a = np.frombuffer(q.constBits(), np.uint8).reshape(q.height(), q.bytesPerLine() // 4, 4)
    return a[:, :q.width()].copy()


def _linha(m: np.ndarray) -> QImage:
    """A máscara do contorno como imagem, na cor de lampião do quarto."""
    a = np.zeros((*m.shape, 4), np.uint8)
    a[m] = (255, 226, 170, 210)
    return QImage(a.data, m.shape[1], m.shape[0], m.shape[1] * 4, QImage.Format.Format_RGBA8888).copy()


def quebrar(txt: str, fm: QFontMetrics, larg: int) -> list[str]:
    """Quebra ``txt`` por palavras na largura ``larg`` (px); palavra maior que a linha é partida."""
    linhas: list[str] = []
    for par in txt.split("\n"):
        atual = ""
        for w in par.split():
            while fm.horizontalAdvance(w) > larg and len(w) > 1:
                if atual:
                    linhas.append(atual)
                    atual = ""
                n = len(w)
                while n > 1 and fm.horizontalAdvance(w[:n]) > larg:
                    n -= 1
                linhas.append(w[:n])
                w = w[n:]
            tent = f"{atual} {w}".strip()
            if not atual or fm.horizontalAdvance(tent) <= larg:
                atual = tent
            else:
                linhas.append(atual)
                atual = w
        if atual:
            linhas.append(atual)
    return linhas


PLANOS = ("ambiente", "molduras")
HORA_ESPERA_S, HORA_TETO_S = 60.0, 3600.0  # a luz da hora que não monta: tenta de novo em 1, 2, 4… 60 min
VIGIA_S = 2.0  # de quanto em quanto a escolha gravada é olhada (só um ``stat``)
#: de quanto em quanto os temas de jogo são relidos (``santuario_jogo.temas_de_jogo``: uns poucos ``.toml``)
JOGOS_S = 30.0


def plano(e) -> str:
    """O plano de um elemento do palco (``e.plano``): ``"ambiente"`` (padrão: anda com o chão) ou
    ``"molduras"`` (parado)."""
    return getattr(e, "plano", "ambiente")


class _Quadro:
    """O que os pedaços de uma mesma pintura têm em comum. O HUD chama ``paint`` uma vez por retângulo sujo
    (uns 3 por quadro), e refazer os grupos, os retângulos dos vivos e as chaves das caixas em cada um era um
    terço do trabalho do quarto parado (2026-12-30). Vale para o mesmo ``QPainter``, sem ``scene_tick`` no
    meio."""

    def __init__(self, p: QPainter, marca: tuple, pedido: datetime | None, now: datetime) -> None:
        self._p, self.marca, self.pedido, self.now = weakref.ref(p), marca, pedido, now
        self.vivos: dict[int, tuple[object, str, list[QRectF]]] = {}  # id → (quem, plano, onde cai na tela)
        self.dev: dict[str, list[QRect]] = {}  # grupo → retângulos no dispositivo
        self.pintado: QRectF | None = None  # o ``_balao_pintado`` do grupo "talk" acima
        self.dados: dict | None = None
        self.chaves: dict[str, tuple] = {}  # caixa → ``_chave_caixa``

    def de(self, p: QPainter) -> bool:
        return self._p() is p


class TelaSantuario(MainScreen):
    """A tela principal no santuário (ver o topo do módulo)."""

    quarto = QUARTO
    a_vista = True  # o HUD põe False quando está escondido ou no meio de uma transição de tela

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.vento = vivo_tecnica.Vento()  # V6: um vento só por tela (as pétalas; depois o W1)
        # o cenário novo (SDD santuario-vivo): as pétalas (P1); ela chega depois (``palco.ator``)
        self.palco = palco.Palco(elementos=santuario_particulas.criar(
            lambda: self.palco.ator, vento=self.vento, balao=self._balao_particulas))
        # (2026-12-10) as flores do canto de baixo à direita, fora do palco: o palco só as faz repintar
        self.vento_canto = santuario_vento_canto.Canto(self.vento)
        self.palco.elementos.append(self.vento_canto)
        # (W2) o musgo pendurado nas molduras: pintado logo depois delas
        self.vento_musgo = santuario_vento_musgo.Musgo(self.vento)
        self.palco.elementos.append(self.vento_musgo)
        # (2026-12-10) as telas dos computadores: o jogo aberto (``pedir_telas``) e a rotina do PC dela
        self.telas = santuario_telas.Telas(lambda: self.palco.ator, lambda: not self.player.animado)
        self.palco.elementos.append(self.telas)
        clip = QPainterPath()
        clip.addRect(QUARTO)
        self._clip_palco = clip
        self._larg = 2560  # largura da tela na última pintura (a quebra da fala usa)
        # (F0) as caixas de texto já pintadas, numa camada por caixa: nome → (chave, QImage)
        self._camada_caixa: dict[str, tuple[tuple, QImage]] = {}
        self.balao = santuario_balao.Balao()
        self.fala_inteira = ""  # a fala toda, quando já se sabe (o HUD põe por ``por_fala``)
        self._lida: str | None = None  # a legenda que o balão já recolheu (o núcleo não a limpa)
        self._calada: str | None = None  # a fala que está na caixa da pergunta: o balão não a repete
        self._cap_vista: tuple[str, float] | None = None  # (legenda parada, até quando fica)
        self._fase_dela = ""
        self._balao_pintado: QRectF | None = None
        self._balao_deve = False  # ele mudou numa pintura parcial
        self._passos = 0  # quantos ``scene_tick``: marca o que ainda vale do ``_quadro``
        self._quadro: _Quadro | None = None  # o que os pedaços da pintura em andamento têm em comum
        self._condessa_estado = lambda: None  # () -> "acordada" | "cochilando" | "dormindo" | None
        self._static_desl: tuple[int, int] | None = None  # deslocamento com que o fundo em cache foi feito
        self.player = santuario_player.Player()  # a capa viva do NOW PLAYING (hud-graficos, D7)
        self.steam = santuario_letreiro.Letreiro()  # o estado da Steam no NETWORK
        self.energia = EN.Mostrador()  # a energia do PC: os números rolam, e a linha aparece com o tcham
        self.energia_fim = santuario_letreiro.Letreiro()  # o pedaço da direita: kWh, DESDE (e o custo) se alternam
        self.estados = [santuario_estado.Unidade(u) for u in range(3)]  # (D6) o nível e a troca na tela
        self.letreiros = [santuario_letreiro.Letreiro(troca_s=1.0) for _ in range(3)]
        self.camera = camera.Camera()  # V1: segue ela de leve; o mouse sobre o HUD assume (D2, D3)
        self.camera_k = camera.FATOR_PADRAO  # ``[hud] camera``: quanto da amplitude vale (0 = parada)
        self._cenario_temas: tuple[str, tuple[str, ...]] | None = None  # (o tema do cenário, a cadeia dele)

        self.bandeiras: santuario_bandeiras.Bandeiras | None = None  # só com ``[hud] pokemon_equipe``
        self._equipe = None  # a última equipe (as bandeiras enrolam num cenário inteiro e voltam com ela)
        self.lider: santuario_lider.Lider | None = None  # o 1º da equipe na vaga ``lider`` do cenário
        self.gato = santuario_gato.Gato()  # o interruptor escondido da luz (2026-12-29)
        self.cartaz = santuario_cartaz.Cartaz()  # a Ayanami com a roupa do jogo aberto (2026-12-29)
        self.luz: santuario_gpu_luz.LuzGpu | None = None  # só com ``[hud] luz = "gpu"``
        self.troca: santuario_troca.Troca | None = None  # a troca de tema em andamento
        self.mudanca = None  # (cenário inteiro, I5) ela e os pets mudando de geometria nesta troca
        self._elementos_de: tuple | None = None  # (I7) os elementos do cenário inteiro no palco
        self.final_magia: str | None = "ab"  # ``santuario_finais``; None = o clarão com estrelas
        self._hora_falha: tuple[PC.Montagem, int, float] | None = None  # (montagem, falhas, até quando)
        self._proxima: PC.ConfigPecas | None = None  # pedida com outra em andamento
        self._pastas: list[Path] | None = None  # as pastas de temas da última troca pedida (testes)
        self._cfg_temas = PC.ConfigPecas()  # a da troca em andamento, ou a da tela
        self._cfg_escolhida = PC.ConfigPecas()  # a dele (config.toml + menu), sem o jogo
        self._jogo: dict[str, str] | None = None  # camada → tema que o jogo aberto pede
        self._vigia: tuple[Path, int | None] | None = None  # (a escolha gravada, mtime); None = não vigia
        self._agora_luz: santuario_luz.Hora | None = None  # a luz da hora, pela última ``set_time``
        self._minuto: tuple[int, int] | None = None
        self._chamas_de = ""  # a cor das lâmpadas com que as chamas foram criadas
        self._vigia_em = 0.0
        # (Pedro, 2026-12-05: "só com o jogo") os temas de jogo não valem escolhidos à mão; relidos a cada
        # ``JOGOS_S``
        self._de_jogo: frozenset[str] = frozenset()
        self._de_jogo_em = 0.0
        self._caminho_cfg: Path | None = None
        self._postas: set[str] = set()  # os recortes do tema que estão no cache do ``condessa_pontos``
        self.fita = santuario_molduras.Fita()  # (§12.7) a fita de LED das molduras do tema
        self._fita_ligar = False  # liga no próximo ``scene_tick`` (abrir o HUD já com o tema)
        self._fita_quieto = False  # jogo aberto (sem detalhe vivo, fora do tema do jogo) ou ``graficos_animados = false``
        self._canais_de: tuple[tuple, list[QRect]] | None = None
        self._cores: tuple | None = None  # (§12.8) na troca: (as de antes, as do tema novo, o último passo)
        self.animados = santuario_animados.Animados([])  # hologramas e veículos do tema de fundo
        self._animados_de: tuple | None = None  # (a config deles, a pasta) com que foram carregados
        # (2026-12-10) com a luz na GPU, os animados entram na camada vivo por um elemento do palco
        self._holo_frentes_de: tuple | None = None
        self._animados_prox = -math.inf   # o próximo passo deles (``FPS_TETO``)
        self._holo_frentes: tuple[QImage | None, QImage | None] = (None, None)
        # (2026-12-10) o neon da arte falhando (``[fundo.falha]``): a cidade atrás dos hologramas, a casa na
        # camada dela
        for grupo in ("cidade", "casa"):
            self.palco.elementos.append(santuario_neon.Neon(
                grupo, santuario.montagem, lambda: self.luz is not None, lambda: self.player.animado,
                self._camera_dos_planos, self._frentes_dos_animados))
        self.palco.elementos.append(santuario_animados.NaGpu(
            lambda: self.animados, lambda: self.luz is not None, self._frentes_dos_animados,
            self._camera_dos_planos))
        self.clima: santuario_clima.Clima | None = None  # o tempo de fora (``ligar_luz``): o topo e a chuva
        self.topo = santuario_clima_topo.Topo()  # o clima no topo, na tela
        self._clima_vis: santuario_clima_topo.Visual | None = None
        self._clima_olhado = -math.inf
        # (2026-12-09) a RÁDIO AYANAMI com o dial de sintonia: estudos, academia e notícias
        self.dial = radio_dial.Dial()
        self.gym: gym_hoje.Gym | None = None  # o /ayanami/hoje do gym (``ligar_luz``; só com [gym] token)
        self.learn: learn_hoje.Learn | None = None  # o do assist-learn (idem; só com [learn] token)
        self._radio_pags: dict[str, tuple] = {}
        self._radio_vis = radio_dial.parado(())
        # (2026-12-10) a visão geral da academia (o clique na rádio), no lugar do painel do MELCHIOR
        self._visao_aberta = self._visao_tinha = False
        self._visao_t0 = -math.inf
        self._visao_versao = self._visao_passo = -1
        self.visao_suja = False  # o gamerhud repinta o painel (o scene_tick não repinta por baixo dele)
        self.chuva = santuario_chuva_cpu.ChuvaCpu()  # a chuva do quarto sem a GPU (a rampa é a mesma)
        self.nuvens = santuario_nuvens.NuvensCpu()  # as nuvens do céu sem a GPU (a rampa é a mesma)
        # (enfeites por gênero, 2026-12-08) o jogo aberto enfeita o quarto padrão (``santuario_enfeites``)
        self.enfeites = santuario_enfeites.Gerente()
        self.enfeites_pets = enfeites_pets.Reacoes()   # os pets notam o que chegou
        # (condessa-companhia, A2) o clique nela: as partes do quadro e o brilho do que dá para clicar
        self._partes: OrderedDict[int, np.ndarray] = OrderedDict()
        self.brilho: str | None = None  # o alvo com o mouse em cima
        self._brilho_em: tuple[QPointF, QSize] | None = None
        self._pulso_ate = -math.inf  # o clique que ela acabou de sentir
        self._contorno: tuple[tuple, QImage] | None = None
        self.caixa = santuario_dialogo.CaixaDialogo()  # a conversa com escolhas (``conversa_quarto``)

    def definir_equipe(self, equipe) -> None:
        """A equipe do save (``pokemon_save.Equipe``) ou ``None``, na linha da interface. As bandeiras entram
        no palco na primeira equipe, atrás de tudo o que é vivo. O líder vai para a vaga dele, se o cenário
        tiver uma (``_lider_por_cenario``)."""
        self._equipe = equipe
        self._lider_por_cenario()
        if self.bandeiras is None:
            if equipe is None:
                return
            self.bandeiras = santuario_bandeiras.Bandeiras(self.vento, molde=santuario_bandeiras.MOLDE)
            self.palco.elementos[:0] = self.bandeiras.elementos
        self._bandeiras_por_cenario()

    # ---------------------------------------------------------------- luz na GPU (santuario-luz)

    def ligar_luz(self, caminho: Path | None = None, jogo_aberto=None) -> None:
        """Lê ``[hud] luz``; com ``"gpu"``, a placa é ligada no primeiro ``scene_tick``. ``jogo_aberto``:
        () -> bool."""
        caminho = caminho or config_path()
        self.camera_k = camera.ler_fator(caminho)
        if self.clima is None:  # o topo e a chuva do quarto leem o mesmo (uma thread só)
            self.clima = santuario_clima.criar(caminho)
        if self.gym is None:  # a ACADEMIA da rádio: sem token no config, nem thread nem rede
            self.gym = gym_hoje.criar(caminho)
            if self.gym is not None:
                self.gym.iniciar()
        if self.learn is None:  # os ESTUDOS, igual
            self.learn = learn_hoje.criar(caminho)
            if self.learn is not None:
                self.learn.iniciar()
        cfg = santuario_gpu_luz.ler_config(caminho)
        if cfg.luz == "gpu" and self.luz is None:
            self.luz = santuario_gpu_luz.LuzGpu(self, cfg)
            self.luz.clima = self.clima  # S5: quando chove
            self.luz.clima_proprio = False  # a placa caindo não fecha o clima do topo
            # a mesma chuva nas duas: a placa caindo no meio dela, a CPU segue de onde estava
            self.luz.rampa, self.luz.clarao = self.chuva.rampa, self.chuva.clarao
            self.luz.nuvens = self.nuvens.rampa  # e as mesmas nuvens
            self.luz.astros_op = santuario_gpu_luz.opcoes_astros(cfg, self.clima.latitude)  # sol e lua
            if jogo_aberto is not None:
                self.luz.jogo_aberto = jogo_aberto

    def caixas_texto(self) -> list[QRect]:
        """As caixas de texto, em px desta tela."""
        return [dev_rect(r, self._larg / W) for r in CAIXAS_RECT.values()]

    def fechar_luz(self) -> None:
        if self.luz is not None:
            self.luz.fechar()
        if self.clima is not None:
            self.clima.fechar()
        if self.gym is not None:
            self.gym.fechar()
        if self.learn is not None:
            self.learn.fechar()

    def geometria(self):
        """(cenário inteiro) A geometria do cenário de agora: a do tema, ou a do quarto."""
        from . import geometria

        return santuario.montagem().geometria or geometria.SANTUARIO

    def poses_cenario(self) -> tuple:
        """(netrunner) As poses do cenário inteiro de agora (``pose_tema.PoseTema``); fora dele, nenhuma."""
        m = santuario.montagem()
        return m.poses if m.inteiro else ()

    def cenario_temas(self) -> tuple[str, ...]:
        """O tema do cenário de agora e os que ele herda (até a base): onde ela está. A Condessa pergunta
        antes de cada ida (o teletransporte é só em Night City). Lê os ``tema.toml`` só quando o tema muda."""
        nome = self._cfg_temas.da_camada("cenario")
        if self._cenario_temas is None or self._cenario_temas[0] != nome:
            self._cenario_temas = (nome, tuple(PC.cadeia_temas(nome)))
        return self._cenario_temas[1]

    # ---------------------------------------------------------------- temas (santuario-pecas)

    def ligar_temas(self, caminho: Path | None = None) -> None:
        """Põe os temas escolhidos (sem animação: a tela ainda não apareceu) e passa a vigiar a escolha."""
        escolha = PC.escolha_path()
        self._caminho_cfg = caminho or config_path()
        self._vigia = (escolha, self._mtime(escolha))
        self._de_jogo = self._temas_de_jogo()
        # um tema de jogo escolhido à mão não abre: a tela já começa na escolha normal
        self._cfg_temas = self._cfg_escolhida = PC.ler_config(self._caminho_cfg, fora=self._de_jogo)
        santuario_jogo.gravar_ativo(None)  # abrindo, nenhum tema de jogo vale ainda
        self.definir_montagem(PC.resolver(self._cfg_temas))
        self.player.animado = graficos_animados(self._caminho_cfg)

    def definir_montagem(self, m: PC.Montagem) -> None:
        """Passa a pintar ``m`` já, sem animação (abrir o HUD, prévias)."""
        santuario.definir_montagem(m)
        self._static = None
        self._por_chamas()
        L.definir_cores(santuario_molduras.cores(santuario_molduras.tema_das_molduras(m)))
        self._cores = None
        self._lider_por_cenario()
        self.fita.apagar()
        self._fita_ligar = m.led is not None  # aparece ligando, com o "tcham" da fita

    def _por_elementos(self) -> None:
        """(I7) Os elementos do cenário inteiro de agora no palco: os do tema que saiu somem em pontilhado, os
        do que entrou surgem com o tcham (abrindo o HUD, já estão lá)."""
        from . import santuario_elementos as se
        from . import santuario_voos as sv

        m = santuario.montagem()
        voos = getattr(m, "voos", ())
        longe = voos or any(getattr(d, "plano", "") == "longe" for d in m.elementos)
        perto = m.plano("perto", 2) if longe else None   # (o plano longe) recorta pelo perto da noite
        chave = (m.elementos, m.luzes, perto, voos, getattr(m, "grupos_voo", ()))
        if chave == self._elementos_de:
            return
        self._elementos_de = chave
        mono = time.monotonic()
        for e in self.palco.elementos:
            if isinstance(e, se.Elemento | sv.Passagens):
                e.palco = self.palco
                e.sumir(mono)
        if not (m.inteiro and (m.elementos or voos)):
            return
        est = QImage(str(m.pilha[0].caminho)) if m.pilha else QImage()
        amb = None if est.isNull() else est.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        noite = lambda: santuario_luz.nivel_noite(santuario.hora()) > 0  # noqa: E731
        pp = QImage(str(perto.caminho)) if perto is not None else None
        novos = se.criar(m, noite, self.palco.ator, amb, mono, surgir=self._static is not None, perto=pp)
        if voos:   # o que passa voando no céu: recortado pela estrutura e pelos dois planos do fundo
            lp = m.plano("longe", 2)

            def abrir(a):
                return QImage(str(a.caminho)) if a is not None else None

            dia, tarde = (tuple(m.ceus) + (None, None))[:2]
            novos += sv.criar(m, amb, abrir(lp), pp, (abrir(dia), abrir(tarde), abrir(m.ceu)),
                              lambda: sv.pesos_da_hora(santuario.hora()), mono)
        for e in novos:
            e.palco = self.palco
        self.palco.elementos += novos

    def _por_chamas(self) -> None:
        m = santuario.montagem()
        cor = m.luz if not m.inteiro else ""   # (I7) num cenário inteiro, as lâmpadas são as do tema
        self._por_elementos()
        if cor == self._chamas_de:
            return
        self._chamas_de = cor
        pc = self.palco
        pc.elementos = [e for e in pc.elementos if not isinstance(e, santuario_luz.Chama)]
        if cor:
            pc.elementos += [santuario_luz.Chama(i, n, cor, santuario.hora)
                             for i, n in enumerate(SP.LANTERNAS)]

    @staticmethod
    def _mtime(caminho: Path) -> int | None:
        try:
            return caminho.stat().st_mtime_ns
        except OSError:
            return None

    def trocar_tema(self, cfg: PC.ConfigPecas, size: QSize | None = None, pastas: list[Path] | None = None,
                    sincrona: bool = False) -> None:
        """Troca os temas com a tela aberta: carrega em outra thread e anima nos próximos ``scene_tick``.
        Com uma
        troca em andamento, esta começa quando ela acabar (só a última pedida). ``sincrona``: carrega já
        (testes)."""
        if pastas is not None:
            self._pastas = pastas
        if self.troca is not None:
            self._proxima = cfg
            return
        self._cfg_temas = cfg
        size = size or QSize(self._larg, round(self._larg * H / W))
        self.troca = santuario_troca.Troca(cfg, size, self._frentes_de, self._pastas, sincrona,
                                           self._origem(size), self._agora_luz, final=self.final_magia,
                                           ator=self.palco.ator, escala=lambda: self._escala_ator(size))

    # ---------------------------------------------------------------- o tema do jogo

    def ir_para(self, alvo: PC.ConfigPecas, size: QSize | None = None) -> None:
        """Leva a tela até ``alvo``, todas as camadas juntas numa magia só (Pedro, 2026-12-03: "tudo junto").
        Com uma troca em andamento, ela termina, com o tcham, e o resto vem junto numa segunda magia (o jogo
        que fecha no meio: termina e volta)."""
        if self.troca is not None and alvo == self._cfg_temas:
            self._proxima = None  # a troca em andamento já leva até lá (o jogo fechou e abriu de novo)
        elif alvo != (self._proxima or self._cfg_temas):
            self.trocar_tema(alvo, size)

    def alvo(self) -> PC.ConfigPecas:
        """A escolha dele com as camadas do jogo aberto por cima."""
        return replace(self._cfg_escolhida, **self._jogo) if self._jogo else self._cfg_escolhida

    def pedir_jogo(self, pedido: dict[str, str] | None, size: QSize | None = None) -> None:
        """O jogo aberto pede ``pedido`` (camada → tema; ``santuario_jogo``); None = fechou, volta à escolha.
        Com ``MAGI_SANTUARIO_TEMA`` (prévias) nada muda."""
        pedido = {c: t for c, t in (pedido or {}).items() if c in PC.CAMADAS} or None
        if pedido == self._jogo:
            return
        if not santuario_jogo.ligado():
            log.info("santuário: %s fixa o tema; o do jogo fica de fora", PC.ENV_TEMA)
            return
        log.info("santuário: tema do jogo %s → %s", self._jogo, pedido)
        self._jogo = pedido
        santuario_jogo.gravar_ativo(pedido)  # trava o menu e o pedido à Condessa enquanto vale
        self.ir_para(self.alvo(), size)

    def pedir_enfeites(self, id_: str | None) -> None:
        """(enfeites por gênero) O id dos enfeites do jogo aberto (``santuario_generos``); None = fechou."""
        self.enfeites.pedir(id_)
        cama = getattr(self.palco.ator, "cama", None)   # o ninho dela também pode ser o do jogo
        if cama is not None:
            cama.pedir(id_)

    def pedir_telas(self, appid: str | None, genero: str | None = None) -> None:
        """(telas dos PCs) O jogo aberto: o ``appid`` da Steam (as capturas) e o gênero (o tom); None =
        fechou."""
        self.telas.pedir_jogo(appid, genero)
        self.cartaz.pedir(genero)
        if self.palco.ator is not None:   # (E1) o jeito dela trocar de piso é o do gênero
            self.palco.ator.genero = partial(genero_da_tela, self)
            self.palco.ator.escuro = lambda: (santuario_luz.nivel_noite(santuario.hora())
                                              >= santuario_luz.NIVEIS / 2)

    def no_gato(self, pos, size: QSize) -> bool:
        """O ponto (px da tela) cai no gato do canto, e há luz para ele ligar e desligar?"""
        k = size.width() / santuario.REF[0]
        return self.luz is not None and santuario_gato.AREA.contains(int(pos.x() / k), int(pos.y() / k))

    def gato_segurado(self, mono: float) -> bool | None:
        """Seguraram o gato: a luz liga ou desliga e ele pisca. True = ligou; ``None`` = não há luz na GPU."""
        if self.luz is None:
            return None
        ligou = self.luz.alternar()
        tam, canto = QSize(*santuario.REF), QRect(0, 0, 200, 140)
        olhos = None
        if self._larg == tam.width():  # noutro tamanho a luz nem acende: o gato emprestado serve
            mold = santuario.no_dispositivo("molduras", tam)
            led = santuario.led_no_dispositivo(tam) if self.fita.acesa else None
            if mold is not None:
                olhos = santuario_gato.olhos_de(mold.copy(canto).toImage(),
                                                led[0].copy(canto).toImage() if led is not None else None)
        self.gato.piscar(ligou, olhos, mono)
        return ligou

    def _gato_e_cartaz(self, mono: float, size: QSize) -> tuple[list[QRect], float]:
        """O que o gato e o cartaz pedem para repintar. O cartaz espera a magia do tema."""
        k, rects = size.width() / santuario.REF[0], []

        def dev(r: QRect) -> QRect:
            return QRectF(r.x() * k, r.y() * k, r.width() * k, r.height() * k).toAlignedRect()

        sujo, nxt = self.gato.tick(mono)
        if sujo:
            rects.append(dev(santuario_gato.AREA))
        if self.troca is None:
            sujo, prazo = self.cartaz.tick(mono, not self.player.animado)
            nxt = min(nxt, prazo)
            caixa = self.cartaz.caixa() if sujo else None
            if caixa is not None:
                rects.append(dev(caixa))
        return rects, nxt

    def _sobre_molduras(self, p: QPainter, dev: QRect, s: float, mono: float) -> None:
        """O que vai colado nas molduras, em px do dispositivo: o cartaz do jogo, a fita e a piscada do gato."""
        k = self._larg / santuario.REF[0]
        self.cartaz.pintar(p, k)
        self._pintar_fita(p, dev, s, mono)
        self.gato.pintar(p, k)

    def _enfeites_tick(self, mono: float) -> float:
        """Os enfeites só no quarto padrão: nem num cenário inteiro nem com o tema de um jogo. Durante a magia
        de uma troca nada entra nem sai (depois dela, sim)."""
        if self.troca is not None:
            return mono + 0.25
        m = santuario.montagem()
        pode = not m.inteiro and not self._jogo
        noite = lambda: santuario_luz.nivel_noite(santuario.hora()) / santuario_luz.NIVEIS  # noqa: E731
        prazo = self.enfeites.passo(self.palco, pode, mono, noite)
        self.enfeites_pets.passo(mono, self.enfeites.elementos, self.palco.elementos)
        return prazo

    def _origem(self, size: QSize) -> tuple[float, float]:
        """De onde a magia sai: o peito dela (fração da tela)."""
        r = self.MASCOT_RECT
        x, y = min(W, max(0.0, r.center().x())) / W, min(H, max(0.0, r.y() + r.height() * .4)) / H
        return x, y

    def _escala_ator(self, size: QSize) -> tuple[float, tuple[float, float]]:
        dx, dy = santuario.deslocamento()
        return self.scale(size), (float(dx), float(dy))

    def _hora_tick(self, size: QSize, mono: float) -> None:
        """A luz mudou de degrau (só tema com luz): monta noutra thread. Um salto grande vira magia. Se a
        montagem falha, fica a luz de agora e a próxima tentativa espera (``_anotar_hora``)."""
        h, m = self._agora_luz, santuario.montagem()
        if h is None or not m.usa_hora or self._static is None or h == santuario.hora():
            return
        if self._hora_falha is not None and self._hora_falha[0] == m and mono < self._hora_falha[2]:
            return
        gpu = self.luz is not None and self.luz.manda  # o shader já anima o salto
        self.troca = santuario_troca.Troca(None, size, self._frentes_de, origem=self._origem(size), hora=h,
                                           suave=gpu or not santuario_luz.salto(santuario.hora(), h))

    def _anotar_hora(self, t: santuario_troca.Troca, mono: float) -> None:
        if not t.erro:
            self._hora_falha = None
            return
        falhas = self._hora_falha[1] if self._hora_falha is not None and self._hora_falha[0] == t.de else 0
        self._hora_falha = (t.de, falhas + 1, mono + min(HORA_TETO_S, HORA_ESPERA_S * 2 ** min(falhas, 9)))

    def _vigiar(self, mono: float) -> None:
        if self._vigia is None or mono < self._vigia_em:
            return
        self._vigia_em = mono + VIGIA_S
        caminho, visto = self._vigia
        agora = self._mtime(caminho)
        mudou = agora != visto and agora is not None
        if mudou:
            self._vigia = (caminho, agora)
        if mono >= self._de_jogo_em:  # um jogo ganhou (ou perdeu) tema: o escolhido à mão sai com a magia
            self._de_jogo_em = mono + JOGOS_S
            de_jogo = self._temas_de_jogo()
            mudou, self._de_jogo = mudou or de_jogo != self._de_jogo, de_jogo
        if not mudou:
            return
        cfg = PC.ler_config(self._caminho_cfg, fora=self._de_jogo)
        self._cfg_escolhida = cfg  # com o tema do jogo valendo, as camadas dele esperam o jogo fechar
        self.ir_para(self.alvo())

    @staticmethod
    def _temas_de_jogo() -> frozenset[str]:
        """Os temas de jogo (fora da escolha à mão); com ``MAGI_SANTUARIO_TEMA`` (prévias) nem lê."""
        if not santuario_jogo.ligado():
            return frozenset()
        try:
            return santuario_jogo.temas_de_jogo()
        except Exception:  # noqa: BLE001 - pasta dos jogos estranha não derruba o HUD
            log.exception("santuário: não li os temas de jogo")
            return frozenset()

    def _troca_tick(self, mono: float, size: QSize) -> tuple[list[QRect], float]:
        self._vigiar(mono)
        if self.troca is None:
            self._hora_tick(size, mono)
        t = self.troca
        if t is None:
            return [], float("inf")
        if t.aparece and t.passo < 0 and self.luz is not None and self.luz.k > 0 and self.a_vista:
            return [], t.prazo(mono)  # a luz na GPU sai primeiro: a magia é da pintura de sempre
        if t.aparece and t.passo < 0 and not self._mudanca_pronta(t, mono):
            return [], min(t.prazo(mono), mono + 0.1)   # (I5, fase 1) ela fica de pé antes da magia
        if t.aparece and "graficos" in t.camadas and self.fita.acesa:
            self.fita.desligar(mono)  # a fita apaga piscando antes de as molduras trocarem
        rects = t.avancar(mono)
        m = self.mudanca
        if m is not None and not m.feita and (t.passo >= santuario_troca.ABRE or t.fim) and not t.erro:
            m.fazer(mono)   # (I5, fase 2) a magia saiu do peito dela: ela e os pets viram areia
        if t.passo >= 0 and size != t.tam and not t.fim and t.para is not None:
            # a tela mudou de tamanho no meio: vai para o fim
            t._terminar()
            rects = [QRect(0, 0, size.width(), size.height())]
        if rects:
            self._refazer_static(rects if t.refazer is None or t.fim else t.refazer, size)
        rects = rects + self._cores_tick(t, size)
        if t.fim:
            self.troca = None
            if self.mudanca is not None and not self.mudanca.feita and not t.erro:
                self.mudanca.fazer(mono)
            self.mudanca = None
            self._bandeiras_por_cenario()
            if t.cfg is None:
                self._anotar_hora(t, mono)
            self._por_chamas()
            self._lider_por_cenario()
            if "graficos" in t.camadas and not t.erro:
                if santuario.montagem().led is not None:
                    self.fita.ligar(mono)  # as molduras novas chegaram: a fita acende e dá o "tcham"
                else:
                    self.fita.apagar()
            if self._proxima is not None:
                cfg, self._proxima = self._proxima, None
                self.trocar_tema(cfg, size)
        return rects, t.prazo(mono)

    def _mudanca_pronta(self, t: santuario_troca.Troca, mono: float) -> bool:
        """(cenário inteiro, I5) A troca carregada muda a geometria? Então, antes da magia, ela fica de pé
        (até ``santuario_mudanca.ESPERA_S``); ``True`` = a magia pode começar."""
        a = self.palco.ator
        if self.mudanca is None:
            if a is None or getattr(a, "geo", None) is None or t.para is None or t.suave:
                return True
            from . import geometria, santuario_mudanca

            geo = t.para.geometria or geometria.SANTUARIO
            if geo == a.geo and geo.tema == a.geo.tema:
                return True
            self.mudanca = santuario_mudanca.Mudanca(self.palco, a, geo, mono)
        return self.mudanca.pronta(mono)

    def _bandeiras_por_cenario(self) -> None:
        """As bandeiras ficam na viga do quarto. Num cenário inteiro, vão para a vaga ``varal`` do tema; sem
        ela, enrolam (com a animação delas) e voltam com o quarto."""
        if self.bandeiras is None:
            return
        m = santuario.montagem()
        if not m.inteiro:
            self.bandeiras.definir(self._equipe)
            return
        geo = getattr(m, "geometria", None)
        varal = geo.vagas.get("varal") if geo is not None else None
        if varal is None:
            self.bandeiras.definir(None)
        else:
            self.bandeiras.definir(self._equipe, santuario_bandeiras.desloc_do_varal(varal))

    def _lider_por_cenario(self) -> None:
        """O líder da equipe na vaga ``lider`` do cenário de agora (``santuario_lider``): entra na primeira
        equipe com a vaga; sem a vaga, ou sem equipe, ele volta para a bola (ou some com o cenário). Fica no
        fim da lista, depois dos elementos do tema (o poste e a lanterna ficam atrás dele)."""
        vaga = santuario_lider.vaga_do_tema(santuario.montagem())
        pk = self._equipe.lider if self._equipe is not None and vaga is not None else None
        if self.lider is None:
            if pk is None:
                return
            self.lider = santuario_lider.Lider()
        els = self.palco.elementos
        if els and els[-1] is not self.lider:
            self.palco.elementos = [e for e in els if e is not self.lider] + [self.lider]
        elif not els:
            self.palco.elementos = [self.lider]
        self.lider.definir(pk, vaga)

    def _cores_tick(self, t: santuario_troca.Troca, size: QSize) -> list[QRect]:
        """(§12.8) As cores dos textos, das barras e dos gráficos andam com a magia: das de antes às do tema
        novo em ``CORES_DEGRAUS`` degraus durante a varredura (cada degrau repinta as caixas); o "tcham" da
        troca já cai sobre as novas. Com erro, voltam as de antes."""
        if self._cores is None:
            if t.fim or t.erro or t.passo < 0 or t.para is None or "graficos" not in t.camadas:
                return []
            para = santuario_molduras.cores(santuario_molduras.tema_das_molduras(t.para))
            de = L.cores_definidas()
            if para == de:
                return []
            self._cores = (de, para, -1)
        de, para, antes = self._cores
        if t.fim or t.erro:
            self._cores = None
            L.definir_cores(de if t.erro else para)
            degrau = -2
        else:
            k = (t.passo - santuario_troca.ABRE) / santuario_troca.VARREDURA
            degrau = round(max(0.0, min(1.0, k)) * CORES_DEGRAUS)
            if degrau == antes:
                return []
            self._cores = (de, para, degrau)
            hoje = L.cores_do_tema()
            L.definir_cores(L.misturar(de or hoje, para or hoje, degrau / CORES_DEGRAUS))
        s = self.scale(size)
        return [dev_rect(r, s) for r in CAIXAS_RECT.values()]

    def _refazer_static(self, rects: list[QRect], size: QSize) -> None:
        """Repinta só ``rects`` no fundo em cache (o resto dele não mudou)."""
        if self._static is None:
            return
        s = self.scale(size)
        for pm in self._static[1].values():
            p = QPainter(pm)
            for r in rects:
                p.save()
                p.setClipRect(r)
                p.scale(s, s)
                self.draw_static(p, s)
                p.restore()
            p.end()

    def _frente_keys(self) -> dict[str, object]:
        from . import condessa_pontos as cp
        from . import geometria

        fr = [*geometria.SANTUARIO.frentes.values(), *(f for f in cp._imagens_braseiro() or () if f)]
        return {Path(f.imagem).name: f for f in fr}

    def _frentes_de(self, m: PC.Montagem, size: QSize, h: santuario_luz.Hora | None = None) -> dict:
        """Todos os recortes que cobrem a Condessa na montagem ``m``: os do tema e, no resto, os arquivos."""
        from . import condessa_pontos as cp

        out = dict(santuario.frentes(m, size, h=h))
        s = self.scale(size)
        for nome, fr in self._frente_keys().items():
            if nome not in out:
                cp._FRENTES.pop((fr, size.width(), size.height()), None)
                fd = cp.frente_no_dispositivo(fr, s)
                if fd is not None:
                    out[nome] = fd
        return out

    def _por_frentes(self, size: QSize) -> None:
        """Põe os recortes do tema no cache do ``condessa_pontos`` (é de lá que o ator e os pets os tiram). No
        padrão não há nada para pôr: valem os arquivos, como sempre."""
        t = self.troca
        obra = t.frentes if t is not None else None
        fr = obra if obra is not None else santuario.frentes(santuario.montagem(), size)
        if not fr and not self._postas:
            return
        from . import condessa_pontos as cp

        for nome, chave in self._frente_keys().items():
            k = (chave, size.width(), size.height())
            if nome in fr:
                cp._FRENTES[k] = fr[nome]
            elif nome in self._postas:
                cp._FRENTES.pop(k, None)
        self._postas = set(fr)

    # ---------------------------------------------------------------- planos (parallax, V0)

    def desl_base(self, s: float | None = None) -> tuple[float, float]:
        """O deslocamento do plano do ambiente na base 1920 (``s``: escala; padrão a da última pintura)."""
        dx, dy = santuario.deslocamento()
        s = s or self._larg / W
        return dx / s, dy / s

    def no_plano(self, r: QRectF, pl: str = "ambiente", s: float | None = None) -> QRectF:
        """``r`` (base 1920, no plano ``pl``) onde ele cai na tela."""
        if pl != "ambiente":
            return QRectF(r)
        ox, oy = self.desl_base(s)
        return QRectF(r).translated(ox, oy)

    # ---------------------------------------------------------------- dados

    def dados(self, snap: Snapshot, now: datetime) -> dict:
        d = {f.name: getattr(snap, f.name) for f in fields(snap)}
        d["agora"] = now
        d["track"] = self.player.faixa_texto(snap.track)
        d["steam_troca"] = self.steam.mostra() if self.steam.visto else None
        d["energia_mostra"] = self.energia.mostra() if self.energia.visto else None
        d["energia_fim"] = self.energia_fim.mostra() if self.energia_fim.visto else None
        if self.letreiros[0].visto:
            d["estados"] = [(x.antes, x.atual, x.andamento(), x.mostra()[2]) for x in self.letreiros]
        d["clima"] = self.topo.mostra() if self.topo.visto else santuario_clima_topo.VAZIO
        d["radio_paginas"] = self._radio_pags
        d["radio_vis"] = self._radio_vis
        return d

    def _chave_caixa(self, nome: str, snap: Snapshot, dados: dict, now: datetime) -> tuple:
        out: list = []
        for tipo, chave in ITENS[nome]:
            if tipo == "t":
                out.append(ST.valor(chave, snap, dados, now))
            elif tipo == "b":
                out.append(ST.fracao(chave, snap))
            else:
                out.append(tuple(ST.serie(chave, snap, dados)))
        if nome == "radio":
            out += [dados["radio_vis"], tuple(sorted(dados["radio_paginas"].items()))]
        if nome == "historico":
            out.append(tuple(snap.history_axis))
        if nome == "clima":  # o ícone (a troca, a aparição, as gotas e o brilho)
            m = dados["clima"]
            out += [m["icone"], m["revela"], m["brilho"], m["gota"]]
        if nome == "player" and dados["track"] is not None:
            t = dados["track"]  # durante a troca, o texto ainda é o da faixa que sai
            out += [t.title, t.artist, ms.mmss(t.position), ms.mmss(t.length),
                    t.cover.cacheKey() if t.cover is not None else None]
        return tuple(out)

    # ---------------------------------------------------------------- a Condessa (face) e o balão

    @property
    def MASCOT_RECT(self) -> QRectF:  # noqa: N802 - o mesmo nome do atributo do MainScreen
        """A silhueta dela no quadro atual (base 1920): o "face" (push-to-talk, hover, arrasto)."""
        return self.no_plano(self._mascot_no_plano())

    def _mascot_no_plano(self) -> QRectF:
        a = self.palco.ator
        if a is None:
            x, piso = SP.PONTOS["casa"]
            return QRectF(SP.base(x - 70), SP.base(SP.PISOS[piso] - 230), SP.base(140), SP.base(230))
        try:
            from .condessa_pontos import rect_base

            s, o = a.escala_atual
            i = a.player.indice
            q = a.folha.quadros[i]
            x0, y0, x1, y1 = a.quadros.caixa_opaca(i)
            d = a.rect_dispositivo(s, o)
            k = d.width() / max(1, q.w)
            r = QRect(round(d.x() + x0 * k), round(d.y() + y0 * k), round((x1 - x0) * k),
                      round((y1 - y0) * k))
            return rect_base(r, s, o)
        except Exception:  # noqa: BLE001 - ator sem as peças: o retângulo inteiro do quadro
            rs = a.rects()
            return QRectF(rs[-1]) if rs else QRectF()

    # ---------------------------------------------------------------- o clique nela (companhia/alvos)

    def _quadro_dela(self) -> tuple[int, QImage, QRect] | None:
        """(índice, a imagem, onde ela cai na tela em px do dispositivo) do quadro atual; ``None`` sem ele ou
        com a pose de um cenário no lugar do corpo."""
        a = self.palco.ator
        if a is None or getattr(a, "pose_ativa", False) or not hasattr(a, "quadros"):
            return None
        s, o = a.escala_atual
        dx, dy = santuario.deslocamento()
        r = a.rect_dispositivo(s, o).translated(round(dx - o[0]), round(dy - o[1]))
        return a.player.indice, a.imagem_atual(), r

    def _mapa_dela(self, i: int) -> np.ndarray:
        m = self._partes.get(i)
        if m is None:
            from .condessa_ator import _ancoras

            a = self.palco.ator
            anc = _ancoras(a._ancora_json, *a._json_temas) if a._ancora_json is not None else None
            m = alvos.classificar(_rgba(a.quadros.imagem(i)), anc.do_indice(i) if anc is not None else None)
            self._partes[i] = m
            if len(self._partes) > 12:
                self._partes.popitem(last=False)
        return m

    def na_base(self, pos: QPoint | QPointF, size: QSize) -> tuple[float, float]:
        """O ponto do widget na base 1920 do quarto (sem o deslocamento da câmera)."""
        s, _o = self.palco.ator.escala_atual
        dx, dy = santuario.deslocamento()
        return (pos.x() - dx) / s, (pos.y() - dy) / s

    def alvo_dela(self, pos: QPoint | QPointF, size: QSize) -> str | None:
        """A parte dela no ponto (px do widget): "rosto", "cabelo", "botas", "chaveiro" ou "corpo"; ``None`` =
        fora dela, também no transparente do quadro."""
        s = self.scale(size)
        if not self.MASCOT_RECT.contains(QPointF(pos.x() / s, pos.y() / s)):
            return None
        try:
            q = self._quadro_dela()
            if q is None:
                return "corpo"
            i, img, r = q
            x = math.floor((pos.x() - r.x()) * img.width() / max(1, r.width()))
            y = math.floor((pos.y() - r.y()) * img.height() / max(1, r.height()))
            if not img.rect().contains(x, y) or not img.pixel(x, y) >> 24:
                return None
            m = self._mapa_dela(i)
            if m[y, x] == 0 and self.palco.ator.quadros.imagem(i).pixel(x, y) >> 24:
                return None  # os "z" do sono e o vapor do chá
            return alvos.parte(m, x, y) or "cabelo"  # fora do quadro parado só o cabelo balança
        except Exception:  # noqa: BLE001 - ator sem as peças: vale o retângulo
            log.exception("santuário: falhou o alvo do clique nela")
            return "corpo"

    def _brilho_rect(self, alvo: str | None) -> QRectF | None:
        if alvo == "face":
            return self.MASCOT_RECT
        return self.hit_rects().get(alvo) if alvo else None

    def _brilho_sujo(self, alvo: str | None, s: float) -> list[QRect]:
        r = self._brilho_rect(alvo)
        return [] if r is None or r.isEmpty() else [dev_rect(r, s).adjusted(-3, -3, 3, 3)]

    def realcar(self, alvo: str | None, pos: QPoint | QPointF | None, size: QSize) -> list[QRect]:
        """O mouse está sobre ``alvo`` (o do ``hit``): o que repintar, só quando muda (c13)."""
        self._brilho_em = None if pos is None else (QPointF(pos), QSize(size))
        novo = alvo if self._brilho_rect(alvo) is not None else None
        if novo == self.brilho:
            return []
        velho, self.brilho = self.brilho, novo
        s = self.scale(size)
        return self._brilho_sujo(velho, s) + self._brilho_sujo(novo, s)

    def pulso(self, mono: float, size: QSize) -> list[QRect]:
        """Ela sentiu o clique: o contorno acende na hora, antes de qualquer fala."""
        self._pulso_ate = mono + PULSO_S
        return self._brilho_sujo("face", self.scale(size))

    def _brilho_tick(self, mono: float, s: float) -> tuple[list[QRect], float]:
        """Apaga o pulso no prazo e o brilho dela quando ela sai de baixo do mouse parado."""
        rects: list[QRect] = []
        if self._pulso_ate > -math.inf and mono >= self._pulso_ate:
            self._pulso_ate = -math.inf
            rects = self._brilho_sujo("face", s)
        if self.brilho == "face" and self._brilho_em is not None:
            p = self._brilho_em[0]
            if not self.MASCOT_RECT.contains(QPointF(p.x() / s, p.y() / s)):
                self.brilho = None
                rects = self._brilho_sujo("face", s)
        return rects, self._pulso_ate if self._pulso_ate > -math.inf else math.inf

    def _pintar_brilho(self, p: QPainter, s: float, dev: QRect, mono: float) -> None:
        """O contorno dela ou a luz fraca no botão. Painter na escala da base."""
        pulso = mono < self._pulso_ate
        if self.brilho is None and not pulso:
            return
        p.save()
        p.resetTransform()
        if self.brilho not in (None, "face"):
            r = dev_rect(self._brilho_rect(self.brilho) or QRectF(), s)
            if dev.intersects(r):
                p.fillRect(r, QColor(255, 226, 170, 16))
                p.setPen(QColor(255, 226, 170, 90))
                p.drawRect(r.adjusted(0, 0, -1, -1))
        q = self._quadro_dela() if pulso or self.brilho == "face" else None
        if q is not None and dev.intersects(q[2]):
            i, img, r = q
            chave = (i, img.cacheKey())
            if self._contorno is None or self._contorno[0] != chave:
                self._contorno = (chave, _linha(alvos.contorno(_rgba(img)[..., 3])))
            p.setClipRect(dev.intersected(dev_rect(QUARTO, s)))
            p.setOpacity(1.0 if pulso else 0.55)
            p.drawImage(r, self._contorno[1])
        p.restore()

    # ---------------------------------------------------------------- balão de fala (santuario_balao)

    def falar_ja(self, snap: Snapshot) -> None:
        """A fala de um clique acabou de entrar em ``snap.caption``: o próximo ``scene_tick`` já abre o balão,
        mesmo se for igual à última que ele recolheu."""
        self._snap, self.fala_inteira = snap, ""
        self._lida = self._cap_vista = None

    def calar_fala(self, texto: str) -> None:
        """A fala ``texto`` vai na caixa, com botões (``pergunta_quarto``): o balão não a mostra também."""
        self._calada = texto

    def fala_lida(self) -> bool:
        """O balão já recolheu a legenda que segue em ``snap.caption``?"""
        return self._lida is not None and self._snap is not None and self._snap.caption == self._lida

    def _balao_quer(self, snap: Snapshot | None) -> str | None:
        """"texto", "ouvindo", "pensando" ou ``None`` (calada, ou com a caixa da conversa no ar)."""
        if self.caixa.viva:
            return None
        if snap is None:
            return None
        fase = snap.chip if snap.chip is not None else snap.magui_state
        if snap.caption is not None and (snap.caption != self._lida or fase == "speaking"):
            if self._calada is not None and self._calada.startswith(snap.caption):
                return None
            return "texto"
        return {"listening": "ouvindo", "thinking": "pensando"}.get(fase)

    def balao_visivel(self, snap: Snapshot | None) -> bool:
        """Só com fala (ou ouvindo/pensando), e enquanto se recolhe."""
        return self.balao.vivo or self._balao_quer(snap) is not None

    def por_fala(self, snap: Snapshot, inteira: str) -> None:
        """O estado atual dela e a fala toda (o HUD chama antes de ``caption_feed``)."""
        self._snap, self.fala_inteira = snap, inteira

    def _balao_tick(self, snap: Snapshot | None, agora: float | None = None) -> bool:
        """Leva o balão até agora; True = ele mudou (ou sumiu e ainda está na tela)."""
        agora = self.clock() if agora is None else agora
        if snap is not None:
            fase = snap.chip if snap.chip is not None else snap.magui_state
            if fase != self._fase_dela:
                self._fase_dela = fase
                if fase in ("listening", "thinking"):  # o turno é outro: a fala de antes já foi
                    self._lida = snap.caption
            cap = snap.caption
            if fase == "speaking" or cap is None:
                self._lida = self._cap_vista = None
            elif cap != self._lida:
                self._lida = None
                if self._cap_vista is None or self._cap_vista[0] != cap:
                    self._cap_vista = (cap, agora + santuario_balao.leitura_s(cap))
                elif agora >= self._cap_vista[1] and not self.balao.lendo(agora):
                    self._lida, self._cap_vista = cap, None
        self.balao.larg, self.balao.desl = self._larg, santuario.deslocamento()
        if snap is not None:
            self.balao.alimentar(self._balao_quer(snap), snap.caption or "", self.fala_inteira,
                                 snap.mood_dela, ms.momento_nome(snap.momento), agora)
        mudou = self.balao.avancar(self._cabeca(), agora)
        return mudou or (not self.balao.vivo and self._balao_pintado is not None)

    def _cabeca(self) -> tuple[float, float, float, float] | None:
        """A cabeça dela em px do dispositivo, no plano do ambiente."""
        a = self.palco.ator
        try:
            c = a.cabeca_rect() if a is not None and hasattr(a, "cabeca_rect") else None
        except Exception:  # noqa: BLE001
            log.exception("santuário: cabeca_rect do ator falhou")
            return None
        if c is None:
            return None
        s = self._larg / W
        return c[0] * s, c[1] * s, c[2] * s, c[3] * s

    def _corpo_dela(self) -> tuple[float, float, float, float] | None:
        """A silhueta dela em px do dispositivo, na tela."""
        a = self.palco.ator
        if a is None or not hasattr(a, "quadros"):
            return None
        img = a.quadros.imagem(a.player.indice)
        from .condessa_ator import _faixa_de_cima

        f = _faixa_de_cima(img, img.height())
        if f is None:
            return None
        d, (dx, dy) = a.rect_dispositivo(self._larg / W), santuario.deslocamento()
        kx, ky = d.width() / img.width(), d.height() / img.height()
        return d.x() + f[0] * kx + dx, d.y() + f[1] * ky + dy, (f[2] - f[0]) * kx, (f[3] - f[1]) * ky

    def caixa_situar(self) -> None:
        """Onde ela está agora, para a caixa da conversa (antes de cada ``mostrar`` e a cada passo)."""
        c, (dx, dy) = self._cabeca(), santuario.deslocamento()
        self.caixa.situar(self._larg, c and (c[0] + dx, c[1] + dy, c[2], c[3]), self._corpo_dela())

    def _na_base(self, r: QRect) -> QRectF:
        s = self._larg / W
        return QRectF(r.x() / s, r.y() / s, r.width() / s, r.height() / s)

    def balao_rect(self) -> QRectF:
        """O corpo do balão, onde ele está agora (base 1920)."""
        return self._na_base(self.balao.corpo())

    def _balao_particulas(self) -> QRectF | None:
        """O balão visível (com o rabo, base 1920) para as pétalas sumirem atrás dele; senão ``None``."""
        return self.balao_area() if self.balao.vivo else None

    def balao_area(self) -> QRectF:
        """Tudo o que o balão pode pintar (base 1920): o que o grupo "talk" repinta."""
        return self._na_base(self.balao.toda())

    def _balao_sujos(self, s: float) -> list[QRect]:
        """Onde o balão estava e onde está: um retângulo só quando se tocam (cada um custa uma pintura)."""
        out = [dev_rect(self._balao_pintado, s)] if self._balao_pintado is not None else []
        if self.balao.vivo:
            novo = dev_rect(self.balao_area(), s)
            out = [novo.united(out[0])] if out and novo.intersects(out[0]) else [*out, novo]
        return out

    def _balao_na_pintura(self, snap: Snapshot) -> None:
        """O estado de ``snap`` no balão sem andar o relógio: um quadro é pintado em vários pedaços, e o balão
        tem de ser o mesmo em todos. O que mudar aqui vai sujo no próximo ``scene_tick``."""
        agora, ultimo = self.clock(), self.balao.mono
        if ultimo is not None and 0 <= agora - ultimo < .25:
            agora = ultimo
        if self._balao_tick(snap, agora):
            self._balao_deve = True

    def caption_feed(self, txt: str | None, now: float | None = None) -> bool:
        return self._balao_tick(self._snap, now)

    def caption_deadline(self, now: float | None = None) -> float | None:
        """O próximo quadro do balão (``None`` = parado ou a tela escondida)."""
        now = self.clock() if now is None else now
        if not self.a_vista:
            return None
        ds = [self.balao.prazo(now)]
        if self._cap_vista is not None:
            ds.append(max(self._cap_vista[1], now + .03))
        return min(ds) if min(ds) < math.inf else None

    def caption_wheel(self, lines: float, now: float | None = None) -> bool:
        """Roda do mouse no balão: volta (``lines`` > 0) ou avança uma página."""
        now = self.clock() if now is None else now
        return self.balao.roda(lines, now) and self._balao_tick(self._snap, now)

    def caption_hit(self, pos: QPoint | QPointF, size: QSize) -> bool:
        s = self.scale(size)
        pt = QPointF(pos.x() / s, pos.y() / s)
        return self.balao.vivo and self.balao_rect().contains(pt)

    def tip_anchor(self) -> QRectF | None:
        return None  # sem o medidor de humor no santuário (por enquanto)

    def hover_rects(self) -> dict[str, QRectF]:
        # sem o medidor de humor; a rádio: o mouse em cima pausa o dial
        return {"radio": CAIXAS_RECT["radio"]}

    # ---------------------------------------------------------------- palco

    def scene_tick(self, mono: float | None = None, size: QSize | None = None) -> tuple[list[QRect], float]:
        mono = time.monotonic() if mono is None else mono
        self._passos += 1  # o que foi medido para a pintura de antes não vale mais (``_Quadro``)
        prazo_enfeites = self._enfeites_tick(mono)  # antes do palco andar: quem entra já anda neste passo
        # os animados antes do palco: o ``NaGpu`` (no palco) já vê o quadro deste passo
        anim, prazo_anim = self._animados_tick(mono, size or QSize(round(W), round(H)))
        for e in self.palco.elementos:  # (V6) um vento só: quem chega sem ele (as brasas) ganha o da tela
            if getattr(e, "quer_vento", False):
                e.vento = self.vento
        rects, nxt = super().scene_tick(mono, size)
        nxt = min(nxt, prazo_enfeites, prazo_anim, self._visao_tick(mono))  # a visão geral (o gamerhud pinta)
        size = size or QSize(round(W), round(H))
        s = self.scale(size)
        tema, prazo = self._troca_tick(mono, size)
        nxt = min(nxt, prazo)
        capa, prazo = self.player.tick(self._snap, mono, size.width())
        tema, nxt = tema + capa, min(nxt, prazo)
        fita, prazo = self._fita_tick(mono, size)
        tema, nxt = tema + fita, min(nxt, prazo)
        extra, prazo = self._gato_e_cartaz(mono, size)
        tema, nxt = tema + extra, min(nxt, prazo)
        extra, prazo = self._brilho_tick(mono, s)
        tema, nxt = tema + extra, min(nxt, prazo)
        if self._snap is not None:
            quieto = not self.player.animado or self._snap.gaming
            sujo, prazo = self.steam.tick(self._snap.steam, mono, quieto)
            tema, nxt = tema + ([dev_rect(STEAM_RECT, s)] if sujo else []), min(nxt, prazo)
            sujos, prazo = self._estados_tick(self._snap, mono, quieto)
            tema, nxt = tema + [dev_rect(r, s) for r in sujos], min(nxt, prazo)
            sujo, prazo = self._energia_tick(self._snap, mono, quieto)
            tema, nxt = tema + ([dev_rect(ENERGIA_RECT, s)] if sujo else []), min(nxt, prazo)
            sujo, prazo = self._clima_tick(mono, quieto)
            if sujo is not None:
                tema.append(dev_rect(CAIXAS_RECT["clima"] if sujo == "tudo" else CLIMA_ICONE, s))
            nxt = min(nxt, prazo)
            chuva, prazo = self._chuva_tick(mono, size, quieto)
            tema, nxt = tema + chuva, min(nxt, prazo)
            nuvens, prazo = self._nuvens_tick(mono, size, quieto)
            tema, nxt = tema + nuvens, min(nxt, prazo)
            sujo, prazo = self._radio_tick(self._snap, mono, quieto)
            tema, nxt = tema + ([dev_rect(CAIXAS_RECT["radio"], s)] if sujo else []), min(nxt, prazo)
        tema = tema + anim
        if self.caixa.viva:  # antes da câmera, que devolve cedo; no relógio do passo (``mono``), o do mouse
            self.caixa_situar()
            if self.caixa.avancar(mono):
                tema.append(self.caixa.area())
                self._balao_deve = self._balao_deve or not self.caixa.viva  # sumiu: a vez é do balão
            nxt = min(nxt, self.caixa.prazo(mono))
        so_gpu = False
        if self.luz is not None:
            da_luz, prazo, por_baixo = self.luz.tick(mono, size, self.palco.sujos())
            nxt, so_gpu = min(nxt, prazo), not por_baixo
            tema = tema + da_luz
        if self._camera_tick(mono, size):  # um passo da câmera: a tela inteira, uma vez
            self.animados.refazer()
            return [QRect(0, 0, size.width(), size.height())], min(nxt, self.camera.prazo(mono))
        if not so_gpu:  # com a GPU quem anda é o shader, no ritmo da luz
            nxt = min(nxt, self.camera.prazo(mono))
        if rects and santuario.deslocamento() != (0, 0):
            # os sujos do palco estão no plano de quem os deu; sem saber de quem é cada um, vão nos
            # planos que existem (quase sempre só o do ambiente)
            planos = {"ambiente"} | {plano(e) for e in self.palco.elementos}
            full = QRect(0, 0, size.width(), size.height())
            rects = [dev_rect(self.no_plano(r, pl, s), s).intersected(full)
                     for r in self.palco.sujos() for pl in planos]
        if so_gpu:  # o que se mexeu no quarto chega no quadro da luz; fora dela (o canto, o musgo), repinta
            rects = [r for r in rects if not r.intersects(santuario_gpu_luz.RECT)]
        agora = self.clock()
        if self._balao_tick(self._snap, agora) or self._balao_deve:  # a cabeça andou, ou ele se mexeu
            self._balao_deve = False
            rects = rects + self._balao_sujos(s)
        return rects + tema, min(nxt, mono + self.balao.prazo(agora) - agora)

    def _radio_tick(self, snap: Snapshot, mono: float, quieto: bool) -> tuple[bool, float]:
        """(2026-12-09) O dial da rádio: as estações no ar, a troca sozinha e o ❚❚ com o mouse em cima."""
        for leitor in (self.gym, self.learn):
            if leitor is not None:
                leitor.a_vista = self.a_vista
        self._radio_pags = radio_dial.paginas(self.gym.ultima() if self.gym is not None else None,
                                              list(snap.news), datetime.now().date(),
                                              self.learn.ultima() if self.learn is not None else None)
        no_ar = tuple(self._radio_pags)
        for est, ligada in (("estudos", self.learn is not None), ("academia", self.gym is not None),
                            ("noticias", True)):  # a roda para nelas também (a troca sozinha, não)
            self._radio_pags.setdefault(est, radio_dial.fora_do_ar(est, ligada))
        sujo, prazo = self.dial.tick(no_ar, mono, self.hover == "radio", quieto,
                                     self._radio_pags)
        self.cartaz.pecas.lacre = self.dial.atual is not None  # (D14) ela assina o que está no ar
        self._radio_vis = self.dial.mostra(mono)
        return sujo, prazo

    def radio_roda(self, pos: QPoint | QPointF, size: QSize, passos: float,
                   mono: float | None = None) -> bool:
        """A roda do mouse em cima da rádio passa de página. True se o evento era dela (mesmo sem trocar)."""
        s = self.scale(size)
        if not CAIXAS_RECT["radio"].contains(QPointF(pos.x() / s, pos.y() / s)):
            return False
        mono = time.monotonic() if mono is None else mono
        quieto = self._snap is not None and (not self.player.animado or self._snap.gaming)
        self.dial.roda(passos, mono, quieto)
        return True

    def radio_clicavel(self) -> bool:
        """A rádio é botão na ACADEMIA (a visão geral) e nos ESTUDOS (abre o app no navegador)."""
        if self.dial.atual == "estudos":
            return self.learn is not None
        return self.dial.atual == "academia" and self.gym is not None

    def abrir_estudos(self, abrir=None) -> bool:
        """O clique na rádio com os ESTUDOS à vista: o ``app`` do config (conferido no ``learn_hoje``: só
        https) no navegador. ``abrir``: injetável (testes). True se o clique era daqui."""
        if self.dial.atual != "estudos" or self.learn is None:
            return False
        if not (abrir or QDesktopServices.openUrl)(QUrl(self.learn.cfg.app)):
            log.info("estudos: o navegador não abriu")
        return True

    def abrir_visao(self, mono: float) -> bool:
        """O clique na rádio: a visão geral da academia abre (com a última lida) e a leitura nova sai numa
        thread. False se a estação à vista não tem visão geral."""
        if self.dial.atual != "academia" or self.gym is None:
            return False
        self._visao_aberta, self._visao_t0, self._visao_passo = True, mono, -1
        self._visao_versao = self.gym.visao_versao
        self._visao_tinha = self.gym.visao() is not None
        self.gym.pedir_visao()
        self.visao_suja = True
        return True

    def fechar_visao(self) -> None:
        self._visao_aberta = False
        self.visao_suja = False

    def _visao_tick(self, mono: float) -> float:
        """A animação da visão geral aberta: marca ``visao_suja`` a cada quadro dela e devolve o prazo."""
        if not self._visao_aberta or self.gym is None:
            return math.inf
        if self.gym.visao_versao != self._visao_versao:  # chegou a leitura nova
            self._visao_versao = self.gym.visao_versao
            if not self._visao_tinha and self.gym.visao() is not None:  # a primeira: anima agora, com dados
                self._visao_t0, self._visao_tinha, self._visao_passo = mono, True, -1
            self.visao_suja = True
        t = mono - self._visao_t0
        if radio_visao.animando(t):
            self.visao_suja = True
            return mono + 1 / 30
        passo = int(t / radio_visao.PULSO_S)  # depois, o pulso da anilha de hoje (e o "sintonizando…")
        if passo != self._visao_passo:
            self._visao_passo = passo
            self.visao_suja = True
        return self._visao_t0 + (passo + 1) * radio_visao.PULSO_S

    def pintar_visao(self, p: QPainter, size: QSize, region: QRect) -> None:
        """O painel da visão geral (o ``WiredUI.paint_detail`` com ``kind="academia"`` chama aqui)."""
        r = dev_rect(VISAO_RECT, size.width() / W)
        if not region.intersects(r):
            return
        p.save()
        p.setClipRect(region.intersected(r))
        v = self.gym.visao() if self.gym is not None else None
        falhou = self.gym is not None and self.gym.visao_falhou
        radio_visao.pintar(p, r, v, time.monotonic() - self._visao_t0, size.width(), falhou,
                           self.gym.visao_em if self.gym is not None else None)
        p.restore()

    def _fita_tick(self, mono: float, size: QSize) -> tuple[list[QRect], float]:
        """(§12.7) A fita de LED: (os retângulos dela, se o nível mudou; o próximo prazo). Sem fita no tema,
        nada."""
        led = santuario.led_no_dispositivo(size)
        if led is None:
            return [], float("inf")
        if self._fita_ligar:
            self._fita_ligar = False
            self.fita.ligar(mono)
        snap = self._snap
        vivo = santuario_molduras.vivo(santuario_molduras.tema_das_molduras(santuario.montagem()))
        self.fita.definir_vivo(vivo)  # a piscada e o raio da cara, no lugar do pulso
        # com jogo aberto, para; a não ser que a fita ande com o jogo (``com_jogo``) ou o tema seja o do próprio
        # jogo (o Night City só existe com o Cyberpunk aberto: Pedro, 2026-12-10)
        jogo = (snap is not None and snap.gaming and not (vivo is not None and vivo.com_jogo)
                and not self._jogo)
        self._fita_quieto = not self.player.animado or jogo
        sujo, prazo = self.fita.tick(mono, self._fita_quieto)
        if sujo == "tudo":
            return list(led[1]), prazo
        return (self._canais(size.width()) if sujo == "canais" else []), prazo

    def _canais(self, largura: int) -> list[QRect]:
        """Os canais das fitas do tema das molduras de agora, em px desta tela (guardados: o pulso pergunta
        muito)."""
        m = santuario.montagem().molduras
        if self._canais_de is None or self._canais_de[0] != (m, largura):
            tema = santuario_molduras.tema_das_molduras(santuario.montagem())
            self._canais_de = ((m, largura), [QRect(*r) for r in santuario_molduras.canais(tema, largura)])
        return self._canais_de[1]

    def _so_canal(self, dev: QRect, s: float) -> bool:
        """``dev`` cabe num canal da fita e nada além da moldura e da fita pinta ali: o caminho curto do
        pulso."""
        if self.troca is not None or not self.fita.acesa:
            return False
        if not any(c.contains(dev) for c in self._canais(self._larg)):
            return False
        por_cima = [ms.CARTAO_RECT]  # o cartão de pareamento
        if self.balao.vivo or self._balao_pintado is not None:
            por_cima.append(self.balao_area())
        if self.caixa.viva and dev.intersects(self.caixa.toda()):
            return False
        return not any(dev.intersects(dev_rect(r, s)) for r in por_cima)

    def _pintar_fita(self, p: QPainter, dev: QRect, s: float, mono: float) -> None:
        f = self.fita
        santuario.paint_led(p, dev, santuario.tamanho_dispositivo(s), f.nivel_base(mono),
                            f.nivel(mono, self._fita_quieto), self._canais(self._larg))

    def _animados_tick(self, mono: float, size: QSize) -> tuple[list[QRect], float]:
        """As camadas animadas do tema de fundo (``santuario_animados``): carrega quando o tema muda (só
        depois da magia da troca: elas entram se materializando) e avança, até ``FPS_TETO`` quadros por
        segundo. Paradas só com ``graficos_animados = false``: com jogo aberto seguem (Pedro, 2026-12-10: o
        Night City só aparece com o Cyberpunk aberto). Com a luz na GPU na tela, quem as pinta é o ``NaGpu``
        (no palco, na camada vivo): os retângulos daqui ficam de fora."""
        if self.troca is not None:
            return [], float("inf")
        m = santuario.montagem()
        fundo = m.fundo or PC.Fundo()
        de = (fundo.animados, m.pasta_fundo)
        if de != self._animados_de:
            self._animados_de = de
            velhas = self.animados.caixas()
            self.animados.fechar()
            conf = PC.ler_conferencia(m.pasta_fundo) if m.pasta_fundo is not None else None
            self.animados = santuario_animados.Animados.do_tema(fundo.animados, m.pasta_fundo, conf,
                                                                santuario.FRACAO_CEU)
            a = self.animados
            a.desl = santuario.deslocamento
            a.fundo_px = lambda tam: santuario.no_dispositivo("ceu", tam)
            a.quarto_px = santuario.ambiente_estendido
            a.perto_px = lambda tam: santuario.plano_no_dispositivo("perto", tam)
            if velhas:
                return velhas, mono
        self.animados.k = size.width() / santuario.REF[0]
        quieto = self._snap is None or not self.player.animado
        if not quieto and mono < self._animados_prox:   # o teto: outro tick (ela, o palco) não os adianta
            return [], self._animados_prox
        rects, prazo = self.animados.tick(mono, quieto)
        if prazo < math.inf:
            self._animados_prox = mono + 1 / santuario_animados.FPS_TETO
            prazo = max(prazo, self._animados_prox)
        if self.luz is not None and self.luz.manda:
            rects = []   # o NaGpu sujou a camada da luz
        return rects, prazo

    def _frentes_dos_animados(self) -> tuple[QImage | None, QImage | None]:
        """(NaGpu) A estrutura e o plano perto do tema de agora, px QHD (o que tampa os animados na GPU)."""
        m = santuario.montagem()
        est = m.pilha[0].caminho if (m.inteiro and m.pilha) else santuario.caminhos()["ambiente"]
        perto = m.plano("perto", 2) if m.planos else None
        chave = (str(est), str(perto.caminho) if perto is not None else None)
        if chave != self._holo_frentes_de:
            self._holo_frentes_de = chave

            def abrir(c):
                img = QImage(c) if c else QImage()
                return None if img.isNull() else img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)

            self._holo_frentes = (abrir(chave[0]), abrir(chave[1]))
        return self._holo_frentes

    def _camera_dos_planos(self, mono: float) -> dict[str, tuple[int, int]]:
        """(NaGpu e o neon) Onde a câmera da GPU põe cada plano do céu agora (px QHD): o longe e o perto na
        profundidade do ``[fundo]``, o vidro (o AV que passa rente à janela) no meio do caminho até a estrutura,
        que fica parada."""
        luz = self.luz
        if luz is None or not hasattr(luz, "desl"):
            return {}
        desl = luz.desl(mono)
        if desl == (0.0, 0.0):
            return {}
        f = santuario.montagem().fundo or PC.Fundo()
        longe, perto = f.longe.profundidade, f.perto.profundidade
        prof = {"longe": longe, "perto": perto, "vidro": (perto + santuario_gpu.PIVO) / 2}
        return {pl: santuario_gpu.no_plano(desl, d) for pl, d in prof.items()}

    def _energia_tick(self, snap: Snapshot, mono: float, quieto: bool) -> tuple[bool, float]:
        """A energia (a rolagem e a aparição) e a fase do pedaço da direita (kWh, DESDE e, com tarifa, o custo, que
        se alternam: apaga e escreve letra por letra, com o tcham; com jogo aberto, troca direto): (repintar?,
        próximo prazo)."""
        if ENERGIA_RECT is None:
            return False, float("inf")
        sujo, nxt = self.energia.tick(snap.energia, mono, quieto)
        lt = snap.energia
        if lt is None:
            fase, troca = "kwh", float("inf")
        else:
            fase, troca = EN.fase_fim(mono, lt.custo is not None)
        s2, p2 = self.energia_fim.tick(fase, mono, quieto)
        return sujo or s2, min(nxt, p2, troca)

    def _clima_tick(self, mono: float, quieto: bool) -> tuple[str | None, float]:
        """O clima do topo: olha o ``self.clima`` a cada ``OLHAR_S`` (só lê um valor pronto) e anima
        (``Topo.tick``). Só começa com a tela à vista (a aparição é para ser vista). Devolve (o que repintar,
        o próximo prazo)."""
        ct = santuario_clima_topo
        c = self.clima
        if c is not None and self.a_vista:
            c.iniciar()  # a thread da rede (só com um lugar no config; uma vez só)
        if not self.a_vista and not self.topo.visto:
            return None, math.inf
        if self._clima_vis is None or mono - self._clima_olhado >= ct.OLHAR_S:
            self._clima_olhado = mono
            self._clima_vis = ct.visual(c.tempo() if c is not None else None, c is not None and c.tem_lugar,
                                        datetime.now(), c is not None and c.falhou)
        sujo, prazo = self.topo.tick(self._clima_vis, mono, quieto)
        return sujo, min(prazo, self._clima_olhado + ct.OLHAR_S)

    def _chuva_tick(self, mono: float, size: QSize, quieto: bool) -> tuple[list[QRect], float]:
        """A chuva do quarto na CPU (``santuario_chuva_cpu``): só aparece sem a GPU mandando e fora de uma
        troca. Devolve (o que repintar: a tela num degrau do véu ou do piso, os vãos num quadro das gotas ou
        do clarão; o próximo prazo)."""
        c = self.clima
        fundo = santuario.montagem().fundo
        ativa = self.troca is None and (self.luz is None or not self.luz.manda)
        sujo, prazo = self.chuva.tick(c.agora() if c is not None else None, mono, ativa, quieto,
                                      fundo is None or fundo.chuva, getattr(c, "clarao", True))
        if sujo == "tudo":
            return [QRect(0, 0, size.width(), size.height())], prazo
        if sujo == "gotas":
            return self.chuva.faixas(santuario.tamanho_dispositivo(self.scale(size))), prazo
        return [], prazo

    def _nuvens_tick(self, mono: float, size: QSize, quieto: bool) -> tuple[list[QRect], float]:
        """As nuvens do céu na CPU (``santuario_nuvens``): a cobertura do clima, só sem a GPU mandando e fora
        de uma troca. Devolve (o vão a repintar num passo delas ou num degrau da cobertura; o próximo
        prazo)."""
        c = self.clima
        fundo = santuario.montagem().fundo
        alvo = santuario_nuvens.cobertura_de(c) if fundo is None or fundo.nuvens else 0.0
        ativa = self.troca is None and (self.luz is None or not self.luz.manda)
        return self.nuvens.tick(alvo, mono, ativa, quieto, santuario.tamanho_dispositivo(self.scale(size)))

    def _estados_tick(self, snap: Snapshot, mono: float, quieto: bool) -> tuple[list[QRectF], float]:
        """O estado das três unidades (D6): (as colunas a repintar, próximo prazo)."""
        sujos, nxt = [], float("inf")
        for un, le, r in zip(self.estados, self.letreiros, ESTADO_RECTS, strict=True):
            sujo, prazo = le.tick(un.tick(santuario_estado.leitura(snap, un.u), mono), mono, quieto)
            sujos += [r] if sujo else []
            nxt = min(nxt, prazo, un.prazo())
        return sujos, nxt

    # ---------------------------------------------------------------- câmera (V1)

    def _camera_tick(self, mono: float, size: QSize) -> bool:
        """Dá à câmera onde ela está e avança; True quando o deslocamento mudou."""
        cam = self.camera
        w = size.width()
        ax, ay = camera.amplitude(w, santuario.borda_ambiente(w))
        cam.ajustar(round(ax * self.camera_k), round(ay * self.camera_k), mono)
        a = self.palco.ator
        if a is not None and hasattr(a, "posicao"):
            x, piso = a.posicao
            lo, hi = a.geo.limites.get(piso, (x, x))
            ys = a.geo.pisos.values()
            y, y0, y1 = a.geo.pisos.get(piso, 0.0), min(ys), max(ys)
            u = 2 * (x - lo) / (hi - lo) - 1 if hi > lo else 0.0
            v = 2 * (y - y0) / (y1 - y0) - 1 if y1 > y0 else 0.0
            cam.condessa(u, v, mono)
        mudou = cam.tick(mono)
        if self.luz is not None and self.luz.manda:  # a câmera anda no shader; o plano dela não sai do lugar
            parado = santuario.deslocamento() == (0, 0)
            santuario.definir_deslocamento(0, 0)
            return not parado
        if cam.desl != santuario.deslocamento():
            santuario.definir_deslocamento(*cam.desl)
            return True
        return mudou

    def camera_normal(self, mono: float) -> tuple[float, float]:
        """Onde a câmera está, −1 a 1 por eixo, sem o passo inteiro (a luz na GPU usa)."""
        x, y = self.camera._real(mono)
        return x / max(1, self.camera.ax), y / max(1, self.camera.ay)

    def ponteiro(self, pos: QPoint | QPointF | None, size: QSize, mono: float) -> float:
        """O mouse sobre o HUD (px do widget; ``None`` = saiu). Devolve o prazo do próximo passo."""
        if pos is None:
            self.camera.mouse(None, None, mono)
        else:
            w, h = max(1, size.width()), max(1, size.height())
            self.camera.mouse(2 * pos.x() / w - 1, 2 * pos.y() / h - 1, mono)
        return self.camera.prazo(mono)

    def scene_rects(self) -> list[QRectF]:
        """O que é vivo, onde cai na tela (cada um no seu plano): o grupo "scene"."""
        return [r for _e, _pl, rs in self._vivos().values() for r in rs]

    def _vivos(self, s: float | None = None) -> dict[int, tuple[object, str, list[QRectF]]]:
        """Ela e os elementos: ``id`` → (quem, o plano dele, os retângulos dele na tela, base 1920)."""
        pc = self.palco
        quem = [(pc.ator, "ambiente")] if pc.ator is not None else []
        quem += [(e, plano(e)) for e in pc.elementos]
        return {id(e): (e, pl, [self.no_plano(r, pl, s) for r in e.rects()]) for e, pl in quem}

    def _marca_quadro(self, size: QSize, snap: Snapshot) -> tuple:
        return (self._passos, size.width(), size.height(), id(snap), santuario.deslocamento(),
                id(self.palco.ator), len(self.palco.elementos), id(self.troca))

    def _novo_quadro(self, p: QPainter, marca: tuple, pedido: datetime | None, now: datetime,
                     s: float) -> _Quadro:
        q = self._quadro = _Quadro(p, marca, pedido, now)
        q.vivos = self._vivos()
        q.dev = {n: [dev_rect(r, s) for r in rs] for n, rs in self.groups(q.vivos).items()}
        q.pintado = self._balao_pintado
        return q

    def _chave_no_quadro(self, q: _Quadro, nome: str, snap: Snapshot) -> tuple:
        if nome not in q.chaves:
            q.chaves[nome] = self._chave_caixa(nome, snap, self._dados_do(q, snap), q.now)
        return q.chaves[nome]

    def _dados_do(self, q: _Quadro, snap: Snapshot) -> dict:
        if q.dados is None:
            q.dados = self.dados(snap, q.now)
        return q.dados

    def paint_scene(self, p: QPainter, snap: Snapshot, mono: float, s: float) -> None:
        pc = self.palco
        a = pc.ator
        if a is not None and hasattr(a, "cobertura"):
            a.cobertura = self._clip_palco
        janela = p.clipBoundingRect()
        p.save()
        p.setClipPath(self._clip_palco, Qt.ClipOperation.IntersectClip)  # o recorte fica parado
        t0 = p.worldTransform()
        dx, dy = santuario.deslocamento()
        transf = {"ambiente": QTransform(t0.m11(), t0.m12(), t0.m21(), t0.m22(), t0.dx() + dx, t0.dy() + dy),
                  "molduras": t0}

        def no(pl: str) -> None:  # px inteiros do dispositivo: quem pinta lê a origem do painter
            p.setWorldTransform(transf.get(pl, t0))

        final = self.troca.final if self.troca is not None else None
        q = self._quadro  # de quem chama sem passar pelo ``paint`` não há quadro: mede agora
        do_quadro = q is not None and q.de(p) and q.marca[0] == self._passos
        vivos = q.vivos if do_quadro else self._vivos(s)

        def toca(e) -> bool:
            if final is not None and isinstance(e, santuario_luz.Chama) and final.dorme(e.i):
                return False
            return id(e) in vivos and any(r.intersects(janela) for r in vivos[id(e)][2])

        if santuario.montagem().luz:
            self._pintar_iluminado(p, mono, s, toca, no, t0)
            p.restore()
            return
        for camada in ("fundo", "frente"):
            for e in pc.elementos:
                if e.camada == camada and toca(e):
                    no(plano(e))
                    e.paint(p, mono, pc.sky)
        if a is not None and toca(a):
            no("ambiente")
            a.paint(p, mono)
        for e in pc.elementos:
            if e.camada == "cima" and toca(e):
                no(plano(e))
                e.paint(p, mono, pc.sky)
        p.restore()

    def ordem_do_palco(self) -> list:
        """Os elementos e ela, de trás para a frente."""
        pc, a = self.palco, self.palco.ator
        ordem = [e for c in ("fundo", "frente") for e in pc.elementos if e.camada == c]
        return ordem + ([a] if a is not None else []) + [e for e in pc.elementos if e.camada == "cima"]

    @staticmethod
    def _tem_luz_propria(e) -> bool:
        from . import condessa_pontos as cp

        return (isinstance(e, cp.Fogueira | cp.LuzNela) or getattr(e, "luz_propria", False)
                or type(e).__module__.endswith(
                    (".santuario_particulas", ".santuario_luz", ".santuario_telas")))

    def _pintar_iluminado(self, p: QPainter, mono: float, s: float, toca, no, t0: QTransform) -> None:
        """A cena num tema com luz: quem não brilha (ela, os pets, os itens) vai numa camada, que recebe o
        véu e a
        luz das lanternas só onde há alguém; o fogo, as pétalas e os vagalumes pintam direto."""
        pc, a = self.palco, self.palco.ator
        ordem = self.ordem_do_palco()
        janela = t0.mapRect(p.clipBoundingRect()).toAlignedRect()
        dx, dy = santuario.deslocamento()
        tam = santuario.tamanho_dispositivo(s)
        frente = santuario.frentes(santuario.montagem(), tam).get("frente-cima.png")
        if self.troca is not None and self.troca.frentes is not None:
            frente = self.troca.frentes.get("frente-cima.png", frente)
        grupo: list = []

        def descarregar() -> None:
            rects = [self.no_plano(r, "ambiente", s) for e in grupo for r in e.rects()]
            r = QRect()
            for q in rects:
                r = r.united(dev_rect(q, s).translated(round(t0.dx()), round(t0.dy())))
            r = r.adjusted(-2, -2, 2, 2).intersected(janela)
            if r.isEmpty():
                grupo.clear()
                return
            img = QImage(r.size(), QImage.Format.Format_ARGB32_Premultiplied)
            img.fill(Qt.GlobalColor.transparent)
            q = QPainter(img)
            q.setWorldTransform(QTransform(s, 0, 0, s, t0.dx() + dx - r.x(), t0.dy() + dy - r.y()))
            for e in grupo:
                if e is a:
                    e.paint(q, mono)
                elif hasattr(e, "paint_brilho"):  # as bandeiras: o clarão vai por cima da luz, mais abaixo
                    e.paint(q, mono, pc.sky, brilho=False)
                else:
                    e.paint(q, mono, pc.sky)
            q.end()
            o = (t0.dx() + dx - r.x(), t0.dy() + dy - r.y())
            h = santuario.hora()
            if santuario.montagem().inteiro:   # (I7) só o véu: as lanternas do quarto não existem ali
                h = replace(h, lampadas=(0,) * len(h.lampadas))
            santuario_luz.iluminar(img, h, santuario.montagem().luz, s * SP.BASE_K, o)
            p.save()
            p.resetTransform()
            p.drawImage(r.topLeft(), img)
            if frente is not None:  # a frente de cima já vem com a luz da hora: repõe por cima da camada
                fi, fr = frente
                alvo = fr.translated(round(t0.dx()) + dx, round(t0.dy()) + dy)
                area = alvo.intersected(r)
                if not area.isEmpty():
                    p.drawImage(area.topLeft(), fi, area.translated(-alvo.topLeft()))
            p.restore()
            brilhos = [e for e in grupo if e is not a and hasattr(e, "paint_brilho")]
            if brilhos:
                no("ambiente")
                for e in brilhos:
                    e.paint_brilho(p, mono)
                no("molduras")
            grupo.clear()

        for e in ordem:
            if e is a:
                if toca(e):
                    grupo.append(e)
            elif toca(e):
                if plano(e) == "ambiente" and not self._tem_luz_propria(e):
                    grupo.append(e)
                    continue
                descarregar()
                no(plano(e))
                e.paint(p, mono, pc.sky)
                no("molduras")
        descarregar()

    # ---------------------------------------------------------------- estático e grupos

    def static_hora(self) -> tuple:
        return ()  # quem manda na luz do fundo é a troca (``_hora_tick``); no padrão, a hora não muda nada

    def set_time(self, now: datetime) -> None:
        super().set_time(now)
        minuto = (now.hour, now.minute)
        if minuto != self._minuto:  # chamado a cada pintura
            self._minuto, self._agora_luz = minuto, santuario_luz.hora_em(now)
        if self._static is None and santuario.montagem().usa_hora:  # a primeira pintura: já na hora certa
            santuario.definir_hora(self._agora_luz)

    def draw_static(self, p: QPainter, s: float) -> None:
        santuario.paint_fundo(p, s)

    def static_pixmap(self, size: QSize) -> QPixmap:
        """O fundo em cache (céu + ambiente), refeito quando o deslocamento muda (só o atual fica)."""
        d = santuario.deslocamento()
        if self._static_desl != d:
            self._static = None
            self._static_desl = d
        return super().static_pixmap(size)

    def dirty_regions(self, snap: Snapshot, now: datetime | None = None,
                      size: QSize | None = None) -> list[QRect]:
        if self._static_desl is not None and self._static_desl != santuario.deslocamento():
            size = size or QSize(round(W), round(H))
            return [QRect(0, 0, size.width(), size.height())]  # mudou o deslocamento: a tela inteira
        return super().dirty_regions(snap, now, size)

    def groups(self, vivos: dict | None = None) -> dict[str, list[QRectF]]:
        """``vivos``: os de ``_vivos`` já medidos (o quadro); sem eles, mede agora."""
        vivos = self._vivos() if vivos is None else vivos
        g: dict[str, list[QRectF]] = {"scene": [r for _e, _pl, rs in vivos.values() for r in rs]}
        for nome, r in CAIXAS_RECT.items():
            g[f"cx:{nome}"] = [r]
        g["talk"] = self._area_da_fala()
        g["pairing"] = [ms.CARTAO_RECT]
        return g

    def _area_da_fala(self) -> list[QRectF]:
        """O grupo "talk": onde o balão está e onde ele ainda está pintado."""
        talk = [self.balao_area()]
        if self._balao_pintado is not None and self._balao_pintado != talk[0]:
            velho = self._balao_pintado
            talk = [talk[0].united(velho)] if talk[0].intersects(velho) else [talk[0], velho]
        return talk

    def group_key(self, name: str, snap: Snapshot, now: datetime) -> tuple:
        if name.startswith("cx:"):
            return self._chave_caixa(name[3:], snap, self.dados(snap, now), now)
        if name == "talk":
            self._balao_na_pintura(snap)
            return (*self.balao.chave(), not self.balao.vivo and self._balao_pintado is not None)
        if name == "scene":
            return self.sky.key  # os vivos têm o tom da hora: só eles repintam
        return super().group_key(name, snap, now)

    # ---------------------------------------------------------------- pintura

    def paint(self, p: QPainter, size: QSize, snap: Snapshot, now: datetime | None = None,
              mono: float | None = None, region: QRect | None = None) -> None:
        pedido, marca, q = now, self._marca_quadro(size, snap), self._quadro
        if q is not None and not (q.de(p) and q.marca == marca and q.pedido == pedido):
            q = None
        now = q.now if q is not None else now or datetime.now()  # um quadro, uma hora só
        mono = time.monotonic() if mono is None else mono
        self.set_time(now)
        s = self.scale(size)
        self._larg = size.width()
        full = QRect(0, 0, size.width(), size.height())
        dev = full if region is None else region.intersected(full)
        if not self.player.visto:  # a primeira pintura: já com a faixa que está tocando
            self.player.atualizar(snap, mono, self._larg)
            self.steam.tick(snap.steam, mono, True)
            self._estados_tick(snap, mono, True)
            self._energia_tick(snap, mono, True)
        elif self.troca is None and self.player.so_arte(dev, self._larg):  # um quadro da capa: só ela
            p.save()
            p.setClipRect(dev)
            self.player.pintar(p, self._larg)
            p.restore()
            return
        elif region is not None and self._so_canal(dev, s):  # um degrau do pulso da fita: só moldura e fita
            mold = santuario.no_dispositivo("molduras", santuario.tamanho_dispositivo(s))
            if mold is not None:
                p.save()
                p.setClipRect(dev)
                p.drawPixmap(dev, mold, dev)
                if self.troca is None:
                    self.vento_musgo.pintar(p, size.width() / santuario.REF[0])
                self._sobre_molduras(p, dev, s, mono)
                p.restore()
                return
        fundo = self.static_pixmap(size)
        self.sync(snap)
        self._snap = snap
        if q is None:
            self._balao_na_pintura(snap)
            q = self._novo_quadro(p, marca, pedido, now, s)
        elif q.pintado is not self._balao_pintado:  # um pedaço de antes pintou (ou apagou) o balão
            q.dev["talk"], q.pintado = [dev_rect(r, s) for r in self._area_da_fala()], self._balao_pintado
        grupos = q.dev
        toca = {n: any(dev.intersects(r) for r in rs) for n, rs in grupos.items()}
        p.save()
        p.setClipRect(dev)
        so_gpu = self.luz is not None and self.luz.cobre(dev)
        chove = not so_gpu and self.troca is None and self.chuva.molhando
        com_hora = chove and self._agora_luz is not None
        pesos = horas.alvo(self._agora_luz).pesos if com_hora else (0.0, 0.0, 1.0)
        if not so_gpu:
            p.drawPixmap(dev, fundo, dev)
            if self.troca is None:  # as flores do canto balançando (fora do palco e da GPU)
                self.vento_canto.pintar(p, size.width() / santuario.REF[0], santuario.deslocamento())
            if self.troca is None and self.nuvens.visiveis:  # no céu: atrás dos animados, dela e da chuva
                hora_n = horas.alvo(self._agora_luz).pesos if self._agora_luz is not None else (0.0, 0.0, 1.0)
                self.nuvens.pintar(p, dev, santuario.tamanho_dispositivo(s), hora_n)
            if self.troca is None and self.animados:
                self.animados.pintar(p, dev, santuario.tamanho_dispositivo(s))
            if chove:  # o piso molhado, as nuvens, as gotas e o clarão: atrás dela
                self.chuva.pintar_atras(p, dev, santuario.tamanho_dispositivo(s), pesos)
        if self.troca is not None:
            self.troca.brilho(p, ("fundo", "cenario"), dev)
            if self.troca.final is not None and self.troca.passo >= 0:
                self.troca.final.fundo(p, dev)
        self._por_frentes(size)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.scale(s, s)
        if toca["scene"] and not so_gpu:
            self.paint_scene(p, snap, mono, s)
        if chove:  # o véu: na frente dela
            p.save()
            p.resetTransform()
            self.chuva.pintar_frente(p, dev, santuario.tamanho_dispositivo(s), pesos)
            p.restore()
        if self.luz is not None:
            p.save()
            p.resetTransform()
            self.luz.colar(p, dev)
            p.restore()
        mold = santuario.no_dispositivo("molduras", santuario.tamanho_dispositivo(s))
        if mold is not None:
            p.save()
            p.resetTransform()
            p.drawPixmap(dev, mold, dev)
            if self.troca is None:  # o musgo das molduras balançando (W2)
                self.vento_musgo.pintar(p, size.width() / santuario.REF[0])
            self._sobre_molduras(p, dev, s, mono)
            if self.troca is not None:
                self.troca.brilho(p, ("graficos",), dev)
                self.troca.estrelas(p, dev)
            p.restore()
        caixas = [n[3:] for n in grupos if n.startswith("cx:") and toca[n]]
        if caixas:
            dados = self._dados_do(q, snap)
            if "player" in caixas:
                self._texto_player(p, s, dados, dev)
                caixas.remove("player")
            if caixas:
                self._desenhar_caixas(p, s, dados, caixas, snap, now)
            if "clima" in caixas:
                t = p.worldTransform()
                p.save()
                p.resetTransform()
                p.translate(round(t.dx()), round(t.dy()))
                santuario_clima_topo.pintar(p, round(W * s), round(H * s), dados["clima"])
                p.restore()
        self._player(p, dev, toca["cx:player"])
        self._pintar_brilho(p, s, dev, mono)
        bp = self._balao_pintado
        if bp is not None and not self.balao.vivo and dev.contains(
                dev_rect(bp, s).intersected(full)):
            self._balao_pintado = None  # o balão sumiu e o lugar dele já foi repintado
        if toca["talk"] and self.balao.vivo:
            self._balao_pintado = self.balao_area()
            p.save()
            p.resetTransform()
            self.balao.pintar(p)
            p.restore()
        if self.caixa.viva and dev.intersects(self.caixa.toda()):
            p.save()
            p.resetTransform()
            self.caixa.pintar(p)
            p.restore()
        if toca["pairing"]:
            p.save()
            p.scale(F, F)
            self._g_pairing(p, snap, now, s)
            p.restore()
        for nome, rs in grupos.items():
            if toca[nome] and all(dev.contains(r.intersected(full)) for r in rs):
                self._keys[nome] = (self._chave_no_quadro(q, nome[3:], snap) if nome.startswith("cx:")
                                    else self.group_key(nome, snap, now))
        p.restore()

    # caixas que não vão para a camada: a do clima não tem texto (o ícone é pintado à parte)
    SEM_CAMADA = frozenset({"clima"})

    def _chave_camada(self, nome: str, s: float, dados: dict, snap: Snapshot, now: datetime) -> tuple:
        """Tudo o que muda a tinta da caixa: os valores (os do ``group_key``), as cores das barras, as cores do
        tema e a escala."""
        q = self._quadro
        valores = (self._chave_no_quadro(q, nome, snap) if q is not None and q.dados is dados
                   else self._chave_caixa(nome, snap, dados, now))
        barras = tuple((ST.cor_barra(b.chave, snap), ST.quente_barra(b.chave, snap, dados))
                       for b in L.BARRAS if b.caixa == nome)
        return (valores, barras, L.cores_agora(), s)

    def _desenhar_caixas(self, p: QPainter, s: float, dados: dict, caixas: list[str], snap: Snapshot,
                         now: datetime) -> None:
        """(F0) Os textos, barras e gráficos das ``caixas``: cada uma vem de uma camada transparente
        refeita só quando a chave dela muda (``_chave_camada``). O que passa por cima (pétalas, chuva, a
        luz da GPU) repinta o fundo e cola a camada, sem desenhar o texto de novo. Na troca de tema,
        direto."""
        if self.troca is not None:
            ST.desenhar(p, s, dados, caixas)
            return
        t = p.worldTransform()
        ox, oy = round(t.dx()), round(t.dy())
        direto = [n for n in caixas if n in self.SEM_CAMADA]
        if direto:
            ST.desenhar(p, s, dados, direto)
        for nome in caixas:
            if nome in self.SEM_CAMADA:
                continue
            chave = self._chave_camada(nome, s, dados, snap, now)
            d = dev_rect(CAIXAS_RECT[nome], s)
            velho = self._camada_caixa.get(nome)
            if velho is not None and velho[0] == chave:
                img = velho[1]
            else:
                img = QImage(d.size(), QImage.Format.Format_ARGB32_Premultiplied)
                img.fill(Qt.GlobalColor.transparent)
                q = QPainter(img)
                q.setRenderHints(p.renderHints())
                q.translate(-d.x(), -d.y())
                q.scale(s, s)
                ST.desenhar(q, s, dados, [nome])
                q.end()
                self._camada_caixa[nome] = (chave, img)
            p.save()
            p.resetTransform()
            p.drawImage(d.x() + ox, d.y() + oy, img)
            p.restore()

    def _player(self, p: QPainter, dev: QRect, caixa: bool) -> None:
        """A capa viva e o chanfro dela por cima das molduras e, no tubo, o visor do aparelho."""
        pl, w = self.player, self._larg
        p.save()
        p.resetTransform()
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        if caixa:
            pl.pintar_moldura(p, w)
            pl.pintar(p, w)
        if dev.intersects(pl.rect_visor(w)):
            pl.pintar_visor(p, w)
        p.restore()

    def _texto_player(self, p: QPainter, s: float, dados: dict, dev: QRect) -> None:
        """Os textos do player, sem o pedaço que a troca de faixa esconde agora."""
        corte = self.player.corte_texto(self._larg)
        if corte is None:
            ST.desenhar(p, s, dados, ["player"])
            return
        p.save()
        p.resetTransform()
        p.setClipRegion(QRegion(dev) - QRegion(corte), Qt.ClipOperation.IntersectClip)
        p.scale(s, s)
        ST.desenhar(p, s, dados, ["player"])
        p.restore()

    # ---------------------------------------------------------------- cliques

    def hit_rects(self, snap: Snapshot | None = None) -> dict[str, QRectF]:
        out = {"led": LED_BTN, **BTNS}
        if self.radio_clicavel():  # a rádio só é botão nas estações com o que abrir
            out["radio"] = CAIXAS_RECT["radio"]
        for alvo, (nome, valor) in UNIDADES.items():
            out[alvo] = _uniao(CAIXAS_RECT[nome], CAIXAS_RECT[valor])
        return out


def cel_base() -> float:
    """A célula da arte na base 1920 (4 px)."""
    return W / L.GRADE_W


__all__ = ["BTNS", "CLIMA_ICONE", "ENV_TELA", "LED_BTN", "PADRAO", "PLANOS", "QUARTO", "TELAS",
           "TelaSantuario", "config_path", "escolher_tela", "plano", "tela_config"]
