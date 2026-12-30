"""A marca da Ayanami no HUD (frente D do ``specs/pc-leve-ayanami``, D1, D11 e D17; Pedro, 2026-12-10).

O que vem dela sai como um telegrama: letra de máquina, frase de relatório e ``FIM`` no fim. O número da
estação (``RADIO_FREQUENCIA``) e as cores (as chaves ``ay*`` da paleta) ficam no ``santuario_layout``.

**A letra.** O projeto não tem uma fonte de máquina de escrever de verdade (com serifa, tipo Courier). A
mais próxima é a JetBrains Mono (``fonts``, "mono"), estreitada a ``ESTREITA`` % para caberem umas 14
letras na coluna do card, com os mesmos 26 px (em QHD) do resto.
Trocar de fonte é trocar ``FONTE`` e ``ESTREITA``.

``cortar``, ``assinar`` e ``quebrar`` não usam Qt: contam letras, que têm todas a mesma largura.
"""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtGui import QFont

from . import fonts

FIM = "■"  # o fim do telegrama
FONTE, PESO, ESTREITA = "mono", 600, 70
PX_QHD = 26  # o tamanho da letra em QHD
ALTURA = 0.73  # a maiúscula, em fração do tamanho


def px(largura: int) -> int:
    """O tamanho da letra numa tela de ``largura`` px: 26 em QHD, 18 em 1920. Fora do QHD, um tico menor: com
    o arredondamento, o acento de uma linha tocaria a cedilha da outra."""
    return PX_QHD if largura == 2560 else max(8, (PX_QHD - 1) * largura // 2560)


@lru_cache(maxsize=8)
def _fonte(tam: int) -> QFont:
    f = fonts.font(FONTE, tam, PESO)
    f.setStretch(ESTREITA)
    return f


def fonte(largura: int) -> QFont:
    return QFont(_fonte(px(largura)))


def cortar(s: str, colunas: int) -> str:
    return s if len(s) <= colunas else s[: max(0, colunas - 1)].rstrip() + "…"


def assinar(s: str, colunas: int) -> str:
    """``s`` com o ■: separado, colado ou, sem lugar, depois de um corte com "…"."""
    if len(s) + 2 <= colunas:
        return f"{s} {FIM}"
    return cortar(s, colunas - 1) + FIM


def quebrar(texto: str, colunas: int, linhas: int) -> list[str]:
    """``texto`` em até ``linhas`` linhas de ``colunas`` letras, com o ■ no fim. A palavra maior que a linha
    é partida com hífen; o que não couber sai com "…"."""
    out = [""]
    for palavra in texto.split():
        while palavra:
            cabe = colunas - len(out[-1]) - (1 if out[-1] else 0)
            if len(palavra) <= cabe:
                out[-1] = f"{out[-1]} {palavra}".strip()
                break
            if out[-1]:
                out.append("")
                continue
            out[-1], palavra = palavra[: colunas - 1] + "-", palavra[colunas - 1:]
    if len(out) > linhas:
        return [*out[: linhas - 1], cortar(out[linhas - 1] + " " * colunas, colunas - 1) + FIM]
    if len(out[-1]) + 2 > colunas and len(out) < linhas:  # não cabe o ■: ele desce com a última palavra
        antes, _, palavra = out[-1].rpartition(" ")
        return [*out[:-1], antes, assinar(palavra, colunas)] if antes else [*out, FIM]
    return [*out[:-1], assinar(out[-1], colunas)]


__all__ = ["ALTURA", "FIM", "assinar", "cortar", "fonte", "px", "quebrar"]
