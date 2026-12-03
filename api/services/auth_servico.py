import logging
import uuid
from datetime import datetime, timezone

import bcrypt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from sqlalchemy.exc import IntegrityError

from api.erros import EmailDuplicadoError, TokenInvalidoError, ValidacaoError
from api.models.perfil import Perfil
from api.models.users import Usuario
from api.repositories import PerfilRepo, UsuarioRepo
from api.services.email_servico import enviar_email_confirmacao, enviar_email_recuperacao
from api.services.token_servico import (
    emitido_em_aceito,
    gerar_token_confirmacao,
    gerar_token_reset,
    validar_token_confirmacao,
    validar_token_reset,
)

logger = logging.getLogger(__name__)

_ph = PasswordHasher()

_HASH_FANTASMA = _ph.hash("if-orbit-fantasma-anti-timing")


def _agora_utc() -> datetime:
    return datetime.now(timezone.utc)


def _normalizar_email(email: str) -> str:
    return (email or "").strip().lower()


def _validar_senha(senha: str) -> None:
    if not isinstance(senha, str) or not senha:
        raise ValidacaoError("A senha é obrigatória.")
    tamanho_bytes = len(senha.encode("utf-8"))
    if tamanho_bytes < 8:
        raise ValidacaoError("A senha deve ter no mínimo 8 caracteres.")
    if tamanho_bytes > 72:
        raise ValidacaoError("A senha deve ter no máximo 72 bytes.")


def _hash_senha(senha: str) -> str:
    return _ph.hash(senha)


def _verificar_senha(senha: str, senha_hash: str) -> bool:
    senha_bytes = senha.encode("utf-8")
    if senha_hash.startswith("$2"):
        try:
            return bcrypt.checkpw(senha_bytes[:72], senha_hash.encode("utf-8"))
        except ValueError:
            return False
    if senha_hash.startswith("$argon2"):
        try:
            _ph.verify(senha_hash, senha_bytes)
            return True
        except VerifyMismatchError:
            return False
        except InvalidHashError:
            return False
    logger.warning("Hash de senha em formato desconhecido — verificação recusada.")
    return False


def _precisa_rehash(senha_hash: str) -> bool:
    if senha_hash.startswith("$2"):
        return True
    if senha_hash.startswith("$argon2"):
        return _ph.check_needs_rehash(senha_hash)
    return False


class AuthServico:
    def __init__(self) -> None:
        self._usuario_repo = UsuarioRepo()
        self._perfil_repo = PerfilRepo()

    def cadastrar(self, nome: str, email: str, senha: str) -> dict:
        email_norm = _normalizar_email(email)
        _validar_entrada_cadastro(nome, email_norm, senha)

        if self._usuario_repo.buscar_por_email(email_norm) is not None:
            raise EmailDuplicadoError()

        agora = _agora_utc()
        usuario_id = uuid.uuid4()
        perfil = Perfil(id=usuario_id, nome=nome.strip(), data_criacao=agora)
        usuario = Usuario(
            id=usuario_id,
            email=email_norm,
            senha_hash=_hash_senha(senha),
            role="estudante",
            email_confirmado_em=None,
            ativo=True,
            criado_em=agora,
        )
        usuario.perfil = perfil
        try:
            self._usuario_repo.inserir(usuario)
        except IntegrityError as exc:
            raise EmailDuplicadoError() from exc

        enviar_email_confirmacao(email_norm, gerar_token_confirmacao(usuario_id))
        return {
            "sucesso": True,
            "mensagem": "Conta criada! Confirme seu email para fazer login.",
        }

    def fazer_login(self, email: str, senha: str) -> dict:
        usuario = self._usuario_repo.buscar_por_email(_normalizar_email(email))
        if usuario is None:
            try:
                _ph.verify(_HASH_FANTASMA, senha.encode("utf-8"))
            except VerifyMismatchError:
                pass
            return {"sucesso": False, "erro": "Email ou senha incorretos.", "tipo": "error"}
        if not _verificar_senha(senha, usuario.senha_hash):
            return {"sucesso": False, "erro": "Email ou senha incorretos.", "tipo": "error"}

        if _precisa_rehash(usuario.senha_hash):
            usuario.senha_hash = _hash_senha(senha)
            self._usuario_repo.atualizar(usuario)

        if not usuario.ativo:
            return {"sucesso": False, "erro": "Conta suspensa.", "tipo": "error"}

        if usuario.email_confirmado_em is None:
            return {
                "sucesso": False,
                "erro": "Confirme seu email antes de fazer login.",
                "tipo": "warning",
            }

        perfil = self._perfil_repo.buscar_por_id(usuario.id)
        return {
            "sucesso": True,
            "usuario": {
                "id": str(usuario.id),
                "email": usuario.email,
                "nome": perfil.nome if perfil else "",
                "foto_perfil_url": perfil.foto_perfil_url if perfil else None,
                "bio": perfil.bio if perfil else None,
                "role": usuario.role,
            },
        }

    def confirmar_email(self, token: str) -> dict:
        payload = validar_token_confirmacao(token)
        usuario = self._usuario_repo.buscar_por_id(payload["usuario_id"])
        if usuario is None:
            raise TokenInvalidoError()
        if usuario.email_confirmado_em is not None:
            return {"sucesso": True, "mensagem": "Email já confirmado."}
        usuario.email_confirmado_em = _agora_utc()
        self._usuario_repo.atualizar(usuario)
        return {"sucesso": True, "mensagem": "Email confirmado com sucesso! Faça login."}

    def solicitar_recuperacao(self, email: str) -> None:
        try:
            usuario = self._usuario_repo.buscar_por_email(_normalizar_email(email))
            if usuario is None:
                return
            enviar_email_recuperacao(usuario.email, gerar_token_reset(usuario.id))
        except Exception:
            logger.exception("Falha ao processar recuperação de senha.")

    def redefinir_senha(self, token: str, senha_nova: str) -> dict:
        payload = validar_token_reset(token)
        usuario = self._usuario_repo.buscar_por_id(payload["usuario_id"])
        if usuario is None:
            raise TokenInvalidoError()
        if not emitido_em_aceito(payload["emitido_em"], usuario.senha_redefinida_em):
            raise TokenInvalidoError("Este link já foi usado. Solicite um novo email.")
        _validar_senha(senha_nova)
        usuario.senha_hash = _hash_senha(senha_nova)
        usuario.senha_redefinida_em = _agora_utc()
        self._usuario_repo.atualizar(usuario)
        return {"sucesso": True, "mensagem": "Senha redefinida com sucesso! Faça login."}

    def reenviar_confirmacao(self, email: str) -> None:
        try:
            usuario = self._usuario_repo.buscar_por_email(_normalizar_email(email))
            if usuario is None or usuario.email_confirmado_em is not None:
                return
            enviar_email_confirmacao(
                usuario.email, gerar_token_confirmacao(usuario.id)
            )
        except Exception:
            logger.exception("Falha ao reenviar confirmação de email.")

    def logout(self) -> None:
        pass


def _validar_entrada_cadastro(nome: str, email: str, senha: str) -> None:
    if not nome or len(nome.strip()) < 3:
        raise ValidacaoError("O nome deve ter no mínimo 3 caracteres.")
    if not email or "@" not in email or "." not in email.rsplit("@", 1)[-1]:
        raise ValidacaoError("E-mail inválido.")
    _validar_senha(senha)
