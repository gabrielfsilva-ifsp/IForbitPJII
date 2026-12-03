import logging
import uuid
from datetime import datetime, timezone

from api.repositories.uso_ia_repo import UsoIARepo
from api.utils.excecoes import LimiteExcedidoError

logger = logging.getLogger(__name__)


class UsoIAServico:
    def __init__(self, repo: UsoIARepo | None = None) -> None:
        self._repo = repo if repo is not None else UsoIARepo()

    def inicio_dia_utc(self) -> datetime:
        return datetime.now(timezone.utc).replace(
            hour=0, minute=0, second=0, microsecond=0
        )

    def verificar_limite_diario(
        self,
        usuario_id: str,
        tipo_uso: str,
        limite_max: int,
        nome_recurso: str,
    ) -> None:
        uso_hoje = self._repo.contar_uso_hoje(
            uuid.UUID(str(usuario_id)),
            tipo_uso,
            self.inicio_dia_utc(),
        )
        if uso_hoje >= limite_max:
            logger.warning(
                "Limite de IA atingido para usuário %s: %s", usuario_id, tipo_uso
            )
            raise LimiteExcedidoError(
                f"Você atingiu o limite diário de {limite_max} {nome_recurso} "
                "para este recurso. Tente novamente amanhã!"
            )

    def registrar_uso(self, usuario_id: str, tipo_uso: str) -> None:
        self._repo.registrar_uso(uuid.UUID(str(usuario_id)), tipo_uso)
