import logging

from flask import Blueprint, g, request

from api.erros import ValidacaoError
from api.extensoes import limiter
from api.seguranca import extrair_usuario_sessao, login_obrigatorio
from api.services.perfil_servico import PerfilServico
from api.utils.excecoes import AcessoNegadoError

logger = logging.getLogger(__name__)

perfil_bp = Blueprint("api_perfil", __name__, url_prefix="/api/perfil")

_perfil_servico = PerfilServico()


@perfil_bp.before_request
def antes_de_cada_request():
    extrair_usuario_sessao()


def _ler_json() -> dict:
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict):
        raise ValidacaoError("Corpo JSON obrigatório.")
    return dados


@perfil_bp.route("", methods=["GET"])
@perfil_bp.route("/", methods=["GET"])
@login_obrigatorio
def ver_proprio():
    perfil = _perfil_servico.obter_perfil_proprio(g.usuario["id"])
    return {"perfil": perfil}, 200


@perfil_bp.route("/<usuario_id>", methods=["GET"])
@login_obrigatorio
def ver_por_id(usuario_id: str):
    if str(usuario_id) != g.usuario["id"]:
        raise AcessoNegadoError("Você só pode ver o seu próprio perfil.")
    perfil = _perfil_servico.obter_perfil_proprio(g.usuario["id"])
    return {"perfil": perfil}, 200


@perfil_bp.route("", methods=["PUT"])
@perfil_bp.route("/", methods=["PUT"])
@login_obrigatorio
def editar_proprio():
    dados = _ler_json()
    nome = dados.get("nome")
    bio = dados.get("bio")
    if not isinstance(nome, str):
        raise ValidacaoError("O nome é obrigatório.")
    if bio is None:
        bio = ""
    if not isinstance(bio, str):
        raise ValidacaoError("Dados inválidos.")
    _perfil_servico.atualizar_perfil(g.usuario["id"], nome, bio)
    return {"sucesso": True}, 200


@perfil_bp.route("/foto", methods=["POST"])
@limiter.limit("10 per minute")
@login_obrigatorio
def upload_foto():
    arquivo = request.files.get("foto")
    resultado = _perfil_servico.processar_e_salvar_foto(g.usuario["id"], arquivo)
    return resultado, 200
