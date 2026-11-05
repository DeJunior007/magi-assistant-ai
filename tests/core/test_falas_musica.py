"""R4.1: comentários de música por voz: roteamento sem colisão e gravação que preserva o gosto."""

from __future__ import annotations

import os
import stat
import tomllib
from datetime import UTC, datetime
from pathlib import Path

import pytest

from magi.common.contracts import (
    ActionRequest,
    Intent,
    IntentId,
    RouteKind,
    TurnContext,
    WakeSource,
)
from magi.core import actions, i18n
from magi.core.actions.falas import (
    SAY_GOSTO_FALHOU,
    SAY_MUSICA_DESLIGADA,
    SAY_MUSICA_LIGADA,
    FalasActions,
    GostoInvalido,
    definir_musica,
    gravar_musica,
    handlers,
)
from magi.core.router import LocalRouter, load_intents

DESLIGA = IntentId.FALAS_MUSICA_DESLIGA.value
LIGA = IntentId.FALAS_MUSICA_LIGA.value

#: Formato do arquivo real do Pedro: comentário ao lado da chave, seções antes e depois.
GOSTO = """\
# Meu gosto, por cima do do Conselho.

[artistas]
"Ado" = 2  # rival

[falas]
musica = true   # false: sem comentários de música (o rosto continua reagindo)
geral = true    # false: sem nenhuma fala em texto

[reacoes]
desligadas = [
    "fone_repouso",  # incomoda
]
"""


@pytest.fixture(scope="module")
def router() -> LocalRouter:
    return LocalRouter()


@pytest.mark.parametrize(
    "frase",
    [
        "Condessa, sem comentário de música",
        "sem comentários de música",
        "chega de comentário de música",
        "chega de comentar música",
        "para de comentar música",
        "para de comentar as músicas",
        "não comenta música",
        "não comenta mais música",
        "desliga os comentários de música",
        "tira os comentários de música",
    ],
)
def test_frases_de_desligar(router: LocalRouter, frase: str) -> None:
    res = router.route(frase)
    assert res.kind is RouteKind.LOCAL and res.intent is not None and res.intent.id == DESLIGA


@pytest.mark.parametrize(
    "frase",
    [
        "Condessa, pode comentar música de novo",
        "pode comentar as músicas de novo",
        "comenta música de novo",
        "volta a comentar música",
        "pode voltar a comentar música",
        "liga os comentários de música",
        "religa os comentários de música",
        "volta os comentários de música",
        "com comentário de música",
    ],
)
def test_frases_de_religar(router: LocalRouter, frase: str) -> None:
    res = router.route(frase)
    assert res.kind is RouteKind.LOCAL and res.intent is not None and res.intent.id == LIGA


@pytest.mark.parametrize(
    ("frase", "esperado"),
    [
        ("mudo", IntentId.VOLUME_MUTE),
        ("coloca no mudo", IntentId.VOLUME_MUTE),
        ("tira o som", IntentId.VOLUME_MUTE),
        ("silêncio", IntentId.VOLUME_MUTE),
        ("tira do mudo", IntentId.VOLUME_UNMUTE),
        ("volta o som", IntentId.VOLUME_UNMUTE),
        ("coloca música", IntentId.MUSIC_PLAY),
        ("coloca uma música", IntentId.MUSIC_PLAY),
        ("pode tocar música de novo", IntentId.MUSIC_PLAY),
        ("volta a tocar", IntentId.MUSIC_PLAY),
        ("para a música", IntentId.MUSIC_PAUSE),
        ("volta a música", IntentId.MUSIC_PREVIOUS),
    ],
)
def test_mudo_e_musica_seguem_nas_suas_intents(router: LocalRouter, frase: str, esperado: IntentId) -> None:
    res = router.route(frase)
    assert res.kind is RouteKind.LOCAL and res.intent is not None and res.intent.id == esperado.value


@pytest.mark.parametrize(
    "frase",
    [
        "sem música",  # sem "comentário": nem concorre
        "desliga a música",
        "liga a música",
        "tira a música",
        "sem comentário",  # sem "música"
        "para de comentar",
        "volta a comentar",
        "comenta essa música",  # pedido de comentário, não de religar
        "pode comentar essa música",
        "qual o comentário dessa música",
    ],
)
def test_parecidas_nao_mexem_no_gosto(router: LocalRouter, frase: str) -> None:
    res = router.route(frase)
    assert res.intent is None or res.intent.id not in {DESLIGA, LIGA}


def test_as_frases_das_outras_intents_nao_mudam_de_dono() -> None:
    """Toda frase sem slot das outras intents dá o mesmo resultado com e sem as intents novas."""
    specs = load_intents()
    sem = LocalRouter(intents=[s for s in specs if s.id not in {DESLIGA, LIGA}])
    com = LocalRouter(intents=specs)
    bruto = Path(__file__).parents[2] / "magi" / "core" / "intents.yaml"
    frases = [
        ln.split('"')[1]
        for ln in bruto.read_text(encoding="utf-8").splitlines()
        if ln.strip().startswith('- "') and "{" not in ln and "coment" not in ln
    ]
    assert len(frases) > 200
    def dono(r: LocalRouter, frase: str) -> tuple[RouteKind, str | None]:
        res = r.route(frase)
        return res.kind, res.intent.id if res.intent else None

    for frase in frases:
        assert dono(sem, frase) == dono(com, frase), frase


def _secoes_iguais(antes: str, depois: str, valor: bool) -> None:
    a, d = tomllib.loads(antes), tomllib.loads(depois)
    a.setdefault("falas", {})["musica"] = valor
    assert a == d


def test_preserva_o_arquivo_byte_a_byte_menos_o_valor(tmp_path: Path) -> None:
    p = tmp_path / "gosto.toml"
    p.write_text(GOSTO, encoding="utf-8")
    gravar_musica(p, False)
    novo = p.read_text(encoding="utf-8")
    assert novo == GOSTO.replace("musica = true ", "musica = false ")
    _secoes_iguais(GOSTO, novo, False)
    gravar_musica(p, True)
    assert p.read_text(encoding="utf-8") == GOSTO


def test_cria_o_arquivo_e_a_pasta(tmp_path: Path) -> None:
    p = tmp_path / "magi" / "gosto.toml"
    gravar_musica(p, False)
    assert tomllib.loads(p.read_text(encoding="utf-8")) == {"falas": {"musica": False}}


@pytest.mark.parametrize(
    "texto",
    [
        "",
        "# só comentário\n",
        '[artistas]\n"Ado" = 2',  # sem quebra de linha no fim
        "[falas]\n",
        "[falas]  # minhas\ngeral = false\n\n[reacoes]\ndesligadas = []\n",
        "[ falas ]\n  musica = true\n",
        '["falas"]\n"musica" = true\n',
        "[falas.extra]\nx = 1\n",  # subtabela sem a tabela
        "[reacoes]\r\ndesligadas = []\r\n\r\n[falas]\r\nmusica = true # crlf\r\n",
        'nota = """\n[falas]\nmusica = true\n"""\n\n[falas]\nmusica = true\n',
    ],
)
@pytest.mark.parametrize("valor", [True, False])
def test_definir_musica_so_muda_a_chave(texto: str, valor: bool) -> None:
    try:
        novo = definir_musica(texto, valor)
    except GostoInvalido:
        assert '"""' in texto  # a armadilha de string longa recusa em vez de estragar
        return
    _secoes_iguais(texto, novo, valor)
    linhas = set(texto.splitlines())
    assert all(ln in novo for ln in linhas if "musica" not in ln)


def test_ja_no_valor_nao_regrava(tmp_path: Path) -> None:
    p = tmp_path / "gosto.toml"
    p.write_text("[falas]\nmusica = false # assim\n", encoding="utf-8")
    os.utime(p, (1000, 1000))
    gravar_musica(p, False)
    assert p.stat().st_mtime == 1000


@pytest.mark.parametrize(
    "ruim",
    [
        "[falas\nmusica = true\n",  # TOML inválido: o Pedro no meio de uma edição
        "falas = 1\n",  # falas não é tabela
        "falas.geral = true\n",  # chave pontuada: um [falas] novo seria inválido
        '[falas]\nmusica = "sim"\n',  # valor inesperado: duplicaria a chave
        "falas = { geral = true }\n",  # tabela inline
    ],
)
def test_arquivo_estranho_nao_e_tocado(tmp_path: Path, ruim: str) -> None:
    p = tmp_path / "gosto.toml"
    p.write_text(ruim, encoding="utf-8")
    with pytest.raises(GostoInvalido):
        gravar_musica(p, False)
    assert p.read_text(encoding="utf-8") == ruim
    assert [c.name for c in tmp_path.iterdir()] == ["gosto.toml"]  # sem temporário perdido


def test_mantem_permissao_e_link_simbolico(tmp_path: Path) -> None:
    real = tmp_path / "dotfiles" / "gosto.toml"
    real.parent.mkdir()
    real.write_text(GOSTO, encoding="utf-8")
    real.chmod(0o640)
    link = tmp_path / "gosto.toml"
    link.symlink_to(real)
    gravar_musica(link, False)
    assert link.is_symlink()
    assert stat.S_IMODE(real.stat().st_mode) == 0o640
    assert "musica = false" in real.read_text(encoding="utf-8")


def test_gravacao_atomica_falha_sem_estragar(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    p = tmp_path / "gosto.toml"
    p.write_text(GOSTO, encoding="utf-8")

    def falha(*_a: object) -> None:
        raise OSError("disco cheio")

    monkeypatch.setattr(os, "replace", falha)
    with pytest.raises(OSError, match="disco cheio"):
        gravar_musica(p, False)
    assert p.read_text(encoding="utf-8") == GOSTO
    assert [c.name for c in tmp_path.iterdir()] == ["gosto.toml"]


def _req(intent_id: str) -> ActionRequest:
    ctx = TurnContext(satellite="pc", source=WakeSource.PTT, started_at=datetime.now(UTC))
    return ActionRequest(Intent(intent_id), ctx, text="")


async def test_acao_grava_e_confirma(tmp_path: Path) -> None:
    p = tmp_path / "gosto.toml"
    reg = actions.Registry(handlers(p))
    res = await reg.run(_req(DESLIGA))
    assert res.ok and res.speech == SAY_MUSICA_DESLIGADA
    assert tomllib.loads(p.read_text(encoding="utf-8"))["falas"]["musica"] is False
    res = await reg.run(_req(LIGA))
    assert res.ok and res.speech == SAY_MUSICA_LIGADA
    assert tomllib.loads(p.read_text(encoding="utf-8"))["falas"]["musica"] is True


async def test_acao_sem_caminho_usa_a_pasta_do_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MAGI_CONFIG", str(tmp_path / "config.toml"))
    res = await FalasActions().run(_req(DESLIGA))
    assert res.ok
    assert (tmp_path / "condessa-gosto.toml").is_file()


async def test_acao_nao_confirma_o_que_nao_gravou(tmp_path: Path) -> None:
    p = tmp_path / "gosto.toml"
    p.write_text("[falas\n", encoding="utf-8")
    res = await FalasActions(p).run(_req(DESLIGA))
    assert not res.ok and res.speech == SAY_GOSTO_FALHOU
    assert p.read_text(encoding="utf-8") == "[falas\n"


@pytest.mark.parametrize("fala", [SAY_MUSICA_DESLIGADA, SAY_MUSICA_LIGADA, SAY_GOSTO_FALHOU])
def test_falas_tem_ingles(fala: str) -> None:
    i18n.configure("en-gb")
    try:
        assert i18n.tr(fala) != fala
    finally:
        i18n.configure("pt-br")
