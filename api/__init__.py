from datetime import timedelta

from api import erros
from api.banco import Sessao
from api.configuracoes import FLASK_ENV, SOCK_SERVER_OPTIONS
from api.routes.admin import admin_bp
from api.routes.aprovacoes import aprovacoes_bp
from api.routes.arquivos import arquivos_bp
from api.routes.auth import auth_bp
from api.routes.avaliadora import avaliadora_bp
from api.routes.busca import busca_bp
from api.routes.chats import chats_bp
from api.routes.convite import convite_bp
from api.routes.diario import diario_bp
from api.routes.documentos import documentos_bp
from api.routes.exportacao import exportacao_bp
from api.routes.historias import historias_bp
from api.routes.luna import luna_bp
from api.routes.modelagem import modelagem_bp
from api.routes.notificacoes import notificacoes_bp
from api.routes.opiniao import opiniao_bp
from api.routes.perfil import perfil_bp
from api.routes.pesquisa import pesquisa_bp
from api.routes.projetos import projetos_bp
from api.routes.quadro_ws import quadro_ws_bp, sock
from api.routes.sistema import sistema_bp
from api.routes.tarefas import tarefas_bp


def registra_api(app):
    is_dev = FLASK_ENV == "development"
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_SECURE"] = not is_dev
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=1)
    app.config["SESSION_REFRESH_EACH_REQUEST"] = False

    app.register_blueprint(sistema_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(perfil_bp)
    app.register_blueprint(notificacoes_bp)
    app.register_blueprint(busca_bp)
    app.register_blueprint(projetos_bp)
    app.register_blueprint(convite_bp)
    app.register_blueprint(chats_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(aprovacoes_bp)
    app.register_blueprint(exportacao_bp)
    app.register_blueprint(diario_bp)
    app.register_blueprint(documentos_bp)
    app.register_blueprint(historias_bp)
    app.register_blueprint(tarefas_bp)
    app.register_blueprint(luna_bp)
    app.register_blueprint(modelagem_bp)
    app.register_blueprint(pesquisa_bp)
    app.register_blueprint(avaliadora_bp)
    app.register_blueprint(opiniao_bp)
    app.register_blueprint(arquivos_bp)
    app.config["SOCK_SERVER_OPTIONS"] = SOCK_SERVER_OPTIONS
    sock.init_app(app)
    app.register_blueprint(quadro_ws_bp)
    erros.registrar(app)
    app.teardown_appcontext(lambda exc: Sessao.remove())
