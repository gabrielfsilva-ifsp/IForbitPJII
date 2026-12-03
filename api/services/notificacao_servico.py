import logging
import uuid
from datetime import datetime

from api.erros import ValidacaoError
from api.repositories import NotificacaoRepo
from api.utils.excecoes import ProjetoNotFoundError

logger = logging.getLogger(__name__)

LIMITE_DROPDOWN = 15

LIMITE_TODAS = 30

TIPOS_PERMITIDOS: tuple[str, ...] = (
    "convite_projeto",
    "convite_amizade",
    "aceite_amizade",
    "advertencia",
    "projeto_excluido",
    "sistema",
    "comentario",
    "curtida",
    "membro_projeto",
    "mensagem_chat",
)

_TITULOS_POR_TIPO: dict[str, str] = {
    "convite_projeto": "Convite de Projeto",
    "convite_amizade": "Solicitação de Amizade",
    "aceite_amizade": "Amizade Aceita",
    "projeto_excluido": "Projeto Removido",
    "sistema": "Nova Notificação",
    "membro_projeto": "Equipe do projeto",
    "mensagem_chat": "Mensagens do projeto",
}


class NotificacaoServico:
    def __init__(self) -> None:
        self._notificacao_repo = NotificacaoRepo()

    def contar(self, usuario_id: str) -> dict:
        contagem = self._notificacao_repo.contar_nao_lidas(
            uuid.UUID(str(usuario_id))
        )
        return {"contagem": contagem}

    def listar_recentes(
        self, usuario_id: str, limite: int = LIMITE_DROPDOWN, cursor: str | None = None
    ) -> dict:
        return self._listar(usuario_id, limite, cursor)

    def listar_todas(self, usuario_id: str, cursor: str | None = None) -> dict:
        return self._listar(usuario_id, LIMITE_TODAS, cursor)

    def marcar_lida(self, usuario_id: str, notificacao_id: str) -> dict:
        try:
            uid = uuid.UUID(str(usuario_id))
            nid = uuid.UUID(str(notificacao_id))
        except ValueError as err:
            raise ProjetoNotFoundError("Notificação não encontrada.") from err
        marcada = self._notificacao_repo.marcar_lida(uid, nid)
        if not marcada:
            raise ProjetoNotFoundError("Notificação não encontrada.")
        return {"sucesso": True}

    def marcar_todas(self, usuario_id: str) -> dict:
        marcadas = self._notificacao_repo.marcar_todas(uuid.UUID(str(usuario_id)))
        return {"sucesso": True, "marcadas": marcadas}

    def criar_notificacao(
        self,
        usuario_id: str,
        tipo: str,
        titulo: str | None = None,
        mensagem: str = "",
        referencia_id: str | None = None,
        dados_extra: dict | None = None,
    ) -> dict:
        if tipo not in TIPOS_PERMITIDOS:
            raise ValidacaoError("Tipo de notificação inválido.")

        if not titulo or not titulo.strip():
            titulo_final = _TITULOS_POR_TIPO.get(tipo, "Notificação")
        else:
            titulo_final = titulo

        extra = dict(dados_extra) if dados_extra else {}
        if referencia_id:
            extra.setdefault("referencia_id", referencia_id)
        notificacao = self._notificacao_repo.criar_notificacao(
            {
                "usuario_id": uuid.UUID(str(usuario_id)),
                "tipo": tipo,
                "titulo": titulo_final,
                "mensagem": mensagem,
                "dados_extra": extra,
            }
        )
        return self._para_dict(notificacao)

    def criar_ou_atualizar_notificacao_mensagens(
        self,
        usuario_id: str,
        projeto_id: str,
        titulo_projeto: str,
        quantidade: int,
    ) -> dict:
        uid = uuid.UUID(str(usuario_id))
        pid = uuid.UUID(str(projeto_id))
        mensagem = (
            f"Você tem {quantidade} mensagens novas no chat do projeto "
            f"{titulo_projeto}"
        )
        existente = self._notificacao_repo.buscar_por_tipo_e_referencia(
            uid, "mensagem_chat", pid
        )
        if existente is not None:
            self._notificacao_repo.atualizar_notificacao(
                uid, existente.id, mensagem, lida=False
            )
            return {"sucesso": True, "criada": False}
        self.criar_notificacao(
            usuario_id=str(uid),
            tipo="mensagem_chat",
            mensagem=mensagem,
            referencia_id=str(pid),
        )

        existente = self._notificacao_repo.buscar_por_tipo_e_referencia(
            uid, "mensagem_chat", pid
        )
        if existente is not None:
            self._notificacao_repo.atualizar_notificacao(
                uid, existente.id, mensagem, lida=False
            )
            return {"sucesso": True, "criada": False}
        return {"sucesso": True, "criada": True}

    def _listar(self, usuario_id: str, limite: int, cursor: str | None) -> dict:
        cursor_tupla = self._decodificar_cursor(cursor)
        notificacoes = self._notificacao_repo.listar(
            uuid.UUID(str(usuario_id)), limite=limite, cursor=cursor_tupla
        )

        proximo_cursor = None
        if len(notificacoes) == limite:
            ultimo = notificacoes[-1]
            proximo_cursor = f"{ultimo.criado_em.isoformat()}|{ultimo.id}"
        return {
            "notificacoes": [self._para_dict(n) for n in notificacoes],
            "proximo_cursor": proximo_cursor,
        }

    @staticmethod
    def _decodificar_cursor(cursor: str | None) -> tuple[datetime, uuid.UUID] | None:
        if not cursor:
            return None
        partes = cursor.split("|")
        if len(partes) != 2:
            return None
        try:
            criado_em = datetime.fromisoformat(partes[0].replace("Z", "+00:00"))
            notificacao_id = uuid.UUID(partes[1])
        except ValueError:
            return None
        return (criado_em, notificacao_id)

    @staticmethod
    def _para_dict(notificacao) -> dict:
        return {
            "id": str(notificacao.id),
            "tipo": notificacao.tipo,
            "titulo": notificacao.titulo,
            "mensagem": notificacao.mensagem,
            "lida": notificacao.lida,
            "criado_em": (
                notificacao.criado_em.isoformat()
                if notificacao.criado_em is not None
                else None
            ),
            "dados_extra": notificacao.dados_extra,
        }
