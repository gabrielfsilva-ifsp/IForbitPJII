import logging

from sqlalchemy import select, update

from api.banco import Sessao
from api.models.limites_ia import LimitesIA

logger = logging.getLogger(__name__)


class LimitesIARepo:
    def ler_cap(self, tipo_uso: str) -> int | None:
        sessao = Sessao()
        consulta = (
            select(LimitesIA.limite_dia)
            .where(LimitesIA.nome_recurso == tipo_uso)
        )
        return sessao.scalar(consulta)

    def atualizar_cap(self, tipo_uso: str, limite_max: int) -> int:
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                update(LimitesIA)
                .where(LimitesIA.nome_recurso == tipo_uso)
                .values(limite_dia=limite_max)
            )
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return resultado.rowcount

    def listar_todos(self) -> list:
        sessao = Sessao()
        consulta = select(LimitesIA).order_by(LimitesIA.nome_recurso)
        rows = sessao.scalars(consulta).all()
        return [
            {"tipo_uso": row.nome_recurso, "limite_max": row.limite_dia}
            for row in rows
        ]
