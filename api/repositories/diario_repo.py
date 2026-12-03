import logging
import uuid
from datetime import date, datetime, timezone

from sqlalchemy import delete, select, tuple_, update

from api.banco import Sessao
from api.models.diario import AvaliacaoDiario, EntradaDiario

logger = logging.getLogger(__name__)


class DiarioRepo:
    def criar_entrada(
        self,
        usuario_id: uuid.UUID,
        projeto_id: uuid.UUID,
        data: date,
        titulo: str,
        texto_html: str,
    ) -> EntradaDiario:
        agora = datetime.now(tz=timezone.utc)
        entrada = EntradaDiario(
            id=uuid.uuid4(),
            projeto_id=projeto_id,
            autor_id=usuario_id,
            data=data,
            titulo=titulo,
            texto_html=texto_html,
            criado_em=agora,
            atualizado_em=agora,
        )
        sessao = Sessao()
        try:
            sessao.add(entrada)
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return entrada

    def listar_entradas(
        self,
        projeto_id: uuid.UUID,
        usuario_id: uuid.UUID,
        limite: int = 30,
        cursor: tuple[datetime, uuid.UUID] | None = None,
    ) -> list[EntradaDiario]:
        sessao = Sessao()
        consulta = select(EntradaDiario).where(
            EntradaDiario.projeto_id == projeto_id,
            EntradaDiario.criado_em.isnot(None),
        )
        if cursor is not None:
            consulta = consulta.where(
                tuple_(EntradaDiario.criado_em, EntradaDiario.id) < cursor
            )
        consulta = consulta.order_by(
            EntradaDiario.criado_em.desc(), EntradaDiario.id.desc()
        ).limit(limite)
        return list(sessao.scalars(consulta))

    def obter_entrada(
        self, usuario_id: uuid.UUID, entrada_id: uuid.UUID
    ) -> EntradaDiario | None:
        sessao = Sessao()
        consulta = select(EntradaDiario).where(
            EntradaDiario.id == entrada_id,
            EntradaDiario.autor_id == usuario_id,
        )
        return sessao.scalar(consulta)

    def atualizar_entrada(
        self,
        usuario_id: uuid.UUID,
        entrada_id: uuid.UUID,
        data: date | None = None,
        titulo: str | None = None,
        texto_html: str | None = None,
    ) -> bool:
        valores: dict = {"atualizado_em": datetime.now(tz=timezone.utc)}
        if data is not None:
            valores["data"] = data
        if titulo is not None:
            valores["titulo"] = titulo
        if texto_html is not None:
            valores["texto_html"] = texto_html

        sessao = Sessao()
        try:
            resultado = sessao.execute(
                update(EntradaDiario)
                .where(
                    EntradaDiario.id == entrada_id,
                    EntradaDiario.autor_id == usuario_id,
                )
                .values(**valores)
            )
            atualizadas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return atualizadas > 0

    def deletar_entrada(self, usuario_id: uuid.UUID, entrada_id: uuid.UUID) -> bool:
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                delete(EntradaDiario).where(
                    EntradaDiario.id == entrada_id,
                    EntradaDiario.autor_id == usuario_id,
                )
            )
            excluidas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return excluidas > 0

    def criar_avaliacao(
        self,
        usuario_id: uuid.UUID,
        projeto_id: uuid.UUID,
        modelo: str,
        conteudo: str,
    ) -> AvaliacaoDiario:
        agora = datetime.now(tz=timezone.utc)
        avaliacao = AvaliacaoDiario(
            id=uuid.uuid4(),
            projeto_id=projeto_id,
            autor_id=usuario_id,
            modelo=modelo,
            conteudo=conteudo,
            criado_em=agora,
        )
        sessao = Sessao()
        try:
            sessao.add(avaliacao)
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return avaliacao

    def obter_ultima_avaliacao(
        self, usuario_id: uuid.UUID, projeto_id: uuid.UUID
    ) -> AvaliacaoDiario | None:
        sessao = Sessao()
        consulta = (
            select(AvaliacaoDiario)
            .where(
                AvaliacaoDiario.projeto_id == projeto_id,
                AvaliacaoDiario.autor_id == usuario_id,
            )
            .order_by(AvaliacaoDiario.criado_em.desc())
            .limit(1)
        )
        return sessao.scalar(consulta)
