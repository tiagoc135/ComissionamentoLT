"""Configuração LOCAL da máquina/usuário (%APPDATA%), fora da pasta compartilhada.

Guarda: nome de usuário, pasta de dados, preferências de notificação e e-mail (cada usuário
escolhe as suas) e a senha SMTP protegida pelo Windows (DPAPI).
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

from comissionamento import APP_ID


def config_dir() -> Path:
    override = os.environ.get("COMISSIONAMENTO_CONFIG_DIR")
    if override:
        return Path(override)
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / APP_ID


def local_dir() -> Path:
    """Pasta local NÃO sincronizada (%LOCALAPPDATA%): cópias de trabalho do banco e cache."""
    override = os.environ.get("COMISSIONAMENTO_LOCAL_DIR")
    if override:
        return Path(override)
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return base / APP_ID


def local_dir_para(data_dir: str | Path) -> Path:
    chave = hashlib.sha1(str(Path(data_dir).resolve()).lower().encode()).hexdigest()[:12]
    return local_dir() / "dados" / chave


def _padroes(chave: str) -> dict:
    from comissionamento.data.defaults import CONFIG_PADRAO
    return copy.deepcopy(CONFIG_PADRAO[chave])


@dataclass
class AppConfig:
    data_dir: str | None = None
    recentes: list[str] = field(default_factory=list)
    nome_usuario: str = ""
    smtp_senha: str = ""                    # protegida com DPAPI
    notificacoes_cfg: dict | None = None    # None = ainda não configurado neste PC
    email_cfg: dict | None = None
    exigir_onedrive: bool = True
    interface: dict = field(default_factory=dict)   # acessibilidade, agrupamento, dashboard…
    modos: dict = field(default_factory=dict)       # pasta -> "EQUIPE" | "INDIVIDUAL"

    @property
    def arquivo(self) -> Path:
        return config_dir() / "app_config.json"

    @classmethod
    def carregar(cls) -> "AppConfig":
        arq = config_dir() / "app_config.json"
        if arq.exists():
            try:
                d = json.loads(arq.read_text(encoding="utf-8"))
                return cls(data_dir=d.get("data_dir"), recentes=d.get("recentes", []),
                           nome_usuario=d.get("nome_usuario", ""),
                           smtp_senha=d.get("smtp_senha", ""),
                           notificacoes_cfg=d.get("notificacoes_cfg"),
                           email_cfg=d.get("email_cfg"),
                           exigir_onedrive=d.get("exigir_onedrive", True),
                           interface=d.get("interface") or {},
                           modos=d.get("modos") or {})
            except (json.JSONDecodeError, OSError):
                pass
        return cls()

    def salvar(self) -> None:
        self.arquivo.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.arquivo.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.arquivo)

    @staticmethod
    def _chave(caminho: str) -> str:
        return os.path.normcase(str(Path(caminho).resolve()))

    def modo(self, caminho: str | None) -> str:
        """Modo de uso da pasta. Pastas antigas (sem registro) eram sempre de equipe."""
        if not caminho:
            return "INDIVIDUAL"
        return self.modos.get(self._chave(caminho), "EQUIPE")

    def definir_modo(self, caminho: str, modo: str) -> None:
        self.modos[self._chave(caminho)] = modo

    def definir_data_dir(self, caminho: str) -> None:
        caminho = str(Path(caminho))
        self.data_dir = caminho
        self.recentes = [caminho] + [r for r in self.recentes if r != caminho]
        self.recentes = self.recentes[:8]
        self.salvar()

    # ---------------------------------------------------------------- preferências
    @property
    def notificacoes(self) -> dict:
        base = _padroes("notificacoes")
        base.update(self.notificacoes_cfg or {})
        return base

    @property
    def email(self) -> dict:
        base = _padroes("email")
        base.update(self.email_cfg or {})
        return base


class Preferencias:
    """Acesso às preferências locais, sempre relendo o arquivo (o agente e o programa
    rodam em processos diferentes)."""

    def notificacoes(self) -> dict:
        return AppConfig.carregar().notificacoes

    def email(self) -> dict:
        return AppConfig.carregar().email

    def senha_protegida(self) -> str:
        return AppConfig.carregar().smtp_senha

    def interface(self) -> dict:
        return dict(AppConfig.carregar().interface)

    def definir_interface(self, **valores) -> None:
        cfg = AppConfig.carregar()
        cfg.interface.update(valores)
        cfg.salvar()

    def salvar(self, notificacoes: dict | None = None, email: dict | None = None,
               senha_protegida: str | None = None) -> None:
        cfg = AppConfig.carregar()
        if notificacoes is not None:
            cfg.notificacoes_cfg = notificacoes
        if email is not None:
            cfg.email_cfg = email
        if senha_protegida is not None:
            cfg.smtp_senha = senha_protegida
        cfg.salvar()


class PreferenciasMemoria(Preferencias):
    """Usada nos testes."""

    def __init__(self):
        self._n, self._e, self._s = _padroes("notificacoes"), _padroes("email"), ""
        self._i = {}

    def interface(self):
        return dict(self._i)

    def definir_interface(self, **valores):
        self._i.update(valores)

    def notificacoes(self):
        return copy.deepcopy(self._n)

    def email(self):
        return copy.deepcopy(self._e)

    def senha_protegida(self):
        return self._s

    def salvar(self, notificacoes=None, email=None, senha_protegida=None):
        if notificacoes is not None:
            self._n = copy.deepcopy(notificacoes)
        if email is not None:
            self._e = copy.deepcopy(email)
        if senha_protegida is not None:
            self._s = senha_protegida
