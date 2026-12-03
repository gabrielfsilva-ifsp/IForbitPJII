import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select, tuple_, update

from api.banco import Sessao
from api.models.documentos import DocumentoProjeto

logger = logging.getLogger(__name__)


class DocumentoRepo:
    def criar(
        self,
        usuario_id: uuid.UUID,
        projeto_id: uuid.UUID,
        tipo: str,
        tamanho_bytes: int,
        resumo: str | None,
        url: str,
        nome_fisico: str,
    ) -> DocumentoProjeto:
        agora = datetime.now(tz=timezone.utc)
        documento = DocumentoProjeto(
            id=uuid.uuid4(),
            projeto_id=projeto_id,
            autor_id=usuario_id,
            tipo=tipo,
            tamanho_bytes=tamanho_bytes,
            resumo=resumo,
            url=url,
            criado_em=agora,
            estado="ativo",
        )
        sessao = Sessao()
        try:
            sessao.add(documento)
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return documento

    def listar_por_projeto(
        self,
        projeto_id: uuid.UUID,
        usuario_id: uuid.UUID | None = None,
        limite: int = 30,
        cursor: tuple[datetime, uuid.UUID] | None = None,
    ) -> list[DocumentoProjeto]:
        sessao = Sessao()
        consulta = select(DocumentoProjeto).where(
            DocumentoProjeto.projeto_id == projeto_id,
            DocumentoProjeto.estado == "ativo",
            DocumentoProjeto.criado_em.isnot(None),
        )
        if cursor is not None:
            consulta = consulta.where(
                tuple_(DocumentoProjeto.criado_em, DocumentoProjeto.id) < cursor
            )
        consulta = consulta.order_by(
            DocumentoProjeto.criado_em.desc(), DocumentoProjeto.id.desc()
        ).limit(limite)
        return list(sessao.scalars(consulta))

    def contar_por_projeto(self, projeto_id: uuid.UUID) -> int:
        sessao = Sessao()
        consulta = (
            select(func.count())
            .select_from(DocumentoProjeto)
            .where(
                DocumentoProjeto.projeto_id == projeto_id,
                DocumentoProjeto.estado == "ativo",
            )
        )
        return int(sessao.scalar(consulta) or 0)

    def buscar_por_id_com_posse(
        self, documento_id: uuid.UUID, usuario_id: uuid.UUID
    ) -> DocumentoProjeto | None:
        sessao = Sessao()
        consulta = select(DocumentoProjeto).where(
            DocumentoProjeto.id == documento_id,
            DocumentoProjeto.autor_id == usuario_id,
            DocumentoProjeto.estado == "ativo",
        )
        return sessao.scalar(consulta)

    def deletar(
        self, usuario_id: uuid.UUID, documento_id: uuid.UUID
    ) -> bool:
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                update(DocumentoProjeto)
                .where(
                    DocumentoProjeto.id == documento_id,
                    DocumentoProjeto.autor_id == usuario_id,
                    DocumentoProjeto.estado == "ativo",
                )
                .values(
                    estado="removido",
                )
            )
            removidas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return removidas > 0
