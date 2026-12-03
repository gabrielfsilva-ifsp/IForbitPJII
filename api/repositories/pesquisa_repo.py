import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update

from api.banco import Sessao
from api.models.pesquisa import Pesquisa

logger = logging.getLogger(__name__)

class PesquisaRepo:
    def criar(
        self,
        usuario_id: uuid.UUID,
        tema: str,
        preset: str,
        modelo: str,
    ) -> Pesquisa:
        agora = datetime.now(tz=timezone.utc)
        row = Pesquisa(
            id=uuid.uuid4(),
            usuario_id=usuario_id,
            tema=tema,
            preset=preset,
            modelo=modelo,
            estado="pendente",
            criado_em=agora,
            atualizado_em=agora,
        )
        sessao = Sessao()
        sessao.add(row)
        sessao.commit()
        return row

    def buscar_por_id_e_usuario(
        self, pesquisa_id: uuid.UUID, usuario_id: uuid.UUID
    ) -> Pesquisa | None:
        return Sessao().scalar(
            select(Pesquisa).where(
                Pesquisa.id == pesquisa_id, Pesquisa.usuario_id == usuario_id
            )
        )

    def listar_por_usuario(
        self, usuario_id: uuid.UUID, limite: int = 30
    ) -> list[Pesquisa]:
        resultado = Sessao().execute(
            select(Pesquisa)
            .where(Pesquisa.usuario_id == usuario_id)
            .order_by(Pesquisa.criado_em.desc())
            .limit(limite)
        )
        return list(resultado.scalars().all())

    def atualizar_campos(
        self,
        pesquisa_id: uuid.UUID,
        usuario_id: uuid.UUID,
        **campos,
    ) -> int:
        if not campos:
            return 0
        campos["atualizado_em"] = datetime.now(tz=timezone.utc)
        resultado = Sessao().execute(
            update(Pesquisa)
            .where(Pesquisa.id == pesquisa_id, Pesquisa.usuario_id == usuario_id)
            .values(**campos)
        )
        Sessao().commit()
        return int(resultado.rowcount or 0)

    def estado(self, pesquisa_id: uuid.UUID) -> str | None:
        return Sessao().scalar(
            select(Pesquisa.estado).where(Pesquisa.id == pesquisa_id)
        )

    def apagar(self, pesquisa_id: uuid.UUID, usuario_id: uuid.UUID) -> int:
        from sqlalchemy import delete

        resultado = Sessao().execute(
            delete(Pesquisa).where(
                Pesquisa.id == pesquisa_id, Pesquisa.usuario_id == usuario_id
            )
        )
        Sessao().commit()
        return int(resultado.rowcount or 0)
