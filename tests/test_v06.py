"""Recursos da v0.6: tipos de pendência, sigla, hora na programação, importação de planilha,
auditoria, Diário/Semanário/Mês, pedido de edição com passagem segura e migração 4."""
import sqlite3
from datetime import date, timedelta

import pytest
from openpyxl import load_workbook

from comissionamento.core import tipos_pendencia as tp
from comissionamento.data.repositories.pendencias import Pendencia
from comissionamento.services import resumo_periodico as rp
from comissionamento.services import sincronizacao as sync
from comissionamento.services.auditoria_service import AuditoriaService
from comissionamento.services.contexto import Contexto
from comissionamento.services.erros import ErroValidacao
from comissionamento.services.importacao_torres import ImportadorTorres
from comissionamento.services.programacao_service import MANTER, Programacao, normalizar_hora
from comissionamento.services.relatorio_pdf import RelatorioResumoPeriodo
from comissionamento.services.sessao import GerenciadorSessao

from test_sessao_sync import Relogio, ger

HOJE = date.today()


def d(n):
    return (HOJE + timedelta(days=n)).isoformat()


@pytest.fixture
def ctx(tmp_path):
    c = Contexto(str(tmp_path / "dados"))
    c.torres.criar_em_lote("T-", 1, 5, 3)
    yield c
    c.fechar()
    tp.definir(tp.PADRAO)


def _tid(ctx, ident):
    return ctx.torres.repo.id_por_identificacao(ident)


# ------------------------------------------------------------------ 1. tipos de pendência
def test_tipos_de_pendencia(ctx):
    seg = ctx.tipos_pendencia.adicionar("Segurança", "IMPEDITIVA", "#6A1B9A", "losango")
    doc = ctx.tipos_pendencia.adicionar("Documentação", "NAO_IMPEDITIVA", "#1565C0", "quadrado")
    ids = tp.ids()
    # impeditivos antes dos não impeditivos
    assert ids.index(seg.id) < ids.index("NAO_IMPEDITIVA") < ids.index(doc.id)
    assert ctx.config.obter("sinalizacao")[seg.id] == {"cor": "#6A1B9A", "icone": "losango"}
    t1 = _tid(ctx, "T-001")
    ctx.pendencias.salvar(Pendencia(None, t1, "Doc pendente", doc.id, data_identificacao=d(0), identificado_por="Insp"))
    r = next(t for t in ctx.torres.listar_resumo() if t.id == t1)
    assert ctx.torres.status(r) == doc.id and r.nao_impeditivas_abertas == 1
    assert ctx.torres.status(r).label == "Pendência documentação"
    ctx.pendencias.salvar(Pendencia(None, t1, "Sem EPC", seg.id, data_identificacao=d(0), identificado_por="Insp"))
    r = next(t for t in ctx.torres.listar_resumo() if t.id == t1)
    assert ctx.torres.status(r) == seg.id and r.impeditivas_abertas == 1
    # prioridade configurável
    ctx.tipos_pendencia.mover(doc.id, -10)
    r = next(t for t in ctx.torres.listar_resumo() if t.id == t1)
    assert ctx.torres.status(r) == doc.id
    # excluir: fixos não; com uso exige destino
    with pytest.raises(ErroValidacao):
        ctx.tipos_pendencia.excluir("IMPEDITIVA")
    with pytest.raises(ErroValidacao):
        ctx.tipos_pendencia.excluir(seg.id)
    ctx.tipos_pendencia.excluir(seg.id, "IMPEDITIVA")
    assert seg.id not in tp.ids() and seg.id not in ctx.config.obter("sinalizacao")
    assert {p.classificacao for p in ctx.pendencias.listar_por_torre(t1)} == {"IMPEDITIVA", doc.id}
    with pytest.raises(ErroValidacao):
        ctx.pendencias.salvar(Pendencia(None, t1, "x", "TIPO_INEXISTENTE", data_identificacao=d(0), identificado_por="Insp"))
    from comissionamento.services.dashboard_service import DashboardService
    ind = DashboardService(ctx).calcular()
    assert ind.torres_impeditivas == 1 and dict((k, n) for k, _, n in ind.por_tipo_pendencia)[doc.id] == 1


# ------------------------------------------------------------------ 5/6. sigla e tipos de torre
def test_sigla_e_tipos_padrao(ctx):
    t = ctx.torres.obter(_tid(ctx, "T-002"))
    t.sigla = "  EM-1 "
    ctx.torres.atualizar(t)
    assert ctx.torres.obter(t.id).sigla == "EM-1"
    assert next(r for r in ctx.torres.listar_resumo() if r.id == t.id).sigla == "EM-1"
    nomes = ctx.tipos_torre.nomes()
    assert {"Autoportante", "Estaiada monomastro", "Estaiada dois mastros em V"} <= set(nomes)
    padrao = [x for x in ctx.tipos_torre.listar() if x.padrao]
    assert len(padrao) == 3
    with pytest.raises(ErroValidacao):
        ctx.tipos_torre.excluir(padrao[0].id)


# ------------------------------------------------------------------ 11. hora na programação
def test_hora_programacao(ctx):
    assert normalizar_hora("8") == "08:00" and normalizar_hora("0830") == "08:30"
    assert normalizar_hora("14h5") == "14:05" and normalizar_hora("") is None
    with pytest.raises(ErroValidacao):
        normalizar_hora("25:00")
    fase = ctx.fases.ids()[0]
    pid = ctx.programacao.salvar(Programacao(None, _tid(ctx, "T-001"), fase, d(1), hora="7:30"))
    assert ctx.programacao.obter(pid).hora == "07:30"
    ctx.programacao.programar_lote([_tid(ctx, "T-002"), _tid(ctx, "T-003")], fase, d(1), "Eq",
                                   hora="13:00")
    ctx.programacao.editar_lote([pid], hora=None)
    itens = ctx.programacao.no_periodo(d(1), d(1))
    assert [g.hora for g in itens] == ["13:00", "13:00", None]     # sem hora vai para o fim
    from comissionamento.services.exportacao_excel import ExportadorExcel
    from comissionamento.services.compartilhar import texto_programacao
    assert "13:00 T-002" in texto_programacao(ctx, d(1), d(1))
    arq = ExportadorExcel(ctx).exportar_programacao(d(1), d(1), None)
    ws = load_workbook(arq)["Programação"]
    assert ws.cell(1, 3).value == "Hora" and ws.cell(2, 3).value == "13:00"


# ------------------------------------------------------------------ 3. importação de planilha
def test_importar_planilha(ctx, tmp_path):
    imp = ImportadorTorres(ctx)
    m = imp.gerar_modelo(tmp_path / "modelo.xlsx")
    wb = load_workbook(m)
    ws = wb["Torres"]
    cab = [c.value for c in ws[1]]
    assert cab[:3] == ["Identificação *", "Sigla", "Ordem"] and "Fundação Pé A" in cab
    linha = {h: None for h in cab}
    linha.update({"Identificação *": "T-100", "Sigla": "AP", "Tipo de torre": "autoportante",
                  "Status de inspeção": "Inspecionada", "Data da inspeção": "10/11/2026",
                  "Fundação Pé A": "Tubulão"})
    ws.append([linha[h] for h in cab])
    ws.append(["T-001", "XX"])          # já existe
    ws.append([None, "sem id"])         # erro
    ws.append(["T-101", None, None, None, "Tipo Inventado"])
    wb.save(m)
    a = imp.analisar(m)
    assert len(a.novas) == 2 and len(a.existentes) == 1 and len(a.erros) == 1
    assert any("Tipo Inventado" in x for x in a.avisos)
    assert imp.importar(a) == (2, 0, 1)
    t = ctx.torres.obter(_tid(ctx, "T-100"))
    cid_tipo = next(c.id for c in ctx.campos.listar(False) if c.chave == "tipo_torre")
    assert t.sigla == "AP" and t.valores[cid_tipo] == "Autoportante"
    assert t.status_inspecao == "INSPECIONADA" and t.data_inspecao == "2026-11-10"
    assert t.componentes["PE:A"][0] == "Tubulão"
    assert imp.importar(imp.analisar(m), atualizar_existentes=True) == (0, 3, 0)
    assert ctx.torres.obter(_tid(ctx, "T-001")).sigla == "XX"
    # planilha própria, cabeçalho em outra linha e nomes livres
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.append(["Lista de torres da LT"])
    ws.append(["TORRE", "Trecho da torre", "Pé B", "Estai C", "Mastro central", "Coluna X"])
    ws.append(["T-200", "Trecho 9", "Grelha", "Bloco", "Sapata", "?"])
    wb.save(tmp_path / "propria.xlsx")
    a = imp.analisar(tmp_path / "propria.xlsx")
    assert a.ignoradas == ["Coluna X"] and len(a.novas) == 1
    imp.importar(a)
    c = ctx.torres.obter(_tid(ctx, "T-200")).componentes
    assert c["PE:B"][0] == "Grelha" and c["ESTAI:C"][0] == "Bloco" and c["MASTRO:1"][0] == "Sapata"


# ------------------------------------------------------------------ 9. auditoria
def test_auditoria(ctx):
    t1 = _tid(ctx, "T-001")
    p = Pendencia(None, t1, "Sem prazo e sem responsável", "IMPEDITIVA", data_identificacao=d(0), identificado_por="Insp")
    ctx.pendencias.salvar(p)
    ctx.db.execute("UPDATE pendencias SET data_prevista_resolucao=?, status='SANADA', "
                   "data_resolucao=? WHERE id=?", (d(-5), d(-3), p.id))
    t = ctx.torres.obter(_tid(ctx, "T-002"))
    t.status_inspecao, t.data_inspecao = "INSPECIONADA", d(3)
    ctx.torres.atualizar(t)
    regras = {(a.nivel, a.regra) for a in AuditoriaService(ctx).executar()}
    assert ("ERRO", "Prazo antes da identificação") in regras
    assert ("ERRO", "Resolução antes da identificação") in regras
    assert ("ERRO", "Sanada sem solução registrada") in regras
    assert ("ERRO", "Data de inspeção no futuro") in regras
    assert ("ALERTA", "Torre sem trecho") in regras
    assert ("ALERTA", "Pendências em torre não inspecionada") in regras
    achado = next(a for a in AuditoriaService(ctx).executar()
                  if a.regra == "Sanada sem solução registrada")
    assert achado.ref == ("PENDENCIA", t1, p.id) and achado.como_corrigir


# ------------------------------------------------------------------ 10. diário / semanário / mês
def test_resumo_periodico(ctx, tmp_path):
    assert rp.intervalo("SEMANA", date(2026, 12, 3)) == (date(2026, 11, 30), date(2026, 12, 6))
    assert rp.intervalo("MES", date(2026, 2, 10)) == (date(2026, 2, 1), date(2026, 2, 28))
    t1 = _tid(ctx, "T-001")
    ctx.pendencias.salvar(Pendencia(None, t1, "Vence hoje", "IMPEDITIVA", data_identificacao=d(-2), identificado_por="Insp",
                                    data_prevista_resolucao=d(0)))
    ctx.pendencias.salvar(Pendencia(None, t1, "Vencida", "NAO_IMPEDITIVA",
                                    data_identificacao=d(-20), data_prevista_resolucao=d(-3),
                                    identificado_por="Insp"))
    ctx.programacao.salvar(Programacao(None, t1, ctx.fases.ids()[0], d(0), hora="09:00"))
    r = rp.gerar(ctx, "DIA")
    assert [p.titulo for p in r.vencem] == ["Vence hoje"]
    assert [p.titulo for p in r.vencidas] == ["Vencida"]
    assert len(r.programacao) == 1 and r.abertas_total == 2
    assert "Vence hoje" in rp.html(ctx, r) and "09:00" in rp.texto_whatsapp(ctx, r)
    pdf = RelatorioResumoPeriodo(ctx).gerar_resumo(rp.gerar(ctx, "MES"), tmp_path / "mes.pdf")
    assert pdf.stat().st_size > 1500


# ------------------------------------------------------------------ 2. pedido de edição
def test_pedido_de_edicao_passagem_segura(tmp_path):
    rel = Relogio()
    pasta = tmp_path / "OneDrive"
    pasta.mkdir()
    a, b, c = ger(pasta, "Ana", rel), ger(pasta, "Beto", rel), ger(pasta, "Caio", rel)
    assert a.tentar_assumir().ok
    db = pasta / "comissionamento.db"
    db.write_bytes(b"versao-1")
    dono = b.dono_atual()
    pedido = b.enviar_pedido(dono)
    recebidos = a.pedidos_para_mim()
    assert [p.id for p in recebidos] == [pedido.id] and recebidos[0].de_usuario == "Beto"
    assert c.pedidos_para_mim() == []                       # não é para o Caio
    # recusa
    a.responder(recebidos[0], False, "sem resposta")
    assert b.ler_resposta(pedido.id)["aceito"] is False and a.pedidos_para_mim() == []
    # novo pedido, aceito: reserva + libera
    p2 = b.enviar_pedido(b.dono_atual())
    sha = sync.hash_arquivo(db)
    a.reservar_para(a.pedidos_para_mim()[0], sha)
    a.liberar()
    a.responder(p2, True, sha256=sha)
    assert b.ler_resposta(p2.id)["sha256"] == sha
    # enquanto vale a reserva, só o Beto pode assumir
    assert c.dono_atual().usuario == "Beto"
    assert not c.tentar_assumir().ok
    assert b.dono_atual() is None
    assert b.tentar_assumir().ok and b.reserva_valida() is None
    assert c.dono_atual().usuario == "Beto"
    # pedido velho (sincronização lenta) é ignorado
    p3 = a.enviar_pedido(b.dono_atual())
    rel.avancar(90)
    assert b.heartbeat().ok and b.pedidos_para_mim() == []
    # reserva expira se o solicitante não assumir
    b.liberar()
    b.reservar_para(p3, "x")
    rel.avancar(200)
    assert c.dono_atual() is None


def test_hash_confirma_sincronizacao(tmp_path):
    f = tmp_path / "x.db"
    assert sync.hash_arquivo(f) == ""
    f.write_bytes(b"a")
    h = sync.hash_arquivo(f)
    f.write_bytes(b"b")
    assert h and sync.hash_arquivo(f) != h


# ------------------------------------------------------------------ migração 4
def test_migracao_4_renomeia_tipos(tmp_path):
    c = Contexto(str(tmp_path / "d"))
    cid = next(x.id for x in c.campos.listar(False) if x.chave == "tipo_torre")
    c.torres.criar_em_lote("T-", 1, 1, 0)
    banco = c.paths.db
    c.fechar()
    con = sqlite3.connect(banco)
    con.execute("UPDATE tipos_torre SET nome='Estaiada – mastro central', padrao=0 "
                "WHERE nome='Estaiada monomastro'")
    con.execute("INSERT INTO torre_valores (torre_id, campo_id, valor) VALUES (1, ?, ?)",
                (cid, "Estaiada – mastro central"))
    con.execute("PRAGMA user_version = 3")
    con.commit()
    con.close()
    con = sqlite3.connect(banco)          # simula banco da v0.5 (sem colunas novas)
    con.executescript("""
        CREATE TABLE torres_old AS SELECT id, identificacao, ordem, status_inspecao, data_inspecao,
            inspecionado_por, observacoes, criado_em, atualizado_em FROM torres;""")
    con.close()
    from comissionamento.data.migrations import MIGRACOES
    sql4 = dict(MIGRACOES)[4]
    con = sqlite3.connect(banco)
    con.executescript("""
        ALTER TABLE torres DROP COLUMN sigla; ALTER TABLE programacao DROP COLUMN hora;
        ALTER TABLE tipos_torre DROP COLUMN padrao;""")
    con.close()
    c = Contexto(str(tmp_path / "d"))
    assert c.db.versao == 4
    assert c.torres.obter(1).valores[cid] == "Estaiada monomastro"
    assert len([t for t in c.tipos_torre.listar() if t.padrao]) == 3
    assert sql4
    c.fechar()


# ------------------------------------------------------------------ v0.7: modos e exemplo
def test_modos_de_uso_e_exemplo(tmp_path, monkeypatch):
    from comissionamento.app.app_config import AppConfig
    from comissionamento.services import exemplo
    monkeypatch.setenv("COMISSIONAMENTO_CONFIG_DIR", str(tmp_path / "cfg"))
    cfg = AppConfig()
    pasta = tmp_path / "Meu projeto"
    assert cfg.modo(str(pasta)) == "EQUIPE"            # pastas antigas eram de equipe
    cfg.definir_modo(str(pasta), "INDIVIDUAL")
    cfg.salvar()
    assert AppConfig.carregar().modo(str(pasta)) == "INDIVIDUAL"
    assert AppConfig.carregar().modo(None) == "INDIVIDUAL"
    c = Contexto(str(tmp_path / "ex"))
    exemplo.criar(c, tmp_path / "fotos")
    assert len(c.torres.listar_resumo()) == 120 and exemplo.eh_exemplo(c.paths.raiz)
    assert len(c.pendencias.listar_todas()) > 20 and c.programacao.listar()
    assert {"Segurança", "Documentação"} <= {t.nome for t in tp.listar()}
    from comissionamento.services.relatorio_pdf import GeradorRelatorio
    pdf = GeradorRelatorio(c).gerar([c.torres.listar_resumo()[0].id], tmp_path / "t1.pdf")
    assert pdf.stat().st_size > 5000
    c.fechar()
