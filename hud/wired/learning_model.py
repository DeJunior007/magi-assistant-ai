"""TEMPORÁRIO (quarto-vivo T1, 2026-12-30): o Learning Mode saiu; isto só mantém o ``gamerhud`` de pé
até o patch que tira dele estes imports. Apague junto com o patch."""


class LearningModel:
    def __init__(self, connected: bool = False) -> None:
        pass

    def on_state(self, *a, **kw) -> None:
        pass

    on_mouth = on_subtitle = on_speech = on_state


def check_say(text: str) -> None:
    return None
