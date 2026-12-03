import logging

from flask import Blueprint, g

from api.extensoes import limiter
from api.seguranca import extrair_usuario_sessao, login_obrigatorio
from api.services.convite_servico import ConviteServico

logger = logging.getLogger(__name__)

convite_bp = Blueprint("api_convite", __name__)

_convite_servico = ConviteServico()


@convite_bp.before_request
def antes_de_cada_request():
    extrair_usuario_sessao()


@convite_bp.route("/api/projetos/<uuid:projeto_id>/convites", methods=["POST"])
@login_obrigatorio
def gerar_convite(projeto_id):
    return _convite_servico.gerar_convite(g.usuario["id"], str(projeto_id)), 201


@convite_bp.route("/api/projetos/<uuid:projeto_id>/convites", methods=["GET"])
@login_obrigatorio
def listar_convites(projeto_id):
    return _convite_servico.listar_convites(g.usuario["id"], str(projeto_id)), 200


@convite_bp.route(
    "/api/projetos/<uuid:projeto_id>/convites/<uuid:convite_id>",
    methods=["DELETE"],
)
@login_obrigatorio
def revogar_convite(projeto_id, convite_id):
    return (
        _convite_servico.revogar_convite(
            g.usuario["id"], str(projeto_id), str(convite_id)
        ),
        200,
    )


@convite_bp.route("/api/convite/<token>", methods=["GET"])
@limiter.limit("10 per minute")
@login_obrigatorio
def preview_convite(token):
    return _convite_servico.preview_convite(g.usuario["id"], token), 200


@convite_bp.route("/api/convite/<token>/entrar", methods=["POST"])
@limiter.limit("10 per minute")
@login_obrigatorio
def entrar_no_projeto(token):
    return _convite_servico.entrar_no_projeto(g.usuario["id"], token), 200
