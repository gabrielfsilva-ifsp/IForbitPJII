import logging
import uuid

from flask import Blueprint, g, request

from api.erros import ConflitoConcorrenteError, ValidacaoError
from api.extensoes import limiter
from api.seguranca import extrair_usuario_sessao, login_obrigatorio
from api.services.tarefa_servico import TarefaServico

logger = logging.getLogger(__name__)


def _converter_responsaveis(bruto):
    if bruto is None:
        return None
    if not isinstance(bruto, list):
        raise ValidacaoError(
            "O campo 'responsaveis' deve ser uma lista de ids de membros."
        )
    ids: list[uuid.UUID] = []
    for item in bruto:
        if not isinstance(item, str):
            raise ValidacaoError(
                "Cada responsável deve ser um id de membro (uuid em texto)."
            )
        try:
            ids.append(uuid.UUID(item))
        except ValueError as err:
            raise ValidacaoError(
                "Um dos responsáveis informados não é um id válido."
            ) from err
    return ids


tarefas_bp = Blueprint(
    "api_tarefas", __name__, url_prefix="/api/projetos/<uuid:projeto_id>/tarefas"
)

_tarefa_servico = TarefaServico()


@tarefas_bp.before_request
def antes_de_cada_request():
    extrair_usuario_sessao()


@tarefas_bp.route("", methods=["GET"])
@limiter.limit("30 per minute")
@login_obrigatorio
def listar_tarefas(projeto_id):
    usuario_id = g.usuario["id"]
    try:
        resultado = _tarefa_servico.listar_tarefas(
            usuario_id=usuario_id, projeto_id=str(projeto_id)
        )
    except ValidacaoError:
        raise
    return resultado, 200


@tarefas_bp.route("", methods=["POST"])
@limiter.limit("30 per minute")
@login_obrigatorio
def criar_tarefa(projeto_id):
    usuario_id = g.usuario["id"]
    documento = request.get_json(silent=True) or {}
    try:
        tarefa = _tarefa_servico.criar_tarefa(
            usuario_id=usuario_id,
            projeto_id=str(projeto_id),
            titulo=documento.get("titulo") or "",
            descricao=documento.get("descricao") or None,
            coluna=documento.get("coluna") or "to_do",
            prioridade=documento.get("prioridade"),
            prazo=documento.get("prazo") or None,
            historia_id=documento.get("historia_id") or None,
            responsaveis=_converter_responsaveis(documento.get("responsaveis"))
            or [],
            autor_nome=g.usuario.get("nome"),
        )
    except ValidacaoError:
        raise
    return {"sucesso": True, "tarefa": tarefa}, 201


@tarefas_bp.route("/<uuid:tarefa_id>", methods=["PUT"])
@limiter.limit("30 per minute")
@login_obrigatorio
def atualizar_tarefa(projeto_id, tarefa_id):
    usuario_id = g.usuario["id"]
    documento = request.get_json(silent=True) or {}
    campos = {
        k: documento.get(k)
        for k in ("titulo", "descricao", "coluna", "prioridade", "prazo", "historia_id")
        if k in documento
    }
    responsaveis = None
    if "responsaveis" in documento:
        responsaveis = _converter_responsaveis(
            documento.get("responsaveis") or []
        )
    try:
        resultado = _tarefa_servico.atualizar_tarefa(
            usuario_id=usuario_id,
            projeto_id=str(projeto_id),
            tarefa_id=str(tarefa_id),
            campos=campos,
            responsaveis=responsaveis,
            atualizado_em_token=documento.get("atualizado_em"),
            autor_nome=g.usuario.get("nome"),
        )
    except ConflitoConcorrenteError as exc:
        return (
            {
                "erro": exc.mensagem,
                "codigo": "CONFLITO",
                "tarefa": exc.estado,
            },
            409,
        )
    except ValidacaoError:
        raise
    return {"sucesso": True, "tarefa": resultado}, 200


@tarefas_bp.route("/<uuid:tarefa_id>/coluna", methods=["POST"])
@limiter.limit("30 per minute")
@login_obrigatorio
def mover_tarefa(projeto_id, tarefa_id):
    usuario_id = g.usuario["id"]
    documento = request.get_json(silent=True) or {}
    coluna = documento.get("coluna")
    try:
        resultado = _tarefa_servico.mover_tarefa(
            usuario_id=usuario_id,
            projeto_id=str(projeto_id),
            tarefa_id=str(tarefa_id),
            coluna=coluna,
            autor_nome=g.usuario.get("nome"),
        )
    except ValidacaoError:
        raise
    return {"sucesso": True, "tarefa": resultado}, 200


@tarefas_bp.route("/<uuid:tarefa_id>", methods=["DELETE"])
@limiter.limit("30 per minute")
@login_obrigatorio
def deletar_tarefa(projeto_id, tarefa_id):
    usuario_id = g.usuario["id"]
    try:
        resultado = _tarefa_servico.apagar_tarefa(
            usuario_id=usuario_id,
            projeto_id=str(projeto_id),
            tarefa_id=str(tarefa_id),
            autor_nome=g.usuario.get("nome"),
        )
    except ValidacaoError:
        raise
    return resultado, 200


@tarefas_bp.route("/membros", methods=["GET"])
@limiter.limit("30 per minute")
@login_obrigatorio
def listar_membros(projeto_id):
    usuario_id = g.usuario["id"]
    try:
        resultado = _tarefa_servico.listar_membros_aceitos(
            usuario_id=usuario_id, projeto_id=str(projeto_id)
        )
    except ValidacaoError:
        raise
    return resultado, 200
