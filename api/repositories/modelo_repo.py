import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, select, update

from api.banco import Sessao
from api.models.modelo_dados import ModeloDados

logger = logging.getLogger(__name__)

class ModeloRepo:
    def criar(
        self,
        projeto_id: uuid.UUID,
        usuario_id: uuid.UUID,
        nome: str,
        nivel: str,
        conteudo: dict,
        origem_id: uuid.UUID | None = None,
    ) -> ModeloDados:
        agora = datetime.now(tz=timezone.utc)
        row = ModeloDados(
            id=uuid.uuid4(),
            projeto_id=projeto_id,
            criado_por=usuario_id,
            nome=nome,
            nivel=nivel,
            origem_id=origem_id,
            conteudo=conteudo,
            criado_em=agora,
            atualizado_em=agora,
        )
        sessao = Sessao()
        sessao.add(row)
        sessao.commit()
        return row

    def listar_por_projeto(
        self, projeto_id: uuid.UUID, limite: int = 60
    ) -> list[ModeloDados]:
        sessao = Sessao()
        linhas = (
            sessao.execute(
                select(ModeloDados)
                .where(ModeloDados.projeto_id == projeto_id)
                .order_by(ModeloDados.criado_em.desc())
                .limit(limite)
            )
            .scalars()
            .all()
        )
        return list(linhas)

    def buscar_por_id_e_projeto(
        self, modelo_id: uuid.UUID, projeto_id: uuid.UUID
    ) -> ModeloDados | None:
        sessao = Sessao()
        return sessao.execute(
            select(ModeloDados).where(
                ModeloDados.id == modelo_id,
                ModeloDados.projeto_id == projeto_id,
            )
        ).scalar_one_or_none()

    def atualizar(
        self,
        modelo_id: uuid.UUID,
        projeto_id: uuid.UUID,
        campos: dict,
    ) -> ModeloDados | None:
        agora = datetime.now(tz=timezone.utc)
        valores = dict(campos)
        valores["atualizado_em"] = agora
        sessao = Sessao()
        resultado = sessao.execute(
            update(ModeloDados)
            .where(
                ModeloDados.id == modelo_id,
                ModeloDados.projeto_id == projeto_id,
            )
            .values(**valores)
        )
        sessao.commit()
        if resultado.rowcount == 0:
            return None
        return self.buscar_por_id_e_projeto(modelo_id, projeto_id)

    def apagar(self, modelo_id: uuid.UUID, projeto_id: uuid.UUID) -> bool:
        sessao = Sessao()
        resultado = sessao.execute(
            delete(ModeloDados).where(
                ModeloDados.id == modelo_id,
                ModeloDados.projeto_id == projeto_id,
            )
        )
        sessao.commit()
        return resultado.rowcount > 0
