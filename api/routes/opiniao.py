from flask import Blueprint, g, request

from api.configuracoes import (
    CATALOGO_MODELOS_LUNA,
    MAX_SUGESTOES_IDEIAS_DIA,
    RATE_LIMIT_IA,
)
from api.erros import ValidacaoError
from api.extensoes import limiter
from api.seguranca import login_obrigatorio
from api.services.opiniao_servico import (
    NOME_RECURSO_OPINIAO,
    TIPO_USO_OPINIAO,
    gerar_opiniao,
)
from api.services.uso_ia_servico import UsoIAServico
from api.utils.excecoes import LimiteExcedidoError

opiniao_bp = Blueprint("api_opiniao", __name__, url_prefix="/api/opiniao")

_uso = UsoIAServico()


@opiniao_bp.route("", methods=["POST"])
@opiniao_bp.route("/", methods=["POST"])
@limiter.limit(RATE_LIMIT_IA)
@login_obrigatorio
def criar_opiniao():
    documento = request.get_json(silent=True)
    if not isinstance(documento, dict) or not isinstance(documento.get("texto"), str):
        raise ValidacaoError('Envie um objeto JSON com o campo "texto".')
    modelo = str(documento.get("modelo") or "").strip() or None
    thinking_level = str(documento.get("thinking_level") or "").strip() or None
    if modelo and modelo not in CATALOGO_MODELOS_LUNA:
        raise ValidacaoError("Modelo indisponível para a opinião da Luna.")

    usuario_id = g.usuario["id"]
    try:
        _uso.verificar_limite_diario(
            usuario_id,
            TIPO_USO_OPINIAO,
            MAX_SUGESTOES_IDEIAS_DIA,
            NOME_RECURSO_OPINIAO,
        )
    except LimiteExcedidoError as erro:
        return {"erro": erro.mensagem, "codigo": "CONFLITO"}, 429
    _uso.registrar_uso(usuario_id, TIPO_USO_OPINIAO)

    return {
        "opiniao": gerar_opiniao(
            documento["texto"],
            modelo=modelo,
            thinking_level=thinking_level,
        )
    }
