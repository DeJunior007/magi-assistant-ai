"""A conversa com escolhas: o formato, o vínculo por dias, as saídas, a escolha da cena e o validador."""

from __future__ import annotations

import json
import random
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from wired import gravador
from wired.companhia.dialogo import __main__ as cli
from wired.companhia.dialogo import cena as cn
from wired.companhia.dialogo.conferir import conferir, explorar, simular
from wired.companhia.dialogo.escolha import conversar, convidar, proxima
from wired.companhia.dialogo.motor import IGNORAR_S, Conversa
from wired.companhia.dialogo.vinculo import Vinculo

RAIZ = Path(__file__).resolve().parents[2]
EXEMPLOS = Path(__file__).parent / "fixtures" / "cenas"
SAIDAS = cn.carregar_saidas()[0]
TODAS = {**cn.carregar(EXEMPLOS)[0], **cn.carregar()[0]}
VASO = TODAS["vaso-rachado"]


class Relogio:
    def __init__(self, hora: int = 12) -> None:
        self.t = datetime(2027, 3, 1, hora).timestamp()

    def __call__(self) -> float:
        return self.t

    def anda(self, dias: float = 0, s: float = 0) -> None:
        self.t = (datetime.fromtimestamp(self.t) + timedelta(days=dias)).timestamp() + s


@pytest.fixture
def rel():
    return Relogio()


@pytest.fixture
def arq(tmp_path):
    return tmp_path / "estado" / "vinculo.json"


@pytest.fixture
def v(arq, rel):
    return Vinculo(arq, rel)


def nova(cena, v, semente=1, **k) -> Conversa:
    return Conversa(cena, v, clock=v.agora, rng=random.Random(semente), saidas=SAIDAS, **k)


def ler(texto: str, id_: str = "teste") -> cn.Cena:
    cena, err = cn.ler_cena(texto, id_)
    assert not err, err
    return cena


def erros(texto: str) -> str:
    cena, err = cn.ler_cena(texto, "teste")
    assert cena is None
    return "\n".join(err)


def cena_de_pontos(jeito: str, n: int = 3, id_: str = "pontos") -> cn.Cena:
    passos = "".join(f'[p{i}]\nfala = "Passo {i}."\nopcoes = ["Sim -> p{i + 1} +{jeito}"]\n'
                     for i in range(n))
    return ler(f'repete = 0\n{passos}[p{n}]\nfala = "Fim."', id_)


def jogar(c: Conversa, *escolhas: int):
    tela = c.abrir()
    for i in escolhas:
        tela = c.escolher(i)
    return tela


def vinculo_sem_historia(v: Vinculo) -> dict:
    """Tudo que está guardado, menos o marca-página e a lista de cenas."""
    v.jeito()
    d = json.loads(v._texto())
    del d["paginas"], d["cenas"]
    return d


# ---------------------------------------------------------------- o formato


def test_le_a_linha_inteira():
    c = ler('''
jeitos = "normal trilha"
pede = "viu-x !fez-y confianca>=60"
depois = 2
hora = "22-2"
repete = 30
convite = "Vem cá. @acenar"
[a]
gesto = "happy"
fala = ["Oi.", "[rainha trilha viu-x] Olá de novo. @rindo"]
opcoes = ["[!fez-y] Seta -> no meio -> b ++confianca -provocacao +trilha #m-1 #m-2"]
[b]
fala = "Tchau."
despede = true
''')
    assert (c.jeitos, c.depois, c.hora, c.repete, c.comeco) == (("normal", "trilha"), 2, (22, 2), 30, "a")
    assert c.pede.tem == {"viu-x"} and c.pede.nao_tem == {"fez-y"}
    assert c.pede.limites == (("confianca", ">=", 60),)
    assert c.convite == (cn.Fala("Vem cá.", "acenar"),)
    geral, especial = c.passos["a"].falas
    assert (geral.gesto, especial.gesto, especial.texto) == ("happy", "rindo", "Olá de novo.")
    o, = c.passos["a"].opcoes
    assert (o.texto, o.vai, o.marcas) == ("Seta -> no meio", "b", ("m-1", "m-2"))
    assert dict(o.efeitos) == {"confianca": 2, "provocacao": -1, "trilha": 1}
    assert c.passos["b"].despede and not c.passos["b"].opcoes


@pytest.mark.parametrize(("trecho", "motivo"), [
    ('[a]\nfala = "x"\nopcoes = ["Oi -> z"]', "não existe"),
    ('[a]\nfala = "x"\nopcoes = ["Oi"]', "texto -> passo"),
    ('[a]\nfala = "x"\nopcoes = ["Oi -> a +amor"]', "+amor"),
    ('[a]\nfala = "x"\nopcoes = ["Oi -> a ++rainha"]', "um ponto"),
    ('[a]\nfala = "x"\nopcoes = ["Oi -> a +rainha +trilha"]', "um jeito só"),
    ('[a]\nfala = "x"\nopcoes = ["Oi -> a #Não"]', "#Não"),
    ('[a]\nfala = "x"\nopcoes = ["1 -> a", "2 -> a", "3 -> a", "4 -> a"]', "o máximo é 3"),
    ('[a]\nfala = "[meio] x"', "só vale em saidas.toml"),
    ('[a]\nfala = ""', "fala vazia"),
    ('[a]\nopcoes = ["Oi -> a"]', "esperava um texto"),
    ('[a]\nfala = "x"\nfalaa = "y"', "falaa"),
    ('[a]\nfala = "x"\nsegue = "a"\nopcoes = ["Oi -> a"]', "escolha um"),
    ('[a]\nfala = "x"\nsegue = "a"\ndespede = true', "último passo"),
    ('repetee = 3\n[a]\nfala = "x"', "repetee"),
    ('hora = "9h"\n[a]\nfala = "x"', "9-18"),
    ('jeitos = "princesa"\n[a]\nfala = "x"', "jeitos"),
    ('repete = 3', "nenhum passo"),
    ('[a\n', "TOML inválido"),
])
def test_defeito_vira_mensagem(trecho, motivo):
    assert motivo in erros(trecho)


def test_mostra_todos_os_defeitos_de_uma_vez():
    assert len(erros('hora = "x"\n[a]\nfala = ""\nopcoes = ["Oi -> z", "Tchau"]').splitlines()) == 4


def test_cena_ruim_nao_leva_as_outras(tmp_path):
    (tmp_path / "boa.toml").write_text('[a]\nfala = "x"', encoding="utf-8")
    (tmp_path / "copia.toml").write_text('id = "boa"\n[a]\nfala = "y"', encoding="utf-8")
    (tmp_path / "ruim.toml").write_text("[a", encoding="utf-8")
    (tmp_path / "bytes.toml").write_bytes(b"\xff\xfe")
    cenas, problemas = cn.carregar(tmp_path)
    assert list(cenas) == ["boa"]
    assert [p.onde for p in problemas] == ["bytes.toml", "copia.toml", "ruim.toml"]
    assert cn.carregar(tmp_path / "nada") == ({}, [])


def test_a_fala_mais_especifica_ganha_e_foge_das_ditas():
    falas = ler('[a]\nfala = ["geral", "[rainha] dela", "[rainha viu-x] dela com x"]').passos["a"].falas
    rng = random.Random(1)

    def diz(jeito, *marcas, evitar=()):
        return cn.escolher_fala(falas, cn.Contexto(jeito, frozenset(marcas)), rng, evitar).texto

    assert diz("normal", "viu-x") == "geral"
    assert diz("rainha") == "dela"
    assert diz("rainha", "viu-x") == "dela com x"
    assert diz("rainha", "viu-x", evitar=["dela com x"]) == "dela"
    assert diz("rainha", evitar=["geral", "dela"]) == "dela"  # todas ditas: volta à melhor


# ---------------------------------------------------------------- o motor


def test_a_cena_do_comeco_ao_fim(v):
    c = nova(VASO, v)
    t = c.abrir()
    assert t.opcoes[:2] == ("Foi você", "Deixa que eu arrumo") and len(t.opcoes) == 3
    assert (t.gesto, t.jeito, t.fim) == ("pensando", None, False)
    t = c.escolher(1)
    assert len(t.opcoes) == 2  # a opção que pede confiança 60 não aparece
    t = jogar(c, 0, 0)
    assert t.fim and len(t.opcoes) == 1 and c.aberta  # a última tela da cena só tem a saída
    assert v.confianca == 52 and set(v.marcas) == {"colou-o-vaso", "vaso-dourado"}
    assert v.cenas["vaso-rachado"].vista == v.agora() and v.cenas["vaso-rachado"].largou is None
    adeus = c.escolher(0)
    assert adeus.fim and adeus.texto and adeus.opcoes == () and not c.aberta
    assert c.escolher(0) is adeus and c.sair("tchau") is None and c.tick(v.agora() + 999) is None


def test_ela_pode_encerrar(v):
    c = nova(ler('[a]\nfala = "Oi."\nopcoes = ["Oi -> b #x"]\n[b]\nfala = "Vou indo."\ndespede = true'), v)
    t = jogar(c, 0)
    assert (t.texto, t.opcoes, t.fim, c.aberta) == ("Vou indo.", (), True, False)
    assert v.cenas["teste"].vista and not v.paginas()


def test_indice_que_nao_existe_fica_na_mesma_tela(v):
    c = nova(VASO, v)
    t = c.abrir()
    assert c.escolher(-1) is t and c.escolher(9) is t and c.aberta


def test_o_passo_que_so_segue_nao_conta_como_resposta(v):
    c = nova(VASO, v)
    t = jogar(c, 0, 1)
    assert t.opcoes[0] == cn.SEGUE and c.trocas == 2
    c.escolher(0)
    assert c.trocas == 2


def test_o_jeito_nao_muda_no_meio_da_conversa(v, rel):
    v._jeito = "rainha"
    c = nova(VASO, v)
    assert c.abrir().texto.startswith("Racharam")
    rel.anda(dias=20)
    assert c.escolher(0).jeito == "rainha"
    assert v.jeito() is None


# ---------------------------------------------------------------- as saídas


def telas_de(cena, v_novo):
    """Uma conversa parada em cada tela de cada caminho (com o contexto que leva a ele)."""
    feitos = set()

    def anda(prefixo):
        v = v_novo()
        c = nova(cena, v)
        t = jogar(c, *prefixo)
        chave = tuple(prefixo)
        if chave in feitos or not c.aberta:
            return
        feitos.add(chave)
        yield chave
        for i in range(len(t.opcoes) - 1):
            yield from anda([*prefixo, i])

    yield from anda([])


@pytest.mark.parametrize("cena", TODAS.values(), ids=lambda c: c.id)
def test_sair_em_todo_passo_de_toda_cena(cena, tmp_path, rel):
    n = 0

    def v_novo():
        nonlocal n
        n += 1
        v = Vinculo(tmp_path / f"{n}.json", rel)
        v.marcas = dict.fromkeys(cena.pede.tem, rel())
        v._jeito = cena.jeitos[0]
        v.confianca = 70  # abre também a opção que pede confiança
        return v

    vistos = set()
    for prefixo in list(telas_de(cena, v_novo)):
        for motivo in (*cn.MOTIVOS, "botao", "tempo"):
            v = v_novo()
            c = nova(cena, v, semente=len(prefixo))
            t = jogar(c, *prefixo)
            antes = vinculo_sem_historia(v)
            vistos.add(t.texto)
            if motivo == "botao":
                fim = c.escolher(len(t.opcoes) - 1)
            elif motivo == "tempo":
                assert c.tick(rel() + IGNORAR_S - 1) is None
                fim = c.tick(rel() + IGNORAR_S)
            else:
                fim = c.sair(motivo)
            assert not c.aberta
            assert vinculo_sem_historia(v) == antes
            if motivo in ("tchau", "agora_nao", "botao"):
                assert fim.fim and fim.texto and "?" not in fim.texto and fim.opcoes == ()
            elif motivo in ("ignorou", "tempo"):
                assert fim.fim and not fim.texto and fim.gesto and fim.opcoes == ()
            else:
                assert fim is None
    assert len(vistos) >= len(cena.passos) - 1


def test_dez_saidas_dao_no_mesmo_vinculo(tmp_path):
    """Duas vidas iguais; numa delas ele sai dez vezes, de todo jeito, e sempre retoma."""
    def vida(com_saidas: bool) -> dict:
        rel = Relogio()
        v = Vinculo(tmp_path / f"{com_saidas}.json", rel)
        saidas = 0
        outra = ler('[a]\nfala = "Outra."\nopcoes = ["Oi -> b +trilha"]\n[b]\nfala = "Fim."', "outra")
        for _ in range(3):  # três dias, a mesma cena com as mesmas escolhas
            c = nova(VASO, v)
            c.abrir()
            for k, i in enumerate((1, 0, 0)):
                if com_saidas and saidas < 10:
                    c.sair(cn.MOTIVOS[saidas % len(cn.MOTIVOS)])
                    saidas += 1
                    c = nova(VASO, v)
                    c.abrir()
                    if k:
                        assert c.tela.opcoes[0] == "Continua de onde parou"
                        c.escolher(0)
                c.escolher(i)
            rel.anda(dias=1)
        while com_saidas and saidas < 10:
            nova(outra, v).abrir()
            c = nova(outra, v)
            c.abrir()
            c.sair("tchau")
            saidas += 1
        assert saidas == (10 if com_saidas else 0)
        return vinculo_sem_historia(v)

    assert vida(True) == vida(False)


def test_a_despedida_depende_de_onde_parou_e_de_quantas_trocas(v):
    s = cn.Saidas(falas={**cn.RESERVA, "tchau": tuple(cn._falas(
        ["geral", "[comeco] no começo", "[meio curta] no meio", "[meio longa] no meio, longa",
         "[fim] no fim", "[fim rainha] no fim, rainha"], "tchau", [], saidas=True))})
    longa = cena_de_pontos("trilha", 5)

    def adeus(n, jeito="normal"):
        v._jeito = jeito
        v.cenas.clear()
        v._paginas.clear()
        c = Conversa(longa, v, clock=v.agora, rng=random.Random(1), saidas=s)
        jogar(c, *[0] * n)
        return c.sair("tchau").texto

    assert [adeus(n) for n in range(6)] == [
        "no começo", "no meio", "no meio", "geral", "no meio, longa", "no fim"]
    assert adeus(5, "rainha") == "no fim, rainha"


def test_a_despedida_nao_repete_logo(v):
    ditas = []
    for k in range(4):
        c = nova(ler('[a]\nfala = "Oi."\nopcoes = ["Oi -> b"]\n[b]\nfala = "Fim."', f"c{k}"), v, semente=k)
        c.abrir()
        ditas.append(c.sair("agora_nao").texto)
    assert len(set(ditas[:2])) == 2


def test_o_texto_do_botao_varia_e_vale_o_motivo_dele(v):
    textos = {nova(VASO, v, semente=k).abrir().opcoes[-1] for k in range(30)}
    assert {"Tchau", "Fica pra depois", "Agora não"} <= textos and "Até mais" not in textos


def test_sem_saidas_toml_ainda_da_para_sair(v, tmp_path):
    saidas, problemas = cn.carregar_saidas(tmp_path)
    assert problemas and saidas == cn.Saidas()
    for motivo in cn.MOTIVOS:
        c = Conversa(VASO, v, clock=v.agora, saidas=saidas)
        assert c.abrir().opcoes[-1] == "Tchau"
        c.sair(motivo)
        assert not c.aberta


def test_saidas_com_defeito_ficam_com_a_reserva(tmp_path):
    (tmp_path / cn.SAIDAS).write_text(
        'botao = ["Oi -> casa"]\ntchau = 3\nignorou = ["Ei, cadê você?"]\nx = "y"', encoding="utf-8")
    saidas, problemas = cn.carregar_saidas(tmp_path)
    assert saidas == cn.Saidas() and len(problemas) == 4


def test_motivo_desconhecido_e_erro_de_programa(v):
    with pytest.raises(ValueError, match="cansou"):
        nova(VASO, v).sair("cansou")


# ---------------------------------------------------------------- o marca-página


@pytest.mark.parametrize("motivo", [*cn.MOTIVOS, "caiu"])
def test_reiniciar_no_meio_preserva(arq, rel, motivo):
    v = Vinculo(arq, rel)
    c = nova(VASO, v)
    jogar(c, 1, 0)
    if motivo != "caiu":  # "caiu": o HUD fechou sem avisar ninguém
        c.sair(motivo)
    assert gravador.esperar()
    rel.anda(dias=6)
    v2 = Vinculo(arq, rel)
    assert (v2.confianca, set(v2.marcas)) == (52, {"colou-o-vaso"})
    c = nova(VASO, v2)
    assert c.abrir().opcoes[:-1] == ("Continua de onde parou", "Do começo")
    t = c.escolher(0)
    assert t.texto.startswith("Agora falta") and c.trocas == 2
    assert v2.confianca == 52  # a escolha não conta de novo


def test_do_comeco_e_outra_coisa(v, rel):
    outra = ler('[a]\nfala = "Outro assunto."', "outra")
    jogar(nova(VASO, v), 1)
    c = conversar([VASO, outra], v, SAIDAS, random.Random(1))
    assert c.cena is VASO and c.abrir().opcoes[:-1] == ("Continua de onde parou", "Do começo", "Outra coisa")
    assert c.escolher(2).texto == "Outro assunto." and c.cena is outra
    assert "vaso-rachado" in v.paginas()  # a página continua lá
    c = nova(VASO, v)
    assert jogar(c, 1).texto.startswith("O vaso") and not v.paginas()


def test_sair_da_pergunta_guarda_a_pagina_com_a_data_dela(v, rel):
    jogar(nova(VASO, v), 1)
    antes = v.paginas()
    rel.anda(dias=2)
    c = nova(VASO, v)
    c.abrir()
    c.sair("tchau")
    assert v.paginas() == antes


def test_a_pagina_vence_calada_em_sete_dias(v, rel):
    jogar(nova(VASO, v), 1)
    rel.anda(dias=7, s=1)
    assert not v.paginas()
    assert nova(VASO, v).abrir().texto.startswith("O vaso")


def test_sair_na_primeira_tela_nao_deixa_pagina(v):
    c = nova(VASO, v)
    c.abrir()
    c.sair("agora_nao")
    assert not v.paginas()


def test_pagina_de_passo_que_nao_existe_mais(v):
    jogar(nova(VASO, v), 1)
    editada = ler('[a]\nfala = "Mudou."', "vaso-rachado")
    assert nova(editada, v).abrir().texto == "Mudou."
    assert conversar([editada], v, SAIDAS) is None  # descansa, como toda cena largada


# ---------------------------------------------------------------- o jeito por dias


def dia_de_conversa(v, rel, jeito, n=3):
    jogar(nova(cena_de_pontos(jeito, n), v), *[0] * n)
    rel.anda(dias=1)


def test_trocar_pede_duas_conversas_em_dias_diferentes(v, rel):
    dia_de_conversa(v, rel, "trilha", 6)
    assert v.jeito() is None and v._pontos["trilha"][0] == 3  # três pontos por dia, nem um a mais
    dia_de_conversa(v, rel, "trilha", 6)
    assert v.jeito() == "trilha"


def test_so_troca_na_virada_da_noite(v, rel):
    dia_de_conversa(v, rel, "trilha")
    jogar(nova(cena_de_pontos("trilha"), v), 0, 0, 0)
    assert v.pesos()["trilha"] > 4 and v.jeito() is None
    rel.anda(s=15.5 * 3600)  # 3h30
    assert v.jeito() is None
    rel.anda(s=3600)
    assert v.jeito() == "trilha"


def test_pede_vantagem_sobre_os_outros(v, rel):
    for _ in range(3):
        jogar(nova(cena_de_pontos("rainha"), v), 0, 0, 0)
        dia_de_conversa(v, rel, "trilha")
    assert min(v.pesos()["trilha"], v.pesos()["rainha"]) > 4 and v.jeito() is None


def test_volta_sozinha_sem_conversa_e_no_maximo_uma_troca_por_dia(v, rel):
    for _ in range(5):
        dia_de_conversa(v, rel, "rainha")
    assert v.jeito() == "rainha" and v.pesos()["rainha"] <= 8
    dias = []
    for _ in range(12):
        rel.anda(dias=1)
        dias.append(v.jeito())
    assert dias[0] == "rainha" and dias[-1] is None
    assert dias == sorted(dias, key=lambda j: j is None)  # caiu uma vez e ficou


def test_o_teto_e_oito(v, rel):
    for _ in range(30):
        dia_de_conversa(v, rel, "rainha")
        assert v.pesos()["rainha"] <= 8
    v._aplicar(cn.Opcao("x", "y", efeitos=(("provocacao", 50),)), rel())
    assert v.provocacao == 8
    v._aplicar(cn.Opcao("x", "y", efeitos=(("confianca", 500),)), rel())
    assert v.confianca == 100


def test_nao_importa_quando_perguntam_o_jeito(tmp_path):
    def vida(pergunta: bool) -> list:
        rel = Relogio()
        v = Vinculo(tmp_path / f"{pergunta}.json", rel)
        for j in ("trilha", "trilha", "rainha", "rainha", "rainha"):
            jogar(nova(cena_de_pontos(j), v), 0, 0, 0)
            for _ in range(8):
                rel.anda(s=3 * 3600)
                if pergunta:
                    v.jeito()
        return [v.jeito(), v._pontos]

    assert vida(True) == vida(False)


def test_a_troca_acontece_mesmo_com_o_hud_desligado(arq, rel):
    v = Vinculo(arq, rel)
    dia_de_conversa(v, rel, "trilha")
    jogar(nova(cena_de_pontos("trilha"), v), 0, 0, 0)
    assert v.gravar_agora()
    rel.anda(dias=1)
    assert Vinculo(arq, rel).jeito() == "trilha"
    rel.anda(dias=60)
    assert Vinculo(arq, rel).jeito() is None


def test_a_provocacao_passa_e_a_confianca_fica(v, rel):
    jogar(nova(VASO, v), 0, 0)
    assert v.provocacao == 2 and v.confianca == 50
    jogar(nova(VASO, v), 1, 1)
    assert v.confianca == 51
    rel.anda(dias=10)
    assert v.provocacao == 0 and v.confianca == 51


# ---------------------------------------------------------------- o arquivo


@pytest.mark.parametrize("lixo", [
    "", "{", "[]", "null", '{"versao": 99}',
    '{"versao": 1, "marcas": 3, "confianca": "x", "pontos": {"rainha": [1]},'
    '"cenas": {"a": 1, "b": {"vista": "x"}}, "paginas": {"a": {"passo": 3, "em": 1}, "b": 2}, "jeito": [1],'
    '"virou": NaN, "convites": {}, "hoje": []}', "[" * 100_000,
])
def test_arquivo_corrompido_nao_derruba(arq, rel, lixo):
    arq.parent.mkdir()
    arq.write_text(lixo, encoding="utf-8")
    v = Vinculo(arq, rel)
    assert v.confianca == 50 and v.jeito() is None and not v.marcas and not v.paginas()
    jogar(nova(VASO, v), 1)
    assert v.gravar_agora() and Vinculo(arq, rel).confianca == 51


def test_o_que_nao_entendeu_fica_guardado(arq, rel):
    arq.parent.mkdir()
    arq.write_text("{ quebrado", encoding="utf-8")
    Vinculo(arq, rel)
    assert arq.with_name("vinculo.json.ruim").read_text(encoding="utf-8") == "{ quebrado"


def test_data_do_futuro_nao_trava(arq, rel):
    v = Vinculo(arq, rel)
    jogar(nova(VASO, v), 1, 0, 0)
    v.gravar_agora()
    rel.anda(dias=-400)  # o relógio estava adiantado
    v = Vinculo(arq, rel)
    assert v.dias_desde(v.ultima) == 0
    rel.anda(dias=60)
    assert proxima([VASO], v) is VASO


def test_disco_que_recusa_nao_derruba(tmp_path, rel):
    (tmp_path / "x").write_text("arquivo no lugar da pasta")
    v = Vinculo(tmp_path / "x" / "vinculo.json", rel)
    assert nova(VASO, v).abrir().texto and v.gravar_agora() is False


# ---------------------------------------------------------------- qual cena, e o convite


def curta(id_, topo=""):
    return ler(f'{topo}\n[a]\nfala = "Oi, {id_}."\nopcoes = ["Oi -> b #{id_}-ok"]\n'
               f'[b]\nfala = "Fim, {id_}."', id_)


def test_requisitos(v, rel):
    def serve(topo):
        return proxima([curta("c", topo)], v) is not None

    assert serve("") and serve("depois = 5")  # nunca conversaram: não há o que esperar
    assert not serve('pede = "x"') and serve('pede = "!x"')
    v.marcas["x"] = rel()
    assert serve('pede = "x"') and not serve('pede = "!x"')
    assert serve('hora = "9-18"') and not serve('hora = "13-18"') and not serve('hora = "22-2"')
    assert serve('jeitos = "normal"') and not serve('jeitos = "rainha"')
    v._jeito = "rainha"
    assert serve('jeitos = "rainha"') and not serve('jeitos = "normal"')
    v.ultima = rel()
    assert not serve("depois = 1")
    rel.anda(dias=1)
    assert serve("depois = 1") and not serve("depois = 2")


def test_nao_repete(v, rel):
    nunca, mes = curta("nunca"), curta("mes", "repete = 30")
    for c in (nunca, mes):
        jogar(nova(c, v), 0)
    assert proxima([nunca, mes], v) is None
    rel.anda(dias=29)
    assert proxima([nunca, mes], v) is None
    rel.anda(dias=1)
    assert proxima([nunca, mes], v) is mes
    rel.anda(dias=900)
    assert proxima([nunca], v) is None


def test_cena_largada_descansa_e_volta_por_ultimo(v, rel):
    a, b = curta("a"), curta("b")
    c = nova(a, v)
    c.abrir()
    c.sair("agora_nao")
    assert proxima([a], v) is None
    rel.anda(dias=3)
    assert proxima([a], v) is a
    assert all(proxima([a, b], v, random.Random(k)) is b for k in range(9))


def test_prefere_a_que_combina_com_as_marcas_recentes(v, rel):
    v.marcas["velha"] = rel()
    rel.anda(dias=20)
    v.marcas["nova"] = rel()
    cenas = [curta("solta"), curta("da-velha", 'pede = "velha"'), curta("da-nova", 'pede = "nova"')]
    assert all(proxima(cenas, v, random.Random(k)).id == "da-nova" for k in range(9))


@pytest.mark.parametrize("situacao", ["jogo", "chamada", "foco", "noite", "tela_apagada"])
def test_nunca_convida_na_hora_errada(v, situacao):
    assert convidar([VASO], v, {situacao}, SAIDAS) is None
    assert v.convite is None  # não gastou o convite do dia


def test_convite_uma_vez_por_dia(v, rel):
    cenas = [VASO, curta("b")]
    c = convidar(cenas, v, set(), SAIDAS, random.Random(3))
    assert c.texto
    assert convidar(cenas, v, set(), SAIDAS) is None
    rel.anda(dias=1)
    assert convidar(cenas, v, set(), SAIDAS)
    novo = Vinculo(v.caminho.with_name("z.json"), rel)
    assert convidar([VASO], novo, (), SAIDAS).texto == VASO.convite[0].texto


def test_nao_convida_no_dia_em_que_ele_saiu_nem_oferece_continuar(v, rel):
    c = nova(VASO, v)
    jogar(c, 1)
    c.sair("interrompida")
    outra = curta("b")
    assert convidar([VASO, outra], v, set(), SAIDAS) is None
    rel.anda(dias=1)
    assert convidar([VASO], v, set(), SAIDAS) is None  # só ele retoma
    assert convidar([VASO, outra], v, set(), SAIDAS).cena is outra


# ---------------------------------------------------------------- conferir e simular


def acha(*textos, saidas=SAIDAS) -> str:
    return "\n".join(map(str, conferir([ler(t, f"c{i}") for i, t in enumerate(textos)], saidas)))


FIM = '[b]\nfala = "Fim da história."\n'


@pytest.mark.parametrize(("cena", "motivo"), [
    (f'[a]\nfala = "{"x" * 111}"\nopcoes = ["Oi -> b #m"]\n{FIM}', "fala com 111 letras"),
    (f'[a]\nfala = "Oi."\nopcoes = ["{"x" * 41} -> b #m"]\n{FIM}', "opção com 41 letras"),
    (f'convite = "{"x" * 71}"\n[a]\nfala = "Oi."\nopcoes = ["Oi -> b #m"]\n{FIM}', "convite com 71 letras"),
    (f'[a]\nfala = "Oi. @voar"\nopcoes = ["Oi -> b #m"]\n{FIM}', "gesto 'voar'"),
    (f'[a]\nfala = "[rainha] Oi."\nopcoes = ["Oi -> b #m"]\n{FIM}',
     "sem fala garantida para normal, experimento"),
    (f'[a]\nfala = "Oi."\nopcoes = ["Oi -> b #m"]\n{FIM}[c]\nfala = "Perdida no fundo."',
     "[c] ninguém chega nele"),
    (f'[a]\nfala = "Oi."\nopcoes = ["[confianca<0] Oi -> b #m", "Ei -> c"]\n[c]\nfala = "Outra."\n{FIM}',
     "[b] ninguém chega nele"),
    ('[a]\nfala = "Oi."\nopcoes = ["Oi -> b #m"]\n[b]\nfala = "Volta."\nsegue = "a"', "volta para ele mesmo"),
    (f'[a]\nfala = "Oi."\nopcoes = ["[m] Oi -> b #m"]\n{FIM}', "pode ficar sem nenhuma opção"),
    (f'pede = "n"\n[a]\nfala = "Oi."\nopcoes = ["Oi -> b #m"]\n{FIM}', "pede a marca 'n', que ninguém dá"),
    (f'[a]\nfala = "Oi."\nopcoes = ["[!n] Oi -> b #m", "Ei -> b"]\n{FIM}',
     "pede a marca 'n', que ninguém dá"),
    (f'[a]\nfala = "Oi."\nopcoes = ["Oi -> b #m", "Ei -> b"]\n{FIM}', "recebem a mesma resposta"),
    (f'[a]\nfala = "Oi."\nopcoes = ["Oi -> b"]\n{FIM}', "não deixa nenhuma marca"),
    ('[a]\nfala = "Oi."\nopcoes = ["Oi -> b #m"]\n[b]\nfala = "OI!"', "fala repetida"),
    ('pede = "confianca>=60 confianca<50"\n[a]\nfala = "Oi."\nopcoes = ["Oi -> b #m"]\n' + FIM,
     "nunca aparece"),
])
def test_conferir_reprova(cena, motivo):
    achado = [ln for ln in acha(cena).splitlines() if motivo in ln]
    assert achado and achado[0].startswith("erro")


def test_a_marca_que_muda_a_resposta_nao_e_mesma_resposta():
    cena = '''[a]
fala = "Oi."
opcoes = ["Oi -> b #m", "Ei -> b #n"]
[b]
fala = ["Geral de tudo.", "[m] Resposta do oi.", "[n] Resposta do ei."]
'''
    assert "mesma resposta" not in acha(cena)
    assert "mesma resposta" in acha(cena.replace("[m] ", "").replace("[n] ", ""))


def test_conferir_avisa_comeco_igual_e_abertura_perto():
    a = '[a]\nfala = "Hoje eu vi uma nuvem."\nopcoes = ["Oi -> b #m"]\n[b]\nfala = "Hoje eu vi uma ponte."'
    b = '[a]\nfala = "Hoje eu dormi."\nopcoes = ["Oi -> b #m"]\n[b]\nfala = "Fim."'
    achado = acha(a, b)
    assert "aviso: c0 [b]: começa igual a c0 [a]" in achado
    assert "aviso: c1 [a]: abre com 'hoje eu'" in achado
    longe = [f'[a]\nfala = "n{i} m{i} fala do meio."\nopcoes = ["Oi -> b #m"]\n'
             f'[b]\nfala = "f{i} g{i} fim do meio."' for i in range(21)]
    assert "abre com" not in acha(a.replace("ponte", "nuvem alta"), *longe, b)


def test_conferir_limita_frase_curta_no_comeco():
    def cenas(curtas):
        return [f'[a]\nfala = "{"Olha só." if i < curtas else "Olha só isso aqui"} item{i} do dia."\n'
                f'opcoes = ["Oi -> b #m"]\n[b]\nfala = "Encerro por aqui o caso {i} de hoje."'
                for i in range(10)]

    assert "frase de até 3 palavras" not in acha(*cenas(5))
    assert "erro: todas as cenas: 6 de 20" in acha(*cenas(6))


def test_conferir_as_saidas():
    ruins = cn.Saidas(falas={**cn.RESERVA, "tchau": (cn.Fala("Já vai?"),),
                             "agora_nao": tuple(cn._falas(["[comeco] Tá."], "x", [], saidas=True))})
    achado = acha(saidas=ruins)
    assert "não pergunta nada" in achado and "agora_nao: sem fala garantida para normal meio" in achado


def test_ela_encerra_em_uma_de_cada_seis():
    cena = ('[a]\nfala = "Caso {0} aberto."\nopcoes = ["Oi -> b #m"]\n'
            '[b]\nfala = "Vou indo, caso {0}."\ndespede = true')
    assert "ela encerra" not in acha(cena.format(0))
    assert "ela encerra em 2 de 2" in acha(cena.format(0), cena.format(1))


def test_condicoes_demais_avisa_em_vez_de_travar():
    ops = "".join(f'[p{i}]\nfala = ["Geral {i}.", "[m{i} n{i}] Caso {i}."]\n'
                  f'opcoes = ["Oi -> p{i + 1} #m{i} #n{i}"]\n' for i in range(6))
    assert "condições demais" in acha(f'{ops}[p6]\nfala = "Fim."')


def test_a_cena_de_exemplo_passa_limpa_e_os_caminhos_batem():
    assert conferir([VASO], SAIDAS) == []
    x = explorar(VASO)
    assert len(x.caminhos) == 8 and set(x.tamanhos(VASO)) == {4}
    assert simular([VASO])[0] == ("vaso-rachado: 8 caminhos de 4 a 4 passos (média 4.0); "
                                  "falas vistas 10 de 10; 0 caminhos repetem fala")


def test_simular_conta_a_fala_que_repete_no_caminho():
    c = ler('[a]\nfala = "Hm."\nopcoes = ["Oi -> b", "Ei -> c"]\n[b]\nfala = "Hm."\n[c]\nfala = "Certo."')
    assert len(explorar(c).repetem) == 1 and "1 caminhos repetem" in simular([c])[0]


def test_as_cenas_de_verdade_nao_tem_erro():
    cenas, problemas = cn.carregar()
    saidas, das_saidas = cn.carregar_saidas()
    assert not [p for p in problemas + das_saidas + conferir(cenas.values(), saidas) if p.nivel == "erro"]


# ---------------------------------------------------------------- linha de comando


def test_cli(capsys, monkeypatch, tmp_path):
    pasta = tmp_path / "cenas"
    pasta.mkdir()
    for arq in (EXEMPLOS / "vaso-rachado.toml", cn.PASTA / cn.SAIDAS):
        (pasta / arq.name).write_bytes(arq.read_bytes())
    monkeypatch.setenv("MAGI_CONDESSA_VINCULO", str(tmp_path / "nao-use.json"))
    assert cli.main(["--pasta", str(pasta), "conferir", "--estrito"]) == 0
    assert "1 cenas, 0 erros, 0 avisos" in capsys.readouterr().out
    assert cli.main(["--pasta", str(pasta), "simular"]) == 0
    respostas = iter(["2", "x", "1", "2", "1"])
    monkeypatch.setattr("builtins.input", lambda *_: next(respostas))
    assert cli.main(["--pasta", str(pasta), "jogar", "vaso-rachado", "--jeito", "rainha"]) == 0
    saida = capsys.readouterr().out
    assert "Racharam um vaso" in saida and "vaso-marcado" in saida and "confiança +2" in saida
    monkeypatch.setattr("builtins.input", lambda *_: "")
    assert cli.main(["--pasta", str(pasta), "jogar"]) == 0
    (pasta / "ruim.toml").write_text("[a", encoding="utf-8")
    assert cli.main(["--pasta", str(pasta), "conferir"]) == 1
    assert not (tmp_path / "nao-use.json").exists()


def test_roda_sem_qt():
    codigo = ("import sys; from wired.companhia.dialogo import __main__, conferir, escolha; "
              "sys.exit(any(m.startswith('PySide6') for m in sys.modules))")
    r = subprocess.run([sys.executable, "-B", "-c", codigo], env={"PYTHONPATH": str(RAIZ / "hud")},
                       timeout=60)
    assert r.returncode == 0
