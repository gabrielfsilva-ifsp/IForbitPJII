import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from api.banco import Base
from api.tipos_data import UTCDateTime

if TYPE_CHECKING:
    from api.models.perfil import Perfil


class Usuario(Base):
    __tablename__ = "users"

    __table_args__ = (
        CheckConstraint("role IN ('estudante','admin')", name="users_role_check"),
        UniqueConstraint("email", name="users_email_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("perfis.id", ondelete="CASCADE", name="users_id_fkey"), primary_key=True
    )
    email: Mapped[str] = mapped_column(
        String(255, collation="utf8mb4_0900_as_ci"), nullable=False
    )
    senha_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False, default="estudante")
    email_confirmado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    senha_redefinida_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    ativo: Mapped[bool] = mapped_column(nullable=False, default=True)
    criado_em: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)

    perfil: Mapped["Perfil | None"] = relationship(back_populates="usuario")

    def __str__(self) -> str:
        return f"Usuario[id={self.id}, email={self.email!r}, role={self.role!r}]"

    def __repr__(self) -> str:
        return (
            f"Usuario(id={self.id!r}, email={self.email!r}, role={self.role!r}, "
            f"email_confirmado_em={self.email_confirmado_em!r}, "
            f"senha_redefinida_em={self.senha_redefinida_em!r}, "
            f"ativo={self.ativo!r}, criado_em={self.criado_em!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Usuario):
            return NotImplemented
        return self.id == other.id
