import logging

from flask import Blueprint, g, request

from api.seguranca import extrair_usuario_sessao, login_obrigatorio
from api.services.chat_servico import LIMITE_PAGINA_MENSAGENS, ChatServico

logger = logging.getLogger(__name__)

chats_bp = Blueprint("api_chats", __name__, url_prefix="/api/chats")

_chat_servico = ChatServico()

LIMITE_MAXIMO_QUERY = 50


@chats_bp.before_request
def antes_de_cada_request():
    extrair_usuario_sessao()


def _limite_do_query() -> int:
    bruto = request.args.get("limite")
    try:
        limite = int(bruto)
    except (TypeError, ValueError):
        return LIMITE_PAGINA_MENSAGENS
    return max(1, min(limite, LIMITE_MAXIMO_QUERY))


@chats_bp.route("", methods=["GET"])
@chats_bp.route("/", methods=["GET"])
@login_obrigatorio
def listar_conversas():
    return _chat_servico.listar_conversas(g.usuario["id"]), 200


@chats_bp.route("/<uuid:projeto_id>/mensagens", methods=["GET"])
@login_obrigatorio
def listar_mensagens(projeto_id):
    return (
        _chat_servico.listar_mensagens(
            g.usuario["id"],
            projeto_id,
            cursor=request.args.get("cursor"),
            limite=_limite_do_query(),
        ),
        200,
    )


@chats_bp.route("/<uuid:projeto_id>/mensagens", methods=["POST"])
@login_obrigatorio
def enviar_mensagem(projeto_id):
    corpo = request.get_json(silent=True) or {}
    return (
        _chat_servico.enviar_mensagem(
            g.usuario["id"], projeto_id, corpo.get("conteudo")
        ),
        201,
    )
