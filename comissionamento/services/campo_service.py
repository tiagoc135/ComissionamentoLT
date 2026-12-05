"""Casos de uso dos campos dinâmicos da torre."""
from __future__ import annotations

from ..core.enums import TipoCampo
from ..core.regras import slugify
from ..data.repositories.campos import Campo, CamposRepository
from ..data.repositories.historico import HistoricoRepository
from .erros import ErroValidacao


class CampoService:
    def __init__(self, db, campos: CamposRepository, historico: HistoricoRepository):
        self.db, self.repo, self.hist = db, campos, historico

    def listar(self, somente_ativos: bool = True) -> list[Campo]:
        return self.repo.listar(somente_ativos)

    def grupos(self) -> list[str]:
        return self.repo.grupos()

    def sugestoes(self, campo_id: int) -> list[str]:
        return self.repo.valores_distintos(campo_id)

    def _validar(self, c: Campo) -> None:
        c.rotulo = (c.rotulo or "").strip()
        c.grupo = (c.grupo or "").strip() or "Geral"
        if not c.rotulo:
            raise ErroValidacao("Informe o nome do campo.")
        if c.tipo not in {t.value for t in TipoCampo}:
            raise ErroValidacao("Tipo de campo inválido.")
        c.opcoes = [o.strip() for o in c.opcoes if o and o.strip()]
        if c.tipo == TipoCampo.LISTA.value and not c.opcoes:
            raise ErroValidacao("Um campo do tipo lista precisa de pelo menos uma opção.")
        nomes = {x.rotulo.lower() for x in self.repo.listar(False) if x.id != c.id}
        if c.rotulo.lower() in nomes:
            raise ErroValidacao(f"Já existe um campo chamado “{c.rotulo}”.")

    def criar(self, c: Campo) -> Campo:
        self._validar(c)
        base = slugify(c.rotulo)
        chave, n = base, 2
        while self.repo.chave_existe(chave):
            chave, n = f"{base}_{n}", n + 1
        c.chave = chave
        c.ordem = self.repo.proxima_ordem()
        c.padrao_sistema = False
        with self.db.transacao():
            c.id = self.repo.inserir(c)
            self.hist.registrar("CAMPO", c.id, "CRIAR", depois=c.__dict__)
        return c

    def atualizar(self, c: Campo) -> None:
        self._validar(c)
        with self.db.transacao():
            antes = self.repo.obter(c.id)
            self.repo.atualizar(c)
            self.hist.registrar("CAMPO", c.id, "ATUALIZAR",
                                antes=antes.__dict__ if antes else None, depois=c.__dict__)

    def definir_ativo(self, campo_id: int, ativo: bool) -> None:
        c = self.repo.obter(campo_id)
        if not c:
            return
        c.ativo = ativo
        with self.db.transacao():
            self.repo.atualizar(c)
            self.hist.registrar("CAMPO", campo_id, "REATIVAR" if ativo else "DESATIVAR")

    def mover(self, campo_id: int, deslocamento: int) -> None:
        ids = [c.id for c in self.repo.listar(False)]
        i = ids.index(campo_id)
        j = max(0, min(len(ids) - 1, i + deslocamento))
        if i == j:
            return
        ids.insert(j, ids.pop(i))
        with self.db.transacao():
            self.repo.definir_ordem(ids)

    def quantidade_de_valores(self, campo_id: int) -> int:
        return self.repo.contar_valores(campo_id)

    def excluir_definitivo(self, campo_id: int) -> None:
        with self.db.transacao():
            antes = self.repo.obter(campo_id)
            self.repo.excluir(campo_id)
            self.hist.registrar("CAMPO", campo_id, "EXCLUIR",
                                antes=antes.__dict__ if antes else None)
