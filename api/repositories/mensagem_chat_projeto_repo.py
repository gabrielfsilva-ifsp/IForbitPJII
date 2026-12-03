import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select, tuple_

from api.banco import Sessao
from api.models.mensagem_chat_projeto import MensagemChatProjeto
from api.models.participante import ParticipanteProjeto

logger = logging.getLogger(__name__)

_MARCADOR_MINIMO = datetime(1000, 1, 1, tzinfo=timezone.utc)

LIMITE_PAGINA = 50


class MensagemChatProjetoRepo:
    def inserir(self, mensagem: MensagemChatProjeto) -> MensagemChatProjeto:
        if mensagem.id is None:
            mensagem.id = uuid.uuid4()
        if mensagem.criado_em is None:
            mensagem.criado_em = datetime.now(tz=timezone.utc)
        sessao = Sessao()
        try:
            sessao.add(mensagem)
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return mensagem

    def listar_keyset(
        self,
        projeto_id: uuid.UUID,
        cursor: tuple[datetime, uuid.UUID] | None = None,
        limite: int = LIMITE_PAGINA,
    ) -> list[MensagemChatProjeto]:
        sessao = Sessao()
        consulta = select(MensagemChatProjeto).where(
            MensagemChatProjeto.projeto_id == projeto_id,
        )
        if cursor is not None:
            consulta = consulta.where(
                tuple_(MensagemChatProjeto.criado_em, MensagemChatProjeto.id)
                > cursor
            )
        consulta = consulta.order_by(
            MensagemChatProjeto.criado_em.asc(), MensagemChatProjeto.id.asc()
        ).limit(limite)
        return list(sessao.scalars(consulta))

    def contar_nao_lidas(
        self, projeto_id: uuid.UUID, usuario_id: uuid.UUID
    ) -> int:
        ultimo_visto = (
            select(ParticipanteProjeto.ultimo_visto_em)
            .where(
                ParticipanteProjeto.projeto_id == projeto_id,
                ParticipanteProjeto.usuario_id == usuario_id,
            )
            .scalar_subquery()
        )
        sessao = Sessao()
        consulta = (
            select(func.count())
            .select_from(MensagemChatProjeto)
            .where(
                MensagemChatProjeto.projeto_id == projeto_id,
                MensagemChatProjeto.criado_em
                > func.coalesce(ultimo_visto, _MARCADOR_MINIMO),
                MensagemChatProjeto.remetente_id != usuario_id,
            )
        )
        return int(sessao.scalar(consulta) or 0)

    def buscar_ultima(
        self, projeto_id: uuid.UUID
    ) -> MensagemChatProjeto | None:
        sessao = Sessao()
        consulta = (
            select(MensagemChatProjeto)
            .where(MensagemChatProjeto.projeto_id == projeto_id)
            .order_by(
                MensagemChatProjeto.criado_em.desc(),
                MensagemChatProjeto.id.desc(),
            )
            .limit(1)
        )
        return sessao.scalar(consulta)
