import pytest


@pytest.fixture(autouse=True)
def _pastas_isoladas(tmp_path_factory, monkeypatch):
    """Cada teste usa APPDATA/LOCALAPPDATA próprios (não mexe no computador de quem testa)."""
    base = tmp_path_factory.mktemp("usuario")
    monkeypatch.setenv("COMISSIONAMENTO_CONFIG_DIR", str(base / "appdata"))
    monkeypatch.setenv("COMISSIONAMENTO_LOCAL_DIR", str(base / "localappdata"))
