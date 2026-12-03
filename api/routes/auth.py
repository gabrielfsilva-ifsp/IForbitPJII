import logging

from flask import Blueprint, g, request, session
from flask_wtf.csrf import generate_csrf

from api.erros import (
    TokenExpiradoError,
    TokenInvalidoError,
    ValidacaoError,
)
from api.extensoes import limiter
from api.seguranca import extrair_usuario_sessao, login_obrigatorio
from api.services.auth_servico import AuthServico

logger = logging.getLogger(__name__)

auth_bp = Blueprint("api_auth", __name__, url_prefix="/api/auth")

_auth_servico = AuthServico()

_ERRO_CREDENCIAL = "Email ou senha incorretos."


@auth_bp.before_request
def antes_de_cada_request():
    extrair_usuario_sessao()


def _ler_json() -> dict:
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict):
        raise ValidacaoError("Corpo JSON obrigatório.")
    return dados


@auth_bp.route("/login", methods=["POST"])
@limiter.limit("5 per minute")
@limiter.limit("5 per 5 minutes")
def login():
    dados = _ler_json()
    email = dados.get("email")
    senha = dados.get("senha")
    if not isinstance(email, str) or not email.strip():
        raise ValidacaoError("Informe email e senha.")
    if not isinstance(senha, str) or not senha:
        raise ValidacaoError("Informe email e senha.")

    resultado = _auth_servico.fazer_login(email, senha)
    if not resultado["sucesso"]:
        erro = resultado["erro"]
        if erro == _ERRO_CREDENCIAL:
            return {"erro": erro, "codigo": "AUTH"}, 401

        return {"erro": erro, "codigo": "AUTH"}, 403

    usuario = resultado["usuario"]

    session["usuario_id"] = usuario["id"]
    session.permanent = True
    return {"sucesso": True, "usuario": usuario}, 200


@auth_bp.route("/logout", methods=["POST"])
@limiter.limit("5 per minute")
@login_obrigatorio
def logout():
    session.clear()
    return {"sucesso": True}, 200


@auth_bp.route("/me", methods=["GET"])
@limiter.limit("30 per minute")
def me():
    csrf_token = generate_csrf()
    usuario = g.usuario if hasattr(g, "usuario") else extrair_usuario_sessao()
    if usuario is None:
        return {
            "erro": "Login necessário.",
            "codigo": "AUTH",
            "csrf_token": csrf_token,
        }, 401
    return {"usuario": usuario, "csrf_token": csrf_token}, 200


@auth_bp.route("/cadastro", methods=["POST"])
@limiter.limit("5 per minute")
def cadastro():
    dados = _ler_json()
    nome = dados.get("nome")
    email = dados.get("email")
    senha = dados.get("senha")
    if (
        not isinstance(nome, str)
        or not nome.strip()
        or not isinstance(email, str)
        or not email.strip()
        or not isinstance(senha, str)
        or not senha
    ):
        raise ValidacaoError("Informe nome, email e senha.")

    _auth_servico.cadastrar(nome.strip(), email, senha)
    return {
        "sucesso": True,
        "mensagem": "Conta criada. Confirme seu email para fazer login.",
    }, 201


@auth_bp.route("/confirmar-email", methods=["POST"])
@limiter.limit("5 per minute")
def confirmar_email():
    dados = _ler_json()
    token = dados.get("token")
    if not isinstance(token, str) or not token.strip():
        raise ValidacaoError("O token é obrigatório.")
    try:
        resultado = _auth_servico.confirmar_email(token)
    except (TokenExpiradoError, TokenInvalidoError) as exc:
        return {"erro": exc.mensagem, "codigo": "VALIDACAO"}, 400
    return resultado, 200


@auth_bp.route("/recuperar-senha", methods=["POST"])
@limiter.limit("5 per minute")
@limiter.limit("5 per 5 minutes")
def recuperar_senha():
    dados = _ler_json()
    email = dados.get("email")
    if not isinstance(email, str) or not email.strip():
        raise ValidacaoError("O email é obrigatório.")
    _auth_servico.solicitar_recuperacao(email)
    return {
        "sucesso": True,
        "mensagem": "Se o email existir, você receberá um link.",
    }, 200


@auth_bp.route("/redefinir-senha", methods=["POST"])
@limiter.limit("5 per minute")
@limiter.limit("5 per 5 minutes")
def redefinir_senha():
    dados = _ler_json()
    token = dados.get("token")
    senha = dados.get("senha")
    if not isinstance(token, str) or not token.strip():
        raise ValidacaoError("O token é obrigatório.")
    if not isinstance(senha, str) or not senha:
        raise ValidacaoError("A senha é obrigatória.")
    try:
        resultado = _auth_servico.redefinir_senha(token, senha)
    except (TokenExpiradoError, TokenInvalidoError) as exc:
        return {"erro": exc.mensagem, "codigo": "VALIDACAO"}, 400
    return resultado, 200


@auth_bp.route("/reenviar-confirmacao", methods=["POST"])
@limiter.limit("5 per minute")
def reenviar_confirmacao():
    dados = _ler_json()
    email = dados.get("email")
    if not isinstance(email, str) or not email.strip():
        raise ValidacaoError("O email é obrigatório.")
    _auth_servico.reenviar_confirmacao(email)
    return {
        "sucesso": True,
        "mensagem": (
            "Se o email existir e ainda não estiver confirmado, "
            "um novo link será enviado."
        ),
    }, 200
