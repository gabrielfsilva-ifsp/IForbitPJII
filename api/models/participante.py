import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from api.banco import Base
from api.tipos_data import UTCDateTime


class ParticipanteProjeto(Base):
    __tablename__ = "participantes_projeto"

    __table_args__ = (
        CheckConstraint(
            "status_convite IN ('pendente','aceito','recusado','lider')",
            name="participantes_projeto_status_convite_check",
        ),
        UniqueConstraint(
            "projeto_id",
            "usuario_id",
            name="participantes_projeto_projeto_id_usuario_id_key",
        ),
        Index("ix_participantes_usuario_id", "usuario_id"),
        Index("idx_participantes_usuario_id", "usuario_id"),
        Index("idx_participantes_projeto_id", "projeto_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    projeto_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "projetos.id", ondelete="CASCADE", name="participantes_projeto_projeto_id_fkey"
        ),
        nullable=False,
    )
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "perfis.id", ondelete="CASCADE", name="participantes_projeto_usuario_id_fkey"
        ),
        nullable=False,
    )
    status_convite: Mapped[str | None] = mapped_column(
        String(30), default="pendente"
    )
    data_entrada: Mapped[datetime | None] = mapped_column(UTCDateTime)
    ultimo_visto_em: Mapped[datetime | None] = mapped_column(
        UTCDateTime
    )

    def __str__(self) -> str:
        return (
            f"ParticipanteProjeto[id={self.id}, projeto_id={self.projeto_id}, "
            f"usuario_id={self.usuario_id}, status_convite={self.status_convite!r}]"
        )

    def __repr__(self) -> str:
        return (
            f"ParticipanteProjeto(id={self.id!r}, projeto_id={self.projeto_id!r}, "
            f"usuario_id={self.usuario_id!r}, "
            f"status_convite={self.status_convite!r}, "
            f"data_entrada={self.data_entrada!r}, "
            f"ultimo_visto_em={self.ultimo_visto_em!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ParticipanteProjeto):
            return NotImplemented
        return self.id == other.id
