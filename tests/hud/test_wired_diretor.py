"""Diretor de comportamento da Condessa do palco (``wired/diretor.py``): prioridades, piscada, gestos,
sono, fala/bocas, nada por cima do ator ocupado e determinismo com semente fixa."""

import random
from functools import partial

import pytest
from wired.diretor import ESTADOS, Diretor, nivel_boca

# durações (s) das tags na folha condessa-sheet.json
DUR = {"piscada": 0.64, "virar": 0.26, "desvirar": 0.26, "adormecer": 2.8, "acordar": 1.52,
       "pulinho": 1.24, **{t: 2.76 for t in ("happy", "confused", "alert", "thinking", "listening",
                                            "acenar", "orgulhosa", "emburrada")}}
DT = 0.05


class AtorFalso:
    """Faz o papel do ator: fica ocupado pela duração da tag e reclama de pedido por cima."""

    def __init__(self):
        self.loop = "idle"
        self.fim = float("-inf")
        self.boca: int | None = None
        self.log: list[tuple[float, tuple]] = []

    def ocupado(self, t):
        return t < self.fim

    @property
    def cabeca(self):
        return "virada" if self.loop == "idle-virada" else "frente"

    def passo(self, d, t):
        """Um tick: pede ao diretor e aplica (o ator real aplica na hora, como aqui)."""
        pedidos = d.tick(t, ocupado=self.ocupado(t), cabeca=self.cabeca)
        if pedidos:
            assert not self.ocupado(t), f"{pedidos} com o ator ocupado em t={t:.2f}"
        tocar = [p for p in pedidos if p[0] == "tocar"]
        assert len(tocar) <= 1, pedidos  # um one-shot por vez
        if tocar and tocar[0][1] in ("virar", "desvirar", "adormecer", "acordar"):
            assert pedidos[pedidos.index(tocar[0]) + 1][0] == "loop", pedidos  # transição + destino
        for p in pedidos:
            if p[0] == "tocar":
                self.fim = t + DUR[p[1]]
            elif p[0] == "loop":
                self.loop = p[1]
            elif p[0] == "boca":
                assert 0 <= p[1] <= 4
                self.boca = p[1]
            elif p[0] == "boca_fim":
                assert self.boca is not None
                self.boca = None
            self.log.append((t, p))
        return pedidos


def rodar(d, ator, t0, t1, eventos=None):
    """Roda de ``t0`` a ``t1`` em passos de ``DT``; ``eventos[t] = fn(d)`` antes do tick."""
    eventos = dict(eventos or {})
    n0, n1 = round(t0 / DT), round(t1 / DT)
    for n in range(n0, n1):
        t = round(n * DT, 6)
        for te in [te for te in eventos if te <= t]:
            eventos.pop(te)(d)
        ator.passo(d, t)


def tocadas(ator, tag=None):
    return [(t, p[1]) for t, p in ator.log if p[0] == "tocar" and (tag is None or p[1] == tag)]


def novo(seed=1, **kw):
    kw.setdefault("dormir_apos", None)
    return Diretor(rng=random.Random(seed), **kw), AtorFalso()


# ---------------------------------------------------------------- boca


@pytest.mark.parametrize("v,n", [(0.0, 0), (0.099, 0), (0.1, 1), (0.29, 1), (0.3, 2), (0.549, 2),
                                 (0.55, 3), (0.79, 3), (0.8, 4), (1.0, 4)])
def test_nivel_boca(v, n):
    assert nivel_boca(v) == n


def test_fala_manda_boca_so_quando_muda_e_boca_fim_no_fim():
    d, a = novo(gesto=(1e9, 1e9), piscada=(1e9, 1e9))
    a.passo(d, 0.0)
    d.fala(True)
    seq = [0.0, 0.05, 0.2, 0.25, 0.6, 0.9, 0.85, 0.4]
    saidas = []
    for i, v in enumerate(seq):
        d.boca(v)
        saidas += a.passo(d, 1.0 + i * DT)
    assert saidas == [("boca", 0), ("boca", 1), ("boca", 3), ("boca", 4), ("boca", 2)]
    d.fala(False)
    assert a.passo(d, 2.0) == [("boca_fim",)]
    assert a.passo(d, 2.05) == []


def test_boca_fora_da_fala_nao_vira_pedido():
    d, a = novo(gesto=(1e9, 1e9), piscada=(1e9, 1e9))
    d.boca(0.9)
    assert a.passo(d, 0.0) == []


def test_fala_ganha_de_gesto_piscada_e_expressao():
    d, a = novo(gesto=(1.0, 1.0), piscada=(0.5, 0.5))
    a.passo(d, 0.0)
    d.fala(True)
    d.estado("happy")  # chega junto com a fala: a fala ganha
    rodar(d, a, 0.05, 30.0, {t / 10: (lambda d, v=(t % 10) / 10: d.boca(v)) for t in range(1, 300)})
    assert tocadas(a) == []
    assert any(p[0] == "boca" for _, p in a.log)


def test_fala_dormindo_acorda_antes_da_boca():
    d, a = novo(dormir_apos=0.0)
    a.passo(d, 0.0)
    assert tocadas(a) == [(0.0, "adormecer")]
    rodar(d, a, 0.05, 5.0)
    d.fala(True)
    d.boca(0.5)
    rodar(d, a, 5.0, 8.0)
    t_acordar = tocadas(a, "acordar")[0][0]
    t_boca = next(t for t, p in a.log if p[0] == "boca")
    assert t_acordar == 5.0 and t_boca >= t_acordar + DUR["acordar"]
    assert ("boca", 2) in [p for _, p in a.log]


def test_boca_espera_o_one_shot_em_curso():
    d, a = novo(gesto=(1e9, 1e9), piscada=(1e9, 1e9))
    d.estado("happy")
    a.passo(d, 0.0)
    assert tocadas(a) == [(0.0, "happy")]
    d.fala(True)
    d.boca(0.9)
    assert d.tick(1.0, ocupado=True) == []
    rodar(d, a, 0.05, 3.5)
    t_boca = next(t for t, p in a.log if p[0] == "boca")
    assert t_boca >= DUR["happy"]


def test_fala_que_acaba_sem_boca_nao_manda_boca_fim():
    d, a = novo(gesto=(1e9, 1e9), piscada=(1e9, 1e9))
    d.fala(True)
    assert d.tick(0.0, ocupado=True) == []
    d.fala(False)
    assert d.tick(0.1) == []


# ---------------------------------------------------------------- estado


@pytest.mark.parametrize("expr", ["happy", "confused", "alert", "thinking", "listening"])
def test_expressao_toca_uma_vez_ao_entrar(expr):
    d, a = novo(gesto=(1e9, 1e9), piscada=(1e9, 1e9))
    d.estado(expr)
    rodar(d, a, 0.0, 10.0, {5.0: lambda d: d.estado(expr)})  # repetir o estado não repete a tag
    assert tocadas(a) == [(0.0, expr)]


def test_speaking_nao_tem_tag():
    d, a = novo(gesto=(1e9, 1e9), piscada=(1e9, 1e9))
    d.estado("speaking")
    rodar(d, a, 0.0, 5.0)
    assert tocadas(a) == []


def test_expressao_volta_a_tocar_depois_de_sair_do_estado():
    d, a = novo(gesto=(1e9, 1e9), piscada=(1e9, 1e9))
    rodar(d, a, 0.0, 12.0, {0.0: lambda d: d.estado("listening"), 4.0: lambda d: d.estado("sleeping"),
                            8.0: lambda d: d.estado("listening")})
    assert [tag for _, tag in tocadas(a)] == ["listening", "listening"]


def test_expressao_com_cabeca_virada_desvira_antes():
    d, a = novo(gesto=(1e9, 1e9), piscada=(1e9, 1e9))
    a.loop = "idle-virada"
    d.estado("alert")
    rodar(d, a, 0.0, 4.0)
    assert [p for _, p in a.log][:3] == [("tocar", "desvirar"), ("loop", "idle"), ("tocar", "alert")]


def test_ocupado_expressao_espera_e_so_a_mais_recente_vale():
    d, a = novo(gesto=(1e9, 1e9), piscada=(1e9, 1e9))
    a.fim = 1.0  # tocando algo até t=1
    rodar(d, a, 0.0, 4.0, {0.1: lambda d: d.estado("listening"), 0.5: lambda d: d.estado("thinking")})
    assert tocadas(a) == [(1.0, "thinking")]


def test_expressao_de_estado_que_ja_acabou_e_descartada():
    d, a = novo(gesto=(1e9, 1e9), piscada=(1e9, 1e9))
    a.fim = 1.0
    rodar(d, a, 0.0, 3.0, {0.1: lambda d: d.estado("confused"), 0.5: lambda d: d.estado("speaking")})
    assert tocadas(a) == []


def test_ocupado_nada_sai():
    d, _ = novo(gesto=(0.0, 0.0), piscada=(0.0, 0.0), dormir_apos=0.0)
    d.estado("happy")
    d.comemorar()
    for i in range(100):
        assert d.tick(i * 0.1, ocupado=True) == []


def test_guarda_nao_pede_em_cima_do_pedido_anterior():
    d, _ = novo(gesto=(1e9, 1e9), piscada=(1e9, 1e9))
    d.estado("happy")
    assert d.tick(0.0) == [("tocar", "happy")]
    d.estado("speaking")
    d.estado("alert")
    assert d.tick(0.0) == []  # o ator ainda não disse que está ocupado
    assert d.tick(0.1) == []
    assert d.tick(0.25) == [("tocar", "alert")]


# ---------------------------------------------------------------- sono


def test_sleeping_na_hora_adormece_e_ao_sair_acorda():
    d, a = novo(dormir_apos=0.0, piscada=(1.0, 1.0))
    rodar(d, a, 0.0, 10.0, {6.0: lambda d: d.estado("listening")})
    pedidos = [p for _, p in a.log]
    assert pedidos[:2] == [("tocar", "adormecer"), ("loop", "dormindo")]
    i = pedidos.index(("tocar", "acordar"))
    assert pedidos[i + 1] == ("loop", "idle") and pedidos[i + 2] == ("tocar", "listening")
    assert ("tocar", "piscada") not in pedidos[:i]  # dormindo não pisca
    assert d.dormindo is False


def test_sleeping_padrao_e_parada_so_cochila_depois_de_um_tempo():
    d, a = Diretor(rng=random.Random(3)), AtorFalso()  # dormir_apos padrão (180 s)
    rodar(d, a, 0.0, 179.0)
    assert tocadas(a, "adormecer") == []
    rodar(d, a, 179.0, 200.0)
    assert len(tocadas(a, "adormecer")) == 1 and d.dormindo
    assert a.loop == "dormindo"


def test_sleeping_virada_desvira_antes_de_adormecer():
    d, a = novo(dormir_apos=0.0)
    a.loop = "idle-virada"
    rodar(d, a, 0.0, 4.0)
    assert [p for _, p in a.log][:4] == [("tocar", "desvirar"), ("loop", "idle"),
                                         ("tocar", "adormecer"), ("loop", "dormindo")]


def test_fala_adia_o_cochilo():
    d, a = novo(dormir_apos=10.0, gesto=(1e9, 1e9), piscada=(1e9, 1e9))
    rodar(d, a, 0.0, 20.0, {5.0: lambda d: d.fala(True), 8.0: lambda d: d.fala(False)})
    (t, _), = tocadas(a, "adormecer")
    assert t == pytest.approx(18.0, abs=2 * DT)  # 10 s depois do último tick falando


# ---------------------------------------------------------------- ociosa


def test_piscada_a_cada_3_a_6_s_com_um_quarto_dupla():
    d, a = novo(seed=7, gesto=(1e9, 1e9))
    rodar(d, a, 0.0, 3600.0)
    ts = [t for t, _ in tocadas(a, "piscada")]
    # agrupa as duplas (a segunda sai logo que a primeira acaba)
    grupos = []
    for t in ts:
        if grupos and t - grupos[-1][-1] < 1.0:
            grupos[-1].append(t)
        else:
            grupos.append([t])
    assert all(len(g) <= 2 for g in grupos)
    inicios = [g[0] for g in grupos]
    gaps = [b - a for a, b in zip(inicios, inicios[1:], strict=False)]
    assert min(gaps) >= 3.0 - DT and max(gaps) <= 6.0 + 1.0  # + a piscada dupla e o passo
    duplas = sum(len(g) == 2 for g in grupos) / len(grupos)
    assert 0.18 < duplas < 0.32
    assert set(tag for _, tag in tocadas(a)) == {"piscada"}


def test_gestos_raros_sem_repetir_e_nunca_os_proibidos():
    d, a = novo(seed=11)
    rodar(d, a, 0.0, 3 * 3600.0)
    gestos = [(t, tag) for t, tag in tocadas(a) if tag in ("acenar", "orgulhosa", "virar")]
    assert len(gestos) > 50
    nomes = [tag for _, tag in gestos]
    assert all(x != y for x, y in zip(nomes, nomes[1:], strict=False))
    assert set(nomes) == {"acenar", "orgulhosa", "virar"}
    gaps = [b - a for (a, _), (b, _) in zip(gestos, gestos[1:], strict=False)]
    assert min(gaps) >= 40.0 - DT and max(gaps) <= 120.0 + 7.0  # + o olhar em curso
    proibidos = {"pulinho", "emburrada", "andar", "comecar", "parar", "falar"}
    assert not proibidos & {tag for _, tag in tocadas(a)}


def test_olhar_para_o_lado_fica_3_a_6_s_e_volta():
    d, a = novo(seed=5)
    rodar(d, a, 0.0, 3600.0)
    pedidos = a.log
    for i, (t, p) in enumerate(pedidos):
        if p == ("tocar", "virar"):
            assert pedidos[i + 1][1] == ("loop", "idle-virada")
            t_des, _ = next((tt, pp) for tt, pp in pedidos[i:] if pp == ("tocar", "desvirar"))
            assert 3.0 <= t_des - (t + DUR["virar"]) <= 6.0 + 2 * DT
            assert not [pp for tt, pp in pedidos[i + 2:] if t < tt < t_des]  # nada enquanto olha
    assert tocadas(a, "virar")


def test_gestos_so_na_parada():
    d, a = novo(seed=2, gesto=(1.0, 1.0))
    d.estado("thinking")
    rodar(d, a, 0.0, 60.0)
    assert {tag for _, tag in tocadas(a)} <= {"thinking", "piscada"}


def test_respiro_depois_de_expressao():
    d, a = novo(seed=2, gesto=(1.0, 1.0), piscada=(1e9, 1e9))
    rodar(d, a, 0.0, 30.0, {0.0: lambda d: d.estado("happy"), 0.5: lambda d: d.estado("sleeping")})
    gestos = [(t, tag) for t, tag in tocadas(a) if tag != "happy"]
    assert gestos and gestos[0][0] >= 25.0


# ---------------------------------------------------------------- gatilhos de fora


def test_comemorar_pulinho_e_com_humor_baixo_orgulhosa():
    d, a = novo(gesto=(1e9, 1e9), piscada=(1e9, 1e9))
    d.comemorar()
    a.passo(d, 0.0)
    d.humor(4)
    rodar(d, a, 0.05, 3.0, {1.0: lambda d: d.comemorar()})
    d.humor(0)
    rodar(d, a, 3.0, 6.0, {3.0: lambda d: d.comemorar()})
    rodar(d, a, 6.0, 9.0, {6.0: lambda d: d.emburrar()})
    assert [tag for _, tag in tocadas(a)] == ["pulinho", "pulinho", "orgulhosa", "emburrada"]


def test_comando_espera_ocupado_numa_vaga_e_vence():
    d, a = novo(gesto=(1e9, 1e9), piscada=(1e9, 1e9), validade_gesto=8.0)
    a.fim = 2.0
    d.comemorar()
    d.emburrar()  # substitui
    rodar(d, a, 0.0, 5.0)
    assert tocadas(a) == [(2.0, "emburrada")]
    d.fala(True)
    d.comemorar()
    rodar(d, a, 5.0, 15.0)  # fala de 10 s: a comemoração passou da validade
    d.fala(False)
    rodar(d, a, 15.0, 20.0)
    assert tocadas(a) == [(2.0, "emburrada")]


def test_comando_acorda_e_ela_volta_a_dormir():
    d, a = novo(dormir_apos=0.0, piscada=(1e9, 1e9))
    rodar(d, a, 0.0, 12.0, {4.0: lambda d: d.comemorar()})
    assert [tag for _, tag in tocadas(a)] == ["adormecer", "acordar", "pulinho", "adormecer"]


def test_expressao_ganha_do_comando():
    d, a = novo(gesto=(1e9, 1e9), piscada=(1e9, 1e9))
    d.comemorar()
    d.estado("happy")
    rodar(d, a, 0.0, 6.0)
    assert [tag for _, tag in tocadas(a)] == ["happy", "pulinho"]


# ---------------------------------------------------------------- determinismo e fuzz


def _evento(k, arg, d):
    if k == "comemorar":
        d.comemorar()
    else:
        getattr(d, k)(arg)


def _sessao(seed):
    d, a = Diretor(rng=random.Random(seed), dormir_apos=120.0), AtorFalso()
    ev_rng = random.Random(99)  # os mesmos eventos nas duas rodadas
    eventos = {}
    for _ in range(80):
        t = round(ev_rng.uniform(0, 1800) / DT) * DT
        k = ev_rng.choice(["estado", "fala", "boca", "comemorar"])
        if k == "estado":
            arg = ev_rng.choice(sorted(ESTADOS))
        elif k == "fala":
            arg = ev_rng.random() < 0.5
        elif k == "boca":
            arg = ev_rng.random()
        else:
            arg = None
        eventos[t] = partial(_evento, k, arg)
    rodar(d, a, 0.0, 1800.0, eventos)  # o AtorFalso falha se algo sair por cima do ocupado
    return a.log


def test_determinismo_com_semente_fixa_e_nada_por_cima_do_ocupado():
    um, dois = _sessao(42), _sessao(42)
    assert um == dois and len(um) > 200
    assert _sessao(43) != um
