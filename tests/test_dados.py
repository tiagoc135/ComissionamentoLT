import pytest

from comissionamento.core.enums import StatusTorre
from comissionamento.core.regras import (calcular_status_torre, chave_ordenacao_natural,
                                         gerar_identificacoes)
from comissionamento.data.migrations import versao_mais_recente
from comissionamento.data.repositories.campos import Campo
from comissionamento.data.repositories.torres import Torre
from comissionamento.services.backup_service import fazer_backup
from comissionamento.services.contexto import Contexto
from comissionamento.services.erros import ErroValidacao


@pytest.fixture
def ctx(tmp_path):
    c = Contexto(str(tmp_path / "dados"))
    yield c
    c.fechar()


def test_estrutura_e_seed(ctx):
    assert ctx.db.versao == versao_mais_recente()
    for p in (ctx.paths.anexos, ctx.paths.logos, ctx.paths.relatorios, ctx.paths.backups):
        assert p.is_dir()
    rotulos = [c.rotulo for c in ctx.campos.listar()]
    assert rotulos == ["Trecho da torre", "Tipo de torre"]     # fundações vêm do tipo de torre
    assert len(ctx.tipos_torre.listar()) == 3
    assert ctx.config.obter("sinalizacao")["IMPEDITIVA"]["cor"].startswith("#")


def test_seed_idempotente(tmp_path):
    c1 = Contexto(str(tmp_path)); c1.fechar()
    c2 = Contexto(str(tmp_path))
    assert len(c2.campos.listar()) == 2 and len(c2.tipos_torre.listar()) == 3
    c2.fechar()


def test_crud_torre_e_valores(ctx):
    trecho = next(c for c in ctx.campos.listar() if c.chave == "trecho")
    tid = ctx.torres.criar(Torre(None, "T-001", valores={trecho.id: "Trecho 1"}))
    t = ctx.torres.obter(tid)
    assert t.valores[trecho.id] == "Trecho 1"
    with pytest.raises(ErroValidacao):
        ctx.torres.criar(Torre(None, "t-001"))  # duplicada (sem diferenciar maiúsculas)
    t.valores[trecho.id] = ""
    ctx.torres.atualizar(t)
    assert trecho.id not in ctx.torres.obter(tid).valores
    ctx.torres.excluir(tid)
    assert ctx.torres.contar() == 0


def test_campo_personalizado_obrigatorio(ctx):
    c = ctx.campos.criar(Campo(None, "", "Altura (m)", tipo="NUMERO", obrigatorio=True))
    assert c.chave == "altura_m"
    with pytest.raises(ErroValidacao):
        ctx.torres.criar(Torre(None, "T-1"))
    with pytest.raises(ErroValidacao):
        ctx.torres.criar(Torre(None, "T-1", valores={c.id: "abc"}))
    ctx.torres.criar(Torre(None, "T-1", valores={c.id: "42,5"}))
    ctx.campos.definir_ativo(c.id, False)
    assert c.id not in [x.id for x in ctx.campos.listar()]
    ctx.campos.excluir_definitivo(c.id)
    assert ctx.campos.quantidade_de_valores(c.id) == 0


def test_mover_campo(ctx):
    ids = [c.id for c in ctx.campos.listar(False)]
    ctx.campos.mover(ids[0], +1)
    novos = [c.id for c in ctx.campos.listar(False)]
    assert novos[:2] == [ids[1], ids[0]]


def test_lote_e_status(ctx):
    criadas, ignoradas = ctx.torres.criar_em_lote("T-", 1, 220, 3)
    assert len(criadas) == 220 and criadas[0] == "T-001"
    criadas2, ignoradas2 = ctx.torres.criar_em_lote("T-", 219, 222, 3)
    assert criadas2 == ["T-221", "T-222"] and len(ignoradas2) == 2
    resumo = ctx.torres.listar_resumo()
    assert len(resumo) == 222
    tid = resumo[0].id
    ctx.db.execute("""INSERT INTO pendencias (torre_id, numero, titulo, classificacao,
                      data_identificacao) VALUES (?, 1, 'x', 'IMPEDITIVA', '2026-01-01')""", (tid,))
    r = next(x for x in ctx.torres.listar_resumo() if x.id == tid)
    assert ctx.torres.status(r) == StatusTorre.IMPEDITIVA


def test_regras():
    assert calcular_status_torre("INSPECIONADA", []) == "LIBERADA"
    assert calcular_status_torre("NAO_INSPECIONADA", {}) == StatusTorre.NAO_INSPECIONADA
    assert calcular_status_torre("INSPECIONADA", ["NAO_IMPEDITIVA"]) == "NAO_IMPEDITIVA"
    assert calcular_status_torre("INSPECIONADA", {"IMPEDITIVA": 1, "NAO_IMPEDITIVA": 2}) == "IMPEDITIVA"
    assert calcular_status_torre("INSPECIONADA", ["IMPEDITIVA"]).label == "Pendência impeditiva"
    assert sorted(["T-10", "T-2", "T-1"], key=chave_ordenacao_natural) == ["T-1", "T-2", "T-10"]
    assert gerar_identificacoes("T", 9, 11, 3) == ["T009", "T010", "T011"]


def test_backup_rotativo(ctx):
    for _ in range(12):
        fazer_backup(ctx.db, ctx.paths.backups, manter=3)
    assert len(list(ctx.paths.backups.glob("*_auto.db"))) <= 3
