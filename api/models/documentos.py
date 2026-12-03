from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from api.banco import Base
from api.tipos_data import UTCDateTime


class DocumentoProjeto(Base):
    __tablename__ = "documentos_projeto"

    __table_args__ = (
        CheckConstraint(
            "estado IN ('ativo','removido')",
            name="documentos_projeto_estado_check",
        ),
        Index(
            "idx_documentos_projeto_projeto_criado_em",
            "projeto_id",
            "criado_em",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    projeto_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "projetos.id",
            ondelete="CASCADE",
            name="documentos_projeto_projeto_id_fkey",
        ),
        nullable=False,
    )
    autor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "perfis.id",
            ondelete="CASCADE",
            name="documentos_projeto_autor_id_fkey",
        ),
        nullable=False,
    )
    tipo: Mapped[str] = mapped_column(String(50), nullable=False)
    tamanho_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    resumo: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    criado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    estado: Mapped[str] = mapped_column(String(30), nullable=False)

    def __str__(self) -> str:
        return (
            f"DocumentoProjeto[id={self.id}, projeto_id={self.projeto_id}, "
            f"tipo={self.tipo!r}, estado={self.estado!r}]"
        )

    def __repr__(self) -> str:
        return (
            f"DocumentoProjeto(id={self.id!r}, projeto_id={self.projeto_id!r}, "
            f"autor_id={self.autor_id!r}, tipo={self.tipo!r}, "
            f"tamanho_bytes={self.tamanho_bytes!r}, resumo={self.resumo!r}, "
            f"url={self.url!r}, criado_em={self.criado_em!r}, "
            f"estado={self.estado!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, DocumentoProjeto):
            return NotImplemented
        return self.id == other.id
