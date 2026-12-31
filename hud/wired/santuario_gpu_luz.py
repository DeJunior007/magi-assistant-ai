"""A luz na GPU dentro da ``TelaSantuario`` (SDD ``specs/santuario-luz``, T5 e T5b): desligada por
padrão.

``[hud] luz = "gpu"`` no ``config.toml`` (ou ``MAGI_HUD_LUZ``) liga; com ``"cpu"``, o padrão, nada
daqui é criado e a tela pinta como sempre. Ligada, a GPU pinta o retângulo do quarto
(``santuario_gpu.REC``) e a tela cola a imagem no lugar do fundo e da cena; molduras, textos, balão
e cartões continuam pintados por cima, sem a luz.

``LuzGpu`` é dona do motor, das duas camadas e do ritmo:

- **camadas**: ``ela`` (a Condessa, os pets, o assento, o braseiro sem fogo: recebem a luz) e
  ``vivo`` (o fogo, os vagalumes e as pétalas, que vão por cima). São pintadas pelos mesmos
  ``paint`` do palco, só no retângulo que mudou;
- **ritmo**: até 10 quadros por segundo (F0; eram 15), só com a tela à vista. O que se mexe
  no palco aparece no próximo quadro da luz, não antes;
- **mistura**: entrar, sair e falhar levam ``MISTURA_S`` (a pintura de sempre por baixo, o último
  quadro bom por cima);
- **só QHD, o quarto de sempre ou um cenário inteiro**: noutro tamanho, com um tema de peças com ``luz``,
  ou durante a magia da troca, a tela volta para a pintura de sempre (e a luz volta depois). Num cenário
  inteiro (I8, D6) a luz é a **básica** (``santuario_gpu_inteiro``): mapas feitos do alfa da estrutura, as
  lâmpadas do tema no lugar das 6 lanternas e a sombra no piso da geometria do tema. Trocar de cenário
  inteiro (ou voltar ao quarto) solta a placa com a luz já fora da tela e abre de novo com as texturas do
  novo;
- **tema de fundo**: os três céus dele vão para a placa (``_por_ceu``), abertos noutra thread. A troca: a
  luz sai, a magia corre na pintura de sempre, e a luz volta já com o céu novo. Um céu só = a luz da noite
  o dia todo. O que o shader põe nele (chuva, nuvens, sol, lua) é o ``[fundo]`` do ``tema.toml``;
- **falha**: um erro da placa desliga a GPU até o HUD reabrir (ou o gato religar). A placa só ocupada (um jogo
  pesado) não é erro: a luz descansa ``DESCANSO_S`` e tenta de novo;
- **interruptor** (Pedro, 2026-12-29): ``alternar`` liga e desliga à mão, pelo gato do canto, e a escolha fica
  gravada (``santuario_gpu_vigia``). Nenhuma medida desliga a luz sozinha.

Sombra (T5b): ``solas`` acha, no quadro atual, a sola mais baixa, a mais alta e os pés; ``atores``
junta isso com o chão de cada um. No pulo o chão fica e o pé sobe; sentada no PC, quem toca o chão é
o assento.

Provisório, à espera do Pedro (DECISOES.md): **S4** ``luz_ceu`` (``"shader"`` | ``"noite"``), **S7**
``luz_jogo``: com jogo aberto, ``"igual"`` (o padrão) não muda nada e ``"cpu"`` volta à pintura de sempre.
O disjuntor e a queda por erro valem nos dois. **S8**: os painéis não mudam.

**S5**: com ``clima`` (``santuario_clima.Clima``, posto pelo ``ligar_luz``), quem diz o quanto
chove é ele, a ``RampaChuva`` anima e o ``Clarao`` faz a trovoada. O da tela (``clima_proprio = False``) é
dela: o clima do topo também o lê, então a placa caindo não o fecha. Sem ele vale ``tempo``, à mão.

**Gênero** (2026-12-30, ``santuario_luz_genero``): no quarto padrão, o jogo aberto muda um pouco a cor das
lanternas e do ambiente, com transição; a hora segue mandando e nenhum tema recebe.

**Nuvens** (2026-12-08): a cobertura do clima (``Clima.cobertura``; sem ele, ``cobertura`` à mão) anda na
``RampaNuvens`` (a da tela, emprestada) e vira o ``nuvem_k`` da receita (``santuario_nuvens``).
"""

from __future__ import annotations

import logging
import math
import os
import threading
import time
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

import numpy as np
from PySide6.QtCore import QCoreApplication, QRect, QSize, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter

from . import condessa_pontos as cp
from . import santuario, santuario_clima, santuario_luz
from . import santuario_astros as astros
from . import santuario_gpu as gpu
from . import santuario_gpu_horas as horas
from . import santuario_gpu_inteiro as gi
from . import santuario_gpu_vigia as vg
from . import santuario_luz_genero as lg
from . import santuario_nuvens as nv
from . import santuario_pecas as pecas
from . import santuario_pontos as sp
from . import santuario_vento as sv

log = logging.getLogger(__name__)

ENV = "MAGI_HUD_LUZ"
TAMANHO = QSize(*santuario.REF)
RECT = QRect(*gpu.REC)
TEX = QRect(*gpu.TEX)
TUDO = QRect(0, 0, TEX.width(), TEX.height())  # as camadas inteiras, px da textura
MISTURA_S = 0.5
MISTURA_FPS = 30.0
PARADA_S = 0.5  # sem quadro por mais que isto (outra tela, HUD escondido): a leitura pedida é velha
ATRASO_S = 3.0  # a placa sem entregar o quadro por isto: a luz sai e descansa
DESCANSO_S = 10.0  # e tenta de novo depois disto
TAMPADO = 247  # a moldura com este alfa já esconde o quarto: o que muda embaixo dela não se vê
OPACO = 216  # o mesmo corte de alfa dos shaders (0,85)
SOLTA = (
    4  # px: até aqui a sola mais alta que o ponto do chão é só o desenho (andar = 3); acima, o pé está no ar
)
#: px: no pé da escada, com a sola mais baixa até aqui acima do piso, ela ainda faz a sombra no chão
#: (2026-12-10: virando para subir ela ficava só com a de contato)
PE_NO_CHAO = 2 * SOLTA
ALCANCE = 160.0  # px: até onde uma lanterna de poste puxa a sombra
FOGO_PESO = 2.0  # o braseiro aceso puxa a sombra o dobro de um poste à mesma distância


# ---------------------------------------------------------------- configuração


@dataclass(frozen=True)
class Config:
    luz: str = "cpu"
    estilo: str = "suave"  # S1
    jogo: str = "igual"  # S7
    ceu: str = "shader"  # S4
    profundidade: bool = False  # §10: o fundo em planos, a luz parada do quarto e as sombras fora do piso
    #: sol e lua (desligado por padrão; o resto é o aprovado pelo Pedro em 2026-12-06)
    astros: bool = False
    arco: str = "janela"
    lua: str = "noite"
    sombra: str = "suave"
    sombra_ela: bool = True
    chuva_sol: str = "intensidade"
    #: (2026-12-10) o estandarte, as lanternas e as folhas dos vasos balançam (``santuario_vento``)
    vento: bool = True


_VALORES = {
    "luz": ("cpu", "gpu"),
    "estilo": ("suave", "pixel"),
    "jogo": ("igual", "cpu"),
    "ceu": horas.CEUS,
    "arco": tuple(astros.ARCOS),
    "lua": ("noite", "real"),
    "sombra": tuple(astros.PENUMBRA),
    "chuva_sol": astros.CHUVAS,
}
_SIM_NAO = ("profundidade", "astros", "sombra_ela", "vento")


def ler_config(caminho: Path) -> Config:
    """``[hud] luz``, ``luz_estilo``, ``luz_jogo``, ``luz_ceu``, ``luz_profundidade`` e os do sol e da lua
    (``luz_astros``, ``luz_arco``, ``luz_lua``, ``luz_sombra``, ``luz_sombra_ela``, ``luz_chuva_sol``) e
    ``luz_vento``; valor
    desconhecido = o padrão, com aviso."""
    try:
        hud = tomllib.loads(caminho.read_text(encoding="utf-8")).get("hud")
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        hud = None
    hud = dict(hud) if isinstance(hud, dict) else {}
    if os.environ.get(ENV):
        hud["luz"] = os.environ[ENV]
    out = {}
    for nome, aceitos in _VALORES.items():
        chave = "luz" if nome == "luz" else f"luz_{nome}"
        v = hud.get(chave)
        if v in aceitos:
            out[nome] = v
        elif v is not None:
            log.warning("[hud] %s = %r desconhecido: fica o padrão", chave, v)
    for nome in _SIM_NAO:
        v = hud.get(f"luz_{nome}")
        if isinstance(v, bool):
            out[nome] = v
        elif v is not None:
            log.warning("[hud] luz_%s = %r: é true ou false; fica o padrão", nome, v)
    return Config(**out)


def opcoes_astros(cfg: Config, lat: float | None) -> astros.Opcoes | None:
    """As opções do sol e da lua da ``cfg`` (``None``: desligados). ``lat``: a do ``[hud] clima``, só para o
    hemisfério (nada é gravado)."""
    if not cfg.astros:
        return None
    return astros.Opcoes(
        arco=cfg.arco,
        lua=cfg.lua,
        hemisferio=astros.hemisferio(lat),
        sombra_ela=cfg.sombra_ela,
        penumbra=astros.PENUMBRA[cfg.sombra],
        chuva=cfg.chuva_sol,
    )


# ---------------------------------------------------------------- a sombra por quadro (T5b)


class Solas(NamedTuple):
    """px da imagem: y (logo abaixo) da sola mais baixa e da mais alta, os lados do desenho e os dos pés."""

    baixa: int
    alta: int
    x0: int
    x1: int
    pe0: int
    pe1: int


def solas(alfa: np.ndarray) -> Solas | None:
    """As solas de um quadro (alfa, h × w); ``None`` se não há nada opaco. Cada pé é um grupo de
    colunas que chega perto do ponto mais baixo; com um grupo só (pés juntos), a mais alta é o
    degrau da bota."""
    m = alfa > OPACO
    colunas = np.nonzero(m.any(0))[0]
    if not len(colunas):
        return None
    fundo = np.where(m.any(0), m.shape[0] - m[::-1].argmax(0), 0)
    baixa = int(fundo.max())
    perto = np.nonzero(fundo > baixa - 9)[0]
    grupos = [g for g in np.split(perto, np.nonzero(np.diff(perto) > 1)[0] + 1) if len(g) >= 4]
    altas = [int(fundo[g].max()) for g in grupos] or [baixa]
    alta = min(altas)
    if len(altas) == 1:
        alta = baixa - 3
    return Solas(baixa, alta, int(colunas[0]), int(colunas[-1]) + 1, int(perto[0]), int(perto[-1]) + 1)


def chao_e_altura(sola: float) -> tuple[float, float]:
    """(linha do chão, altura do pé no ar) pela sola mais baixa, as duas em px a partir do ponto dos
    pés (para baixo é +). Até ``SOLTA`` px acima o desenho está no chão; daí em diante a linha volta
    ao ponto e o resto é altura."""
    if sola >= -SOLTA:
        return sola, 0.0
    chao = -SOLTA * (1 - min(1.0, (-sola - SOLTA) / 6))
    return chao, chao - sola


def _alfa(img: QImage) -> np.ndarray:
    a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())
    return a[:, 3 : 4 * img.width() : 4]


def inclinacao(
    x: float, sol_x: float, forca: float, postes: list[float] | None = None, fogo: float | None = None
) -> float:
    """Para que lado a sombra cai: longe das lanternas de poste (a mais perto pesa mais, sem troca
    brusca quando quem anda passa do meio) ou, com elas apagadas, longe do sol. ``x`` em px do
    recorte. ``postes``: os x das lâmpadas (``None`` = os postes do quarto). ``fogo``: o x do braseiro
    aceso, que entra como mais uma lâmpada e pesa ``FOGO_PESO`` vezes (rente ao chão, ao lado dela)."""
    if postes is None:
        postes = [v["chama"][0] - gpu.REC[0] for k, v in sp.LANTERNAS.items() if k.startswith("poste")]
    if fogo is not None:
        postes = [*postes, fogo]
    if not postes:
        return max(-2.0, min(2.0, (x - sol_x) / 45))
    pesos = [math.exp(-(((x - lx) / ALCANCE) ** 2)) + 1e-6 for lx in postes]
    if fogo is not None:
        pesos[-1] *= FOGO_PESO
    lanterna = sum(p * max(-2.0, min(2.0, (x - lx) / 45)) for p, lx in zip(pesos, postes, strict=True)) / sum(
        pesos
    )
    k = min(1.0, max(0.0, (forca - 0.1) / 0.4))
    return lanterna * k + max(-2.0, min(2.0, (x - sol_x) / 45)) * (1 - k)


def _uniformes(s: Solas, canto: tuple[int, int], k: int, chao_y: int, incl: Callable[[float], float]):
    """(``ator``, ``pes``) de uma silhueta colada em ``canto`` (px do recorte); os pés em ``chao_y``."""
    cx, cy = canto
    chao, alto = chao_e_altura(cy + s.baixa * k - chao_y)
    y = chao_y + chao
    meio, pes = cx + (s.x0 + s.x1) / 2 * k, cx + (s.pe0 + s.pe1) / 2 * k
    ator = (meio, y, (s.x1 - s.x0) / 2 * k + 3, incl(pes))
    return ator, (y - min(8, (s.baixa - s.alta) * k), alto, pes, (s.pe1 - s.pe0) / 2 * k)


def sombra_na_parede(x: float, y: float, receita: dict) -> tuple[float, float, float, float]:
    """§10: o ``modo`` do shader para quem está fora do piso de baixo: (1, dx, dy, 0), com (dx, dy) o quanto
    a sombra dele cai na parede de trás (px do recorte), longe da luz que mais pesa ali: as lanternas pela
    força e pela distância, e a de fora, mais fraca."""
    vx = vy = 0.0
    fontes = [(*p, f) for p, f in zip(gpu.LAMPADAS, receita["lanternas"], strict=True)]
    sx, sy = receita["sol_em"]
    fontes.append((sx, sy, 0.6))
    meio = y - 60.0
    for lx, ly, f in fontes:
        dx, dy = x - lx, meio - ly
        d = max(1.0, math.hypot(dx, dy))
        w = f * math.exp(-((d / 420.0) ** 2)) if (lx, ly) != (sx, sy) else f * 0.4
        vx, vy = vx + w * dx / d, vy + w * dy / d
    n = math.hypot(vx, vy)
    if n < 1e-6:
        return (1.0, 0.0, 6.0, 0.0)
    return (1.0, round(9.0 * vx / n, 1), round(9.0 * vy / n, 1), 0.0)


# ---------------------------------------------------------------- o céu do tema


class _Carga:
    """Abre os céus de um tema fora da linha do desenho. ``imgs`` fica ``None`` se algum não abre: a pintura
    de sempre também volta ao céu de hoje."""

    def __init__(self, quer: tuple, sincrona: bool, torres: bool = False) -> None:
        self.quer, self.imgs, self.pronta = quer, None, threading.Event()
        self.torres = torres  # o que a arte pintou no céu tapa o disco e as nuvens (``gpu.torres_no_ceu``)
        if sincrona:
            self._abrir()
        else:
            threading.Thread(target=self._abrir, name="santuario-luz-ceu", daemon=True).start()

    def _abrir(self) -> None:
        try:
            self.imgs = ceus_do_tema(self.quer, self.torres)
        except Exception:  # noqa: BLE001 - arte ruim não derruba o HUD
            log.exception("luz na GPU: o céu do tema não abriu; fica o de sempre")
        finally:
            self.pronta.set()


def ceus_do_tema(quer: tuple, torres: bool = False) -> dict[str, QImage] | None:
    """Os céus de um tema (``quer``: o ``ceu``, os ``ceus``, o ``ceu_prof``, os ``planos`` e o ``fundo`` da
    montagem) no recorte ``TEX``, com a profundidade no alfa (``gpu.ceu_de_tema``); com ``torres``, o que a
    arte pintou no céu fica no plano de longe. ``None`` se algum arquivo não abre. As nuvens da CPU
    (``santuario_nuvens``) leem o mesmo alfa para saber onde é céu."""
    ceu, ceus, prof, planos, fundo = quer
    m = pecas.Montagem(planos=planos)
    mapa = None if prof is None else QImage(str(prof.caminho))
    if mapa is not None and mapa.size() != TAMANHO:
        log.warning("luz na GPU: %s ilegível: vale a faixa", prof.caminho)
        mapa = None

    class Ruim(Exception):
        pass

    def abrir(a: pecas.Arte) -> QImage:
        img = QImage(str(a.caminho))
        if img.size() != TAMANHO:
            raise Ruim(a.caminho)
        return img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)

    out = {}
    try:
        if m.planos:  # §10: os planos achatados no céu, e o alfa diz qual é qual
            mapa = gpu.mapa_dos_planos(
                abrir(m.plano("longe", 2)) if m.plano("longe", 2) else None,
                abrir(m.plano("perto", 2)) if m.plano("perto", 2) else None,
                fundo or pecas.Fundo(),
                mapa,
            )
        horas_ = zip(gpu.CEUS_TEMA, (*ceus, ceu), strict=True) if ceus else (("noite", ceu),)
        for nome, a in horas_:
            img = santuario.com_planos(abrir(a), m, gpu.CEUS_TEMA.index(nome), abrir)
            out[nome] = gpu.ceu_de_tema(img, mapa)
    except Ruim as e:
        log.warning("luz na GPU: %s ilegível: fica o céu de sempre", e)
        return None
    if torres:
        out = gpu.torres_no_ceu(out, (fundo or pecas.Fundo()).longe.profundidade)
    if fundo is not None and fundo.nitido:  # (2026-12-09) a cor do céu atrás de cada linha: a névoa
        out["ar"] = gpu.ar_por_linha(out)
    try:  # (2026-12-09) as luzes do longe (a torre acesa da noite), para o céu fechado de dia
        noite, dia = m.plano("longe", 2), m.plano("longe", 0)
        if ceus and noite is not None and dia is not None and noite != dia:
            perto = m.plano("perto", 2)
            luz = gpu.luzes_do_longe(abrir(noite), abrir(dia), abrir(perto) if perto else None)
            if luz is not None:
                out["luz"] = luz
    except Ruim as e:
        log.warning("luz na GPU: %s ilegível: o longe fica sem as luzes na chuva", e)
    return out


# ---------------------------------------------------------------- a luz


#: (2026-12-09) o vidro aceso de uma lanterna do tema (``santuario_gpu_inteiro.e_vidro``) vai na camada vivo
#: com ele mesmo em tela por cima, nesta força: clareia sem estourar (o vermelho fica acima do verde: nada de
#: limão)
VIDRO_BRILHO = 0.5
#: (2026-12-30) o alfa de quem fica na frente do corrimão, que o passe da cena reconhece (com 1 de folga), e
#: a opacidade que dá nele: o Qt a guarda em 256 avos e trunca
ALFA_FRENTE, OPACIDADE_FRENTE = 249, 250 / 256


class LuzGpu:
    """Ver o topo do módulo. A tela chama ``tick`` a cada ``scene_tick`` e ``colar`` a cada pintura.
    ``motor``, ``vigia`` e ``disjuntor`` são injetáveis (testes)."""

    def __init__(
        self,
        tela,
        cfg: Config,
        motor: Callable[..., object] = gpu.Motor,
        vigia: vg.Vigia | None = None,
        disjuntor: vg.Disjuntor | None = None,
        pbo: bool = True,
    ) -> None:
        self.tela, self.cfg, self.pbo = tela, cfg, pbo
        self._criar = motor
        self.motor = None
        self.vigia = vigia or vg.Vigia()
        self.fps = vg.FPS
        self.desligada = vg.desligada()  # a escolha dele, no gato do canto
        self._descanso = -math.inf  # até quando a luz espera a placa ocupada
        self._pesou = False  # a medida acima do teto vai uma vez para o log
        self.disjuntor = disjuntor or vg.Disjuntor()
        self.transicao = horas.Transicao()
        self.genero = lg.LuzGenero()  # (quarto-vivo) o tom do gênero do jogo aberto, só no quarto padrão
        self.jogo_aberto: Callable[[], bool] = lambda: False
        self.hora: Callable[[], santuario_luz.Hora | None] = lambda: tela._agora_luz
        self.tempo = horas.SEM_CHUVA  # à mão, só sem ``clima``
        self.clima: santuario_clima.Clima | None = None  # S5
        #: o clima é só dela (fecha junto com a placa)? O da ``TelaSantuario`` não: o topo também o lê
        self.clima_proprio = True
        self.rampa, self.clarao = horas.RampaChuva(), horas.Clarao()
        self.acende = horas.Acende()  # (2026-12-09) as luzes do longe com o céu fechado
        #: as nuvens do céu de verdade: a cobertura à mão (só sem ``clima``) e a rampa (a da tela, emprestada)
        self.cobertura = 0.0
        self.nuvens = nv.RampaNuvens()
        self.morta = ""  # o motivo, quando a GPU falhou nesta sessão
        self.k = 0.0  # 0 = a pintura de sempre, 1 = só a GPU
        self.quadros = 0
        self.img: QImage | None = None  # o último quadro bom
        self._sujos = [TUDO]  # o que repintar nas camadas, px da textura
        self._camadas: dict[str, QImage] = {}
        self._frente: QImage | None = None  # (2026-12-09) ``_painter_frente``
        self._tem_vivo = False
        self._ceu_visto = None
        self.sincrona = False  # abre os céus do tema na hora (testes e prévias)
        self._ceu: tuple | None = None  # o céu de tema que está na placa; ``None`` = o de sempre
        self._com_tema = False
        self._carga: _Carga | None = None
        self._falta_ceu = self._podia = False
        self._mono: float | None = None  # o último ``tick``
        self._proximo = 0.0
        self._esperando: float | None = None
        self._t0: float | None = None
        self._solas: dict[tuple, Solas | None] = {}
        self._visivel: tuple[int | None, list[QRect]] = (None, [RECT])
        self._cenario: tuple | None = None  # (I8) o cenário inteiro cujas texturas estão na placa
        #: sol e lua: ``None`` = como antes (a lua parada na arte, a sombra pela lanterna)
        self.astros_op: astros.Opcoes | None = None
        self.relogio: Callable[[], datetime] = datetime.now
        self._arco: astros.Arco | None = None  # o arco dos vãos do cenário na placa (``None``: o do quarto)
        self._deslize = astros.Deslize()  # o sol e a lua andam até o lugar, sem salto
        app = QCoreApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.fechar)

    # ------------------------------------------------------------ estado

    @property
    def manda(self) -> bool:
        """Só a GPU está na tela: o deslocamento da câmera na CPU fica em (0, 0)."""
        return self.k >= 1.0

    def pode(self, size: QSize) -> bool:
        """A tela de agora cabe no que a GPU sabe pintar?"""
        m = santuario.montagem()
        return (
            not self.morta
            and not self.desligada
            and size == TAMANHO
            and not (self.tela.troca is not None and self.tela.troca.aparece)
            and ((m.pilha is None and not m.luz) or m.inteiro)
            and not (self.cfg.jogo == "cpu" and self.jogo_aberto())
        )

    @property
    def apagada(self) -> bool:
        """Não vai acender sozinha: desligada no gato ou caída."""
        return self.desligada or bool(self.morta)

    def alternar(self) -> bool:
        """O gato do canto: liga (até depois de um erro ou do disjuntor) ou desliga, e grava. True = ligou."""
        ligar = self.apagada
        if ligar:
            self.morta, self._descanso = "", -math.inf
            if self.motor is None:
                self.disjuntor.religar()
        self.desligada = not ligar
        vg.gravar_desligada(self.desligada)
        log.info("luz na GPU %s no gato", "ligada" if ligar else "desligada")
        return ligar

    def falhar(self, motivo: str) -> None:
        """Desliga a GPU até o HUD reabrir; o último quadro bom esmaece sobre a pintura de sempre."""
        if not self.morta:
            log.warning("luz na GPU desligada nesta sessão: %s", motivo)
            self.morta = motivo or "?"
        self._soltar()

    def _por_ceu(self) -> bool:
        """O céu da montagem de agora está na placa? Se não, abre os arquivos noutra thread e, com a luz já
        fora da tela, troca as texturas: o céu de antes nunca aparece na volta."""
        m = santuario.montagem()
        quer = None if m.ceu is None else (m.ceu, m.ceus, m.ceu_prof, m.planos, m.fundo)
        self._falta_ceu = quer != self._ceu
        if not self._falta_ceu:
            self._carga = None
            return True
        imgs = None
        if quer is not None:
            if self._carga is None or self._carga.quer != quer:
                # o que a arte pintou no céu (a torre) fica no plano de longe: o sol, a lua e as nuvens passam
                # atrás dele (antes das nuvens, só com os astros ligados)
                self._carga = _Carga(quer, self.sincrona, torres=True)
            if not self._carga.pronta.is_set():
                return False
            imgs = self._carga.imgs
        if self.k > 0:
            return False
        self.motor.por_ceus(imgs)
        self._ceu, self._com_tema, self._carga, self._falta_ceu = quer, imgs is not None, None, False
        self.transicao = horas.Transicao()  # a volta já entra na hora certa: quem anima é a mistura
        return True

    def _soltar(self) -> None:
        m, self.motor = self.motor, None
        if m is not None:
            m.fechar()
        if self.clima is not None and self.clima_proprio:
            self.clima.fechar()
        # as camadas da próxima vez nascem vazias: quem está parado também tem de entrar nelas
        self._camadas, self._sujos = {}, [TUDO]
        self._carga, self._falta_ceu = None, False
        self._ceu, self._com_tema, self._cenario = None, False, None   # a placa nova começa no céu de sempre
        self._deslize = astros.Deslize()  # a placa nova (outro cenário, outro arco) já os põe no lugar
        self._solas = {}

    @staticmethod
    def _chave_cenario() -> tuple | None:
        """(I8) O que as texturas do cenário dependem: ``None`` no quarto de sempre."""
        m = santuario.montagem()
        if not m.inteiro or not m.pilha:
            return None
        return (str(m.pilha[0].caminho), m.pilha[0].mtime, m.geometria)

    def _por_cenario(self) -> bool:
        """(I8) As texturas na placa são as do cenário de agora? Se não, espera a luz sair da tela e solta a
        placa (a próxima ``_abrir`` sobe as do novo). True = pode desenhar."""
        if self.motor is None or self._chave_cenario() == self._cenario:
            return True
        if self.k > 0:
            return False
        self._soltar()
        self.disjuntor.fechar()   # uma saída limpa: a placa abre de novo já com o cenário novo
        return False

    def fechar(self) -> None:
        """O HUD fechou: solta a placa e tira a marca do disjuntor."""
        self.morta = self.morta or "fechada"
        self._soltar()
        self.disjuntor.fechar()

    def _abrir(self) -> None:
        if QGuiApplication.platformName() == "offscreen" and self._criar is gpu.Motor:
            self.falhar("plataforma sem OpenGL (offscreen)")
            return
        if not self.disjuntor.abrir():
            self.morta = "disjuntor"
            return
        ceu, amb = (santuario._original(santuario.caminhos()[n]) for n in ("ceu", "ambiente"))
        chave = self._chave_cenario()
        m = santuario.montagem()
        if chave is not None:   # (I8) a estrutura do cenário inteiro no lugar do ambiente do quarto
            amb = santuario._original(m.pilha[0].caminho)
        if ceu is None or amb is None or ceu.size() != TAMANHO or amb.size() != TAMANHO:
            self.falhar("as camadas do santuário não são as de sempre")
            return
        extra = {"profundidade": True} if self.cfg.profundidade and chave is None else {}
        if self.astros_op is not None:
            extra["astros"] = True
        if self.cfg.vento and chave is None:  # as medidas do vento são as do quarto de sempre
            extra["vento"] = True
        mapas = santuario.SANTUARIO_DIR if chave is None else gi.mapas(amb, gi.pisos_qhd(m.geometria))
        self.motor = self._criar(ceu, amb, mapas, **extra)
        self._cenario = chave
        self._arco = self._arco_do(amb) if chave is not None else None
        for n in gpu.CAMADAS:
            self._camadas[n] = QImage(TEX.size(), QImage.Format.Format_ARGB32_Premultiplied)
            self._camadas[n].fill(0)
        if self.clima is not None:
            self.clima.iniciar()
        log.info("luz na GPU ligada (%s)", getattr(self.motor, "placa", "?"))

    # ------------------------------------------------------------ o relógio

    def tick(self, mono: float, size: QSize, sujos: list) -> tuple[list[QRect], float, bool]:
        """``sujos``: o que mudou no palco (base 1920). Devolve (o que repintar, o próximo prazo, a
        pintura de sempre ainda aparece?)."""
        if not self.tela.a_vista:  # HUD escondido: nada de GPU; o que se mexeu fica anotado
            self._sujar(sujos)
            if self.k > 0 and not self.pode(size):  # a troca correu escondida: nada do quadro velho na volta
                self.k = 0.0
            return [], math.inf, self.k < 1
        parada = self._mono is None or mono - self._mono > PARADA_S
        dt = 0.0 if self._mono is None else min(0.1, max(0.0, mono - self._mono))
        self._mono = mono
        try:
            self._sujar(sujos)
            pode = self.pode(size) and mono >= self._descanso
            pode = pode and self._por_cenario()
            if pode and self.motor is None:
                self._abrir()
                pode = self.pode(size)
            self._falta_ceu = False  # só quem está esperando o céu acorda a tela por isso
            pode = pode and self._por_ceu()
            voltou, self._podia = pode and not self._podia, pode
            if voltou:
                self._proximo = mono
            if parada or voltou:
                self.vigia.parar()
                if self.motor is not None and self.motor.pendente:
                    self.motor.descartar()
                self._esperando = None
            novo = False
            if pode and mono >= self._proximo:
                novo = self._quadro(mono, parada or voltou or self.img is None)
                self._proximo = max(mono + 0.004, self._proximo + 1 / self.fps)
                if self._proximo < mono:
                    self._proximo = mono
            if pode:
                self._vigiar(mono)
                pode = mono >= self._descanso  # a placa ocupada: a luz sai por um tempo
        except Exception as e:  # noqa: BLE001 - nada da GPU derruba a tela
            self.falhar(f"{type(e).__name__}: {e}")
            pode = novo = False
        alvo = 1.0 if pode and self.img is not None else 0.0
        antes = self.k
        if self.k != alvo:
            passo = dt / MISTURA_S
            self.k = min(alvo, self.k + passo) if alvo > self.k else max(alvo, self.k - passo)
        if self.k <= 0 and self.apagada:
            self.img = None
            if self.motor is not None:  # desligada no gato: solta a placa com a luz já fora da tela
                self._soltar()
                self.disjuntor.fechar()
        prazo = math.inf
        if pode:
            prazo = self._proximo
        if self.k != alvo:
            prazo = min(prazo, mono + 1 / MISTURA_FPS)
        if mono < self._descanso:
            prazo = min(prazo, self._descanso)
        if self._falta_ceu:
            prazo = min(prazo, mono + 1 / MISTURA_FPS)
        mudou = novo or antes != self.k
        return (self.regioes() if mudou and (self.k > 0 or antes > 0) else []), prazo, self.k < 1

    def _quadro(self, mono: float, sincrono: bool) -> bool:
        """Recebe o quadro anterior e desenha o próximo. True = há imagem nova."""
        t0 = time.perf_counter()
        m, novo = self.motor, False
        if self.img is None:
            self.img = QImage(gpu.W, gpu.H, QImage.Format.Format_RGB32)
        if m.pendente and not sincrono:
            novo = m.receber(self.img)
            if not novo:  # a placa está ocupada (um jogo?): fica o último quadro, ninguém espera
                self._esperando = mono if self._esperando is None else self._esperando
                if mono - self._esperando > ATRASO_S:
                    log.info("luz na GPU: a placa está ocupada; volto a tentar em %.0f s", DESCANSO_S)
                    self._descanso = mono + DESCANSO_S
                self.vigia.quadro((time.perf_counter() - t0) * 1000)
                m.soltar()
                return False
        self._esperando = None
        self._pintar_camadas(mono)
        self._desenhar(mono)
        if sincrono or not self.pbo:
            m.ler(self.img)
            novo = True
        else:
            m.pedir()
        m.soltar()
        self.quadros += 1
        self.disjuntor.quadro_bom(mono)
        self.vigia.quadro((time.perf_counter() - t0) * 1000)
        return novo

    def _vigiar(self, mono: float) -> None:
        med = self.vigia.olhar(mono)
        if med is not None and not med.cabe() and not self._pesou:
            self._pesou = True
            log.info("luz na GPU acima do teto (segue ligada): %.2f%% de GPU, %.0f MB, %.1f ms", *med)

    def _desenhar(self, mono: float) -> None:
        self._t0 = mono if self._t0 is None else self._t0
        hora = self.hora()
        tempo = self.tempo if self.clima is None else self.rampa.andar(self.clima.agora(), mono)
        m = santuario.montagem()
        fundo = (m.fundo or pecas.Fundo()) if self._com_tema else None
        if fundo is not None and not fundo.chuva:
            tempo = horas.SEM_CHUVA
        if hora is not None:
            so_noite = fundo is not None and not m.ceus  # um céu só: não casa com o quarto de dia
            self.transicao.para(horas.alvo(hora, "noite" if so_noite else self.cfg.ceu), mono)
        r = self.transicao.receita(mono, tempo)
        self.genero.para(lg.genero_da_tela(self.tela), mono)
        if fundo is None and self._cenario is None:  # um tema na placa tem a luz dele: aqui não entra nada
            r = self.genero.aplicar(r, mono)
        if fundo is not None:
            r = horas.do_tema(r, fundo, self.transicao.agora(mono).pesos, tempo)
            r["luz_tempo"] = self.acende.andar(tempo, mono)
        if tempo.raio > 0 and (self.clima is None or self.clima.clarao):
            r = horas.com_clarao(r, self.clarao.agora(tempo.raio, mono))
        if self.astros_op is not None:
            r = self._com_astros(r, tempo, fundo, mono)
        if self._cenario is not None:   # (I8) a arte do cenário inteiro já vem na luz dela: perto da neutra
            r = gi.receita(r)
            r["espelho"] = gi.espelhos(m.geometria)  # as poças espelham na linha de cada piso do tema
        # as nuvens do céu de verdade (um tema sem ``[fundo] nuvens`` fica limpo; a rampa leva até lá)
        cob = self.cobertura if self.clima is None else nv.cobertura_de(self.clima)
        cob = self.nuvens.andar(0.0 if fundo is not None and not fundo.nuvens else cob, mono)
        r = dict(r, cobertura=cob, nuvem_k=nv.forma(cob))
        t = mono - self._t0
        lanternas = []
        if self._cenario is not None:   # (I8) as lâmpadas do tema
            lanternas = gi.lampadas(m.luzes, max(r["lanternas"]), t, lambda n: self._nivel_elemento(n, mono))
        for n, (lt, forca) in enumerate(zip(sp.LANTERNAS.values(), r["lanternas"], strict=True)):
            if self._cenario is not None:
                break
            x, y = lt["chama"]
            treme = 1 + 0.06 * math.sin(t * 7.3 + n * 2.1) + 0.04 * math.sin(t * 12.7 + n)
            lanternas.append((x - gpu.REC[0], y - gpu.REC[1], 320.0, forca * treme))
        extra = {}
        if getattr(self.motor, "vento", False):
            vento = getattr(self.tela, "vento", None)  # o da tela: o mesmo das pétalas e das bandeiras
            extra["vento"] = sv.estado(sv.objetos(), vento, mono, r.get("chuva", 0.0))
        self.motor.desenhar(
            r,
            t,
            self._camera(mono),
            self.atores(r),
            self._fogo(t),
            lanternas,
            pixel=self.cfg.estilo == "pixel",
            tem_vivo=self._tem_vivo,
            **extra,
        )

    def _camera(self, mono: float) -> tuple[float, float]:
        """A câmera que o motor recebe neste quadro (−1 a 1 por eixo, já com o ``[hud] camera``)."""
        return tuple(v * getattr(self.tela, "camera_k", 1.0) for v in self.tela.camera_normal(mono))

    def desl(self, mono: float) -> tuple[float, float]:
        """(2026-12-10) O deslocamento da câmera no shader neste quadro (px QHD, o ``cam``): quem pinta na
        camada vivo algo do céu (os animados do tema) anda com ele (``gpu.no_plano``)."""
        return gpu.desl_da_camera(self._camera(mono), self.cfg.estilo == "pixel")

    def _arco_do(self, amb: QImage) -> astros.Arco | None:
        """O arco "janela" pelos vãos de um cenário inteiro (``amb``: a estrutura, px QHD): onde ela é
        transparente o céu aparece. Os outros arcos são os de sempre."""
        if self.astros_op is None or self.astros_op.arco != "janela":
            return None
        x, y, w, h = gpu.REC
        recorte = amb.copy(x, y, w, h).convertToFormat(QImage.Format.Format_ARGB32)
        return astros.arco_dos_vaos(_alfa(recorte) < 128)

    def _com_astros(self, r: dict, tempo: horas.Tempo, fundo, mono: float = 0.0) -> dict:
        """A receita com o sol e a lua de agora: onde estão, quanto aparecem, a fase e a sombra da luz de
        fora. Na chuva (``Opcoes.chuva``): ``"intensidade"`` vela o disco e enfraquece a sombra pelo peso das
        nuvens; ``"apaga"``: qualquer chuva tira os dois e a sombra deles; ``"igual"``: a chuva não mexe. Num
        tema, ``[fundo] sol`` e ``lua`` dizem se eles aparecem no céu dele (e se fazem raios e sombra): um
        tema só de noite (o Night City) liga só a lua, e de dia fica sem a luz de fora. O ``Deslize`` leva
        os dois até o lugar (degrau a degrau da grade, ou em 2 s quando o HUD acorda) e faz o brilho da lua
        cheia."""
        op = self.astros_op
        agora = self.relogio()
        a = self._deslize.agora(astros.em(agora, op, arco=self._arco), mono, agora.date())
        if op.chuva == "apaga":
            disco = sombra = 1.0 - tempo.ceu
        elif op.chuva == "igual":
            disco = sombra = 1.0
        else:  # a sombra enfraquece (e amolece) com o peso das nuvens
            disco = 1.0 - tempo.ceu * min(1.0, 0.15 + tempo.escuro * 1.2)
            sombra = 1.0 - tempo.ceu * (0.55 + 0.45 * tempo.escuro)
        k_lamp = min(1.0, max(0.0, (max(r["lanternas"]) - 0.1) / 0.4))
        out = dict(
            r,
            sol_disco=(float(a.sol[0]), float(a.sol[1])),
            sol_k=a.sol_k * disco * a.desenha,
            lua_em=(float(a.lua[0]), float(a.lua[1])),
            lua_k=a.lua_k * disco * a.desenha,
            fase=a.fase,
            hemi=a.hemi,
            acesa=a.acesa,
            lua_brilho=a.brilho,
            sol_em=(float(a.luz[0]), float(a.luz[1])),
            raios=r["raios"] * min(1.0, a.luz_k / 0.3),
            sombra_sol=(a.inclina, a.achata, round(a.luz_k * max(0.0, sombra), 2),
                        round(op.penumbra * (1.0 + 2.0 * tempo.ceu), 2)),
            k_lamp=round(k_lamp, 2),
            sol_ela=1.0 if op.sombra_ela else 0.0,
        )
        if "pesos" in r and fundo is not None:  # (T6) o tema diz se tem sol e lua
            tem = float(fundo.sol if a.luz == a.sol else fundo.lua)  # quem manda na luz de fora agora
            out["tem_sol"] = out["sol_k"] * fundo.sol
            out["tem_lua"] = out["lua_k"] * fundo.lua
            out["raios"] = out["raios"] * tem
            # sem o astro no céu do tema não há a sombra dele (o Night City, só noite, não tem sol)
            s = out["sombra_sol"]
            out["sombra_sol"] = (s[0], s[1], round(s[2] * tem, 2), s[3])
        return out

    def _nivel_elemento(self, nome: str, mono: float) -> float | None:
        """(I8) O nível da luz do elemento ``nome`` no palco (``None``: não está lá)."""
        for e in self.tela.palco.elementos:
            if getattr(e, "nome", None) == nome and hasattr(e, "nivel_luz"):
                return e.nivel_luz(mono)
        return None

    def _fogo(self, t: float) -> tuple[float, float, float, float]:
        """O braseiro aceso, a 7ª lanterna: a chama fica um pouco acima das brasas."""
        for e in self.tela.palco.elementos:
            if isinstance(e, cp.Braseiro) and e.nivel > 0:
                x, y = sp.BRASEIRO_CHAMA
                if self._cenario is not None:   # (I8) a fogueira dela no ponto da geometria do tema
                    try:
                        q = e.itens.rect("fogueira_chama", e.ponto, 1 / sp.BASE_K, (0.0, 0.0))
                    except Exception:  # noqa: BLE001 - sem o item, sem a luz do fogo
                        return (0.0, 0.0, 1.0, 0.0)
                    x, y = q.center().x(), q.bottom()
                treme = 1 + 0.09 * math.sin(t * 9.1) + 0.06 * math.sin(t * 15.3 + 1)
                return (x - gpu.REC[0], y - 26 - gpu.REC[1], 250.0, 0.9 * e.nivel / cp.FOGO_PASSOS * treme)
        return (0.0, 0.0, 1.0, 0.0)

    # ------------------------------------------------------------ as sombras

    def _solas_de(self, dono, i: int) -> Solas | None:
        chave = (id(dono.quadros), i)
        if chave not in self._solas:
            self._solas[chave] = solas(_alfa(dono.quadros.imagem(i)))
        return self._solas[chave]

    def _pe_no_chao(self, dono, dst: QRect, chao: float) -> bool:
        """A sola mais baixa do quadro de agora está no piso (até ``PE_NO_CHAO`` px acima da linha dele)."""
        so = self._solas_de(dono, dono.player.indice)
        if so is None:
            return False
        k = max(1, dst.width() // max(1, dono.folha.quadros[dono.player.indice].w))
        return dst.y() + so.baixa * k >= chao - PE_NO_CHAO

    def atores(self, receita: dict) -> list[tuple[tuple[float, ...], tuple[float, ...]]]:
        """Quem faz sombra no piso de baixo, pelo quadro de agora: ela, o assento e os pets. Num cenário
        inteiro (I8), quem está em qualquer piso da geometria do tema faz sombra no chão dele."""
        pc, s = self.tela.palco, 1 / sp.BASE_K
        o = (-float(RECT.x()), -float(RECT.y()))
        chao = cp.disp(0, sp.base(sp.PISO_BAIXO), s, o)[1]
        forca = max(receita["lanternas"])
        geo = santuario.montagem().geometria if self._cenario is not None else None
        postes = gi.postes(santuario.montagem().luzes) if geo is not None else None

        def chao_de(piso) -> int | None:
            if geo is None:
                return chao if piso == "baixo" else None
            y = geo.pisos.get(piso)
            return None if y is None else cp.disp(0, y, s, o)[1]

        if "sombra_sol" in receita:  # com os astros o shader faz as duas: aqui só a das lanternas
            forca = 10.0
        fogo = self._fogo(0.0)  # sentada ao lado do braseiro aceso, a sombra dela foge do fogo
        fogo_x = fogo[0] if fogo[3] > 0 else None

        def incl(x: float) -> float:
            return inclinacao(x, receita["sol_em"][0], forca, postes, fogo_x)

        out = []
        fora = self.cfg.profundidade and geo is None  # §10: quem está na escada ou lá em cima faz sombra

        def por(dono, dst: QRect, solto: bool = False, chao_y: int | None = None) -> None:
            i = dono.player.indice
            so = self._solas_de(dono, i)
            if so is not None:
                k = max(1, dst.width() // max(1, dono.folha.quadros[i].w))
                pe = dst.y() + so.baixa * k
                base = chao if chao_y is None else chao_y
                u = _uniformes(so, (dst.x(), dst.y()), k, pe if solto else base, incl)
                out.append((*u, sombra_na_parede(u[0][0], pe, receita)) if solto else u)

        a = pc.ator
        if getattr(a, "sem_sombra", False):
            a = None  # virou cartas no meio da troca de piso (``subida_carta``)
        if getattr(a, "altura_ninho", 0) >= 8:
            a = None  # em cima do ninho (``santuario_ninho``): a sombra dela no piso ficaria embaixo dele
        if a is not None and hasattr(a, "rect_dispositivo") and geo is not None:
            ch = chao_de(a.posicao[1])
            if ch is not None and not a.na_escada and not getattr(a, "teleportando", False):
                por(a, a.rect_dispositivo(s, o), chao_y=ch)
        elif a is not None and hasattr(a, "rect_dispositivo"):
            solto = a.posicao[1] != "baixo" or a.na_escada
            if solto and a.posicao[1] == "baixo" and self._pe_no_chao(a, a.rect_dispositivo(s, o), chao):
                solto = False  # no pé da escada (virando para subir, ou chegando): os pés ainda no piso
            if not solto or fora:
                por(a, a.rect_dispositivo(s, o), solto)
        cadeira = getattr(a, "assento", None)
        arte = getattr(cadeira, "arte_sombra", None)   # na troca embaixo dela, o velho até a metade
        ch = chao_de(getattr(cadeira, "piso", None))
        if cadeira is not None and cadeira.visivel and arte is not None and ch is not None:
            chave = ("assento", id(arte))
            if chave not in self._solas:
                self._solas[chave] = solas(_alfa(arte.inteira))
            if self._solas[chave] is not None:
                x, y, k = cadeira._canto(s, o, arte)
                out.append(_uniformes(self._solas[chave], (x, y), k, ch, incl))
        for e in pc.elementos:
            if len(out) >= gpu.N_ATORES:
                break
            if not (hasattr(e, "disp") and hasattr(e, "player") and hasattr(e, "quadros")
                    and getattr(e, "visivel", True)):
                continue
            if geo is not None:
                ch = chao_de(getattr(e, "piso", None))
                if ch is not None:
                    por(e, e.disp(s, o), chao_y=ch)
            elif getattr(e, "piso", None) == "baixo" or (fora and getattr(e, "piso", None) == "cima"):
                por(e, e.disp(s, o), e.piso != "baixo")
        return out

    # ------------------------------------------------------------ as camadas

    def _sujar(self, rects: list) -> None:
        """Anota o que repintar nas camadas (``rects`` na base 1920)."""
        if self._sujos == [TUDO]:  # com a luz desligada no gato ninguém consome: já está tudo anotado
            return
        s = 1 / sp.BASE_K
        for r in rects:
            q = QRect(
                math.floor(r.x() * s) - 2,
                math.floor(r.y() * s) - 2,
                math.ceil(r.width() * s) + 5,
                math.ceil(r.height() * s) + 5,
            ).translated(-TEX.topLeft())
            q = q.intersected(QRect(0, 0, TEX.width(), TEX.height()))
            if q.isEmpty():
                continue
            # o que se toca vira um só; o resto fica separado: uma pétala longe dela não repinta o quarto
            while True:
                juntos = [v for v in self._sujos if v.intersects(q)]
                if not juntos:
                    break
                self._sujos = [v for v in self._sujos if not v.intersects(q)]
                for v in juntos:
                    q = q.united(v)
            self._sujos.append(q)

    def _pintar_camadas(self, mono: float) -> None:
        ceu = self.tela.sky.key if getattr(self.tela, "sky", None) is not None else None
        if ceu != self._ceu_visto:  # o tom da hora dos vivos mudou
            self._ceu_visto = ceu
            self._sujar([self.tela.quarto])
        sujos, self._sujos = self._sujos, []
        mudou_vivo = ha_vivo = False
        for r in sujos:
            antes = {n: self._ha(n, r) for n in gpu.CAMADAS}
            self._pintar(mono, r)
            for n in gpu.CAMADAS:  # só sobe a camada em que há ou havia algo ali
                agora = self._ha(n, r)
                if antes[n] or agora:
                    self.motor.enviar(n, self._camadas[n], r)
                    mudou_vivo |= n == "vivo"
                    ha_vivo |= agora and n == "vivo"
        if mudou_vivo:  # os ``sujos`` não se tocam: um com algo basta, sem varrer a camada inteira
            self._tem_vivo = ha_vivo or self._ha("vivo", TUDO)

    def _ha(self, camada: str, r: QRect) -> bool:
        return bool(_alfa(self._camadas[camada])[r.y() : r.y() + r.height(), r.x() : r.x() + r.width()].any())

    def _pintar(self, mono: float, r: QRect) -> None:
        """Repinta ``r`` (px da textura) nas duas camadas, na ordem do palco."""
        tela, pc = self.tela, self.tela.palco
        s, a = 1 / sp.BASE_K, pc.ator
        ps = {}
        for n, img in self._camadas.items():
            p = ps[n] = QPainter(img)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
            p.fillRect(r, Qt.GlobalColor.transparent)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            p.setClipRect(r)
            p.translate(-TEX.x(), -TEX.y())
            p.scale(s, s)
            p.setClipPath(tela._clip_palco, Qt.ClipOperation.IntersectClip)
        if a is not None and hasattr(a, "cobertura"):
            a.cobertura = tela._clip_palco
        janela = ps["ela"].clipBoundingRect()
        sem_frente = _SemFrente(a)
        luzes = santuario.montagem().luzes if self._cenario is not None else ()
        frente: QPainter | None = None  # quem vem depois de um vidro aceso, para tampá-lo na camada vivo

        def na_ela(pintar) -> None:
            pintar(ps["ela"])
            if frente is not None:
                pintar(frente)

        try:
            for e in tela.ordem_do_palco():
                if e is a:
                    if any(q.intersects(janela) for q in a.rects()):
                        na_ela(lambda p: a.paint(p, mono))
                    continue
                if getattr(e, "plano", "ambiente") != "ambiente" or not any(
                    q.intersects(janela) for q in e.rects()
                ):
                    continue
                if isinstance(e, cp.Braseiro):
                    self._braseiro(e, ps, mono)
                elif getattr(e, "holograma", False):
                    # (2026-12-10) os animados do tema (hologramas, veículos): luz própria, na camada que
                    # brilha; quem vem depois (ela, os pets, a lareira) os tampa, como o vidro das lanternas
                    if e.paint_gpu(ps["vivo"]) and frente is None:
                        frente = self._painter_frente(r, tela)
                elif tela._tem_luz_propria(e):
                    e.paint(ps["vivo"], mono, pc.sky)
                elif hasattr(e, "nivel_luz") and gi.e_vidro(e, luzes):
                    # (2026-12-09) o vidro de uma lanterna do tema tem luz própria: vai na camada que brilha.
                    # Com a luz do quarto em cima (a de quem está perto das lâmpadas), o laranja estourava no
                    # vermelho e sobrava verde: o vidro ficava verde-limão
                    e.paint(ps["vivo"], mono, pc.sky, com_luz=False)
                    ps["vivo"].save()  # mais claro que o latão que a lâmpada ilumina: ele mesmo, em tela
                    ps["vivo"].setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
                    ps["vivo"].setOpacity(VIDRO_BRILHO)
                    e.paint(ps["vivo"], mono, pc.sky, com_luz=False)
                    ps["vivo"].restore()
                    if frente is None:
                        frente = self._painter_frente(r, tela)
                elif hasattr(e, "nivel_luz"):  # (I8) um elemento do tema: a luz dele é uma lâmpada do shader
                    na_ela(lambda p, e=e: e.paint(p, mono, pc.sky, com_luz=False))
                elif hasattr(e, "paint_brilho"):  # as bandeiras: o pano recebe a luz; o clarão, não
                    op = OPACIDADE_FRENTE if getattr(e, "na_frente", False) else 1.0

                    def pano(p, e=e, op=op) -> None:
                        p.setOpacity(op)
                        e.paint(p, mono, pc.sky, brilho=False)
                        p.setOpacity(1.0)

                    na_ela(pano)
                    e.paint_brilho(ps["vivo"], mono)
                else:
                    na_ela(lambda p, e=e: e.paint(p, mono, pc.sky))
        finally:
            sem_frente.repor()
            if frente is not None:
                frente.end()
                ps["vivo"].resetTransform()
                ps["vivo"].setClipRect(r)
                ps["vivo"].setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
                ps["vivo"].drawImage(r.topLeft(), self._frente, r)
            for p in ps.values():
                p.end()

    def _painter_frente(self, r: QRect, tela) -> QPainter:
        """Uma folha limpa em ``r``, no mesmo lugar das camadas: o que vem na frente de um vidro aceso é
        pintado nela também, e no fim sai da camada vivo (quem passa na frente da lanterna a tampa)."""
        if self._frente is None or self._frente.size() != TEX.size():
            self._frente = QImage(TEX.size(), QImage.Format.Format_ARGB32_Premultiplied)
        p = QPainter(self._frente)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
        p.fillRect(r, Qt.GlobalColor.transparent)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        p.setClipRect(r)
        p.translate(-TEX.x(), -TEX.y())
        p.scale(1 / sp.BASE_K, 1 / sp.BASE_K)
        p.setClipPath(tela._clip_palco, Qt.ClipOperation.IntersectClip)
        return p

    def _braseiro(self, e: cp.Braseiro, ps: dict[str, QPainter], mono: float) -> None:
        """A bacia recebe a luz do quarto; a chama vai na camada que brilha (a luz dela é a 7ª lanterna)."""
        nivel, e.nivel = e.nivel, 0
        try:
            e.paint(ps["ela"], mono, self.tela.palco.sky)
        finally:
            e.nivel = nivel
        if nivel <= 0:
            return
        p = ps["vivo"]
        s, o = cp._sem_transformar(p)
        try:
            it = e.itens
            chama = it.rect("fogueira_chama", e.ponto, s, o)
            q = it.indice("fogueira_chama", e._ms)
            p.drawImage(
                chama.topLeft(),
                it.dispositivo("fogueira_chama", q, e.ponto, s, o, self.tela.palco.sky, nivel, graduar=False),
            )
            frente = e._disp(e.frente, s, o)
            if frente is not None:  # a borda da frente da bacia tampa a base da chama
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
                p.drawImage(frente[1].topLeft(), frente[0])
        finally:
            p.restore()

    # ------------------------------------------------------------ na tela

    def regioes(self) -> list[QRect]:
        """O que repintar a cada quadro: o quarto, menos o que as molduras tampam nos lados."""
        mold = santuario.no_dispositivo("molduras", TAMANHO)
        chave = None if mold is None else mold.cacheKey()
        if chave != self._visivel[0]:
            rects = [RECT]
            if mold is not None:
                img = mold.copy(RECT).toImage().convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
                rects = _descoberto(_alfa(img) >= TAMPADO, self.tela.caixas_texto())
            self._visivel = (chave, rects)
        return self._visivel[1]

    def cobre(self, r: QRect) -> bool:
        """Só a GPU aparece em ``r``: não precisa pintar o fundo nem a cena por baixo."""
        return self.k >= 1 and self.img is not None and RECT.contains(r)

    def colar(self, p: QPainter, dev: QRect) -> None:
        """O quadro da GPU em ``dev`` (painter sem transformação), com a força da mistura."""
        r = dev.intersected(RECT)
        if self.k <= 0 or self.img is None or r.isEmpty():
            return
        p.save()
        p.setOpacity(self.k)
        p.drawImage(r.topLeft(), self.img, r.translated(-RECT.topLeft()))
        p.restore()


class _SemFrente:
    """Enquanto a camada é pintada, o recorte do guarda-corpo de cima não vai por cima de ninguém: quem
    tampa é a profundidade, no shader (senão ele receberia a luz dela)."""

    def __init__(self, ator) -> None:
        geo = getattr(ator, "geo", None)
        w, h = TAMANHO.width(), TAMANHO.height()
        self._antes = {}
        for fr in geo.frentes.values() if geo is not None else ():
            k = (fr, w, h)
            self._antes[k] = cp._FRENTES.get(k, False)
            cp._FRENTES[k] = None

    def repor(self) -> None:
        for k, v in self._antes.items():
            if v is False:
                cp._FRENTES.pop(k, None)
            else:
                cp._FRENTES[k] = v


def _descoberto(opaco: np.ndarray, textos: list[QRect]) -> list[QRect]:
    """Os retângulos de ``RECT`` que as molduras não tampam: corta os lados e separa a tira
    da direita, para quase nunca tocar numa caixa de texto (redesenhar texto é o que
    mais custa na CPU)."""
    xs, ys = np.nonzero(~opaco.all(0))[0], np.nonzero(~opaco.all(1))[0]
    if not len(xs):
        return []
    x0, x1, y0, y1 = int(xs[0]), int(xs[-1]) + 1, int(ys[0]), int(ys[-1]) + 1
    direita = [
        t.x() - RECT.x() for t in textos if t.intersected(RECT).height() > 20
    ]  # o relógio só encosta em 1 px
    corte = min([x for x in direita if x > (x0 + x1) // 2] + [x1])
    partes = [(x0, y0, corte, y1)]
    tira = np.nonzero(~opaco[:, corte:x1].all(1))[
        0
    ]  # à direita do corte, só as faixas abertas entre os cards
    for g in np.split(tira, np.nonzero(np.diff(tira) > 8)[0] + 1) if len(tira) else ():
        partes.append((corte, int(g[0]), x1, int(g[-1]) + 1))
    return [QRect(a + RECT.x(), b + RECT.y(), c - a, d - b) for a, b, c, d in partes if c > a and d > b]


__all__ = ["Config", "ENV", "LuzGpu", "RECT", "Solas", "chao_e_altura", "inclinacao", "ler_config", "solas"]
