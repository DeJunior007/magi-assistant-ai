"""TEMPORÁRIO (quarto-vivo T1, 2026-12-30): o Learning Mode saiu; isto só mantém o ``gamerhud`` de pé
até o patch que tira dele estes imports. Apague junto com o patch."""

from types import SimpleNamespace


def BridgeProvider(enviar) -> None:  # noqa: N802 - o nome que o gamerhud importa
    return None


def nada() -> SimpleNamespace:
    """O que o ``gamerhud`` ainda preenche em ``WiredUI.learning``."""
    return SimpleNamespace(info=None, send_lm=None, overlay=SimpleNamespace(provider=SimpleNamespace(inner=None)))
