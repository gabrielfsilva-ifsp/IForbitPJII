import logging

from api.repositories.limites_ia_repo import LimitesIARepo
from api.services.uso_ia_servico import UsoIAServico
from api.utils.excecoes import ErroInternoIAError

logger = logging.getLogger(__name__)


class LimitesIAServico:
    def __init__(
        self,
        repo: LimitesIARepo | None = None,
        uso_servico: UsoIAServico | None = None,
    ) -> None:
        self._repo = repo if repo is not None else LimitesIARepo()
        self._uso_servico = (
            uso_servico if uso_servico is not None else UsoIAServico()
        )

    def verificar(self, usuario_id: str, tipo_uso: str, nome_recurso: str) -> None:
        limite_max = self._repo.ler_cap(tipo_uso)
        if limite_max is None:
            logger.error(
                "Cap ausente para tipo_uso=%s — tipo não semeado em limites_ia.",
                tipo_uso,
            )
            raise ErroInternoIAError(
                f"Cap de IA não configurado para o recurso '{tipo_uso}'. "
                "Contate o administrador."
            )
        self._uso_servico.verificar_limite_diario(
            usuario_id, tipo_uso, limite_max, nome_recurso
        )

    def atualizar_cap(self, tipo_uso: str, limite_max: int) -> int:
        return self._repo.atualizar_cap(tipo_uso, limite_max)

    def listar_todos(self) -> list:
        return self._repo.listar_todos()
