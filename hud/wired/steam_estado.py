"""O estado da Steam para o painel NETWORK: ``online``, ``offline`` (aberta, sem conexão), ``fechada`` ou
``aberta`` (aberta, sem saber da conexão). Só leitura de arquivo: sem rede e sem subprocesso.

- **Aberta**: o pid do ``~/.steam/steam.pid`` é de um processo chamado ``steam``. No Flatpak aquele pid é de
  dentro da caixa, então vale o registro dele em ``$XDG_RUNTIME_DIR/.flatpak``.
- **Conectada**: a última linha com estado do ``connection_log.txt``. Ao abrir, anda para trás até achá-la;
  depois lê só o que o arquivo cresceu. O log tem dados de sessão: daqui só sai a palavra do estado.
"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path

INTERVALO_S = 5.0
BLOCO = 16 * 1024  # passo da busca para trás
LIMITE = 2 * 1024 * 1024  # o máximo que ela anda
FLATPAK = "com.valvesoftware.Steam"
_LINHA = re.compile(rb"^\[[^\]\n]*\] \[(Logged On|Logged Off|Logging On|Logging Off|Connected|Connecting),",
                    re.M)


def _ultima(dados: bytes) -> str | None:
    """``online``/``offline`` da última linha com estado, ou None."""
    achou = None
    for achou in _LINHA.finditer(dados):  # noqa: B007 - interessa o último
        pass
    return None if achou is None else "online" if achou.group(1) == b"Logged On" else "offline"


class SteamEstado:
    def __init__(self, home: Path | None = None, proc: Path = Path("/proc"), run: Path | None = None):
        home = Path.home() if home is None else home
        self.proc = proc
        rt = os.environ.get("XDG_RUNTIME_DIR")
        self.run = run if run is not None else Path(rt) if rt else None
        self._pidfile = home / ".steam/steam.pid"
        self._nativos = tuple(home / d / "logs/connection_log.txt"
                              for d in (".local/share/Steam", ".steam/steam"))
        self._flatpak = home / ".var/app" / FLATPAK
        self._caixas = tuple(self._flatpak / d / "logs/connection_log.txt"
                             for d in (".local/share/Steam", "data/Steam", ".steam/steam"))
        self.estado: str | None = None
        self._prox = float("-inf")
        self._pid: int | None = None
        self._lido: tuple[Path, int, int] | None = None  # (log, inode, até onde foi lido)
        self._conexao: str | None = None

    def poll(self, mono: float | None = None) -> str | None:
        """O estado; lê no máximo a cada ``INTERVALO_S``."""
        mono = time.monotonic() if mono is None else mono
        if mono < self._prox:
            return self.estado
        self._prox = mono + INTERVALO_S
        pid, logs = self._processo()
        if pid is None:
            if self._pid is not None or self.estado is None:  # fechou: o log é da sessão que acabou
                self._marcar_fim(self._lido[0] if self._lido else None)
            self._pid, self._conexao, self.estado = None, None, "fechada"
            return self.estado
        if pid != self._pid:
            self._pid, self._conexao = pid, None
        self._ler(logs)
        self.estado = self._conexao or "aberta"
        return self.estado

    # ---------------------------------------------------------------- o processo

    def _processo(self) -> tuple[int | None, tuple[Path, ...]]:
        try:
            pid = int(self._pidfile.read_text())
            if (self.proc / str(pid) / "comm").read_text().strip() == "steam":
                return pid, self._nativos
        except (OSError, ValueError):
            pass
        if self.run is not None and self._flatpak.is_dir():
            for info in self.run.glob(".flatpak/*/info"):
                try:
                    if f"name={FLATPAK}" not in info.read_text(errors="replace").splitlines():
                        continue
                    pid = int(info.with_name("pid").read_text())
                except (OSError, ValueError):
                    continue
                if (self.proc / str(pid)).is_dir():
                    return pid, self._caixas
        return None, ()

    def _comeco(self) -> float:
        """A hora (epoch) em que o processo abriu."""
        stat = (self.proc / str(self._pid) / "stat").read_text()
        tiques = int(stat.rpartition(")")[2].split()[19])
        ligado = float((self.proc / "uptime").read_text().split()[0])
        return time.time() - ligado + tiques / os.sysconf("SC_CLK_TCK")

    # ---------------------------------------------------------------- o log

    def _marcar_fim(self, log: Path | None) -> None:
        for arq in (log,) if log is not None else (*self._nativos, *self._caixas):
            try:
                st = arq.stat()
            except OSError:
                continue
            self._lido = (arq, st.st_ino, st.st_size)
            return

    def _ler(self, logs: tuple[Path, ...]) -> None:
        log = next((x for x in logs if x.is_file()), None)
        if log is None:
            self._lido, self._conexao = None, None
            return
        try:
            with open(log, "rb") as f:
                st = os.fstat(f.fileno())
                antes = self._lido
                if antes is None or antes[0] != log:  # a primeira leitura
                    inicio = 0
                    if st.st_mtime < self._comeco() - 1:  # nada escrito desde que a Steam abriu
                        self._lido = (log, st.st_ino, st.st_size)
                        return
                elif antes[1] != st.st_ino or st.st_size < antes[2]:
                    inicio = 0  # girou ou encolheu: recomeça; sem linha de estado, fica o que se sabia
                else:
                    inicio = antes[2]
                if st.st_size == inicio:
                    return
                achou, fim = self._para_tras(f, inicio, st.st_size)
        except (OSError, ValueError, IndexError):
            return
        self._lido = (log, st.st_ino, fim)
        self._conexao = achou or self._conexao

    @staticmethod
    def _para_tras(f, inicio: int, fim: int) -> tuple[str | None, int]:
        """(a última linha com estado entre ``inicio`` e ``fim``, até onde as linhas estão completas)."""
        chao, resto, completo, topo = max(inicio, fim - LIMITE), b"", None, fim
        while topo > chao:
            base = max(chao, topo - BLOCO)
            f.seek(base)
            dados = f.read(topo - base)
            if completo is None:  # a última linha pode estar pela metade: fica para a próxima
                i = dados.rfind(b"\n") + 1
                if not i and base > chao:
                    topo = base
                    continue
                completo, dados = base + i, dados[:i]
            dados += resto
            corte = 0 if base == chao else dados.find(b"\n") + 1
            if base == chao or corte:
                achou = _ultima(dados[corte:])
                if achou:
                    return achou, completo
            resto = dados[:corte] if corte else dados
            topo = base
        return None, inicio if completo is None else completo
