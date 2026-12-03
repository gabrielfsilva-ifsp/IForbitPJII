import json
import logging
from urllib.parse import urlsplit

from flask import Blueprint, request
from flask_sock import Sock

from api.configuracoes import APP_URL, FLASK_ENV
from api.seguranca import extrair_usuario_sessao
from api.services.projeto_servico import ProjetoServico
from api.services.quadro_tempo_real import hub
from api.utils.excecoes import AcessoNegadoError, ProjetoNotFoundError

logger = logging.getLogger(__name__)

sock = Sock()

quadro_ws_bp = Blueprint(
    "api_quadro_ws", __name__, url_prefix="/api/projetos/<uuid:projeto_id>"
)

CLOSE_ORIGEM_ILEGAL = 4400
CLOSE_SEM_SESSAO = 4401
CLOSE_PROJETO_INEXISTENTE = 4404
CLOSE_NAO_MEMBRO = 4403

_ORIGENS_DEV = {
    "http://localhost:5173",
    "http://localhost:5000",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:5000",
}


def _origens_permitidas() -> set[str]:
    origens = {APP_URL} if APP_URL else set()
    if FLASK_ENV == "development":
        origens |= _ORIGENS_DEV
    return origens


def _origem_loopback_dev(origem: str | None) -> bool:
    if FLASK_ENV != "development":
        return False
    try:
        partes = urlsplit(origem or "")
    except ValueError:
        return False
    return (
        partes.scheme == "http"
        and partes.hostname in {"127.0.0.1", "localhost"}
        and partes.port is not None
    )


def avaliar_entrada(
    *,
    origem: str | None,
    tem_sessao: bool,
    projeto_existe: bool,
    eh_membro: bool,
) -> int | None:
    if origem not in _origens_permitidas() and not _origem_loopback_dev(origem):
        return CLOSE_ORIGEM_ILEGAL
    if not tem_sessao:
        return CLOSE_SEM_SESSAO
    if not projeto_existe:
        return CLOSE_PROJETO_INEXISTENTE
    if not eh_membro:
        return CLOSE_NAO_MEMBRO
    return None


@sock.route("/quadro/ws", bp=quadro_ws_bp)
def quadro_ws(ws, projeto_id):
    projeto_id = str(projeto_id)

    usuario = extrair_usuario_sessao()
    tem_sessao = usuario is not None

    projeto_existe = False
    eh_membro = False
    if tem_sessao:
        try:
            ProjetoServico().obter_projeto(usuario["id"], projeto_id)

            projeto_existe = True
            eh_membro = True
        except ProjetoNotFoundError:
            projeto_existe = False
            eh_membro = False
        except AcessoNegadoError:
            projeto_existe = True
            eh_membro = False
        except Exception:
            logger.exception("Erro ao validar projeto/membro no guard WS")
            projeto_existe = False
            eh_membro = False

    codigo = avaliar_entrada(
        origem=request.headers.get("Origin"),
        tem_sessao=tem_sessao,
        projeto_existe=projeto_existe,
        eh_membro=eh_membro,
    )
    if codigo is not None:
        ws.close(code=codigo)
        return

    hub().garantir_assinatura()

    usuario_dict = {
        "usuario_id": usuario["id"],
        "nome": usuario.get("nome", ""),
        "foto_perfil_url": usuario.get("foto_perfil_url"),
    }
    conn_id = hub().registrar(projeto_id, ws, usuario_dict)

    try:
        while True:
            mensagem = ws.receive()
            if mensagem is None:
                break
            _processar_mensagem(mensagem, usuario_dict, projeto_id)
    finally:
        hub().remover(projeto_id, conn_id)


def _processar_mensagem(mensagem: str, usuario: dict, projeto_id: str) -> None:
    try:
        dados = json.loads(mensagem)
    except (ValueError, TypeError):
        return

    if not isinstance(dados, dict):
        return
    acao = dados.get("acao")
    tarefa_id = dados.get("tarefa_id")
    if acao not in ("editando", "movendo") or not tarefa_id:
        return

    evento = {
        "tipo": "atividade",
        "tarefa_id": str(tarefa_id),
        "acao": acao,
        "usuario_id": usuario["usuario_id"],
        "nome": usuario.get("nome", ""),
    }

    hub().publicar(projeto_id, evento)
