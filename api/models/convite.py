from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from api.banco import Base
from api.tipos_data import UTCDateTime


class ConviteProjeto(Base):
    __tablename__ = "convites_projeto"

    __table_args__ = (
        Index("ix_convites_projeto_projeto_id", "projeto_id"),
        UniqueConstraint("token", name="convites_projeto_token_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    projeto_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("projetos.id", ondelete="CASCADE", name="convites_projeto_projeto_id_fkey"),
        nullable=False,
    )
    token: Mapped[str] = mapped_column(
        String(255), nullable=False
    )
    criado_em: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    expira_em: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    revogado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)

    @classmethod
    def from_dict(cls, dados: dict) -> ConviteProjeto:
        return cls(
            id=dados.get("id"),
            projeto_id=dados.get("projeto_id"),
            token=dados.get("token", ""),
            criado_em=dados.get("criado_em"),
            expira_em=dados.get("expira_em"),
            revogado_em=dados.get("revogado_em"),
        )

    def __str__(self) -> str:
        return (
            f"ConviteProjeto[id={self.id}, projeto_id={self.projeto_id}, "
            f"expira_em={self.expira_em!r}, revogado_em={self.revogado_em!r}]"
        )

    def __repr__(self) -> str:
        return (
            f"ConviteProjeto(id={self.id!r}, projeto_id={self.projeto_id!r}, "
            f"criado_em={self.criado_em!r}, expira_em={self.expira_em!r}, "
            f"revogado_em={self.revogado_em!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ConviteProjeto):
            return NotImplemented
        return self.id == other.id
