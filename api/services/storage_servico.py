import logging
import time

from api.services import storage_local
from api.utils.excecoes import IFOrbitError

logger = logging.getLogger(__name__)

MIMES_AVATARES = {"image/jpeg", "image/png", "image/webp"}

TAMANHO_MAX_AVATAR = 2 * 1024 * 1024


class ArmazenamentoError(IFOrbitError):
    def __init__(self, mensagem: str = "Erro ao fazer upload. Tente novamente."):
        super().__init__(mensagem, tipo="error")


def upload_avatar(dados: bytes, usuario_id: str) -> str:
    try:
        storage_local.salvar_arquivo(usuario_id, "avatares", "avatar.jpg", dados)
    except Exception as err:
        logger.error("[storage] falha na gravação local de %s/avatares", usuario_id)
        raise ArmazenamentoError(
            f"Falha ao gravar avatar de {usuario_id} no storage local"
        ) from err
    return f"/api/arquivos/{usuario_id}/avatares/avatar.jpg?v={int(time.time())}"
