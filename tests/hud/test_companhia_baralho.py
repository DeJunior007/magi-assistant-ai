"""A3: o baralho de falas (s1). Relógio e sorteio injetados; tudo em ``tmp_path``."""

from __future__ import annotations

import json
import random
import time
from collections import defaultdict

import pytest

from hud.wired import gravador
from hud.wired.companhia.baralho import Baralho, marca
from hud.wired.companhia.falas import CAMPOS, PASTA

DIA = 86400.0
TARDE = time.mktime((2026, 10, 12, 15, 0, 0, 0, 0, -1))


class Relogio:
    def __init__(self, t: float = TARDE):
        self.t = t

    def __call__(self) -> float:
        return self.t


@pytest.fixture
def mesa(tmp_path):
    """``mesa(toml)`` abre um baralho; sem texto, reabre o mesmo (outra sessão do HUD)."""
    pasta = tmp_path / "falas"
    pasta.mkdir()
    relogio = Relogio()

    def abrir(toml: str | None = None, nome: str = "a.toml") -> Baralho:
        assert gravador.esperar()
        if toml is not None:
            (pasta / nome).write_text(toml, encoding="utf-8")
        return Baralho(pasta, tmp_path / "estado.json", relogio, random.Random(7))

    abrir.relogio, abrir.pasta, abrir.estado = relogio, pasta, tmp_path / "estado.json"
    yield abrir
    assert gravador.esperar()


def todas(b: Baralho, chave: str, n: int = 20, **k) -> list[str]:
    cartas = [b.tirar(chave, **k) for _ in range(n)]
    return [c.texto for c in cartas if c]


def test_nao_repete_em_30_dias_e_sem_carta_fica_muda(mesa):
    b = mesa('[x]\npadrao = ["Um gato.", "Dois gatos.", "Meio gato."]')
    assert sorted(todas(b, "x")) == ["Dois gatos.", "Meio gato.", "Um gato."]
    mesa.relogio.t += 29.9 * DIA
    assert b.tirar("x") is None
    mesa.relogio.t += 0.2 * DIA
    assert b.tirar("x") is not None
    assert b.tirar("nao_existe") is None


def test_menos_usada_primeiro(mesa):
    b = mesa('[x]\npadrao = ["Um gato.", "Dois gatos."]')
    todas(b, "x")
    b = mesa('[x]\npadrao = ["Um gato.", "Dois gatos.", "Bola nova."]')
    mesa.relogio.t += 31 * DIA
    assert b.tirar("x").texto == "Bola nova."


def test_memoria_atravessa_o_reinicio_e_a_ordem_do_arquivo(mesa):
    b = mesa('[x]\npadrao = ["Um gato.", "Dois gatos."]')
    c = b.tirar("x")
    outra = {"Um gato.": "Dois gatos.", "Dois gatos.": "Um gato."}[c.texto]
    b = mesa('[x]\nnome = "x"\npadrao = ["Dois gatos.", "um gato!"]')
    d = b.tirar("x")
    assert d.id != c.id and marca(d.texto) == marca(outra)
    assert b.tirar("x") is None


def test_variante_gesto_e_padrao(mesa):
    b = mesa('[x]\ngesto = "virar"\ngestos = { tres = "brava", "tres@rainha" = "orgulhosa" }\n'
             'padrao = ["Oi."]\ntres = ["Contei."]\n"tres@rainha" = ["Súdito."]')
    assert (c := b.tirar("x", "tres")).texto == "Contei." and c.gesto == "brava"
    assert b.tirar("x", "tres") is None  # variante gasta não cai em fala de outra situação
    assert b.tirar("x", "tres", "rainha").gesto == "orgulhosa"
    assert (c := b.tirar("x", "sem_essa")).texto == "Oi." and c.gesto == "virar"


def test_jeito_none_so_tira_as_de_qualquer_jeito(mesa):
    b = mesa('[x]\npadrao = ["Neutra."]\n"padrao@rainha+trilha" = ["Nobre."]')
    assert todas(b, "x") == ["Neutra."]
    assert b.tirar("x", jeito="experimento") is None
    assert b.tirar("x", jeito="trilha").texto == "Nobre."


@pytest.mark.parametrize("filtro, sim, nao", [
    ("madrugada", {"madrugada": True}, {"madrugada": False}),
    ("!madrugada", {}, {"madrugada": True}),
    ("radiante+contente", {"humor": "contente"}, {"humor": "neutra"}),
    ("!emburrada", {}, {"humor": "emburrada"}),
    ("!pos_saida", {}, {"pos_saida": True}),
    ("pedro_mal+madrugada", {"pedro_mal": True, "madrugada": True}, {"pedro_mal": True}),
])
def test_condicoes(mesa, filtro, sim, nao):
    b = mesa(f'[x]\n"padrao@{filtro}" = ["Oi."]')
    assert b.tirar("x", **nao) is None
    assert b.tirar("x", **sim).texto == "Oi."


def test_madrugada_pelo_relogio(mesa):
    b = mesa('[x]\n"padrao@madrugada" = ["Shh."]')
    assert b.tirar("x") is None
    mesa.relogio.t += 8 * 3600  # 23h
    assert b.tirar("x").texto == "Shh."


def test_campo_que_falta_e_plural_de_um(mesa):
    b = mesa('[x]\npadrao = ["Há {minutos} minutos.", "A {temp} graus."]')
    assert b.tirar("x") is None
    assert b.tirar("x", temp=None, minutos=1) is None
    assert b.tirar("x", minutos=2).texto == "Há 2 minutos."
    assert b.tirar("x", temp=1).texto == "A 1 graus."


def test_formato_que_nao_casa_pula_para_outra(mesa):
    b = mesa('[x]\npadrao = ["A {temp:.0f} graus.", "Quente: {temp}."]')
    assert todas(b, "x", temp="muito") == ["Quente: muito."]


def test_nao_imita_a_anterior(mesa):
    b = mesa('[x]\npadrao = ["Tá bom assim mesmo.", "Tá ruim assim mesmo.", "Ouvi daqui a sua ideia.",'
             ' "Hoje a lua está de folga."]')
    comecos = [t.split()[0] for t in todas(b, "x")]
    assert len(comecos) == 4 and all(a != b for a, b in zip(comecos[:3], comecos[1:3], strict=False))
    b = mesa('[y]\npadrao = ["Pronto. Agora vai de vez.", "Certo. Ela ficou calada.",'
             ' "A janela abriu sozinha outra vez.", "Hoje o corvo dormiu do seu lado."]')
    b._ultima = ["", True]  # noqa: SLF001
    assert "." not in b.tirar("y").texto[:-1]  # a anterior abriu curta: esta não


def test_mesma_forma_sai_se_nao_houver_outra(mesa):
    b = mesa('[x]\npadrao = ["Tá. Vai você na frente.", "Tá. Fica aí."]')
    assert len(todas(b, "x")) == 2


def test_cortar_e_para_sempre_e_em_toda_chave(mesa):
    b = mesa('[x]\npadrao = ["Oi, você."]\n[y]\npadrao = ["Oi você!"]')
    b.cortar(b.tirar("x").id)
    mesa.relogio.t += 400 * DIA
    b = mesa()
    assert b.tirar("x") is None and b.tirar("y") is None


def test_descansar(mesa):
    b = mesa('[x]\npadrao = ["Oi."]')
    b.descansar("x", 60)
    b = mesa()
    assert b.tirar("x") is None
    mesa.relogio.t += 61
    assert b.tirar("x").texto == "Oi."


def test_repete_volta_a_mais_antiga_menos_as_cortadas(mesa):
    b = mesa('[x]\nrepete = true\npadrao = ["Caiu.", "Tem coisa caída.", "Olha o servidor."]')
    primeiras = []
    for _ in range(3):
        primeiras.append(b.tirar("x"))
        mesa.relogio.t += 60
    b.cortar(primeiras[0].id)
    assert b.tirar("x").id == primeiras[1].id


def test_somar_junta_as_antigas(mesa):
    b = mesa('[skips]\npadrao = ["Nova."]')
    antigas = {"padrao": ["Velha {fps}."], "noite": ["Só de noite."]}
    b.somar("skips", antigas)
    b.somar("skips", dict(antigas))
    b.somar("hot", {"padrao": ["Quente."]}, repete=True)
    assert sorted(todas(b, "skips", fps=30)) == ["Nova.", "Velha 30."]
    assert b.tirar("skips", "noite").texto == "Só de noite."
    assert todas(b, "hot", 3) == ["Quente."] * 3
    b.somar("skips", {"padrao": ["Outra."]})  # o gosto mudou no disco
    assert todas(b, "skips") == ["Outra."]


@pytest.mark.parametrize("lixo", ["", "{", "[]", '{"usos": 3, "cortadas": {}, "descanso": [], "ultima": 1}',
                                  '{"usos": {"a": "b", "c": [1]}, "cortadas": [1, null], "ultima": []}'])
def test_estado_corrompido_nao_derruba(mesa, lixo):
    mesa.estado.write_text(lixo, encoding="utf-8")
    mesa.estado.with_name("estado-cache.json").write_text(lixo, encoding="utf-8")
    b = mesa('[x]\npadrao = ["Oi."]')
    assert b.tirar("x").texto == "Oi."
    assert gravador.esperar()
    assert json.loads(mesa.estado.read_text())["usos"]


def test_arquivo_quebrado_nao_leva_os_outros(mesa):
    mesa('[x]\npadrao = ["Oi."', "ruim.toml")
    mesa('[y]\npadrao = ["Olá {temp.", 3, "Olá."]\n"padrao@marte" = ["Ei."]', "meio.toml")
    assert todas(mesa('[z]\npadrao = ["Aqui."]'), "z") == ["Aqui."]
    assert todas(mesa(), "y") == ["Olá."]


def test_chave_em_dois_arquivos_soma_e_o_cache_ve_o_lote_novo(mesa):
    mesa('[x]\npadrao = ["Um gato."]')
    b = mesa('[x]\npadrao = ["Bola nova."]', "a-2.toml")
    assert sorted(todas(b, "x")) == ["Bola nova.", "Um gato."]


def test_dez_mil_falas_abrem_rapido(mesa):
    """Depois da 1ª vez, abre do cache. O alvo é 50 ms de CPU; a folga é para máquina carregada."""
    linhas = [f"[k{k}]\npadrao = [" + ", ".join(
        f'"Fala {k} de número {i} com {{minutos}} minutos e pouco."' for i in range(100)) + "]"
        for k in range(100)]
    b = mesa("\n".join(linhas))
    b._usos = {marca(f"Fala {k} de número {i} com {{minutos}} minutos e pouco."): [3, TARDE]  # noqa: SLF001
               for k in range(100) for i in range(100)}
    b.descansar("k1", 1)
    gravador.esperar()
    tempos = []
    for _ in range(5):
        t0 = time.process_time()
        b = mesa()
        tempos.append(time.process_time() - t0)
    assert len(b.estoque()) == 100 and b.tirar("k3", minutos=5) is None
    print(f"abrir 10 mil falas: {min(tempos) * 1000:.1f} ms")
    assert min(tempos) < 0.15


def test_simulacao_de_90_dias(mesa):
    """14 balões por dia puxados por ela e 30 cliques, sobre 1.350 falas (o mês pede 1.320): nenhuma volta
    antes de 30 dias, com o HUD reiniciado toda manhã."""
    b = mesa("\n".join(
        [f"[b{k}]\npadrao = [" + ", ".join(f'"Assunto {k} caso {i}."' for i in range(15)) + "]"
         for k in range(30)]
        + [f"[c{k}]\npadrao = [" + ", ".join(f'"Clique {k} caso {i}."' for i in range(30)) + "]"
           for k in range(30)]))
    rng = random.Random(1)
    saidas, mudas, pedidos = defaultdict(list), 0, 0
    for dia in range(90):
        b = mesa()
        for i in range(44):
            mesa.relogio.t = TARDE + dia * DIA - 6 * 3600 + i * 900
            c = b.tirar(f"b{rng.randrange(30)}" if i < 14 else f"c{rng.randrange(30)}")
            pedidos += 1
            if c is None:
                mudas += 1
            else:
                saidas[c.id].append(mesa.relogio.t)
    distancias = [b - a for ts in saidas.values() for a, b in zip(ts, ts[1:], strict=False)]
    print(f"{pedidos} pedidos, {mudas} só gesto, menor distância {min(distancias) / DIA:.1f} dias")
    assert min(distancias) >= 30 * DIA
    assert mudas < pedidos * 0.15


def test_simulacao_de_90_dias_com_as_falas_do_repositorio(tmp_path):
    """As falas de verdade, no mesmo ritmo: podem faltar (vira gesto), nunca repetir antes da hora."""
    relogio, rng = Relogio(), random.Random(2)
    b = Baralho(PASTA, tmp_path / "e.json", relogio, rng)
    portas = [(k, v) for k, bolo in b._chaves.items() if not bolo["repete"] for v in bolo["v"]]  # noqa: SLF001
    saidas, mudas = defaultdict(list), 0
    for dia in range(90):
        for i in range(44):
            relogio.t = TARDE + dia * DIA - 6 * 3600 + i * 900
            c = b.tirar(*rng.choice(portas), **CAMPOS)
            if c is None:
                mudas += 1
            else:
                saidas[c.id].append(relogio.t)
    assert gravador.esperar()
    print(f"repositório: {sum(map(len, saidas.values()))} falas, {mudas} só gesto em {90 * 44}")
    assert min(b - a for ts in saidas.values() for a, b in zip(ts, ts[1:], strict=False)) >= 30 * DIA
