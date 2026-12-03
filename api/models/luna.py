import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import Mapped, mapped_column

from api.banco import Base
from api.tipos_data import UTCDateTime


class ChatLuna(Base):
    __tablename__ = "chats_luna"

    __table_args__ = (
        Index("idx_chats_luna_usuario_id", "usuario_id"),
        Index("idx_chats_luna_projeto_id", "projeto_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("perfis.id", ondelete="CASCADE", name="chats_luna_usuario_id_fkey"), nullable=False
    )
    projeto_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("projetos.id", ondelete="CASCADE", name="chats_luna_projeto_id_fkey"),
        nullable=True,
    )
    titulo: Mapped[str | None] = mapped_column(Text, default="Nova Conversa")
    thinking_level: Mapped[str | None] = mapped_column(
        String(20), default="high"
    )
    criado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    atualizado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    modelo: Mapped[str] = mapped_column(Text, nullable=False, default="gemini4")
    bloqueado: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    def __str__(self) -> str:
        return f"ChatLuna[id={self.id}, titulo={self.titulo!r}, bloqueado={self.bloqueado}]"

    def __repr__(self) -> str:
        return (
            f"ChatLuna(id={self.id!r}, usuario_id={self.usuario_id!r}, "
            f"titulo={self.titulo!r}, thinking_level={self.thinking_level!r}, "
            f"modelo={self.modelo!r}, bloqueado={self.bloqueado!r}, "
            f"criado_em={self.criado_em!r}, atualizado_em={self.atualizado_em!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ChatLuna):
            return NotImplemented
        return self.id == other.id


class HistoricoLuna(Base):
    __tablename__ = "historico_luna"

    __table_args__ = (
        CheckConstraint(
            "role IN ('user','assistant')",
            name="historico_luna_role_check",
        ),
        Index("idx_historico_luna_chat_id", "chat_id"),
        Index("idx_historico_luna_criado", "usuario_id", "criado_em"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("perfis.id", ondelete="CASCADE", name="historico_luna_usuario_id_fkey"),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String(15), nullable=False)

    conteudo: Mapped[str] = mapped_column(
        Text().with_variant(MEDIUMTEXT(), "mysql"), nullable=False
    )
    arquivo_url: Mapped[str | None] = mapped_column(Text)
    arquivo_tipo: Mapped[str | None] = mapped_column(String(50))
    thinking_level: Mapped[str | None] = mapped_column(String(10), default="high")
    criado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    chat_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("chats_luna.id", ondelete="CASCADE", name="historico_luna_chat_id_fkey")
    )
    thinking_process: Mapped[str | None] = mapped_column(
        Text().with_variant(MEDIUMTEXT(), "mysql")
    )
    tokens_entrada: Mapped[int | None] = mapped_column(Integer)
    tokens_saida: Mapped[int | None] = mapped_column(Integer)
    modelo_usado: Mapped[str | None] = mapped_column(Text)
    thought_signature: Mapped[str | None] = mapped_column(Text)

    def __str__(self) -> str:
        return (
            f"HistoricoLuna[id={self.id}, role={self.role!r}, "
            f"chat_id={self.chat_id}]"
        )

    def __repr__(self) -> str:
        return (
            f"HistoricoLuna(id={self.id!r}, usuario_id={self.usuario_id!r}, "
            f"role={self.role!r}, chat_id={self.chat_id!r}, "
            f"thinking_level={self.thinking_level!r}, "
            f"tokens_entrada={self.tokens_entrada!r}, "
            f"tokens_saida={self.tokens_saida!r}, "
            f"modelo_usado={self.modelo_usado!r}, criado_em={self.criado_em!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, HistoricoLuna):
            return NotImplemented
        return self.id == other.id


class UsoDiarioIA(Base):
    __tablename__ = "uso_diario_ia"

    __table_args__ = (
        Index(
            "idx_uso_diario_ia_usuario_dia", "usuario_id", "tipo_uso", "criado_em"
        ),
        Index(
            "idx_uso_ia_usuario_tipo_dia", "usuario_id", "tipo_uso", "criado_em"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("perfis.id", ondelete="CASCADE", name="uso_diario_ia_usuario_id_fkey"), nullable=False
    )

    tipo_uso: Mapped[str] = mapped_column(String(50), nullable=False)
    criado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)

    def __str__(self) -> str:
        return f"UsoDiarioIA[id={self.id}, usuario_id={self.usuario_id}, tipo_uso={self.tipo_uso!r}]"

    def __repr__(self) -> str:
        return (
            f"UsoDiarioIA(id={self.id!r}, usuario_id={self.usuario_id!r}, "
            f"tipo_uso={self.tipo_uso!r}, criado_em={self.criado_em!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, UsoDiarioIA):
            return NotImplemented
        return self.id == other.id


class PedidoAprovacao(Base):
    __tablename__ = "pedidos_aprovacao"

    __table_args__ = (
        CheckConstraint(
            "estado IN ('pendente','aprovado','recusado')",
            name="pedidos_aprovacao_estado_check",
        ),
        Index(
            "idx_pedidos_aprovacao_solicitante_criado_em",
            "solicitante_id",
            "criado_em",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    solicitante_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "perfis.id",
            ondelete="CASCADE",
            name="pedidos_aprovacao_solicitante_id_fkey",
        ),
        nullable=False,
    )
    estado: Mapped[str] = mapped_column(String(30), nullable=False)
    ferramenta: Mapped[str | None] = mapped_column(Text)
    alvo: Mapped[str | None] = mapped_column(Text)
    resumo: Mapped[str | None] = mapped_column(Text)
    preview: Mapped[dict | None] = mapped_column(JSON)
    chat_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("chats_luna.id", ondelete="CASCADE", name="pedidos_aprovacao_chat_id_fkey")
    )
    criado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    resolvido_em: Mapped[datetime | None] = mapped_column(UTCDateTime)

    def __str__(self) -> str:
        return (
            f"PedidoAprovacao[id={self.id}, solicitante_id={self.solicitante_id}, "
            f"estado={self.estado!r}, ferramenta={self.ferramenta!r}]"
        )

    def __repr__(self) -> str:
        return (
            f"PedidoAprovacao(id={self.id!r}, solicitante_id={self.solicitante_id!r}, "
            f"estado={self.estado!r}, ferramenta={self.ferramenta!r}, alvo={self.alvo!r}, "
            f"resumo={self.resumo!r}, preview={self.preview!r}, "
            f"criado_em={self.criado_em!r}, resolvido_em={self.resolvido_em!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, PedidoAprovacao):
            return NotImplemented
        return self.id == other.id
