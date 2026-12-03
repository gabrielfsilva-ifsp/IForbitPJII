import logging

from flask import request
from werkzeug.exceptions import InternalServerError

from api.utils.excecoes import (
    AcessoNegadoError,
    IFOrbitError,
    LimiteExcedidoError,
    NomeProjetoDuplicadoError,
    ProjetoNotFoundError,
)

logger = logging.getLogger(__name__)


class ValidacaoError(IFOrbitError):
    def __init__(self, mensagem: str = "Dados inválidos."):
        super().__init__(mensagem, tipo="error")


class AuthError(IFOrbitError):
    def __init__(self, mensagem: str = "Autenticação necessária."):
        super().__init__(mensagem, tipo="error")


class TokenExpiradoError(AuthError):
    def __init__(self, mensagem: str = "Este link expirou. Solicite um novo email."):
        super().__init__(mensagem)


class TokenInvalidoError(AuthError):
    def __init__(self, mensagem: str = "Link inválido. Solicite um novo email."):
        super().__init__(mensagem)


class EmailEnvioError(IFOrbitError):
    def __init__(
        self, mensagem: str = "Não foi possível enviar o email. Tente novamente."
    ):
        super().__init__(mensagem, tipo="error")


class EmailDuplicadoError(IFOrbitError):
    def __init__(self, mensagem: str = "Este email já está cadastrado."):
        super().__init__(mensagem, tipo="warning")


class ConflitoConcorrenteError(IFOrbitError):
    def __init__(
        self,
        mensagem: str = "Este recurso mudou desde a sua última visualização.",
        estado: dict | None = None,
    ):
        super().__init__(mensagem, tipo="error")
        self.estado = estado or {}


_MAPA_IFORBIT: tuple[tuple[type, int, str], ...] = (
    (AcessoNegadoError, 403, "PERMISSAO"),
    (ProjetoNotFoundError, 404, "NAO_ENCONTRADO"),
    (ValidacaoError, 400, "VALIDACAO"),
    (AuthError, 401, "AUTH"),
    (ConflitoConcorrenteError, 409, "CONFLITO"),
    (EmailDuplicadoError, 409, "CONFLITO"),
    (NomeProjetoDuplicadoError, 409, "CONFLITO"),
    (LimiteExcedidoError, 409, "CONFLITO"),
)

_MENSAGENS_NUMERICAS: dict[int, str] = {
    400: "Requisição inválida.",
    401: "Autenticação necessária.",
    403: "Você não tem permissão para esta ação.",
    409: "Conflito com o estado atual do recurso.",
}


def _e_rota_api() -> bool:
    return request.path.startswith("/api")


def registrar(app) -> None:
    @app.errorhandler(IFOrbitError)
    def erro_iforbit(erro: IFOrbitError):
        if _e_rota_api():
            for classe, codigo_http, codigo in _MAPA_IFORBIT:
                if isinstance(erro, classe):
                    return {"erro": erro.mensagem, "codigo": codigo}, codigo_http
            logger.error("[api] IFOrbitError sem mapeamento: %s", type(erro).__name__)
            return {"erro": erro.mensagem, "codigo": "INTERNO"}, 500

        raise InternalServerError(original_exception=erro)

    @app.errorhandler(400)
    def erro_400(erro):
        if _e_rota_api():
            return {"erro": _MENSAGENS_NUMERICAS[400], "codigo": "VALIDACAO"}, 400
        return erro

    @app.errorhandler(401)
    def erro_401(erro):
        if _e_rota_api():
            return {"erro": _MENSAGENS_NUMERICAS[401], "codigo": "AUTH"}, 401
        return erro

    @app.errorhandler(403)
    def erro_403(erro):
        if _e_rota_api():
            return {"erro": _MENSAGENS_NUMERICAS[403], "codigo": "PERMISSAO"}, 403
        return erro

    @app.errorhandler(409)
    def erro_409(erro):
        if _e_rota_api():
            return {"erro": _MENSAGENS_NUMERICAS[409], "codigo": "CONFLITO"}, 409
        return erro
