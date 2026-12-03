import logging
import uuid
from typing import Iterable

from sqlalchemy import select

from api.banco import Sessao
from api.models.perfil import Perfil
from api.utils.excecoes import AcessoNegadoError, IFOrbitError

logger = logging.getLogger(__name__)


class PerfilRepo:
    _CAMPOS_PERMITIDOS: tuple[str, ...] = ("nome", "foto_perfil_url", "bio")

    def buscar_por_id(self, perfil_id: uuid.UUID) -> Perfil | None:
        sessao = Sessao()
        return sessao.get(Perfil, perfil_id)

    def buscar_por_ids(
        self, perfil_ids: Iterable[uuid.UUID]
    ) -> dict[uuid.UUID, Perfil]:
        ids = list(dict.fromkeys(perfil_ids))
        if not ids:
            return {}
        sessao = Sessao()
        linhas = sessao.scalars(
            select(Perfil).where(Perfil.id.in_(ids))
        ).all()
        return {p.id: p for p in linhas}

    def inserir(self, perfil: Perfil) -> Perfil:
        sessao = Sessao()
        try:
            sessao.add(perfil)
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return perfil

    def atualizar(
        self, perfil: Perfil, campos_permitidos: Iterable[str] | None = None
    ) -> None:
        campos = (
            tuple(campos_permitidos)
            if campos_permitidos is not None
            else self._CAMPOS_PERMITIDOS
        )
        ilegais = sorted(set(campos) - set(self._CAMPOS_PERMITIDOS))
        if ilegais:
            raise AcessoNegadoError(
                f"Coluna não permitida na atualização de perfil: "
                f"{', '.join(ilegais)}."
            )

        sessao = Sessao()
        gerenciado = sessao.get(Perfil, perfil.id)
        if gerenciado is None:
            raise IFOrbitError("Perfil não encontrado ao atualizar.")

        if "nome" in campos:
            gerenciado.nome = perfil.nome
        if "foto_perfil_url" in campos:
            gerenciado.foto_perfil_url = perfil.foto_perfil_url
        if "bio" in campos:
            gerenciado.bio = perfil.bio

        try:
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
