"""O tema do santuário pelo jogo aberto: entra ao abrir, volta ao fechar (Pedro, 2026-12-03). Sem Qt.

Decisão: uns 5 s depois de um jogo com tema abrir (e na vez do ``cenario`` da fila do jogo, ``fila_jogo``), o
santuário troca as camadas para o tema dele, todas juntas numa magia só (``tela_santuario.pedir_jogo`` →
``santuario_troca``). Ao fechar (2,5 s), volta
para o que estava escolhido. É o mesmo detector e o mesmo debounce do acessório dela (``acessorio_regra``).

**Onde se declara** (fora do repo: a lista de jogos é pessoal): um arquivo por jogo,
``<MAGI_SANTUARIO_DIR>/jogos/<id>/santuario.toml`` (padrão ``~/.local/share/magi/santuario/jogos/``, a mesma
pasta da arte por jogo, PROPOSTA-jogos-e-luz §2.1)::

    tema = "nome-do-tema"        # as três camadas; vale só onde o tema monta alguma coisa
    fundo = "outro-tema"         # opcional, por camada: vence o ``tema`` naquela camada
    cenario = "..."
    graficos = "..."

O ``<id>`` do jogo, do mais específico ao mais geral (``ids_do_jogo``): o appid da Steam; o id específico do
acessório dela (o mesmo nome da pasta da arte por jogo); ``minecraft``. O primeiro que tem
``santuario.toml`` vale.

- Camada cujo tema não monta nada nela (sem a arte instalada, ou o tema só tem fundo): fica a escolhida. Nada
  montável em camada nenhuma: nada acontece e vai um aviso para o log, uma vez por abertura.
- Dois jogos abertos (Pedro, 2026-12-03: "fica o tema do A"): vale o último a abrir **entre os que têm
  tema**. O jogo sem tema que abre por cima não tira o tema do outro; fechou o que tem tema, volta à escolha.
- Nunca grava a escolha (``santuario-temas.json``): o menu da bandeja continua mostrando a dele.
- **Tema do jogo ativo** (Pedro, 2026-12-03: "não é pra dar pra trocar uma camada só, por enquanto"): o HUD
  grava ``santuario-jogo.json`` ao lado da escolha (``gravar_ativo``) enquanto o tema de um jogo vale, com o
  pid dele. O menu da bandeja e o pedido à Condessa leem ``ativo()`` e não trocam camada nenhuma; o arquivo
  de um HUD que morreu não conta.
"""

from __future__ import annotations

import json
import logging
import os
import tomllib
from collections.abc import Iterable
from pathlib import Path

from . import santuario_pecas as pc
from .acessorio_regra import (
    ESPECIFICOS_APPID,
    ESPECIFICOS_NOME,
    SAIR_S,
    Debounce,
    Jogo,
    Seletor,
    normalizar,
)

log = logging.getLogger(__name__)

ARQUIVO = "santuario.toml"
ENTRAR_S = 5.0

#: camada → tema
Pedido = dict[str, str]


def ligado() -> bool:
    """``MAGI_SANTUARIO_TEMA`` (prévias, testes) fixa o tema por cima de tudo: aí o jogo não troca nada."""
    return not os.environ.get(pc.ENV_TEMA)


def pasta_jogos() -> Path:
    """``<MAGI_SANTUARIO_DIR>/jogos`` (a pasta de fora dos temas, irmã de ``temas/``)."""
    return pc.pastas_temas()[0].parent / "jogos"


def ids_do_jogo(jogo: Jogo | None) -> tuple[str, ...]:
    """Os ids com que um jogo pode ter tema, do mais específico ao mais geral."""
    if jogo is None:
        return ()
    out: list[str] = []
    if jogo.fonte == "steam":
        if jogo.appid:
            out.append(str(jogo.appid))
        if jogo.appid in ESPECIFICOS_APPID:
            out.append(ESPECIFICOS_APPID[jogo.appid])
        nome = normalizar(jogo.nome)
        out += [id_ for prefixo, id_ in ESPECIFICOS_NOME if nome.startswith(prefixo)]
        if nome.startswith("lego"):
            out.append("lego")
    elif jogo.fonte == "minecraft":
        out.append("minecraft")
    elif jogo.fonte == "emulador" and (jogo.pokemon or "pokemon" in normalizar(jogo.nome)):
        out.append("pokemon")
    return tuple(dict.fromkeys(i for i in out if pc.nome_valido(i)))


def ler_declaracao(caminho: Path, quieto: bool = False) -> Pedido | None:
    """O ``santuario.toml`` de um jogo: camada → tema pedido (o ``tema`` vale nas camadas sem chave própria).
    Ausente → None; ilegível ou sem nada válido → {} (com aviso; ``quieto``: só no debug)."""
    aviso = log.debug if quieto else log.warning
    try:
        bruto = tomllib.loads(caminho.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        aviso("santuário: %s ilegível (%s): o jogo fica sem tema", caminho, e)
        return {}
    out: Pedido = {}
    geral = bruto.get("tema")
    for c in pc.CAMADAS:
        v = bruto.get(c, geral)
        if v is None:
            continue
        if pc.nome_valido(v):
            out[c] = v
        else:
            aviso("santuário: %s: %s = %r inválido: ignorado", caminho, c, v)
    if not out:
        aviso("santuário: %s sem tema (chaves: tema, %s)", caminho, ", ".join(pc.CAMADAS))
    return out


def temas_de_jogo(raiz: Path | None = None, pastas: list[Path] | None = None) -> frozenset[str]:
    """Os temas ligados a um jogo: os que algum ``jogos/<id>/santuario.toml`` pede e os que herdam deles.
    Pedro, 2026-12-05: "só com o jogo". Eles não se escolhem à mão (o menu da bandeja, o pedido à
    Condessa, a escolha gravada e o ``config.toml``): só entram com o jogo deles ativo (``TemaDoJogo``).
    Leve: uns poucos ``.toml``; o HUD relê de tempos em tempos (``tela_santuario.JOGOS_S``)."""
    raiz = raiz or pasta_jogos()
    declarados: set[str] = set()
    for arq in sorted(raiz.glob(f"*/{ARQUIVO}")):
        declarados.update((ler_declaracao(arq, quieto=True) or {}).values())
    declarados.discard(pc.BASE)
    if not declarados:
        return frozenset()
    out = set(declarados)
    nivel = pc.log.level
    pc.log.setLevel(logging.ERROR)  # um ``herda`` desconhecido já avisou ao instalar
    try:
        for raiz_temas in (pastas if pastas is not None else pc.pastas_temas()):
            for t in raiz_temas.glob("*/tema.toml"):
                nome = t.parent.name
                if nome in out or not pc.nome_valido(nome):
                    continue
                if declarados & set(pc.cadeia_temas(nome, pastas)):
                    out.add(nome)
    finally:
        pc.log.setLevel(nivel)
    return frozenset(out)


def montavel(pedido: Pedido, pastas: list[Path] | None = None) -> Pedido:
    """Só as camadas em que o tema pedido monta alguma coisa (a mesma conta do menu da bandeja)."""
    out: Pedido = {}
    nivel = pc.log.level
    pc.log.setLevel(logging.ERROR)  # "cenário incompleto" de um tema só com fundo não é aviso aqui
    try:
        for c, tema in pedido.items():
            if tema == pc.BASE:
                out[c] = tema
                continue
            try:
                # (cenário inteiro, D7) o cenário inteiro só monta com o fundo dele: confere com o do pedido
                fundo = {"fundo": pedido["fundo"]} if c == "cenario" and "fundo" in pedido else {}
                m = pc.resolver(pc.ConfigPecas(**{c: tema, **fundo}), pastas, conferir_hash=False)
            except Exception:  # noqa: BLE001 - tema quebrado não derruba o HUD: a camada fica a escolhida
                log.exception("santuário: o tema %r não montou o %s", tema, c)
                continue
            if any(m.da_camada(c)):
                out[c] = tema
    finally:
        pc.log.setLevel(nivel)
    return out


def pedido_do_jogo(
    ids: Iterable[str], raiz: Path | None = None, pastas: list[Path] | None = None
) -> Pedido | None:
    """O que o jogo pede (só o montável); None = não tem tema, ou nada dele está instalado."""
    raiz = raiz or pasta_jogos()
    for id_ in ids:
        declarado = ler_declaracao(raiz / id_ / ARQUIVO)
        if declarado is None:
            continue
        pedido = montavel(declarado, pastas)
        faltam = sorted(set(declarado) - set(pedido))
        if not pedido:
            log.warning("santuário: o jogo %s pede %s, sem arte instalada: o santuário fica como está",
                        id_, ", ".join(f"{c}={t}" for c, t in declarado.items()))
            return None
        if faltam:
            log.info("santuário: o jogo %s: %s sem arte do tema pedido; fica a escolhida", id_,
                     ", ".join(faltam))
        return pedido
    return None


class TemaDoJogo:
    """Estado dos jogos → o pedido estável (``atualizar`` a cada ciclo do chip). A pasta de cada jogo só é
    lida quando ele abre."""

    def __init__(self, entrar: float = ENTRAR_S, sair: float = SAIR_S, raiz: Path | None = None,
                 pastas: list[Path] | None = None) -> None:
        self._ordem = Seletor()  # a ordem de abertura (D2)
        self.debounce = Debounce(entrar, sair)
        self.raiz, self.pastas = raiz, pastas
        self._pedidos: dict[tuple, tuple[tuple[str, str], ...] | None] = {}  # jogo aberto → o pedido dele

    def atualizar(self, jogos: Iterable[Jogo], mono: float) -> Pedido | None:
        jogos = list(jogos)
        self._ordem.atual(jogos, mono)
        abertos = {j.chave: j for j in jogos}
        self._pedidos = {k: v for k, v in self._pedidos.items() if k in abertos}
        for k, j in abertos.items():
            if k not in self._pedidos:
                ids = ids_do_jogo(j)
                p = pedido_do_jogo(ids, self.raiz, self.pastas) if ids else None
                self._pedidos[k] = tuple(sorted(p.items())) if p else None
        com_tema = [k for k, p in self._pedidos.items() if p]  # o mais recente a abrir entre os que têm tema
        cru = self._pedidos[max(com_tema, key=self._ordem._desde.__getitem__)] if com_tema else None
        chave = self.debounce.passo(cru, mono)
        return dict(chave) if chave else None


# ---------------------------------------------------------------- o tema do jogo ativo (trava a troca à mão)


def ativo_path() -> Path:
    """``santuario-jogo.json``, ao lado da escolha gravada (``MAGI_SANTUARIO_ESCOLHA``)."""
    return pc.escolha_path().with_name("santuario-jogo.json")


def gravar_ativo(pedido: Pedido | None) -> None:
    """O HUD avisa que o tema de um jogo vale (``pedido``) ou deixou de valer (None). Falha só vai ao log."""
    caminho = ativo_path()
    try:
        if not pedido:
            caminho.unlink(missing_ok=True)
            return
        caminho.parent.mkdir(parents=True, exist_ok=True)
        tmp = caminho.with_name(f"{caminho.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps({"pid": os.getpid(), "camadas": pedido}) + "\n", encoding="utf-8")
        os.replace(tmp, caminho)
    except OSError as e:
        log.debug("santuário: não gravei %s (%s)", caminho, e)


def _vivo(pid: object) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def ativo() -> Pedido | None:
    """O tema de jogo que vale agora (camada → tema), ou None: sem arquivo, ilegível, ou de um HUD que
    morreu."""
    try:
        bruto = json.loads(ativo_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(bruto, dict) or not _vivo(bruto.get("pid")):
        return None
    camadas = bruto.get("camadas")
    if not isinstance(camadas, dict) or not camadas:
        return None
    return {str(c): str(t) for c, t in camadas.items()}


__all__ = [
    "ARQUIVO", "TemaDoJogo", "ativo", "ativo_path", "gravar_ativo", "ids_do_jogo", "ler_declaracao", "ligado",
    "montavel", "pasta_jogos", "pedido_do_jogo", "temas_de_jogo",
]
