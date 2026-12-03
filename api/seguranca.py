import functools
import logging
import uuid

from flask import g, session

from api.repositories import PerfilRepo, UsuarioRepo

logger = logging.getLogger(__name__)


def extrair_usuario_sessao() -> dict | None:
    if hasattr(g, "usuario"):
        return g.usuario

    g.usuario = None
    usuario_id = session.get("usuario_id")
    if not usuario_id:
        return None

    try:
        usuario = UsuarioRepo().buscar_por_id(uuid.UUID(str(usuario_id)))
        if usuario is None or not usuario.ativo:
            session.clear()
            return None

        perfil = PerfilRepo().buscar_por_id(usuario.id)
        g.usuario = {
            "id": str(usuario.id),
            "email": usuario.email,
            "nome": perfil.nome if perfil else "",
            "foto_perfil_url": perfil.foto_perfil_url if perfil else None,
            "bio": perfil.bio if perfil else None,
            "role": usuario.role,
        }
        return g.usuario
    except Exception:
        logger.exception("Erro ao extrair usuário da sessão (api v2.0)")
        g.usuario = None
        return None


def login_obrigatorio(f):
    @functools.wraps(f)
    def wrapper(*args, **kwargs):
        if extrair_usuario_sessao() is None:
            return {"erro": "Login necessário.", "codigo": "AUTH"}, 401
        return f(*args, **kwargs)

    return wrapper


def admin_obrigatorio(f):
    @functools.wraps(f)
    def wrapper(*args, **kwargs):
        usuario = extrair_usuario_sessao()
        if usuario is None:
            return {"erro": "Login necessário.", "codigo": "AUTH"}, 401
        if usuario["role"] != "admin":
            return {
                "erro": "Acesso restrito a administradores.",
                "codigo": "PERMISSAO",
            }, 403
        return f(*args, **kwargs)

    return wrapper
