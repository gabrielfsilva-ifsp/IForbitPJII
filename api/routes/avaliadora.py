import logging
import threading
import uuid

from flask import Blueprint, g, request

from api.configuracoes import MODELO_PADRAO_AGENTES, RATE_LIMIT_IA
from api.erros import ValidacaoError
from api.extensoes import limiter
from api.repositories.avaliacao_repo import AvaliacaoRepo
from api.seguranca import login_obrigatorio
from api.services.avaliadora_servico import executar_avaliacao
from api.services.limites_ia_servico import LimitesIAServico
from api.services.luna_servico import (
    ESTADOS_ATIVOS_AVALIACAO,
    modelo_publico_trabalho,
)
from api.services.uso_ia_servico import UsoIAServico
from api.utils.excecoes import LimiteExcedidoError, ProjetoNotFoundError

logger = logging.getLogger(__name__)

avaliadora_bp = Blueprint(
    "api_avaliacoes", __name__, url_prefix="/api/avaliacoes"
)

_TAM_MODELO_OK = 40

_repo = AvaliacaoRepo()
_limites = LimitesIAServico()
_uso = UsoIAServico()

def _buscar_com_posse(avaliacao_id_bruto: str):
    try:
        avaliacao_id = uuid.UUID(avaliacao_id_bruto)
    except (ValueError, AttributeError, TypeError):
        raise ValidacaoError("Avaliação inválida.") from None
    row = _repo.buscar_por_id_e_usuario(
        avaliacao_id, uuid.UUID(str(g.usuario["id"]))
    )
    if row is None:
        raise ProjetoNotFoundError("Avaliação não encontrada.")
    return row

def _nome_projeto(projeto_id) -> str | None:
    try:
        from api.repositories import ProjetoRepo

        projeto = ProjetoRepo().buscar_por_id(uuid.UUID(str(projeto_id)))
        return projeto.nome if projeto is not None else None
    except Exception:
        logger.info("[avaliadora-rota] nome do projeto indisponível")
        return None

@avaliadora_bp.route("", methods=["GET"])
@avaliadora_bp.route("/", methods=["GET"])
@login_obrigatorio
def listar_avaliacoes():
    linhas = _repo.listar_por_usuario(uuid.UUID(str(g.usuario["id"])))
    return {
        "avaliacoes": [
            {
                "id": str(row.id),
                "projeto_id": str(row.projeto_id),
                "projeto_nome": _nome_projeto(row.projeto_id),
                "estado": row.estado,
                "rodada": int(row.rodada or 0),
                "nota_valor": row.nota_valor,
                "modelo": modelo_publico_trabalho(
                    row.modelo, row.estado, ESTADOS_ATIVOS_AVALIACAO
                ),
                "criado_em": (
                    row.criado_em.isoformat() if row.criado_em else None
                ),
            }
            for row in linhas
        ]
    }

@avaliadora_bp.route("", methods=["POST"])
@avaliadora_bp.route("/", methods=["POST"])
@limiter.limit(RATE_LIMIT_IA)
@login_obrigatorio
def criar_avaliacao():
    corpo = request.get_json(silent=True) or {}
    projeto_id_bruto = str(corpo.get("projeto_id") or "").strip()
    modelo = (corpo.get("modelo") or MODELO_PADRAO_AGENTES).strip()
    thinking_level = corpo.get("thinking_level") or None
    if not projeto_id_bruto:
        raise ValidacaoError("Escolha um projeto para avaliar.")
    try:
        projeto_id = uuid.UUID(projeto_id_bruto)
    except (ValueError, AttributeError, TypeError):
        raise ValidacaoError("Projeto inválido.") from None
    if len(modelo) > _TAM_MODELO_OK:
        raise ValidacaoError("Modelo inválido.")
    from api.configuracoes import CATALOGO_MODELOS_LUNA

    if modelo not in CATALOGO_MODELOS_LUNA:
        raise ValidacaoError("Modelo indisponível para os avaliadores.")

    usuario_id = uuid.UUID(str(g.usuario["id"]))

    from api.services.projeto_servico import ProjetoServico

    ProjetoServico().obter_projeto(str(usuario_id), str(projeto_id))

    try:
        _limites.verificar(
            str(usuario_id), "avaliacao_execucao", "avaliações"
        )
    except LimiteExcedidoError as erro:
        return {"erro": erro.mensagem, "codigo": "CONFLITO"}, 429

    row = _repo.criar(usuario_id, projeto_id, modelo)
    _uso.registrar_uso(str(usuario_id), "avaliacao_execucao")

    threading.Thread(
        target=executar_avaliacao,
        args=(row.id, usuario_id, projeto_id, modelo, thinking_level),
        daemon=True,
        name="avaliadora-background",
    ).start()

    return {"id": str(row.id), "estado": row.estado}, 201

@avaliadora_bp.route("/<avaliacao_id>", methods=["GET"])
@login_obrigatorio
def detalhe_avaliacao(avaliacao_id):
    row = _buscar_com_posse(avaliacao_id)
    return {
        "id": str(row.id),
        "projeto_id": str(row.projeto_id),
        "projeto_nome": _nome_projeto(row.projeto_id),
        "estado": row.estado,
        "rodada": int(row.rodada or 0),
        "discussao": row.discussao,
        "nota_valor": row.nota_valor,
        "nota": row.nota,
        "modelo": modelo_publico_trabalho(
            row.modelo, row.estado, ESTADOS_ATIVOS_AVALIACAO
        ),
        "erro": row.erro,
        "criado_em": row.criado_em.isoformat() if row.criado_em else None,
        "atualizado_em": (
            row.atualizado_em.isoformat() if row.atualizado_em else None
        ),
    }

@avaliadora_bp.route("/<avaliacao_id>", methods=["DELETE"])
@login_obrigatorio
def apagar_avaliacao(avaliacao_id):
    row = _buscar_com_posse(avaliacao_id)
    _repo.apagar(row.id, uuid.UUID(str(g.usuario["id"])))
    return "", 204
