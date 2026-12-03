from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from api.banco import Base
from api.tipos_data import UTCDateTime


class MensagemChatProjeto(Base):
    __tablename__ = "mensagens_chat_projeto"

    __table_args__ = (
        CheckConstraint(
            "char_length(conteudo) BETWEEN 1 AND 2000",
            name="mensagens_chat_projeto_conteudo_check",
        ),
        Index("ix_mensagens_chat_projeto_keyset", "projeto_id", "criado_em", "id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    projeto_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "projetos.id", ondelete="CASCADE", name="mensagens_chat_projeto_projeto_id_fkey"
        ),
        nullable=False,
    )
    remetente_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "perfis.id", ondelete="CASCADE", name="mensagens_chat_projeto_remetente_id_fkey"
        ),
        nullable=False,
    )
    conteudo: Mapped[str] = mapped_column(Text, nullable=False)
    criado_em: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)

    @classmethod
    def from_dict(cls, dados: dict) -> MensagemChatProjeto:
        return cls(
            id=dados.get("id"),
            projeto_id=dados.get("projeto_id"),
            remetente_id=dados.get("remetente_id"),
            conteudo=dados.get("conteudo", ""),
            criado_em=dados.get("criado_em"),
        )

    def __str__(self) -> str:
        return (
            f"MensagemChatProjeto[id={self.id}, projeto_id={self.projeto_id}, "
            f"remetente_id={self.remetente_id}, criado_em={self.criado_em!r}]"
        )

    def __repr__(self) -> str:
        return (
            f"MensagemChatProjeto(id={self.id!r}, "
            f"projeto_id={self.projeto_id!r}, "
            f"remetente_id={self.remetente_id!r}, conteudo={self.conteudo!r}, "
            f"criado_em={self.criado_em!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, MensagemChatProjeto):
            return NotImplemented
        return self.id == other.id
