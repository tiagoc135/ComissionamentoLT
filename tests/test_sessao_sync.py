"""Trava de edição, heartbeat, presença e publicação — simulando várias máquinas."""
import sqlite3
from pathlib import Path

import pytest

from comissionamento.services import conectividade, sessao as S, sincronizacao as sync
from comissionamento.services.sessao import GerenciadorSessao


class Relogio:
    """Relógio de parede e monotônico controlados pelo teste."""

    def __init__(self, t=1_800_000_000.0):
        self.t, self.m = t, 1000.0

    def agora(self):
        return self.t

    def mono(self):
        return self.m

    def avancar(self, s):
        self.t += s
        self.m += s


def ger(pasta, usuario, rel, maquina=None, esperar=None):
    return GerenciadorSessao(pasta, usuario, relogio=rel.agora, monotonico=rel.mono,
                             esperar=esperar or rel.avancar, maquina=maquina or f"PC-{usuario}")


def test_um_edita_outro_le(tmp_path):
    rel = Relogio()
    ana, bia = ger(tmp_path, "Ana", rel), ger(tmp_path, "Bia", rel)
    assert ana.tentar_assumir().ok and ana.editando
    r = bia.tentar_assumir()
    assert not r.ok and r.dono.usuario == "Ana" and r.dono.maquina == "PC-Ana"
    ana.liberar()
    assert not (tmp_path / ".sessao" / "edicao.json").exists()
    assert bia.tentar_assumir().ok


def test_heartbeat_mantem_e_expira_em_2_min(tmp_path):
    rel = Relogio()
    ana, bia = ger(tmp_path, "Ana", rel), ger(tmp_path, "Bia", rel)
    ana.tentar_assumir()
    for _ in range(20):                        # 5 minutos com heartbeat a cada 15 s
        rel.avancar(15)
        assert ana.heartbeat().ok
        assert bia.dono_atual().usuario == "Ana"
    rel.avancar(100)                           # Ana trava (sem heartbeat) por 100 s
    assert bia.dono_atual() is not None        # ainda não expirou
    rel.avancar(40)                            # 140 s sem heartbeat → expirada
    assert bia.dono_atual() is None
    assert bia.tentar_assumir().ok
    r = ana.heartbeat()                        # Ana volta e descobre que perdeu a trava
    assert not r.ok and r.dono.usuario == "Bia" and not ana.editando


def test_trava_antiga_ao_abrir_e_expirada(tmp_path):
    rel = Relogio()
    ana = ger(tmp_path, "Ana", rel)
    ana.tentar_assumir()
    rel.avancar(600)                            # queda de energia: arquivo ficou para trás
    bia = ger(tmp_path, "Bia", rel)
    assert bia.dono_atual() is None and bia.tentar_assumir().ok


def test_relogio_desacertado_nao_rouba_trava_ativa(tmp_path):
    """PC da Bia com relógio 10 min adiantado: enquanto vê o heartbeat da Ana mudar, respeita."""
    rel_ana, rel_bia = Relogio(), Relogio(1_800_000_000.0 + 600)
    ana, bia = ger(tmp_path, "Ana", rel_ana), ger(tmp_path, "Bia", rel_bia)
    ana.tentar_assumir()
    bia.dono_atual()                            # 1ª observação (pelo relógio, parece expirada)
    rel_ana.avancar(15); rel_bia.avancar(15)
    ana.heartbeat()
    assert bia.dono_atual().usuario == "Ana"    # viu mudar → viva, apesar do relógio


def test_corrida_simultanea_revalidacao_3s(tmp_path):
    """Os dois gravam quase juntos; na releitura após 3 s só um continua com a trava."""
    rel = Relogio()
    bia = ger(tmp_path, "Bia", rel)

    def esperar_e_bia_grava(s):                 # durante a espera da Ana, a Bia grava por cima
        rel.avancar(0.5)
        S.escrever_json_atomico(bia.arq_trava, bia._minha_info(True))
        rel.avancar(s - 0.5)

    ana = ger(tmp_path, "Ana", rel, esperar=esperar_e_bia_grava)
    r = ana.tentar_assumir()
    assert not r.ok and not ana.editando and r.dono.usuario == "Bia"


def test_conflito_do_onedrive_criterio_deterministico(tmp_path):
    """OneDrive criou edicao-PC.json: vence quem começou primeiro, em todas as máquinas."""
    rel = Relogio()
    ana = ger(tmp_path, "Ana", rel)
    ana.tentar_assumir()
    rel.avancar(5)
    bia = ger(tmp_path, "Bia", rel)
    dados = bia._minha_info(True)
    dados["inicio"] = S._agora_iso(rel.agora())
    S.escrever_json_atomico(tmp_path / ".sessao" / "edicao-PC-Bia.json", dados)
    caio = ger(tmp_path, "Caio", rel)
    assert caio.dono_atual().usuario == "Ana"
    assert ana.heartbeat().ok
    bia.editando = True
    assert not bia.heartbeat().ok


def test_arquivo_de_trava_ilegivel_conta_como_travado(tmp_path):
    rel = Relogio()
    (tmp_path / ".sessao").mkdir()
    (tmp_path / ".sessao" / "edicao.json").write_text("{corrompid")
    import os
    os.utime(tmp_path / ".sessao" / "edicao.json", (rel.agora(), rel.agora()))
    bia = ger(tmp_path, "Bia", rel)
    assert not bia.tentar_assumir().ok


def test_presenca_online(tmp_path):
    rel = Relogio()
    ana, bia, caio = ger(tmp_path, "Ana", rel), ger(tmp_path, "Bia", rel), ger(tmp_path, "Caio", rel)
    ana.tentar_assumir()
    for g in (ana, bia, caio):
        g.atualizar_presenca()
    nomes = [(i.usuario, i.editando) for i in bia.online()]
    assert nomes[0] == ("Ana", True) and len(nomes) == 3
    caio.remover_presenca()
    rel.avancar(15); ana.atualizar_presenca(); bia.atualizar_presenca()
    assert {i.usuario for i in bia.online()} == {"Ana", "Bia"}
    rel.avancar(200)                            # Bia sumiu (sem heartbeat)
    ana.atualizar_presenca()
    assert {i.usuario for i in ana.online()} == {"Ana"}


def test_publicar_e_copiar_banco(tmp_path):
    local = tmp_path / "local.db"
    con = sqlite3.connect(local)
    con.execute("CREATE TABLE t (x)")
    con.execute("INSERT INTO t VALUES (42)")
    con.commit()
    compartilhado = tmp_path / "onedrive" / "comissionamento.db"
    compartilhado.parent.mkdir()
    sync.publicar(con, compartilhado)
    assert not list(compartilhado.parent.glob("*.tmp"))
    copia = tmp_path / "leitor" / "snapshot.db"
    assert sync.copiar_banco(compartilhado, copia)
    assert sqlite3.connect(copia).execute("SELECT x FROM t").fetchone()[0] == 42
    assert sync.copiar_banco(tmp_path / "nao_existe.db", copia) is False
    (compartilhado.parent / "comissionamento-NOTEBOOK.db").write_bytes(b"x")
    assert [p.name for p in sync.copias_de_conflito(compartilhado.parent)] == [
        "comissionamento-NOTEBOOK.db"]


def test_conectividade(tmp_path, monkeypatch):
    monkeypatch.delenv("COMISSIONAMENTO_MODO_TESTE", raising=False)
    r = conectividade.verificar(tmp_path, exigir_onedrive=False, checar_internet=lambda: False)
    assert not r.ok and not r.internet and "internet" in r.motivo
    r = conectividade.verificar(tmp_path / "x", exigir_onedrive=False, checar_internet=lambda: True)
    assert not r.ok and r.internet and not r.pasta
    assert conectividade.verificar(tmp_path, False, lambda: True).ok
    monkeypatch.setenv("OneDrive", str(tmp_path / "OneDrive"))
    (tmp_path / "OneDrive" / "Equipe").mkdir(parents=True)
    assert conectividade.esta_no_onedrive(tmp_path / "OneDrive" / "Equipe")
    assert not conectividade.esta_no_onedrive(tmp_path)
    r = conectividade.verificar(tmp_path, True, lambda: True)
    assert not r.ok and "OneDrive" in r.motivo


def test_pasta_sumiu_nao_e_perda_de_trava(tmp_path):
    rel = Relogio()
    pasta = tmp_path / "OneDrive"
    pasta.mkdir()
    ana = ger(pasta, "Ana", rel)
    ana.tentar_assumir()
    pasta.rename(tmp_path / "off")
    with pytest.raises(OSError):
        ana.heartbeat()
    assert ana.editando                       # continua dona; o controlador trata como queda
    (tmp_path / "off").rename(pasta)
    rel.avancar(30)
    assert ana.heartbeat().ok


def test_expira_mesmo_lendo_trava_e_presenca_alternadamente(tmp_path):
    """Regressão: trava e presença têm sequências próprias; ler as duas não pode “reviver”
    uma sessão morta (bug encontrado no teste com 2 instâncias reais)."""
    rel = Relogio()
    bruno, ana = ger(tmp_path, "Bruno", rel), ger(tmp_path, "Ana", rel)
    bruno.tentar_assumir()
    for _ in range(4):                         # uso normal: heartbeat + presença
        rel.avancar(15)
        bruno.heartbeat(); bruno.atualizar_presenca()
        ana.atualizar_presenca(); ana.online(); ana.dono_atual()
    # queda de energia no PC do Bruno
    for _ in range(9):                         # 135 s com a Ana lendo tudo a cada 15 s
        rel.avancar(15)
        ana.atualizar_presenca(); ana.online(); dono = ana.dono_atual()
    assert dono is None
    assert [i.usuario for i in ana.online()] == ["Ana"]
    assert ana.tentar_assumir().ok
