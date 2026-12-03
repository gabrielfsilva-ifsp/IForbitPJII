import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select, tuple_, update
from sqlalchemy.dialects.mysql import insert as mysql_insert

from api.banco import Sessao
from api.models.notificacao import Notificacao

logger = logging.getLogger(__name__)


class NotificacaoRepo:
    def contar_nao_lidas(self, usuario_id: uuid.UUID) -> int:
        sessao = Sessao()
        consulta = (
            select(func.count())
            .select_from(Notificacao)
            .where(
                Notificacao.usuario_id == usuario_id,
                Notificacao.lida.isnot(True),
            )
        )
        return int(sessao.scalar(consulta) or 0)

    def listar(
        self,
        usuario_id: uuid.UUID,
        limite: int = 30,
        cursor: tuple[datetime, uuid.UUID] | None = None,
    ) -> list[Notificacao]:
        sessao = Sessao()
        consulta = select(Notificacao).where(
            Notificacao.usuario_id == usuario_id,
            Notificacao.criado_em.isnot(None),
        )
        if cursor is not None:
            consulta = consulta.where(
                tuple_(Notificacao.criado_em, Notificacao.id) < cursor
            )
        consulta = consulta.order_by(
            Notificacao.criado_em.desc(), Notificacao.id.desc()
        ).limit(limite)
        return list(sessao.scalars(consulta))

    def marcar_lida(
        self, usuario_id: uuid.UUID, notificacao_id: uuid.UUID
    ) -> bool:
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                update(Notificacao)
                .where(
                    Notificacao.id == notificacao_id,
                    Notificacao.usuario_id == usuario_id,
                )
                .values(lida=True)
            )
            atualizadas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return atualizadas > 0

    def marcar_todas(self, usuario_id: uuid.UUID) -> int:
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                update(Notificacao)
                .where(
                    Notificacao.usuario_id == usuario_id,
                    Notificacao.lida.isnot(True),
                )
                .values(lida=True)
            )
            atualizadas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return int(atualizadas)

    def criar_notificacao(self, dados: dict) -> Notificacao:
        sessao = Sessao()
        try:
            candidata = Notificacao(
                id=dados.get("id", uuid.uuid4()),
                usuario_id=dados["usuario_id"],
                tipo=dados["tipo"],
                titulo=dados["titulo"],
                mensagem=dados["mensagem"],
                dados_extra=dados.get("dados_extra"),
                criado_em=datetime.now(tz=timezone.utc),
            )
            if dados["tipo"] == "mensagem_chat":
                insere = mysql_insert(Notificacao).values(
                    id=candidata.id,
                    usuario_id=candidata.usuario_id,
                    tipo=candidata.tipo,
                    titulo=candidata.titulo,
                    mensagem=candidata.mensagem,
                    dados_extra=candidata.dados_extra,
                    criado_em=candidata.criado_em,
                )
                stmt = insere.on_duplicate_key_update(
                    id=insere.inserted.id,
                )
                sessao.execute(stmt)
            else:
                sessao.add(candidata)
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return candidata

    def buscar_por_tipo_e_referencia(
        self, usuario_id: uuid.UUID, tipo: str, referencia_id: uuid.UUID
    ) -> Notificacao | None:
        sessao = Sessao()
        consulta = (
            select(Notificacao)
            .where(
                Notificacao.usuario_id == usuario_id,
                Notificacao.tipo == tipo,
                Notificacao.dados_extra["referencia_id"].as_string()
                == str(referencia_id),
            )
            .order_by(Notificacao.criado_em.desc(), Notificacao.id.desc())
            .limit(1)
        )
        return sessao.scalar(consulta)

    def atualizar_notificacao(
        self,
        usuario_id: uuid.UUID,
        notificacao_id: uuid.UUID,
        mensagem: str,
        lida: bool = False,
    ) -> bool:
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                update(Notificacao)
                .where(
                    Notificacao.id == notificacao_id,
                    Notificacao.usuario_id == usuario_id,
                )
                .values(mensagem=mensagem, lida=lida)
            )
            atualizadas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return atualizadas > 0
