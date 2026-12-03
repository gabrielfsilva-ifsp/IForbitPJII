import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import Mapped, mapped_column

from api.banco import Base
from api.tipos_data import UTCDateTime


class HistoriaUsuario(Base):
    __tablename__ = "historias_usuario"

    __table_args__ = (
        UniqueConstraint(
            "projeto_id",
            "codigo",
            name="historias_usuario_projeto_codigo_key",
        ),
        Index("idx_historias_usuario_projeto_criado", "projeto_id", "criado_em"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    projeto_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("projetos.id", ondelete="CASCADE", name="historias_usuario_projeto_id_fkey"),
        nullable=False,
    )
    criador_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("perfis.id", ondelete="CASCADE", name="historias_usuario_criador_id_fkey"),
        nullable=False,
    )
    codigo: Mapped[str] = mapped_column(String(8), nullable=False)
    titulo: Mapped[str] = mapped_column(Text, nullable=False)
    frase: Mapped[str] = mapped_column(Text, nullable=False)
    criterios: Mapped[str] = mapped_column(
        Text().with_variant(MEDIUMTEXT(), "mysql"), nullable=False
    )
    descricao: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(20),
        CheckConstraint(
            "status IN ('pendente','ativa','concluida')",
            name="historias_usuario_status_check",
        ),
        nullable=False,
    )
    criado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    atualizado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)

    def __str__(self) -> str:
        return f"HistoriaUsuario[id={self.id}, codigo={self.codigo!r}, projeto_id={self.projeto_id!r}, status={self.status!r}]"

    def __repr__(self) -> str:
        return (
            f"HistoriaUsuario(id={self.id!r}, codigo={self.codigo!r}, "
            f"titulo={self.titulo!r}, status={self.status!r}, "
            f"projeto_id={self.projeto_id!r}, criador_id={self.criador_id!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, HistoriaUsuario):
            return NotImplemented
        return self.id == other.id
