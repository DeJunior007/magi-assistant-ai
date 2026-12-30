"""Os ESTUDOS na RÁDIO AYANAMI: a leitura do ``/ayanami/hoje`` do assist-learn (``learn_hoje``, contra um
servidor falso local), a página do dial em cada estado, a largura das letras e o clique que abre o app."""

from __future__ import annotations

import json
import logging
import sys
import threading
import types
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from PySide6.QtCore import QUrl
from wired import gym_hoje as G
from wired import learn_hoje as LH
from wired import leitor_hoje as LE
from wired import radio_dial as RD
from wired import santuario_textos as T
from wired import tela_santuario as TS

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_check  # noqa: E402

TOKEN = "ald_" + "x" * 43  # falso: o de verdade só vive no config local
LIDA = datetime(2027, 1, 4, 14, 32)
PROXIMO = {"materia": "Matemática", "titulo": "Frações", "minutos": 50, "url": "https://exemplo.test/hoje"}
DIA = {"data": "2027-01-04", "diasParaProva": 307, "sequencia": 3, "blocos": {"feitos": 1, "total": 2},
       "minimoFeito": False, "errosHoje": 0, "proximo": PROXIMO}
FEITO = {**DIA, "blocos": {"feitos": 2, "total": 2}, "minimoFeito": True, "errosHoje": 4, "proximo": None}
COMPRIDO = {**DIA, "sequencia": 99_999, "errosHoje": 99_999,
            "proximo": {**PROXIMO, "materia": "Língua Portuguesa", "titulo": "Funções do 1º grau e gráficos",
                        "minutos": 99_999}}


def hoje(d=DIA) -> LH.Hoje:
    return LH.interpretar(json.dumps(d).encode())


def linhas(pag: tuple) -> list[str]:
    return [s for s, _ in pag]


# ------------------------------------------------------------------ a resposta


def test_leitura_boa():
    assert hoje() == LH.Hoje("2027-01-04", 307, 3, 1, 2, False, 0, LH.Proximo("Matemática", "Frações", 50))
    assert hoje({**DIA, "diasParaProva": None}).dias_para_prova is None
    assert hoje(FEITO).proximo is None


def test_campo_a_mais_e_ignorado():
    h = hoje({**DIA, "email": "x@exemplo.test", "proximo": {**PROXIMO, "nota": 9}})
    assert h == hoje() and "exemplo" not in repr(h)  # nem o endereço da resposta fica


@pytest.mark.parametrize("campo", list(DIA))
def test_campo_a_menos_e_recusado(campo):
    with pytest.raises(ValueError):
        hoje({k: v for k, v in DIA.items() if k != campo})


@pytest.mark.parametrize("ruim", [
    [], {**DIA, "data": "hoje"}, {**DIA, "data": 20270104}, {**DIA, "diasParaProva": -1},
    {**DIA, "sequencia": "3"}, {**DIA, "sequencia": True}, {**DIA, "sequencia": 10**12},
    {**DIA, "sequencia": 1.5}, {**DIA, "blocos": [1, 2]}, {**DIA, "blocos": {"feitos": 1}},
    {**DIA, "minimoFeito": 1}, {**DIA, "errosHoje": None}, {**DIA, "proximo": "Matemática"},
    {**DIA, "proximo": {**PROXIMO, "materia": 1}}, {**DIA, "proximo": {**PROXIMO, "materia": "  "}},
    {**DIA, "proximo": {**PROXIMO, "minutos": None}}, {**DIA, "proximo": {**PROXIMO, "url": "file:///etc"}},
])
def test_formato_errado_e_recusado(ruim):
    with pytest.raises(ValueError):
        hoje(ruim)


def test_texto_enorme_ou_com_quebra_de_linha_e_domado():
    h = hoje({**DIA, "proximo": {**PROXIMO, "titulo": "a\nb\t c " + "x" * 5000}})
    assert h.proximo.titulo.startswith("a b c x") and len(h.proximo.titulo) <= 80


# ------------------------------------------------------------------ o pedido (servidor falso na máquina)


@pytest.fixture
def servidor():
    pedidos: list[tuple[str, str | None]] = []
    resposta = {"codigo": 200, "corpo": json.dumps(DIA).encode(), "para": None}

    class Falso(BaseHTTPRequestHandler):
        def do_GET(self):
            pedidos.append((self.path, self.headers.get("Authorization")))
            self.send_response(resposta["codigo"])
            if resposta["para"]:
                self.send_header("Location", resposta["para"])
            self.send_header("Content-Length", str(len(resposta["corpo"])))
            self.end_headers()
            try:
                self.wfile.write(resposta["corpo"])
            except OSError:
                pass  # o leitor parou no teto

        def log_message(self, *_a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Falso)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_port}"
    yield types.SimpleNamespace(url=url, pedidos=pedidos, resposta=resposta,
                                learn=LH.Learn(LH.Config(TOKEN, url), parede=lambda: LIDA))
    srv.shutdown()
    srv.server_close()


def test_pede_com_o_token_e_guarda_a_hora(servidor):
    assert servidor.learn.ultima() is None and servidor.learn.consultar()
    assert servidor.pedidos == [("/ayanami/hoje", f"Bearer {TOKEN}")]
    assert servidor.learn.ultima() == LE.Leitura(hoje(), LIDA, True)


@pytest.mark.parametrize(("codigo", "corpo"), [
    (401, b"{}"), (500, b"erro"), (200, b"<html>"), (200, b'{"data": '), (200, b"\xff\xfe"),
    (200, b"[" * 60_000),
    (200, json.dumps({**DIA, "enchimento": "x" * LE.LIMITE_CORPO}).encode()),  # passa do teto: chega cortado
])
def test_falha_nao_derruba_nem_loga_o_token(servidor, caplog, codigo, corpo):
    servidor.resposta.update(codigo=codigo, corpo=corpo)
    with caplog.at_level(logging.DEBUG):
        assert not servidor.learn.consultar() and not servidor.learn.consultar()
    assert servidor.learn.ultima() is None  # nunca leu: a estação segue apagada
    assert caplog.text.count("estudos: leitura falhou") == 1  # uma vez só
    assert TOKEN not in caplog.text and servidor.url not in caplog.text
    assert codigo == 200 or str(codigo) in caplog.text


@pytest.mark.parametrize("codigo", [301, 302, 307, 308])
def test_redirecionamento_nao_e_seguido(servidor, codigo):
    servidor.resposta.update(codigo=codigo, para=servidor.url + "/outro")
    assert not servidor.learn.consultar()
    assert [p for p, _ in servidor.pedidos] == ["/ayanami/hoje"]  # o token não foi para o outro endereço


def test_leitura_velha_fica_com_a_hora_dela_e_sem_sinal(servidor):
    agora = [0.0]
    g = LH.Learn(LH.Config(TOKEN, servidor.url), relogio=lambda: agora[0], parede=lambda: LIDA)
    assert g.consultar()
    servidor.resposta["codigo"], agora[0] = 500, LH.VALIDADE_S + 1
    assert not g.consultar()
    assert g.hoje() is None and g.ultima() == LE.Leitura(hoje(), LIDA, False)
    pag = linhas(RD.paginas(hoje=date(2027, 1, 5), learn=g.ultima())["estudos"])
    assert pag == ["ESTUDOS 14:32", "PRÓXIMO 04/01", "Matemática", "Frações", "50 MIN", "SEM SINAL"]


def test_a_thread_le_ao_iniciar_e_para_ao_fechar(servidor):
    leu = threading.Event()
    g = LH.Learn(LH.Config(TOKEN), fonte=lambda _c: (leu.set(), hoje())[1])
    g.iniciar()
    assert leu.wait(5)
    g.fechar()
    g._thread.join(5)
    assert not g._thread.is_alive() and g.ultima().hoje == hoje()


# ------------------------------------------------------------------ o config


def test_config_so_com_token_e_https(tmp_path, caplog):
    c = tmp_path / "config.toml"

    def ler(texto: str):
        c.write_text(texto, encoding="utf-8")
        return LH.ler_config(c)

    assert LH.criar(c) is None  # sem arquivo
    assert ler("[hud]\ntela = 'santuario'\n") is None  # sem [learn]
    assert ler("[learn]\n") is None and ler("learn = 1\n") is None
    assert ler(f"[learn]\ntoken = '{TOKEN}'\n") == LH.Config(TOKEN, LH.URL_PADRAO, LH.APP_PADRAO)
    outro = TOKEN.replace("ald_", "agd_")
    for ruim in (f"token = '{outro}'", f"token = '{TOKEN} x'", "token = 3",
                 f"token = '{TOKEN}'\nurl = 'http://ocr.dekasis.com.br'",
                 f"token = '{TOKEN}'\napp = 'http://localhost:3000/hoje'",
                 f"token = '{TOKEN}'\napp = 'file:///etc/passwd'"):
        assert ler(f"[learn]\n{ruim}\n") is None, ruim
    assert ler(f"[learn]\ntoken = '{TOKEN}\n") is None  # toml torto
    assert "x" * 43 not in caplog.text


def test_as_secoes_do_gym_e_do_learn_nao_se_misturam(tmp_path):
    c = tmp_path / "config.toml"
    agd = TOKEN.replace("ald_", "agd_")
    c.write_text(f"[gym]\ntoken = '{agd}'\n[learn]\ntoken = '{TOKEN}'\n")
    assert G.ler_config(c) == G.Config(agd, G.URL_PADRAO, G.APP_PADRAO)
    assert LH.ler_config(c) == LH.Config(TOKEN)
    c.write_text(f"[gym]\ntoken = '{agd}'\n")
    assert LH.criar(c) is None and isinstance(G.criar(c), G.Gym)


# ------------------------------------------------------------------ a página


def test_pagina_do_proximo_bloco():
    assert RD.pagina_estudos(hoje(), LIDA, True, LIDA.date()) == (
        ("ESTUDOS 14:32", "ay"), ("PRÓXIMO", "aym"), ("Matemática", "ay"), ("Frações", "ay"),
        ("50 MIN", "ay"), ("SEQUÊNCIA 3", "aym"))


def test_pagina_do_dia_feito_com_os_erros_que_voltam():
    def corpo(erros):
        return linhas(RD.pagina_estudos(hoje({**FEITO, "errosHoje": erros})))[1:]

    assert corpo(0) == ["HOJE FEITO", "SEQUÊNCIA 3"]
    assert corpo(1) == ["HOJE FEITO", "1 ERRO VOLTA", "SEQUÊNCIA 3"]
    assert corpo(4) == ["HOJE FEITO", "4 ERROS VOLTAM", "SEQUÊNCIA 3"]
    assert corpo(12) == ["HOJE FEITO", "12 ERROS", "VOLTAM", "SEQUÊNCIA 3"]
    ontem = RD.pagina_estudos(hoje(FEITO), LIDA, False, date(2027, 1, 5))
    assert linhas(ontem)[1] == "FEITO 04/01" and linhas(ontem)[-1] == "SEM SINAL"


def test_dia_sem_bloco_nao_diz_que_foi_feito():
    vazio = {**FEITO, "blocos": {"feitos": 0, "total": 0}, "errosHoje": 0}
    assert linhas(RD.pagina_estudos(hoje(vazio)))[1:] == ["SEM BLOCO HOJE", "SEQUÊNCIA 3"]


def test_os_erros_so_entram_no_bloco_quando_sobra_linha():
    assert "4 ERROS VOLTAM" not in linhas(RD.pagina_estudos(hoje({**DIA, "errosHoje": 4})))
    sem_titulo = {**DIA, "errosHoje": 4, "proximo": {**PROXIMO, "titulo": "matemática"}}  # igual à matéria
    assert linhas(RD.pagina_estudos(hoje(sem_titulo)))[1:] == [
        "PRÓXIMO", "Matemática", "50 MIN", "4 ERROS VOLTAM", "SEQUÊNCIA 3"]


def test_sem_estudos_as_outras_paginas_nao_mudam():
    gym = G.interpretar(json.dumps({
        "dia": "B", "titulo": "Superior", "feito": False, "semana": {"feitos": 2, "planejados": 4},
        "proximo": "Supino reto com barra", "sequencia": 3, "cicloSemana": 3}).encode())
    news = [("16:41", "Kernel 7.3")]
    sem, com = RD.paginas(gym, news), RD.paginas(gym, news, learn=hoje())
    assert set(sem) == {"academia", "noticias"} and set(com) == {"estudos", *sem}
    assert all(com[e] == sem[e] for e in sem)


# ------------------------------------------------------------------ a pintura


def _textos(d: dict, largura: int) -> list[str]:
    dados = {**T.dados_exemplo(), "learn": LE.Leitura(hoje(d), LIDA, True)}
    return [r.texto for r in santuario_check.pintar(largura, largura * 9 // 16, dados, False)[1]
            if r.caixa == "radio" and r.tipo == "texto"]


@pytest.mark.parametrize("largura", [1920, 2560, 3840])
@pytest.mark.parametrize("d", [DIA, FEITO, {**FEITO, "errosHoje": 12}, COMPRIDO,
                               {**COMPRIDO, "proximo": None}])
def test_pagina_dentro_da_caixa(largura, d):
    dados = {**T.dados_exemplo(), "learn": LE.Leitura(hoje(d), LIDA, True)}
    assert santuario_check.conferir(largura, largura * 9 // 16, dados) == []


@pytest.mark.parametrize("largura", [1920, 2560])
def test_o_que_e_fixo_sai_inteiro_e_so_o_nome_comprido_e_cortado(largura):
    textos = _textos(DIA, largura)
    for s in ("ESTUDOS 14:32", "PRÓXIMO", "MATEMÁTICA", "FRAÇÕES", "50 MIN", "SEQUÊNCIA 3 ■"):
        assert s in textos
    assert "4 ERROS VOLTAM" in _textos(FEITO, largura)
    comprido = _textos({**COMPRIDO, "sequencia": 365}, largura)
    assert any(s.startswith("LÍNGUA PORTUG") and s.endswith("…") for s in comprido)  # 14 ou 15 letras
    assert any(s.startswith("FUNÇÕES DO 1º") and s.endswith("…") for s in comprido)
    assert any(s.startswith("SEQUÊNCIA 365") for s in comprido)


# ------------------------------------------------------------------ a tela: acender e clicar


def _tela(estacao="estudos", learn=None, gym=None):
    return types.SimpleNamespace(dial=types.SimpleNamespace(atual=estacao), learn=learn, gym=gym)


def test_o_clique_abre_o_app_do_config_e_nunca_o_da_resposta():
    abertos: list[QUrl] = []
    learn = LH.Learn(LH.Config(TOKEN), fonte=lambda _c: hoje())
    learn.consultar()
    t = _tela(learn=learn)
    assert TS.TelaSantuario.radio_clicavel(t)
    assert TS.TelaSantuario.abrir_estudos(t, lambda u: (abertos.append(u), True)[1])
    assert [u.toString() for u in abertos] == [LH.APP_PADRAO]
    assert not TS.TelaSantuario.abrir_visao(t, 0.0)  # o painel da academia não abre por aqui


def test_o_clique_nas_outras_estacoes_nao_abre_o_navegador():
    learn = LH.Learn(LH.Config(TOKEN), fonte=lambda _c: hoje())
    for t in (_tela("academia", learn, object()), _tela("noticias", learn), _tela(None, learn), _tela()):
        assert not TS.TelaSantuario.abrir_estudos(t, lambda _u: pytest.fail("abriu"))
    assert not TS.TelaSantuario.radio_clicavel(_tela("noticias", learn))
    assert not TS.TelaSantuario.radio_clicavel(_tela())
    assert TS.TelaSantuario.radio_clicavel(_tela("academia", None, object()))


def test_a_estacao_so_acende_depois_da_primeira_leitura_boa():
    learn = LH.Learn(LH.Config(TOKEN), fonte=lambda _c: hoje(), parede=lambda: LIDA)
    snap = types.SimpleNamespace(news=[("16:41", "Kernel 7.3")])
    t = types.SimpleNamespace(gym=None, learn=learn, a_vista=False, dial=RD.Dial(), hover=None,
                              cartaz=types.SimpleNamespace(pecas=types.SimpleNamespace(lacre=False)))
    TS.TelaSantuario._radio_tick(t, snap, 0.0, True)
    assert t.dial.no_ar == ("noticias",) and learn.a_vista is False  # HUD escondido: a leitura espera
    learn.consultar()
    TS.TelaSantuario._radio_tick(t, snap, 1.0, True)
    assert t.dial.no_ar == ("estudos", "noticias") and t.dial.atual == "noticias"
    TS.TelaSantuario._radio_tick(t, snap, RD.TROCA_S + 1.0, True)  # e a troca sozinha passa a contar
    assert t._radio_vis.atual == "estudos" and t._radio_vis.agulha == 0.0
