import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update

from api.banco import Sessao
from api.models.luna import PedidoAprovacao

logger = logging.getLogger(__name__)


class PedidoAprovacaoRepo:
    def inserir(
        self,
        pedido_id: uuid.UUID,
        solicitante_id: uuid.UUID,
        ferramenta: str,
        alvo: str | None,
        resumo: str | None,
        preview: dict | None,
        chat_id: uuid.UUID | None = None,
    ) -> PedidoAprovacao:
        agora = datetime.now(tz=timezone.utc)
        pedido = PedidoAprovacao(
            id=pedido_id,
            solicitante_id=solicitante_id,
            estado="pendente",
            ferramenta=ferramenta,
            alvo=alvo,
            resumo=resumo,
            preview=preview,
            chat_id=chat_id,
            criado_em=agora,
            resolvido_em=None,
        )
        sessao = Sessao()
        try:
            sessao.add(pedido)
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return pedido

    def buscar_por_id(self, pedido_id: uuid.UUID) -> PedidoAprovacao | None:
        sessao = Sessao()
        return sessao.get(PedidoAprovacao, pedido_id)

    def estado(self, pedido_id: uuid.UUID) -> str | None:
        sessao = Sessao()
        try:
            consulta = select(PedidoAprovacao.estado).where(PedidoAprovacao.id == pedido_id)
            return sessao.scalar(consulta)
        finally:
            sessao.close()

    def resolver(self, pedido_id: uuid.UUID, decisao: str) -> bool:
        agora = datetime.now(tz=timezone.utc)
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                update(PedidoAprovacao)
                .where(
                    PedidoAprovacao.id == pedido_id,
                    PedidoAprovacao.estado == "pendente",
                )
                .values(estado=decisao, resolvido_em=agora)
            )
            resolvidas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return resolvidas > 0

    def resolver_pendentes_do_stream(
        self, chat_id: uuid.UUID, estado_final: str = "recusado"
    ) -> int:
        agora = datetime.now(tz=timezone.utc)
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                update(PedidoAprovacao)
                .where(
                    PedidoAprovacao.chat_id == chat_id,
                    PedidoAprovacao.estado == "pendente",
                )
                .values(estado=estado_final, resolvido_em=agora)
            )
            resolvidas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return resolvidas
