import logging
import queue as fila_segura
import threading
import uuid

from flask import Blueprint, Response, g, request

from api.configuracoes import MODELO_PADRAO_AGENTES, PRESETS_PESQUISA, RATE_LIMIT_IA
from api.erros import ConflitoConcorrenteError, ValidacaoError
from api.extensoes import limiter
from api.repositories.pesquisa_repo import PesquisaRepo
from api.seguranca import login_obrigatorio
from api.services import artigo_exportador
from api.services.agentes_pesquisa import (
    MSG_FALHA_PADRAO,
    executar_pesquisa,
)
from api.services.limites_ia_servico import LimitesIAServico
from api.services.luna_servico import (
    ESTADOS_ATIVOS_PESQUISA,
    modelo_publico_trabalho,
)
from api.services.uso_ia_servico import UsoIAServico
from api.utils.excecoes import LimiteExcedidoError, ProjetoNotFoundError

logger = logging.getLogger(__name__)

pesquisa_bp = Blueprint("api_pesquisas", __name__, url_prefix="/api/pesquisas")

TEMPO_PING_SEGUNDOS = 15.0
PING_SSE = ": ping\n\n"
SENTINELA_FIM = object()
TIPOS_TERMINAIS = frozenset({"concluido", "erro", "abortado"})
ESTADOS_TERMINAIS = frozenset({"concluida", "falha", "abortada"})

_TEMA_MIN = 3
_TEMA_MAX = 300

_repo = PesquisaRepo()
_limites = LimitesIAServico()
_uso = UsoIAServico()

def _frame(evento: dict) -> str:
    import json

    return f"data: {json.dumps(evento, ensure_ascii=False)}\n\n"

def _validar_formulario():
    tema = (request.form.get("tema") or "").strip()
    if len(tema) < _TEMA_MIN:
        raise ValidacaoError("Escreva o tema da pesquisa (mínimo 3 letras).")
    if len(tema) > _TEMA_MAX:
        raise ValidacaoError("Tema muito longo — use até 300 caracteres.")
    preset = (request.form.get("preset") or "blog").strip()
    if preset not in PRESETS_PESQUISA:
        raise ValidacaoError("Escolha um dos presets de estilo disponíveis.")
    modelo_planejador = (
        request.form.get("modelo_planejador") or MODELO_PADRAO_AGENTES
    ).strip()
    modelo_executor = (
        request.form.get("modelo_executor")
        or request.form.get("modelo")
        or MODELO_PADRAO_AGENTES
    ).strip()
    nivel_planejador = (
        request.form.get("thinking_level_planejador")
        or request.form.get("thinking_level")
        or None
    )
    nivel_executor = (
        request.form.get("thinking_level_executor")
        or request.form.get("thinking_level")
        or None
    )
    return (
        tema,
        preset,
        modelo_planejador,
        modelo_executor,
        nivel_planejador,
        nivel_executor,
    )

def _validar_modelo_catalogo(modelo: str) -> None:
    from api.configuracoes import CATALOGO_MODELOS_LUNA

    if modelo not in CATALOGO_MODELOS_LUNA:
        raise ValidacaoError("Modelo indisponível para os agentes da pesquisa.")

def _produzir(fila, contexto: dict) -> None:
    try:
        executar_pesquisa(
            contexto["pesquisa_id"],
            contexto["usuario_id"],
            contexto["tema"],
            contexto["preset"],
            contexto["modelo"],
            fila,
            modelo_planejador=contexto.get("modelo_planejador"),
            modelo_executor=contexto.get("modelo_executor"),
            thinking_level_planejador=contexto.get("thinking_level_planejador"),
            thinking_level_executor=contexto.get("thinking_level_executor"),
        )
    except Exception as erro:
        logger.exception("[pesquisa-rota] produtora falhou (%s)", type(erro).__name__)
        fila.put({"tipo": "erro", "conteudo": MSG_FALHA_PADRAO})
    finally:
        fila.put(SENTINELA_FIM)

@pesquisa_bp.route("", methods=["GET"])
@pesquisa_bp.route("/", methods=["GET"])
@login_obrigatorio
def listar_pesquisas():
    linhas = _repo.listar_por_usuario(uuid.UUID(str(g.usuario["id"])))
    return {
        "pesquisas": [
            {
                "id": str(row.id),
                "tema": row.tema,
                "preset": row.preset,
                "estado": row.estado,
                "modelo": modelo_publico_trabalho(
                    row.modelo, row.estado, ESTADOS_ATIVOS_PESQUISA
                ),
                "modelo_planejador": (row.plano or {}).get(
                    "modelo_planejador", row.modelo
                ),
                "modelo_executor": (row.plano or {}).get(
                    "modelo_executor", row.modelo
                ),
                "criado_em": (
                    row.criado_em.isoformat() if row.criado_em else None
                ),
            }
            for row in linhas
        ]
    }

@pesquisa_bp.route("", methods=["POST"])
@pesquisa_bp.route("/", methods=["POST"])
@limiter.limit(RATE_LIMIT_IA)
@login_obrigatorio
def criar_pesquisa():
    (
        tema,
        preset,
        modelo_planejador,
        modelo_executor,
        nivel_planejador,
        nivel_executor,
    ) = _validar_formulario()
    _validar_modelo_catalogo(modelo_planejador)
    _validar_modelo_catalogo(modelo_executor)

    usuario_id = uuid.UUID(str(g.usuario["id"]))

    try:
        _limites.verificar(
            str(usuario_id), "pesquisa_execucao", "pesquisas"
        )
    except LimiteExcedidoError as erro:
        return {"erro": erro.mensagem, "codigo": "CONFLITO"}, 429

    row = _repo.criar(usuario_id, tema, preset, modelo_executor)
    _repo.atualizar_campos(
        row.id,
        usuario_id,
        plano={
            "modelo_planejador": modelo_planejador,
            "modelo_executor": modelo_executor,
            "thinking_level_planejador": nivel_planejador,
            "thinking_level_executor": nivel_executor,
        },
    )
    _uso.registrar_uso(str(usuario_id), "pesquisa_execucao")

    fila: fila_segura.Queue = fila_segura.Queue()
    threading.Thread(
        target=_produzir,
        args=(
            fila,
            {
                "pesquisa_id": row.id,
                "usuario_id": usuario_id,
                "tema": tema,
                "preset": preset,
                "modelo": modelo_executor,
                "modelo_planejador": modelo_planejador,
                "modelo_executor": modelo_executor,
                "thinking_level_planejador": nivel_planejador,
                "thinking_level_executor": nivel_executor,
            },
        ),
        daemon=True,
        name="pesquisa-produtor",
    ).start()

    def gerador():
        terminal_emitido = False
        yield _frame(
            {
                "tipo": "criada",
                "pesquisa_id": str(row.id),
                "estado": row.estado,
            }
        )
        while True:
            try:
                evento = fila.get(timeout=TEMPO_PING_SEGUNDOS)
            except fila_segura.Empty:
                yield PING_SSE
                continue
            if evento is SENTINELA_FIM:
                break
            yield _frame(evento)
            terminal_emitido = terminal_emitido or (
                evento.get("tipo") in TIPOS_TERMINAIS
            )
        if not terminal_emitido:
            yield _frame({"tipo": "erro", "conteudo": MSG_FALHA_PADRAO})

    return Response(
        gerador(),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )

def _buscar_com_posse(pesquisa_id_bruto: str):
    try:
        pesquisa_id = uuid.UUID(pesquisa_id_bruto)
    except (ValueError, AttributeError, TypeError):
        raise ValidacaoError("Pesquisa inválida.") from None
    row = _repo.buscar_por_id_e_usuario(
        pesquisa_id, uuid.UUID(str(g.usuario["id"]))
    )
    if row is None:
        raise ProjetoNotFoundError("Pesquisa não encontrada.")
    return row

@pesquisa_bp.route("/<pesquisa_id>", methods=["GET"])
@login_obrigatorio
def detalhe_pesquisa(pesquisa_id):
    row = _buscar_com_posse(pesquisa_id)
    return {
        "id": str(row.id),
        "tema": row.tema,
        "preset": row.preset,
        "estado": row.estado,
        "modelo": modelo_publico_trabalho(
            row.modelo, row.estado, ESTADOS_ATIVOS_PESQUISA
        ),
        "modelo_planejador": (row.plano or {}).get(
            "modelo_planejador", row.modelo
        ),
        "modelo_executor": (row.plano or {}).get(
            "modelo_executor", row.modelo
        ),
        "plano": row.plano,
        "artigo": row.artigo,
        "fontes": row.fontes,
        "erro": row.erro,
        "criado_em": row.criado_em.isoformat() if row.criado_em else None,
        "atualizado_em": (
            row.atualizado_em.isoformat() if row.atualizado_em else None
        ),
    }

@pesquisa_bp.route("/<pesquisa_id>/abortar", methods=["POST"])
@login_obrigatorio
def abortar_pesquisa(pesquisa_id):
    row = _buscar_com_posse(pesquisa_id)
    if row.estado in ESTADOS_TERMINAIS:
        raise ConflitoConcorrenteError(
            "Esta pesquisa já foi finalizada."
        )
    _repo.atualizar_campos(row.id, uuid.UUID(str(g.usuario["id"])), estado="abortada")
    return {"estado": "abortada"}

@pesquisa_bp.route("/<pesquisa_id>", methods=["DELETE"])
@login_obrigatorio
def apagar_pesquisa(pesquisa_id):
    row = _buscar_com_posse(pesquisa_id)
    if row.estado not in ESTADOS_TERMINAIS:
        _repo.atualizar_campos(row.id, uuid.UUID(str(g.usuario["id"])), estado="abortada")
    _repo.apagar(row.id, uuid.UUID(str(g.usuario["id"])))
    return "", 204

@pesquisa_bp.route("/<pesquisa_id>/artigo.docx", methods=["GET"])
@pesquisa_bp.route("/<pesquisa_id>/artigo.pdf", methods=["GET"])
@login_obrigatorio
def baixar_artigo(pesquisa_id):
    row = _buscar_com_posse(pesquisa_id)
    formato = request.path.rsplit(".", 1)[-1].lower()
    if formato not in ("docx", "pdf"):
        raise ValidacaoError("Formato inválido — use .docx ou .pdf.")
    if row.estado != "concluida" or not (row.artigo or "").strip():
        raise ConflitoConcorrenteError(
            "O artigo ainda não está pronto para download."
        )
    try:
        if formato == "docx":
            conteudo = artigo_exportador.markdown_para_docx(
                row.artigo, usuario_id=g.usuario["id"]
            )
            mimetype = (
                "application/vnd.openxmlformats-officedocument."
                "wordprocessingml.document"
            )
            nome = f"pesquisa-{str(row.id)[:8]}.docx"
        else:
            conteudo = artigo_exportador.markdown_para_pdf(
                row.artigo, usuario_id=g.usuario["id"]
            )
            mimetype = "application/pdf"
            nome = f"pesquisa-{str(row.id)[:8]}.pdf"
    except Exception:
        logger.exception("[pesquisa-rota] export falhou")
        raise
    resposta = Response(conteudo, mimetype=mimetype)
    resposta.headers["Content-Disposition"] = f'attachment; filename="{nome}"'
    return resposta
