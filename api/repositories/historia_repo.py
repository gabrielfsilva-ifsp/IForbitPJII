import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, func, select, tuple_, update

from api.banco import Sessao
from api.models.historia import HistoriaUsuario

logger = __import__("logging").getLogger(__name__)


class HistoriaRepo:
    def listar_por_projeto(
        self, projeto_id: uuid.UUID, limite: int = 30, cursor=None
    ) -> list[HistoriaUsuario]:
        sessao = Sessao()
        consulta = select(HistoriaUsuario).where(
            HistoriaUsuario.projeto_id == projeto_id,
            HistoriaUsuario.criado_em.isnot(None),
        )
        if cursor is not None:
            consulta = consulta.where(
                tuple_(HistoriaUsuario.criado_em, HistoriaUsuario.id) > cursor
            )
        consulta = (
            consulta.order_by(HistoriaUsuario.criado_em.asc(), HistoriaUsuario.id.asc())
            .limit(limite)
        )
        return list(sessao.scalars(consulta))

    def proximo_codigo(self, projeto_id: uuid.UUID) -> str:
        sessao = Sessao()
        consulta = select(func.max(HistoriaUsuario.codigo)).where(
            HistoriaUsuario.projeto_id == projeto_id
        )
        max_codigo = sessao.scalar(consulta)
        if not max_codigo or not str(max_codigo).startswith("US-"):
            return "US-001"
        try:
            n = int(str(max_codigo)[3:])
        except ValueError:
            return "US-001"
        return f"US-{n + 1:03d}"

    def criar(
        self,
        projeto_id: uuid.UUID,
        criador_id: uuid.UUID,
        codigo: str,
        titulo: str,
        frase: str,
        criterios: str,
        descricao: str | None = None,
    ) -> HistoriaUsuario:
        agora = datetime.now(tz=timezone.utc)
        historia = HistoriaUsuario(
            id=uuid.uuid4(),
            projeto_id=projeto_id,
            criador_id=criador_id,
            codigo=codigo,
            titulo=titulo,
            frase=frase,
            criterios=criterios,
            descricao=descricao,
            status="pendente",
            criado_em=agora,
            atualizado_em=agora,
        )
        sessao = Sessao()
        try:
            sessao.add(historia)
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return historia

    def buscar_por_id_e_projeto(
        self, historia_id: uuid.UUID, projeto_id: uuid.UUID
    ) -> HistoriaUsuario | None:
        sessao = Sessao()
        consulta = select(HistoriaUsuario).where(
            HistoriaUsuario.id == historia_id,
            HistoriaUsuario.projeto_id == projeto_id,
        )
        return sessao.scalar(consulta)

    def atualizar(
        self,
        historia_id: uuid.UUID,
        projeto_id: uuid.UUID,
        campos: dict,
    ) -> bool:
        valores: dict = {"atualizado_em": datetime.now(tz=timezone.utc)}
        valores.update(campos)
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                update(HistoriaUsuario)
                .where(
                    HistoriaUsuario.id == historia_id,
                    HistoriaUsuario.projeto_id == projeto_id,
                )
                .values(**valores)
            )
            atualizadas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return atualizadas > 0

    def apagar(self, historia_id: uuid.UUID, projeto_id: uuid.UUID) -> bool:
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                delete(HistoriaUsuario).where(
                    HistoriaUsuario.id == historia_id,
                    HistoriaUsuario.projeto_id == projeto_id,
                )
            )
            excluidas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return excluidas > 0
