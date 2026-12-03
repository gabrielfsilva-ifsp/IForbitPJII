import logging
import uuid

from flask import Blueprint, Response, g, request

from api.configuracoes import RATE_LIMIT_IA
from api.erros import ValidacaoError
from api.extensoes import limiter
from api.seguranca import login_obrigatorio
from api.services.modelagem_servico import ModelagemServico
from api.utils.excecoes import LimiteExcedidoError

logger = logging.getLogger(__name__)

modelagem_bp = Blueprint("api_modelagem", __name__)

_servico = ModelagemServico()

_DIALETOS = ("mysql", "postgres")

def _projeto_id() -> str:
    bruto = request.view_args.get("projeto_id", "")
    try:
        uuid.UUID(str(bruto))
    except (ValueError, AttributeError, TypeError):
        raise ValidacaoError("Projeto inválido.") from None
    return str(bruto)

def _corpo_json() -> dict:
    corpo = request.get_json(silent=True)
    if not isinstance(corpo, dict):
        raise ValidacaoError("Requisição inválida — envie um objeto JSON.")
    return corpo

@modelagem_bp.route(
    "/api/projetos/<projeto_id>/modelagem", methods=["GET"]
)
@login_obrigatorio
def listar_modelos(projeto_id):
    _ = _projeto_id()
    modelos = _servico.listar(
        str(g.usuario["id"]), projeto_id
    )
    return {"modelos": modelos}

@modelagem_bp.route(
    "/api/projetos/<projeto_id>/modelagem", methods=["POST"]
)
@login_obrigatorio
def criar_modelo(projeto_id):
    _ = _projeto_id()
    corpo = _corpo_json()
    modelo = _servico.criar(
        str(g.usuario["id"]),
        projeto_id,
        str(corpo.get("nome") or ""),
        corpo.get("conteudo") if isinstance(corpo.get("conteudo"), dict) else {},
    )
    return {"modelo": modelo}, 201

@modelagem_bp.route(
    "/api/projetos/<projeto_id>/modelagem/<modelo_id>", methods=["GET"]
)
@login_obrigatorio
def detalhe_modelo(projeto_id, modelo_id):
    _ = _projeto_id()
    _ = modelo_id
    modelo = _servico.buscar(
        str(g.usuario["id"]),
        projeto_id,
        request.view_args.get("modelo_id", ""),
    )
    return {"modelo": modelo}

@modelagem_bp.route(
    "/api/projetos/<projeto_id>/modelagem/<modelo_id>", methods=["PUT"]
)
@login_obrigatorio
def salvar_modelo(projeto_id, modelo_id):
    _ = _projeto_id()
    _ = modelo_id
    corpo = _corpo_json()
    conteudo = corpo.get("conteudo")
    modelo = _servico.salvar(
        str(g.usuario["id"]),
        projeto_id,
        request.view_args.get("modelo_id", ""),
        str(corpo["nome"]) if corpo.get("nome") is not None else None,
        conteudo if isinstance(conteudo, dict) else None,
        str(corpo["atualizado_em"]) if corpo.get("atualizado_em") else None,
    )
    return {"modelo": modelo}

@modelagem_bp.route(
    "/api/projetos/<projeto_id>/modelagem/<modelo_id>", methods=["DELETE"]
)
@login_obrigatorio
def apagar_modelo(projeto_id, modelo_id):
    _ = _projeto_id()
    _ = modelo_id
    _servico.apagar(
        str(g.usuario["id"]),
        projeto_id,
        request.view_args.get("modelo_id", ""),
    )
    return "", 204

@modelagem_bp.route(
    "/api/projetos/<projeto_id>/modelagem/<modelo_id>/mapear",
    methods=["GET"],
)
@login_obrigatorio
def perguntas_mapeamento(projeto_id, modelo_id):
    _ = _projeto_id()
    _ = modelo_id
    return _servico.perguntas_mapeamento(
        str(g.usuario["id"]),
        projeto_id,
        request.view_args.get("modelo_id", ""),
    )

@modelagem_bp.route(
    "/api/projetos/<projeto_id>/modelagem/<modelo_id>/mapear",
    methods=["POST"],
)
@login_obrigatorio
def mapear_modelo(projeto_id, modelo_id):
    _ = _projeto_id()
    _ = modelo_id
    corpo = _corpo_json()
    escolhas = corpo.get("escolhas")
    if not isinstance(escolhas, dict):
        escolhas = {}
    modelo = _servico.mapear(
        str(g.usuario["id"]),
        projeto_id,
        request.view_args.get("modelo_id", ""),
        escolhas,
        str(corpo["nome"]) if corpo.get("nome") else None,
    )
    return {"modelo": modelo}, 201

@modelagem_bp.route(
    "/api/projetos/<projeto_id>/modelagem/logicos/<modelo_id>/ddl",
    methods=["GET"],
)
@login_obrigatorio
def baixar_ddl(projeto_id, modelo_id):
    _ = _projeto_id()
    _ = modelo_id
    dialeto = (request.args.get("dialeto") or "mysql").strip().lower()
    modelo = _servico.buscar(
        str(g.usuario["id"]),
        projeto_id,
        request.view_args.get("modelo_id", ""),
    )
    if modelo["nivel"] != "logico":
        raise ValidacaoError(
            "Só modelos lógicos geram script SQL — mapeie o conceitual antes."
        )
    script = _servico.gerar_ddl(modelo["conteudo"], dialeto)
    resposta = Response(
        script,
        mimetype="application/sql; charset=utf-8",
    )
    nome = (
        (modelo.get("nome") or "modelo")
        .strip()
        .replace(" ", "_")
        or "modelo"
    )
    nome = "".join(c for c in nome if c.isalnum() or c in "-_")[:60] or "modelo"
    resposta.headers["Content-Disposition"] = (
        f'attachment; filename="{nome}_{dialeto}.sql"'
    )
    return resposta

@modelagem_bp.route(
    "/api/projetos/<projeto_id>/modelagem/gerar-ia",
    methods=["POST"],
)
@limiter.limit(RATE_LIMIT_IA)
@login_obrigatorio
def gerar_modelo_ia(projeto_id):
    _ = _projeto_id()
    corpo = _corpo_json()
    try:
        proposta = _servico.gerar_proposta_ia(
            str(g.usuario["id"]),
            projeto_id,
            str(corpo.get("pedido") or ""),
            str(corpo["modelo"]) if corpo.get("modelo") else None,
            str(corpo["nivel"]) if corpo.get("nivel") else None,
        )
    except LimiteExcedidoError as erro:
        return {"erro": erro.mensagem, "codigo": "CONFLITO"}, 429
    return proposta
