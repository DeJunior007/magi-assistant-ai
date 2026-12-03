"""O motor da luz do santuário na GPU: OpenGL 3.3 **fora da tela** (SDD ``santuario-luz``, T2 e S6).

``Motor`` tem o contexto, as texturas e os cinco passes (``santuario_gpu_shaders``). Quem o usa é o
``santuario_gpu_luz`` (a ``TelaSantuario`` não fala com ele). Um quadro é::

    motor.enviar("ela", imagem, retangulo)     # só o pedaço que mudou sobe para a placa
    motor.desenhar(receita, t, cam, atores, fogo, lanternas, ...)
    motor.pedir()                              # leitura por PBO, sem esperar
    ...no quadro seguinte...
    motor.receber(imagem)                      # o anterior; ``False`` = a placa não acabou: não espera

Ler direto (``ler``) faz a thread da interface esperar a placa; pelo PBO a imagem chega um quadro
depois e ninguém espera (a medida das duas está no LEIA da entrega e no ``design.md`` §3). Qualquer
problema vira ``Falhou``; quem chama fecha o motor e volta para a CPU. ``fechar()`` pode ser chamado
a qualquer hora e mais de uma vez.

Sem PyOpenGL: as funções que o Qt não expõe bem em Python (PBO, cerca, envio de um retângulo) vêm
por ``ctypes``, pelo endereço que o próprio contexto dá.
"""

from __future__ import annotations

import ctypes
import logging
from pathlib import Path

import numpy as np
from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import (
    QImage,
    QOffscreenSurface,
    QOpenGLContext,
    QSurfaceFormat,
    QVector2D,
    QVector3D,
    QVector4D,
)
from PySide6.QtOpenGL import (
    QOpenGLFramebufferObject,
    QOpenGLFramebufferObjectFormat,
    QOpenGLShader,
    QOpenGLShaderProgram,
    QOpenGLTexture,
    QOpenGLVertexArrayObject,
)

from . import santuario_gpu_shaders as glsl

log = logging.getLogger(__name__)

REC = (690, 150, 1420, 870)  # o quarto visível (px QHD): o que a GPU pinta
MARGEM = 48  # as texturas têm isto a mais de cada lado (igual ao ``santuario_profundidade``)
TEX = (REC[0] - MARGEM, REC[1] - MARGEM, REC[2] + 2 * MARGEM, REC[3] + 2 * MARGEM)
W, H = REC[2], REC[3]
CAM = (34.0, 10.0)  # S2: px entre o céu e a frente, nos extremos da câmera
N_LANTERNAS, N_ATORES = 7, 6
CAMADAS = ("ela", "vivo")
RGBA = QImage.Format.Format_RGBA8888

_V, _I, _U, _P, _S = None, ctypes.c_int, ctypes.c_uint, ctypes.c_void_p, ctypes.c_ssize_t
_FUNCOES = {
    "glReadPixels": (_V, _I, _I, _I, _I, _U, _U, _P),
    "glTexSubImage2D": (_V, _U, _I, _I, _I, _I, _I, _U, _U, _P),
    "glPixelStorei": (_V, _U, _I),
    "glGenBuffers": (_V, _I, _P),
    "glDeleteBuffers": (_V, _I, _P),
    "glBindBuffer": (_V, _U, _U),
    "glBufferData": (_V, _U, _S, _P, _U),
    "glMapBufferRange": (_P, _U, _S, _S, _U),
    "glUnmapBuffer": (ctypes.c_ubyte, _U),
    "glFenceSync": (_P, _U, _U),
    "glClientWaitSync": (_U, _P, _U, ctypes.c_uint64),
    "glDeleteSync": (_V, _P),
    "glGetError": (_U,),
}
BGRA, BYTES, TEX2D, PBO = 0x80E1, 0x1401, 0x0DE1, 0x88EB


class Falhou(RuntimeError):
    """A GPU não serve: feche o motor e pinte na CPU."""


def _np(img: QImage) -> np.ndarray:
    """(h, bytes por linha) da imagem, sem cópia."""
    return np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())


def _rgba(img: QImage) -> np.ndarray:
    return _np(img)[:, : 4 * img.width()].reshape(img.height(), img.width(), 4).copy()


def ceu_relativo(ceu: QImage) -> QImage:
    """O céu (já no recorte ``TEX``) com o brilho relativo no alfa (0,25 = o céu liso daquela linha):
    prédio, nuvem e lua se separam, e o shader refaz as cores da hora sem arte nova."""
    a = _rgba(ceu.convertToFormat(RGBA))
    lum = a[..., :3].astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
    # o céu liso: a mediana da linha no alto; embaixo os prédios tomam a linha, então o percentil alto
    ys = np.arange(len(lum)) + TEX[1]
    liso = np.where(ys < 600, np.median(lum, axis=1), np.percentile(lum, 88, axis=1))
    liso = np.convolve(np.pad(liso, 20, mode="edge"), np.ones(41) / 41, mode="valid")
    r = np.clip(lum / np.maximum(liso, 8)[:, None], 0, 4)
    fino = r.copy()  # as estrelas (menos de 11 px) saem: de dia e na chuva não há estrela
    for op in (np.minimum, np.maximum):
        for k in (1, 2, 4, -1, -2, -4):
            fino = op(fino, np.roll(fino, k, 1))
    alto = ys < 620
    r[alto] = np.minimum(r, fino + 0.02)[alto]
    a[..., 3] = np.clip(r * 63.75, 1, 255)
    a = np.ascontiguousarray(a)
    return QImage(a.data, a.shape[1], a.shape[0], a.shape[1] * 4, RGBA).copy()


class Motor:
    """``ceu`` e ``ambiente``: as camadas inteiras, em px QHD. ``mapas``: a pasta com os dois PNG."""

    def __init__(self, ceu: QImage, ambiente: QImage, mapas: Path) -> None:
        self.ctx: QOpenGLContext | None = None
        self.surf: QOffscreenSurface | None = None
        self.placa = "?"
        self.tex: dict[str, QOpenGLTexture] = {}
        self.fbo: dict[str, QOpenGLFramebufferObject] = {}
        self.progs: dict[str, QOpenGLShaderProgram] = {}
        self.vao: QOpenGLVertexArrayObject | None = None
        self._locs: dict[tuple[str, str], int] = {}
        self._vals: dict[tuple[str, str], object] = {}
        self._pbos = (ctypes.c_uint * 2)()
        self._cerca: int | None = None  # a leitura pedida e ainda não recebida
        self._vez = 0
        self._cena: tuple | None = None
        self._versao = 0
        self._n = 0
        try:
            self._abrir(ceu, ambiente, mapas)
        except Falhou:
            self.fechar()
            raise
        except Exception as e:  # noqa: BLE001 - qualquer surpresa do GL é "não serve"
            self.fechar()
            raise Falhou(str(e)) from e

    # ------------------------------------------------------------------ abrir e fechar

    def _abrir(self, ceu: QImage, ambiente: QImage, mapas: Path) -> None:
        prof = QImage(str(mapas / "mapa-profundidade.png")).convertToFormat(RGBA)
        atras = QImage(str(mapas / "mapa-atras.png")).convertToFormat(RGBA)
        for img in (prof, atras):
            if (img.width(), img.height()) != TEX[2:]:
                raise Falhou(f"mapas do santuário ausentes ou de outro tamanho em {mapas}")
        f = QSurfaceFormat()
        f.setVersion(3, 3)
        f.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
        f.setOption(QSurfaceFormat.FormatOption.ResetNotification)  # placa reiniciada: o makeCurrent avisa
        self.ctx = QOpenGLContext()
        self.ctx.setFormat(f)
        if not self.ctx.create():
            raise Falhou("sem contexto OpenGL")
        self.surf = QOffscreenSurface()
        self.surf.setFormat(self.ctx.format())
        self.surf.create()
        self._corrente()
        try:
            self.gl = self.ctx.functions()
            self.placa = str(self.gl.glGetString(0x1F01))
            self.f = {}
            for nome, (volta, *args) in _FUNCOES.items():
                end = self.ctx.getProcAddress(nome.encode())
                if not end:
                    raise Falhou(f"sem {nome}")
                self.f[nome] = ctypes.CFUNCTYPE(volta, *args)(int(end))
            self.vao = QOpenGLVertexArrayObject()
            self.vao.create()
            self.vao.bind()
            self.progs = {
                n: self._prog(fs, glsl.VS_FIM if n == "fim" else glsl.VS) for n, fs in glsl.PASSES.items()
            }
            amb = ambiente.copy(*TEX).convertToFormat(QImage.Format.Format_RGBA8888_Premultiplied)
            # a luz pintada na arte: ela mesma em 1/24, bem borrada
            peq = amb.convertToFormat(QImage.Format.Format_RGB888).convertToFormat(RGBA)
            peq = peq.scaled(TEX[2] // 24, TEX[3] // 24, mode=Qt.TransformationMode.SmoothTransformation)
            a = _rgba(amb)
            self.base = tuple(float(v) for v in np.median(a[a[..., 3] > 200][:, :3], axis=0) / 255 * 1.25)
            vazia = QImage(TEX[2], TEX[3], RGBA)
            vazia.fill(0)
            self.tex = {
                "ceu": self._tex(ceu_relativo(ceu.copy(*TEX)), suave=True),
                "amb": self._tex(amb),
                "prof": self._tex(prof),
                "atras": self._tex(atras),
                "pintada": self._tex(peq, suave=True),
                **{n: self._tex(vazia) for n in CAMADAS},
            }
            self.fbo = {
                "cena": self._fbo(W, H, 0x8058, 0x2600),
                "luz": self._fbo(W, H, 0x881A),  # RGBA16F: a luz passa de 1 antes do brilho
                "b1": self._fbo(W // 4, H // 4, 0x881A),
                "b2": self._fbo(W // 4, H // 4, 0x881A),
                "fim": self._fbo(W, H, 0x8058),
            }
            self.f["glGenBuffers"](2, ctypes.byref(self._pbos))
            for b in self._pbos:
                self.f["glBindBuffer"](PBO, b)
                self.f["glBufferData"](PBO, W * H * 4, None, 0x88E1)  # STREAM_READ
            self.f["glBindBuffer"](PBO, 0)
            self._conferir()
        finally:
            self.ctx.doneCurrent()

    def _corrente(self) -> None:
        if self.ctx is None or not self.ctx.isValid() or not self.ctx.makeCurrent(self.surf):
            raise Falhou("contexto OpenGL perdido")

    def _conferir(self) -> None:
        e = self.f["glGetError"]()
        if e:
            raise Falhou(f"erro do OpenGL: 0x{e:04x}")

    def fechar(self) -> None:
        """Solta tudo com o contexto ligado (sem isto o Qt avisa de textura destruída sem contexto)."""
        ctx, self.ctx = self.ctx, None
        if ctx is None:
            return
        try:
            if ctx.isValid() and self.surf is not None and ctx.makeCurrent(self.surf):
                if self._cerca:
                    self.f["glDeleteSync"](self._cerca)
                if self._pbos[0]:
                    self.f["glDeleteBuffers"](2, ctypes.byref(self._pbos))
                for t in self.tex.values():
                    t.destroy()
                if self.vao is not None:
                    self.vao.release()
                    self.vao.destroy()
        except Exception:  # noqa: BLE001 - fechando: com a placa perdida não há o que soltar
            log.exception("luz na GPU: fechar")
        self._cerca, self._pbos = None, (ctypes.c_uint * 2)()
        self.tex, self.fbo, self.progs, self.vao = {}, {}, {}, None
        ctx.doneCurrent()
        if self.surf is not None:
            self.surf.destroy()
            self.surf = None

    @staticmethod
    def _prog(fs: str, vs: str) -> QOpenGLShaderProgram:
        p = QOpenGLShaderProgram()
        if not (
            p.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Vertex, vs)
            and p.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Fragment, fs)
            and p.link()
        ):
            raise Falhou(p.log())
        return p

    @staticmethod
    def _tex(img: QImage, suave: bool = False) -> QOpenGLTexture:
        t = QOpenGLTexture(QOpenGLTexture.Target.Target2D)  # os bytes como estão: sem conversão e sem mipmaps
        t.setFormat(QOpenGLTexture.TextureFormat.RGBA8_UNorm)
        t.setSize(img.width(), img.height())
        t.setMipLevels(1)
        t.allocateStorage()
        t.setData(QOpenGLTexture.PixelFormat.RGBA, QOpenGLTexture.PixelType.UInt8, img.constBits())
        f = QOpenGLTexture.Filter.Linear if suave else QOpenGLTexture.Filter.Nearest
        t.setMinMagFilters(f, f)
        t.setWrapMode(QOpenGLTexture.WrapMode.ClampToEdge)
        return t

    def _fbo(self, w: int, h: int, formato: int, filtro: int = 0x2601) -> QOpenGLFramebufferObject:
        ff = QOpenGLFramebufferObjectFormat()
        ff.setAttachment(QOpenGLFramebufferObject.Attachment.NoAttachment)
        ff.setInternalTextureFormat(formato)
        fb = QOpenGLFramebufferObject(QSize(w, h), ff)
        if not fb.isValid():
            raise Falhou(f"FBO {w}x{h} inválido")
        self.gl.glBindTexture(TEX2D, fb.texture())
        for par, v in ((0x2801, filtro), (0x2800, filtro), (0x2802, 0x812F), (0x2803, 0x812F)):
            self.gl.glTexParameteri(TEX2D, par, v)
        return fb

    # ------------------------------------------------------------------ um quadro

    def enviar(self, camada: str, img: QImage, r: QRect) -> None:
        """Sobe o retângulo ``r`` de ``img`` (``ARGB32_Premultiplied``, tamanho ``TEX``) para a camada."""
        r = r.intersected(QRect(0, 0, TEX[2], TEX[3]))
        if r.isEmpty():
            return
        self._corrente()
        f, linha = self.f, img.bytesPerLine()
        self.gl.glActiveTexture(0x84C0)
        self.tex[camada].bind()
        f["glPixelStorei"](0x0CF2, linha // 4)  # UNPACK_ROW_LENGTH
        inicio = _np(img).ctypes.data + r.y() * linha + 4 * r.x()
        f["glTexSubImage2D"](TEX2D, 0, r.x(), r.y(), r.width(), r.height(), BGRA, BYTES, inicio)
        f["glPixelStorei"](0x0CF2, 0)
        if camada == "ela":
            self._versao += 1

    def _uniforme(self, nome: str, u: str, v) -> None:
        chave = (nome, u)
        if self._vals.get(chave) == v:  # o programa guarda o valor: só sobe o que mudou
            return
        self._vals[chave] = v
        p = self.progs[nome]
        loc = self._locs.get(chave)
        if loc is None:
            loc = self._locs[chave] = p.uniformLocation(u)
        if isinstance(v, (int, float)):
            p.setUniformValue1f(loc, float(v))
        else:
            p.setUniformValue(loc, {2: QVector2D, 3: QVector3D, 4: QVector4D}[len(v)](*v))

    def _passe(self, nome: str, alvo: str, texs: dict, vals: dict) -> None:
        fb, p = self.fbo[alvo], self.progs[nome]
        fb.bind()
        self.gl.glViewport(0, 0, fb.width(), fb.height())
        p.bind()
        for n, (u, t) in enumerate(texs.items()):
            self.gl.glActiveTexture(0x84C0 + n)
            self.gl.glBindTexture(TEX2D, self.tex[t].textureId() if t in self.tex else self.fbo[t].texture())
            if self._vals.get((nome, u)) != ("t", n):
                self._vals[nome, u] = ("t", n)
                p.setUniformValue1i(p.uniformLocation(u), n)
        self._uniforme(nome, "tam", (W, H))
        for u, v in vals.items():
            self._uniforme(nome, u, v)
        self.gl.glDrawArrays(0x0004, 0, 3)

    def desenhar(
        self,
        receita: dict,
        t: float,
        cam: tuple[float, float],
        atores: list[tuple[tuple[float, ...], tuple[float, ...]]],
        fogo: tuple[float, float, float, float],
        lanternas: list[tuple[float, float, float, float]],
        pixel: bool = False,
        raios: float = 1.0,
        relevo: float = 1.0,
        tem_vivo: bool = False,
    ) -> None:
        """Um quadro. ``cam``: −1 a 1 por eixo. ``atores``: pares (``ator``, ``pes``) dos shaders, px
        do recorte. ``raios`` e ``relevo``: a força dos efeitos que a escada de proteção tira."""
        self._corrente()
        h, px = receita, 1.0 if pixel else 0.0
        # o mesmo sinal do HUD de hoje: o céu anda para o lado de ``cam``; a frente, para o outro
        desl = (round(-cam[0] * CAM[0], 2), round(-cam[1] * CAM[1], 2))
        if pixel:
            desl = (round(desl[0] / 2) * 2.0, round(desl[1] / 2) * 2.0)
            t = round(t * 12) / 12  # a luz anda em 12 degraus por segundo
        self.vao.bind()
        self.gl.glDisable(0x0BE2)
        ceu = {
            k: h[k]
            for k in ("mistura", "topo", "horizonte", "predio", "disco", "janela", "raio_sol", "sol_k")
        }
        chave = (px, desl, self._versao, *ceu.values())
        if chave != self._cena:  # com a câmera parada e ela no mesmo quadro, a cena é a do quadro anterior
            self._cena = chave
            texs = {k: k for k in ("ceu", "amb", "prof", "atras", "ela")}
            vals = {"cam": desl, "foco": 3.0 if pixel else 2.4, "pixel": px, "sol": (786.0, 67.0), **ceu}
            self._passe("cena", "cena", texs, vals)
        vals = {
            "amb_cor": h["amb"],
            "amb_ela": h["ela"],
            "amb_piso": h["piso"],
            "sol_cor": h["sol"],
            "lamp_cor": h["lamp"],
            "nevoa_cor": h["ncor"],
            "base": self.base,
            "sol": h["sol_em"],
            "t": t,
            "pixel": px,
            "relevo": relevo,
            "tem_vivo": 1.0 if tem_vivo else 0.0,
        }
        vals |= {
            k: h[k]
            for k in (
                "molhado",
                "nuvens",
                "clarao",
                "teto",
                "nevoa",
                "deslav",
                "frestas",
                "contorno",
                "min_ela",
                "vidro",
                "ceu_k",
            )
        }
        for n, v in enumerate([*lanternas, fogo]):
            vals[f"lamp[{n}]"] = v
        nada = ((0.0,) * 4, (0.0,) * 4)
        for n in range(N_ATORES):
            vals[f"ator[{n}]"], vals[f"pes[{n}]"] = atores[n] if n < len(atores) else nada
        self._passe(
            "luz",
            "luz",
            {"cena": "cena", "ela": "ela", "pintada": "pintada", "prof": "prof", "vivo": "vivo"},
            vals,
        )
        self._n += 1
        if raios > 0 and (
            self._n % 2 or self._n == 1
        ):  # o brilho e os raios mudam devagar: quadro sim, quadro não
            self._passe(
                "brilho",
                "b1",
                {"cena": "luz"},
                {
                    "sol": h["sol_em"],
                    "raios": h["raios"],
                    "t": t,
                    "raio_cor": h["sol"],
                    "limiar": h["limiar"],
                },
            )
            for larg in (1.0, 2.0):
                self._passe("borra", "b2", {"src": "b1"}, {"dir": (larg * 4 / W, 0.0)})
                self._passe("borra", "b1", {"src": "b2"}, {"dir": (0.0, larg * 4 / H)})
        self._passe(
            "fim",
            "fim",
            {"cena": "luz", "brilho": "b1", "amb": "amb"},
            {
                "pixel": px,
                "forca": h["brilho"] * raios,
                "t": t,
                "tom": h["tom"],
                "chuva": h["chuva"],
                "poeira": h["poeira"] * raios,
                "cam": desl,
            },
        )

    # ------------------------------------------------------------------ ler de volta

    def ler(self, img: QImage) -> None:
        """O quadro que acabou de ser desenhado, esperando a placa (``img``: RGB32 de ``W``×``H``)."""
        self._corrente()
        self.fbo["fim"].bind()
        self.f["glReadPixels"](0, 0, W, H, BGRA, BYTES, _np(img).ctypes.data)
        self._conferir()

    def pedir(self) -> None:
        """Pede a leitura do quadro que acabou de ser desenhado, sem esperar."""
        self._corrente()
        self.descartar()
        f = self.f
        self.fbo["fim"].bind()
        f["glBindBuffer"](PBO, self._pbos[self._vez])
        f["glReadPixels"](0, 0, W, H, BGRA, BYTES, None)
        f["glBindBuffer"](PBO, 0)
        self._cerca = f["glFenceSync"](0x9117, 0)
        self.gl.glFlush()
        self._conferir()

    @property
    def pendente(self) -> bool:
        return self._cerca is not None

    def descartar(self) -> None:
        """Esquece a leitura pedida (a tela ficou fora da vista: a imagem é velha)."""
        if self._cerca is not None:
            self._corrente()
            self.f["glDeleteSync"](self._cerca)
            self._cerca = None

    def receber(self, img: QImage, espera_ms: float = 0.0) -> bool:
        """Copia a leitura pedida para ``img``; ``False`` se a placa ainda não acabou (continua pedida)."""
        if self._cerca is None:
            return False
        self._corrente()
        f = self.f
        r = f["glClientWaitSync"](self._cerca, 1, int(espera_ms * 1e6))
        if r == 0x911B:  # TIMEOUT_EXPIRED
            return False
        if r not in (0x911A, 0x911C):
            raise Falhou("a espera pela placa falhou")
        self.descartar()
        f["glBindBuffer"](PBO, self._pbos[self._vez])
        fim = f["glMapBufferRange"](PBO, 0, W * H * 4, 1)
        if not fim:
            f["glBindBuffer"](PBO, 0)
            raise Falhou("não consegui ler o quadro de volta")
        ctypes.memmove(_np(img).ctypes.data, fim, W * H * 4)
        inteiro = f["glUnmapBuffer"](PBO)
        f["glBindBuffer"](PBO, 0)
        self._vez ^= 1
        self._conferir()
        return bool(inteiro)

    def soltar(self) -> None:
        """No fim de cada quadro: o contexto não fica ligado na thread da interface (o retrato tem o dele)."""
        if self.ctx is not None:
            self.ctx.doneCurrent()
