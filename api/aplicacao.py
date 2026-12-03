import logging
import os
import re
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, request
from flask_cors import CORS
from flask_talisman import Talisman

from api import configuracoes as config
from api import registra_api
from api.extensoes import csrf, limiter

_RAIZ = Path(__file__).resolve().parent.parent
_FRONTEND_DIST = _RAIZ / "frontend" / "dist"

_ROTAS_SPA_EXATAS = frozenset(
    {
        "/",
        "/login",
        "/inicio",
        "/confirmar-email",
        "/redefinir-senha",
        "/recuperar-senha",
        "/cadastro",
        "/perfil",
        "/notificacoes",
        "/busca",
        "/chats",
        "/luna",
        "/emulador",
        "/pesquisa",
        "/avaliadora",
        "/admin",
        "/projetos",
        "/projetos/novo",
        "/projetos/importar",
    }
)
_ROTAS_SPA_DINAMICAS = tuple(
    re.compile(padrao)
    for padrao in (
        r"^/convite/[^/]+$",
        r"^/chats/[^/]+$",
        r"^/luna/c/[^/]+$",
        r"^/projetos/[^/]+$",
        r"^/projetos/[^/]+/editar$",
    )
)


def _rota_spa_elegivel(caminho: str) -> bool:
    return caminho in _ROTAS_SPA_EXATAS or any(
        padrao.fullmatch(caminho) for padrao in _ROTAS_SPA_DINAMICAS
    )


def criar_app(config_override=None):
    load_dotenv()
    app = Flask(
        __name__,
        static_folder=str(_FRONTEND_DIST),
        static_url_path="",
        template_folder=None,
    )
    is_dev = config.FLASK_ENV == "development"

    if is_dev:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        )
        logging.getLogger("api").setLevel(logging.DEBUG)

    app.config["SECRET_KEY"] = config.FLASK_SECRET_KEY
    app.config["WTF_CSRF_TIME_LIMIT"] = 3600
    app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
    if config_override:
        app.config.update(config_override)

    csrf.init_app(app)
    CORS(
        app,
        resources={
            r"/*": {
                "origins": os.getenv(
                    "CORS_ALLOWED_ORIGINS", "http://localhost:5000"
                ).split(","),
                "methods": ["GET", "POST", "PUT", "DELETE"],
                "allow_headers": ["Content-Type", "Authorization", "X-CSRFToken"],
            }
        },
    )
    limiter.init_app(app)

    csp_config = {
        "default-src": "'self'",
        "script-src": ["'self'", "'unsafe-inline'", "'unsafe-eval'"],
        "style-src": ["'self'", "'unsafe-inline'"],
        "font-src": "'self'",
        "img-src": ["'self'", "data:", "https:"],
        "connect-src": ["'self'"],
        "frame-ancestors": "'none'",
        "object-src": "'none'",
    }
    Talisman(
        app,
        force_https=not is_dev,
        session_cookie_secure=not is_dev,
        content_security_policy=csp_config,
        content_security_policy_nonce_in=["script-src"],
    )

    registra_api(app)

    @app.errorhandler(404)
    def pagina_nao_encontrada(erro):
        if request.path.startswith("/api"):
            return {"erro": "Recurso não encontrado.", "codigo": "NAO_ENCONTRADO"}, 404
        if (
            request.method in {"GET", "HEAD"}
            and _rota_spa_elegivel(request.path)
            and (_FRONTEND_DIST / "index.html").is_file()
        ):
            return app.send_static_file("index.html")
        return erro

    @app.errorhandler(500)
    def erro_interno(erro):
        return {"erro": "Erro interno do servidor.", "codigo": "INTERNO"}, 500

    @app.errorhandler(429)
    def muitas_requisicoes(erro):
        if request.path.startswith("/api"):
            return {
                "erro": "Muitas requisições. Tente novamente em breve.",
                "codigo": "INTERNO",
            }, 429
        return {"erro": "Muitas requisições. Tente novamente em breve."}, 429

    return app


__all__ = ["criar_app"]
