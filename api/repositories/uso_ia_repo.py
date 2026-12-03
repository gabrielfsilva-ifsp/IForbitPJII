import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select

from api.banco import Sessao
from api.models.luna import UsoDiarioIA

logger = logging.getLogger(__name__)


class UsoIARepo:
    def contar_uso_hoje(
        self, usuario_id: uuid.UUID, tipo_uso: str, inicio_dia: datetime
    ) -> int:
        sessao = Sessao()
        consulta = (
            select(func.count())
            .select_from(UsoDiarioIA)
            .where(
                UsoDiarioIA.usuario_id == usuario_id,
                UsoDiarioIA.tipo_uso == tipo_uso,
                UsoDiarioIA.criado_em >= inicio_dia,
            )
        )
        return int(sessao.scalar(consulta) or 0)

    def registrar_uso(self, usuario_id: uuid.UUID, tipo_uso: str) -> UsoDiarioIA:
        registro = UsoDiarioIA(
            id=uuid.uuid4(),
            usuario_id=usuario_id,
            tipo_uso=tipo_uso,
            criado_em=datetime.now(tz=timezone.utc),
        )
        sessao = Sessao()
        try:
            sessao.add(registro)
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return registro
