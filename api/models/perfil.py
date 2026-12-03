import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from api.banco import Base
from api.tipos_data import UTCDateTime

if TYPE_CHECKING:
    from api.models.users import Usuario


class Perfil(Base):
    __tablename__ = "perfis"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)

    nome: Mapped[str] = mapped_column(
        Text(collation="utf8mb4_0900_as_ci"), nullable=False
    )
    foto_perfil_url: Mapped[str | None] = mapped_column(Text)
    bio: Mapped[str | None] = mapped_column(Text)
    data_criacao: Mapped[datetime | None] = mapped_column(UTCDateTime)

    usuario: Mapped["Usuario | None"] = relationship(
        back_populates="perfil", uselist=False
    )

    def __str__(self) -> str:
        return f"Perfil[id={self.id}, nome={self.nome!r}]"

    def __repr__(self) -> str:
        return (
            f"Perfil(id={self.id!r}, nome={self.nome!r}, "
            f"foto_perfil_url={self.foto_perfil_url!r}, bio={self.bio!r}, "
            f"data_criacao={self.data_criacao!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Perfil):
            return NotImplemented
        return self.id == other.id
