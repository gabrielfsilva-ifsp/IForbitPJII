from sqlalchemy import Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from api.banco import Base


class LimitesIA(Base):
    __tablename__ = "limites_ia"
    __table_args__ = (
        UniqueConstraint("nome_recurso", name="limites_ia_nome_recurso_key"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    nome_recurso: Mapped[str] = mapped_column(String(100), nullable=False)
    limite_dia: Mapped[int] = mapped_column(Integer, nullable=False)

    def __str__(self) -> str:
        return (
            f"LimitesIA[id={self.id}, nome_recurso={self.nome_recurso!r}, "
            f"limite_dia={self.limite_dia}]"
        )

    def __repr__(self) -> str:
        return (
            f"LimitesIA(id={self.id!r}, nome_recurso={self.nome_recurso!r}, "
            f"limite_dia={self.limite_dia!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, LimitesIA):
            return NotImplemented
        return self.id == other.id
