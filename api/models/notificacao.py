import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Computed,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from api.banco import Base
from api.tipos_data import UTCDateTime


class Notificacao(Base):
    __tablename__ = "notificacoes"

    __table_args__ = (
        CheckConstraint(
            "tipo IN ('convite_projeto','convite_amizade','aceite_amizade',"
            "'advertencia','projeto_excluido','sistema','comentario',"
            "'curtida','membro_projeto','mensagem_chat')",
            name="notificacoes_tipo_check",
        ),
        UniqueConstraint(
            "usuario_id",
            "referencia_id",
            name="notificacoes_mensagem_chat_unicas",
        ),
        Index("idx_notificacoes_usuario", "usuario_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("perfis.id", ondelete="CASCADE", name="notificacoes_usuario_id_fkey"), nullable=False
    )
    tipo: Mapped[str] = mapped_column(String(50), nullable=False)
    titulo: Mapped[str] = mapped_column(Text, nullable=False)
    mensagem: Mapped[str] = mapped_column(Text, nullable=False)
    lida: Mapped[bool | None] = mapped_column(Boolean, default=False)
    dados_extra: Mapped[dict | None] = mapped_column(JSON)
    criado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)

    referencia_id: Mapped[str | None] = mapped_column(
        String(36),
        Computed(
            "CASE WHEN tipo='mensagem_chat' THEN "
            "JSON_UNQUOTE(JSON_EXTRACT(dados_extra, '$.referencia_id')) END",
            persisted=True,
        ),
    )

    def __str__(self) -> str:
        return f"Notificacao[id={self.id}, tipo={self.tipo!r}, titulo={self.titulo!r}]"

    def __repr__(self) -> str:
        return (
            f"Notificacao(id={self.id!r}, usuario_id={self.usuario_id!r}, "
            f"tipo={self.tipo!r}, titulo={self.titulo!r}, lida={self.lida!r}, "
            f"dados_extra={self.dados_extra!r}, criado_em={self.criado_em!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Notificacao):
            return NotImplemented
        return self.id == other.id
