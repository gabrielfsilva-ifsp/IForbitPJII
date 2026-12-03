import logging

from flask import Blueprint, g, request

from api.seguranca import extrair_usuario_sessao, login_obrigatorio
from api.services.projeto_servico import ProjetoServico

logger = logging.getLogger(__name__)

projetos_bp = Blueprint(
    "api_projetos", __name__, url_prefix="/api/projetos"
)

_projeto_servico = ProjetoServico()


@projetos_bp.before_request
def antes_de_cada_request():
    extrair_usuario_sessao()


@projetos_bp.route("", methods=["GET"])
@projetos_bp.route("/", methods=["GET"])
@login_obrigatorio
def listar():
    return _projeto_servico.listar_meus_projetos(g.usuario["id"]), 200


@projetos_bp.route("", methods=["POST"])
@projetos_bp.route("/", methods=["POST"])
@login_obrigatorio
def criar():
    dados = request.get_json(silent=True) or {}
    return _projeto_servico.criar_projeto(g.usuario["id"], dados), 201


@projetos_bp.route("/<uuid:projeto_id>", methods=["GET"])
@login_obrigatorio
def obter(projeto_id):
    return (
        _projeto_servico.obter_projeto(g.usuario["id"], str(projeto_id)),
        200,
    )


@projetos_bp.route("/<uuid:projeto_id>", methods=["PUT"])
@login_obrigatorio
def atualizar(projeto_id):
    dados = request.get_json(silent=True) or {}
    return (
        _projeto_servico.atualizar_projeto(
            g.usuario["id"], str(projeto_id), dados
        ),
        200,
    )


@projetos_bp.route("/<uuid:projeto_id>", methods=["DELETE"])
@login_obrigatorio
def deletar(projeto_id):
    return (
        _projeto_servico.deletar_projeto(g.usuario["id"], str(projeto_id)),
        200,
    )


@projetos_bp.route("/<uuid:projeto_id>/sair", methods=["POST"])
@login_obrigatorio
def sair(projeto_id):
    return (
        _projeto_servico.sair_do_projeto(g.usuario["id"], str(projeto_id)),
        200,
    )


@projetos_bp.route(
    "/<uuid:projeto_id>/participantes/<uuid:usuario_id>", methods=["DELETE"]
)
@login_obrigatorio
def remover_participante(projeto_id, usuario_id):
    return (
        _projeto_servico.remover_participante(
            g.usuario["id"], str(projeto_id), str(usuario_id)
        ),
        200,
    )
