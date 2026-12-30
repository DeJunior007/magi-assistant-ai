"""A energia do PC no HUD (frente "energia"): RAPL e hwmon de mentira, nada do PC de verdade nem do home."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest
from wired import energia as EN

BOOT = 1_000_000.0
FAIXA = 262_143_328_850  # a do i5 desta família: ~262 kJ


def _rapl(raiz: Path, uj: int, faixa: int = FAIXA, nome: str = "package-0") -> Path:
    d = raiz / "intel-rapl:0"
    d.mkdir(parents=True, exist_ok=True)
    (d / "name").write_text(nome + "\n")
    (d / "max_energy_range_uj").write_text(f"{faixa}\n")
    (d / "energy_uj").write_text(f"{uj}\n")
    core = raiz / "intel-rapl:0:0"  # o domínio "core" não conta (já está dentro do pacote)
    core.mkdir(exist_ok=True)
    (core / "name").write_text("core\n")
    (core / "max_energy_range_uj").write_text(f"{faixa}\n")
    (core / "energy_uj").write_text("5\n")
    return d / "energy_uj"


def _gpu(raiz: Path, uw: int, nome: str = "amdgpu", arq: str = "power1_average") -> Path:
    d = raiz / "hwmon5"
    d.mkdir(parents=True, exist_ok=True)
    (d / "name").write_text(nome + "\n")
    (d / arq).write_text(f"{uw}\n")
    outro = raiz / "hwmon1"
    outro.mkdir(exist_ok=True)
    (outro / "name").write_text("nvme\n")
    return d / arq


@pytest.fixture
def pc(tmp_path):
    """Um PC de mentira: (contador da CPU, potência da GPU, arquivo de estado, fábrica de Energia)."""
    cont = _rapl(tmp_path / "powercap", 0)
    gpu = _gpu(tmp_path / "hwmon", 30_000_000)
    estado = tmp_path / "estado" / "energia.json"

    def nova(cfg: EN.Config | None = None, boot: float = BOOT) -> EN.Energia:
        return EN.Energia(caminho=estado, rapl=EN.Rapl(tmp_path / "powercap"),
                          gpu=EN.GpuHwmon(tmp_path / "hwmon"),
                          config=cfg or EN.Config(modo="cpu_gpu"), boot=boot)

    return cont, gpu, estado, nova


def test_fontes_acham_so_o_pacote_e_a_placa(tmp_path):
    cont = _rapl(tmp_path / "pc", 1_500_000)
    r = EN.Rapl(tmp_path / "pc")
    assert r.ok and len(r.zonas) == 1 and r.ler() == (1_500_000,)
    assert r.faixa_j == pytest.approx(FAIXA / 1e6)
    cont.write_text("garbage\n")
    assert r.ler() is None
    g = EN.GpuHwmon(tmp_path / "hw")
    assert not g.ok and g.watts() is None
    _gpu(tmp_path / "hw", 45_000_000, arq="power1_input")
    g = EN.GpuHwmon(tmp_path / "hw")
    assert g.ok and g.watts() == pytest.approx(45.0)


def test_rapl_volta_do_contador(tmp_path):
    _rapl(tmp_path, 0, faixa=1_000_000)
    r = EN.Rapl(tmp_path)
    assert r.delta_j((900_000,), (100_000,)) == pytest.approx(0.2)
    assert r.delta_j((100_000,), (400_000,)) == pytest.approx(0.3)


def test_sem_fonte_nao_liga(tmp_path):
    e = EN.Energia(caminho=tmp_path / "e.json", rapl=EN.Rapl(tmp_path / "nada"), gpu=None, boot=BOOT)
    assert not e.ok
    e.poll(1.0, BOOT + 10)
    assert e.leitura() is None


def test_integra_cpu_pelo_contador_e_gpu_pelas_leituras(pc):
    cont, gpu, _, nova = pc
    cont.write_text(f"{10 * 50 * 10**6}\n")  # 50 W desde o boot, 10 s depois
    e = nova()
    e.poll(100.0, BOOT + 10)  # primeira leitura: o boot até aqui sai do contador
    assert e.cpu_j == pytest.approx(500.0)
    for i in range(1, 6):  # 10 s medidos: CPU a 60 W, GPU a 30 W
        cont.write_text(f"{(500 + 60 * 2 * i) * 10**6}\n")
        e.poll(100.0 + 2 * i, BOOT + 10 + 2 * i)
    lt = e.leitura()
    assert lt.cpu_w == pytest.approx(60.0) and lt.gpu_w == pytest.approx(30.0)
    assert lt.agora_w == pytest.approx(90.0) and not lt.estimado
    assert e.cpu_j == pytest.approx(500.0 + 600.0)
    assert e.medido_s == pytest.approx(10.0) and e.estimado_s == pytest.approx(10.0)
    # a GPU dos 10 s antes do HUD entra pela média medida (30 W) assim que houver 30 s medidos; até lá, pela
    # de agora
    assert lt.kwh * 3.6e6 == pytest.approx(1100 + 30 * 10 + 30 * 10)
    assert lt.media_w == pytest.approx((1100 + 600) / 20)


def test_le_no_maximo_a_cada_intervalo(pc, monkeypatch):
    _, _, _, nova = pc
    e = nova()
    lidas = []
    orig = e.rapl.ler
    monkeypatch.setattr(e.rapl, "ler", lambda: lidas.append(1) or orig())
    for i in range(10):
        e.poll(100.0 + i, BOOT + 10 + i)  # o HUD chama a 1 Hz
    assert len(lidas) == 5


def test_modo_pc_estima_resto_e_fonte(pc):
    cont, _, _, nova = pc
    e = nova(EN.Config(modo="pc", resto_w=30.0, eficiencia=0.9))
    e.poll(100.0, BOOT + 0.0)
    cont.write_text(f"{60 * 2 * 10**6}\n")
    e.poll(102.0, BOOT + 2.0)
    lt = e.leitura()
    assert lt.estimado
    assert lt.agora_w == pytest.approx((60 + 30 + 30) / 0.9)
    assert lt.kwh * 3.6e6 == pytest.approx((120 + 60 + 30 * 2) / 0.9)
    assert EN.textos(lt)["watts"] == "~133 W"


def test_custo_so_com_tarifa(pc):
    _, _, _, nova = pc
    e = nova()
    e.poll(100.0, BOOT + 3600)
    assert e.leitura().custo is None and EN.textos(e.leitura())["custo"] == ""
    e2 = nova(EN.Config(modo="cpu_gpu", tarifa=0.9))
    e2.poll(100.0, BOOT + 3600)
    lt = e2.leitura()
    assert lt.custo == pytest.approx(lt.kwh * 0.9)
    assert EN.textos(lt)["custo"].startswith("R$ ") and "," in EN.textos(lt)["custo"]


def test_sobrevive_ao_reinicio_e_tapa_o_buraco(pc):
    cont, _, estado, nova = pc
    e = nova()
    e.poll(100.0, BOOT + 10)
    for i in range(1, 31):  # 60 s medidos a 40 W de CPU e 30 W de GPU
        cont.write_text(f"{(e.rapl.ler()[0]) + 40 * 2 * 10**6}\n")
        e.poll(100.0 + 2 * i, BOOT + 10 + 2 * i)
    e.gravar(BOOT + 70)
    antes = e.cpu_j + e.gpu_j
    d = json.loads(estado.read_text())
    assert d["boot"] == BOOT and d["medido_s"] == pytest.approx(60.0)
    assert not list(estado.parent.glob("*.tmp"))  # atômico: nada de temporário largado
    # o HUD fica 100 s fechado; a CPU gasta 50 W nesse tempo (o contador anda), a GPU some da conta
    cont.write_text(f"{e.rapl.ler()[0] + 100 * 50 * 10**6}\n")
    e2 = nova()
    e2.poll(5.0, BOOT + 170)  # outro processo: o relógio monotônico recomeça
    assert e2.medido_s == pytest.approx(60.0) and e2.estimado_s == pytest.approx(10 + 100)
    assert e2.cpu_j == pytest.approx(e.cpu_j + 5000.0)  # o contador mediu o buraco
    assert e2.gpu_j == pytest.approx(e.gpu_j + 30.0 * 100)  # a GPU pela média medida
    assert e2.cpu_j + e2.gpu_j > antes


def test_buraco_longo_demais_para_o_contador_vai_pela_media(pc):
    cont, _, _, nova = pc
    e = nova()
    e.poll(100.0, BOOT + 10)
    for i in range(1, 31):
        cont.write_text(f"{(e.rapl.ler()[0]) + 40 * 2 * 10**6}\n")
        e.poll(100.0 + 2 * i, BOOT + 10 + 2 * i)
    e.gravar()
    cpu0 = e.cpu_j
    e2 = nova()
    gap = 2 * 3600  # 2 h: o contador pode ter dado várias voltas
    e2.poll(5.0, BOOT + 70 + gap)
    assert e2.cpu_j == pytest.approx(cpu0 + 40.0 * gap)


def test_outro_boot_comeca_do_zero(pc):
    cont, _, estado, nova = pc
    e = nova()
    e.poll(100.0, BOOT + 10)
    e.gravar()
    cont.write_text(f"{5 * 20 * 10**6}\n")
    e2 = nova(boot=BOOT + 50_000)
    e2.poll(1.0, BOOT + 50_005)
    assert e2.cpu_j == pytest.approx(100.0) and e2.estimado_s == pytest.approx(5.0)


def test_contador_que_nao_zerou_no_boot_nao_vale(pc):
    """Reinício a quente: o contador vem alto demais para o tempo desde o boot; a CPU espera a média."""
    cont, _, _, nova = pc
    cont.write_text(f"{200_000 * 10**6}\n")  # 200 kJ em 10 s = 20 kW: impossível
    e = nova()
    e.poll(100.0, BOOT + 10)
    assert e.cpu_j == 0.0 and e.pend_cpu == pytest.approx(10.0)


def test_estado_ilegivel_nao_derruba(pc):
    _, _, estado, nova = pc
    estado.parent.mkdir(parents=True)
    estado.write_text("{isto não é json")
    e = nova()
    e.poll(100.0, BOOT + 10)
    assert e.leitura() is not None


def test_gravar_em_pasta_sem_permissao_nao_levanta(tmp_path, pc):
    _, _, _, nova = pc
    e = nova()
    e.caminho = Path("/nonexistent/energia.json")
    e.poll(100.0, BOOT + 10)
    e.gravar()  # nada levanta


def test_config(tmp_path):
    cfg = tmp_path / "config.toml"
    assert EN.ler_config(tmp_path / "nao-existe.toml") == EN.Config()
    cfg.write_text("[hud]\nenergia = false\n")
    assert EN.ler_config(cfg).modo is None
    cfg.write_text('[hud]\nenergia = "cpu_gpu"\nenergia_tarifa = 0.95\nenergia_resto_w = 45\n'
                   "energia_eficiencia = 2\n")
    c = EN.ler_config(cfg)
    assert c.modo == "cpu_gpu" and c.tarifa == pytest.approx(0.95) and c.resto_w == 45
    assert c.eficiencia == EN.EFICIENCIA  # fora da faixa: o padrão
    cfg.write_text('[hud]\nenergia = "qualquer"\n')
    assert EN.ler_config(cfg).modo == "pc"


def test_textos():
    assert EN.kwh(0.4249) == "0,42 KWH" and EN.kwh(12.34) == "12,3 KWH" and EN.kwh(123.4) == "123 KWH"
    assert EN.reais(1.349) == "R$ 1,35"
    t = EN.textos(None)
    assert t["agora"] == "– –" and t["amperes"] == ""
    lt = EN.Leitura(142.4, 118.0, 1.42, None, 60.0, 30.0, True, BOOT)
    t = EN.textos(lt)
    assert t["agora"] == "~142 W" and t["media"] == "MÉD 118 W" and t["desde"].startswith("DESDE ")
    assert t["kwh"] == "1,42 KWH" and t["amperes"] == ""  # sem tensão, sem ampères


def test_arredonda_como_na_escola_e_com_virgula():
    # o format do Python arredonda o meio para o par (0,25 -> 0,2); na tela, o meio sobe
    assert EN.numero(0.25, 1) == "0,3" and EN.numero(0.35, 1) == "0,4" and EN.numero(2.5, 0) == "3"
    assert EN.numero(1.2677, 1) == "1,3" and EN.numero(0.045, 2) == "0,05" and EN.numero(1234.5, 0) == "1235"
    assert EN.watts(160.5, True) == "~161 W" and EN.watts(160.4, False) == "160 W"
    assert EN.kwh(0.035) == "0,04 KWH" and EN.kwh(9.996) == "10,0 KWH" and EN.kwh(99.96) == "100 KWH"
    assert EN.reais(0.125) == "R$ 0,13"
    assert "." not in EN.kwh(3.14159) + EN.amperes(3.14159, False) + EN.reais(3.14159)


def test_amperes_com_127_volts():
    lt = EN.Leitura(161.0, 136.0, 0.04, None, 80.0, 31.0, True, BOOT, tensao=127.0)
    assert lt.amperes == pytest.approx(161 / 127)
    t = EN.textos(lt)
    # o "~" dos watts vale para os dois: os ampères são watts ÷ tensão (não há sensor de corrente)
    assert t["amperes"] == "1,3 A" and t["agora"] == "~161 W · 1,3 A"
    assert EN.textos(replace(lt, agora_w=1600.0))["amperes"] == "12,6 A"
    assert EN.textos(replace(lt, agora_w=12700.0))["amperes"] == "100 A"
    assert EN.textos(replace(lt, agora_w=None))["amperes"] == ""
    # no "cpu_gpu" os watts são medidos (sem "~"), mas os ampères continuam uma conta: levam o "~" deles
    assert EN.textos(replace(lt, estimado=False))["agora"] == "161 W · ~1,3 A"
    assert EN.textos(replace(lt, tensao=None))["agora"] == "~161 W"


def test_leitura_leva_a_tensao_do_config(pc):
    cont, _, _, nova = pc
    e = nova(EN.Config(modo="pc", resto_w=30.0, eficiencia=0.9))  # a tensão padrão: 127 V
    e.poll(100.0, BOOT + 0.0)
    cont.write_text(f"{60 * 2 * 10**6}\n")
    e.poll(102.0, BOOT + 2.0)
    lt = e.leitura()
    assert lt.tensao == 127.0 and lt.amperes == pytest.approx((60 + 30 + 30) / 0.9 / 127)
    assert EN.textos(lt)["agora"] == "~133 W · 1,0 A"
    e2 = nova(EN.Config(modo="pc", tensao=220.0))
    e2.poll(100.0, BOOT + 0.0)
    cont.write_text(f"{2 * 60 * 2 * 10**6}\n")
    e2.poll(102.0, BOOT + 2.0)
    assert e2.leitura().amperes == pytest.approx(e2.leitura().agora_w / 220)


def test_config_da_tensao(tmp_path):
    cfg = tmp_path / "config.toml"
    assert EN.Config().tensao == 127.0 and EN.TENSAO_V == 127.0
    cfg.write_text("[hud]\nenergia_tensao = 127\n")
    assert EN.ler_config(cfg).tensao == 127.0
    cfg.write_text("[hud]\nenergia_tensao = 220\n")
    assert EN.ler_config(cfg).tensao == 220.0
    cfg.write_text("[hud]\nenergia_tensao = 115.5\n")
    assert EN.ler_config(cfg).tensao == 115.5
    for desliga in ("false", "0"):
        cfg.write_text(f"[hud]\nenergia_tensao = {desliga}\n")
        assert EN.ler_config(cfg).tensao is None
    for ruim in ("12", "1000", '"127"', "true"):  # fora da faixa ou não é número: os 127 V
        cfg.write_text(f"[hud]\nenergia_tensao = {ruim}\n")
        assert EN.ler_config(cfg).tensao == 127.0
    cfg.write_text("[hud]\nenergia = false\n")
    assert EN.ler_config(cfg).tensao == 127.0


def test_config_exemplo_documenta_a_tensao():
    raiz = Path(__file__).resolve().parents[2]
    texto = (raiz / "config.example.toml").read_text(encoding="utf-8")
    assert "# energia_tensao = 127" in texto and "ampères" in texto


def test_pedaco_da_direita_alterna():
    assert EN.fase_fim(0.0, False) == ("kwh", 8.0)
    assert EN.fase_fim(7.99, False) == ("kwh", 8.0)
    assert EN.fase_fim(8.0, False) == ("desde", 12.0)
    assert EN.fase_fim(12.0, False) == ("kwh", 20.0)
    assert EN.fase_fim(12.0, True) == ("custo", 16.0)  # com tarifa, o custo entra na roda
    assert EN.fase_fim(16.0, True) == ("kwh", 24.0)


def _lt(w: float, kwh: float = 1.0) -> EN.Leitura:
    return EN.Leitura(w, 100.0, kwh, None, w - 40, 40.0, True, BOOT)


def test_mostrador_aparece_escrevendo_e_termina_no_tcham():
    m = EN.Mostrador()
    m.tick(None, 0.0, False)  # primeira pintura: sem leitura ainda
    sujo, prazo = m.tick(_lt(100), 1.0, False)  # a linha aparece
    assert sujo and prazo == pytest.approx(1.1)
    _, f, tcham = m.mostra()
    assert f == 0.0 and not tcham
    m.tick(_lt(100), 1.3, False)
    assert 0 < m.mostra()[1] < 1
    m.tick(_lt(100), 1.7, False)
    assert m.mostra()[1:] == (1.0, True)  # o tcham
    m.tick(_lt(100), 2.0, False)
    assert m.mostra()[1:] == (1.0, False)
    assert m.tick(_lt(100), 2.5, False) == (False, float("inf"))  # parado: nada a repintar
    assert EN.escrever("~100 W", 0.5, False) == "~10" and EN.escrever("X", 1.0, True) == "X ◆"


def test_mostrador_rola_os_numeros():
    m = EN.Mostrador()
    m.tick(_lt(100), 0.0, True)
    sujo, prazo = m.tick(_lt(200), 10.0, False)
    assert sujo and prazo < float("inf")
    m.tick(_lt(200), 10.2, False)
    meio = m.mostra()[0].agora_w
    assert 100 < meio < 200
    m.tick(_lt(200), 10.5, False)
    assert m.mostra()[0].agora_w == 200


def test_mostrador_quieto_troca_direto():
    m = EN.Mostrador()
    m.tick(_lt(100), 0.0, True)
    m.tick(_lt(200), 10.0, True)  # jogo aberto
    assert m.mostra()[0].agora_w == 200 and m.mostra()[1:] == (1.0, False)


def test_mostrador_so_rola_quando_o_texto_muda():
    m = EN.Mostrador()
    m.tick(_lt(100.1), 0.0, True)
    sujo, prazo = m.tick(_lt(100.2), 10.0, False)  # "~100 W" nos dois: nada rola
    assert prazo == float("inf")


def test_nvml_de_mentira():
    import ctypes

    class Lib:
        def nvmlInit_v2(self):
            return 0

        def nvmlDeviceGetCount_v2(self, n):
            ctypes.cast(n, ctypes.POINTER(ctypes.c_uint))[0] = 1
            return 0

        def nvmlDeviceGetHandleByIndex_v2(self, i, h):
            return 0

        def nvmlDeviceGetPowerUsage(self, h, mw):
            ctypes.cast(mw, ctypes.POINTER(ctypes.c_uint))[0] = 215_500
            return 0

    n = EN.Nvml(Lib())
    assert n.ok and n.watts() == pytest.approx(215.5)


def test_mostrador_vaivem_miudo_troca_direto():
    m = EN.Mostrador()
    m.tick(_lt(150), 0.0, True)
    assert m.tick(_lt(152), 10.0, False)[1] == float("inf")  # 2 W: direto
    assert m.tick(_lt(170), 20.0, False)[1] < float("inf")  # salto: rola
    m.tick(_lt(170), 21.0, False)
    assert m.tick(_lt(170, kwh=1.5), 30.0, False)[1] < float("inf")  # o kWh mudou: rola


# ------------------------------------------------------------------ a linha no NETWORK (lugar A)

LINHA = EN.Leitura(161.0, 136.0, 0.04, None, 80.0, 31.0, True, BOOT, tensao=127.0)


def _v(chave, lt, **dados):
    from datetime import datetime

    from wired import main_screen as ms
    from wired import santuario_textos as ST

    return ST.valor(chave, ms.Snapshot(energia=lt), dados, datetime(2026, 12, 6, 12, 0))


def test_linha_do_network_com_amperes_e_o_pedaco_da_direita():
    assert _v("energia.rot", LINHA) == ("ENERGIA", None)
    assert _v("energia.agora", LINHA)[0] == "~161 W · 1,3 A"
    assert _v("energia.media", LINHA)[0] == "MÉD 136 W"
    assert _v("energia.fim", LINHA) == ("0,04 KWH", None)
    assert _v("energia.fim", LINHA, energia_fim=("desde", 1.0, False))[0].startswith("DESDE ")
    assert _v("energia.fim", LINHA, energia_fim=("desde", 1.0, False))[1] == "mu"
    assert _v("energia.fim", LINHA, energia_fim=("kwh", 0.5, False))[0] == "0,04"  # apagando/escrevendo
    assert _v("energia.fim", LINHA, energia_fim=("kwh", 1.0, True)) == ("0,04 KWH", "ti")  # o tcham da troca
    assert _v("energia.fim", LINHA, energia_fim=("custo", 1.0, False))[0] == "0,04 KWH"  # sem tarifa: o kWh
    # a aparição: escrita letra por letra e o ◆
    assert _v("energia.agora", LINHA, energia_mostra=(LINHA, 0.5, False))[0] == "~161 W "
    assert _v("energia.fim", LINHA, energia_mostra=(LINHA, 1.0, True)) == ("◆", "ti")
    assert _v("energia.agora", None)[0] == "– –" and _v("energia.fim", None)[0] == "– –"


def test_layout_so_o_lugar_a():
    from wired import santuario_layout as L

    chaves = [t.chave for t in L.TEXTOS if t.chave and t.chave.startswith("energia.")]
    assert chaves == ["energia.rot", "energia.agora", "energia.media", "energia.fim"]
    assert not hasattr(L, "LUGAR_ENERGIA")
    # o rodapé fica como era; (2026-12-06) com o "LEARNING · " clicável antes dele (``learning_rodape``)
    assert L.RODAPE_DIREITA == "META+M · CONDESSA · PIXEL EDITION"
    assert any(t.chave == "rodape.direita" for t in L.TEXTOS)


@pytest.mark.parametrize("larg", [1920, 2560, 3840])
@pytest.mark.parametrize("lt", [LINHA, replace(LINHA, agora_w=455.0, media_w=388.0, kwh=12.34),
                                replace(LINHA, agora_w=1599.0, media_w=1599.0, kwh=123.4, custo=123.45)])
def test_linha_cabe_sem_cortar_nem_encolher(larg, lt):
    from PySide6.QtGui import QImage, QPainter
    from wired import santuario_layout as L
    from wired import santuario_textos as ST

    for fase in ("kwh", "desde", "custo"):
        dados = {**ST.dados_exemplo(), "energia": lt, "energia_fim": (fase, 1.0, False)}
        img = QImage(larg, larg * 9 // 16, QImage.Format.Format_RGB32)
        p = QPainter(img)
        regs = ST.desenhar(p, larg / 1920, dados, {"rede"})
        p.end()
        y = max(r.rect.top() for r in regs if r.tipo == "texto")
        linha = sorted((r for r in regs if r.tipo == "texto" and r.rect.top() >= y - 4),
                       key=lambda r: r.rect.x())
        assert [r.texto for r in linha] == [r.pedido for r in linha]  # nada cortado com "…"
        assert {r.px for r in linha} == {L.px_fonte(2, larg)}  # e nada encolhido
        for a, b in zip(linha, linha[1:], strict=False):
            assert a.rect.right() + L.px_fonte(2, larg) // 2 < b.rect.left(), (a.texto, b.texto)
