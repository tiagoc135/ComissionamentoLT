"""Recursos da v0.5: tipos de torre, listas, fases, lote, agenda, equipamentos, WhatsApp."""
import sqlite3
from datetime import date, timedelta
from urllib.parse import unquote

import pytest

from comissionamento.data.repositories.pendencias import Pendencia
from comissionamento.data.repositories.torres import Torre
from comissionamento.services.agenda_service import Evento
from comissionamento.services.cadastros_service import TipoTorre
from comissionamento.services.compartilhar import texto_programacao, texto_torre, url_whatsapp
from comissionamento.services.contexto import Contexto
from comissionamento.services.equipamento_service import Equipamento
from comissionamento.services.erros import ErroValidacao
from comissionamento.services.programacao_service import MANTER, Programacao

HOJE = date.today()


def d(n):
    return (HOJE + timedelta(days=n)).isoformat()


@pytest.fixture
def ctx(tmp_path):
    c = Contexto(str(tmp_path / "dados"))
    c.torres.criar_em_lote("T-", 1, 5, 3)
    yield c
    c.fechar()


def _cid(ctx, chave):
    return next(c.id for c in ctx.campos.listar(False) if c.chave == chave)


# ------------------------------------------------------------------ tipos de torre
def test_tipo_de_torre_personalizado(ctx):
    tid = ctx.tipos_torre.salvar(TipoTorre(None, "Cross-rope", pes=0, estais=6, mastros=2,
                                           fases=3, cabos=3,
                                           nomes_cabos="OPGW\nPara-raios aço\nContrapeso"))
    tipo = ctx.tipos_torre.por_nome("cross-rope")
    rot = [c.rotulo for c in tipo.componentes()]
    assert rot[:6] == ["Estai A", "Estai B", "Estai C", "Estai D", "Estai E", "Estai F"]
    assert rot[6:8] == ["Mastro 1", "Mastro 2"]
    assert rot[8:] == ["Fase A", "Fase B", "Fase C", "OPGW", "Para-raios aço", "Contrapeso"]
    assert tipo.resumo() == "6 estais, 2 mastros, 3 fases, 3 cabos"
    # torre com o tipo + fundações por componente
    t = ctx.torres.obter(ctx.torres.listar_resumo()[0].id)
    t.valores[_cid(ctx, "tipo_torre")] = "Cross-rope"
    t.componentes = {"ESTAI:A": ("Grelha", ""), "MASTRO:2": ("Tubulão", "fuste 1,0 m")}
    ctx.torres.atualizar(t)
    assert ctx.tipos_torre.locais_da_torre(t.id)[0] == "Estai A"
    assert ctx.torres.obter(t.id).componentes["MASTRO:2"] == ("Tubulão", "fuste 1,0 m")
    # renomear o tipo atualiza as torres; excluir em uso é bloqueado
    ctx.tipos_torre.salvar(TipoTorre(tid, "Cross-rope 500 kV", 0, 6, 2, 3, 3))
    assert ctx.torres.obter(t.id).valores[_cid(ctx, "tipo_torre")] == "Cross-rope 500 kV"
    with pytest.raises(ErroValidacao, match="em uso"):
        ctx.tipos_torre.excluir(tid)
    with pytest.raises(ErroValidacao):
        ctx.tipos_torre.salvar(TipoTorre(None, "Vazio", 0, 0, 0, 0, 0))


def test_migracao_fundacoes_antigas(tmp_path):
    """Banco da v0.4 (schema 2) com fundações nos campos fixos → componentes da torre."""
    from comissionamento.data.migrations import MIGRACOES
    db = tmp_path / "comissionamento.db"
    con = sqlite3.connect(db)
    for _, sql in MIGRACOES[:2]:
        con.executescript(sql)
    con.execute("PRAGMA user_version = 2")
    for i, (ch, rot) in enumerate([("trecho", "Trecho"), ("tipo_torre", "Tipo"),
                                   ("fundacao_pe_a", "Fundação – Pé A"),
                                   ("fundacao_mastro_central", "Fundação do mastro central")]):
        con.execute("INSERT INTO campos_definicao (chave, rotulo, ordem, padrao_sistema) "
                    "VALUES (?,?,?,1)", (ch, rot, i))
    con.execute("INSERT INTO torres (identificacao) VALUES ('T-900')")
    con.execute("INSERT INTO torre_valores VALUES (1, 3, 'Sapata')")
    con.execute("INSERT INTO torre_valores VALUES (1, 4, 'Tubulão')")
    con.commit()
    con.close()
    c = Contexto(str(tmp_path))
    assert c.db.versao == 4
    t = c.torres.obter(1)
    assert t.componentes == {"PE:A": ("Sapata", ""), "MASTRO:1": ("Tubulão", "")}
    assert [x.rotulo for x in c.campos.listar()] == ["Trecho", "Tipo"]   # fixos ocultados
    rot = [x.rotulo for x in c.tipos_torre.componentes_da_torre(1, "")]
    assert rot == ["Pé A", "Mastro central"]                              # sem tipo: o que tem
    c.fechar()


# ------------------------------------------------------------------ listas e fases
def test_listas_predefinidas(ctx):
    assert "Crítica" in ctx.listas.valores("gravidades")
    ctx.listas.definir("trechos", ["Trecho 1", " trecho 1 ", "Trecho 2", ""])
    assert ctx.listas.valores("trechos") == ["Trecho 1", "Trecho 2"]
    assert ctx.listas.sugestoes("trechos", ["Trecho 3", "trecho 2"]) == ["Trecho 1", "Trecho 2",
                                                                         "Trecho 3"]
    with pytest.raises(ErroValidacao):
        ctx.listas.definir("inexistente", [])


def test_fases_configuraveis(ctx):
    assert ctx.fases.ids() == ["COMPLETACAO_MECANICA", "COMISSIONAMENTO"]
    pre = ctx.fases.adicionar("Pré-comissionamento", "#EF6C00")
    ctx.fases.adicionar("Ramp up")
    ctx.fases.mover(pre.id, -1)
    assert [f.nome for f in ctx.fases.listar()] == ["Completação mecânica", "Pré-comissionamento",
                                                    "Comissionamento", "Ramp up"]
    ctx.fases.adicionar("Energização")
    with pytest.raises(ErroValidacao, match="5"):
        ctx.fases.adicionar("Sexta")
    with pytest.raises(ErroValidacao):
        ctx.fases.adicionar("ramp UP")
    tid = ctx.torres.listar_resumo()[0].id
    ctx.programacao.salvar(Programacao(None, tid, "RAMP_UP", data_prevista=d(3)))
    # ordem de execução: aviso de fases anteriores não executadas
    assert ctx.programacao.fases_anteriores_pendentes(tid, "RAMP_UP") == [
        "Completação mecânica", "Pré-comissionamento", "Comissionamento"]
    assert ctx.fases.uso("RAMP_UP") == 1
    ctx.fases.excluir("RAMP_UP")
    assert "RAMP_UP" not in ctx.fases.ids() and ctx.programacao.listar() == []
    ctx.fases.editar("COMISSIONAMENTO", "Comissionamento a quente", "#000000")
    assert ctx.fases.nome("COMISSIONAMENTO") == "Comissionamento a quente"


# ------------------------------------------------------------------ programação em lote
def test_programacao_edicao_e_exclusao_em_lote(ctx):
    ids = [t.id for t in ctx.torres.listar_resumo()]
    ctx.programacao.programar_lote(ids, "COMPLETACAO_MECANICA", d(5), "Equipe 1")
    itens = [p.id for p in ctx.programacao.listar()]
    n = ctx.programacao.editar_lote(itens[:3], data_execucao=d(-1))
    assert n == 3
    assert {p.status for p in ctx.programacao.listar() if p.id in itens[:3]} == {"EXECUTADA"}
    ctx.programacao.editar_lote(itens[3:], data_prevista=d(9), responsavel="Equipe 2")
    p = ctx.programacao.obter(itens[4])
    assert (p.data_prevista, p.responsavel, p.status) == (d(9), "Equipe 2", "PROGRAMADA")
    ctx.programacao.editar_lote(itens[:1], status="PROGRAMADA")       # desfaz execução
    assert ctx.programacao.obter(itens[0]).data_execucao is None
    with pytest.raises(ErroValidacao):                                # executada sem data
        ctx.programacao.editar_lote(itens[3:4], status="EXECUTADA")
    assert ctx.programacao.excluir_lote(itens[:2]) == 2 and len(ctx.programacao.listar()) == 3
    assert MANTER is not None


# ------------------------------------------------------------------ agenda e equipamentos
def test_agenda(ctx):
    ctx.agenda.salvar(Evento(None, "Energização da LT", d(10), tipo="Marco"))
    ctx.agenda.salvar(Evento(None, "Reunião de alinhamento", d(-2), hora="09:00", tipo="Reunião"))
    eid = ctx.agenda.salvar(Evento(None, "Inspeção trecho 1", d(1), data_fim=d(3),
                                   torre_id=ctx.torres.listar_resumo()[0].id))
    assert [e.titulo for e in ctx.agenda.listar(d(2), d(2))] == ["Inspeção trecho 1"]
    prox = ctx.agenda.proximos(30)
    assert prox[0].titulo == "Reunião de alinhamento" and prox[0].atrasado
    ctx.agenda.marcar_concluido(eid)
    assert ctx.agenda.obter(eid).concluido and ctx.agenda.obter(eid).torre_identificacao == "T-001"
    with pytest.raises(ErroValidacao):
        ctx.agenda.salvar(Evento(None, "x", d(5), data_fim=d(1)))


def test_equipamentos(ctx, tmp_path):
    from PIL import Image
    foto = tmp_path / "megger.jpg"
    Image.new("RGB", (200, 100), "orange").save(foto)
    eid = ctx.equipamentos.salvar(Equipamento(
        None, "Megôhmetro 5 kV", "EQ-001", ["COMISSIONAMENTO"], estado_calibracao="Calibrado",
        validade_calibracao=d(10), responsavel="Ana", local_guarda="Almoxarifado"), [str(foto)])
    ctx.equipamentos.salvar(Equipamento(None, "Terrômetro", "EQ-002",
                                        ["COMPLETACAO_MECANICA", "COMISSIONAMENTO"],
                                        estado_calibracao="Calibrado", validade_calibracao=d(-1)))
    ctx.equipamentos.salvar(Equipamento(None, "Torquímetro", "EQ-003", ["COMPLETACAO_MECANICA"],
                                        estado_calibracao="Calibrado", validade_calibracao=d(200)))
    assert [e.nome for e in ctx.equipamentos.listar("COMISSIONAMENTO")] == ["Megôhmetro 5 kV",
                                                                           "Terrômetro"]
    e = ctx.equipamentos.obter(eid)
    assert e.situacao_calibracao() == "A_VENCER" and e.qtd_fotos == 1
    assert ctx.equipamentos.alertas_calibracao() == {"VENCIDA": 1, "A_VENCER": 1, "OK": 1,
                                                     "NA": 0, "SEM_DATA": 0}
    with pytest.raises(ErroValidacao, match="código"):
        ctx.equipamentos.salvar(Equipamento(None, "Outro", "eq-001"))
    arq = ctx.anexos.caminho(ctx.anexos.listar("EQUIPAMENTO", eid)[0])
    assert "anexos/equipamentos" in arq.as_posix() and arq.exists()
    ctx.equipamentos.excluir(eid)
    assert not arq.exists()


# ------------------------------------------------------------------ WhatsApp e exportações
def test_whatsapp_torre_e_programacao(ctx):
    tid = ctx.torres.listar_resumo()[0].id
    ctx.pendencias.salvar(Pendencia(None, tid, titulo="Parafuso faltante", classificacao="IMPEDITIVA",
                                    gravidade="Alta", data_identificacao=d(-5),
                                    identificado_por="Ana", responsavel="Montadora",
                                    data_prevista_resolucao=d(-1)))
    ids = [t.id for t in ctx.torres.listar_resumo()]
    ctx.programacao.programar_lote(ids[:3], "COMPLETACAO_MECANICA", d(1), "Equipe 1")
    ctx.programacao.programar_lote(ids[:1], "COMISSIONAMENTO", d(2), "Equipe 2")
    txt = texto_torre(ctx, tid)
    assert "*Torre T-001*" in txt and "Pendência impeditiva" in txt
    assert "*P-001* Parafuso faltante _(impeditiva, alta)_ — ⚠️ vencida há 1 dia(s)" in txt
    assert "Completação mecânica: programada" in txt
    prog = texto_programacao(ctx, d(0), d(3))
    assert "_Completação mecânica_ (3): T-001, T-002, T-003 — Equipe 1" in prog
    assert prog.index("Completação") < prog.index("_Comissionamento_")
    assert "Total: 4 atividade(s)" in prog
    url = url_whatsapp("Olá *mundo*", "+55 (11) 99999-0000")
    assert url.startswith("https://wa.me/5511999990000?text=") and unquote(url).endswith("Olá *mundo*")
    assert url_whatsapp("x").startswith("https://api.whatsapp.com/send?text=")


def test_exportar_programacao_e_torres_selecionadas(ctx):
    import pypdf
    from openpyxl import load_workbook
    from comissionamento.services.exportacao_excel import ExportadorExcel
    from comissionamento.services.relatorio_pdf import RelatorioProgramacao
    ids = [t.id for t in ctx.torres.listar_resumo()]
    ctx.programacao.programar_lote(ids, "COMPLETACAO_MECANICA", d(1), "Equipe 1")
    ctx.programacao.programar_lote(ids[:2], "COMISSIONAMENTO", d(4), "Equipe 2")
    pdf = RelatorioProgramacao(ctx).gerar_periodo(d(0), d(7))
    texto = "\n".join(p.extract_text() for p in pypdf.PdfReader(str(pdf)).pages)
    assert "Programação de" in texto and "T-005" in texto and "Equipe 2" in texto
    xls = ExportadorExcel(ctx).exportar_programacao(d(0), d(7), ["COMISSIONAMENTO"])
    wb = load_workbook(xls)
    assert wb.sheetnames == ["Período", "Programação", "Resumo por dia"]
    assert wb["Programação"].max_row == 3
    sel = ExportadorExcel(ctx).exportar(torre_ids=ids[:2])
    wb = load_workbook(sel)
    assert wb["Torres"].max_row == 3 and "Equipamentos" not in wb.sheetnames
    assert wb["Programação"].max_row == 1 + 2 + 2
