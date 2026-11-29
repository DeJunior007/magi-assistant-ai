"""J2: cache da loja (appid → gêneros/tags). Nenhum teste usa rede: o `urlopen` é sempre falso."""
import datetime as dt
import io
import json
import threading
import time
import urllib.parse

import pytest

from wired.acessorio_loja import DESLIGAR, Loja, buscar, caminho_cache, caminho_correcoes, ler_correcoes
from wired.acessorio_regra import Info

HOJE = dt.date(2026, 11, 29)

LOJA_OK = {"990080": {"success": True, "data": {
    "name": "Hogwarts Legacy", "short_description": "não deve ir ao cache",
    "genres": [{"id": "1", "description": "Action"}, {"id": "25", "description": "Adventure"},
               {"id": "3", "description": "RPG"}]}}}
SPY_OK = {"appid": 990080, "name": "Hogwarts Legacy", "developer": "x", "price": "5999",
          "tags": {"Magic": 900, "Open World": 1200, "RPG": 800}}


class UrlopenFalso:
    def __init__(self, respostas=None, erro=None, porta: threading.Event | None = None):
        self.respostas = respostas or {}
        self.erro, self.porta = erro, porta
        self.chamadas = []   # (url, headers, timeout)

    def __call__(self, req, timeout=None):
        self.chamadas.append((req.full_url, dict(req.header_items()), timeout))
        if self.porta is not None:
            self.porta.wait(5)
        if self.erro:
            raise self.erro
        host = urllib.parse.urlparse(req.full_url).hostname
        return io.BytesIO(json.dumps(self.respostas[host]).encode())


def ok():
    return UrlopenFalso({"store.steampowered.com": LOJA_OK, "steamspy.com": SPY_OK})


def nova_loja(tmp_path, urlopen, hoje=HOJE, correcoes=None, rede=True):
    return Loja(cache=tmp_path / "cache" / "steam-generos.json",
                correcoes=correcoes or tmp_path / "nao-existe.toml",
                urlopen=urlopen, hoje=lambda: hoje, rede=rede)


def esperar(loja, appid, ate=3.0):
    fim = time.monotonic() + ate
    while time.monotonic() < fim:
        info = loja.info(appid)
        if not loja.ocupada():
            return info
        time.sleep(0.01)
    raise AssertionError("a busca não terminou")


def test_caminhos_fora_do_repo(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "c"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "k"))
    assert caminho_cache() == tmp_path / "c" / "magi" / "steam-generos.json"
    assert caminho_correcoes() == tmp_path / "k" / "magi" / "acessorios.toml"


def test_buscar_so_com_o_appid():
    u = ok()
    assert buscar("990080", u) == {"generos": ["Action", "Adventure", "RPG"],
                                   "tags": ["Open World", "Magic", "RPG"]}   # por votos
    assert len(u.chamadas) == 2
    for url, headers, timeout in u.chamadas:
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        ids = [v for k, vs in q.items() for v in vs if v.isdigit()]
        assert ids == ["990080"]                     # o único número da URL é o appid
        assert "steamid" not in url.lower() and "key" not in q
        assert "Cookie" not in headers and timeout <= 5
    assert u.chamadas[0][0].startswith("https://store.steampowered.com/api/appdetails?appids=990080")
    assert u.chamadas[1][0].startswith("https://steamspy.com/api.php?request=appdetails&appid=990080")


def test_busca_em_thread_cache_sem_nome_e_persistente(tmp_path):
    u = ok()
    loja = nova_loja(tmp_path, u)
    assert loja.info("990080") is None               # primeira vez: pede e volta na hora
    info = esperar(loja, "990080")
    assert info == Info(("Action", "Adventure", "RPG"), ("Open World", "Magic", "RPG"))
    texto = (tmp_path / "cache" / "steam-generos.json").read_text()
    assert json.loads(texto) == {"990080": {"generos": ["Action", "Adventure", "RPG"],
                                            "tags": ["Open World", "Magic", "RPG"], "em": "2026-11-29"}}
    for proibido in ("Hogwarts", "name", "descri", "price", "5999", "developer"):
        assert proibido not in texto
    # outra Loja lê do arquivo, sem rede
    u2 = UrlopenFalso(erro=AssertionError("não devia buscar"))
    loja2 = nova_loja(tmp_path, u2)
    assert loja2.info("990080") == info and not loja2.ocupada() and u2.chamadas == []


def test_thread_da_interface_nunca_bloqueia(tmp_path):
    porta = threading.Event()
    u = UrlopenFalso({"store.steampowered.com": LOJA_OK, "steamspy.com": SPY_OK}, porta=porta)
    loja = nova_loja(tmp_path, u)
    t0 = time.monotonic()
    for _ in range(50):
        assert loja.info("990080") is None
    assert time.monotonic() - t0 < 0.5               # a rede está "travada" e a interface segue
    assert loja.ocupada()
    porta.set()
    assert esperar(loja, "990080") is not None
    assert len(u.chamadas) == 2                      # um pedido só, apesar das 50 leituras


def test_falha_tenta_de_novo_depois_de_1_dia(tmp_path):
    u = UrlopenFalso(erro=OSError("timeout"))
    loja = nova_loja(tmp_path, u)
    assert esperar(loja, "990080") is None
    dados = json.loads((tmp_path / "cache" / "steam-generos.json").read_text())
    assert dados == {"990080": {"falhou": "2026-11-29"}}
    assert loja.info("990080") is None and not loja.ocupada()          # mesmo dia: não tenta
    amanha = nova_loja(tmp_path, ok(), hoje=HOJE + dt.timedelta(days=1))
    assert esperar(amanha, "990080").generos == ("Action", "Adventure", "RPG")


def test_meia_resposta_nao_entra(tmp_path):
    u = UrlopenFalso({"store.steampowered.com": LOJA_OK})   # o SteamSpy "cai"
    loja = nova_loja(tmp_path, u)
    assert esperar(loja, "990080") is None
    assert "generos" not in json.loads((tmp_path / "cache" / "steam-generos.json").read_text())["990080"]


def test_validade_30_dias(tmp_path):
    arq = tmp_path / "cache" / "steam-generos.json"
    arq.parent.mkdir()
    arq.write_text(json.dumps({"990080": {"generos": ["Sports"], "tags": [], "em": "2026-10-29"}}))
    u = ok()
    loja = nova_loja(tmp_path, u)
    assert loja.info("990080") == Info(("Sports",), ())   # vencido: ainda serve enquanto busca
    assert esperar(loja, "990080").generos == ("Action", "Adventure", "RPG")
    arq.write_text(json.dumps({"990080": {"generos": ["Sports"], "tags": [], "em": "2026-10-31"}}))
    u2 = ok()
    loja2 = nova_loja(tmp_path, u2)
    assert loja2.info("990080") == Info(("Sports",), ()) and not loja2.ocupada()
    assert u2.chamadas == []


def test_sem_rede_e_appid_invalido(tmp_path, monkeypatch):
    u = UrlopenFalso(erro=AssertionError("não devia buscar"))
    monkeypatch.setenv("MAGI_NO_STEAM_LOJA", "1")
    loja = Loja(cache=tmp_path / "c.json", correcoes=tmp_path / "x.toml", urlopen=u, hoje=lambda: HOJE)
    assert loja.info("990080") is None and not loja.ocupada()
    loja = nova_loja(tmp_path, u)
    for ruim in ("", "abc", "12&steamid=7", "../1", "1 2", "１２"):
        assert loja.info(ruim) is None
    assert not loja.ocupada() and u.chamadas == []


def test_correcoes_locais(tmp_path):
    toml = tmp_path / "acessorios.toml"
    toml.write_text('desligar = ["730"]\n\n[appid]\n"9000002" = "fazenda"\n"9000003" = "nao-existe"\n'
                    '"9000004" = "desligar"\n')
    assert ler_correcoes(toml) == {"730": DESLIGAR, "9000002": "fazenda", "9000004": DESLIGAR}
    loja = nova_loja(tmp_path, ok(), correcoes=toml, rede=False)
    assert loja.correcao("9000002") == "fazenda"
    assert loja.correcao(730) == DESLIGAR
    assert loja.correcao("9000003") is None
    (tmp_path / "ruim.toml").write_text("isto não é toml = = =")
    assert ler_correcoes(tmp_path / "ruim.toml") == {}


@pytest.fixture(autouse=True)
def _sem_rede_de_verdade(monkeypatch):
    def proibido(*a, **k):
        raise AssertionError("teste tentou usar a rede")
    monkeypatch.setattr("urllib.request.urlopen", proibido)
