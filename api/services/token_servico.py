import logging
import uuid
from datetime import datetime, timezone

from itsdangerous import (
    BadData,
    SignatureExpired,
    URLSafeTimedSerializer,
)

from api.configuracoes import (
    FLASK_SECRET_KEY,
    TTL_TOKEN_CONFIRMACAO_SEGUNDOS,
    TTL_TOKEN_RESET_SEGUNDOS,
)
from api.erros import TokenExpiradoError, TokenInvalidoError

logger = logging.getLogger(__name__)

_PROPOSITO_CONFIRMACAO = "confirmacao_email"
_PROPOSITO_RESET = "reset_senha"

_serializer = URLSafeTimedSerializer(FLASK_SECRET_KEY, salt="if-orbit-auth")


def _gerar_token(usuario_id: uuid.UUID, proposito: str) -> str:
    payload = {
        "usuario_id": str(usuario_id),
        "emitido_em": datetime.now(timezone.utc).isoformat(),
        "proposito": proposito,
    }
    return _serializer.dumps(payload)


def gerar_token_confirmacao(usuario_id: uuid.UUID) -> str:
    return _gerar_token(usuario_id, _PROPOSITO_CONFIRMACAO)


def gerar_token_reset(usuario_id: uuid.UUID) -> str:
    return _gerar_token(usuario_id, _PROPOSITO_RESET)


def _validar_token(token: str, proposito: str, ttl: int) -> dict:
    try:
        payload = _serializer.loads(token, max_age=ttl)
    except SignatureExpired as exc:
        logger.info("Token de %s expirado (TTL %ds).", proposito, ttl)
        raise TokenExpiradoError() from exc
    except BadData as exc:
        logger.info("Token de %s rejeitado: assinatura ou formato inválidos.", proposito)
        raise TokenInvalidoError() from exc

    if payload.get("proposito") != proposito:
        logger.info("Token com propósito errado no validador de %s.", proposito)
        raise TokenInvalidoError()

    return {
        "usuario_id": uuid.UUID(payload["usuario_id"]),
        "emitido_em": datetime.fromisoformat(payload["emitido_em"]),
        "proposito": payload["proposito"],
    }


def validar_token_confirmacao(
    token: str, ttl: int = TTL_TOKEN_CONFIRMACAO_SEGUNDOS
) -> dict:
    return _validar_token(token, _PROPOSITO_CONFIRMACAO, ttl)


def validar_token_reset(token: str, ttl: int = TTL_TOKEN_RESET_SEGUNDOS) -> dict:
    return _validar_token(token, _PROPOSITO_RESET, ttl)


def emitido_em_aceito(emitido_em: datetime, referencia: datetime | None) -> bool:
    if referencia is None:
        return True
    return emitido_em >= referencia
