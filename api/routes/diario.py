import io
import logging
import re
import uuid
from datetime import date, datetime

from flask import Blueprint, g, request, send_file

from api.configuracoes import MODELO_PADRAO_LUNA, RATE_LIMIT_IA
from api.erros import ValidacaoError
from api.extensoes import limiter
from api.seguranca import extrair_usuario_sessao, login_obrigatorio
from api.services.diario_servico import DiarioServico
from api.utils.excecoes import LimiteExcedidoError

logger = logging.getLogger(__name__)

diario_bp = Blueprint(
    "api_diario", __name__, url_prefix="/api/projetos/<uuid:projeto_id>/diario"
)

_diario_servico = DiarioServico()

LIMITE_MAXIMO_QUERY = 50

LIMITE_PADRAO_ENTRADAS = 30


@diario_bp.before_request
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
    import base64

    bruto = request.args.get("cursor")
    if not bruto:
        return None
    try:
        cru = base64.urlsafe_b64decode(
            bruto.encode("ascii") + b"=" * (-len(bruto) % 4)
        ).decode("utf-8")
        iso, id_bruto = cru.split("|", 1)
        return datetime.fromisoformat(iso), uuid.UUID(id_bruto)
    except (ValueError, UnicodeError):
        return None


def _nome_para_arquivo(nome_projeto) -> str:
    nome = nome_projeto or "projeto"
    return re.sub(r"[^a-zA-Z0-9_\-]", "_", str(nome))[:50].strip("_")


@diario_bp.route("/entradas", methods=["POST"])
@limiter.limit("30 per minute")
@login_obrigatorio
def criar_entrada(projeto_id):
    usuario_id = g.usuario["id"]

    documento = request.get_json(silent=True) or {}
    data_str = documento.get("data") or ""
    titulo = documento.get("titulo") or ""
    texto_html = documento.get("texto_html") or ""

    try:
        data_entrada = date.fromisoformat(data_str) if data_str else None
    except ValueError:
        raise ValidacaoError("Data inválida. Use o formato YYYY-MM-DD.")
    if data_entrada is None:
        raise ValidacaoError("A data da entrada é obrigatória.")

    try:
        resultado = _diario_servico.criar_entrada(
            usuario_id=usuario_id,
            projeto_id=str(projeto_id),
            data=data_entrada,
            titulo=titulo,
            texto_html=texto_html,
        )
    except ValidacaoError:
        raise
    return resultado, 201


@diario_bp.route("/entradas", methods=["GET"])
@limiter.limit("30 per minute")
@login_obrigatorio
def listar_entradas(projeto_id):
    usuario_id = g.usuario["id"]
    limite = _limite_do_query(LIMITE_PADRAO_ENTRADAS)
    cursor = _cursor_da_query()

    try:
        resultado = _diario_servico.listar_entradas(
            usuario_id=usuario_id,
            projeto_id=str(projeto_id),
            limite=limite,
            cursor=cursor,
        )
    except ValidacaoError:
        raise
    return resultado, 200


@diario_bp.route("/entradas/<uuid:entrada_id>", methods=["PUT"])
@limiter.limit("30 per minute")
@login_obrigatorio
def atualizar_entrada(projeto_id, entrada_id):
    usuario_id = g.usuario["id"]

    documento = request.get_json(silent=True) or {}
    data_str = documento.get("data")
    titulo = documento.get("titulo")
    texto_html = documento.get("texto_html")

    data_entrada = None
    if data_str:
        try:
            data_entrada = date.fromisoformat(data_str)
        except ValueError:
            raise ValidacaoError("Data inválida. Use o formato YYYY-MM-DD.")

    try:
        resultado = _diario_servico.atualizar_entrada(
            usuario_id=usuario_id,
            entrada_id=str(entrada_id),
            data=data_entrada,
            titulo=titulo,
            texto_html=texto_html,
        )
    except ValidacaoError:
        raise
    return resultado, 200


@diario_bp.route("/entradas/<uuid:entrada_id>", methods=["DELETE"])
@limiter.limit("30 per minute")
@login_obrigatorio
def deletar_entrada(projeto_id, entrada_id):
    usuario_id = g.usuario["id"]

    try:
        resultado = _diario_servico.deletar_entrada(
            usuario_id=usuario_id,
            entrada_id=str(entrada_id),
        )
    except ValidacaoError:
        raise
    return resultado, 200


@diario_bp.route("/pdf", methods=["GET"])
@limiter.limit("30 per minute")
@login_obrigatorio
def exportar_pdf(projeto_id):
    usuario_id = g.usuario["id"]

    detalhe = _diario_servico._projeto_servico.obter_projeto(
        usuario_id, str(projeto_id)
    )
    nome_projeto = (detalhe.get("projeto") or {}).get("nome")

    pdf_bytes = _diario_servico.gerar_pdf(str(projeto_id), usuario_id)
    nome_seguro = _nome_para_arquivo(nome_projeto)
    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{nome_seguro}_diario_bordo.pdf",
    )


@diario_bp.route("/ia", methods=["POST"])
@limiter.limit(RATE_LIMIT_IA)
@login_obrigatorio
def escrever_entrada_ia_route(projeto_id):
    usuario_id = g.usuario["id"]

    documento = request.get_json(silent=True) or {}
    resumo = documento.get("resumo") or ""
    modelo = documento.get("modelo") or MODELO_PADRAO_LUNA

    if not resumo.strip():
        raise ValidacaoError("Informe o resumo para a entrada do diário.")

    try:
        resultado = _diario_servico.escrever_entrada_ia(
            usuario_id=usuario_id,
            projeto_id=str(projeto_id),
            resumo=resumo,
            modelo=modelo,
            nivel=documento.get("nivel") or None,
        )
    except LimiteExcedidoError as erro:
        return {"erro": erro.mensagem, "codigo": "CONFLITO"}, 429

    return resultado, 200


@diario_bp.route("/avaliar", methods=["POST"])
@limiter.limit(RATE_LIMIT_IA)
@login_obrigatorio
def avaliar_diario_route(projeto_id):
    usuario_id = g.usuario["id"]

    documento = request.get_json(silent=True) or {}
    modelo = documento.get("modelo") or MODELO_PADRAO_LUNA

    try:
        resultado = _diario_servico.avaliar_diario(
            usuario_id=usuario_id,
            projeto_id=str(projeto_id),
            modelo=modelo,
            nivel=documento.get("nivel") or None,
        )
    except LimiteExcedidoError as erro:
        return {"erro": erro.mensagem, "codigo": "CONFLITO"}, 429

    return resultado, 200
