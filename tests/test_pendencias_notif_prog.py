from datetime import date, timedelta

import pytest

from comissionamento.core.enums import SituacaoPrazo, StatusTorre
from comissionamento.data.repositories.pendencias import Pendencia, Solucao
from comissionamento.data.repositories.torres import Torre
from comissionamento.services import segredos
from comissionamento.services.contexto import Contexto
from comissionamento.services.erros import ErroValidacao
from comissionamento.services.programacao_service import Programacao
from comissionamento.services.verificacao import executar_verificacao

HOJE = date(2026, 11, 25)


def d(n):  # data relativa a HOJE
    return (HOJE + timedelta(days=n)).isoformat()


@pytest.fixture
def ctx(tmp_path):
    c = Contexto(str(tmp_path / "dados"))
    c.torres.criar_em_lote("T-", 1, 5, 3)
    yield c
    c.fechar()


def _torre(ctx, i=0):
    return ctx.torres.listar_resumo()[i].id


def _pend(ctx, tid, **kw):
    base = dict(titulo="Parafuso faltante", classificacao="IMPEDITIVA",
                data_identificacao=d(-10), identificado_por="João")
    base.update(kw)
    return ctx.pendencias.salvar(Pendencia(None, tid, **base))


def test_pendencia_com_anexos_e_solucao(ctx, tmp_path):
    tid = _torre(ctx)
    foto = tmp_path / "foto.jpg"
    from PIL import Image
    Image.new("RGB", (800, 600), "red").save(foto)
    doc = tmp_path / "laudo.pdf"
    doc.write_bytes(b"%PDF-1.4 teste")
    pid = _pend(ctx, tid)
    ctx.pendencias.anexar("PENDENCIA", pid, [str(foto), str(doc)])
    p = ctx.pendencias.obter(pid)
    assert p.codigo == "P-001" and p.qtd_anexos == 2
    anexos = ctx.anexos.listar("PENDENCIA", pid)
    assert all(ctx.anexos.caminho(a).exists() for a in anexos)
    assert ctx.anexos.miniatura(anexos[0]) is not None
    assert ctx.torres.status(ctx.torres.listar_resumo()[0]) == StatusTorre.IMPEDITIVA

    sid = ctx.pendencias.registrar_solucao(
        Solucao(None, pid, descricao="Parafuso instalado", data_solucao=d(-1)),
        novo_status="SANADA", novos_arquivos=[str(foto)])
    p = ctx.pendencias.obter(pid)
    assert p.status == "SANADA" and p.data_resolucao == d(-1)
    assert len(ctx.anexos.listar("SOLUCAO", sid)) == 1
    assert ctx.torres.status(ctx.torres.listar_resumo()[0]) == StatusTorre.NAO_INSPECIONADA

    ctx.excluir_torre(tid)
    assert ctx.db.scalar("SELECT COUNT(*) FROM anexos") == 0
    assert not (ctx.paths.anexos / "torres" / str(tid)).exists()


def test_validacoes_pendencia(ctx):
    tid = _torre(ctx)
    with pytest.raises(ErroValidacao):
        _pend(ctx, tid, titulo="")
    with pytest.raises(ErroValidacao):
        _pend(ctx, tid, identificado_por="")
    with pytest.raises(ErroValidacao):
        _pend(ctx, tid, data_prevista_resolucao=d(-20))
    assert _pend(ctx, tid) and _pend(ctx, tid)
    assert [p.numero for p in ctx.pendencias.listar_por_torre(tid)] == [1, 2]


def test_notificacoes_e_repeticao(ctx):
    tid = _torre(ctx)
    _pend(ctx, tid, data_prevista_resolucao=d(-2))                 # vencida
    _pend(ctx, tid, data_prevista_resolucao=d(2))                  # a vencer (≤3 dias)
    _pend(ctx, tid, data_prevista_resolucao=d(30))                 # no prazo
    _pend(ctx, tid, data_prevista_resolucao=d(-5), status="SANADA")  # fechada
    alertas = ctx.notificacoes.alertas_atuais(HOJE)
    assert sorted(s.value for _, s in alertas) == ["A_VENCER", "VENCIDA"]

    mostradas = []
    novas, erro = executar_verificacao(ctx, None, lambda t, c: mostradas.append(t), hoje=HOJE)
    assert len(novas) == 2 and len(mostradas) == 1 and erro is None
    assert "vencida há 2 dia" in [n for n in novas if n.tipo == "VENCIDA"][0].titulo
    # mesmo dia: não repete
    assert executar_verificacao(ctx, "", None, hoje=HOJE)[0] == []
    # dia seguinte: repete (repetir_a_cada_dias = 1)
    assert len(ctx.notificacoes.verificar(HOJE + timedelta(days=1))) == 2
    assert ctx.notificacoes.contar_nao_lidas() == 4
    ctx.notificacoes.marcar_todas_lidas()
    assert ctx.notificacoes.contar_nao_lidas() == 0

    pref = ctx.preferencias.notificacoes()
    pref["repetir_a_cada_dias"] = 7
    ctx.preferencias.salvar(notificacoes=pref)
    # dentro da semana não repete; mas a que estava “a vencer” passou a “vencida” → avisa
    novas3 = ctx.notificacoes.verificar(HOJE + timedelta(days=3))
    assert [(n.pendencia_id, n.tipo) for n in novas3] == [(2, "VENCIDA")]
    texto, html = ctx.notificacoes.montar_email(novas, "LT 500 kV")
    assert "VENCIDO" in texto and "<table" in html


def test_email_falha_reportada(ctx):
    _pend(ctx, _torre(ctx), data_prevista_resolucao=d(-1))
    pref = ctx.preferencias.notificacoes()
    pref["email"] = True
    ctx.preferencias.salvar(notificacoes=pref, email={
        "servidor": "127.0.0.1", "porta": 1, "seguranca": "NENHUMA", "remetente": "a@b.com",
        "destinatarios": ["c@d.com"]})
    novas, erro = executar_verificacao(ctx, "", None, hoje=HOJE)
    assert novas and erro


def test_situacao_prazo_limites():
    from comissionamento.core.regras import situacao_prazo
    assert situacao_prazo(d(0), "ABERTA", 3, HOJE) == SituacaoPrazo.A_VENCER
    assert situacao_prazo(d(3), "ABERTA", 3, HOJE) == SituacaoPrazo.A_VENCER
    assert situacao_prazo(d(4), "ABERTA", 3, HOJE) == SituacaoPrazo.NO_PRAZO
    assert situacao_prazo(None, "ABERTA", 3, HOJE) == SituacaoPrazo.SEM_PRAZO
    assert situacao_prazo(d(-1), "CANCELADA", 3, HOJE) == SituacaoPrazo.FECHADA


def test_programacao(ctx):
    ids = [t.id for t in ctx.torres.listar_resumo()]
    c, a, i = ctx.programacao.programar_lote(ids[:3], "COMPLETACAO_MECANICA", d(5), "Equipe 1")
    assert (c, a, i) == (3, 0, 0)
    c, a, i = ctx.programacao.programar_lote(ids, "COMPLETACAO_MECANICA", d(7), None,
                                             atualizar_existentes=True)
    assert (c, a, i) == (2, 3, 0)
    item = ctx.programacao.por_torre(ids[0])["COMPLETACAO_MECANICA"]
    assert item.data_prevista == d(7) and item.responsavel == "Equipe 1"
    ctx.programacao.marcar_executada(item.id, d(6))
    assert ctx.programacao.obter(item.id).status == "EXECUTADA"
    with pytest.raises(ErroValidacao):
        ctx.programacao.salvar(Programacao(None, ids[0], "COMPLETACAO_MECANICA",
                                           data_prevista=d(1)))
    ctx.programacao.salvar(Programacao(None, ids[0], "COMISSIONAMENTO", data_prevista=d(-1)))
    resumo = ctx.programacao.resumo(len(ids))
    assert resumo["COMPLETACAO_MECANICA"]["EXECUTADA"] == 1
    assert resumo["COMISSIONAMENTO"]["ATRASADA"] == 1
    assert resumo["COMISSIONAMENTO"]["sem_programacao"] == 4


def test_segredos_ida_e_volta():
    assert segredos.revelar(segredos.proteger("s3nh@")) == "s3nh@"
    assert segredos.revelar("") == ""


def test_migracao_de_banco_v1(tmp_path):
    """Banco criado na versão 0.1.0 (schema 1) é atualizado sem perder dados."""
    import sqlite3
    from comissionamento.data.migrations import MIGRACOES
    db = tmp_path / "comissionamento.db"
    con = sqlite3.connect(db)
    con.executescript(MIGRACOES[0][1])
    con.execute("PRAGMA user_version = 1")
    con.execute("INSERT INTO torres (identificacao) VALUES ('T-900')")
    con.commit()
    con.close()
    c = Contexto(str(tmp_path))
    assert c.db.versao == 4 and c.torres.contar() == 1
    assert c.preferencias.notificacoes()["dias_antecedencia"] == 3
    c.fechar()


def test_somente_leitura_bloqueia_gravacao_e_publica_ao_editar(tmp_path):
    from comissionamento.data.database import ErroSomenteLeitura
    from comissionamento.data.repositories.torres import Torre
    publicacoes = []
    ctx = Contexto(str(tmp_path / "d"), on_escrita=lambda: publicacoes.append(1))
    ctx.torres.criar(Torre(None, "T-1"))
    assert publicacoes                                   # alteração dispara publicação
    n = len(publicacoes)
    ctx.torres.listar_resumo()
    assert len(publicacoes) == n                         # leitura não publica
    ctx.definir_somente_leitura(True, "Ana está editando")
    with pytest.raises(ErroSomenteLeitura, match="Ana"):
        ctx.torres.criar(Torre(None, "T-2"))
    with pytest.raises(ErroSomenteLeitura):
        ctx.config.definir("projeto", {})
    assert ctx.torres.contar() == 1
    # notificações são locais: funcionam mesmo em somente leitura
    ctx.notificacoes.marcar_todas_lidas()
    ctx.fechar()


def test_nome_anexo_com_data_e_uuid(ctx, tmp_path):
    tid = _torre(ctx)
    pid = _pend(ctx, tid)
    arq = tmp_path / "Foto da Torre.JPG"
    arq.write_bytes(b"x")
    ctx.pendencias.anexar("PENDENCIA", pid, [str(arq)])
    a = ctx.anexos.listar("PENDENCIA", pid)[0]
    import re
    assert re.search(r"anexos/torres/\d+/pendencias/\d+/evidencias/\d{8}-\d{6}_[0-9a-f]{32}\.jpg$",
                     a.caminho_relativo)
    assert a.nome_original == "Foto da Torre.JPG"
