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
3. as molduras (``santuario.paint_molduras``), recortadas à região (escondem quem passa atrás delas);
4. os textos, barras e gráficos das caixas que tocam a região (``santuario_textos.desenhar``);
5. o balão de fala (acompanha a cabeça dela: ``ator.balao_rect``, I5), em MAGI Pixel e px de tela;
6. os cartões LAST SESSION / pareamento (os do ``MainScreen``, por cima do UNIT SPEC).

Parallax (SDD ``santuario-vivo``, V0): ``santuario.deslocamento()`` = ``(dx, dy)`` do plano do ambiente
em px do dispositivo. Cada elemento do palco declara o plano (``plano``: ``"ambiente"``, o padrão, ou
``"molduras"``); a Condessa é do ambiente. A cena do ambiente é pintada com o painter transladado por
``(dx, dy)``; os ``rects()`` ficam no plano deles e a tela os translada (repintura, ``scene_rects``,
``scene_tick``). O clique na silhueta (``MASCOT_RECT``) e o balão somam o deslocamento; molduras, textos e
caixas não. Quando o deslocamento muda, o fundo em cache é refeito e a tela repinta inteira uma vez.

Grupos de repintura: ``scene`` (o ator e os elementos), um por caixa do ``santuario_layout``
(``cx:<nome>``, chave = os valores pintados nela), ``talk`` (o balão, no lugar de agora e no anterior),
``lm_summary`` e ``pairing``. Parada, só o relógio (1/s) e o quadro da Condessa repintam.

Temas (SDD ``santuario-pecas``): ``ligar_temas()`` (o HUD chama ao abrir) põe os temas escolhidos e passa a
vigiar a
escolha gravada (``santuario_pecas.gravar_escolha``: o menu da bandeja, o pedido à Condessa);
``trocar_tema(cfg)``
troca com a tela aberta, como magia dela (``santuario_troca``).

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

A escolha da tela (``escolher_tela``) vem de ``[hud] tela`` no ``config.toml`` (``"santuario"`` |
``"pixel"``, padrão ``"santuario"``) ou de ``MAGI_HUD_TELA``; sem as camadas cai na ``"pixel"``.
"""

from __future__ import annotations

import logging
import os
import time
import tomllib
from dataclasses import fields
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QImage, QPainter, QPainterPath, QPixmap, QRegion, QTransform

from . import (
    fonts,
    palco,
    santuario,
    santuario_clima,
    santuario_estado,
    santuario_gpu_luz,
    santuario_letreiro,
    santuario_luz,
    santuario_particulas,
    santuario_player,
    santuario_troca,
    vivo_tecnica,
)
from . import main_screen as ms
from . import santuario_camera as camera
from . import santuario_layout as L
from . import santuario_pecas as PC
from . import santuario_pontos as SP
from . import santuario_textos as ST
from .main_screen import F, H, MainScreen, Snapshot, W, dev_rect, mq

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
LEARN_BTN = mq(1090, 14, 226, 76)  # o livro pintado + a caixa do LEARNING
UNIDADES = {"card:cpu": ("melchior-nome", "melchior"), "card:gpu": ("balthasar-nome", "balthasar"),
            "card:ram": ("casper-nome", "casper")}
#: tamanho do balão (base 1920): 480 px de largura em QHD; a altura sai das fontes (``balao_tam``)
BALAO_TAM = (360.0, 90.0)
BALAO_HISTERESE = 12.0  # base: a cabeça mexe 1–2 px no idle; o balão só segue mudança maior
#: cores do balão (paleta da arte, ``santuario_layout.PALETA``)
BALAO_FUNDO = "#1c1038"
BALAO_BORDA = L.PALETA["mu"]
BALAO_FALA = L.PALETA["tx"]


def _caixa_mq(nome: str) -> QRectF:
    c = L.CAIXAS[nome]
    return mq(c.x0 - 1, c.y0 - 1, c.x1 - c.x0 + 2, c.y1 - c.y0 + 2)


def _uniao(*rs: QRectF) -> QRectF:
    out = QRectF(rs[0])
    for r in rs[1:]:
        out = out.united(r)
    return out


CAIXAS_RECT = {nome: _caixa_mq(nome) for nome in L.CAIXAS}


#: o valor do STEAM no NETWORK: o que a troca de estado dele repinta
STEAM_RECT = _caixa_mq("rede")
for _it in L.TEXTOS:
    if _it.chave == "steam":
        STEAM_RECT = mq(_it.x - 1, _it.y - 12, _it.ate - _it.x + 2, 24)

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


def plano(e) -> str:
    """O plano de um elemento do palco (``e.plano``): ``"ambiente"`` (padrão: anda com o chão) ou
    ``"molduras"`` (parado)."""
    return getattr(e, "plano", "ambiente")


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
        clip = QPainterPath()
        clip.addRect(QUARTO)
        self._clip_palco = clip
        self._larg = 2560  # largura da tela na última pintura (a quebra da fala usa)
        self._balao: tuple[float, float, float, float] | None = None  # lugar atual (com histerese)
        self._balao_pintado: QRectF | None = None
        self._condessa_estado = lambda: None  # () -> "acordada" | "cochilando" | "dormindo" | None
        self._static_desl: tuple[int, int] | None = None  # deslocamento com que o fundo em cache foi feito
        self.player = santuario_player.Player()  # a capa viva do NOW PLAYING (hud-graficos, D7)
        self.steam = santuario_letreiro.Letreiro()  # o estado da Steam no NETWORK
        self.estados = [santuario_estado.Unidade(u) for u in range(3)]  # (D6) o nível e a troca na tela
        self.letreiros = [santuario_letreiro.Letreiro(troca_s=1.0) for _ in range(3)]
        self.camera = camera.Camera()  # V1: segue ela de leve; o mouse sobre o HUD assume (D2, D3)

        self.luz: santuario_gpu_luz.LuzGpu | None = None  # só com ``[hud] luz = "gpu"``
        self.troca: santuario_troca.Troca | None = None  # a troca de tema em andamento
        self.final_magia: str | None = "ab"  # ``santuario_finais``; None = o clarão com estrelas
        self._hora_falha: tuple[PC.Montagem, int, float] | None = None  # (montagem, falhas, até quando)
        self._proxima: PC.ConfigPecas | None = None  # pedida com outra em andamento
        self._cfg_temas = PC.ConfigPecas()
        self._vigia: tuple[Path, int | None] | None = None  # (a escolha gravada, mtime); None = não vigia
        self._agora_luz: santuario_luz.Hora | None = None  # a luz da hora, pela última ``set_time``
        self._minuto: tuple[int, int] | None = None
        self._chamas_de = ""  # a cor das lâmpadas com que as chamas foram criadas
        self._vigia_em = 0.0
        self._caminho_cfg: Path | None = None
        self._postas: set[str] = set()  # os recortes do tema que estão no cache do ``condessa_pontos``

    # ---------------------------------------------------------------- luz na GPU (santuario-luz)

    def ligar_luz(self, caminho: Path | None = None, jogo_aberto=None) -> None:
        """Lê ``[hud] luz``; com ``"gpu"``, a placa é ligada no primeiro ``scene_tick``. ``jogo_aberto``:
        () -> bool."""
        caminho = caminho or config_path()
        cfg = santuario_gpu_luz.ler_config(caminho)
        if cfg.luz == "gpu" and self.luz is None:
            self.luz = santuario_gpu_luz.LuzGpu(self, cfg)
            self.luz.clima = santuario_clima.criar(caminho)  # S5: quando chove
            if jogo_aberto is not None:
                self.luz.jogo_aberto = jogo_aberto

    def caixas_texto(self) -> list[QRect]:
        """As caixas de texto, em px desta tela."""
        return [dev_rect(r, self._larg / W) for r in CAIXAS_RECT.values()]

    def fechar_luz(self) -> None:
        if self.luz is not None:
            self.luz.fechar()

    # ---------------------------------------------------------------- temas (santuario-pecas)

    def ligar_temas(self, caminho: Path | None = None) -> None:
        """Põe os temas escolhidos (sem animação: a tela ainda não apareceu) e passa a vigiar a escolha."""
        escolha = PC.escolha_path()
        self._caminho_cfg = caminho or config_path()
        self._vigia = (escolha, self._mtime(escolha))
        self._cfg_temas = PC.ler_config(self._caminho_cfg)
        self.definir_montagem(PC.resolver(self._cfg_temas))
        self.player.animado = graficos_animados(self._caminho_cfg)

    def definir_montagem(self, m: PC.Montagem) -> None:
        """Passa a pintar ``m`` já, sem animação (abrir o HUD, prévias)."""
        santuario.definir_montagem(m)
        self._static = None
        self._por_chamas()

    def _por_chamas(self) -> None:
        cor = santuario.montagem().luz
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
        if self.troca is not None:
            self._proxima = cfg
            return
        self._cfg_temas = cfg
        size = size or QSize(self._larg, round(self._larg * H / W))
        self.troca = santuario_troca.Troca(cfg, size, self._frentes_de, pastas, sincrona, self._origem(size),
                                           self._agora_luz, final=self.final_magia, ator=self.palco.ator,
                                           escala=lambda: self._escala_ator(size))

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
        self.troca = santuario_troca.Troca(None, size, self._frentes_de, origem=self._origem(size), hora=h,
                                           suave=not santuario_luz.salto(santuario.hora(), h))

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
        if agora == visto or agora is None:
            return
        self._vigia = (caminho, agora)
        cfg = PC.ler_config(self._caminho_cfg)
        if cfg != (self._proxima or self._cfg_temas):
            self.trocar_tema(cfg)

    def _troca_tick(self, mono: float, size: QSize) -> tuple[list[QRect], float]:
        self._vigiar(mono)
        if self.troca is None:
            self._hora_tick(size, mono)
        t = self.troca
        if t is None:
            return [], float("inf")
        rects = t.avancar(mono)
        if t.passo >= 0 and size != t.tam and not t.fim and t.para is not None:
            # a tela mudou de tamanho no meio: vai para o fim
            t._terminar()
            rects = [QRect(0, 0, size.width(), size.height())]
        if rects:
            self._refazer_static(rects if t.refazer is None or t.fim else t.refazer, size)
        if t.fim:
            self.troca = None
            if t.cfg is None:
                self._anotar_hora(t, mono)
            self._por_chamas()
            if self._proxima is not None:
                cfg, self._proxima = self._proxima, None
                self.trocar_tema(cfg, size)
        return rects, t.prazo(mono)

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
        if self.letreiros[0].visto:
            d["estados"] = [(x.antes, x.atual, x.andamento(), x.mostra()[2]) for x in self.letreiros]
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
            out.append(tuple(snap.news[:2]))
        if nome == "historico":
            out.append(tuple(snap.history_axis))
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

    def balao_visivel(self, snap: Snapshot | None) -> bool:
        """Só com fala (ou ouvindo/pensando)."""
        if snap is None:
            return False
        return snap.caption is not None or ms.main_chip(snap)[3]

    def balao_rect(self) -> QRectF:
        """O balão (base 1920): acima da cabeça dela (``ator.balao_rect``) ou, sem ator, acima da casa.
        Anda com o plano do ambiente, mas fica dentro da área livre (``SP.BALAO_AREA``, parada)."""
        a = self.palco.ator
        novo = None
        tam = self.balao_tam()
        if a is not None and hasattr(a, "balao_rect"):
            if getattr(a, "balao_tam", None) != tam:
                a.balao_tam = tam
                a._balao_fixo = None
            try:
                novo = tuple(a.balao_rect)
            except Exception:  # noqa: BLE001
                log.exception("santuário: balao_rect do ator falhou")
        if novo is None:
            x, piso = SP.PONTOS["casa"]
            ax, ay, aw, _ = SP.BALAO_AREA
            cx = SP.base(x) - tam[0] / 2
            topo = SP.base(SP.PISOS[piso] - 229 - SP.BALAO_FOLGA) - tam[1]
            novo = (max(SP.base(ax), min(cx, SP.base(ax + aw) - tam[0])), max(SP.base(ay), topo), *tam)
        b = self._balao
        if b is None or abs(novo[0] - b[0]) > BALAO_HISTERESE or abs(novo[1] - b[1]) > BALAO_HISTERESE:
            self._balao = novo
        bx, by, bw, bh = self._balao
        ox, oy = self.desl_base()
        ax, ay, aw, ah = (SP.base(v) for v in SP.BALAO_AREA)
        bx = max(ax, min(bx + ox, ax + aw - bw)) if ox else bx
        by = max(ay, min(by + oy, ay + ah - bh)) if oy else by
        return QRectF(bx, by, bw, bh)

    def _balao_particulas(self) -> QRectF | None:
        """O balão visível (com a pontinha, base 1920) para as pétalas sumirem atrás dele; senão ``None``."""
        return self.balao_area() if self.balao_visivel(self._snap) else None

    def balao_tam(self) -> tuple[float, float]:
        """(w, h) do balão na base 1920: a largura fixa e a altura do que cabe nele (cabeçalho + 2 linhas)
        nas fontes desta tela (26 px em QHD, 13 px em 1080p)."""
        w = self._larg
        cel = max(2, round(w / L.GRADE_W))
        ph = pf = L.px_fonte(2, w)
        alto = 4 * cel + ph + cel + ms.CAPTION_VISIBLE * round(pf * 1.25)
        return BALAO_TAM[0], alto * W / w

    def balao_area(self) -> QRectF:
        """O balão com a pontinha (base 1920): o que o grupo "talk" repinta."""
        m = 4 * cel_base()
        return self.balao_rect().adjusted(-m, -m, m, m)

    def caption_lines(self, txt: str | None) -> list[str]:
        """Linhas do balão (MAGI Pixel, na largura do balão em px de tela)."""
        txt = txt or ""
        chave = (txt, self._larg)
        if self._cap_lines[0] != chave:
            fm = QFontMetrics(fonts.font("pixel", L.px_fonte(2, self._larg)))
            larg = round(BALAO_TAM[0] * self._larg / W) - 4 * max(2, round(self._larg / L.GRADE_W))
            self._cap_lines = (chave, quebrar(ST.limpar(txt), fm, larg) if txt else [])
        return self._cap_lines[1]

    def caption_hit(self, pos: QPoint | QPointF, size: QSize) -> bool:
        s = self.scale(size)
        pt = QPointF(pos.x() / s, pos.y() / s)
        return self.balao_visivel(self._snap) and self.balao_rect().contains(pt)

    def tip_anchor(self) -> QRectF | None:
        return None  # sem o medidor de humor no santuário (por enquanto)

    def hover_rects(self) -> dict[str, QRectF]:
        return {}

    # ---------------------------------------------------------------- palco

    def scene_tick(self, mono: float | None = None, size: QSize | None = None) -> tuple[list[QRect], float]:
        mono = time.monotonic() if mono is None else mono
        rects, nxt = super().scene_tick(mono, size)
        size = size or QSize(round(W), round(H))
        s = self.scale(size)
        tema, prazo = self._troca_tick(mono, size)
        nxt = min(nxt, prazo)
        capa, prazo = self.player.tick(self._snap, mono, size.width())
        tema, nxt = tema + capa, min(nxt, prazo)
        if self._snap is not None:
            quieto = not self.player.animado or self._snap.gaming
            sujo, prazo = self.steam.tick(self._snap.steam, mono, quieto)
            tema, nxt = tema + ([dev_rect(STEAM_RECT, s)] if sujo else []), min(nxt, prazo)
            sujos, prazo = self._estados_tick(self._snap, mono, quieto)
            tema, nxt = tema + [dev_rect(r, s) for r in sujos], min(nxt, prazo)
        so_gpu = False
        if self.luz is not None:
            da_luz, prazo, por_baixo = self.luz.tick(mono, size, self.palco.sujos())
            nxt, so_gpu = min(nxt, prazo), not por_baixo
            tema = tema + da_luz
        if self._camera_tick(mono, size):  # um passo da câmera: a tela inteira, uma vez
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
        balao = bool(rects)
        if so_gpu:  # o que se mexeu no quarto chega no quadro da luz
            rects = []
        if balao and self.balao_visivel(self._snap):
            b = self.balao_area()
            if self._balao_pintado is not None and b != self._balao_pintado:
                rects += [dev_rect(self._balao_pintado, s), dev_rect(b, s)]
        return rects + tema, nxt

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
        cam.ajustar(*camera.amplitude(w, santuario.borda_ambiente(w)), mono)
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
        pc = self.palco
        out = [self.no_plano(r) for r in pc.ator.rects()] if pc.ator is not None else []
        for e in pc.elementos:
            pl = plano(e)
            out += [self.no_plano(r, pl) for r in e.rects()]
        return out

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

        def toca(e) -> bool:
            if final is not None and isinstance(e, santuario_luz.Chama) and final.dorme(e.i):
                return False
            pl = plano(e)
            return any(self.no_plano(r, pl, s).intersects(janela) for r in e.rects())

        if santuario.montagem().luz:
            self._pintar_iluminado(p, mono, s, toca, no, t0)
            p.restore()
            return
        for camada in ("fundo", "frente"):
            for e in pc.elementos:
                if e.camada == camada and toca(e):
                    no(plano(e))
                    e.paint(p, mono, pc.sky)
        if a is not None and any(self.no_plano(r, "ambiente", s).intersects(janela) for r in a.rects()):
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

        return (isinstance(e, cp.Fogueira | cp.LuzNela)
                or type(e).__module__.endswith((".santuario_particulas", ".santuario_luz")))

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
                else:
                    e.paint(q, mono, pc.sky)
            q.end()
            o = (t0.dx() + dx - r.x(), t0.dy() + dy - r.y())
            santuario_luz.iluminar(img, santuario.hora(), santuario.montagem().luz, s * SP.BASE_K, o)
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
            grupo.clear()

        for e in ordem:
            if e is a:
                if any(self.no_plano(r, "ambiente", s).intersects(p.clipBoundingRect()) for r in a.rects()):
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

    def groups(self) -> dict[str, list[QRectF]]:
        g: dict[str, list[QRectF]] = {"scene": self.scene_rects()}
        for nome, r in CAIXAS_RECT.items():
            g[f"cx:{nome}"] = [r]
        talk = [self.balao_area()]
        if self._balao_pintado is not None and self._balao_pintado != talk[0]:
            talk.append(self._balao_pintado)
        g["talk"] = talk
        g["lm_summary"] = [ms.SUMMARY_RECT]
        g["pairing"] = [ms.SUMMARY_RECT]
        return g

    def group_key(self, name: str, snap: Snapshot, now: datetime) -> tuple:
        if name.startswith("cx:"):
            return self._chave_caixa(name[3:], snap, self.dados(snap, now), now)
        if name == "talk":
            if not self.balao_visivel(snap):
                return (False, self._balao_pintado is not None)
            r = self.balao_rect()
            return (r.x(), r.y(), *super().group_key("talk", snap, now))
        if name == "scene":
            return self.sky.key  # os vivos têm o tom da hora: só eles repintam
        return super().group_key(name, snap, now)

    # ---------------------------------------------------------------- pintura

    def paint(self, p: QPainter, size: QSize, snap: Snapshot, now: datetime | None = None,
              mono: float | None = None, region: QRect | None = None) -> None:
        now = now or datetime.now()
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
        elif self.troca is None and self.player.so_arte(dev, self._larg):  # um quadro da capa: só ela
            p.save()
            p.setClipRect(dev)
            self.player.pintar(p, self._larg)
            p.restore()
            return
        fundo = self.static_pixmap(size)
        self.sync(snap)
        self._snap = snap
        grupos = self.groups()
        toca = {n: any(dev.intersects(dev_rect(r, s)) for r in rs) for n, rs in grupos.items()}
        p.save()
        p.setClipRect(dev)
        so_gpu = self.luz is not None and self.luz.cobre(dev)
        if not so_gpu:
            p.drawPixmap(dev, fundo, dev)
        if self.troca is not None:
            self.troca.brilho(p, ("fundo", "cenario"), dev)
            if self.troca.final is not None and self.troca.passo >= 0:
                self.troca.final.fundo(p, dev)
        self._por_frentes(size)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.scale(s, s)
        if toca["scene"] and not so_gpu:
            self.paint_scene(p, snap, mono, s)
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
            if self.troca is not None:
                self.troca.brilho(p, ("graficos",), dev)
                self.troca.estrelas(p, dev)
            p.restore()
        caixas = [n[3:] for n in grupos if n.startswith("cx:") and toca[n]]
        if caixas:
            dados = self.dados(snap, now)
            if "player" in caixas:
                self._texto_player(p, s, dados, dev)
                caixas.remove("player")
            if caixas:
                ST.desenhar(p, s, dados, caixas)
        self._player(p, dev, toca["cx:player"])
        bp = self._balao_pintado
        if bp is not None and not self.balao_visivel(snap) and dev.contains(
                dev_rect(bp, s).intersected(full)):
            self._balao_pintado = None  # o balão sumiu e o lugar dele já foi repintado
        if toca["talk"] and self.balao_visivel(snap):
            self._g_balao(p, snap, mono, s)
        for nome in ("lm_summary", "pairing"):
            if toca[nome]:
                p.save()
                p.scale(F, F)
                getattr(self, f"_g_{nome}")(p, snap, now, s)
                p.restore()
        for nome, rs in grupos.items():
            if toca[nome] and all(dev.contains(dev_rect(r, s).intersected(full)) for r in rs):
                self._keys[nome] = self.group_key(nome, snap, now)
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

    def _g_balao(self, p: QPainter, snap: Snapshot, mono: float, s: float) -> None:
        """O balão em px de tela: moldura de 1 célula, "◆ CONDESSA" + chip, 2 linhas de fala."""
        b = self.balao_rect()
        self._balao_pintado = self.balao_area()
        w = self._larg
        cel = max(2, round(w / L.GRADE_W))  # a célula da arte (5 px em QHD)
        r = dev_rect(b, s)
        en, _jp, fg, lit = ms.main_chip(snap)
        borda = QColor(L.PALETA["pk"] if lit else BALAO_BORDA)
        ph = pf = L.px_fonte(2, w)
        f1, f2 = fonts.font("pixel", ph), fonts.font("pixel", pf)
        p.save()
        p.resetTransform()
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        p.fillRect(r, QColor(BALAO_FUNDO))
        e = cel // 2  # a borda: meia célula
        for rr in (QRect(r.x(), r.y(), r.width(), e), QRect(r.x(), r.bottom() - e + 1, r.width(), e),
                   QRect(r.x(), r.y(), e, r.height()), QRect(r.right() - e + 1, r.y(), e, r.height())):
            p.fillRect(rr, borda)
        self._rabo(p, r, cel, borda)
        pad = 2 * cel
        x0, x1 = r.x() + pad, r.right() - pad
        # cabeçalho: ◆ CONDESSA à esquerda, o chip à direita
        cy = r.y() + pad + ph // 2
        base = round(cy + 9 * ph / L.PX_PONTO / 2)
        p.setFont(f1)
        p.setPen(QColor(L.PALETA["pk"]))
        p.drawText(QPoint(x0, base), "◆ CONDESSA")
        chip = ST.limpar(en.partition(" ·")[0].upper())
        p.setPen(QColor(L.PALETA["pk"] if lit else L.PALETA["mu"]))
        p.drawText(QPoint(x1 - QFontMetrics(f1).horizontalAdvance(chip), base), chip)
        # a fala: digitada, com rolagem; sem fala (ouvindo/pensando), a linha parada
        topo = r.y() + pad + ph + cel
        lh = round(pf * 1.25)
        area = QRect(x0, topo, x1 - x0, ms.CAPTION_VISIBLE * lh)
        p.setFont(f2)
        p.setClipRect(area, Qt.ClipOperation.IntersectClip)
        if snap.caption is None:
            parada = ST.limpar(ms.talk_lines(snap)[1])
            lines, off, anim = quebrar(parada, QFontMetrics(f2), area.width()), 0.0, None
        else:
            self.caption_feed(snap.caption, self.clock())
            lines, off, anim = self.caption_lines(self.tw.shown), self.cap.offset(self.clock()), self.clock()
        fim = None
        primeiro = max(0, int(off) - 1)
        for i in range(primeiro, min(len(lines), primeiro + ms.CAPTION_VISIBLE + 3)):
            yc = topo + round((i - off) * lh) + lh // 2
            c = QColor(BALAO_FALA)
            if anim is not None:
                c.setAlphaF(self.cap.alpha(i, anim))
            p.setPen(c)
            bl = round(yc + 9 * pf / L.PX_PONTO / 2)
            p.drawText(QPoint(x0, bl), lines[i])
            fim = (x0 + QFontMetrics(f2).horizontalAdvance(lines[i]), bl)
        if snap.caption is not None and ms.is_speaking(snap) and fim is not None:
            alt = 9 * pf // L.PX_PONTO  # altura da maiúscula
            p.fillRect(QRect(min(fim[0] + cel, x1 - cel), fim[1] - alt, cel, alt), QColor(L.PALETA["pk"]))
        p.restore()

    def _rabo(self, p: QPainter, r: QRect, cel: int, cor: QColor) -> None:
        """A pontinha do balão em degraus de célula, apontando para a cabeça dela (embaixo, ou de lado
        quando o balão foi para o lado: andar de cima)."""
        a = self.palco.ator
        cab = a.cabeca_rect() if a is not None and hasattr(a, "cabeca_rect") else None
        s = self._larg / W
        if cab is None:
            cx, cy = r.center().x(), r.bottom() + 3 * cel
        else:
            cx, cy = round((cab[0] + cab[2] / 2) * s), round((cab[1] + cab[3] / 2) * s)
        if cy > r.bottom():  # embaixo
            x = max(r.x() + 2 * cel, min(cx, r.right() - 3 * cel))
            for i, n in enumerate((3, 2, 1)):
                p.fillRect(QRect(x - (n * cel) // 2, r.bottom() + 1 + i * cel, n * cel, cel), cor)
        else:  # de lado
            y = max(r.y() + cel, min(cy, r.bottom() - 3 * cel))
            esq = cx < r.x()
            for i, n in enumerate((3, 2, 1)):
                x = r.x() - (i + 1) * cel if esq else r.right() + 1 + i * cel
                p.fillRect(QRect(x, y - (n * cel) // 2 + cel, cel, n * cel), cor)

    # ---------------------------------------------------------------- cliques

    def hit_rects(self, snap: Snapshot | None = None) -> dict[str, QRectF]:
        out = {"learning": LEARN_BTN, "led": LED_BTN, **BTNS}
        for alvo, (nome, valor) in UNIDADES.items():
            out[alvo] = _uniao(CAIXAS_RECT[nome], CAIXAS_RECT[valor])
        return out


def cel_base() -> float:
    """A célula da arte na base 1920 (4 px)."""
    return W / L.GRADE_W


__all__ = ["BALAO_TAM", "BTNS", "ENV_TELA", "LEARN_BTN", "LED_BTN", "PADRAO", "PLANOS", "QUARTO", "TELAS",
           "TelaSantuario", "config_path", "escolher_tela", "plano", "tela_config"]
