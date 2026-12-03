import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from api.banco import Base
from api.tipos_data import UTCDateTime

NIVEIS_MODELO = ("conceitual", "logico")

class ModeloDados(Base):
    __tablename__ = "modelos_dados"

    __table_args__ = (
        CheckConstraint(
            "nivel IN ('conceitual','logico')",
            name="modelos_dados_nivel_check",
        ),
        Index("idx_modelos_dados_projeto_nivel", "projeto_id", "nivel"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    projeto_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "projetos.id",
            ondelete="CASCADE",
            name="modelos_dados_projeto_id_fkey",
        ),
        nullable=False,
    )
    criado_por: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "perfis.id",
            ondelete="CASCADE",
            name="modelos_dados_criado_por_fkey",
        ),
        nullable=False,
    )
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    nivel: Mapped[str] = mapped_column(
        String(20), nullable=False, default="conceitual"
    )
    origem_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey(
            "modelos_dados.id",
            ondelete="CASCADE",
            name="modelos_dados_origem_id_fkey",
        ),
        nullable=True,
    )
    conteudo: Mapped[dict | None] = mapped_column(JSON)
    criado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    atualizado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)

    def __str__(self) -> str:
        return (
            f"ModeloDados[id={self.id}, nivel={self.nivel!r}, "
            f"nome={self.nome!r}]"
        )

    def __repr__(self) -> str:
        return (
            f"ModeloDados(id={self.id!r}, projeto_id={self.projeto_id!r}, "
            f"nivel={self.nivel!r}, nome={self.nome!r}, "
            f"origem_id={self.origem_id!r}, criado_em={self.criado_em!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ModeloDados):
            return NotImplemented
        return self.id == other.id
