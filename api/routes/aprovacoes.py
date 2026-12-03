import logging
import uuid

from flask import Blueprint, g, request

from api.banco import Sessao
from api.extensoes import limiter
from api.models.luna import PedidoAprovacao
from api.repositories.pedido_aprovacao_repo import PedidoAprovacaoRepo
from api.seguranca import login_obrigatorio

logger = logging.getLogger(__name__)

aprovacoes_bp = Blueprint("api_aprovacoes", __name__, url_prefix="/api/luna")

_pedido_repo = PedidoAprovacaoRepo()


@aprovacoes_bp.route("/aprovacoes/<uuid:pedido_id>", methods=["POST"])
@limiter.limit("30 per minute")
@login_obrigatorio
def decidir_aprovacao(pedido_id: uuid.UUID):
    uid = uuid.UUID(str(g.usuario["id"]))

    documento = request.get_json(silent=True)
    if not isinstance(documento, dict):
        return {"erro": "Envie um objeto JSON com a decisão.", "codigo": "VALIDACAO"}, 400

    decisao = documento.get("decisao")
    if decisao not in ("aprovar", "recusar"):
        return {
            "erro": 'Informe "decisao": "aprovar" ou "recusar".',
            "codigo": "VALIDACAO",
        }, 400

    sessao = Sessao()
    try:
        pedido = sessao.get(PedidoAprovacao, pedido_id)
    finally:
        sessao.close()

    if pedido is None:
        return {"erro": "Pedido de aprovação não encontrado.", "codigo": "NAO_ENCONTRADO"}, 404

    if pedido.solicitante_id != uid:
        logger.warning(
            "Usuário %s tentou decidir sobre o pedido %s de outro usuário",
            uid,
            pedido_id,
        )
        return {
            "erro": "Você não é o solicitante deste pedido de aprovação.",
            "codigo": "PERMISSAO",
        }, 403

    if decisao == "aprovar" and pedido.ferramenta in (
        "criar_tarefa",
        "mover_tarefa",
        "gerar_historia",
    ):
        from api.services.projeto_servico import ProjetoServico
        from api.services.tarefa_servico import TarefaServico

        ProjetoServico().obter_projeto(str(uid), str(pedido.alvo))
        preview = pedido.preview or {}
        obsoleto = False

        if pedido.ferramenta == "criar_tarefa":
            historia_preview = preview.get("historia") or {}
            historia_codigo = historia_preview.get("codigo")
            if historia_codigo:
                from api.models.historia import HistoriaUsuario

                h = (
                    sessao.query(HistoriaUsuario)
                    .filter(
                        HistoriaUsuario.codigo == historia_codigo,
                        HistoriaUsuario.projeto_id == uuid.UUID(str(pedido.alvo)),
                    )
                    .first()
                )
                if h is None:
                    obsoleto = True

            responsaveis_preview = preview.get("responsaveis") or []
            membros_aceitos = TarefaServico()._membros_aceitos(
                uuid.UUID(str(pedido.alvo))
            )
            membros_ids = {m["usuario_id"] for m in membros_aceitos}
            for r in responsaveis_preview:
                if str(r.get("usuario_id")) not in membros_ids:
                    obsoleto = True
                    break
        elif pedido.ferramenta == "mover_tarefa":
            snapshot = preview.get("snapshot") or {}
            from api.repositories import TarefaRepo

            tarefa_id = snapshot.get("tarefa_id")
            if tarefa_id:
                t = TarefaRepo().buscar_por_id_e_projeto(
                    uuid.UUID(str(tarefa_id)), uuid.UUID(str(pedido.alvo))
                )
                if t is None:
                    obsoleto = True
                else:
                    vigente_em = (
                        t.atualizado_em.isoformat() if t.atualizado_em else None
                    )
                    if str(snapshot.get("atualizado_em")) != vigente_em:
                        obsoleto = True
                    if str(snapshot.get("coluna")) != t.coluna:
                        obsoleto = True
            else:
                obsoleto = True

        if obsoleto:
            return {
                "erro": "O estado mudou desde o prévia. Peça à Luna novamente.",
                "codigo": "CONFLITO",
                "obsoleto": True,
            }, 409

    mapeamento = {"aprovar": "aprovado", "recusar": "recusado"}
    resolvido = _pedido_repo.resolver(pedido_id, mapeamento[decisao])

    if not resolvido:
        return {
            "erro": "Pedido já resolvido.",
            "codigo": "CONFLITO",
        }, 409

    logger.info("Pedido %s %s pelo usuário %s", pedido_id, decisao, uid)
    return {"sucesso": True, "decisao": decisao}, 200
