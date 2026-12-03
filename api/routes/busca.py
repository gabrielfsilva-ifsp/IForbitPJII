import logging

from flask import Blueprint, request

from api.extensoes import limiter
from api.seguranca import extrair_usuario_sessao, login_obrigatorio
from api.services.busca_servico import LIMITE_BUSCA, BuscaServico

logger = logging.getLogger(__name__)

busca_bp = Blueprint("api_busca", __name__, url_prefix="/api/busca")

_busca_servico = BuscaServico()

LIMITE_MAXIMO_QUERY = 50


@busca_bp.before_request
def antes_de_cada_request():
    extrair_usuario_sessao()


def _limite_do_query() -> int:
    bruto = request.args.get("limite")
    try:
        limite = int(bruto)
    except (TypeError, ValueError):
        return LIMITE_BUSCA
    return max(1, min(limite, LIMITE_MAXIMO_QUERY))


@busca_bp.route("", methods=["GET"])
@busca_bp.route("/", methods=["GET"])
@limiter.limit("60 per minute")
@login_obrigatorio
def buscar():
    termo = request.args.get("q", "")
    resultados = _busca_servico.buscar_projetos(termo, limite=_limite_do_query())

    return {"resultados": resultados}, 200
