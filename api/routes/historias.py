import io
import logging

from flask import Blueprint, g, request, send_file

from api.erros import ConflitoConcorrenteError, ValidacaoError
from api.extensoes import limiter
from api.seguranca import extrair_usuario_sessao, login_obrigatorio
from api.services.historia_servico import HistoriaServico

logger = logging.getLogger(__name__)

historias_bp = Blueprint(
    "api_historias", __name__, url_prefix="/api/projetos/<uuid:projeto_id>/historias"
)

_historia_servico = HistoriaServico()


@historias_bp.before_request
def antes_de_cada_request():
    extrair_usuario_sessao()


@historias_bp.route("", methods=["GET"])
@limiter.limit("30 per minute")
@login_obrigatorio
def listar_historias(projeto_id):
    usuario_id = g.usuario["id"]
    limite = int(request.args.get("limite") or 30)
    cursor = request.args.get("cursor") or None
    try:
        resultado = _historia_servico.listar_historias(
            usuario_id=usuario_id,
            projeto_id=str(projeto_id),
            limite=limite,
            cursor=cursor,
        )
    except ValidacaoError:
        raise
    return resultado, 200


@historias_bp.route("", methods=["POST"])
@limiter.limit("30 per minute")
@login_obrigatorio
def criar_historia(projeto_id):
    usuario_id = g.usuario["id"]
    documento = request.get_json(silent=True) or {}
    try:
        historia = _historia_servico.criar_historia(
            usuario_id=usuario_id,
            projeto_id=str(projeto_id),
            titulo=documento.get("titulo") or "",
            frase=documento.get("frase") or "",
            criterios=documento.get("criterios") or "",
            descricao=documento.get("descricao") or None,
            autor_nome=g.usuario.get("nome"),
        )
    except ValidacaoError:
        raise
    return {"sucesso": True, "historia": historia}, 201


@historias_bp.route("/<uuid:historia_id>/exportar-png", methods=["GET"])
@limiter.limit("30 per minute")
@login_obrigatorio
def exportar_historia_png(projeto_id, historia_id):
    dados, codigo = _historia_servico.gerar_png(
        usuario_id=g.usuario["id"],
        projeto_id=str(projeto_id),
        historia_id=str(historia_id),
    )
    return send_file(
        io.BytesIO(dados),
        mimetype="image/png",
        as_attachment=True,
        download_name=f"{codigo}.png",
    )


@historias_bp.route("/<uuid:historia_id>", methods=["PUT"])
@limiter.limit("30 per minute")
@login_obrigatorio
def atualizar_historia(projeto_id, historia_id):
    usuario_id = g.usuario["id"]
    documento = request.get_json(silent=True) or {}
    campos = {
        k: documento.get(k)
        for k in ("titulo", "frase", "criterios", "descricao", "status")
        if k in documento
    }
    try:
        resultado = _historia_servico.atualizar_historia(
            usuario_id=usuario_id,
            projeto_id=str(projeto_id),
            historia_id=str(historia_id),
            campos=campos,
            atualizado_em_token=documento.get("atualizado_em"),
            autor_nome=g.usuario.get("nome"),
        )
    except ConflitoConcorrenteError as exc:
        return (
            {
                "erro": exc.mensagem,
                "codigo": "CONFLITO",
                "historia": exc.estado,
            },
            409,
        )
    except ValidacaoError:
        raise
    return {"sucesso": True, "historia": resultado}, 200


@historias_bp.route("/<uuid:historia_id>", methods=["DELETE"])
@limiter.limit("30 per minute")
@login_obrigatorio
def deletar_historia(projeto_id, historia_id):
    usuario_id = g.usuario["id"]
    try:
        resultado = _historia_servico.apagar_historia(
            usuario_id=usuario_id,
            projeto_id=str(projeto_id),
            historia_id=str(historia_id),
            autor_nome=g.usuario.get("nome"),
        )
    except ValidacaoError:
        raise
    return resultado, 200
