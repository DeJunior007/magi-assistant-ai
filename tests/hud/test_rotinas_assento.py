"""B1 do SDD condessa-rotinas: o assento (``wired/assento.py``), com arte sintética."""

from __future__ import annotations

import dataclasses
import json

import pytest
from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QImage, QPainter
from wired import assento as mod
from wired import condessa_ator as ca
from wired import condessa_pontos as cp
from wired import geometria as g
from wired import santuario_pontos as sp

QHD = 2560 / 1920
DT = 1 / 30
PIVO = (30, 40)   # imagem 60×108: tampo em y 40, o chão 65 px abaixo
GEO = dataclasses.replace(g.SANTUARIO, pontos={**g.SANTUARIO.pontos, "teclado": (sp.base(1596), "baixo")})


def gravar(pasta, cor="#8040c0", frente=True, **json_extra):
    """Um assento sintético: tampo, coluna e (opcional) um encosto no alto."""
    pasta.mkdir(parents=True)
    for nome, caixas in (("atras", [(1, 38, 58, 8), (26, 46, 8, 59)]), ("frente", [(12, 2, 36, 30)])):
        if nome == "frente" and not frente:
            continue
        img = QImage(60, 108, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        for c in caixas:
            p.fillRect(*c, QColor(cor))
        p.end()
        assert img.save(str(pasta / f"{nome}.png"))
    d = {"pivo": PIVO, "altura": 65, "apoio_dos_pes": [44, 90], **json_extra}
    (pasta / "assento.json").write_text(json.dumps(d))


@pytest.fixture
def fora(tmp_path, monkeypatch):
    """``$MAGI_ACESSORIOS_DIR`` vazio e nenhum padrão."""
    monkeypatch.setenv("MAGI_ACESSORIOS_DIR", str(tmp_path / "fora"))
    monkeypatch.setattr(mod, "PADRAO_DIR", tmp_path / "padrao")
    return tmp_path


@pytest.fixture
def padrao(fora):
    gravar(fora / "padrao")
    return fora


@pytest.fixture
def ator():
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=GEO)
    a._escala, a._origem = QHD, (0.0, 0.0)
    return a


class Cena:
    """O laço do palco: tick das duas camadas e repintura **só** do que elas pedem."""

    def __init__(self, ator):
        self.a = mod.criar(ator, semente=1)
        self.t = 100.0
        self.img = self._vazia()

    @staticmethod
    def _vazia():
        img = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(QColor("#000000"))
        return img

    def _pintar(self, img, area=None):
        p = QPainter(img)
        if area is not None:
            p.setClipRect(area)
            p.fillRect(area, QColor("#000000"))
        p.scale(QHD, QHD)
        for c in self.a.camadas:
            c.paint(p, self.t, None)
        p.end()

    def andar(self, s, pintar=False):
        for _ in range(round(s / DT)):
            self.t += DT
            sujos = []
            for c in self.a.camadas:
                mudou, prazo = c.tick(self.t, None)
                assert prazo > self.t
                if mudou:
                    sujos += c.rects()
            if pintar:
                for r in sujos:
                    self._pintar(self.img, QRect(round(r.x() * QHD), round(r.y() * QHD),
                                                 round(r.width() * QHD), round(r.height() * QHD)))

    def ate(self, fase, limite=6.0):
        t0 = self.t
        while self.a.fase != fase:
            self.andar(DT)
            assert self.t - t0 < limite, (self.a.fase, fase)
        return self.t - t0

    def inteira(self):
        img = self._vazia()
        self._pintar(img)
        return img


def test_surge_em_2_a_3_s_com_tcham_e_some_animado(ator, padrao):
    c = Cena(ator)
    assert c.a.fase == "fora" and c.a.camadas[0].rects() == []
    assert c.a.pedir(True)
    fases, niveis = [], []
    t0 = c.t
    while not c.a.pronto:
        c.andar(DT)
        fases.append(c.a.fase)
        niveis.append(c.a.nivel())
        assert c.t - t0 < 4
    assert 2.0 <= c.t - t0 <= 3.0
    assert [f for i, f in enumerate(fases) if f != fases[i - 1]] in (["fora", "surgindo", "tcham", "pronto"],
                                                                    ["surgindo", "tcham", "pronto"])
    assert niveis == sorted(niveis) and niveis[-1] == 64
    assert max(b - a for a, b in zip(niveis, niveis[1:], strict=False)) <= 3   # nada seco
    c.a.pedir(False)
    c.andar(DT)
    assert c.a.fase == "sumindo"
    assert 1.8 <= c.ate("fora") <= 2.2
    c.andar(1.0)
    assert not c.a._vivo and c.a.camadas[1].rects() == []


def test_tampo_a_65_px_do_chao_no_ponto(ator, padrao):
    c = Cena(ator)
    c.a.pedir(True)
    c.andar(4)
    img = c.inteira()
    k = ator.escala_inteira(QHD)
    assert k == 1
    chao = sp.PISO_BAIXO
    cor = QColor("#8040c0")
    assert img.pixelColor(1596, chao - 65) == cor              # o pivo
    assert img.pixelColor(1596 - 29, chao - 65) == cor         # a ponta esquerda do tampo
    assert img.pixelColor(1596 - 31, chao - 65) == QColor("#000000")
    assert img.pixelColor(1596, chao - 1) == cor               # o pé no chão
    assert img.pixelColor(1596, chao) == QColor("#000000")
    assert c.a.apoio_dos_pes() == (14, -15)                    # 15 px acima do chão


def test_interromper_volta_do_ponto_em_que_esta(ator, padrao):
    c = Cena(ator)
    c.a.pedir(True)
    c.andar(1.2)
    n = c.a.nivel()
    assert 20 < n < 50
    c.a.pedir(False)
    c.andar(DT)
    assert c.a.fase == "sumindo" and 0 <= n - c.a.nivel() <= 3
    c.andar(0.3)
    m = c.a.nivel()
    assert 0 < m < n
    c.a.pedir(True)
    c.andar(DT)
    assert c.a.fase == "surgindo" and 0 <= c.a.nivel() - m <= 3
    c.ate("tcham")


def test_pausa_longa_do_hud_nao_pula_a_magia(ator, padrao):
    c = Cena(ator)
    c.a.pedir(True)
    c.andar(4)
    c.t += 600                 # parado: o palco pode ficar sem tick
    c.a.pedir(False)
    c.andar(DT)
    assert c.a.nivel() == 64 and c.a.fase == "sumindo"


def _opacos(img):
    return 0 if img is None else sum(img.pixelColor(x, y).alpha() > 0
                                     for x in range(img.width()) for y in range(img.height()))


def _cobertos(img, caixa):
    """Os pixels pintados (não pretos) dentro de ``caixa`` (x0, y0, x1, y1), na tela."""
    return {(x, y) for x in range(caixa[0], caixa[2]) for y in range(caixa[1], caixa[3])
            if img.pixelColor(x, y) != QColor("#000000")}


TAMPO = (1596 - 29, sp.PISO_BAIXO - 65 - 2, 1596 + 29, sp.PISO_BAIXO - 65 + 6)   # o tampo nos dois assentos


def test_troca_de_jogo_sentada_troca_embaixo_dela(ator, padrao):
    """R9 (o Pedro, 2026-12-03): ela não levanta; o velho sai e o novo entra embaixo dela, sem buraco, com
    o "tcham", em 2 a 3 s."""
    gravar(padrao / "fora" / "jogo-a" / "assento", cor="#ff0000", frente=False)
    c = Cena(ator)
    assert not c.a.sentar()    # nada pronto: não senta
    c.a.pedir(True)
    c.andar(4)
    cheio = _cobertos(c.inteira(), TAMPO)
    assert c.a.sentar()
    c.a.definir_jogo("jogo-a")
    c.andar(DT)
    assert c.a.fase == "trocando" and c.a.sentada and c.a.velha.id is None and c.a.arte.id == "jogo-a"
    t0, fases, niveis, vermelhos = c.t, [], [], []
    while c.a.fase != "pronto":
        img = c.inteira()
        assert _cobertos(img, TAMPO) >= cheio, c.a.fase   # nunca fica vazio embaixo dela
        fases.append(c.a.fase)
        niveis.append((c.a.nivel(), c.a.nivel_velha()))
        vermelhos.append((_opacos(c.a.imagem("atras")), _opacos(c.a.imagem_velha("atras"))))
        c.andar(DT)
        assert c.t - t0 < 4
    assert 2.0 <= c.t - t0 + DT <= 3.0
    assert [f for i, f in enumerate(fases) if i == 0 or f != fases[i - 1]] == ["trocando", "tcham"]
    novos = [n for n, _ in niveis]
    assert novos == sorted(novos) and novos[-1] == 64
    assert max(b - a for a, b in zip(novos, novos[1:], strict=False)) <= 3   # nada seco
    na_troca = [i for i, f in enumerate(fases) if f == "trocando"]
    assert all(sum(niveis[i]) == 64 for i in na_troca)            # cada pixel que sai dá lugar a um do novo
    novo, velho = zip(*(vermelhos[i] for i in na_troca), strict=True)   # o novo toma o lugar aos poucos
    assert list(novo) == sorted(novo) and list(velho) == sorted(velho, reverse=True)
    assert novo[0] == 0 and velho[-1] == 0 and novo[-1] == _opacos(c.a.arte.atras) > 0
    assert c.a.sentada
    assert c.inteira().pixelColor(1596, sp.PISO_BAIXO - 65) == QColor("#ff0000")
    c.andar(1)
    assert c.a.velha is None and not c.a._vivo


def test_troca_de_pe_ao_lado_tambem_e_embaixo(ator, padrao):
    """De pé, com o assento inteiro e pedido (antes de sentar ou logo depois de levantar), é a mesma troca."""
    gravar(padrao / "fora" / "jogo-a" / "assento", cor="#ff0000")
    c = Cena(ator)
    c.a.pedir(True)
    c.andar(4)
    c.a.definir_jogo("jogo-a")
    c.andar(DT)
    assert c.a.fase == "trocando" and c.a.sentar()   # no meio da troca ela pode sentar: nunca está vazio
    c.ate("pronto")
    assert c.a.arte.id == "jogo-a" and c.a.sentada


def test_troca_no_meio_espera_a_outra_acabar(ator, padrao):
    """Uma troca nova no meio da troca: esta termina (com o "tcham") e a próxima vem logo depois."""
    gravar(padrao / "fora" / "jogo-a" / "assento", cor="#ff0000")
    gravar(padrao / "fora" / "jogo-b" / "assento", cor="#00ff00")
    c = Cena(ator)
    c.a.pedir(True)
    c.andar(4)
    c.a.sentar()
    c.a.definir_jogo("jogo-a")
    c.andar(0.8)
    c.a.definir_jogo("jogo-b")
    c.andar(DT)
    assert c.a.fase == "trocando" and c.a.arte.id == "jogo-a"
    c.ate("tcham")
    c.ate("trocando")
    assert c.a.velha.id == "jogo-a" and c.a.arte.id == "jogo-b"
    c.a.definir_jogo(None)          # e volta: a de agora termina e o padrão vem depois
    c.ate("tcham")
    assert c.a.arte.id == "jogo-b"
    assert c.ate("trocando", limite=1.0) > 0.6
    assert c.a.arte.id is None
    c.ate("pronto")
    assert c.a.sentada


def test_levantar_no_meio_da_troca_termina_e_some(ator, padrao):
    gravar(padrao / "fora" / "jogo-a" / "assento", cor="#ff0000")
    c = Cena(ator)
    c.a.pedir(True)
    c.andar(4)
    c.a.sentar()
    c.a.pedir(False)              # o fim da visita: guardado enquanto ela está sentada
    c.a.definir_jogo("jogo-a")
    c.andar(0.5)
    c.a.levantar()
    c.andar(DT)
    assert c.a.fase == "trocando"
    c.ate("sumindo")
    assert c.a.arte.id == "jogo-a"
    c.ate("fora")


def test_troca_surgindo_ainda_volta_a_zero(ator, padrao):
    """Com o assento ainda surgindo (ela nunca está em cima), vale o de antes: some e o novo surge."""
    gravar(padrao / "fora" / "jogo-a" / "assento", cor="#ff0000")
    c = Cena(ator)
    c.a.pedir(True)
    c.andar(1.0)
    c.a.definir_jogo("jogo-a")
    c.andar(DT)
    assert c.a.fase == "sumindo"
    c.ate("fora")
    c.ate("pronto")
    assert c.a.arte.id == "jogo-a"


def test_sombra_troca_na_metade(ator, padrao):
    gravar(padrao / "fora" / "jogo-a" / "assento", cor="#ff0000")
    c = Cena(ator)
    c.a.pedir(True)
    c.andar(4)
    velho = c.a.arte
    c.a.sentar()
    c.a.definir_jogo("jogo-a")
    c.andar(0.5)
    assert c.a.arte_sombra is velho
    c.andar(1.0)
    assert c.a.arte_sombra is c.a.arte and c.a.arte.id == "jogo-a"


def test_levantar_com_sumir_pedido_some(ator, padrao):
    c = Cena(ator)
    c.a.pedir(True)
    c.andar(4)
    c.a.sentar()
    c.a.pedir(False)
    c.andar(1)
    assert c.a.fase == "pronto"
    c.a.levantar()
    c.andar(1)
    assert c.a.fase == "sumindo"


def test_jogo_sem_assento_usa_o_padrao_sem_trocar(ator, padrao):
    c = Cena(ator)
    c.a.pedir(True)
    c.andar(4)
    c.a.definir_jogo("rdr2")
    c.andar(1)
    assert c.a.pronto and mod.disponivel("rdr2") and mod.procurar("rdr2").id is None


def test_sem_arte_a_pose_sai_do_sorteio(ator, fora):
    a = mod.criar(ator)
    assert not mod.disponivel() and not mod.disponivel("lego")
    assert a.pedir(True) is False
    for c in a.camadas:
        assert c.tick(1.0, None) == (False, 2.0) and c.rects() == []
    gravar(fora / "fora" / "witcher" / "assento")
    assert mod.disponivel("witcher") and not mod.disponivel()


@pytest.mark.parametrize("extra", [{"altura": 60}, {"pivo": [200, 5]}, {"pivo": None}, {"apoio_dos_pes": 3}])
def test_fora_do_contrato_cai_no_padrao(padrao, extra):
    gravar(padrao / "fora" / "lego" / "assento", **extra)
    assert mod.procurar("lego") is mod.procurar(None) is not None


def test_frente_de_outro_tamanho_e_json_quebrado_caem_no_padrao(padrao):
    gravar(padrao / "fora" / "lego" / "assento")
    QImage(10, 10, QImage.Format.Format_ARGB32).save(str(padrao / "fora" / "lego" / "assento" / "frente.png"))
    gravar(padrao / "fora" / "rdr2" / "assento")
    (padrao / "fora" / "rdr2" / "assento" / "assento.json").write_text("{")
    assert mod.procurar("lego").id is None and mod.procurar("rdr2").id is None


def test_sem_recolor(ator, padrao):
    """R8: nenhum pixel do assento muda com o visual ligado."""
    c = Cena(ator)
    c.a.pedir(True)
    c.andar(4)
    antes = c.inteira()

    def tudo_verde(img):
        out = img.copy()
        out.fill(QColor("#00ff00"))
        return out

    ator.definir_visual(tudo_verde)
    assert ator.imagem_atual().pixelColor(5, 5) == QColor("#00ff00")
    assert c.inteira() == antes


def test_encosto_na_frente_dela_e_tampo_atras(ator, padrao):
    c = Cena(ator)
    c.a.pedir(True)
    c.andar(4)
    atras, frente = c.a.camadas
    assert (atras.camada, frente.camada) == ("frente", "cima")   # antes e depois dela no palco
    ator._x, ator._piso = GEO.pontos["teclado"]
    img = Cena._vazia()
    p = QPainter(img)
    p.scale(QHD, QHD)
    atras.paint(p, c.t, None)
    ator.paint(p, c.t)
    sem_encosto = img.copy()
    frente.paint(p, c.t, None)
    p.end()
    y = sp.PISO_BAIXO - 65 - 25
    assert img.pixelColor(1596, y) == QColor("#8040c0") != sem_encosto.pixelColor(1596, y)
    assert img.pixelColor(1596, sp.PISO_BAIXO - 65) != QColor("#8040c0")   # o corpo tampa o tampo


def test_repintura_parcial_nao_deixa_rastro(ator, padrao):
    """Só com os retângulos pedidos, a tela fica igual à pintada inteira, em toda a vida dele (com troca)."""
    gravar(padrao / "fora" / "lego" / "assento", cor="#ff0000", frente=False)
    c = Cena(ator)
    for pedido, s in ((lambda: c.a.pedir(True), 1.3), (lambda: c.a.pedir(False), 0.4),
                      (lambda: c.a.pedir(True), 1.4), (lambda: c.a.definir_jogo("lego"), 6.0),
                      (lambda: c.a.sentar(), 0.2), (lambda: c.a.definir_jogo(None), 1.0),
                      (lambda: c.a.definir_jogo("lego"), 4.0), (c.a.levantar, 0.1),
                      (lambda: c.a.pedir(False), 3.5)):
        pedido()
        for _ in range(round(s / 0.1)):
            c.andar(0.1, pintar=True)
            assert c.img == c.inteira(), c.a.fase
    assert c.img == Cena._vazia()


def test_inserir_depois_dos_pets_e_antes_do_braseiro(ator, padrao):
    els = list(ator.elementos())
    n = len(els)
    a = mod.criar(ator)
    mod.inserir(els, a)
    i = els.index(a.camadas[0])
    assert len(els) == n + 2 and els[i + 1] is a.camadas[1]
    br = next(j for j, e in enumerate(els) if isinstance(e, cp.Braseiro))
    gata = next(j for j, e in enumerate(els) if isinstance(e, cp.Gata))
    assert gata < i and i + 1 < br
    mod.inserir(els, None)
    assert len(els) == n + 2


def test_sem_o_ponto_nao_ha_assento(ator):
    assert mod.criar(ator, ponto="nao-existe") is None


def test_o_padrao_do_repo_cumpre_o_contrato():
    """A cadeira de gato (B2): abre, tem o encosto na frente e só pixel duro, sem um em cima do outro."""
    arte = mod.carregar(mod.PADRAO_DIR)
    assert arte is not None and arte.frente is not None and arte.apoio is not None
    alfas = {(arte.atras.pixelColor(x, y).alpha(), arte.frente.pixelColor(x, y).alpha())
             for x in range(arte.atras.width()) for y in range(arte.atras.height())}
    assert alfas == {(0, 0), (255, 0), (0, 255)}
    assert arte.opaco[3] <= mod.ALTURA_TAMPO + 30   # os pés da cadeira ficam nas tábuas, antes da beira
