import base64
import logging
from datetime import datetime
from uuid import UUID

from flask import Blueprint, g, request

from api.configuracoes import RATE_LIMIT_IA
from api.erros import ValidacaoError
from api.extensoes import limiter
from api.seguranca import extrair_usuario_sessao, login_obrigatorio
from api.services.documentos_servico import (
    enviar_documento,
    gerar_documento_ia,
    gravar_documento,
    listar_por_projeto,
    remover_documento,
)
from api.utils.excecoes import AcessoNegadoError, LimiteExcedidoError

logger = logging.getLogger(__name__)

documentos_bp = Blueprint(
    "api_documentos",
    __name__,
    url_prefix="/api/projetos/<uuid:projeto_id>/documentos",
)

LIMITE_MAXIMO_QUERY = 50

LIMITE_PADRAO_DOCUMENTOS = 30


@documentos_bp.before_request
def antes_de_cada_request():
    extrair_usuario_sessao()


def _limite_do_query(padrao: int) -> int:
    bruto = request.args.get("limite")
    try:
        limite = int(bruto)
    except (TypeError, ValueError):
        return padrao
    return max(1, min(limite, LIMITE_MAXIMO_QUERY))


def _cursor_da_query():
    bruto = request.args.get("cursor")
    if not bruto:
        return None
    try:
        cru = base64.urlsafe_b64decode(
            bruto.encode("ascii") + b"=" * (-len(bruto) % 4)
        ).decode("utf-8")
        iso, id_bruto = cru.split("|", 1)
        return datetime.fromisoformat(iso), UUID(id_bruto)
    except (ValueError, UnicodeError):
        return None


@documentos_bp.route("/upload", methods=["POST"])
@limiter.limit("30 per minute")
@login_obrigatorio
def upload_documento(projeto_id):
    usuario_id = g.usuario["id"]

    arquivo = request.files.get("arquivo")
    if arquivo is None or not (arquivo.filename or "").strip():
        raise ValidacaoError("Selecione um arquivo para upload.")

    try:
        resultado = enviar_documento(
            usuario_id=usuario_id,
            projeto_id=str(projeto_id),
            arquivo=arquivo,
        )
    except ValidacaoError:
        raise
    return resultado, 201


@documentos_bp.route("/lista", methods=["GET"])
@limiter.limit("30 per minute")
@login_obrigatorio
def listar_documentos(projeto_id):
    usuario_id = g.usuario["id"]
    limite = _limite_do_query(LIMITE_PADRAO_DOCUMENTOS)
    cursor = _cursor_da_query()

    try:
        resultado = listar_por_projeto(
            projeto_id=str(projeto_id),
            usuario_id=usuario_id,
            limite=limite,
            cursor=cursor,
        )
    except ValidacaoError:
        raise
    return resultado, 200


@documentos_bp.route("/gerar-ia", methods=["POST"])
@limiter.limit(RATE_LIMIT_IA)
@login_obrigatorio
def gerar_documento_ia_route(projeto_id):
    corpo = request.get_json(silent=True)
    if not isinstance(corpo, dict):
        raise ValidacaoError("Envie tipo e pedido para gerar o documento.")
    try:
        return gerar_documento_ia(
            usuario_id=g.usuario["id"],
            projeto_id=str(projeto_id),
            tipo=str(corpo.get("tipo") or ""),
            pedido=str(corpo.get("pedido") or ""),
            modelo=str(corpo["modelo"]) if corpo.get("modelo") else None,
            nivel=str(corpo["nivel"]) if corpo.get("nivel") else None,
        ), 200
    except LimiteExcedidoError as erro:
        return {"erro": erro.mensagem, "codigo": "CONFLITO"}, 429


@documentos_bp.route("/gravar-aprovado", methods=["POST"])
@limiter.limit("30 per minute")
@login_obrigatorio
def gravar_documento_aprovado_route(projeto_id):
    corpo = request.get_json(silent=True)
    if not isinstance(corpo, dict):
        raise ValidacaoError("Envie título e conteúdo Markdown para salvar.")
    titulo = str(corpo.get("titulo") or "").strip()
    conteudo = corpo.get("conteudo_markdown")
    if not titulo or not isinstance(conteudo, str) or not conteudo.strip():
        raise ValidacaoError("Título e conteúdo Markdown são obrigatórios.")
    resultado = gravar_documento(
        usuario_id=g.usuario["id"],
        projeto_id=str(projeto_id),
        titulo=titulo,
        conteudo=conteudo,
    )
    if not resultado.get("sucesso"):
        mensagem = resultado.get("erro") or "Falha ao salvar o documento."
        if "membro" in mensagem.lower():
            raise AcessoNegadoError(mensagem)
        if "limite" in mensagem.lower():
            raise LimiteExcedidoError(mensagem)
        raise ValidacaoError(mensagem)
    return resultado, 201


@documentos_bp.route("/<uuid:documento_id>", methods=["DELETE"])
@limiter.limit("30 per minute")
@login_obrigatorio
def remover_documento_route(projeto_id, documento_id):
    usuario_id = g.usuario["id"]

    try:
        resultado = remover_documento(
            usuario_id=usuario_id,
            documento_id=str(documento_id),
        )
    except ValidacaoError:
        raise
    return resultado, 200
