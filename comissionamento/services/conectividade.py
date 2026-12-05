"""Verificação de conexão com a internet e de acesso à pasta compartilhada do OneDrive.

Tudo aqui é Python puro (sem Qt) para poder rodar em thread de fundo e ser testado.
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path

URL_TESTE = "http://www.msftconnecttest.com/connecttest.txt"   # o mesmo teste usado pelo Windows
TEXTO_TESTE = b"Microsoft Connect Test"
HOSTS_TCP = [("1.1.1.1", 443), ("8.8.8.8", 53), ("208.67.222.222", 443)]


def modo_teste() -> bool:
    """Somente para desenvolvimento/testes automatizados (nunca usar em produção)."""
    return os.environ.get("COMISSIONAMENTO_MODO_TESTE") == "1"


@dataclass
class ResultadoConexao:
    ok: bool
    internet: bool
    pasta: bool
    motivo: str = ""          # texto pronto para mostrar ao usuário
    latencia_ms: float | None = None   # tempo de conexão TCP (qualidade do sinal)

    @property
    def barras(self) -> int:
        return barras_sinal(self.internet, self.latencia_ms)

    @property
    def titulo(self) -> str:
        if self.ok:
            return "Conectado"
        return "Sem conexão com a internet" if not self.internet else "Pasta compartilhada indisponível"


def internet_disponivel(timeout: float = 4.0) -> bool:
    """1º tenta o teste HTTP do Windows (detecta portal cativo); depois TCP direto."""
    try:
        with urllib.request.urlopen(URL_TESTE, timeout=timeout) as r:
            if TEXTO_TESTE in r.read(200):
                return True
    except Exception:
        pass
    for host, porta in HOSTS_TCP:
        try:
            with socket.create_connection((host, porta), timeout=timeout):
                return True
        except OSError:
            continue
    return False


def medir_latencia(timeout: float = 3.0, tentativas: int = 2) -> float | None:
    """Menor tempo (ms) para abrir uma conexão TCP com um servidor público; None se falhar."""
    import time
    melhor = None
    for host, porta in HOSTS_TCP[:2]:
        for _ in range(tentativas):
            ini = time.perf_counter()
            try:
                with socket.create_connection((host, porta), timeout=timeout):
                    ms = (time.perf_counter() - ini) * 1000
                    melhor = ms if melhor is None else min(melhor, ms)
            except OSError:
                break
        if melhor is not None:
            break
    return melhor


def barras_sinal(internet: bool, latencia_ms: float | None) -> int:
    """0 a 4 barras, como no celular."""
    if not internet:
        return 0
    if latencia_ms is None:
        return 2
    for limite, n in ((80, 4), (200, 3), (500, 2)):
        if latencia_ms < limite:
            return n
    return 1


# --------------------------------------------------------------------------- OneDrive
def pastas_onedrive() -> list[Path]:
    """Pastas sincronizadas pelo OneDrive nesta máquina (pessoal, corporativo e bibliotecas
    do SharePoint/Teams sincronizadas)."""
    pastas: list[Path] = []
    for var in ("OneDrive", "OneDriveCommercial", "OneDriveConsumer"):
        v = os.environ.get(var)
        if v:
            pastas.append(Path(v))
    if sys.platform == "win32":
        try:
            import winreg
            base = r"Software\Microsoft\OneDrive\Accounts"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, base) as contas:
                i = 0
                while True:
                    try:
                        nome = winreg.EnumKey(contas, i)
                    except OSError:
                        break
                    i += 1
                    try:
                        with winreg.OpenKey(contas, nome) as conta:
                            try:
                                pastas.append(Path(winreg.QueryValueEx(conta, "UserFolder")[0]))
                            except OSError:
                                pass
                        with winreg.OpenKey(contas, nome + r"\ScopeIdToMountPointPathCache") as m:
                            j = 0
                            while True:
                                try:
                                    _, valor, _ = winreg.EnumValue(m, j)
                                except OSError:
                                    break
                                j += 1
                                if isinstance(valor, str) and valor:
                                    pastas.append(Path(valor))
                    except OSError:
                        continue
        except OSError:
            pass
    unicas, vistas = [], set()
    for p in pastas:
        k = str(p).lower().rstrip("\\/")
        if k not in vistas:
            vistas.add(k)
            unicas.append(p)
    return unicas


def esta_no_onedrive(pasta: str | Path) -> bool:
    alvo = str(Path(pasta).resolve()).lower()
    for raiz in pastas_onedrive():
        r = str(raiz.resolve()).lower().rstrip("\\/")
        if alvo == r or alvo.startswith(r + os.sep.lower()) or alvo.startswith(r + "/"):
            return True
    return False


def onedrive_em_execucao() -> bool | None:
    """True/False no Windows; None quando não é possível verificar."""
    if sys.platform != "win32":
        return None
    try:
        saida = subprocess.run(["tasklist", "/FI", "IMAGENAME eq OneDrive.exe", "/NH"],
                               capture_output=True, text=True, timeout=8,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        return "onedrive.exe" in saida.lower()
    except Exception:
        return None


def pasta_acessivel(pasta: str | Path) -> tuple[bool, str]:
    """Confere se a pasta existe e se é possível gravar, ler e apagar um arquivo nela."""
    p = Path(pasta)
    if not p.is_dir():
        return False, f"A pasta compartilhada não foi encontrada:\n{p}"
    teste = p / ".sessao" / f".teste_{uuid.uuid4().hex}.tmp"
    try:
        teste.parent.mkdir(parents=True, exist_ok=True)
        teste.write_text("ok", encoding="utf-8")
        ok = teste.read_text(encoding="utf-8") == "ok"
        teste.unlink()
        return (ok, "" if ok else "Falha ao ler o arquivo de teste na pasta compartilhada.")
    except OSError as e:
        try:
            teste.unlink(missing_ok=True)
        except OSError:
            pass
        return False, f"Sem permissão de gravação na pasta compartilhada:\n{p}\n\n{e}"


def verificar(pasta: str | Path, exigir_onedrive: bool = True,
              checar_internet=internet_disponivel) -> ResultadoConexao:
    if modo_teste():
        ok, motivo = pasta_acessivel(pasta)
        return ResultadoConexao(ok, True, ok, motivo)
    if not checar_internet():
        return ResultadoConexao(False, False, False,
                                "Não foi detectada conexão com a internet.\n\nO programa precisa "
                                "de internet para sincronizar os dados com a pasta compartilhada "
                                "do OneDrive e evitar conflitos entre usuários.")
    lat = medir_latencia() if checar_internet is internet_disponivel else None
    ok, motivo = pasta_acessivel(pasta)
    if not ok:
        return ResultadoConexao(False, True, False, motivo, lat)
    if exigir_onedrive:
        if not esta_no_onedrive(pasta):
            return ResultadoConexao(False, True, False,
                                    f"A pasta de dados não está dentro de uma pasta sincronizada "
                                    f"pelo OneDrive:\n{pasta}\n\nEscolha a pasta compartilhada do "
                                    "OneDrive (ou uma biblioteca do SharePoint/Teams sincronizada).")
        if onedrive_em_execucao() is False:
            return ResultadoConexao(False, True, False,
                                    "O aplicativo OneDrive não está em execução neste computador, "
                                    "então os dados não seriam sincronizados.\n\nAbra o OneDrive "
                                    "(menu Iniciar → OneDrive), aguarde a sincronização e tente "
                                    "novamente.")
    return ResultadoConexao(True, True, True, "", lat)
