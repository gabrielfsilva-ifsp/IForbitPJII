import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, select, update

from api.banco import Sessao
from api.models.avaliacao import Avaliacao

logger = logging.getLogger(__name__)

class AvaliacaoRepo:
    def criar(
        self,
        usuario_id: uuid.UUID,
        projeto_id: uuid.UUID,
        modelo: str,
    ) -> Avaliacao:
        agora = datetime.now(tz=timezone.utc)
        row = Avaliacao(
            id=uuid.uuid4(),
            usuario_id=usuario_id,
            projeto_id=projeto_id,
            modelo=modelo,
            estado="pendente",
            rodada=0,
            criado_em=agora,
            atualizado_em=agora,
        )
        sessao = Sessao()
        sessao.add(row)
        sessao.commit()
        return row

    def buscar_por_id_e_usuario(
        self, avaliacao_id: uuid.UUID, usuario_id: uuid.UUID
    ) -> Avaliacao | None:
        return Sessao().scalar(
            select(Avaliacao).where(
                Avaliacao.id == avaliacao_id, Avaliacao.usuario_id == usuario_id
            )
        )

    def listar_por_usuario(
        self, usuario_id: uuid.UUID, limite: int = 30
    ) -> list[Avaliacao]:
        resultado = Sessao().execute(
            select(Avaliacao)
            .where(Avaliacao.usuario_id == usuario_id)
            .order_by(Avaliacao.criado_em.desc())
            .limit(limite)
        )
        return list(resultado.scalars().all())

    def atualizar_campos(
        self,
        avaliacao_id: uuid.UUID,
        usuario_id: uuid.UUID,
        **campos,
    ) -> int:
        if not campos:
            return 0
        campos["atualizado_em"] = datetime.now(tz=timezone.utc)
        resultado = Sessao().execute(
            update(Avaliacao)
            .where(
                Avaliacao.id == avaliacao_id, Avaliacao.usuario_id == usuario_id
            )
            .values(**campos)
        )
        Sessao().commit()
        return int(resultado.rowcount or 0)

    def ler_estado(self, avaliacao_id: uuid.UUID) -> tuple[str | None, int]:
        linha = Sessao().execute(
            select(Avaliacao.estado, Avaliacao.rodada).where(
                Avaliacao.id == avaliacao_id
            )
        ).first()
        if linha is None:
            return None, 0
        return linha.estado, int(linha.rodada or 0)

    def apagar(self, avaliacao_id: uuid.UUID, usuario_id: uuid.UUID) -> int:
        resultado = Sessao().execute(
            delete(Avaliacao).where(
                Avaliacao.id == avaliacao_id, Avaliacao.usuario_id == usuario_id
            )
        )
        Sessao().commit()
        return int(resultado.rowcount or 0)
