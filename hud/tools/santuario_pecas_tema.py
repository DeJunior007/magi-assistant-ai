"""T1 do santuário em peças: da pasta da arte ao tema instalado (SDD ``santuario-pecas``, design §8 e §12).

    .venv/bin/python hud/tools/santuario_pecas_tema.py PASTA --nome ruina [--luz '#ffb060'] [--herda TEMA]
        [--base PASTA_DE_REFERENCIA] [--instalar] [--destino PASTA_DE_TEMAS]

``PASTA`` é ``…/pecas-v2/<tema>/``, com ``fundo/``, ``cenario/`` e ``graficos/`` (qualquer uma pode faltar)
e os PNG com
alfa. Os nomes são os das peças (``santuario_pecas.POR_NOME``) e os apelidos ``estrutura`` e ``molduras``. Sem
``--instalar`` nada é gravado: só confere e diz. Com ele, grava em ``<destino>/<nome>/`` (padrão
``~/.local/share/magi/santuario/temas``, fora do repo); o tema só aparece na tela quando alguém o escolhe.

Cada peça:

1. **caixa**: o tamanho exato, ou um múltiplo com a mesma proporção (± 1%), reduzido por vizinho mais
próximo; outro
   tamanho é recusado (esticar esconderia uma forma errada);
2. **alfa** 0 ou 255 (beirada dura: sem franja de céu); o ``ceu*`` tem de ser todo opaco. Exceções (§12.7): as
   ``molduras`` guardam o vidro translúcido (alfa de ``OPACO`` para cima; abaixo dele vira 0) e a fita
   ``molduras-led`` é só luz, com o alfa inteiro;
3. com ``--base`` (a pilha aprovada, D14), as ``travada`` são **alinhadas** (± 6 px, pelo alfa), recortadas
pela
   silhueta dela, com os buracos preenchidos pela cor vizinha, e todas passam pela conferência relativa
   (``santuario_pecas_check``). Sem ``--base``, vale a **absoluta**: os números do contrato, medidos na
   própria peça.

A **pilha** inteira é conferida pelo alfa do ``ambiente.webp`` (folga de 4 px): buraco, abertura tampada. As
molduras (e a fita) não podem tampar as aberturas do ``molduras.webp`` e têm de cobrir as caixas de texto
(``santuario_layout.CAIXAS``); entre uma caixa e outra elas podem deixar o cenário aparecer. Se a pilha
falha, as peças do cenário entram como ``falha`` e o HUD fica no quarto de sempre.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "hud"))
sys.path.insert(0, str(RAIZ / "hud" / "tools"))

import santuario_pecas_check as ck  # noqa: E402
from wired import santuario_layout as lay  # noqa: E402
from wired import santuario_pecas as pc  # noqa: E402

FOLGA = 4  # px das beiradas que podem variar
MANCHA = 16  # px juntos para contar como defeito
BUSCA = 6
#: âncora (começo do nome) → quanto da caixa tem de estar coberto
COBRE = {"tela": 0.98, "faixa": 1.0, "trilho": 0.90, "vidro": 0.60, "placa": 0.95}
INTEIRAS = {p.nome for p in pc.PECAS_INTEIRAS}


def nomear(arquivo: Path) -> str:
    return pc.APELIDOS.get(arquivo.stem, arquivo.stem)


def para_caixa(img: np.ndarray, caixa: tuple) -> np.ndarray | None:
    """``img`` no tamanho da caixa, ou None se não é ela nem um múltiplo com a mesma proporção."""
    h, w = img.shape[:2]
    cw, ch = caixa[2:]
    if (w, h) == (cw, ch):
        return img
    kx, ky = w / cw, h / ch
    if kx < 1 or abs(kx / ky - 1) > 0.01:
        return None
    return np.asarray(Image.fromarray(img).resize((cw, ch), Image.Resampling.NEAREST)).copy()


def alfa_duro(img: np.ndarray) -> np.ndarray:
    out = img.copy()
    out[..., 3] = np.where(img[..., 3] >= ck.OPACO, 255, 0)
    out[out[..., 3] == 0] = 0
    return out


def alfa_vidro(img: np.ndarray) -> np.ndarray:
    """(§12.7) As molduras: o vidro fica translúcido; só o quase transparente (franja) vira 0."""
    out = img.copy()
    out[out[..., 3] < ck.OPACO] = 0
    return out


def travar(img: np.ndarray, ref: np.ndarray) -> np.ndarray:
    """Alinha pelo alfa (± ``BUSCA`` px), recorta pela silhueta de ``ref`` e fecha os buracos com a cor
    vizinha."""
    mr, mi = ref[..., 3] >= ck.OPACO, img[..., 3] >= ck.OPACO
    p = np.pad(mi, BUSCA)
    h, w = mr.shape
    melhor = max(

            (
                int((p[BUSCA - dy : BUSCA - dy + h, BUSCA - dx : BUSCA - dx + w] & mr).sum()),
                -abs(dx) - abs(dy),
                dx,
                dy,
            )
            for dy in range(-BUSCA, BUSCA + 1)
            for dx in range(-BUSCA, BUSCA + 1)

    )
    dx, dy = melhor[2:]
    out = np.pad(img, ((BUSCA, BUSCA), (BUSCA, BUSCA), (0, 0)))[
        BUSCA - dy : BUSCA - dy + h, BUSCA - dx : BUSCA - dx + w
    ]
    opaco = out[..., 3] >= ck.OPACO
    if opaco.any():
        i = ndimage.distance_transform_edt(~opaco, return_distances=False, return_indices=True)
        out = out[i[0], i[1]]
    out = out.copy()
    out[..., 3] = np.where(mr, 255, 0)
    out[~mr] = 0
    return out


def _borda_perto(img: np.ndarray, y: int, x0: int, x1: int, tol: int) -> bool:
    """Há uma borda horizontal forte (alfa ou luz) a ± ``tol`` px de ``y``?"""
    for canal, minimo in ((ck._alfa(img), ck.LIMIAR_ALFA), (ck._luz(img), ck.LIMIAR_LUZ)):
        c = canal[:, max(0, x0) : x1 + 1]
        if c.size == 0:
            return False
        c = np.pad(c, ((1, 1), (0, 0)))  # a beirada da caixa também é borda
        d = np.abs(np.diff(c.mean(axis=1)))  # d[i]: entre as linhas i−1 e i
        jan = d[max(0, y - ck.JANELA) : y + ck.JANELA + 1]
        perto = d[max(0, y - tol) : y + tol + 2]
        if perto.size and perto.max() >= minimo and perto.max() >= ck.DOMINIO * jan.max():
            return True
    return False


def conferir_absoluta(peca: pc.Peca, img: np.ndarray) -> ck.Resultado:
    """A peça contra os números do contrato (não há peça de referência)."""
    r = ck.Resultado()
    x, y, w, h = peca.caixa
    m = img[..., 3] >= ck.OPACO
    if not m.any():
        r.falha("vazia")
        return r
    if peca.nome in pc.CEUS_PLANOS:  # um plano do fundo tem alfa, mas vai até a borda de baixo
        if not m[-1].all():
            r.falha("o plano não chega inteiro à borda de baixo")
        return r
    if peca.plano == "fundo":
        if not m.all():
            r.falha(f"o céu tem {int((~m).sum())} px transparentes")
        return r
    if peca.nome in INTEIRAS:
        return r  # a pilha e as molduras são conferidas inteiras
    vidro = next((a.valor for a in peca.ancoras if a.nome == "vidro"), None)
    for a in peca.ancoras:
        if a.tipo == "linha_y" and a.nome == "placa":  # as correntes passam para trás da placa
            if not m[a.valor[0] - y : a.valor[0] - y + 4].any(axis=1).all():
                r.falha(f"âncora placa: não chega a y {a.valor[0] + 3}")
        elif a.tipo == "linha_y":
            ay, x0, x1 = a.valor
            if not _borda_perto(img, ay - y, x0 - x, x1 - x, a.tol or 2):
                r.falha(f"âncora {a.nome}: sem borda em y {ay} (± {a.tol or 2})")
        elif a.tipo == "caixa":
            cx, cy, cw, ch = a.valor
            cob = ck._cobertura(img, cx - x, cy - y, cw, ch)
            quer = next((v for k, v in COBRE.items() if a.nome.startswith(k)), 0.10)
            if cob < quer:
                r.falha(f"âncora {a.nome}: {cob:.0%} coberta (quer {quer:.0%})")
        elif a.nome == "gancho":
            t = ck._topo_alfa(img, a.valor[0] - x, a.valor[1] - y)
            if t is None or abs(t - (a.valor[1] - y)) > 6:
                r.falha(f"âncora gancho: o topo não está em y {a.valor[1]} (± 6)")
        elif a.nome == "chama" and vidro is not None:
            continue  # apagada: a chama é do HUD, na âncora
        elif not m[
            max(0, a.valor[1] - y - 12) : a.valor[1] - y + 13,
            max(0, a.valor[0] - x - 12) : a.valor[0] - x + 13,
        ].any():
            r.falha(f"âncora {a.nome}: nada em volta de {a.valor}")
    return r


def _manchas(m: np.ndarray) -> list[tuple[int, int, int]]:
    """(px, x, y) das manchas de ``m`` com ≥ ``MANCHA`` px, a maior primeiro."""
    rot, n = ndimage.label(m)
    if not n:
        return []
    tam = ndimage.sum_labels(m, rot, range(1, n + 1))
    cx = ndimage.find_objects(rot)
    return sorted(
        ((int(t), cx[i][1].start, cx[i][0].start) for i, t in enumerate(tam) if t >= MANCHA), reverse=True
    )


def comparar_alfa(alfa: np.ndarray, ref: np.ndarray, zona: np.ndarray | None = None) -> list[str]:
    """Buracos (opaco na ``ref``) e aberturas tampadas (vazio nela), fora da folga das beiradas."""
    k = np.ones((3, 3), bool)
    dentro = ndimage.binary_erosion(ref >= 230, k, FOLGA, border_value=1)
    fora = ndimage.binary_erosion(ref <= 25, k, FOLGA, border_value=1)
    if zona is not None:
        dentro, fora = dentro & zona, fora & zona
    out = []
    for nome, m in (("buraco", dentro & (alfa < 250)), ("abertura tampada", fora & (alfa > 5))):
        ms = _manchas(m)
        if ms:
            out.append(f"{len(ms)} {nome}(s): a maior com {ms[0][0]} px em x {ms[0][1]}, y {ms[0][2]}")
    return out


def conferir_molduras(alfa: np.ndarray, ref: np.ndarray, fita: np.ndarray | None = None) -> list[str]:
    """(§12.7) As molduras de um tema: nenhuma abertura do ``ref`` (o alfa de hoje) tampada, nem pela fita, e
    nenhuma caixa de texto descoberta (alfa abaixo de ``OPACO``: o texto ficaria solto no cenário)."""
    k = np.ones((3, 3), bool)
    fora = ndimage.binary_erosion(ref <= 25, k, FOLGA, border_value=1)
    caixas = np.zeros(ref.shape, bool)
    for c in lay.CAIXAS.values():
        x0, y0, x1, y1 = lay.caixa_tela(c, ref.shape[1], ref.shape[0])
        caixas[y0:y1, x0:x1] = True
    testes = [("caixa de texto descoberta", caixas & (alfa < ck.OPACO)),
              ("abertura tampada", fora & (alfa > 5))]
    if fita is not None:
        testes.append(("abertura tampada pela fita", fora & (fita > 5)))
    out = []
    for nome, m in testes:
        ms = _manchas(m)
        if ms:
            out.append(f"{len(ms)} {nome}(s): a maior com {ms[0][0]} px em x {ms[0][1]}, y {ms[0][2]}")
    return out


def _alfa_de(caminho: Path) -> np.ndarray:
    return np.asarray(Image.open(caminho).convert("RGBA"))[..., 3]


def alfa_da_pilha(m: pc.Montagem) -> np.ndarray:
    tela = Image.new("RGBA", pc.TELA)
    for a in m.pilha or ():
        tela.alpha_composite(Image.open(a.caminho).convert("RGBA"), a.caixa[:2])
    return np.asarray(tela)[..., 3]


def preparar(origem: Path, base: Path | None) -> tuple[dict[str, np.ndarray], dict[str, ck.Resultado]]:
    """As peças da pasta prontas, e o resultado de cada uma (as recusadas só têm resultado)."""
    prontas: dict[str, np.ndarray] = {}
    res: dict[str, ck.Resultado] = {}
    for camada in pc.CAMADAS:
        for arq in sorted((origem / camada).glob("*.png")):
            nome = nomear(arq)
            r = res[nome] = ck.Resultado()
            peca = pc.POR_NOME.get(nome)
            if peca is None or pc.camada_da(nome) != camada:
                r.falha("não é uma peça desta camada")
                continue
            try:
                bruta = ck.carregar(arq)
            except (OSError, ValueError) as e:
                r.falha(f"ilegível: {e}")
                continue
            img = para_caixa(bruta, peca.caixa)
            if img is None:
                r.falha(
                    f"tamanho {bruta.shape[1]}×{bruta.shape[0]}; a caixa é {peca.caixa[2]}×{peca.caixa[3]}"
                )
                continue
            if nome == pc.MOLDURAS:
                img = alfa_vidro(img)
            elif nome != pc.LED:
                img = alfa_duro(img)
            ref = ck.base_da_peca(nome, base) if base is not None else None
            if ref is not None and peca.modo == "travada" and peca.plano != "fundo":
                img = travar(img, ref)
            res[nome] = ck.conferir_peca(peca, img, ref) if ref is not None else conferir_absoluta(peca, img)
            prontas[nome] = img
    return prontas, res


def _valor_toml(v) -> str:
    if isinstance(v, dict):
        return "{" + ", ".join(f"{k} = {_valor_toml(x)}" for k, x in v.items()) + "}"
    if isinstance(v, list):
        return "[" + ", ".join(_valor_toml(x) for x in v) + "]"
    return json.dumps(v, ensure_ascii=False)


def _tabelas_toml(prefixo: str, itens: list) -> str:
    out = ""
    for item in itens:
        if not isinstance(item, dict):
            continue
        filhas = {k: v for k, v in item.items()
                  if isinstance(v, list) and v and all(isinstance(x, dict) for x in v)}
        out += f"\n[[{prefixo}]]\n"
        out += "".join(f"{k} = {_valor_toml(v)}\n" for k, v in item.items() if k not in filhas)
        for k, v in filhas.items():
            out += _tabelas_toml(f"{prefixo}.{k}", v)
    return out


def animados_toml(arquivo: Path) -> str:
    """Os ``[[fundo.animado]]`` do ``tema.toml`` (hologramas, telão, veículos) como estavam, para regravar:
    são postos à mão, como as chaves do ``[fundo]``. Sem arquivo, ilegível ou sem animados: vazio."""
    import tomllib

    try:
        bruto = tomllib.loads(arquivo.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return ""
    fundo = bruto.get("fundo")
    itens = fundo.get("animado") if isinstance(fundo, dict) else None
    return _tabelas_toml("fundo.animado", itens) if isinstance(itens, list) else ""


def gravar(pasta: Path, nome: str, prontas: dict, res: dict, herda: str, luz: str, descricao: str) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    # as chaves do fundo são postas à mão: refazer a arte não as tira
    antigo = pc.carregar_tema(nome, [pasta.parent])
    fundo = antigo.fundo if antigo is not None else pc.Fundo()
    anteriores = pc.ler_conferencia(pasta) or {}
    conf = {k: v for k, v in anteriores.items() if k not in prontas and (pasta / f"{k}.png").is_file()}
    for n, img in prontas.items():
        arq = pasta / f"{n}.png"
        Image.fromarray(img).save(arq)
        conf[n] = {
            "resultado": res[n].resultado,
            "motivos": res[n].motivos,
            "sha256": hashlib.sha256(arq.read_bytes()).hexdigest(),
            "caixa": list(pc.POR_NOME[n].caixa),
        }
    linhas = {"nome": nome, "herda": herda, "descricao": descricao, "luz": luz}
    mudou = {k: v for k, v in fundo._asdict().items() if v != pc.Fundo._field_defaults[k] and k != "animados"}
    ceu = "".join(f"{k} = {json.dumps(v)}\n" for k, v in mudou.items() if not isinstance(v, pc.Plano))
    ceu = "\n[fundo]\n" + ceu if ceu else ""
    for k, v in mudou.items():
        if isinstance(v, pc.Plano):
            ceu += f"\n[fundo.{k}]\n" + "".join(f"{c} = {json.dumps(x)}\n" for c, x in v._asdict().items())
    ceu += animados_toml(pasta / "tema.toml")
    (pasta / "tema.toml").write_text(
        "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in linhas.items() if v) + ceu,
        encoding="utf-8",
    )
    (pasta / "conferencia.json").write_text(
        json.dumps({"tema": nome, "pecas": dict(sorted(conf.items()))}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )


def conferir_conjunto(nome: str, raizes: list[Path], prontas: dict, res: dict) -> list[str]:
    """A pilha e as molduras montadas como o HUD as monta. Uma falha derruba as peças da camada (``res``
    muda)."""
    m = pc.resolver(pc.ConfigPecas(nome), raizes)
    out = []
    mold = _alfa_de(pc.PASTA_IMAGENS / "molduras.webp")
    if m.pilha is not None:
        zona = ndimage.binary_dilation(mold < 230, iterations=12)
        for x, y, w, h in pc.POR_NOME["correntes"].partes:  # saíram do ambiente de hoje: com ou sem, vale
            zona[y : y + h, x : x + w] = False
        erros = comparar_alfa(alfa_da_pilha(m), _alfa_de(pc.PASTA_IMAGENS / "ambiente.webp"), zona)
        for n in prontas if erros else ():
            if pc.camada_da(n) == "cenario":
                res[n].falha("a pilha não passou")
        out += [f"cenário: {e}" for e in erros]
    elif any(pc.camada_da(n) == "cenario" for n in prontas):
        out.append("cenário: pilha incompleta (fica o quarto de sempre)")
    if pc.MOLDURAS in prontas:
        fita = prontas[pc.LED][..., 3] if pc.LED in prontas else None
        erros = conferir_molduras(prontas[pc.MOLDURAS][..., 3], mold, fita)
        if erros:
            res[pc.MOLDURAS].falha("as molduras tampam o cenário ou deixam texto descoberto")
            if pc.LED in res:
                res[pc.LED].falha("as molduras do tema não passaram")
        out += [f"gráficos: {e}" for e in erros]
    elif pc.LED in prontas:
        res[pc.LED].falha("fita de LED sem as molduras do tema")
        out.append("gráficos: fita de LED sem as molduras")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pasta", type=Path)
    ap.add_argument("--nome", required=True, help="o nome do tema instalado (não pode ser 'base')")
    ap.add_argument("--luz", default="", help="a cor das lâmpadas (#rrggbb): as peças vieram apagadas")
    ap.add_argument("--herda", default=pc.BASE)
    ap.add_argument("--descricao", default="")
    ap.add_argument("--base", type=Path, help="a pilha aprovada que serve de referência de silhueta")
    ap.add_argument("--destino", type=Path, help="a pasta dos temas")
    ap.add_argument("--instalar", action="store_true")
    a = ap.parse_args(argv)
    if not pc.nome_valido(a.nome) or a.nome == pc.BASE or not pc.nome_valido(a.herda):
        ap.error("nome de tema inválido")
    if a.luz and not pc._COR_OK.match(a.luz):
        ap.error("--luz é #rrggbb")
    prontas, res = preparar(a.pasta, a.base)
    if not res:
        print(f"nenhum PNG em {a.pasta}/{{{','.join(pc.CAMADAS)}}}", file=sys.stderr)
        return 2
    destino = a.destino or pc.pastas_temas()[0]
    args = (a.nome, prontas, res, a.herda, a.luz, a.descricao)
    with tempfile.TemporaryDirectory() as tmp:  # confere montado como o HUD monta, antes de gravar no lugar
        gravar(Path(tmp) / a.nome, *args)
        avisos = conferir_conjunto(a.nome, [Path(tmp), destino, *pc.pastas_temas()], prontas, res)
    for n, r in sorted(res.items()):
        print(f"{r.resultado.upper():6} {n:24} " + "; ".join(r.motivos))
    for av in avisos:
        print("PILHA  " + av)
    if a.instalar:
        gravar(destino / a.nome, *args)
        print(f"instalado em {destino / a.nome} (só aparece quando for escolhido)")
    return 1 if avisos or any(r.resultado == "falha" for r in res.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
