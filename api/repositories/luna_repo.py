import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, select, tuple_, update
from sqlalchemy.orm import Session

from api.banco import Sessao
from api.models.luna import ChatLuna, HistoricoLuna

logger = logging.getLogger(__name__)


class LunaRepo:
    def criar_chat(
        self,
        usuario_id: uuid.UUID,
        modelo: str,
        thinking_level: str,
        titulo: str,
        projeto_id: uuid.UUID | None = None,
    ) -> ChatLuna:
        agora = datetime.now(tz=timezone.utc)
        chat = ChatLuna(
            id=uuid.uuid4(),
            usuario_id=usuario_id,
            titulo=titulo,
            thinking_level=thinking_level,
            modelo=modelo,
            bloqueado=False,
            projeto_id=projeto_id,
            criado_em=agora,
            atualizado_em=agora,
        )
        sessao = Sessao()
        try:
            sessao.add(chat)
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return chat

    def buscar_chat(
        self, usuario_id: uuid.UUID, chat_id: uuid.UUID
    ) -> ChatLuna | None:
        sessao = Sessao()
        consulta = select(ChatLuna).where(
            ChatLuna.id == chat_id,
            ChatLuna.usuario_id == usuario_id,
        )
        return sessao.scalar(consulta)

    def listar_chats(
        self,
        usuario_id: uuid.UUID,
        limite: int = 30,
        cursor: tuple[datetime, uuid.UUID] | None = None,
    ) -> list[ChatLuna]:
        sessao = Sessao()
        consulta = select(ChatLuna).where(
            ChatLuna.usuario_id == usuario_id,
            ChatLuna.atualizado_em.isnot(None),
        )
        if cursor is not None:
            consulta = consulta.where(
                tuple_(ChatLuna.atualizado_em, ChatLuna.id) < cursor
            )
        consulta = consulta.order_by(
            ChatLuna.atualizado_em.desc(), ChatLuna.id.desc()
        ).limit(limite)
        return list(sessao.scalars(consulta))

    def atualizar_chat(
        self, usuario_id: uuid.UUID, chat_id: uuid.UUID, campos: dict
    ) -> bool:
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                update(ChatLuna)
                .where(
                    ChatLuna.id == chat_id,
                    ChatLuna.usuario_id == usuario_id,
                )
                .values(**{**campos, "atualizado_em": datetime.now(tz=timezone.utc)})
            )
            atualizadas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return atualizadas > 0

    def bloquear_chat(self, usuario_id: uuid.UUID, chat_id: uuid.UUID) -> bool:
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                update(ChatLuna)
                .where(
                    ChatLuna.id == chat_id,
                    ChatLuna.usuario_id == usuario_id,
                )
                .values(
                    bloqueado=True,
                    atualizado_em=datetime.now(tz=timezone.utc),
                )
            )
            atualizadas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return atualizadas > 0

    def deletar_chat(self, usuario_id: uuid.UUID, chat_id: uuid.UUID) -> bool:
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                delete(ChatLuna).where(
                    ChatLuna.id == chat_id,
                    ChatLuna.usuario_id == usuario_id,
                )
            )
            excluidas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return excluidas > 0

    def salvar_mensagem(
        self,
        usuario_id: uuid.UUID,
        chat_id: uuid.UUID,
        role: str,
        conteudo: str,
        thinking_level: str | None = None,
        arquivo_url: str | None = None,
        arquivo_tipo: str | None = None,
        thinking_process: str | None = None,
        tokens_entrada: int | None = None,
        tokens_saida: int | None = None,
        modelo_usado: str | None = None,
        thought_signature: str | None = None,
        sessao: Session | None = None,
    ) -> HistoricoLuna:
        mensagem = HistoricoLuna(
            id=uuid.uuid4(),
            usuario_id=usuario_id,
            chat_id=chat_id,
            role=role,
            conteudo=conteudo,
            thinking_level=thinking_level,
            arquivo_url=arquivo_url,
            arquivo_tipo=arquivo_tipo,
            thinking_process=thinking_process,
            tokens_entrada=tokens_entrada,
            tokens_saida=tokens_saida,
            modelo_usado=modelo_usado,
            thought_signature=thought_signature,
            criado_em=datetime.now(tz=timezone.utc),
        )
        sessao_atual = sessao if sessao is not None else Sessao()
        try:
            sessao_atual.add(mensagem)
            sessao_atual.commit()
        except Exception:
            sessao_atual.rollback()
            raise
        return mensagem

    def listar_mensagens(
        self,
        usuario_id: uuid.UUID,
        chat_id: uuid.UUID,
        limite: int = 50,
        cursor: tuple[datetime, uuid.UUID] | None = None,
    ) -> list[HistoricoLuna]:
        sessao = Sessao()
        consulta = select(HistoricoLuna).where(
            HistoricoLuna.chat_id == chat_id,
            HistoricoLuna.usuario_id == usuario_id,
            HistoricoLuna.criado_em.isnot(None),
        )
        if cursor is not None:
            consulta = consulta.where(
                tuple_(HistoricoLuna.criado_em, HistoricoLuna.id) < cursor
            )
        consulta = consulta.order_by(
            HistoricoLuna.criado_em.desc(), HistoricoLuna.id.desc()
        ).limit(limite)
        return list(sessao.scalars(consulta))
