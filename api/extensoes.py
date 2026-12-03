from flask import request
from flask_limiter import Limiter
from flask_wtf.csrf import CSRFProtect

from api import configuracoes as config


def _chave_limitador() -> str:
    remote_addr = request.remote_addr or ""
    if not config.PROXY_TRUSTED_IPS or remote_addr not in config.PROXY_TRUSTED_IPS:
        return remote_addr

    hops = [
        hop.strip()
        for hop in request.headers.get("X-Forwarded-For", "").split(",")
        if hop.strip()
    ]
    for hop in reversed(hops):
        if hop not in config.PROXY_TRUSTED_IPS:
            return hop
    return remote_addr


csrf = CSRFProtect()
limiter = Limiter(
    key_func=_chave_limitador,
    default_limits=[config.RATE_LIMIT_GERAL],
    storage_uri=config.REDIS_URL,
)

__all__ = ["csrf", "limiter"]
