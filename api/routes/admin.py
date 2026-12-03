import uuid

from flask import Blueprint, g, request

from api.seguranca import admin_obrigatorio, extrair_usuario_sessao
from api.services.admin_servico import LIMITE_PAINEL, AdminServico
from api.services.limites_ia_servico import LimitesIAServico

admin_bp = Blueprint("api_admin", __name__, url_prefix="/api/admin")

_admin_servico = AdminServico()
_limites_ia_servico = LimitesIAServico()

LIMITE_MAXIMO_QUERY = 50


@admin_bp.before_request
def antes_de_cada_request():
    extrair_usuario_sessao()


def _limite_do_query() -> int:
    bruto = request.args.get("limite")
    try:
        limite = int(bruto)
    except (TypeError, ValueError):
        return LIMITE_PAINEL
    return max(1, min(limite, LIMITE_MAXIMO_QUERY))

@admin_bp.route("/usuarios", methods=["GET"])
@admin_obrigatorio
def listar_usuarios():
    return (
        _admin_servico.listar_usuarios(
            g.usuario["id"],
            busca=request.args.get("busca"),
            cursor=request.args.get("cursor"),
            limite=_limite_do_query(),
        ),
        200,
    )


@admin_bp.route("/projetos", methods=["GET"])
@admin_obrigatorio
def listar_projetos():
    return (
        _admin_servico.listar_projetos(
            g.usuario["id"],
            cursor=request.args.get("cursor"),
            limite=_limite_do_query(),
        ),
        200,
    )


@admin_bp.route("/usuarios/<uuid:usuario_id>/banir", methods=["POST"])
@admin_obrigatorio
def banir(usuario_id: uuid.UUID):
    return _admin_servico.banir(g.usuario["id"], str(usuario_id)), 200


@admin_bp.route("/usuarios/<uuid:usuario_id>/desbanir", methods=["POST"])
@admin_obrigatorio
def desbanir(usuario_id: uuid.UUID):
    return _admin_servico.desbanir(g.usuario["id"], str(usuario_id)), 200


@admin_bp.route("/projetos/<uuid:projeto_id>", methods=["DELETE"])
@admin_obrigatorio
def excluir_projeto(projeto_id: uuid.UUID):
    corpo = request.get_json(silent=True) or {}
    return (
        _admin_servico.excluir_projeto(
            g.usuario["id"], str(projeto_id), corpo.get("justificativa")
        ),
        200,
    )


@admin_bp.route("/limites-ia", methods=["GET"])
@admin_obrigatorio
def listar_limites_ia():
    return (
        {"limites": _limites_ia_servico.listar_todos()},
        200,
    )


@admin_bp.route("/limites-ia", methods=["PUT"])
@admin_obrigatorio
def atualizar_limites_ia():
    corpo = request.get_json(silent=True) or {}
    tipos_validos = (
        "doc_geracao",
        "diario_escrita",
        "diario_avaliacao",
        "tarefa_pedidos",
    )
    atualizacoes = []
    for tipo in tipos_validos:
        bruto = corpo.get(tipo)
        if bruto is None:
            continue
        try:
            limite = int(bruto)
        except (TypeError, ValueError):
            from api.erros import ValidacaoError

            raise ValidacaoError(
                f"O limite de '{tipo}' deve ser um inteiro positivo."
            )
        if limite <= 0:
            from api.erros import ValidacaoError

            raise ValidacaoError(
                f"O limite de '{tipo}' deve ser um inteiro positivo."
            )
        atualizacoes.append((tipo, limite))
    for tipo, limite in atualizacoes:
        _limites_ia_servico.atualizar_cap(tipo, limite)
    return {"sucesso": True}, 200
