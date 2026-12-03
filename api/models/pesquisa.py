import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    Text,
    Uuid,
)
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import Mapped, mapped_column

from api.banco import Base
from api.tipos_data import UTCDateTime

ESTADOS_PESQUISA = (
    "pendente",
    "planejando",
    "pesquisando",
    "redigindo",
    "concluida",
    "falha",
    "abortada",
)

class Pesquisa(Base):
    __tablename__ = "pesquisas"

    __table_args__ = (
        CheckConstraint(
            "estado IN ('pendente','planejando','pesquisando','redigindo',"
            "'concluida','falha','abortada')",
            name="pesquisas_estado_check",
        ),
        Index("idx_pesquisas_usuario_criado_em", "usuario_id", "criado_em"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "perfis.id",
            ondelete="CASCADE",
            name="pesquisas_usuario_id_fkey",
        ),
        nullable=False,
    )
    tema: Mapped[str] = mapped_column(Text, nullable=False)
    preset: Mapped[str] = mapped_column(String(40), nullable=False)
    estado: Mapped[str] = mapped_column(String(20), nullable=False, default="pendente")
    plano: Mapped[dict | None] = mapped_column(JSON)
    artigo: Mapped[str | None] = mapped_column(
        Text().with_variant(MEDIUMTEXT(), "mysql")
    )
    fontes: Mapped[list | None] = mapped_column(JSON)
    modelo: Mapped[str] = mapped_column(String(40), nullable=False)
    erro: Mapped[str | None] = mapped_column(Text)
    criado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    atualizado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)

    def __str__(self) -> str:
        return f"Pesquisa[id={self.id}, estado={self.estado!r}, tema={self.tema!r}]"

    def __repr__(self) -> str:
        return (
            f"Pesquisa(id={self.id!r}, usuario_id={self.usuario_id!r}, "
            f"tema={self.tema!r}, preset={self.preset!r}, estado={self.estado!r}, "
            f"modelo={self.modelo!r}, criado_em={self.criado_em!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Pesquisa):
            return NotImplemented
        return self.id == other.id
