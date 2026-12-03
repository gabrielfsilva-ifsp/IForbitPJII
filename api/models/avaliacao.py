import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    Float,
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

ESTADOS_AVALIACAO = ("pendente", "em_andamento", "concluida", "falha")

class Avaliacao(Base):
    __tablename__ = "avaliacoes"

    __table_args__ = (
        CheckConstraint(
            "estado IN ('pendente','em_andamento','concluida','falha')",
            name="avaliacoes_estado_check",
        ),
        Index("idx_avaliacoes_usuario_criado_em", "usuario_id", "criado_em"),
        Index("idx_avaliacoes_projeto_id", "projeto_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "perfis.id",
            ondelete="CASCADE",
            name="avaliacoes_usuario_id_fkey",
        ),
        nullable=False,
    )
    projeto_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "projetos.id",
            ondelete="CASCADE",
            name="avaliacoes_projeto_id_fkey",
        ),
        nullable=False,
    )
    estado: Mapped[str] = mapped_column(String(20), nullable=False, default="pendente")
    rodada: Mapped[int] = mapped_column(default=0)
    discussao: Mapped[str | None] = mapped_column(
        Text().with_variant(MEDIUMTEXT(), "mysql")
    )
    nota_valor: Mapped[float | None] = mapped_column(Float)
    nota: Mapped[str | None] = mapped_column(
        Text().with_variant(MEDIUMTEXT(), "mysql")
    )
    modelo: Mapped[str] = mapped_column(String(40), nullable=False)
    erro: Mapped[str | None] = mapped_column(Text)
    criado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    atualizado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)

    def __str__(self) -> str:
        return (
            f"Avaliacao[id={self.id}, estado={self.estado!r}, "
            f"projeto_id={self.projeto_id}]"
        )

    def __repr__(self) -> str:
        return (
            f"Avaliacao(id={self.id!r}, usuario_id={self.usuario_id!r}, "
            f"projeto_id={self.projeto_id!r}, estado={self.estado!r}, "
            f"rodada={self.rodada!r}, nota_valor={self.nota_valor!r}, "
            f"modelo={self.modelo!r}, criado_em={self.criado_em!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Avaliacao):
            return NotImplemented
        return self.id == other.id
