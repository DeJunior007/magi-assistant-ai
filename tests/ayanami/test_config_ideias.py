"""CA-I1 (ideias-assistente spec §1, DSI11): seções novas, padrões da tabela, ``[casa]`` com 3 casas
e nenhum segredo no toml de exemplo nem no ``repr`` da config."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

from ayanami import config
from ayanami.config import ConfigError

RAIZ = Path(__file__).resolve().parents[2]
EXEMPLO = RAIZ / "deploy" / "ayanami" / "ayanami.example.toml"
ENV_EXEMPLO = RAIZ / "deploy" / "ayanami" / "env.example"
SECOES = ("porteiro", "casa", "clima", "agenda", "desejos", "steam", "tmdb", "anilist", "lastfm",
          "notas", "revisao", "gastos", "rastreio", "voz_humor", "tuya")
SEM_LIGADO = ("casa", "notas")  # a tabela da §1 não dá ``ligado`` a estas
SEGREDOS = ("ICAL_URL", "ICAL_ANIVERSARIOS_URL", "ITAD_CHAVE", "TMDB_CHAVE", "ANILIST_TOKEN",
            "LASTFM_CHAVE", "NOTAS_CHAVE_CIFRA", "TUYA_CHAVES")


def _dados() -> dict:
    return tomllib.loads(EXEMPLO.read_text(encoding="utf-8"))


def _base(**secoes: dict) -> dict:
    return {"geral": {"url_base": "https://x.exemplo"}, **secoes}


def test_exemplo_carrega_com_todas_as_secoes_iguais_aos_padroes():
    dados = _dados()
    assert set(SECOES) <= set(dados)
    cfg, padrao = config.de_dict(dados), config.de_dict(_base())
    for nome in SECOES:
        assert getattr(cfg, nome) == getattr(padrao, nome), nome


def test_padroes_da_tabela():
    c = config.de_dict(_base())
    p = c.porteiro
    assert (p.ligado, p.cota_dia, p.intervalo_min, p.teclado_rajada_por_s, p.ocioso_brecha_s,
            p.retencao_log_dias) == (True, 6, 20, 4, 90, 30)
    assert c.casa.histerese_s == 180
    assert (c.clima.chuva_pct, c.clima.calor_c, c.clima.frio_c, c.clima.vento_kmh) == (60, 33, 12, 40)
    assert c.agenda.aviso_min == 60
    assert (c.desejos.intervalo_h, c.desejos.lojas_no_pc) == (6, ())
    assert c.tmdb.servicos == ()
    assert (c.notas.teto_originais_gb, c.notas.aviso_pct, c.notas.dir_originais) == (5, 80, "/dados/notas")
    assert c.revisao.por_dia == 5
    assert c.gastos.retencao_meses == 24
    assert (c.rastreio.intervalo_h, c.rastreio.parado_dias) == (3, 4)
    assert c.voz_humor.humor == {}
    assert c.tuya.dispositivos == ()


@pytest.mark.parametrize("nome", [s for s in SECOES if s not in ("porteiro", *SEM_LIGADO)])
def test_dsi11_nasce_desligado(nome):
    assert getattr(config.de_dict(_base()), nome).ligado is False
    assert _dados()[nome]["ligado"] is False


def test_dsi11_casa_nasce_sem_dado_real_e_sem_sonda():
    c = config.de_dict(_dados()).casa
    assert (c.cep, c.uf, c.municipio, c.lat, c.lon, c.host_sonda) == ("00000-000", "", "", 0.0, 0.0, "")
    assert config.de_dict(_dados()).steam.steamid == "0"


def test_lat_lon_arredondados_na_carga():
    c = config.de_dict(_base(casa={"lat": -23.5613499, "lon": -46.6565123, "host_sonda": "tv"})).casa
    assert (c.lat, c.lon, c.host_sonda) == (-23.561, -46.657, "tv")


def test_voz_humor_e_tuya_aceitam_o_formato_da_tabela():
    humor = {"calma": {"mistura": "af_a", "speed": 0.9, "volume": 0.8}}
    tuya = [{"id": "x", "nome": "abajur", "ip": "exemplo.invalid"}]
    c = config.de_dict(_base(voz_humor={"humor": humor}, tuya={"dispositivos": tuya}, tmdb={"servicos": [8]}))
    assert c.voz_humor.humor == humor
    assert c.tuya.dispositivos == (tuya[0],)
    assert c.tmdb.servicos == (8,)


@pytest.mark.parametrize(
    ("secoes", "caminho"),
    [
        ({"casa": {"cep": "123"}}, "casa.cep"),
        ({"casa": {"uf": "sao paulo"}}, "casa.uf"),
        ({"casa": {"lat": 91}}, "casa.lat"),
        ({"casa": {"host_sonda": "roteador"}}, "casa.host_sonda"),
        ({"steam": {"steamid": "abc"}}, "steam.steamid"),
        ({"tmdb": {"servicos": ["netflix"]}}, "tmdb.servicos"),
        ({"tmdb": {"servicos": [0]}}, "tmdb.servicos"),
        ({"porteiro": {"cota_dia": -1}}, "porteiro.cota_dia"),
        ({"clima": {"chuva_pct": 101}}, "clima.chuva_pct"),
        ({"notas": {"dir_originais": "relativo"}}, "notas.dir_originais"),
        ({"voz_humor": {"humor": {"calma": {"speed": 1.0}}}}, "voz_humor.humor"),
        ({"tuya": {"dispositivos": [{"id": "x"}]}}, "tuya.dispositivos"),
        ({"agenda": {"ical_url": "https://exemplo.invalid/a.ics"}}, "agenda.ical_url"),  # segredo é do .env
    ],
)
def test_valores_invalidos_dao_config_error(secoes, caminho):
    with pytest.raises(ConfigError) as e:
        config.de_dict(_base(**secoes))
    assert e.value.caminho == caminho


def test_segredos_fora_do_toml_e_do_repr():
    assert {n for ns in config.SEGREDOS_IDEIAS.values() for n in ns} == set(SEGREDOS)
    assert set(SEGREDOS) <= set(config.NOMES_SEGREDOS)
    texto = EXEMPLO.read_text(encoding="utf-8")
    atribuidos = {k.lower() for k in re.findall(r"^\s*#?\s*([A-Za-z_]+)\s*=", texto, re.M)}
    assert not {n.lower() for n in SEGREDOS} & atribuidos
    r = repr(config.de_dict(_dados()))
    for nome in SEGREDOS:
        assert nome not in r and nome.lower() not in r


def test_env_example_traz_os_nomes_vazios():
    linhas = dict(ln.split("=", 1) for ln in ENV_EXEMPLO.read_text().splitlines()
                  if ln and not ln.startswith("#"))
    for nome in SEGREDOS:
        assert linhas[nome] == "", nome


def test_valor_falso_de_segredo_nao_aparece_no_repr():
    falso = "valor-falso-xyz"
    s = config.ler_segredos(config.de_dict(_base()), env={n: falso for n in SEGREDOS})
    assert all(s.get(n) == falso for n in SEGREDOS)
    assert falso not in repr(s) and falso not in str(s)


def test_segredo_vazio_conta_como_ausente_e_nao_derruba_o_boot():
    s = config.ler_segredos(config.de_dict(_base()), env={n: "" for n in SEGREDOS})
    assert not set(SEGREDOS) & set(s.presentes)
    assert not set(SEGREDOS) & set(s.faltando)
    assert s.desligadas == ("email", "rss")  # lista da plataforma intacta
