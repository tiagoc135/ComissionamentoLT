"""Inicialização automática do agente de notificações junto com o Windows (HKCU\\...\\Run)."""
from __future__ import annotations

import sys
from pathlib import Path

CHAVE = r"Software\Microsoft\Windows\CurrentVersion\Run"
NOME = "ComissionamentoLT_Notificacoes"


def comando_agente() -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, "--agente"]
    main = Path(__file__).resolve().parents[2] / "main.py"
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    return [str(pythonw if pythonw.exists() else exe), str(main), "--agente"]


def suportado() -> bool:
    return sys.platform == "win32"


def esta_ativo() -> bool:
    if not suportado():
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE) as k:
            winreg.QueryValueEx(k, NOME)
            return True
    except OSError:
        return False


def definir(ativo: bool) -> None:
    if not suportado():
        return
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE, 0, winreg.KEY_SET_VALUE) as k:
        if ativo:
            cmd = " ".join(f'"{p}"' if " " in p or p.endswith(".exe") else p
                           for p in comando_agente())
            winreg.SetValueEx(k, NOME, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(k, NOME)
            except OSError:
                pass
