import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    PrimaryKeyConstraint,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from api.banco import Base
from api.tipos_data import UTCDateTime


class TarefaProjeto(Base):
    __tablename__ = "tarefas_projeto"

    __table_args__ = (
        CheckConstraint(
            "coluna IN ('to_do','in_progress','review','blocked','done')",
            name="tarefas_projeto_coluna_check",
        ),
        CheckConstraint(
            "prioridade IN ('baixa','media','alta')",
            name="tarefas_projeto_prioridade_check",
        ),
        Index(
            "idx_tarefas_projeto_projeto_coluna_criado",
            "projeto_id",
            "coluna",
            "criado_em",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    projeto_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("projetos.id", ondelete="CASCADE", name="tarefas_projeto_projeto_id_fkey"),
        nullable=False,
    )
    historia_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey(
            "historias_usuario.id",
            ondelete="SET NULL",
            name="tarefas_projeto_historia_id_fkey",
        ),
        nullable=True,
    )
    criador_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("perfis.id", ondelete="CASCADE", name="tarefas_projeto_criador_id_fkey"),
        nullable=False,
    )
    coluna: Mapped[str] = mapped_column(String(20), nullable=False)
    prioridade: Mapped[str] = mapped_column(
        String(10), nullable=False, default="media"
    )
    titulo: Mapped[str] = mapped_column(Text, nullable=False)
    descricao: Mapped[str | None] = mapped_column(Text)
    prazo: Mapped[date | None] = mapped_column(Date)
    criado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    atualizado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)

    def __str__(self) -> str:
        return f"TarefaProjeto[id={self.id}, titulo={self.titulo!r}, coluna={self.coluna!r}, projeto_id={self.projeto_id!r}]"

    def __repr__(self) -> str:
        return (
            f"TarefaProjeto(id={self.id!r}, titulo={self.titulo!r}, "
            f"coluna={self.coluna!r}, prioridade={self.prioridade!r}, "
            f"prazo={self.prazo!r}, historia_id={self.historia_id!r}, "
            f"criador_id={self.criador_id!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, TarefaProjeto):
            return NotImplemented
        return self.id == other.id


class TarefaResponsavel(Base):
    __tablename__ = "tarefa_responsaveis"

    __table_args__ = (
        PrimaryKeyConstraint(
            "tarefa_id",
            "perfil_id",
            name="tarefa_responsaveis_pkey",
        ),
    )

    tarefa_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "tarefas_projeto.id",
            ondelete="CASCADE",
            name="tarefa_responsaveis_tarefa_id_fkey",
        ),
        nullable=False,
    )
    perfil_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "perfis.id",
            ondelete="CASCADE",
            name="tarefa_responsaveis_perfil_id_fkey",
        ),
        nullable=False,
    )

    def __str__(self) -> str:
        return f"TarefaResponsavel[tarefa_id={self.tarefa_id}, perfil_id={self.perfil_id}]"

    def __repr__(self) -> str:
        return (
            f"TarefaResponsavel(tarefa_id={self.tarefa_id!r}, "
            f"perfil_id={self.perfil_id!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, TarefaResponsavel):
            return NotImplemented
        return self.tarefa_id == other.tarefa_id and self.perfil_id == other.perfil_id
