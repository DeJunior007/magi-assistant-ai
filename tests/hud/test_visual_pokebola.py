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
    todo o apagado, centrado na horizontal, com o topo no topo do apagado e subindo pouco."""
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
    assert lado >= 16 + vp.MARGEM and lado in (18, 20)
    assert ox == (13 + 28 + 1 - lado) // 2
    assert 11 - vp.SUBIR_MAX <= oy <= 11
    ys, xs = np.nonzero(m)
    assert (sprite[ys - oy, xs - ox, 3] > 0).all()   # nada do apagado fora da parte opaca


def test_sem_tamanho_que_cubra_amplia_o_maior(tmp_path):
    bolas = vp._carregar(_bola(tmp_path, lado=8, disco=True))
    a = _quadro()
    m = vp.mascara_apagar(a, vp.achar_pochita(a)[0])
    sprite, ox, oy = vp.posicionar(m, bolas)
    ys, xs = np.nonzero(m)
    assert sprite.shape[0] >= 18 and (sprite[ys - oy, xs - ox, 3] > 0).all()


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
    """Discos 16/18/20/22 nos quadros de frente, sentada, levantar e escada (e o andar espelhado): todo
    pixel apagado fica sob a parte opaca da bola e nenhum laranja sobra perto dela."""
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
            assert (sprite[ys - oy, xs - ox, 3] > 0).all(), tag
            assert sprite.shape[0] <= 22 and ys.min() - oy <= vp.SUBIR_MAX, tag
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
