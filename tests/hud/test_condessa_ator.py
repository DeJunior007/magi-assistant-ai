"""A Condessa em pixel art no palco (``wired/condessa_ator.py``): a folha no repositório, as regras de
encadeamento conferidas pixel a pixel, o desenho em escala inteira, a repintura só dela, o encaixe
no ``WiredUI`` e o encadeamento sem corte visível numa simulação longa."""

from __future__ import annotations

import json
import random
import time
from datetime import datetime

import pytest
from PySide6.QtCore import QPoint, QSize
from PySide6.QtGui import QImage, QPainter
from wired import condessa_ator as ca
from wired import main_screen as ms
from wired import palco
from wired.integration import WiredUI
from wired.main_screen import MainScreen, Snapshot
from wired.sprites import LOOPS, REGRAS

SIZE = QSize(2560, 1440)
NOW = datetime(2026, 11, 9, 15, 3, 4)


def ator(**kw) -> ca.CondessaAtor:
    kw.setdefault("diretor", False)  # sem diretor: os testes mandam os pedidos
    kw.setdefault("relogio", lambda: 0.0)
    return ca.CondessaAtor(**kw)


def render(sc, size=SIZE, region=None, img=None):
    img = img or QImage(size, QImage.Format.Format_RGB32)
    p = QPainter(img)
    sc.paint(p, size, Snapshot(), NOW, mono=0.0, region=region)
    p.end()
    return img


def tela(a, size=SIZE):
    sc = MainScreen()
    sc.palco.ator = a
    return sc, render(sc, size)


# ------------------------------------------------------------------ a folha


def test_folha_no_repositorio():
    d = json.loads(ca.FOLHA_JSON.read_text())
    assert d["meta"]["image"] == "condessa-sheet.png" and (ca.FOLHA_DIR / "condessa-sheet.png").exists()
    assert all(f["sourceSize"] == {"w": 158, "h": 260} and not f["trimmed"] for f in d["frames"])
    assert len(d["meta"]["frameTags"]) == 22


def _igual(a, i, j) -> bool:
    return a.quadros.chaves[i] == a.quadros.chaves[j]


def test_regras_conferidas_pixel_a_pixel():
    a = ator()
    t = {n: tg.sequencia() for n, tg in a.folha.tags.items()}
    idle7, vir7 = t["idle"][7], t["idle-virada"][7]
    assert _igual(a, t["piscada"][-1], idle7) and _igual(a, t["acordar"][-1], idle7)
    assert _igual(a, t["bocas"][0], idle7) and _igual(a, t["bocas"][5], vir7)  # bocas na pose parada
    # adormecer termina igual ao 41 do dormindo (segue do 42 = quadro_saida)
    assert _igual(a, t["adormecer"][-1], t["dormindo"][REGRAS["adormecer"].quadro_saida - 1])
    # acordar começa no quadro 8 do dormindo: só o "Z" (canto de cima à direita) muda
    q0 = a.quadros.imagem(t["acordar"][0])
    q8 = a.quadros.imagem(t["dormindo"][REGRAS["acordar"].quadro_entrada])
    dif = [(x, y) for y in range(q0.height()) for x in range(q0.width()) if q0.pixel(x, y) != q8.pixel(x, y)]
    assert 0 < len(dif) < 40 and all(x > 95 and y < 25 for x, y in dif)
    # as expressões terminam com o idle normal: há ponto de corte (equivalência) antes do fim
    eq = a.player.equivalentes
    for tag in ("happy", "confused", "alert", "thinking", "listening", "acenar", "orgulhosa", "emburrada"):
        assert any(eq.get(i, {}).get("idle") is not None for i in t[tag]), tag


def test_memoria_dos_quadros():
    a = ator()
    assert a.quadros.distintos < len(a.folha.quadros)
    # a folha oficial decodificada teria 50 MB (~4 MB comprimida); com os temas da onda 2 (fogueira,
    # costas2, terreno, comer, expr2), >100 MB decodificados e ~10 MB comprimidos.
    # Teto decidido pelo Pedro em 2026-12-03: 48 MB para os quadros (era 12)
    assert a.quadros.bytes_comprimidos() < 48 * 1024 * 1024
    for i in range(0, len(a.folha.quadros), 3):
        a.quadros.imagem(i)
    assert len(a.quadros._cache) <= ca.CACHE_QUADROS


# ------------------------------------------------------------------ desenho


@pytest.mark.parametrize("size,k", [(QSize(2560, 1440), 1), (QSize(1920, 1080), 1), (QSize(3840, 2160), 2)])
def test_escala_inteira_pixel_exato_e_pes_na_ponte(size, k):
    a = ator()
    a.player.tocar("happy", 0, loop=True, pos=12)
    _, img = tela(a, size)
    s = size.width() / ms.W
    assert a.escala_inteira(s) == k
    r = a.rect_dispositivo(s)
    q = a._com_cabelo(a.quadros.imagem(a.player.indice))
    ruins = n = 0
    for y in range(0, q.height(), 2):
        for x in range(0, q.width(), 2):
            c = q.pixel(x, y)
            if c >> 24 != 0xFF:
                continue
            for dy in range(k):
                for dx in range(k):
                    n += 1
                    ruins += (img.pixel(r.x() + x * k + dx, r.y() + y * k + dy) & 0xFFFFFF) != (c & 0xFFFFFF)
    assert n > 1000 and ruins == 0  # nenhum pixel borrado: cada pixel do sprite é um bloco k×k
    # pés na linha do piso (B_PES) e no espaço clicável dela
    piso = round(ca.B_PES[1] * palco.F * s)
    assert r.y() + a._pe_y * k == piso
    assert ms.dev_rect(ms.MASCOT_MAIN, s).contains(r.adjusted(0, 0, 0, -1).center())
    # o balão não cobre a cabeça
    assert ms.dev_rect(ms.BALAO, s).bottom() < r.y() + a._topo * k


def test_nunca_por_cima_de_um_card():
    a = ator()
    s = SIZE.width() / ms.W
    r = a.rect_dispositivo(s)
    for card in ms.CARDS.values():
        assert not ms.dev_rect(card, s).intersects(r)


# ------------------------------------------------------------------ repintura


def test_parada_nada_repinta_e_so_o_retangulo_dela():
    a = ator()
    sc, img = tela(a)
    sc.palco.elementos = []  # só ela (o cenário vivo tem testes próprios)
    rects, prazo = sc.scene_tick(0.0, SIZE)
    assert rects == [] or len(rects) == 1
    # pose parada do idle (quadro 7, 640 ms): só o passo do cabelo solto repinta, e só o retângulo dela
    a.player.tocar("idle", 10_000.0, loop=True, pos=7)
    a.tick(10.0)
    sc.scene_tick(10.0, SIZE)
    for t in (10.03, 10.1, 10.13, 10.3, 10.31, 10.6):
        antes = a._cabelo_passo()[0]
        assert len(sc.scene_tick(t, SIZE)[0]) == (a._cabelo_passo()[0] != antes)
    rects, prazo = sc.scene_tick(10.65, SIZE)  # troca para o quadro 8
    assert len(rects) == 1 and prazo > 10.65
    s = SIZE.width() / ms.W
    assert rects[0].contains(a.rect_dispositivo(s))
    assert rects[0].width() * rects[0].height() < 1.1 * 160 * 262
    pintou = a.pinturas
    render(sc, region=rects[0], img=img)
    assert a.pinturas == pintou + 1


def test_dirty_regions_nao_inclui_o_palco_sem_mudanca():
    a = ator()
    sc, _ = tela(a)
    assert sc.dirty_regions(Snapshot(), NOW, SIZE) == []


def test_custo_por_quadro():
    a = ator()
    sc, img = tela(a)
    rect = a.rect_dispositivo(SIZE.width() / ms.W).adjusted(-2, -2, 2, 2)
    seq = a.folha.tags["acenar"].sequencia()
    t0 = time.perf_counter()
    for pos in range(len(seq)):
        a.player.tocar("acenar", 0, loop=True, pos=pos)
        render(sc, region=rect, img=img)
    por_quadro = (time.perf_counter() - t0) / len(seq)
    assert por_quadro < 0.005  # medido ~0,2 ms (2560×1440)


# ------------------------------------------------------------------ encaixe no HUD


def test_wiredui_liga_o_ator_e_repassa_os_eventos_ao_diretor():
    w = WiredUI()
    assert isinstance(w.condessa, ca.CondessaAtor) and w.main.palco.ator is w.condessa
    vistos = []

    class Espiao:
        def estado(self, nome):
            vistos.append(("estado", nome))

        def boca(self, v):
            vistos.append(("boca", v))

        def fala(self, ativa):
            vistos.append(("fala", ativa))

        def humor(self, v):
            vistos.append(("humor", v))

        def tick(self, agora, ocupado=False, cabeca="frente"):
            vistos.append(("tick", ocupado, cabeca))
            return [("tocar", "happy")]

    w.condessa.diretor = Espiao()
    w.set_state("happy")
    w.set_mouth(0.7)
    w.set_fala(True)
    w.set_mood(3)
    w.on_connected(False)
    assert vistos == [("estado", "happy"), ("boca", 0.7), ("fala", True), ("humor", 3),
                      ("estado", "sleeping")]
    # a cada tick do palco: ator.aplicar(diretor.tick(agora, ocupado=, cabeca=))
    w.main.scene_tick(1.0, SIZE)
    assert vistos[-1] == ("tick", False, "frente") and "happy" in w.condessa.player.fila
    w.main.scene_tick(1.01, SIZE)
    assert vistos[-1] == ("tick", True, "frente")  # tocando/esperando o happy: ocupado
    assert w.hit(QPoint(*a_centro(w.condessa)), SIZE, "full") == "face"  # clicar nela = push-to-talk


def test_com_o_diretor_de_verdade():
    """O ator padrão usa ``diretor.Diretor``: pisca sozinha, reage ao estado e fala com a camada."""
    from wired.diretor import Diretor

    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=Diretor(rng=random.Random(3)))
    p, t, vistas, com_boca = a.player, 0.0, set(), 0

    def ate(t1):
        nonlocal t, com_boca
        while t < t1:
            a.tick(t)
            vistas.add(p.tag)
            com_boca += a.boca_visivel() is not None
            t += 0.02

    ate(20)
    assert "piscada" in vistas
    a.diretor.estado("listening")
    ate(24)
    assert "listening" in vistas
    a.diretor.estado("speaking")
    a.diretor.fala(True)
    for k in range(100):
        a.diretor.boca(0.2 + 0.7 * (k % 3) / 2)
        ate(24 + (k + 1) * 0.05)
    assert com_boca > 50 and "bocas" not in vistas  # a boca é camada: ela segue no idle
    a.diretor.fala(False)
    ate(30)
    assert a.boca_visivel() is None
    assert isinstance(ca.CondessaAtor(relogio=lambda: 0.0).diretor, Diretor)


def a_centro(a):
    r = a.rect_dispositivo(SIZE.width() / ms.W)
    return r.center().x(), r.center().y()


def test_sem_folha_ou_desligada(monkeypatch, tmp_path):
    assert ca.criar(tmp_path / "nao-existe.json") is None
    monkeypatch.setenv("MAGI_NO_CONDESSA", "1")
    w = WiredUI()
    assert w.condessa is None and w.main.palco.ator is None
    w.set_state("happy")
    w.set_mouth(0.5)
    w.set_fala(True)


# ------------------------------------------------------------------ sem corte visível


def _direta(a, ant, novo) -> bool:
    """(tag, pos, índice) → (tag, pos, índice) num passo: segue as regras da folha?"""
    (ta, pa, ia), (tb, pb, _) = ant, novo
    tags = a.folha.tags
    if ta == tb:
        n = len(tags[ta].sequencia())
        if ta == "bocas":
            return True  # a boca muda com a voz
        if ta in LOOPS:
            return (pb - pa) % n in (0, 1, n - 1)  # anda (ou volta, com pressa) um quadro
        return pb == pa + 1
    eq = a.player.equivalentes
    ra, rb = REGRAS.get(ta), REGRAS.get(tb)
    if rb is not None and ta in rb.de:  # loop → transição: no quadro de entrada
        e, n = rb.quadro_entrada, len(tags[ta].sequencia())
        if rb.segura:  # a pose da fala: entra e já abre a boca no mesmo tick
            base = rb.pos_inicial.get(ta, 0)
            return base <= pb < base + 5 and (pa - e) % n in (0, 1, n - 1)
        return pb == 0 and (pa - e) % n in (0, 1, n - 1)
    if ra is not None and tb in ra.de.values():  # transição → loop
        if ra.segura:
            return pb == ra.quadro_saida
        seq = tags[ta].sequencia()
        fim = pa == len(seq) - 1 and pb == ra.quadro_saida
        # pressa: cortou num quadro idêntico ao loop (o atual ou o que vinha a seguir)
        corte = any(eq.get(i, {}).get(tb) == pb for i in (ia, seq[min(pa + 1, len(seq) - 1)]))
        return fim or corte
    return False


def _troca_legal(a, ant, novo) -> bool:
    """Direta, ou passando por um quadro de loop no mesmo tick (ex.: a transição devolve ao idle 7
    e a seguinte entra no lugar dele, como a piscada dupla)."""
    if _direta(a, ant, novo):
        return True
    for nome in LOOPS:
        seq = a.folha.tags[nome].sequencia()
        for pos, i in enumerate(seq):
            meio = (nome, pos, i)
            if _direta(a, ant, meio) and _direta(a, meio, novo):
                return True
    return False


class DiretorAleatorio:
    """Pedidos ao acaso (o pior caso para o ator): estados, gestos, sono, olhar e falas."""

    TOCAR = ["piscada", "happy", "confused", "alert", "thinking", "listening", "acenar", "orgulhosa",
             "emburrada", "pulinho", "comecar", "falar", "nao-existe"]

    def __init__(self, rng):
        self.rng = rng
        self.fala_ate = -1.0

    def tick(self, agora, ocupado=False, cabeca="frente"):
        r = self.rng
        if agora < self.fala_ate:
            return [("boca", r.randint(0, 4))] + ([("tocar", "piscada")] if r.random() < 0.01 else [])
        out = []
        if self.fala_ate > 0:
            out.append(("boca_fim",))
            self.fala_ate = -1.0
        x = r.random()
        if x < 0.004:
            self.fala_ate = agora + r.uniform(1, 6)
        elif x < 0.012:
            out.append(("tocar", r.choice(self.TOCAR)))
        elif x < 0.016:
            out.append(("loop", r.choice(["idle", "idle-virada", "dormindo", "andar"])))
        return out


@pytest.mark.parametrize("camada", [True, False])
def test_simulacao_longa_sem_corte_visivel(camada):
    """10 min de pedidos ao acaso: toda troca de quadro segue as regras (entrada no 7, saída no 7,
    corte só em quadro idêntico ao loop). Com a camada da boca e no fallback (tag bocas)."""
    kw = {} if camada else {"bocas_json": None}
    a = ator(diretor=DiretorAleatorio(random.Random(11)), **kw)
    assert (a.camada_boca is not None) == camada
    p = a.player
    ant = (p.tag, p.pos_na_tag, p.indice)
    vistas, agora, ilegais, bocas = set(), 0.0, [], 0
    while agora < 600:
        a.tick(agora)
        novo = (p.tag, p.pos_na_tag, p.indice)
        bocas += a.boca_visivel() is not None
        if novo != ant:
            if not _troca_legal(a, ant, novo):
                ilegais.append((round(agora, 3), ant, novo))
            vistas.add(novo[0])
            ant = novo
        agora += 0.01
    assert ilegais == [], ilegais[:5]
    assert {"dormindo", "acordar", "adormecer", "piscada", "virar", "desvirar", "andar", "parar"} <= vistas
    assert {"happy", "thinking", "pulinho", "acenar"} <= vistas
    assert ("bocas" in vistas) != camada and (bocas > 0) == camada
    assert "falar" not in vistas  # tag sem regra: ignorada


# ------------------------------------------------------------------ a fala (camada da boca)


def _composto(a, i, n):
    img = a.quadros.imagem(i).copy()
    b = a.camada_boca.boca(i, n)
    if b is not None:
        q = QPainter(img)
        q.drawImage(b[1], b[2], b[0])
        q.end()
    return img


def test_boca_em_camada_bate_com_a_tag_bocas():
    """Idle + boca n nos quadros com dy 0 e 1 = os quadros de ``bocas`` (pose do quadro 7), com a boca
    1 px mais baixa quando a cabeça desceu; fora da boca, o quadro do idle intacto."""
    a = ator()
    cb = a.camada_boca
    idle, vir, bocas = (a.folha.tags[t].sequencia() for t in ("idle", "idle-virada", "bocas"))
    for n in range(1, 5):
        assert _composto(a, idle[7], n) == a.quadros.imagem(bocas[n])
        assert _composto(a, vir[7], n) == a.quadros.imagem(bocas[5 + n])
    dys = {cb.quadros[i][1] for i in idle}
    assert dys == {0, 1}
    for i in idle:
        dy = cb.quadros[i][1]
        for n in range(1, 5):
            c, ref, base = _composto(a, i, n), a.quadros.imagem(bocas[n]), a.quadros.imagem(i)
            bi, x, y = cb.boca(i, n)
            caixa = [(x + xx, y + yy) for yy in range(bi.height()) for xx in range(bi.width())]
            opacos = [(px, py) for px, py in caixa if bi.pixel(px - x, py - y) >> 24]
            assert all(c.pixel(px, py) == ref.pixel(px, py - dy) for px, py in opacos)
            dentro = set(caixa)
            fora = [(x2, y2) for y2 in range(0, 260, 3) for x2 in range(0, 158, 3) if (x2, y2) not in dentro]
            assert all(c.pixel(x2, y2) == base.pixel(x2, y2) for x2, y2 in fora)
    assert cb.boca(idle[7], 0) is None  # nível 0: a boca fechada do próprio quadro


def test_fala_respira_e_some_nos_quadros_sem_cabeca():
    a = ator()
    a.aplicar([("boca", 3)])
    a.tick(0.0)
    assert a.player.tag == "idle" and not a.player.segurando  # continua no loop (respirando)
    assert a.boca_visivel() is not None
    _, img = tela(a)
    s = SIZE.width() / ms.W
    r = a.rect_dispositivo(s)
    bi, x, y = a.boca_visivel()
    px = next((xx, yy) for yy in range(bi.height()) for xx in range(bi.width()) if bi.pixel(xx, yy) >> 24)
    assert img.pixel(r.x() + x + px[0], r.y() + y + px[1]) & 0xFFFFFF == bi.pixel(*px) & 0xFFFFFF
    # numa expressão o rosto é da tag: sem boca por cima
    a.player.tocar("happy", 0.0, loop=True, pos=5)
    assert a.camada_boca.cabeca(a.player.indice) is None and a.boca_visivel() is None
    # a boca mudando sem trocar de quadro também pede repintura
    a.player.tocar("idle", 100_000.0, loop=True, pos=7)
    a.tick(100.0)
    a.aplicar([("boca", 1)])
    assert a.tick(100.01)[0]
    assert not a.tick(100.02)[0]
    a.aplicar([("boca_fim",)])
    assert a.tick(100.03)[0] and a.boca_visivel() is None


def test_fallback_sem_camada_usa_a_pose_bocas():
    a = ator(bocas_json=None)
    a.player.tocar("idle", 0.0, loop=True, pos=5)
    a.aplicar([("boca", 2)])
    t = 0.0
    while not a.player.segurando and t < 2:
        t += 0.01
        a.tick(t)
    assert a.player.tag == "bocas" and a.player.pos_na_tag == 2 and t < 0.4
    a.aplicar([("boca", 4)])
    a.tick(t + 0.01)
    assert a.player.pos_na_tag == 4
    a.aplicar([("boca_fim",)])
    a.tick(t + 0.02)
    assert (a.player.tag, a.player.pos_na_tag) == ("idle", 7)


# ------------------------------------------------------------------ pedidos


def test_pedidos_encadeiam_pelo_quadro_7():
    a = ator()
    p = a.player
    assert a.cabeca == "frente" and not a.ocupado
    a.aplicar([("loop", "idle-virada")])
    assert a.ocupado and p.fila == ("virar",)
    t = 0.0
    while p.tag != "idle-virada":
        t += 0.01
        a.tick(t)
    assert a.cabeca == "virada" and not a.ocupado
    a.aplicar([("tocar", "happy")])  # virada: desvira antes, com pressa
    assert p.fila == ("desvirar", "happy")
    a.aplicar([("loop", "dormindo")])  # depois da expressão, adormece
    assert p.fila == ("desvirar", "happy", "adormecer")
    while p.loop_atual != "dormindo" or p.tag != "dormindo":
        t += 0.01
        a.tick(t)
    a.aplicar([("tocar", "listening")])  # dormindo: acorda antes
    assert p.fila == ("acordar", "listening")
    a.aplicar([("tocar", "nao-existe"), ("xyz",), ("boca",), ()])  # ignorados
    assert p.fila == ("acordar", "listening")


def test_simulacao_com_o_diretor_de_verdade_sem_corte_visivel():
    """10 min de conversas (estados, fala com boca a ~20/s) com o ``diretor.Diretor`` (cochila em 60 s):
    toda troca de quadro é legal e ela passa por fala, expressões, sono e gestos."""
    from wired.diretor import Diretor

    d = Diretor(rng=random.Random(11), dormir_apos=60.0)
    a = ator(diretor=d)
    rng = random.Random(4)
    eventos, t = [], 5.0
    while t < 600:
        if rng.random() < 0.5:  # conversa: ouvindo → pensando → fala (com ou sem expressão) → parada
            eventos += [(t, "estado", "listening"), (t + 2, "estado", "thinking")]
            fala = t + 3 + rng.random() * 2
            eventos.append((fala - 0.3, "estado", rng.choice(["speaking", "happy", "confused", "alert"])))
            eventos.append((fala, "fala", True))
            dur, k = 2 + rng.random() * 6, fala
            while k < fala + dur:
                eventos.append((k, "boca", rng.random()))
                k += 0.05
            eventos += [(fala + dur, "fala", False), (fala + dur + 0.5, "estado", "sleeping")]
            t = fala + dur + 1
        t += rng.uniform(5, 150)
    eventos.sort(key=lambda e: e[0])
    p = a.player
    ant = (p.tag, p.pos_na_tag, p.indice)
    vistas, agora, ilegais, com_boca = set(), 0.0, [], 0
    while agora < 620:
        while eventos and eventos[0][0] <= agora:
            _, tipo, v = eventos.pop(0)
            getattr(d, tipo)(v)
        a.tick(agora)
        com_boca += a.boca_visivel() is not None
        novo = (p.tag, p.pos_na_tag, p.indice)
        if novo != ant:
            if not _troca_legal(a, ant, novo):
                ilegais.append((round(agora, 3), ant, novo))
            vistas.add(novo[0])
            ant = novo
        agora += 0.01
    assert ilegais == [], ilegais[:5]
    assert {"piscada", "thinking", "adormecer", "dormindo", "acordar"} <= vistas
    assert com_boca > 300 and "bocas" not in vistas  # ~7 s de boca à vista (fora o rosto das expressões)
