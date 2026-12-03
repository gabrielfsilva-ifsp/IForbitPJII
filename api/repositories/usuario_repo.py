import logging
import uuid

from sqlalchemy import select

from api.banco import Sessao
from api.models.users import Usuario

logger = logging.getLogger(__name__)


class UsuarioRepo:
    def buscar_por_email(self, email: str) -> Usuario | None:
        sessao = Sessao()
        return sessao.scalar(select(Usuario).where(Usuario.email == email))

    def buscar_por_id(self, usuario_id: uuid.UUID) -> Usuario | None:
        sessao = Sessao()
        return sessao.get(Usuario, usuario_id)

    def inserir(self, usuario: Usuario) -> Usuario:
        sessao = Sessao()
        try:
            sessao.add(usuario)
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        return usuario

    def atualizar(self, usuario: Usuario) -> None:
        sessao = Sessao()
        try:
            sessao.add(usuario)
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
