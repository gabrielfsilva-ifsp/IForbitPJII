import logging

from flask import Blueprint, g, request

from api.seguranca import extrair_usuario_sessao, login_obrigatorio
from api.services.notificacao_servico import LIMITE_DROPDOWN, NotificacaoServico

logger = logging.getLogger(__name__)

notificacoes_bp = Blueprint(
    "api_notificacoes", __name__, url_prefix="/api/notificacoes"
)

_notificacao_servico = NotificacaoServico()

LIMITE_MAXIMO_QUERY = 50


@notificacoes_bp.before_request
def antes_de_cada_request():
    extrair_usuario_sessao()


def _limite_do_query() -> int:
    bruto = request.args.get("limite")
    try:
        limite = int(bruto)
    except (TypeError, ValueError):
        return LIMITE_DROPDOWN
    return max(1, min(limite, LIMITE_MAXIMO_QUERY))


@notificacoes_bp.route("/contar", methods=["GET"])
@login_obrigatorio
def contar():
    return _notificacao_servico.contar(g.usuario["id"]), 200


@notificacoes_bp.route("", methods=["GET"])
@notificacoes_bp.route("/", methods=["GET"])
@login_obrigatorio
def listar_recentes():
    return (
        _notificacao_servico.listar_recentes(
            g.usuario["id"],
            limite=_limite_do_query(),
            cursor=request.args.get("cursor"),
        ),
        200,
    )


@notificacoes_bp.route("/todas", methods=["GET"])
@login_obrigatorio
def listar_todas():
    return (
        _notificacao_servico.listar_todas(
            g.usuario["id"], cursor=request.args.get("cursor")
        ),
        200,
    )


@notificacoes_bp.route("/<notificacao_id>/marcar-lida", methods=["POST"])
@login_obrigatorio
def marcar_lida(notificacao_id: str):
    return _notificacao_servico.marcar_lida(g.usuario["id"], notificacao_id), 200


@notificacoes_bp.route("/marcar-todas-lidas", methods=["POST"])
@login_obrigatorio
def marcar_todas_lidas():
    return _notificacao_servico.marcar_todas(g.usuario["id"]), 200
