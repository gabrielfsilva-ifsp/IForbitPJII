import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, select, update

from api.banco import Sessao
from api.models.convite import ConviteProjeto
from api.models.projeto import Projeto

logger = logging.getLogger(__name__)


class ConviteRepo:
    def inserir(self, convite: ConviteProjeto) -> ConviteProjeto:
        if convite.id is None:
            convite.id = uuid.uuid4()
        if convite.criado_em is None:
            convite.criado_em = datetime.now(tz=timezone.utc)
        sessao = Sessao()
        try:
            sessao.add(convite)
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return convite

    def buscar_por_token(
        self, token: str
    ) -> tuple[ConviteProjeto, Projeto] | None:
        sessao = Sessao()
        consulta = (
            select(ConviteProjeto, Projeto)
            .join(Projeto, ConviteProjeto.projeto_id == Projeto.id)
            .where(ConviteProjeto.token == token)
        )
        linha = sessao.execute(consulta).first()
        if linha is None:
            return None
        return (linha[0], linha[1])

    def listar_ativos(
        self, projeto_id: uuid.UUID, lider_id: uuid.UUID
    ) -> list[ConviteProjeto]:
        sessao = Sessao()
        consulta = (
            select(ConviteProjeto)
            .join(Projeto, ConviteProjeto.projeto_id == Projeto.id)
            .where(
                ConviteProjeto.projeto_id == projeto_id,
                Projeto.lider_id == lider_id,
                ConviteProjeto.revogado_em.is_(None),
                ConviteProjeto.expira_em > datetime.now(tz=timezone.utc),
            )
            .order_by(ConviteProjeto.criado_em.desc())
        )
        return list(sessao.scalars(consulta))

    def revogar(self, convite_id: uuid.UUID, projeto_id: uuid.UUID) -> bool:
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                update(ConviteProjeto)
                .where(
                    ConviteProjeto.id == convite_id,
                    ConviteProjeto.projeto_id == projeto_id,
                )
                .values(revogado_em=datetime.now(tz=timezone.utc))
            )
            revogadas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return revogadas > 0

    def deletar_do_projeto(self, projeto_id: uuid.UUID) -> int:
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                delete(ConviteProjeto).where(
                    ConviteProjeto.projeto_id == projeto_id
                )
            )
            removidas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return removidas
