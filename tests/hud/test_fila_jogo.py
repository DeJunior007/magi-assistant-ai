"""A fila das trocas de jogo (início calmo, 2026-12-04): abertura + 10 s (o padrão), uma troca por vez."""

from wired.fila_jogo import ESPERA_S, ETAPAS, FilaJogo

JOGO = frozenset({("steam", "1091500")})


def test_espera_padrao_de_10_s():
    assert ESPERA_S == 10.0  # o Pedro achou 15 s muito (2026-12-04)


def test_sem_jogo_tudo_liberado():
    f = FilaJogo()
    assert f.passo(None, 0.0) == frozenset(ETAPAS)


def test_nada_sai_antes_da_abertura_acabar():
    f = FilaJogo()
    assert f.passo(JOGO, 0.0) == frozenset()
    assert f.passo(JOGO, 100.0) == frozenset()  # o HUD ainda abrindo
    f.abertura_acabou(100.0)
    assert f.passo(JOGO, 100.0 + ESPERA_S - 0.1) == frozenset()
    assert f.passo(JOGO, 100.0 + ESPERA_S) == frozenset({"cenario"})


def test_espera_conta_do_jogo_se_ele_vem_depois_da_abertura():
    f = FilaJogo(espera=15.0)
    f.abertura_acabou(2.0)
    assert f.passo(None, 50.0) == frozenset(ETAPAS)
    assert f.passo(JOGO, 60.0) == frozenset()
    assert f.passo(JOGO, 74.9) == frozenset()
    assert f.passo(JOGO, 75.0) == frozenset({"cenario"})


def test_uma_por_vez_com_folga_e_esperando_quem_esta_ocupado():
    f = FilaJogo(espera=15.0, folga={"cenario": 1.0, "roupa": 1.0, "bandeiras": 4.0, "pikachu": 0.0})
    f.abertura_acabou(0.0)
    ocupada = {"roupa": True}
    oc = lambda e: ocupada.get(e, False)  # noqa: E731
    f.passo(JOGO, 0.0, oc)
    assert f.passo(JOGO, 15.0, oc) == {"cenario"}
    assert f.passo(JOGO, 15.5, oc) == {"cenario"}  # folga do cenário
    assert f.passo(JOGO, 16.0, oc) == {"cenario", "roupa"}
    assert f.passo(JOGO, 20.0, oc) == {"cenario", "roupa"}  # a magia da roupa não acabou
    ocupada["roupa"] = False
    assert f.passo(JOGO, 21.0, oc) == {"cenario", "roupa", "bandeiras"}
    assert f.passo(JOGO, 24.0, oc) == {"cenario", "roupa", "bandeiras"}  # desenrolando
    assert f.passo(JOGO, 25.0, oc) == frozenset(ETAPAS)


def test_jogo_novo_recomeca_e_fechar_solta_tudo():
    f = FilaJogo(espera=15.0, folga={e: 0.0 for e in ETAPAS})
    f.abertura_acabou(0.0)
    f.passo(JOGO, 0.0)
    for t in (15.0, 15.1, 15.2, 15.3):
        f.passo(JOGO, t)
    assert f.liberadas() == frozenset(ETAPAS)
    outro = frozenset({("emulador", "Ryujinx")})
    assert f.passo(outro, 20.0) == frozenset()
    assert f.passo(None, 21.0) == frozenset(ETAPAS)
    assert f.passo(outro, 22.0) == frozenset()
    assert f.passo(outro, 37.0) == {"cenario"}


def test_integracao_roupa_e_pikachu_esperam_a_fila():
    """Na WiredUI, com a fila ligada, o acessório e o Pikachu só saem na vez deles."""
    from wired.integration import WiredUI

    class Acess:
        def __init__(self):
            self.visto = []

            class D:
                pendente = False

            class S:
                debounce = D()

            self.seletor = S()

        def atualizar(self, steam, emulacao, mono, avulso=None):
            self.visto.append((steam, emulacao))

    class Emu:
        emulador, pokemon, letsgo = "Ryujinx", True, False

    w = WiredUI(condessa=None)
    w.acessorios = Acess()
    w.fila = FilaJogo(espera=15.0, folga={e: 0.0 for e in ETAPAS})
    steam = None
    e = Emu()
    w.set_jogo(steam, e, mono=0.0)
    w.set_emulacao(e, mono=0.0)
    assert w.acessorios.visto[-1] == (None, None)
    assert w._emulacao is None  # o Pikachu espera
    w.fila.abertura_acabou(0.0)
    for t in (15.0, 15.1, 15.2):
        w.set_jogo(steam, e, mono=t)
        w.set_emulacao(e, mono=t)
    assert w.acessorios.visto[-1] == (None, e)  # a roupa já saiu
    assert w._emulacao is None
    w.set_jogo(steam, e, mono=15.3)
    w.set_emulacao(e, mono=15.3)
    assert w._emulacao is e
    w.set_jogo(None, None, mono=16.0)
    w.set_emulacao(None, mono=16.0)
    assert w.acessorios.visto[-1] == (None, None)
    assert w._emulacao is None
