import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, select, update

from api.banco import Sessao
from api.models.tarefa import TarefaProjeto, TarefaResponsavel

logger = __import__("logging").getLogger(__name__)


class TarefaRepo:
    def criar(
        self,
        projeto_id: uuid.UUID,
        criador_id: uuid.UUID,
        titulo: str,
        descricao: str | None,
        coluna: str,
        prioridade: str,
        prazo,
        historia_id,
        responsaveis: list[uuid.UUID],
    ) -> TarefaProjeto:
        agora = datetime.now(tz=timezone.utc)
        tarefa = TarefaProjeto(
            id=uuid.uuid4(),
            projeto_id=projeto_id,
            criador_id=criador_id,
            historia_id=historia_id,
            coluna=coluna,
            prioridade=prioridade,
            titulo=titulo,
            descricao=descricao,
            prazo=prazo,
            criado_em=agora,
            atualizado_em=agora,
        )
        sessao = Sessao()
        try:
            sessao.add(tarefa)
            sessao.flush()
            responsaveis_unicos = list(
                dict.fromkeys([r for r in responsaveis if r != criador_id])
            )
            for perfil_id in responsaveis_unicos:
                sessao.add(
                    TarefaResponsavel(tarefa_id=tarefa.id, perfil_id=perfil_id)
                )
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return tarefa

    def listar_por_projeto(self, projeto_id: uuid.UUID) -> list[TarefaProjeto]:
        sessao = Sessao()
        tarefas = list(
            sessao.scalars(
                select(TarefaProjeto)
                .where(TarefaProjeto.projeto_id == projeto_id)
                .order_by(TarefaProjeto.criado_em.asc(), TarefaProjeto.id.asc())
            )
        )
        if not tarefas:
            return []
        ids = [t.id for t in tarefas]
        vinculos = sessao.execute(
            select(TarefaResponsavel).where(
                TarefaResponsavel.tarefa_id.in_(ids)
            )
        ).scalars()
        resp_por_tarefa: dict[uuid.UUID, list[uuid.UUID]] = {
            t.id: [] for t in tarefas
        }
        for v in vinculos:
            resp_por_tarefa[v.tarefa_id].append(v.perfil_id)
        for t in tarefas:
            t._responsaveis_ids = resp_por_tarefa[t.id]
        return tarefas

    def buscar_por_id_e_projeto(
        self, tarefa_id: uuid.UUID, projeto_id: uuid.UUID
    ) -> TarefaProjeto | None:
        sessao = Sessao()
        tarefa = sessao.scalar(
            select(TarefaProjeto).where(
                TarefaProjeto.id == tarefa_id,
                TarefaProjeto.projeto_id == projeto_id,
            )
        )
        if tarefa is None:
            return None
        vinculos = sessao.scalars(
            select(TarefaResponsavel).where(
                TarefaResponsavel.tarefa_id == tarefa_id
            )
        ).all()
        tarefa._responsaveis_ids = [v.perfil_id for v in vinculos]
        return tarefa

    def atualizar_campos(
        self,
        tarefa_id: uuid.UUID,
        projeto_id: uuid.UUID,
        campos: dict,
        responsaveis: list[uuid.UUID] | None = None,
    ) -> bool:
        valores: dict = {"atualizado_em": datetime.now(tz=timezone.utc)}
        valores.update(campos)
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                update(TarefaProjeto)
                .where(
                    TarefaProjeto.id == tarefa_id,
                    TarefaProjeto.projeto_id == projeto_id,
                )
                .values(**valores)
            )
            atualizadas = resultado.rowcount
            if responsaveis is not None:
                sessao.execute(
                    delete(TarefaResponsavel).where(
                        TarefaResponsavel.tarefa_id == tarefa_id
                    )
                )
                for perfil_id in dict.fromkeys(responsaveis):
                    sessao.add(
                        TarefaResponsavel(
                            tarefa_id=tarefa_id, perfil_id=perfil_id
                        )
                    )
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return atualizadas > 0

    def mover_coluna(
        self, tarefa_id: uuid.UUID, projeto_id: uuid.UUID, coluna: str
    ) -> bool:
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                update(TarefaProjeto)
                .where(
                    TarefaProjeto.id == tarefa_id,
                    TarefaProjeto.projeto_id == projeto_id,
                )
                .values(coluna=coluna, atualizado_em=datetime.now(tz=timezone.utc))
            )
            movidas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return movidas > 0

    def apagar(self, tarefa_id: uuid.UUID, projeto_id: uuid.UUID) -> bool:
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                delete(TarefaProjeto).where(
                    TarefaProjeto.id == tarefa_id,
                    TarefaProjeto.projeto_id == projeto_id,
                )
            )
            excluidas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return excluidas > 0
