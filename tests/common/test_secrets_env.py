"""Nome em MAIÚSCULAS é variável de ambiente; minúsculo segue no keyring (noticias-conserto)."""
from __future__ import annotations

from magi.common import secrets


def test_maiusculas_vem_do_ambiente(monkeypatch):
    def nunca(*a, **k):  # pragma: no cover
        raise AssertionError("não devia ir ao keyring")

    monkeypatch.setattr(secrets.keyring, "get_password", nunca)
    monkeypatch.setenv("GEMINI_API_KEY", "  valor  ")
    assert secrets.get_secret("GEMINI_API_KEY") == "valor"
    monkeypatch.setenv("GEMINI_API_KEY", "")
    assert secrets.get_secret("GEMINI_API_KEY") is None
    monkeypatch.delenv("GEMINI_API_KEY")
    assert secrets.get_secret("GEMINI_API_KEY") is None and not secrets.has_secret("GEMINI_API_KEY")


def test_minusculas_seguem_no_keyring(monkeypatch):
    pedidos = []
    monkeypatch.setattr(secrets.keyring, "get_password", lambda s, n: pedidos.append((s, n)) or "k")
    monkeypatch.setenv("gemini-1", "nao-usar")
    assert secrets.get_secret("gemini-1") == "k"
    assert secrets.get_secret("Gemini_Key") == "k"   # misto também é keyring
    assert pedidos == [(secrets.SERVICE, "gemini-1"), (secrets.SERVICE, "Gemini_Key")]
