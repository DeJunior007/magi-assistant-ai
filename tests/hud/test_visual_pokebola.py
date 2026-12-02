"""Pokébola no lugar do Pochita (``wired.visual_pokebola``, acessório ``pokemon``).

Quadros e bola **sintéticos** (nada de arte de terceiros no repo); um teste usa as folhas da Condessa do
repo só para conferir que o Pochita real é achado e que de costas nada muda.
"""
from __future__ import annotations

import json

import numpy as np
from PySide6.QtGui import QColor, QImage
from wired import condessa_ator as ca
from wired import visual_pokebola as vp

VESTIDO, PREGA = (202, 194, 186), (101, 87, 95)
LARANJA, CONTORNO, OLHO, SERRA = (217, 95, 37), (61, 1, 22), (251, 247, 238), (142, 153, 170)
BOLA = (227, 53, 13)


def _quadro() -> np.ndarray:
    """40×30: vestido com uma prega vertical na coluna 30, Pochita 12×7 em (14..25, 12..18) com contorno,
    olho e a serra à direita."""
    a = np.zeros((30, 40, 4), np.uint8)
    a[2:28, 2:38] = (*VESTIDO, 255)
    a[2:28, 30] = (*PREGA, 255)
    a[11:20, 13:27] = (*CONTORNO, 255)
    a[12:19, 14:26] = (*LARANJA, 255)
    a[13, 16] = (*OLHO, 255)
    a[15, 27:29] = (*SERRA, 255)
    return a


def _qimg(a: np.ndarray) -> QImage:
    h, w = a.shape[:2]
    return QImage(np.ascontiguousarray(a).tobytes(), w, h, w * 4, QImage.Format.Format_RGBA8888).copy()


def _bola(tmp_path, lado=4, nome=vp.ARQUIVO, disco=False):
    """Sprite de teste: quadrado cheio, ou um disco (o alto estreito de uma bola de verdade)."""
    im = QImage(lado, lado, QImage.Format.Format_RGBA8888)
    im.fill(0 if disco else QColor(*BOLA))
    if disco:
        for y in range(lado):
            for x in range(lado):
                if (x + 0.5 - lado / 2) ** 2 + (y + 0.5 - lado / 2) ** 2 <= (lado / 2 - 0.3) ** 2:
                    im.setPixelColor(x, y, QColor(*BOLA))
    p = tmp_path / "pokemon" / nome
    p.parent.mkdir(parents=True, exist_ok=True)
    im.save(str(p))
    return tmp_path / "pokemon" / vp.ARQUIVO


def test_acha_o_pochita_pela_familia_laranja():
    m, caixa = vp.achar_pochita(_quadro())
    assert caixa == (14, 12, 25, 18)
    assert m.sum() == 12 * 7 - 1   # o olho não é laranja (entra pelo fechamento dos buracos ao apagar)
    sem = _quadro()
    sem[12:19, 14:26] = (*VESTIDO, 255)
    assert vp.achar_pochita(sem) is None


def test_pedacinho_laranja_nao_e_o_pochita():
    a = np.zeros((30, 40, 4), np.uint8)
    a[5:7, 5:8] = (*LARANJA, 255)   # 6 px: deitada, só um pedaço à vista
    assert vp.achar_pochita(a) is None


def test_troca_apaga_contorno_olho_serra_e_cola_a_bola(tmp_path):
    fn = vp.criar(_bola(tmp_path, lado=4))
    out = vp._np(fn(_qimg(_quadro())))
    # nada do Pochita sobra (laranja, contorno, olho, serra)
    for cor in (LARANJA, CONTORNO, OLHO, SERRA):
        assert not (out[..., :3] == cor).all(-1).any(), cor
    # apagado: x 13..28 (com a serra), y 11..19 → lado 16 + 2 = 18 (o 4×4 ampliado), centrada na
    # horizontal (x 12..29) e pendurada pelo topo do apagado (y 11..28: o quadrado cobre sem subir)
    assert (out[11:29, 12:30, :3] == BOLA).all()
    assert not (out[10, 12:30, :3] == BOLA).any()
    assert not (out[11:29, 11, :3] == BOLA).any() and not (out[2:28, 30, :3] == BOLA).any()
    assert (out[2:28, 30, :3] == PREGA).all()   # a prega ao lado continua inteira
    fora = np.ones(out.shape[:2], bool)
    fora[11:29, 12:30] = False
    assert (out[..., 3] == _quadro()[..., 3])[fora].all()   # fora da bola, silhueta igual


def test_apagado_recebe_a_cor_vizinha_do_corpo():
    a = _quadro()
    m, _ = vp.achar_pochita(a)
    out = vp.apagar(a, vp.mascara_apagar(a, m))
    assert (out[11, 13, :3] == VESTIDO).all() and (out[15, 27, :3] == VESTIDO).all()
    assert (out[..., 3] == a[..., 3]).all()   # nada vira buraco


def test_contorno_vinho_a_2px_do_laranja_sai_junto():
    a = _quadro()
    a[15, 12] = (*CONTORNO, 255)   # o contorno da língua: encosta no contorno, a 2 px do laranja
    m, _ = vp.achar_pochita(a)
    assert vp.mascara_apagar(a, m)[15, 12]


def test_tamanho_e_posicao_pela_corrente(tmp_path):
    """Discos 16/18/20 (pokebola.png + pokebola-<lado>.png; -v1 fica de fora): vale o menor que cobre
    o apagado, até a do idle (``LADO_MAX``), centrado na horizontal, com o topo no topo do apagado."""
    for lado in (16, 20):
        _bola(tmp_path, lado=lado, nome=f"pokebola-{lado}.png", disco=True)
    _bola(tmp_path, lado=30, nome="pokebola-v1.png", disco=True)
    arq = _bola(tmp_path, lado=18, disco=True)
    assert [p.name for p in vp.arquivos(arq)] == ["pokebola.png", "pokebola-16.png", "pokebola-20.png"]
    bolas = vp._carregar(arq)
    a = _quadro()
    m = vp.mascara_apagar(a, vp.achar_pochita(a)[0])   # x 13..28, y 11..19 (16×9)
    sprite, ox, oy = vp.posicionar(m, bolas)
    lado = sprite.shape[0]
    assert lado == vp.LADO_MAX == 18                  # 16 + MARGEM, e nunca maior que a do idle
    assert ox == (13 + 28 + 1 - lado) // 2
    ys, xs = np.nonzero(m)
    fora = ~(sprite[np.clip(ys - oy, 0, lado - 1), np.clip(xs - ox, 0, lado - 1), 3] > 0)
    assert fora.mean() < 0.1                          # o resto é preenchido com o vestido


def test_sem_tamanho_que_cubra_amplia_o_maior(tmp_path):
    bolas = vp._carregar(_bola(tmp_path, lado=8, disco=True))
    a = _quadro()
    m = vp.mascara_apagar(a, vp.achar_pochita(a)[0])
    sprite, ox, oy = vp.posicionar(m, bolas)
    assert sprite.shape[0] == vp.LADO_MAX             # o maior ampliado até a do idle, não além


def test_na_borda_da_silhueta_vira_transparente():
    a = np.zeros((10, 10, 4), np.uint8)
    a[4, 4] = (*CONTORNO, 255)   # pixel solto: só vizinhos transparentes
    m = np.zeros((10, 10), bool)
    m[4, 4] = True
    assert vp.apagar(a, m)[4, 4, 3] == 0


def test_sem_o_sprite_nada_muda(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_ACESSORIOS_DIR", str(tmp_path))
    assert vp.caminho() == tmp_path / "pokemon" / "pokebola.png"
    assert not vp.disponivel()
    img = _qimg(_quadro())
    assert vp.criar()(img) is img
    _bola(tmp_path)
    assert vp.disponivel()


def test_quadros_reais_frente_troca_costas_nao(tmp_path):
    fn = vp.criar(_bola(tmp_path, lado=18))
    base = ca.ANCORA_JSON.parent
    for folha, tag, muda in (("condessa-sheet", "idle", True), ("costas2/costas2-sheet", "costas", False)):
        d = json.loads((base / f"{folha}.json").read_text())
        fr = d["frames"] if isinstance(d["frames"], list) else list(d["frames"].values())
        t = next(t for t in d["meta"]["frameTags"] if t["name"] == tag)
        f = fr[t["from"]]["frame"]
        img = QImage(str(base / f"{folha}.png")).copy(f["x"], f["y"], f["w"], f["h"])
        out = fn(img)
        assert (out is not img) == muda, tag
        if muda:
            a = vp._np(out)
            bola = (a[..., :3] == BOLA).all(-1)
            assert bola.sum() == 18 * 18   # o apagado do idle tem 16 px de largura: 16 + 2
            assert not (vp.mascara_laranja(a) & ~bola).any()   # o vermelho da bola é da família laranja


def test_quadros_reais_nada_do_pochita_fora_da_bola(tmp_path):
    """Discos 16/18/20/22 nos quadros de frente, sentada, levantar e escada (e o andar espelhado): a bola
    nunca passa da do idle, quase todo o apagado fica sob ela (o resto vira vestido) e nenhum laranja
    sobra perto dela."""
    for lado in (16, 20, 22):
        _bola(tmp_path, lado=lado, nome=f"pokebola-{lado}.png", disco=True)
    bolas = vp._carregar(_bola(tmp_path, lado=18, disco=True))
    base = ca.ANCORA_JSON.parent
    casos = (("condessa-sheet", "idle", 7), ("condessa-sheet", "andar", 2), ("condessa-sheet", "acenar", 10),
             ("fogueira/fogueira-sheet", "sentada", 0), ("fogueira/fogueira-sheet", "levantar", 3),
             ("escada/escada-sheet", "chegar-topo", 10), ("costas2/costas2-sheet", "virar-costas", 3))
    for folha, tag, i in casos:
        d = json.loads((base / f"{folha}.json").read_text())
        fr = d["frames"] if isinstance(d["frames"], list) else list(d["frames"].values())
        t = next(t for t in d["meta"]["frameTags"] if t["name"] == tag)
        f = fr[t["from"] + i]["frame"]
        q = vp._np(QImage(str(base / f"{folha}.png")))[f["y"]:f["y"] + f["h"], f["x"]:f["x"] + f["w"]]
        for a in (q.copy(), q[:, ::-1].copy()):   # o andar para o outro lado é o espelho
            m = vp.mascara_apagar(a, vp.achar_pochita(a)[0])
            sprite, ox, oy = vp.posicionar(m, bolas)
            ys, xs = np.nonzero(m)
            lado = sprite.shape[0]
            dentro = (ys - oy >= 0) & (ys - oy < lado) & (xs - ox >= 0) & (xs - ox < lado)
            coberto = np.zeros(len(ys), bool)
            coberto[dentro] = sprite[(ys - oy)[dentro], (xs - ox)[dentro], 3] > 0
            assert lado <= vp.LADO_MAX and coberto.mean() > 0.8, tag
            out = vp.trocar(a, bolas)
            sob = np.zeros(a.shape[:2], bool)
            h, w = sprite.shape[:2]
            sob[max(oy, 0):oy + h, max(ox, 0):ox + w] = True
            perto = vp._dilatar(sob, 3) & ~sob
            assert not (vp.mascara_laranja(out) & perto).any(), tag


def test_lamina_da_serra_acima_da_cabeca_sai_e_a_corrente_fica(tmp_path):
    """Idle/andar: a lâmina (prata, contorno e dentes escuros) fica em cima da cabeça do Pochita, fora das
    linhas dele. Sai do quadro sem aumentar a bola; a corrente dourada ao lado fica."""
    DENTE, CORRENTE = (28, 25, 35), (214, 199, 143)
    a = _quadro()
    a[2:11, 20] = (*CORRENTE, 255)
    a[9:11, 11:17] = (*SERRA, 255)      # a lâmina, encostada no contorno (linha 11)
    a[8, 11:17] = (*DENTE, 255)         # o contorno de cima
    a[7, 11:17:2] = (*DENTE, 255)       # os dentes
    achado = vp.achar_pochita(a)
    base = vp.mascara_apagar(a, achado[0])
    serra = vp.mascara_serra_acima(a, achado[0], base)
    assert serra[9:11, 11:17].all() and serra[8, 11:17].all() and serra[7, 11:17:2].all()
    assert not serra[:, 20].any()
    assert not vp.mascara_serra_acima(_quadro(), achado[0], base).any()   # sem lâmina, nada
    fn = vp.criar(_bola(tmp_path, lado=16, disco=True))
    out = vp._np(fn(_qimg(a)))
    for cor in (SERRA, DENTE):
        assert not (out[..., :3] == cor).all(-1).any(), cor
    assert (out[2:5, 20, :3] == CORRENTE).all()
    # a bola é a mesma de sem a lâmina (a lâmina não entra na conta do tamanho)
    sem = _quadro()
    sem[2:11, 20] = (*CORRENTE, 255)
    assert ((vp._np(fn(_qimg(sem)))[..., :3] == BOLA).all(-1) == (out[..., :3] == BOLA).all(-1)).all()


def _quadro_real(folha, tag, i):
    base = ca.ANCORA_JSON.parent
    d = json.loads((base / f"{folha}.json").read_text())
    fr = d["frames"] if isinstance(d["frames"], list) else list(d["frames"].values())
    t = next(t for t in d["meta"]["frameTags"] if t["name"] == tag)
    f = fr[t["from"] + i]["frame"]
    return vp._np(QImage(str(base / f"{folha}.png")))[f["y"]:f["y"] + f["h"], f["x"]:f["x"] + f["w"]].copy()


def test_pochita_desbotado_do_cha_e_do_onigiri_vira_bola():
    """RQ1: no comer/chá/pétala o Pochita foi desenhado em tons de pele. Desde o RC1 de 2026-12-02 a folha o
    traz laranja e ele é achado pela família; repintado como era, ``achar_palido`` ainda o acha no vestido,
    entre o meio e o joelho. No idle (laranja), de frente sem ele e de costas, nada."""
    for folha, tag, i in (("comer/comer-sheet", "cha-segurar", 5), ("comer/comer-sheet", "comer-onigiri", 20),
                          ("terreno/terreno-sheet", "petala", 10)):
        a = _quadro_real(folha, tag, i)
        assert vp.mascara_laranja(a)[vp.achar_pochita(a)[0]].all(), tag
        a[vp.mascara_laranja(a), :3] = (135, 80, 79)
        r = vp.achar_pochita(a)
        assert r is not None, tag
        m, (x0, y0, x1, y1) = r
        ys = np.nonzero(a[..., 3] > 0)[0]
        alt = ys.max() - ys.min()
        assert vp.PALIDO_PX[0] <= m.sum() <= vp.PALIDO_PX[1], tag
        assert ys.min() + 0.55 * alt <= (y0 + y1) / 2 <= ys.min() + 0.85 * alt, tag
        assert not vp.mascara_laranja(a)[m].any(), tag
    for folha, tag, i in (("condessa-sheet", "idle", 0), ("costas2/costas2-sheet", "costas", 0),
                          ("condessa-sheet", "thinking", 5)):
        assert vp.achar_palido(_quadro_real(folha, tag, i)) is None, tag


def test_figura_cortada_na_reta_recorta_a_bola(tmp_path):
    """Parapeito de lado: a grade passa na frente e o desenho acaba numa reta no meio do Pochita; a bola acaba
    na mesma reta."""
    a = np.zeros((60, 60, 4), np.uint8)
    a[5:55, 30:50] = (211, 196, 189, 255)
    a[24:33, 30:37] = (*LARANJA, 255)
    bolas = [vp._np(QImage(str(_bola(tmp_path, lado=18))))]
    out = vp.trocar(a, bolas)
    assert vp.cortado(a, vp.achar_pochita(a)[0])
    assert (out[..., 3] == a[..., 3]).all() and (out != a).any()
    # com o contorno entre o laranja e o vazio não é corte: a bola pode passar da silhueta, como antes
    a[23:34, 30:31] = (29, 0, 6, 255)
    assert not vp.cortado(a, vp.achar_pochita(a)[0])


def test_parapeito_real_so_o_de_lado_e_cortado():
    for tag, i, corta in (("terreno:parapeito", 0, True), ("terreno:parapeito-chegar", 5, True),
                          ("terreno:parapeito-chegar", 0, False), ("terreno:petala", 0, False)):
        a = _quadro_real("terreno/terreno-sheet", tag.split(":")[1], i)
        achado = vp.achar_pochita(a)
        assert achado is not None, (tag, i)
        assert vp.cortado(a, achado[0]) is corta, (tag, i)
