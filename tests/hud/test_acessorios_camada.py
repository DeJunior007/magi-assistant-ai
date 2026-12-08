"""C1 (condessa-acessorios): a camada de acessório no ator (``acessorio_camada`` + ``condessa_ator``).

Peças **sintéticas** (retângulos de uma cor, gravados no ``tmp_path``): nada de arte de jogo no repo. O
esperado sai direto da ``condessa-ancora.json`` e das tags das folhas, sem passar pelo ``Ancoras``.
"""

from __future__ import annotations

import json

import pytest
from PySide6.QtGui import QColor, QImage, QPainter
from wired import acessorio_camada as ac
from wired import condessa_ator as ca
from wired import condessa_pontos as pontos

ANC = json.loads(ca.ANCORA_JSON.read_text())
VISTAS = ("frente", "virada", "costas", "sentada", "deitada")
COR = {"frente": (255, 0, 255), "virada": (0, 255, 255), "costas": (255, 255, 0), "sentada": (0, 255, 0),
       "deitada": (255, 128, 0)}


@pytest.fixture(autouse=True)
def _sem_env(monkeypatch):
    monkeypatch.delenv("MAGI_ACESSORIO", raising=False)
    monkeypatch.delenv("MAGI_NO_ACESSORIOS", raising=False)


def peca(base, id_="teste", w=12, h=8, pivo=(6, 8), z="frente", ponto="cabeca", cor=None, vistas=VISTAS):
    """Um acessório sintético: um retângulo cheio por vista (cor por vista) em ``base/<id>/``."""
    pasta = base / id_
    pasta.mkdir(parents=True, exist_ok=True)
    meta = {}
    for v in vistas:
        im = QImage(w, h, QImage.Format.Format_ARGB32)
        im.fill(QColor(*(cor or COR[v])))
        im.save(str(pasta / f"{v}.png"))
        meta[v] = {"pivo": list(pivo), "z": z}
    (pasta / "acessorio.json").write_text(json.dumps({"id": id_, "ponto": ponto, "vistas": meta}))
    return base


def ator(base=None, **kw) -> ca.CondessaAtor:
    kw.setdefault("diretor", False)
    kw.setdefault("relogio", lambda: 0.0)
    if base is not None:
        kw.setdefault("desenhos", ac.Desenhos([base]))
    return ca.CondessaAtor(**kw)


def tocar(a, tag, pos=0):
    assert a.player.tocar(tag, 0.0, pos=pos)


def pintar(a, w=420, h=520):
    """Pinta o ator com o quadro em (60, 60) do ``img``, escala 1 (k = 1)."""
    d = a.rect_dispositivo(1.0)
    img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.translate(60 - d.x(), 60 - d.y())
    a.paint(p, 0.0)
    p.end()
    return img, a.rect_dispositivo(*a.escala_atual)


def esperado(folha, tag, pos=0):
    """A entrada da âncora para o quadro ``pos`` da tag (pela folha de origem: from + pos)."""
    if folha == "main":
        rel, lista = ANC["folha"], ANC["quadros"]
    else:
        rel, lista = ANC["temas"][folha]["folha"], ANC["temas"][folha]["quadros"]
    tags = json.loads((ca.FOLHA_DIR / rel).read_text())["meta"]["frameTags"]
    t = next(t for t in tags if t["name"] == tag)
    return lista[t["from"] + pos]


def rgb(img, x, y):
    c = img.pixelColor(x, y)
    return c.red(), c.green(), c.blue(), c.alpha()


# ------------------------------------------------------------------ a peça na âncora


@pytest.mark.parametrize(("tag", "folha", "fonte", "pos", "espelho"), [
    ("idle", "main", "idle", 3, False),
    ("costas2:costas", "costas2", "costas", 0, False),
    ("fogueira:sentada", "fogueira", "sentada", 0, False),
    ("andar~", "andar3", "andar", 0, True),
])
def test_peca_segue_a_ancora(tmp_path, tag, folha, fonte, pos, espelho):
    a = ator(peca(tmp_path))
    a.definir_acessorio("teste")
    tocar(a, tag, pos)
    e = esperado(folha, fonte, pos)
    assert e["vista"]
    q = a.folha.quadros[a.player.indice]
    ax = q.w - e["cabeca"][0] if espelho else e["cabeca"][0]
    pv = 12 - 6 if espelho else 6
    (im, x, y, z), = a.pecas_visiveis()
    assert (x, y, z) == (ax - pv, e["cabeca"][1] - 8, "frente")
    # na tela: o retângulo da cor da vista exatamente ali (k = 1, quadro em 60, 60)
    img, d = pintar(a)
    assert d.topLeft().x() == 60 and d.topLeft().y() == 60
    cor = COR[e["vista"]] + (255,)
    assert rgb(img, 60 + x, 60 + y) == cor and rgb(img, 60 + x + 11, 60 + y + 7) == cor
    assert rgb(img, 60 + x - 1, 60 + y - 1) != cor and rgb(img, 60 + x + 12, 60 + y) != cor


def test_tres_vistas_tres_lugares(tmp_path):
    a = ator(peca(tmp_path))
    a.definir_acessorio("teste")
    vistos = set()
    for tag in ("idle", "costas2:costas", "fogueira:sentada"):
        tocar(a, tag)
        (im, x, y, _z), = a.pecas_visiveis()
        vistos.add((im.pixelColor(0, 0).name(), x, y))
    assert len(vistos) == 3


def test_escala_do_onigiri(tmp_path):
    """O ``frente-comer`` tem a cabeça ~1,2× a do molde ``frente``: a peça cresce junto, pivô na âncora."""
    a = ator(peca(tmp_path, w=20, h=10, pivo=(10, 10)))
    a.definir_acessorio("teste")
    tocar(a, "comer:comer-onigiri", 0)
    e = esperado("comer", "comer-onigiri", 0)
    assert e["molde"] == "frente-comer"
    (im, x, y, _z), = a.pecas_visiveis()
    assert (im.width(), im.height()) == (24, 12)
    assert (x + 12, y + 12) == tuple(e["cabeca"])


def test_some_no_quadro_null(tmp_path, monkeypatch):
    """Quadro sem âncora (o JSON hoje não tem nenhum — RQ1 —, mas uma folha nova pode ter): sem peça."""
    a = ator(peca(tmp_path))
    tocar(a, "comer:comer-onigiri", 3)
    nulo = a.player.indice
    an = a.camada_acessorio.ancoras
    real = an.do_indice
    monkeypatch.setattr(an, "do_indice", lambda i: None if i == nulo else real(i))
    sem, _ = pintar(a)
    a.definir_acessorio("teste")
    assert a.pecas_visiveis() == []
    com, _ = pintar(a)
    assert com == sem


def _ancora_fixa(monkeypatch, a, **mudar):
    """O quadro atual passa a ter a âncora real com ``mudar`` aplicado (vista, inclina...)."""
    import dataclasses
    an = a.camada_acessorio.ancoras
    i = a.player.indice
    alvo = dataclasses.replace(an.do_indice(i), **mudar)
    real = an.do_indice
    monkeypatch.setattr(an, "do_indice", lambda j: alvo if j == i else real(j))
    return alvo


def test_peca_gira_com_a_cabeca(tmp_path, monkeypatch):
    """RQ1: a cabeça inclinada (escada, deitar) gira a peça em volta do pivô — o pivô fica na âncora."""
    a = ator(peca(tmp_path))
    a.definir_acessorio("teste")
    tocar(a, "idle", 3)
    an = _ancora_fixa(monkeypatch, a, inclina=90)
    (im, x, y, _z), = a.pecas_visiveis()
    assert (im.width(), im.height()) == (8, 12)      # 12×8 deitado de lado
    # 90° horário: o pivô (6, 8) da peça vai para (0, 6) na imagem girada
    assert (x, y) == (an.cabeca[0] - 0, an.cabeca[1] - 6)
    assert im.pixelColor(4, 6).name() == QColor(*COR["frente"]).name()


def test_cabeca_torta_gira_so_a_peca_da_cabeca(tmp_path, monkeypatch):
    """A cabeça torta sobre o corpo reto (``inclina_cabeca``, a do PC): o chapéu gira com ela, o lenço não."""
    peca(tmp_path)
    pasta = tmp_path / "teste"
    im = QImage(4, 2, QImage.Format.Format_ARGB32)
    im.fill(QColor(1, 2, 3))
    im.save(str(pasta / "pescoco-frente.png"))
    j = json.loads((pasta / "acessorio.json").read_text())
    j["pescoco"] = {"frente": {"pivo": [2, 0]}}
    (pasta / "acessorio.json").write_text(json.dumps(j))
    a = ator(tmp_path)
    a.definir_acessorio("teste")
    tocar(a, "idle", 3)
    an = _ancora_fixa(monkeypatch, a, inclina_cabeca=90)
    cab, pes = a.pecas_visiveis()
    assert (cab[0].width(), cab[0].height()) == (8, 12)          # o chapéu deitado de lado, como a ``inclina``
    assert (cab[1], cab[2]) == (an.cabeca[0], an.cabeca[1] - 6)
    assert (pes[0].width(), pes[0].height()) == (4, 2)            # o lenço segue reto
    assert (pes[1] + 2, pes[2]) == an.pescoco


def test_ancora_do_pc_traz_a_cabeca_torta():
    """Sentada no PC a cabeça é desenhada −6° (``CABECA_TORTA``): a âncora do ator traz o giro só da cabeça."""
    a = ator()
    an = a.camada_acessorio.ancoras
    t = a.folha.tags["pcsentada:teclar"]
    for i in range(t.de, t.ate + 1):
        x = an.do_indice(i)
        assert (x.inclina, x.inclina_cabeca) == (0, -6), i
    t = a.folha.tags["pcsentada:em-pe"]
    assert all(an.do_indice(i).inclina_cabeca == 0 for i in range(t.de, t.ate + 1))


def test_giro_pixel_sem_cor_nova_e_no_lugar_do_qt():
    """O RotSprite (``girar_pixel``): o tamanho do ``QImage.transformed``, nenhuma cor nova, e no ângulo reto é
    o mesmo giro do vizinho mais próximo."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QTransform
    im = QImage(13, 9, QImage.Format.Format_ARGB32_Premultiplied)
    im.fill(0)
    p = QPainter(im)
    p.fillRect(0, 0, 13, 5, QColor(200, 30, 40))
    p.fillRect(0, 5, 13, 4, QColor(240, 240, 240))
    p.fillRect(6, 0, 1, 9, QColor(20, 10, 10))
    p.end()
    cores = {im.pixel(x, y) for x in range(13) for y in range(9)} | {0}
    for g in (-6, 7, -45, 90):
        t = QTransform().rotate(g)
        r = ac.girar_pixel(im, t)
        q = im.transformed(t, Qt.TransformationMode.FastTransformation)
        assert r.size() == q.size(), g
        assert {r.pixel(x, y) for x in range(r.width()) for y in range(r.height())} <= cores, g
        if g == 90:
            assert all(r.pixel(x, y) == q.pixel(x, y) for x in range(q.width()) for y in range(q.height()))


def test_deitada_sem_arte_usa_a_de_perfil_girada(tmp_path, monkeypatch):
    """A arte ``deitada`` já é desenhada a −45° (INCLINA_ARTE): com ela, a cabeça a −45° não gira a peça.
    Sem ela, a peça é a ``virada`` (RESERVA, desenhada em pé), girada os −45° inteiros."""
    a = ator(peca(tmp_path))
    a.definir_acessorio("teste")
    tocar(a, "idle", 3)
    _ancora_fixa(monkeypatch, a, vista="deitada", inclina=-45)
    (im, _x, _y, _z), = a.pecas_visiveis()
    assert (im.width(), im.height()) == (12, 8)
    assert im.pixelColor(0, 0).name() == QColor(*COR["deitada"]).name()

    b = ator(peca(tmp_path / "sem", vistas=("frente", "virada", "costas", "sentada")))
    b.definir_acessorio("teste")
    tocar(b, "idle", 3)
    _ancora_fixa(monkeypatch, b, vista="deitada", inclina=-45)
    (im, _x, _y, _z), = b.pecas_visiveis()
    assert (im.width(), im.height()) == (15, 15)      # 12×8 girado 45°
    assert im.pixelColor(im.width() // 2, im.height() // 2).name() == QColor(*COR["virada"]).name()


def test_variante_dormindo(tmp_path):
    peca(tmp_path)
    pasta = tmp_path / "teste"
    im = QImage(5, 3, QImage.Format.Format_ARGB32)
    im.fill(QColor(9, 9, 9))
    im.save(str(pasta / "chapeu-sono.png"))
    j = json.loads((pasta / "acessorio.json").read_text())
    j["vistas"]["frente"]["dormindo"] = {"png": "chapeu-sono.png", "pivo": [2, 1]}
    (pasta / "acessorio.json").write_text(json.dumps(j))
    a = ator(tmp_path)
    a.definir_acessorio("teste")
    tocar(a, "dormindo")
    (im, x, y, _z), = a.pecas_visiveis()
    e = esperado("main", "dormindo")
    assert (im.width(), im.height()) == (5, 3) and (x + 2, y + 1) == tuple(e["cabeca"])
    tocar(a, "idle")
    assert a.pecas_visiveis()[0][0].width() == 12


def test_vista_sem_peca_esconde(tmp_path):
    a = ator(peca(tmp_path, vistas=("frente",)))
    a.definir_acessorio("teste")
    tocar(a, "costas2:costas")
    assert a.pecas_visiveis() == []
    tocar(a, "idle")
    assert len(a.pecas_visiveis()) == 1


# ------------------------------------------------------------------ frente e atrás


def _ponto_no_corpo(a, im, x, y):
    """Um pixel da peça onde o corpo é opaco."""
    corpo = a.imagem_atual().convertToFormat(QImage.Format.Format_ARGB32)
    for yy in range(y, y + im.height()):
        for xx in range(x, x + im.width()):
            dentro = 0 <= xx < corpo.width() and 0 <= yy < corpo.height()
            if dentro and corpo.pixelColor(xx, yy).alpha() == 255:
                return xx, yy
    raise AssertionError("a peça não cobre o corpo")


@pytest.mark.parametrize("z", ["frente", "atras"])
def test_ordem_frente_atras(tmp_path, z):
    a = ator(peca(tmp_path, w=30, h=30, pivo=(15, 5), z=z))  # cobre a testa e o cabelo
    tocar(a, "idle")
    sem, _ = pintar(a)
    a.definir_acessorio("teste")
    (im, x, y, zz), = a.pecas_visiveis()
    assert zz == z
    px, py = _ponto_no_corpo(a, im, x, y)
    com, _ = pintar(a)
    if z == "frente":
        assert rgb(com, 60 + px, 60 + py) == COR["frente"] + (255,)
    else:  # o corpo cobre a peça; fora do corpo ela aparece
        assert rgb(com, 60 + px, 60 + py) == rgb(sem, 60 + px, 60 + py)
        assert rgb(com, 60 + x, 60 + y) == COR["frente"] + (255,) != rgb(sem, 60 + x, 60 + y)


def test_pescoco_e_segunda_peca(tmp_path):
    peca(tmp_path)
    pasta = tmp_path / "teste"
    im = QImage(4, 4, QImage.Format.Format_ARGB32)
    im.fill(QColor(1, 2, 3))
    im.save(str(pasta / "pescoco-frente.png"))
    j = json.loads((pasta / "acessorio.json").read_text())
    j["pescoco"] = {"frente": {"pivo": [2, 0]}}
    (pasta / "acessorio.json").write_text(json.dumps(j))
    a = ator(tmp_path)
    a.definir_acessorio("teste")
    tocar(a, "idle")
    e = esperado("main", "idle")
    cab, pes = a.pecas_visiveis()
    assert (cab[1] + 6, cab[2] + 8) == tuple(e["cabeca"]) and (pes[1] + 2, pes[2]) == tuple(e["pescoco"])


# ------------------------------------------------------------------ repintura


def test_retangulo_sujo_contem_o_acessorio(tmp_path):
    a = ator(peca(tmp_path, w=10, h=60, pivo=(5, 60)))  # passa por cima do canvas do quadro
    tocar(a, "idle")
    a.tick(0.0)
    antes = a.rects()
    a.definir_acessorio("teste")
    mudou, _ = a.tick(0.0)
    assert mudou  # trocar o acessório repinta
    pintar(a)
    a.tick(0.0)
    s, o = a.escala_atual
    d = a.rect_dispositivo(s, o)
    k = a.escala_inteira(s)
    (im, x, y, _z), = a.pecas_visiveis()
    assert y < 0  # fora do quadro
    peca_base = pontos.rect_base(type(d)(d.x() + x * k, d.y() + y * k, im.width() * k, im.height() * k), s, o)
    assert any(r.contains(peca_base) for r in a.rects())
    assert not any(r.contains(peca_base) for r in antes)
    mudou, _ = a.tick(0.0)
    assert not mudou  # parada, nada a repintar
    a.definir_acessorio(None)
    mudou, _ = a.tick(0.0)
    assert mudou and any(r.contains(peca_base) for r in a.rects())  # o lugar antigo da peça é limpo


# ------------------------------------------------------------------ recolor (gancho do visual)


def test_recolor_sintetico_aplicado_e_cacheado():
    a = ator()
    tocar(a, "idle")
    original, _ = pintar(a)
    chamadas = []

    def vermelho(img: QImage) -> QImage:
        chamadas.append(img.cacheKey())
        out = img.convertToFormat(QImage.Format.Format_ARGB32)
        for yy in range(out.height()):
            for xx in range(out.width()):
                if out.pixelColor(xx, yy).alpha():
                    out.setPixelColor(xx, yy, QColor(255, 0, 0))
        return out.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)

    a.definir_visual(vermelho)
    a.tick(0.0)
    um, _ = pintar(a)
    dois, _ = pintar(a)
    assert len(chamadas) == 1 and um == dois  # o mesmo quadro: do cache
    corpo = a.quadros.imagem(a.player.indice)
    xx, yy = next((x, y) for y in range(corpo.height()) for x in range(corpo.width())
                  if corpo.pixelColor(x, y).alpha() == 255)
    assert rgb(um, 60 + xx, 60 + yy) == (255, 0, 0, 255) != rgb(original, 60 + xx, 60 + yy)
    tocar(a, "idle", 4)
    pintar(a)
    assert len(chamadas) == 2
    a.definir_visual(None)
    volta, _ = pintar(a)
    tocar(a, "idle")
    volta, _ = pintar(a)
    assert volta == original


# ------------------------------------------------------------------ sem arte / sem acessório


def test_sem_arte_nada(tmp_path):
    a = ator(tmp_path / "vazia")
    tocar(a, "idle")
    sem, _ = pintar(a)
    a.definir_acessorio("rdr2")
    assert not a.tem_arte("rdr2") and a.pecas_visiveis() == []
    com, _ = pintar(a)
    assert com == sem


def test_sem_acessorio_igual_a_hoje(tmp_path):
    a = ator(peca(tmp_path))
    b = ator(ancora_json=None)
    for tag in ("idle", "andar~", "fogueira:sentada"):
        tocar(a, tag)
        tocar(b, tag)
        assert pintar(a)[0] == pintar(b)[0]
    assert a._camada_acc is False  # nem montou a camada


def test_env(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_ACESSORIO", "teste")
    a = ator(peca(tmp_path))
    a.definir_acessorio(None)  # forçado: fica
    tocar(a, "idle")
    assert a.acessorio == "teste" and len(a.pecas_visiveis()) == 1
    monkeypatch.setenv("MAGI_NO_ACESSORIOS", "1")
    b = ator(tmp_path)
    tocar(b, "idle")
    assert b.pecas_visiveis() == [] and not b.tem_arte("teste")


def test_desenhos_pastas_padrao(monkeypatch, tmp_path):
    monkeypatch.setenv("MAGI_ACESSORIOS_DIR", str(tmp_path))
    assert ac.pastas_padrao()[0] == tmp_path
    peca(tmp_path, id_="lego")
    assert ac.Desenhos().tem_arte("lego") and not ac.Desenhos().tem_arte("witcher")
