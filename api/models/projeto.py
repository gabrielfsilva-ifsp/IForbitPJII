import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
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


class Projeto(Base):
    __tablename__ = "projetos"

    __table_args__ = (
        UniqueConstraint("lider_id", "nome", name="projeto_nome_unico_por_lider"),
        CheckConstraint(
            "status IN ('rascunho','em_andamento','concluido','arquivado')",
            name="projetos_status_check",
        ),
        Index("idx_projetos_lider_id", "lider_id"),
        Index("idx_projetos_criado_em", "criado_em"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    lider_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("perfis.id", ondelete="CASCADE", name="projetos_lider_id_fkey"), nullable=False
    )

    nome: Mapped[str] = mapped_column(
        String(255, collation="utf8mb4_0900_as_ci"), nullable=False
    )
    categoria: Mapped[str] = mapped_column(String(255), nullable=False)
    resumo: Mapped[str | None] = mapped_column(
        Text(collation="utf8mb4_0900_as_ci")
    )
    palavras_chave: Mapped[str | None] = mapped_column(
        Text(collation="utf8mb4_0900_as_ci")
    )

    introducao: Mapped[str | None] = mapped_column(
        Text().with_variant(MEDIUMTEXT(), "mysql")
    )
    objetivo_geral: Mapped[str | None] = mapped_column(
        Text().with_variant(MEDIUMTEXT(), "mysql")
    )
    objetivos_especificos: Mapped[list | None] = mapped_column(JSON)
    metodologia: Mapped[str | None] = mapped_column(
        Text().with_variant(MEDIUMTEXT(), "mysql")
    )
    cronograma: Mapped[dict | None] = mapped_column(JSON)
    resultados_esperados: Mapped[str | None] = mapped_column(
        Text().with_variant(MEDIUMTEXT(), "mysql")
    )
    referencias_bibliograficas: Mapped[str | None] = mapped_column(
        Text().with_variant(MEDIUMTEXT(), "mysql")
    )
    status: Mapped[str | None] = mapped_column(String(50), default="rascunho")
    criado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    atualizado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    pensamento_ia: Mapped[str | None] = mapped_column(
        Text().with_variant(MEDIUMTEXT(), "mysql")
    )

    def __str__(self) -> str:
        return f"Projeto[id={self.id}, nome={self.nome!r}, status={self.status!r}]"

    def __repr__(self) -> str:
        return (
            f"Projeto(id={self.id!r}, lider_id={self.lider_id!r}, "
            f"nome={self.nome!r}, categoria={self.categoria!r}, "
            f"status={self.status!r}, criado_em={self.criado_em!r}, "
            f"atualizado_em={self.atualizado_em!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Projeto):
            return NotImplemented
        return self.id == other.id
