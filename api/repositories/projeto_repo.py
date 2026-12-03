import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError

from api.banco import Sessao
from api.models.participante import ParticipanteProjeto
from api.models.perfil import Perfil
from api.models.projeto import Projeto

logger = logging.getLogger(__name__)


class ProjetoRepo:
    def inserir(self, dados: dict) -> Projeto:
        agora = datetime.now(tz=timezone.utc)
        projeto = Projeto(
            id=dados.get("id", uuid.uuid4()),
            lider_id=dados["lider_id"],
            nome=dados["nome"],
            categoria=dados["categoria"],
            resumo=dados.get("resumo"),
            palavras_chave=dados.get("palavras_chave"),
            introducao=dados.get("introducao"),
            objetivo_geral=dados.get("objetivo_geral"),
            objetivos_especificos=dados.get("objetivos_especificos"),
            metodologia=dados.get("metodologia"),
            cronograma=dados.get("cronograma"),
            resultados_esperados=dados.get("resultados_esperados"),
            referencias_bibliograficas=dados.get("referencias_bibliograficas"),
            status=dados.get("status", "rascunho"),
            criado_em=agora,
            atualizado_em=agora,
        )
        sessao = Sessao()
        try:
            sessao.add(projeto)
            sessao.commit()
        except IntegrityError:
            sessao.rollback()
            raise
        except Exception:
            sessao.rollback()
            raise
        return projeto

    def buscar_por_id(self, projeto_id: uuid.UUID) -> Projeto | None:
        sessao = Sessao()
        return sessao.get(Projeto, projeto_id)

    def travar_para_resgate(self, projeto_id: uuid.UUID) -> Projeto | None:
        sessao = Sessao()
        return sessao.scalar(
            select(Projeto).where(Projeto.id == projeto_id).with_for_update()
        )

    def listar_por_lider(self, lider_id: uuid.UUID) -> list[Projeto]:
        sessao = Sessao()
        consulta = (
            select(Projeto)
            .where(Projeto.lider_id == lider_id)
            .order_by(Projeto.criado_em.desc(), Projeto.id.desc())
        )
        return list(sessao.scalars(consulta))

    def listar_por_participante(self, usuario_id: uuid.UUID) -> list[Projeto]:
        sessao = Sessao()
        consulta = (
            select(Projeto)
            .join(
                ParticipanteProjeto,
                ParticipanteProjeto.projeto_id == Projeto.id,
            )
            .where(
                ParticipanteProjeto.usuario_id == usuario_id,
                ParticipanteProjeto.status_convite == "aceito",
            )
            .order_by(Projeto.criado_em.desc(), Projeto.id.desc())
        )
        return list(sessao.scalars(consulta))

    def buscar_por_nome(
        self, usuario_id: uuid.UUID, nome: str, limite: int = 3
    ) -> list[Projeto]:
        sessao = Sessao()
        consulta = (
            select(Projeto)
            .outerjoin(
                ParticipanteProjeto,
                ParticipanteProjeto.projeto_id == Projeto.id,
            )
            .where(
                (Projeto.lider_id == usuario_id)
                | (
                    (ParticipanteProjeto.usuario_id == usuario_id)
                    & (ParticipanteProjeto.status_convite == "aceito")
                ),
                Projeto.nome.ilike(f"%{nome}%"),
            )
            .order_by(Projeto.criado_em.desc(), Projeto.id.desc())
            .limit(limite)
            .distinct()
        )
        return list(sessao.scalars(consulta))

    def contar_por_lider(self, lider_id: uuid.UUID) -> int:
        sessao = Sessao()
        consulta = (
            select(func.count())
            .select_from(Projeto)
            .where(Projeto.lider_id == lider_id)
        )
        return int(sessao.scalar(consulta) or 0)

    def atualizar(
        self, projeto_id: uuid.UUID, lider_id: uuid.UUID, dados: dict
    ) -> Projeto | None:
        valores = dict(dados)

        valores.pop("id", None)
        valores.pop("lider_id", None)
        if not valores:
            return self.buscar_por_id(projeto_id)
        sessao = Sessao()
        try:
            sessao.execute(
                update(Projeto)
                .where(
                    Projeto.id == projeto_id,
                    Projeto.lider_id == lider_id,
                )
                .values(**valores)
            )
            sessao.commit()
        except IntegrityError:
            sessao.rollback()
            raise
        except Exception:
            sessao.rollback()
            raise
        projeto = sessao.get(Projeto, projeto_id)
        if projeto is None:
            return None

        sessao.refresh(projeto)
        return projeto

    def deletar(self, projeto_id: uuid.UUID, lider_id: uuid.UUID) -> bool:
        sessao = Sessao()
        try:
            resultado = sessao.execute(
                delete(Projeto).where(
                    Projeto.id == projeto_id,
                    Projeto.lider_id == lider_id,
                )
            )
            removidas = resultado.rowcount
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return removidas > 0

    def listar_participantes(self, projeto_id: uuid.UUID) -> list[dict]:
        sessao = Sessao()
        consulta = (
            select(
                ParticipanteProjeto.id,
                ParticipanteProjeto.usuario_id,
                ParticipanteProjeto.status_convite,
                ParticipanteProjeto.data_entrada,
                Perfil.nome,
                Perfil.foto_perfil_url,
            )
            .join(Perfil, Perfil.id == ParticipanteProjeto.usuario_id)
            .where(
                ParticipanteProjeto.projeto_id == projeto_id,
                ParticipanteProjeto.status_convite != "lider",
            )
            .order_by(Perfil.nome)
        )
        participantes: list[dict] = []
        for row in sessao.execute(consulta):
            participantes.append(
                {
                    "id": str(row.id),
                    "usuario_id": str(row.usuario_id),
                    "nome": row.nome,
                    "foto_perfil_url": row.foto_perfil_url,
                    "status_convite": row.status_convite,
                    "data_entrada": (
                        row.data_entrada.isoformat()
                        if row.data_entrada is not None
                        else None
                    ),
                }
            )
        return participantes
