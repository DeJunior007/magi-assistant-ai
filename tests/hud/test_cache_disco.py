"""Cache em disco da abertura do HUD (``wired.cache_disco``): quadros das folhas e máscaras das pétalas.

O que sai do cache tem de ser igual ao que sai do cálculo, e qualquer mudança nas imagens de entrada (mtime ou
tamanho) refaz o cálculo."""

from __future__ import annotations

import json
import os
import pickle
import time

import numpy as np
import pytest
from PySide6.QtGui import QColor, QImage
from wired import cache_disco, folhas
from wired import santuario_particulas as spart
from wired.folhas import Montador, Quadros, ponte


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    d = tmp_path / "cache"
    monkeypatch.setenv("MAGI_HUD_CACHE_DIR", str(d))
    return d


# ---------------------------------------------------------------- o módulo


def test_le_o_que_gravou_e_recusa_assinatura_velha(pasta, tmp_path):
    f = tmp_path / "entrada.txt"
    f.write_text("a")
    k = cache_disco.chave("teste", 1)
    assin = cache_disco.assinatura([f])
    assert cache_disco.ler("t", k, assin) is None  # nada gravado
    assert cache_disco.gravar("t", k, assin, ([b"x", 1], {b"k": (1, 2, (0, 0, 1, 1), b"z")}))
    valor = ([b"x", 1], {b"k": (1, 2, (0, 0, 1, 1), b"z")})
    assert cache_disco.ler("t", k, cache_disco.assinatura([f])) == valor
    st = os.stat(f)
    os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns + 1))  # só o mtime muda
    assert cache_disco.ler("t", k, cache_disco.assinatura([f])) is None
    os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns))
    assert cache_disco.ler("t", k, cache_disco.assinatura([f])) is not None
    f.write_text("ab")  # outro tamanho
    assert cache_disco.ler("t", k, cache_disco.assinatura([f])) is None
    assert not list(pasta.glob("*.tmp"))  # gravação atômica: nenhum temporário sobra


def test_arquivo_sumido_entra_na_assinatura(tmp_path):
    f = tmp_path / "x.png"
    sem = cache_disco.assinatura([f])
    f.write_bytes(b"1")
    assert sem != cache_disco.assinatura([f])
    assert sem == ((str(f), None, None),)


def test_recusa_classes_e_lixo(pasta):
    k = cache_disco.chave("teste")
    pasta.mkdir(parents=True)
    alvo = pasta / f"t-{k}.bin"
    alvo.write_bytes(pickle.dumps(((), os.getcwd)))  # uma função: o leitor não importa nada
    assert cache_disco.ler("t", k, ()) is None
    alvo.write_bytes(b"\x80\x05lixo")
    assert cache_disco.ler("t", k, ()) is None


def test_off_desliga(monkeypatch, tmp_path):
    monkeypatch.setenv("MAGI_HUD_CACHE_DIR", "off")
    assert cache_disco.pasta() is None
    assert not cache_disco.gravar("t", "k", (), 1)
    assert cache_disco.ler("t", "k", ()) is None


def test_pasta_padrao_fora_do_repo(monkeypatch, tmp_path):
    monkeypatch.delenv("MAGI_HUD_CACHE_DIR", raising=False)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    assert cache_disco.pasta() == tmp_path / "magi" / "hud"


def test_poda_os_velhos_e_o_excesso(pasta, monkeypatch):
    pasta.mkdir(parents=True)
    agora = time.time()
    velho, novo, outro = pasta / "a-1.bin", pasta / "b-2.bin", pasta / "nao-e-cache.txt"
    for p in (velho, novo, outro):
        p.write_bytes(b"x" * 10)
    os.utime(velho, (agora - 40 * 86400, agora - 40 * 86400))
    os.utime(outro, (agora - 40 * 86400, agora - 40 * 86400))
    cache_disco.podar(pasta, agora=agora)
    assert not velho.exists() and novo.exists() and outro.exists()  # só os arquivos do cache
    monkeypatch.setattr(cache_disco, "TETO_BYTES", 15)
    mais = pasta / "c-3.bin"
    mais.write_bytes(b"y" * 10)
    os.utime(novo, (agora - 10, agora - 10))
    cache_disco.podar(pasta, manter=mais, agora=agora)
    assert not novo.exists() and mais.exists()  # passou do teto: sai o mais velho


def test_ndarray_ida_e_volta():
    a = np.arange(12, dtype=np.int64).reshape(3, 4)
    b = cache_disco.np_de_simples(cache_disco.np_para_simples(a))
    assert b.dtype == a.dtype and np.array_equal(a, b) and b.flags.writeable


# ---------------------------------------------------------------- folhas.Quadros


def _png(path, cor_extra=None):
    img = QImage(8, 4, QImage.Format.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0))
    for x in range(4):
        img.setPixelColor(x, 1, QColor(200, 30 * x, 90, 255))
        img.setPixelColor(4 + x, 2, QColor(10, 200, 30 * x, 128))
    if cor_extra is not None:
        img.setPixelColor(7, 3, cor_extra)
    assert img.save(str(path))


def _folha(tmp_path, cor_extra=None):
    _png(tmp_path / "f.png", cor_extra)
    frames = [{"frame": {"x": 4 * i, "y": 0, "w": 4, "h": 4}, "duration": 100, "ref": [2, 4]}
              for i in range(2)]
    meta = {"image": "f.png", "frameTags": [{"name": "a", "from": 0, "to": 1}]}
    (tmp_path / "f.json").write_text(json.dumps({"frames": frames, "meta": meta}))
    m = Montador()
    m.add_folha(tmp_path / "f.json")
    a, b = m.tag("a")
    m.add_tag("ponte", ponte(a, b, 3, 50))  # misturas pontilhadas também entram
    return m.folha()


def _pixels(q):
    return [bytes(q.imagem(i).constBits()) for i in range(len(q.chaves))]


def test_quadros_do_cache_iguais_aos_calculados(pasta, tmp_path, monkeypatch):
    folha = _folha(tmp_path)
    monkeypatch.setenv("MAGI_HUD_CACHE_DIR", "off")
    calculado = Quadros(folha)
    monkeypatch.setenv("MAGI_HUD_CACHE_DIR", str(pasta))
    primeiro = Quadros(folha)  # grava
    assert len(list(pasta.glob("quadros-*.bin"))) == 1

    def nao_calcula(self, quadros):
        raise AssertionError("devia vir do cache")

    monkeypatch.setattr(Quadros, "_montar", nao_calcula)
    do_cache = Quadros(folha, cache=2)
    for q in (primeiro, do_cache):
        assert q.chaves == calculado.chaves and q._dados == calculado._dados
        assert q.distintos == calculado.distintos and q.bytes_comprimidos() == calculado.bytes_comprimidos()
        assert _pixels(q) == _pixels(calculado)
        assert [q.caixa_opaca(i) for i in range(len(q.chaves))] == [
            calculado.caixa_opaca(i) for i in range(len(q.chaves))]


def test_quadros_refaz_quando_a_png_muda(pasta, tmp_path):
    folha = _folha(tmp_path)
    antes = Quadros(folha)
    _png(tmp_path / "f.png", QColor(255, 255, 255, 255))  # um pixel a mais, mesmo caminho
    st = os.stat(tmp_path / "f.png")
    os.utime(tmp_path / "f.png", ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))
    depois = Quadros(folha)
    assert depois.chaves != antes.chaves
    assert len(list(pasta.glob("quadros-*.bin"))) == 1  # regravou o mesmo arquivo
    assert Quadros(folha).chaves == depois.chaves  # e a 3ª leitura vem do arquivo novo


def test_quadros_sem_a_png_ainda_falha(pasta, tmp_path):
    folha = _folha(tmp_path)
    Quadros(folha)
    (tmp_path / "f.png").unlink()
    with pytest.raises(FileNotFoundError):
        Quadros(folha)


def test_imagens_inclui_as_das_misturas(tmp_path):
    folha = _folha(tmp_path)
    assert folhas._imagens(folha.quadros) == {str(tmp_path / "f.png")}


# ---------------------------------------------------------------- pétalas: máscaras da copa


def test_mascaras_das_petalas_iguais_as_calculadas(pasta, monkeypatch):
    spart.pontos_copa.cache_clear()
    spart.mascara_molduras.cache_clear()
    try:
        m0 = spart._mascara_molduras()
        p0 = spart._pontos_copa()
        for _ in range(2):  # a 1ª grava, a 2ª lê
            spart.pontos_copa.cache_clear()
            spart.mascara_molduras.cache_clear()
            m, p = spart.mascara_molduras(), spart.pontos_copa()
            assert (m is None) == (m0 is None)
            if m0 is not None:
                assert m.dtype == m0.dtype and np.array_equal(m, m0)
            assert p.dtype == p0.dtype and np.array_equal(p, p0)
        assert len(list(pasta.glob("particulas-*.bin"))) == 2
    finally:
        spart.pontos_copa.cache_clear()
        spart.mascara_molduras.cache_clear()


def test_quadros_com_cache_de_forma_errada_recalcula(pasta, tmp_path):
    folha = _folha(tmp_path)
    certo = Quadros(folha)
    (arq,) = pasta.glob("quadros-*.bin")
    assin, _ = pickle.loads(arq.read_bytes())
    arq.write_bytes(pickle.dumps((assin, ([b"x"], {}))))  # assinatura válida, conteúdo sem sentido
    q = Quadros(folha)
    assert q.chaves == certo.chaves and _pixels(q) == _pixels(certo)
