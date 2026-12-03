import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Text,
    Uuid,
)
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import Mapped, mapped_column

from api.banco import Base
from api.tipos_data import UTCDateTime


class EntradaDiario(Base):
    __tablename__ = "entradas_diario"

    __table_args__ = (
        Index("idx_entradas_diario_projeto_data_criado", "projeto_id", "data", "criado_em"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    projeto_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("projetos.id", ondelete="CASCADE", name="entradas_diario_projeto_id_fkey"),
        nullable=False,
    )
    autor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("perfis.id", ondelete="CASCADE", name="entradas_diario_autor_id_fkey"),
        nullable=False,
    )
    data: Mapped[date] = mapped_column(Date, nullable=False)
    titulo: Mapped[str] = mapped_column(Text, nullable=False)

    texto_html: Mapped[str] = mapped_column(
        Text().with_variant(MEDIUMTEXT(), "mysql"), nullable=False
    )
    criado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    atualizado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)

    def __str__(self) -> str:
        return f"EntradaDiario[id={self.id}, projeto_id={self.projeto_id}, data={self.data!r}, titulo={self.titulo!r}]"

    def __repr__(self) -> str:
        return (
            f"EntradaDiario(id={self.id!r}, projeto_id={self.projeto_id!r}, "
            f"autor_id={self.autor_id!r}, data={self.data!r}, "
            f"titulo={self.titulo!r}, criado_em={self.criado_em!r}, "
            f"atualizado_em={self.atualizado_em!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, EntradaDiario):
            return NotImplemented
        return self.id == other.id


class AvaliacaoDiario(Base):
    __tablename__ = "avaliacoes_diario"

    __table_args__ = (
        CheckConstraint(
            "modelo IS NOT NULL AND modelo <> ''",
            name="avaliacoes_diario_modelo_check",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    projeto_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("projetos.id", ondelete="CASCADE", name="avaliacoes_diario_projeto_id_fkey"),
        nullable=False,
    )
    autor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("perfis.id", ondelete="CASCADE", name="avaliacoes_diario_autor_id_fkey"),
        nullable=False,
    )
    modelo: Mapped[str] = mapped_column(Text, nullable=False)
    conteudo: Mapped[str] = mapped_column(
        Text().with_variant(MEDIUMTEXT(), "mysql"), nullable=False
    )
    criado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)

    def __str__(self) -> str:
        return f"AvaliacaoDiario[id={self.id}, projeto_id={self.projeto_id}, modelo={self.modelo!r}]"

    def __repr__(self) -> str:
        return (
            f"AvaliacaoDiario(id={self.id!r}, projeto_id={self.projeto_id!r}, "
            f"autor_id={self.autor_id!r}, modelo={self.modelo!r}, "
            f"criado_em={self.criado_em!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, AvaliacaoDiario):
            return NotImplemented
        return self.id == other.id
