import logging
import uuid

import gevent

from api.repositories.pedido_aprovacao_repo import PedidoAprovacaoRepo
from api.services.limites_ia_servico import LimitesIAServico
from api.services.luna_ferramentas import dispatch_tool
from api.services.uso_ia_servico import UsoIAServico
from api.utils.excecoes import ErroInternoIAError, LimiteExcedidoError

logger = logging.getLogger(__name__)

GATE_POLL_INTERO = 0.5

RECURSOS_POR_FERRAMENTA: dict[str, tuple[str, str]] = {
    "gravar_documento": ("doc_geracao", "documentos gerados por IA"),
    "salvar_diagrama": ("doc_geracao", "documentos gerados por IA"),
    "gerar_historia": ("doc_geracao", "documentos gerados por IA"),
    "criar_tarefa": ("tarefa_pedidos", "pedidos de tarefas"),
    "mover_tarefa": ("tarefa_pedidos", "pedidos de tarefas"),
}

ALVO_SEMANTICO: dict[str, str] = {
    "gravar_documento": "documentos",
    "salvar_diagrama": "modelos",
    "criar_tarefa": "tarefas",
    "mover_tarefa": "tarefas",
    "gerar_historia": "historias",
}


class PortaoAprovacao:
    def __init__(
        self,
        uso_servico: UsoIAServico | None = None,
        pedido_repo: PedidoAprovacaoRepo | None = None,
        limites_servico=None,
        tarefas_servico=None,
        historias_servico=None,
    ) -> None:
        self._uso = uso_servico or UsoIAServico()
        self._repo = pedido_repo or PedidoAprovacaoRepo()
        self._limites = limites_servico
        self._tarefas_servico = tarefas_servico
        self._historias_servico = historias_servico

    def _montar_preview(self, nome: str, argumentos: dict, contexto) -> dict | None:
        if nome not in ("criar_tarefa", "mover_tarefa"):
            return None

        try:
            projeto_id = argumentos.get("projeto_id")
            projeto = None
            projeto_nome = None
            if projeto_id:
                try:
                    from api.services.projeto_servico import ProjetoServico

                    detalhe = ProjetoServico().obter_projeto(
                        str(contexto.usuario_id), str(projeto_id)
                    )
                    projeto = detalhe.get("projeto") or {}
                    projeto_nome = projeto.get("nome")
                except Exception:  # noqa: BLE001 — preview não bloqueia o pedido
                    logger.exception(
                        "falha ao resolver projeto %s para preview", projeto_id
                    )

            preview: dict = {
                "formato": "estruturado",
                "acao": nome,
                "projeto": (
                    {"id": str(projeto_id), "nome": projeto_nome}
                    if projeto_id
                    else None
                ),
                "titulo": str(argumentos.get("titulo") or ""),
                "descricao": str(argumentos.get("descricao") or ""),
                "historia": None,
                "historia_sugerida": False,
                "responsaveis": [],
                "responsaveis_sugeridos": False,
                "prioridade": str(argumentos.get("prioridade") or "media"),
                "prazo": str(argumentos.get("prazo") or ""),
                "coluna_destino": str(argumentos.get("coluna_destino") or ""),
                "tarefa": None,
                "coluna_atual": None,
                "snapshot": {},
            }

            if nome == "criar_tarefa":
                historia_id = argumentos.get("historia_id")
                if historia_id:
                    try:
                        from api.repositories import HistoriaRepo

                        h = HistoriaRepo().buscar_por_id_e_projeto(
                            uuid.UUID(str(historia_id)), uuid.UUID(str(projeto_id))
                        )
                        if h:
                            preview["historia"] = {
                                "codigo": h.codigo,
                                "titulo": h.titulo,
                            }
                    except Exception:  # noqa: BLE001
                        pass
                else:
                    preview["historia_sugerida"] = True

                if not argumentos.get("responsaveis"):
                    preview["responsaveis_sugeridos"] = True
                responsaveis = argumentos.get("responsaveis") or []
                preview["responsaveis"] = [
                    {"usuario_id": str(r), "nome": ""} for r in responsaveis
                ]
            elif nome == "mover_tarefa":
                tarefa_id = argumentos.get("tarefa_id")
                coluna_destino = str(argumentos.get("coluna_destino") or "")
                if tarefa_id and projeto_id:
                    try:
                        from api.repositories import TarefaRepo

                        t = TarefaRepo().buscar_por_id_e_projeto(
                            uuid.UUID(str(tarefa_id)), uuid.UUID(str(projeto_id))
                        )
                        if t:
                            preview["tarefa"] = {
                                "id": str(t.id),
                                "titulo": t.titulo,
                                "coluna": t.coluna,
                                "atualizado_em": (
                                    t.atualizado_em.isoformat()
                                    if t.atualizado_em
                                    else None
                                ),
                            }
                            preview["coluna_atual"] = t.coluna
                            preview["snapshot"] = {
                                "tarefa_id": str(t.id),
                                "atualizado_em": (
                                    t.atualizado_em.isoformat()
                                    if t.atualizado_em
                                    else None
                                ),
                                "coluna": t.coluna,
                            }
                    except Exception:  # noqa: BLE001
                        pass
                preview["coluna_destino"] = coluna_destino

            return preview
        except Exception:  # noqa: BLE001 — preview nunca bloqueia o pedido
            logger.exception("falha ao montar preview de %s", nome)
            return None

    def criar_dispatch_gated(
        self,
        contexto,
        fila,
        mutadoras: frozenset,
    ):
        def dispatch(nome: str, args) -> str:
            argumentos = dict(args or {})

            if nome not in mutadoras:
                try:
                    return dispatch_tool(nome, argumentos, contexto)
                except Exception as erro:  # noqa: BLE001 — nunca 500 no turn
                    logger.exception("falha na tool de leitura %s", nome)
                    return f"Erro: {erro}"

            uid = str(contexto.usuario_id)

            if nome not in RECURSOS_POR_FERRAMENTA:
                return f"Erro: ferramenta '{nome}' sem cap configurado."

            tipo_uso, nome_recurso = RECURSOS_POR_FERRAMENTA[nome]

            try:
                ls = (
                    self._limites
                    if self._limites is not None
                    else LimitesIAServico()
                )
                ls.verificar(uid, tipo_uso, nome_recurso)
            except LimiteExcedidoError as erro:
                return str(erro.mensagem)
            except ErroInternoIAError as erro:
                return str(erro.mensagem)

            try:
                self._uso.registrar_uso(uid, tipo_uso)
            except Exception as erro:  # noqa: BLE001 — não bloqueia o gate
                logger.warning("falha ao registrar uso de %s: %s", tipo_uso, erro)

            preview = self._montar_preview(nome, argumentos, contexto)

            pedido_id = uuid.uuid4()
            preview_para_pedido = preview if preview else {
                "ferramenta": nome,
                "args": argumentos,
            }
            try:
                self._repo.inserir(
                    pedido_id=pedido_id,
                    solicitante_id=contexto.usuario_id,
                    ferramenta=nome,
                    alvo=str(argumentos.get("projeto_id") or ""),
                    resumo=str(argumentos.get("titulo") or "Sem título"),
                    preview=preview_para_pedido,
                    chat_id=getattr(contexto, "chat_id", None),
                )
            except Exception as erro:  # noqa: BLE001
                logger.exception("falha ao inserir pedido de aprovação")
                return f"Erro ao criar pedido de aprovação: {erro}"

            alvo = ALVO_SEMANTICO.get(nome, "documentos")
            try:
                fila.put(
                    {
                        "tipo": "aprovacao",
                        "pedido_id": str(pedido_id),
                        "ferramenta": nome,
                        "alvo": alvo,
                        "resumo": str(argumentos.get("titulo") or "Sem título"),
                        "preview": preview_para_pedido,
                    }
                )
            except Exception as erro:  # noqa: BLE001
                logger.exception("falha ao emitir evento de aprovação")
                return f"Erro ao apresentar o pedido de aprovação: {erro}"

            while True:
                gevent.sleep(GATE_POLL_INTERO)
                try:
                    estado_atual = self._repo.estado(pedido_id)
                except Exception as erro:  # noqa: BLE001
                    logger.exception(
                        "falha ao consultar estado do pedido %s", pedido_id
                    )
                    return f"Erro ao consultar o pedido de aprovação: {erro}"

                if estado_atual == "aprovado":
                    try:
                        return dispatch_tool(nome, argumentos, contexto)
                    except Exception as erro:  # noqa: BLE001
                        logger.exception("falha ao executar tool %s após aprovação", nome)
                        return f"Erro ao executar a ferramenta: {erro}"

                if estado_atual == "recusado":
                    return "recusado pelo usuário — nada foi gravado"

        return dispatch
