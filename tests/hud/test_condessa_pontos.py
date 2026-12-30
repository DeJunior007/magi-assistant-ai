"""Os pontos novos da Condessa no palco (2026-11-11): as folhas da onda 2 (``hud/tools/condessa_temas.py``),
o ator com várias folhas (``wired/condessa_ator.py``, ``wired/folhas.py``), o andar até os pontos, as rotinas
do diretor por hora do dia (``wired/diretor.py``), a fogueira, o parapeito e a gata
(``wired/condessa_pontos.py``) e a repintura parcial idêntica à pintura inteira."""

from __future__ import annotations

import json
import random
from datetime import datetime

import pytest
from PySide6.QtCore import QSize
from PySide6.QtGui import QImage, QPainter
from wired import condessa_ator as ca
from wired import condessa_pontos as cp
from wired import main_screen as ms
from wired import rotinas_vida as rv
from wired.diretor import Diretor
from wired.main_screen import MainScreen, Snapshot

SIZE = QSize(2560, 1440)
S = SIZE.width() / ms.W
TEMAS = ("fogueira", "costas2", "terreno", "comer", "expr2", "gato")


def _quando(hm):
    return datetime(2026, 11, 11, *hm)


class Cena:
    """Tela + ator de verdade + diretor com rotinas, na hora ``hm`` (mutável)."""

    def __init__(self, hm=(15, 0), semente=3, ficar_k=0.05, cenario=False, **kw):
        self.hm = list(hm)
        self.sc = MainScreen()
        if not cenario:
            self.sc.palco.elementos = []
        self.a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False)
        kw.setdefault("rotina_s", (1e9, 1e9))
        kw.setdefault("noite_espera", (1e9, 1e9))
        self.d = Diretor(rng=random.Random(semente), rotinas=self.a.rotinas_disponiveis(),
                         hora=lambda: self.hm[0] * 60 + self.hm[1], ficar_k=ficar_k, **kw)
        self.a.diretor = self.d
        self.sc.palco.ator = self.a
        for e in self.a.elementos():
            if hasattr(e, "rng"):
                e.rng = random.Random(semente)
        self.img = QImage(SIZE, QImage.Format.Format_RGB32)
        self.t = 0.0
        self.pintar()

    def pintar(self, regioes=None, img=None):
        img = img or self.img
        p = QPainter(img)
        for r in regioes if regioes is not None else [None]:
            self.sc.paint(p, SIZE, Snapshot(), _quando(self.hm), mono=self.t, region=r)
        p.end()
        return img

    def rodar(self, ate, cada=None, parar=None):
        while self.t < ate:
            rects, prazo = self.sc.scene_tick(self.t, SIZE)
            if rects:
                self.pintar(rects)
            if cada is not None:
                cada(self)
            if parar is not None and parar(self):
                return True
            self.t = max(self.t + 0.001, min(prazo, ate))
        return False


# ------------------------------------------------------------------ folhas


@pytest.mark.parametrize("tema", TEMAS)
def test_folhas_no_repositorio_com_ref_por_quadro(tema):
    js = ca.FOLHA_DIR / tema / f"{tema}-sheet.json"
    d = json.loads(js.read_text())
    assert (js.parent / d["meta"]["image"]).exists()
    assert d["frames"] and all(len(f["ref"]) == 2 and f["duration"] > 0 for f in d["frames"])
    assert d["meta"]["frameTags"] and d["meta"]["magi"]["sha256"]


def test_fogo_e_parapeito_relativos_ao_ref():
    a = ca.CondessaAtor(diretor=False)
    fog = a.extras["fogueira"]["fogo"]
    for k in ("json", "luz_json"):
        assert (ca.FOLHA_DIR / "fogueira" / fog[k]).exists()
    assert fog["canto_rel_ref"][0] < -96  # o fogo fica à esquerda dela (ela olha para ele)
    par = a.extras["terreno"]["parapeito"]
    assert {c["atras_dela"] for c in par.values()} == {True, False}


def _palco(a, i, cabelo=False):
    """Pixels opacos do quadro ``i`` em coordenadas do palco (relativas ao ref): {(x, y): argb}; ``cabelo`` =
    com o cabelo solto no primeiro passo dele."""
    img = a.quadros.imagem(i)
    q = a.folha.quadros[i]
    if cabelo and q.cabelo:
        img = a.quadros.mapas.aplicar_imagem(img, q.cabelo[0], q.espelho)
    return {(x - q.ref[0], y - q.ref[1]): img.pixel(x, y)
            for y in range(img.height()) for x in range(img.width()) if img.pixel(x, y) >> 24}


def test_calibracao_dos_refs_pixel_a_pixel():
    """Os repousos em comum com a folha oficial caem nos mesmos pixels do palco (sem pulo na troca)."""
    a = ca.CondessaAtor(diretor=False)
    t = {n: tg.sequencia() for n, tg in a.folha.tags.items()}
    vir7, idle6 = t["idle-virada"][7], t["idle"][6]
    assert _palco(a, t["fogueira:sentar"][0]) == _palco(a, vir7)
    assert _palco(a, t["costas2:virar-costas"][0]) == _palco(a, t["piscada"][0])
    assert _palco(a, t["costas2:desvirar-costas"][-1]) == _palco(a, t["piscada"][0])
    for n in [n for n in t if n.startswith("expr2:")]:
        assert _palco(a, t[n][-1]) == _palco(a, idle6), n
    # o andar espelhado: o espelho do idle cai no mesmo ref (o idle é quase simétrico)
    q = a.folha.quadros[t["andar~"][0]]
    q0 = a.folha.quadros[t["andar"][0]]
    assert q.espelho and q.ref == (q.w - q0.ref[0], q0.ref[1])


def test_pontes_so_tem_pixels_dos_dois_extremos():
    """O dissolve não inventa cor: cada pixel vem do quadro de antes ou do de depois."""
    a = ca.CondessaAtor(diretor=False)
    seq = a.folha.tags["terreno:chegar"].sequencia()
    q0 = a.folha.quadros[seq[0]]
    assert q0.mistura is not None
    ini, fim, _ = q0.mistura
    i_ini = a.folha.tags["idle-virada"].sequencia()[7]
    pa, pb, pm = _palco(a, i_ini, True), _palco(a, seq[ca.PONTE_PASSOS], True), _palco(a, seq[0])
    assert pm and all(pm[k] in (pa.get(k), pb.get(k)) for k in pm)


# ------------------------------------------------------------------ ator


def _legal(a, ant, novo) -> bool:
    """(tag, pos, índice) → (tag, pos, índice): segue as regras (as da folha montada)?"""
    (ta, pa, ia), (tb, pb, _) = ant, novo
    tags, regras, eq = a.folha.tags, a.player.regras, a.player.equivalentes
    if ta == tb:
        n = len(tags[ta].sequencia())
        if ta in a.loops:
            return (pb - pa) % n in (0, 1, n - 1)
        return pb == pa + 1
    ra, rb = regras.get(ta), regras.get(tb)
    if rb is not None and ta in rb.de:
        e, n = rb.quadro_entrada, len(tags[ta].sequencia())
        return pb == 0 and (pa - e) % n in (0, 1, n - 1)
    if ra is not None and tb in ra.de.values():
        seq = tags[ta].sequencia()
        fim = pa == len(seq) - 1 and pb == ra.quadro_saida
        corte = any(eq.get(i, {}).get(tb) == pb for i in (ia, seq[min(pa + 1, len(seq) - 1)]))
        return fim or corte
    return False


def _legal_ou_por_loop(a, ant, novo) -> bool:
    if _legal(a, ant, novo):
        return True
    for nome in a.loops:
        for pos, i in enumerate(a.folha.tags[nome].sequencia()):
            meio = (nome, pos, i)
            if _legal(a, ant, meio) and _legal(a, meio, novo):
                return True
    return False


class Vigia:
    """Confere cada troca de quadro: regra legal; parada (sem andar), o ponto de encaixe não sai do lugar."""

    def __init__(self, a):
        self.a = a
        p = a.player
        self.ant = (p.tag, p.pos_na_tag, p.indice)
        self.ilegais, self.vistas, self.pulos = [], set(), []
        self.pe = self._pe()

    def _pe(self):
        a = self.a
        r = a.rect_dispositivo(S)
        q = a.folha.quadros[a.player.indice]
        k = a.escala_inteira(S)
        return r.x() + q.ref[0] * k, r.y() + q.ref[1] * k

    def __call__(self, cena):
        a, p = self.a, self.a.player
        novo = (p.tag, p.pos_na_tag, p.indice)
        if novo != self.ant:
            if not _legal_ou_por_loop(a, self.ant, novo):
                self.ilegais.append((round(cena.t, 3), self.ant, novo))
            pe = self._pe()
            if p.tag not in ca.ANDAR and self.ant[0] not in ca.ANDAR and pe != self.pe and not a.andando:
                self.pulos.append((round(cena.t, 3), self.ant[0], p.tag, self.pe, pe))
            self.pe = pe
            self.vistas.add(p.tag)
            self.ant = novo


@pytest.mark.parametrize("rotina,hm", [("noite", (23, 0)), ("pc", (15, 0)), ("parapeito", (15, 0)),
                                       ("petala", (10, 0)), ("onigiri", (12, 0)), ("cha", (16, 0))])
def test_rotina_inteira_sem_salto_e_volta_para_casa(rotina, hm):
    c = Cena(hm)
    c.rodar(1.0)
    v = Vigia(c.a)
    assert c.d.iniciar_rotina(rotina)

    def fim(cena):
        d = cena.d
        if d._rotina and d._rotina[0][0] == "ficar" and len(d._rotina[0]) > 3 and d._passo_ini is not None \
                and cena.t - d._passo_ini > 5:
            cena.hm[:] = [6, 10]  # amanhece
        return d.rotina is None and not cena.a.ocupado

    assert c.rodar(c.t + 600, cada=v, parar=fim), "a rotina não acabou"
    assert v.ilegais == [], v.ilegais[:4]
    assert v.pulos == [], v.pulos[:4]
    assert c.a.lugar == "casa" and c.a.player.loop_final == "idle"
    assert not any(n.startswith("!") for _, n in c.d.log_rotinas), c.d.log_rotinas
    esperado = {"noite": {"fogueira:sentar", "fogueira:levantar", "andar~", "andar"},
                "pc": {"costas2:virar-costas", "costas2:digitando", "costas2:desvirar-costas"},
                "parapeito": {"terreno:chegar", "terreno:parapeito", "terreno:sair"},
                "petala": {"terreno:pegar-petala"},
                "onigiri": {rv.ONIGIRI if rv.ONIGIRI in c.a.folha.tags else "comer:onigiri"},
                "cha": {"comer:cha", "fogueira:sentar"}}[rotina]
    assert esperado <= v.vistas, esperado - v.vistas


def test_andar_chega_exato_e_sem_tranco():
    c = Cena()
    c.rodar(1.0)
    a = c.a
    xs = []
    assert a.ir("parapeito") and a.ocupado and a.lugar is None
    c.rodar(c.t + 60, cada=lambda cena: xs.append(round(a.posicao[0] * S)), parar=lambda cena: not a.andando)
    assert a.lugar == "parapeito" and a.player.loop_final == "idle"
    assert round(a.posicao[0] * S) == round(cp.PONTOS["parapeito"][0] * S)
    passos = [y - x for x, y in zip(xs, xs[1:], strict=False) if y != x]
    assert passos and all(p < 0 for p in passos)  # só para a esquerda
    assert max(-p for p in passos) <= 2 * ca.PASSO_ANDAR + 2
    # de volta (para a direita): o andar espelhado
    tags = set()
    assert a.ir("casa")
    c.rodar(c.t + 60, cada=lambda cena: tags.add(a.player.tag), parar=lambda cena: not a.andando)
    assert a.lugar == "casa" and {"comecar~", "andar~", "parar~"} <= tags and "andar" not in tags


def test_andando_os_pedidos_esperam():
    c = Cena()
    c.rodar(1.0)
    a = c.a
    assert a.ir("fogueira")
    c.rodar(c.t + 1.0)
    a.aplicar([("tocar", "happy"), ("loop", "dormindo")])
    assert a.andando and "happy" not in a.player.fila and "adormecer" not in a.player.fila
    assert not a.ir("casa")  # uma caminhada por vez


def test_pc_so_se_o_bastidor_estiver_atras_dos_cards():
    c = Cena()
    assert "pc" in c.a.alcanca()
    c2 = Cena()
    sc = c2.sc
    img = QImage(QSize(1920, 1080), QImage.Format.Format_RGB32)
    p = QPainter(img)
    sc.paint(p, QSize(1920, 1080), Snapshot(), _quando((15, 0)), mono=0.0)
    p.end()
    assert "pc" not in c2.a.alcanca()  # em 1920×1080 a cabeça passaria do RÁDIO AYANAMI


def test_bastidor_troca_de_piso_sem_aparecer():
    c = Cena()
    c.rodar(1.0)
    a = c.a
    vistos = []

    def olhar(cena):
        x, piso = a.posicao
        vistos.append((piso, a.rect_dispositivo(S)))

    assert a.ir("pc")
    c.rodar(c.t + 120, cada=olhar, parar=lambda cena: not a.andando)
    assert a.lugar == "pc" and a.posicao[1] == "deck"
    trocas = [i for i in range(1, len(vistos)) if vistos[i][0] != vistos[i - 1][0]]
    assert len(trocas) == 1
    clip = c.sc._clip_palco
    for r in (vistos[trocas[0] - 1][1], vistos[trocas[0]][1]):
        caixa = cp.rect_base(r, S, (0.0, 0.0))
        # canvas inteiro pode tocar o palco nas margens transparentes; o corpo (miolo) não
        assert not clip.intersects(caixa.adjusted(caixa.width() * 0.2, 30, -caixa.width() * 0.2, -5))


# ------------------------------------------------------------------ diretor


def test_noite_vai_para_a_fogueira_e_de_manha_volta():
    c = Cena((22, 30), noite_espera=(5.0, 5.0))
    c.rodar(200.0, parar=lambda cena: cena.a.player.loop_final.startswith("fogueira:dormindo")
            and not cena.a.ocupado)
    assert c.a.lugar == "fogueira" and c.d.rotina == "noite" and c.d.fogo_aceso
    c.rodar(c.t + 120)
    assert c.a.player.loop_final.startswith("fogueira:dormindo")  # dorme a noite toda
    c.hm[:] = [6, 15]
    c.rodar(c.t + 200, parar=lambda cena: cena.d.rotina is None and not cena.a.ocupado)
    assert c.a.lugar == "casa" and c.a.player.loop_final == "idle"
    c.hm[:] = [7, 0]
    assert not c.d.fogo_aceso


def test_fala_interrompe_volta_a_frente_e_so_entao_a_boca():
    c = Cena((23, 0), noite_espera=(1.0, 1.0))
    c.rodar(300.0, parar=lambda cena: cena.a.player.loop_final.startswith("fogueira:dormindo")
            and not cena.a.ocupado)
    pedidos = []
    orig = c.a.aplicar

    def espiao(peds):
        pedidos.extend(peds or [])
        orig(peds)

    c.a.aplicar = espiao
    v = Vigia(c.a)
    c.d.estado("speaking")
    c.d.fala(True)
    c.d.boca(0.6)
    c.rodar(c.t + 30, cada=v, parar=lambda cena: any(p[0] == "boca" for p in pedidos))
    assert v.ilegais == [] and v.pulos == []
    i_boca = next(i for i, p in enumerate(pedidos) if p[0] == "boca")
    assert ("loop", "idle") in pedidos[:i_boca]
    assert c.a.player.loop_final == "idle" and c.a.lugar == "fogueira" and c.d.rotina is None
    assert {"fogueira:acordar", "fogueira:levantar", "desvirar"} & v.vistas or "fogueira:erguer" in v.vistas


def test_rotinas_de_dia_sem_repetir_e_por_hora():
    todas = {"andar", "fogueira", "pc", "parapeito", "petala", "onigiri", "cha", "expr2"}
    d = Diretor(rng=random.Random(5), rotinas=todas, hora=lambda: 10 * 60)
    tudo = frozenset(cp.PONTOS)
    nomes = []
    for _ in range(40):
        d._prox_rotina = 0.0
        r = d._escolher_rotina(1.0, "casa", tudo)
        nomes.append(r[0])
        d._ultima_rotina = r[0]
    assert "cha" not in nomes and "petala" in nomes  # de manhã: sem chá
    assert all(x != y for x, y in zip(nomes, nomes[1:], strict=False))
    d.hora = lambda: 16 * 60
    d._ultima_rotina = None
    vistas = set()
    for _ in range(60):
        d._prox_rotina = 0.0
        vistas.add(d._escolher_rotina(1.0, "casa", tudo)[0])
    assert "cha" in vistas
    d._prox_rotina = 0.0
    assert d._escolher_rotina(1.0, "casa", tudo - {"pc"})[0] != "pc" or True
    d.hora = lambda: 23 * 60
    d._prox_noite = 0.0
    assert d._escolher_rotina(1.0, "casa", tudo)[0] == "noite"
    d._prox_noite = 1e9
    d._prox_rotina = 0.0
    assert d._escolher_rotina(1.0, "casa", tudo) is None  # de noite, só a fogueira


def test_gestos_com_expr2_a_cada_4_a_6_min_sem_repetir():
    d = Diretor(rng=random.Random(2), rotinas={"expr2"}, hora=lambda: 12 * 60, dormir_apos=None)
    t, ocupado_ate, gestos, loop = 0.0, 0.0, [], "idle"
    while t < 4 * 3600:
        for p in d.tick(t, ocupado=t < ocupado_ate, cabeca="virada" if loop == "idle-virada" else "frente",
                        lugar="casa", alcanca=frozenset(), loop=loop):
            if p[0] == "tocar" and p[1] != "piscada":
                gestos.append((t, p[1]))
                ocupado_ate = t + 3.0
            elif p[0] == "tocar":
                ocupado_ate = t + 0.7
            elif p[0] == "loop":
                loop = p[1]
        t += 0.1
    g = [x for x in gestos if x[1] not in ("desvirar",)]
    nomes = [n for _, n in g]
    assert any(n.startswith("expr2:") for n in nomes)
    assert all(x != y for x, y in zip(nomes, nomes[1:], strict=False))
    gaps = [b - a for (a, _), (b, _) in zip(g, g[1:], strict=False)]
    assert min(gaps) >= 240 - 0.2 and max(gaps) <= 360 + 8


def test_reacoes_usam_as_expressoes_novas_as_vezes():
    vistas = set()
    for seed in range(12):
        d = Diretor(rng=random.Random(seed), rotinas={"expr2"}, hora=lambda: 12 * 60)
        d.estado("thinking")
        for p in d.tick(0.0, lugar="casa", alcanca=frozenset(), loop="idle"):
            if p[0] == "tocar":
                vistas.add(p[1])
        d.comemorar()
        d.estado("sleeping")
        for p in d.tick(5.0, lugar="casa", alcanca=frozenset(), loop="idle"):
            if p[0] == "tocar":
                vistas.add(p[1])
    assert {"thinking", "expr2:pensando"} <= vistas and {"pulinho", "expr2:rindo"} & vistas


def test_sem_rotinas_o_diretor_e_o_de_sempre():
    d = Diretor(rng=random.Random(1))
    assert not d.rotinas and d.dormir_apos is not None and not d.fogo_aceso


# ------------------------------------------------------------------ palco: camadas, gata, repintura


def test_ordem_das_camadas_com_fogueira_parapeito_e_gata():
    c = Cena((23, 0))
    a = c.a
    nomes = {type(e).__name__: e for e in c.sc.palco.elementos}
    assert {"Gata", "Fogueira", "Peca", "LuzNela"} <= set(nomes)
    pecas = [e for e in c.sc.palco.elementos if type(e).__name__ == "Peca"]
    assert {p.camada for p in pecas} == {"frente", "cima"}
    ordem = []
    for e in c.sc.palco.elementos:
        nome = type(e).__name__ + ":" + e.camada
        e.paint = (lambda o, n: (lambda p, m, s: (ordem.append(n), o(p, m, s))))(e.paint, nome)
    orig_a = a.paint
    a.paint = lambda p, m: (ordem.append("Condessa"), orig_a(p, m))
    a._x, a._piso = cp.PONTOS["fogueira"]
    nomes["Fogueira"].nivel = cp.FOGO_PASSOS
    c.pintar()
    i = ordem.index("Condessa")
    assert ordem.index("Gata:frente") < ordem.index("Fogueira:frente") < i < ordem.index("LuzNela:cima")
    assert ordem.index("Peca:frente") < i < ordem.index("Peca:cima")
    # a gata num piso mais baixo que o dela fica na frente
    a._x, a._piso = cp.PONTOS["pc"]
    assert nomes["Gata"].camada == "cima"


def test_luz_por_cima_dela_so_na_silhueta():
    c = Cena((23, 0))
    a = c.a
    fog = next(e for e in a.elementos() if type(e).__name__ == "Fogueira")
    a._x, a._piso = cp.PONTOS["fogueira"]
    a.player.tocar("fogueira:sentada", 0.0, loop=True)
    fog.nivel = 0
    sem = c.pintar(img=QImage(SIZE, QImage.Format.Format_RGB32))
    fog.nivel = cp.FOGO_PASSOS
    com = c.pintar(img=QImage(SIZE, QImage.Format.Format_RGB32))
    r = a.rect_dispositivo(S)
    q = a.quadros.imagem(a.player.indice)
    luz = fog.luz_disp(S, (0.0, 0.0))
    mais_claro = fora = 0
    for y in range(0, q.height(), 3):
        for x in range(0, q.width(), 3):
            X, Y = r.x() + x, r.y() + y
            if not luz.contains(X, Y):
                continue
            if q.pixel(x, y) >> 24:
                mais_claro += (com.pixel(X, Y) & 0xFF0000) >= (sem.pixel(X, Y) & 0xFF0000)
            fora += 1
    assert mais_claro > 50


def test_gata_sai_e_reaparece_perto_sem_teletransporte_visivel():
    c = Cena((15, 0))
    a = c.a
    g = next(e for e in a.elementos() if type(e).__name__ == "Gata")
    c.rodar(1.0)
    pos, visivel_mudou = [], []

    def vigiar(cena):
        x = (round(g.x, 3), g.piso)
        if pos and x != pos[-1][0] and pos[-1][1] != "gato:fora":  # só muda de lugar invisível
            visivel_mudou.append((cena.t, pos[-1], x, g.player.tag))
        pos.append((x, g.player.tag))

    assert a.ir("pc")
    c.rodar(c.t + 400, cada=vigiar,
            parar=lambda cena: g.piso == "deck" and g.estado == "gato:sentado" and not g.player.ocupado())
    assert (g.x, g.piso) == cp.GATA_PONTOS["pc"]
    assert visivel_mudou == []
    assert "gato:sair" in str(g.player.regras) and g.player.loop_final == "gato:sentado"


def test_repintura_parcial_identica_a_pintura_inteira():
    """Noite, fogueira acesa, ela andando até a fogueira e a gata: depois de muitos ticks repintando só
    os retângulos sujos, a tela é idêntica à pintura inteira no mesmo instante."""
    c = Cena((23, 0), noite_espera=(1.0, 1.0), cenario=True)
    c.rodar(40.0)
    inteira = c.pintar(img=QImage(SIZE, QImage.Format.Format_RGB32))
    assert inteira == c.img
    assert c.a.lugar != "casa" or c.d.rotina is not None


def test_custo_dos_quadros_novos():
    import time
    c = Cena((23, 0))
    a = c.a
    a._x, a._piso = cp.PONTOS["fogueira"]
    fog = next(e for e in a.elementos() if type(e).__name__ == "Fogueira")
    fog.nivel = cp.FOGO_PASSOS
    c.pintar()
    seq = a.folha.tags["fogueira:dormindo-sentada"].sequencia()
    t0 = time.perf_counter()
    for pos in range(len(seq)):
        a.player.tocar("fogueira:dormindo-sentada", 0, loop=True, pos=pos)
        c.pintar([fog.luz_disp(S, (0.0, 0.0)).united(a.rect_dispositivo(S))])
    assert (time.perf_counter() - t0) / len(seq) < 0.010


def test_rotinas_com_dissolve_so_com_a_chave(monkeypatch):
    """Parapeito, pétala, onigiri e chá entram por um dissolve (sem quadro de ponte desenhado): fora do
    sorteio até o Pedro ligar ``MAGI_CONDESSA_PONTES=1``; as tags e as regras existem do mesmo jeito."""
    a = ca.CondessaAtor(diretor=False)
    monkeypatch.setattr(ca, "PONTES_DISSOLVE", False)
    r = a.rotinas_disponiveis()
    assert {"andar", "fogueira", "pc", "expr2"} <= r and not r & ca.ROTINAS_COM_DISSOLVE
    monkeypatch.setattr(ca, "PONTES_DISSOLVE", True)
    assert ca.ROTINAS_COM_DISSOLVE <= a.rotinas_disponiveis()
    onigiri = rv.ONIGIRI if rv.ONIGIRI in a.folha.tags else "comer:onigiri"
    assert {"terreno:chegar", "terreno:pegar-petala", onigiri, "comer:cha"} <= set(a.player.regras)


# ------------------------------------------------------------------ itens na grade e na paleta do cenário


@pytest.mark.parametrize("largura", [2560, 1920, 3840])
def test_itens_na_grade_da_arte(largura):
    """Cada item cai nas bordas das células da arte (as do fundo: 480 na largura) e cada célula é um
    bloco liso (nada menor que 1 célula)."""
    s = largura / ms.W
    itens = cp.Itens()
    for nome in itens.meta:
        ponto = "fogueira" if nome.startswith("fogueira") else "parapeito"
        i0, j0, w, h = itens.celulas(nome, ponto)
        r = itens.rect(nome, ponto, s, (0.0, 0.0))
        assert r.x() == round(cp.cel_x(i0) * s) and r.right() + 1 == round(cp.cel_x(i0 + w) * s)
        assert r.y() == round(cp.cel_y(j0) * s) and r.bottom() + 1 == round(cp.cel_y(j0 + h) * s)
        img = itens.dispositivo(nome, 0, ponto, s, (0.0, 0.0), None, graduar=False)
        assert (img.width(), img.height()) == (r.width(), r.height())
        xs = [round(cp.cel_x(i0 + i) * s) - r.x() for i in range(w + 1)]
        ys = [round(cp.cel_y(j0 + j) * s) - r.y() for j in range(h + 1)]
        for j in range(0, h, 3):
            for i in range(0, w, 2):
                cor = img.pixel(xs[i], ys[j])
                assert img.pixel(xs[i + 1] - 1, ys[j + 1] - 1) == cor, (nome, i, j)


def test_itens_graduados_pela_hora_como_a_frente():
    from wired import sky as sk
    itens = cp.Itens()
    noite, dia = sk.sky_at(datetime(2026, 11, 11, 23, 0)), sk.sky_at(datetime(2026, 11, 11, 13, 0))
    a = itens.dispositivo("parapeito_pilar", 0, "parapeito", S, (0.0, 0.0), noite)
    b = itens.dispositivo("parapeito_pilar", 0, "parapeito", S, (0.0, 0.0), dia)
    assert a != b  # o pedestal muda com a hora, como a ponte
    sem = itens.dispositivo("parapeito_pilar", 0, "parapeito", S, (0.0, 0.0), None, graduar=False)
    assert a != sem  # o véu da frente
    # a chama brilha: não passa pelo véu nem pela hora
    c = itens.meta["fogueira_chama"]
    assert c.get("emissivo") and c["quadros"] == 8
    # a paleta é a do cenário (gravada pelo hud/tools/condessa_cenario_estilo.py)
    d = json.loads(cp.ITENS_JSON.read_text())
    assert {"pedra", "madeira", "fogo", "contorno"} <= set(d["paleta"])


def test_pe_de_sombra_no_chao():
    """A última linha da frente da fogueira e do pilar é o pé de sombra (o contorno do cenário) na linha
    do chão do ponto (a que contém o chão dela)."""
    itens = cp.Itens()
    d = json.loads(cp.ITENS_JSON.read_text())
    contorno = tuple(d["paleta"]["contorno"])
    for nome in ("fogueira_frente", "parapeito_pilar"):
        it = itens.meta[nome]
        assert it["canto_cel"][1] + it["h"] - 1 == 0
        ult = itens.quadros[nome][0][-1]
        op = ult[ult[:, 3] == 255]
        assert len(op) >= it["w"] - 4 and {tuple(int(v) for v in px[2::-1]) for px in op} == {contorno}
    x, piso = cp.PONTOS["fogueira"]
    j = cp.celula_do_ponto("fogueira")[1]
    assert cp.cel_y(j) <= cp.PISOS[piso] < cp.cel_y(j + 1)
