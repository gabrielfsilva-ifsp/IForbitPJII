import logging
import time

from flask import Blueprint, Response, stream_with_context
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from api.banco import Sessao
from api.seguranca import admin_obrigatorio, login_obrigatorio

logger = logging.getLogger(__name__)

sistema_bp = Blueprint("api_sistema", __name__, url_prefix="/api")


@sistema_bp.get("/healthz")
def healthz():
    try:
        Sessao.execute(text("SELECT 1"))
        Sessao.commit()
    except SQLAlchemyError as exc:
        logger.error("[healthz] banco indisponível: %s", exc.__class__.__name__)
        Sessao.rollback()
        return {"erro": "Banco indisponível.", "codigo": "INTERNO"}, 503
    finally:
        Sessao.close()
    return {"status": "ok"}, 200


@sistema_bp.get("/admin/verificacao")
@login_obrigatorio
@admin_obrigatorio
def admin_verificacao():
    return {"status": "ok", "admin": True}, 200


@sistema_bp.get("/sse-probe")
def sse_probe():
    try:
        Sessao.execute(text("SELECT 1"))
        Sessao.commit()
    except SQLAlchemyError as exc:
        logger.error("[sse-probe] banco indisponível: %s", exc.__class__.__name__)
        Sessao.rollback()
        return {"erro": "Banco indisponível.", "codigo": "INTERNO"}, 503
    finally:
        Sessao.close()

    def _gerador_sse():
        yield ": ping\n\n"
        time.sleep(15)
        yield ": ping\n\n"
        time.sleep(15)

        yield 'data: {"fim": true}\n\n'

    resposta = Response(
        stream_with_context(_gerador_sse()),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
    return resposta


@sistema_bp.get("/db-lento")
def db_lento():
    try:
        Sessao.execute(text("SELECT SLEEP(:segundos)"), {"segundos": 2})
        Sessao.commit()
    except SQLAlchemyError as exc:
        logger.error("[db-lento] banco indisponível: %s", exc.__class__.__name__)
        Sessao.rollback()
        return {"erro": "Banco indisponível.", "codigo": "INTERNO"}, 503
    finally:
        Sessao.close()
    return {"ok": True}
