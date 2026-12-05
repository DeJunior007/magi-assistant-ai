"""M4 do SDD ``condessa-rotinas``: a visita ao PC (sentada), a licença dos pets e o assento, com a folha
``pcsentada`` e o assento sintéticos (nenhum quadro igual a outro: o pior caso para sair com pressa)."""

import json
import os
import random
import shutil
import sys
from collections import Counter
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud"))

from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from wired import assento as mod  # noqa: E402
from wired import condessa_ator as ca  # noqa: E402
from wired import condessa_pontos as cp  # noqa: E402
from wired import rotinas_vida as rv  # noqa: E402
from wired.diretor import Diretor  # noqa: E402
from wired.geometria import PALCO_PIXEL, SANTUARIO  # noqa: E402

#: (quadros, ms no total) por tag: o roteiro da arte da sentada em 2026-12-02
TAGS = {"entrar": (12, 1040), "em-pe": (6, 1360), "sentar": (21, 1560), "sentada": (7, 3000),
        "teclar": (44, 3360), "enter": (22, 1840), "ler": (17, 3080), "queixo": (20, 3080),
        "cocar": (33, 2360), "comemorar": (27, 2240), "bufar": (23, 2640), "espreguicar": (33, 3520),
        "cafe": (40, 3640), "levantar": (15, 1200), "sair": (11, 880)}


def gravar_folha(pasta: Path, tags=TAGS) -> None:
    pasta.mkdir(parents=True)
    n = sum(q for q, _ in tags.values())
    img = QImage(8 * n, 8, QImage.Format.Format_ARGB32_Premultiplied)
    frames, ft = [], []
    p = QPainter(img)
    for nome, (q, ms) in tags.items():
        ft.append({"name": nome, "from": len(frames), "to": len(frames) + q - 1, "direction": "forward"})
        for _ in range(q):
            i = len(frames)
            p.fillRect(8 * i, 0, 8, 8, QColor(i % 256, i // 256, 90))
            frames.append({"frame": {"x": 8 * i, "y": 0, "w": 8, "h": 8}, "duration": round(ms / q),
                           "ref": [4, 8]})
    p.end()
    assert img.save(str(pasta / "pcsentada-sheet.png"))
    meta = {"image": "pcsentada-sheet.png", "frameTags": ft, "magi": {"assento_dx": 6}}
    (pasta / "pcsentada-sheet.json").write_text(json.dumps({"frames": frames, "meta": meta}))


def gravar_assento(pasta: Path, cor: str) -> None:
    pasta.mkdir(parents=True)
    img = QImage(60, 108, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(QColor(cor))
    assert img.save(str(pasta / "atras.png")) and img.save(str(pasta / "frente.png"))
    (pasta / "assento.json").write_text(json.dumps({"pivo": [30, 40], "altura": 65, "apoio_dos_pes": None}))


@pytest.fixture(scope="module")
def folhas(tmp_path_factory):
    """As folhas do repositório mais a ``pcsentada`` sintética."""
    d = tmp_path_factory.mktemp("folhas") / "condessa"
    shutil.copytree(ca.FOLHA_DIR, d, ignore=shutil.ignore_patterns("pcsentada", "assentos"))
    gravar_folha(d / "pcsentada")
    return d / ca.FOLHA_JSON.name


@pytest.fixture
def fora(tmp_path, monkeypatch):
    """Assento padrão sintético e nenhum de jogo; sem pets de fora do repositório."""
    monkeypatch.setenv("MAGI_ACESSORIOS_DIR", str(tmp_path / "fora"))
    monkeypatch.setattr(mod, "PADRAO_DIR", tmp_path / "padrao")
    gravar_assento(tmp_path / "padrao", "#8040c0")
    return tmp_path


class Cena:
    """O ator e os elementos dele com o relógio injetado, sem pintar."""

    def __init__(self, folha, hora=10 * 60, semente=3, geo=SANTUARIO, **kw):
        self.t = 0.0
        self.a = ca.CondessaAtor(folha, relogio=lambda: 0.0, diretor=False, geo=geo, ancora_json=None)
        self.els = self.a.elementos()
        self.d = Diretor(rng=random.Random(semente), rotinas=self.a.rotinas_disponiveis(),
                         hora=lambda: hora, geo=geo, **kw)
        self.a.diretor = self.d
        self.d.atividade = lambda: "acordada"
        self.quadros: list[tuple[float, str, int]] = []
        self.rodar(0.02)  # o 1º tick: o ator se apresenta ao diretor e os relógios começam
        self.d._prox_rotina = self.d._prox_gesto = 1e9

    def rodar(self, s: float, parar=None, dt=0.02) -> bool:
        fim = self.t + s
        while self.t < fim:
            self.a.tick(self.t)
            for e in self.els:
                e.tick(self.t, None)
            c = self.a.player._clipe
            if not self.quadros or self.quadros[-1][1:] != (c.tag, c.pos):
                self.quadros.append((self.t, c.tag, c.pos))
            if parar is not None and parar(self):
                return True
            self.t += dt
        return False

    @property
    def tags(self) -> list[str]:
        out = []
        for _, tag, _ in self.quadros:
            if not out or out[-1] != tag:
                out.append(tag)
        return out


def _sem_salto(c: Cena) -> None:
    """Nada seco: numa tag só se anda de um quadro ao vizinho; tag nova entra e sai pelos extremos."""
    for (_, ta, pa), (_, tb, pb) in zip(c.quadros, c.quadros[1:], strict=False):
        if not tb.startswith(rv.PS) and not ta.startswith(rv.PS):
            continue
        na, nb = (TAGS.get(t.removeprefix(rv.PS), (0, 0))[0] for t in (ta, tb))
        loop = tb in rv.LOOPS_PC
        if ta == tb:
            assert abs(pb - pa) == 1 or loop and {pa, pb} == {0, nb - 1} or pb == 0, (ta, pa, pb)
        elif ta.startswith(rv.PS) and ta not in rv.LOOPS_PC:
            assert pa in (0, na - 1), (ta, pa, tb, pb)  # acabou ou se desfez
        elif tb.startswith(rv.PS) and not loop:
            assert pb == 0, (ta, pa, tb, pb)


# ------------------------------------------------------------------ a visita


def test_visita_inteira(folhas, fora):
    c = Cena(folhas)
    assert c.a.assento is not None and c.a.assento.desloc == 6 and c.a.licenca is not None
    assert c.d.iniciar_rotina("pc")
    fases = []

    def ver(c):
        f = c.a.assento.fase
        if not fases or fases[-1][0] != f:
            fases.append((f, c.a.player.tag, c.a.lugar))
        return c.d.rotina is None and not c.a.ocupado

    assert c.rodar(420, ver)
    assert [f[0] for f in fases] == ["fora", "surgindo", "tcham", "pronto", "sumindo", "fora"]
    assert all(f[1:] == (rv.EM_PE, "teclado") for f in fases[1:5])  # surge e some com ela de pé, ali
    t = c.tags
    ordem = [t.index(rv.PS + x)
             for x in ("entrar", "em-pe", "sentar", "sentada", "teclar", "levantar", "sair")]
    assert ordem == sorted(ordem)
    assert c.a.lugar == "casa"
    acoes = [n.split(":")[1] for _, n in c.d.log_rotinas if n.startswith("pc:")]
    assert 2 <= len(acoes) <= 4 and acoes[0] == "teclar" and len(set(acoes)) == len(acoes)
    ini = [t for t, n in c.d.log_rotinas if n.startswith("pc:")]
    assert all(60 <= b - a <= 195 for a, b in zip(ini, ini[1:], strict=False))
    assert 170 <= c.t <= 400
    _sem_salto(c)


def test_sorteio_da_visita():
    disp = frozenset(rv.PS + t for t in rv.PC_ACOES)
    conta = {}
    for humor in (0, 4):
        n = Counter()
        for i in range(400):
            ctx = rv.Contexto(random.Random(i), {}, "casa", disp, humor=humor, sentada=True)
            v = rv.acoes_da_visita(ctx)
            nomes = [x for x, _ in v]
            assert 2 <= len(v) <= 4 and nomes[0] == "teclar" and len(set(nomes)) == len(nomes)
            assert all(60 <= s <= 180 for _, s in v) and sum(s for _, s in v) <= 360
            n.update(nomes)
        conta[humor] = n
    assert conta[0]["comemorar"] == 0 == conta[4]["bufar"] and conta[0]["bufar"] and conta[4]["comemorar"]
    so = rv.Contexto(random.Random(1), {}, "casa", frozenset({rv.PS + "teclar"}), sentada=True)
    assert [x for x, _ in rv.acoes_da_visita(so)] == ["teclar"]  # (R14) as que não têm folha saem


def test_sem_folha_ou_sem_assento_vale_o_terminal(folhas, fora, monkeypatch):
    sem_folha = Cena(ca.FOLHA_JSON) if not (ca.FOLHA_DIR / "pcsentada").exists() else None
    monkeypatch.setattr(mod, "PADRAO_DIR", fora / "nada")
    sem_assento = Cena(folhas)
    if sem_folha is not None:
        assert sem_folha.a.assento is None and "pcsentada" not in sem_folha.d.rotinas
    for c in (sem_folha, sem_assento):
        if c is not None:
            c.rodar(0.1)
            assert c.d._rotina_pc()[0] == ("ir", "terminal")


def test_palco_antigo_nao_senta(folhas, fora):
    c = Cena(folhas, geo=PALCO_PIXEL)
    assert c.a.assento is None
    c.rodar(0.1)
    assert c.d._rotina_pc()[0] == ("ir", "pc") and c.d._preparar([("ir", "pc")]) == [("ir", "pc")]


def test_atividade_pc(folhas, fora):
    a = Cena(folhas).a
    for tag, quer in ((rv.SENTADA, "repouso"), ("pcsentada:teclar", "teclando"), ("pcsentada:enter", "enter"),
                      ("pcsentada:ler", "lendo"), ("pcsentada:bufar", "bufa"), ("pcsentada:sentar", None),
                      ("pcsentada:comemorar", "comemora"), ("costas2:digitando", "teclando"), ("idle", None)):
        a.player.tocar(tag, 0.0)
        assert a.atividade_pc == quer


# ------------------------------------------------------------------ interrupção (R6)


def _no_quadro(c: Cena, tag: str, pos: int) -> None:
    """Ela no ``teclado``, no quadro ``pos`` da ``tag``, com a visita em curso."""
    a, d = c.a, c.d
    nome = rv.PS + tag
    regra = a.player.regras.get(nome)
    dest = next(iter(regra.de.values())) if regra else nome
    a._x, a._piso = SANTUARIO.pontos["teclado"]
    a.player.limpar_fila()
    a.player.tocar(nome, c.t * 1000, loop=regra is None, pos=pos, destino=dest)
    d._iniciado, d._prox_rotina, d._prox_gesto, d._prox_piscada = True, 1e9, 1e9, 1e9
    d.estado("sleeping")
    d._rotina_nome, d._rotina, d._passo_ini = "pc", [("ate", 1e9)], None
    d._acao_ini, d.loop, d._guarda_ate = c.t, dest, c.t
    s = a.assento
    s.pedir(True)
    s.arte, s._pos, s.sentada = mod.procurar(None), mod.FORMA_S, nome in ca.NO_ASSENTO
    s._faiscas, s._tcham = [], None
    c.quadros.clear()


@pytest.mark.parametrize("tag", list(TAGS))
def test_fala_em_cada_quadro_chega_ao_idle_em_3_s(folhas, fora, tag):
    c = Cena(folhas)
    pior = 0.0
    for pos in range(TAGS[tag][0]):
        _no_quadro(c, tag, pos)
        t0 = c.t
        c.d.estado("speaking")
        c.d.fala(True)
        assert c.rodar(6, lambda c: c.a.player.tag == "idle", dt=0.01), (tag, pos, c.tags)
        pior = max(pior, c.t - t0)
        assert c.t - t0 <= 3.0, (tag, pos, c.t - t0, c.tags)
        assert not c.a.assento.sentada and not c.a.assento._querido
        _sem_salto(c)
        c.d.fala(False)
    print(tag, round(pior, 2))


def test_interrupcao_na_visita_de_verdade(folhas, fora):
    """A fala em momentos sorteados da visita: o assento some sozinho e ela volta para casa depois."""
    for semente in range(8):
        c = Cena(folhas, semente=semente)
        c.d.iniciar_rotina("pc")
        assert c.rodar(60, lambda c: c.a.player.tag == rv.EM_PE)
        c.rodar(random.Random(semente).uniform(0, 40))
        t0 = c.t
        c.d.estado("speaking")
        c.d.fala(True)
        assert c.rodar(3.0, lambda c: c.a.player.tag == "idle", dt=0.01), (semente, c.t - t0)
        c.rodar(4)
        assert c.a.assento.fase == "fora" and c.a.lugar == "teclado"
        c.d.fala(False)
        c.d.estado("sleeping")
        c.d._prox_rotina = c.t + 5
        assert c.rodar(60, lambda c: c.a.lugar == "casa")
        _sem_salto(c)


def test_cochilo_na_visita_acaba_no_repouso(folhas, fora):
    c = Cena(folhas)
    c.d.iniciar_rotina("pc")
    assert c.rodar(60, lambda c: c.a.player.tag == "pcsentada:teclar")
    c.rodar(1)
    c.quadros.clear()
    c.d.atividade = lambda: "cochilando"
    assert c.rodar(25, lambda c: c.a.lugar == "casa")
    assert c.tags[:3] == ["pcsentada:teclar", rv.SENTADA, "pcsentada:levantar"]


# ------------------------------------------------------------------ o assento do jogo (R8, R9)


def test_troca_de_jogo_com_ela_sentada_troca_embaixo_dela(folhas, fora):
    """R9 (o Pedro, 2026-12-03): ela não levanta; a cadeira troca embaixo dela e a visita segue."""
    gravar_assento(fora / "fora" / "jogo-a" / "assento", "#d01010")
    c = Cena(folhas)
    c.d.iniciar_rotina("pc")
    assert c.rodar(60, lambda c: c.a.player.tag == "pcsentada:teclar")
    c.quadros.clear()
    c.a.trocar_acessorio("jogo-a", None, c.t)
    assert c.rodar(0.1, lambda c: c.a.assento.fase == "trocando")
    assert c.rodar(3.0, lambda c: c.a.assento.pronto)
    assert c.a.assento.arte.id == "jogo-a" and c.a.assento.sentada
    assert all(t in ca.NO_ASSENTO for t in c.tags), c.tags     # sentada o tempo todo
    assert c.d.rotina == "pc"


def test_nao_senta_sem_o_assento_pronto(folhas, fora):
    c = Cena(folhas)
    c.a.player.tocar(rv.EM_PE, 0.0)
    c.a.aplicar([("tocar", "pcsentada:sentar", False), ("loop", rv.SENTADA)])
    assert c.a.player.fila == () and c.a.player.loop_final == rv.EM_PE


# ------------------------------------------------------------------ a licença dos pets (R12)


class LicencaFalsa:
    ESPERA_S = 8.0

    def __init__(self, livra_em):
        self.livra_em, self.pedidos, self.canceladas, self.t = livra_em, [], 0, 0.0

    def pedir(self, ponto):
        self.pedidos.append(ponto)
        return self.livre(ponto)

    def livre(self, ponto):
        return self.t >= self.livra_em

    def cancelar(self):
        self.canceladas += 1


def _com_licenca_falsa(folhas, livra_em):
    c = Cena(folhas)
    lic = c.a.licenca = LicencaFalsa(livra_em)

    def ver(c):
        lic.t = c.t
        return False

    return c, lic, ver


def test_licenca_espera_e_vai_na_ida_e_na_volta(folhas, fora):
    c, lic, ver = _com_licenca_falsa(folhas, 3.0)
    c.d.iniciar_rotina("pc")
    c.rodar(2.9, ver)
    assert c.a.lugar == "casa" and not c.a.andando and lic.pedidos == ["teclado"]
    c.rodar(1.0, ver)
    assert c.a.andando and lic.canceladas == 0
    c.rodar(420, lambda c: ver(c) or c.d.rotina is None)
    assert lic.pedidos == ["teclado", "casa"] and lic.canceladas == 0 and c.a.lugar == "casa"


def test_licenca_negada_cancela_em_8_s_e_sorteia_outra(folhas, fora):
    c, lic, ver = _com_licenca_falsa(folhas, 1e9)
    c.d.iniciar_rotina("pc")
    assert c.rodar(9, lambda c: ver(c) or c.d.rotina is None)
    assert 7.9 <= c.t <= 8.5 and lic.canceladas == 1 and c.a.lugar == "casa"
    assert c.d._prox_rotina - c.t <= rv.VOLTA_RITMO_S[1]


def test_fala_na_espera_cancela_a_licenca(folhas, fora):
    c, lic, ver = _com_licenca_falsa(folhas, 1e9)
    c.d.iniciar_rotina("pc")
    c.rodar(1, ver)
    c.d.estado("speaking")
    c.rodar(0.1, ver)
    assert lic.canceladas == 1 and c.d.rotina is None


def test_volta_negada_tenta_de_novo(folhas, fora):
    c, lic, ver = _com_licenca_falsa(folhas, 1e9)
    c.a._x, c.a._piso = SANTUARIO.pontos["teclado"]
    c.d.iniciar_rotina("voltar")
    assert c.rodar(9, lambda c: ver(c) or c.d.rotina is None) and c.a.lugar == "teclado"
    lic.livra_em = 0.0
    assert c.rodar(30, lambda c: ver(c) or c.a.lugar == "casa")


def test_gata_de_verdade_sai_antes(folhas, fora):
    c = Cena(folhas)
    gata = next(e for e in c.els if isinstance(e, cp.Gata))
    c.rodar(2)
    assert not c.a.licenca.livre("teclado")  # da casa, a gata fica onde a cadeira vai surgir
    c.d.iniciar_rotina("pc")
    assert c.rodar(60, lambda c: c.a.lugar == "teclado")
    assert c.a.licenca.livre("teclado") and gata.x > c.a._x
