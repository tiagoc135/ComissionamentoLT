"""Proteção de senhas no Windows via DPAPI (só o mesmo usuário do Windows consegue ler)."""
from __future__ import annotations

import base64
import sys


def proteger(texto: str) -> str:
    if not texto:
        return ""
    dados = texto.encode("utf-8")
    if sys.platform == "win32":
        return "dpapi:" + base64.b64encode(_dpapi(dados, proteger=True)).decode()
    return "b64:" + base64.b64encode(dados).decode()   # fora do Windows (desenvolvimento)


def revelar(valor: str) -> str:
    if not valor:
        return ""
    try:
        tipo, conteudo = valor.split(":", 1)
        bruto = base64.b64decode(conteudo)
        if tipo == "dpapi":
            return _dpapi(bruto, proteger=False).decode("utf-8")
        return bruto.decode("utf-8")
    except Exception:
        return ""


def _dpapi(dados: bytes, proteger: bool) -> bytes:
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    buf = ctypes.create_string_buffer(dados, len(dados))
    entrada = BLOB(len(dados), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    saida = BLOB()
    fn = crypt32.CryptProtectData if proteger else crypt32.CryptUnprotectData
    ok = fn(ctypes.byref(entrada), None, None, None, None, 0x01, ctypes.byref(saida))
    if not ok:
        raise OSError("Falha ao proteger/revelar a senha (DPAPI).")
    try:
        return ctypes.string_at(saida.pbData, saida.cbData)
    finally:
        kernel32.LocalFree(saida.pbData)
