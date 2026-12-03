import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError

from api.banco import Sessao
from api.models.participante import ParticipanteProjeto

logger = logging.getLogger(__name__)


class ParticipanteRepo:
    def inserir(
        self,
        projeto_id: uuid.UUID,
        usuario_id: uuid.UUID,
        status_convite: str = "aceito",
        data_entrada: datetime | None = None,
    ) -> ParticipanteProjeto:
        participante = ParticipanteProjeto(
            id=uuid.uuid4(),
            projeto_id=projeto_id,
            usuario_id=usuario_id,
            status_convite=status_convite,
            data_entrada=data_entrada or datetime.now(tz=timezone.utc),
        )
        sessao = Sessao()
        try:
            sessao.add(participante)
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return participante

    def buscar_por_projeto_e_usuario(
        self, projeto_id: uuid.UUID, usuario_id: uuid.UUID
    ) -> ParticipanteProjeto | None:
        sessao = Sessao()
        consulta = select(ParticipanteProjeto).where(
            ParticipanteProjeto.projeto_id == projeto_id,
            ParticipanteProjeto.usuario_id == usuario_id,
        )
        return sessao.scalar(consulta)

    def listar_por_projeto(
        self, projeto_id: uuid.UUID
    ) -> list[ParticipanteProjeto]:
        sessao = Sessao()
        consulta = select(ParticipanteProjeto).where(
            ParticipanteProjeto.projeto_id == projeto_id
        )
        return list(sessao.scalars(consulta))

    def contar_aceitos(self, projeto_id: uuid.UUID) -> int:
        sessao = Sessao()
        consulta = (
            select(func.count())
            .select_from(ParticipanteProjeto)
            .where(
                ParticipanteProjeto.projeto_id == projeto_id,
                ParticipanteProjeto.status_convite == "aceito",
            )
        )
        return int(sessao.scalar(consulta) or 0)

    def deletar(
        self, projeto_id: uuid.UUID, usuario_id: uuid.UUID
    ) -> bool:
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                delete(ParticipanteProjeto).where(
                    ParticipanteProjeto.projeto_id == projeto_id,
                    ParticipanteProjeto.usuario_id == usuario_id,
                )
            )
            removidas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return removidas > 0

    def marcar_ultimo_visto(
        self, projeto_id: uuid.UUID, usuario_id: uuid.UUID
    ) -> bool:
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                update(ParticipanteProjeto)
                .where(
                    ParticipanteProjeto.projeto_id == projeto_id,
                    ParticipanteProjeto.usuario_id == usuario_id,
                )
                .values(ultimo_visto_em=datetime.now(tz=timezone.utc))
            )
            marcadas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return marcadas > 0

    def ativar(self, projeto_id: uuid.UUID, usuario_id: uuid.UUID) -> bool:
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                update(ParticipanteProjeto)
                .where(
                    ParticipanteProjeto.projeto_id == projeto_id,
                    ParticipanteProjeto.usuario_id == usuario_id,
                    ParticipanteProjeto.status_convite.is_distinct_from(
                        "aceito"
                    ),
                )
                .values(
                    status_convite="aceito",
                    data_entrada=datetime.now(tz=timezone.utc),
                )
            )
            ativadas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return ativadas > 0

    def garantir_marcador(
        self, projeto_id: uuid.UUID, usuario_id: uuid.UUID
    ) -> bool:
        if self.marcar_ultimo_visto(projeto_id, usuario_id):
            return True
        sessao = Sessao()
        agora = datetime.now(tz=timezone.utc)
        try:
            sessao.add(
                ParticipanteProjeto(
                    id=uuid.uuid4(),
                    projeto_id=projeto_id,
                    usuario_id=usuario_id,
                    status_convite="lider",
                    data_entrada=agora,
                    ultimo_visto_em=agora,
                )
            )
            sessao.commit()
        except IntegrityError:
            sessao.rollback()
            logger.info(
                "Corrida ao criar o marcador do chat (projeto %s, usuário "
                "%s): a row já existe — carimbo adotado via UPDATE.",
                projeto_id,
                usuario_id,
            )
            return self.marcar_ultimo_visto(projeto_id, usuario_id)
        return True
