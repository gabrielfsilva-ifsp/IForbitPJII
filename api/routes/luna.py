import base64
import json
import logging
import os
import uuid
from datetime import datetime

import gevent.queue
from flask import Blueprint, Response, g, request, stream_with_context
from werkzeug.datastructures import FileStorage

from api.configuracoes import MAX_SUGESTOES_IDEIAS_DIA, RATE_LIMIT_IA
from api.erros import ValidacaoError
from api.extensoes import limiter
from api.seguranca import extrair_usuario_sessao, login_obrigatorio
from api.services import corretor_servico, ideias_servico, storage_local
from api.services.luna_ferramentas import FERRAMENTAS
from api.services.luna_servico import (
    AnexoMultimodalError,
    ContextoLuna,
    ConversaNaoEncontradaError,
    LunaServico,
    ModeloIndisponivelError,
)
from api.services.portao_aprovacao import PortaoAprovacao
from api.services.projeto_servico import ProjetoServico
from api.services.uso_ia_servico import UsoIAServico
from api.utils.excecoes import LimiteExcedidoError

logger = logging.getLogger(__name__)

luna_bp = Blueprint("api_luna", __name__, url_prefix="/api/luna")

_luna_servico = LunaServico(UsoIAServico())

_uso_ideias = UsoIAServico()

LIMITE_MAXIMO_QUERY = 50

LIMITE_PADRAO_CHATS = 30

LIMITE_PADRAO_MENSAGENS = 50

_portao = PortaoAprovacao()

FERRAMENTAS_MUTADORAS = frozenset(
    {"gravar_documento", "salvar_diagrama", "criar_tarefa", "mover_tarefa", "gerar_historia"}
)

TEMPO_PING_SEGUNDOS = 15.0
PING_SSE = ": ping\n\n"

SENTINELA_FIM = object()

TIPOS_TERMINAIS = frozenset({"fim", "erro", "bloqueado", "falha_final"})

MSG_FALHA_STREAM = "A resposta da Luna falhou no meio. Tente novamente."

MSG_ANEXO_FORMATO = (
    "Formato de arquivo não suportado. Envie um documento de texto, "
    "imagem ou vídeo em um formato comum."
)
MSG_ANEXO_TAMANHO = "Arquivo acima de 10 MB — envie um arquivo menor."
MSG_ANEXO_CAPABILIDADE = (
    "Este modelo não aceita arquivos de imagem ou vídeo. "
    "Troque de modelo ou anexe um documento de texto."
)


def _validar_e_salvar_anexo(
    entrada: dict | None, arquivo: FileStorage, usuario_id: str
) -> dict | None:
    extensao = os.path.splitext(arquivo.filename)[1].lower()
    categoria = storage_local.categoria_da_extensao(extensao)
    if categoria is None:
        raise ValidacaoError(MSG_ANEXO_FORMATO)

    dados = arquivo.read()
    if len(dados) > storage_local.LIMITE_ANEXO_BYTES:
        raise ValidacaoError(MSG_ANEXO_TAMANHO)

    if entrada is not None and not storage_local.extensao_habilitada(
        entrada, extensao
    ):
        raise ValidacaoError(MSG_ANEXO_CAPABILIDADE)

    nome_fisico = f"{uuid.uuid4().hex}{extensao}"
    storage_local.salvar_arquivo(usuario_id, "anexos", nome_fisico, dados)
    logger.info(
        "[luna] anexo gravado (categoria=%s, %d bytes)", categoria, len(dados)
    )
    return {
        "url": f"/api/arquivos/{usuario_id}/anexos/{nome_fisico}",
        "tipo": storage_local.mime_da_extensao(extensao),
        "categoria": categoria,
        "dados": dados,
        "nome": nome_fisico,
        "nome_original": arquivo.filename,
    }


@luna_bp.before_request
def antes_de_cada_request():
    extrair_usuario_sessao()


def _frame(evento: dict) -> str:
    return f"data: {json.dumps(evento, ensure_ascii=False)}\n\n"


def _token_opaco(ancora_iso: str | None, ancora_id: str | None) -> str | None:
    if not ancora_iso or not ancora_id:
        return None
    cru = f"{ancora_iso}|{ancora_id}"
    return base64.urlsafe_b64encode(cru.encode("utf-8")).decode("ascii")


def _cursor_da_query() -> tuple[datetime, uuid.UUID] | None:
    bruto = request.args.get("cursor")
    if not bruto:
        return None
    try:
        cru = base64.urlsafe_b64decode(
            bruto.encode("ascii") + b"=" * (-len(bruto) % 4)
        ).decode("utf-8")
        iso, id_bruto = cru.split("|", 1)
        return datetime.fromisoformat(iso), uuid.UUID(id_bruto)
    except (ValueError, UnicodeError):
        return None


def _limite_do_query(padrao: int) -> int:
    bruto = request.args.get("limite")
    try:
        limite = int(bruto)
    except (TypeError, ValueError):
        return padrao
    return max(1, min(limite, LIMITE_MAXIMO_QUERY))


def _consumir_adapter(fila, contexto: ContextoLuna) -> None:
    try:
        for evento in _luna_servico.stream_resposta(contexto):
            fila.put(evento)
    except Exception as exc:
        logger.warning(
            "[luna] falha no meio do stream (%s): %s", type(exc).__name__, exc
        )
        fila.put({"tipo": "falha_final", "conteudo": MSG_FALHA_STREAM})
    finally:
        fila.put(SENTINELA_FIM)


@luna_bp.route("/chat/stream", methods=["POST"])
@limiter.limit(RATE_LIMIT_IA)
@login_obrigatorio
def stream_chat():
    mensagem = (request.form.get("mensagem") or "").strip()
    if not mensagem:
        raise ValidacaoError("Escreva uma mensagem para a Luna responder.")

    anexo: dict | None = None
    arquivo_form = request.files.get("arquivo")
    if arquivo_form is not None and (arquivo_form.filename or "").strip():
        anexo = _validar_e_salvar_anexo(
            _luna_servico.entrada_anexo_para_chat(
                g.usuario["id"],
                request.form.get("chat_id") or None,
                request.form.get("modelo") or None,
            ),
            arquivo_form,
            g.usuario["id"],
        )

    projeto_id = None
    chat_id_bruto = request.form.get("chat_id") or None
    if chat_id_bruto:
        try:
            projeto_id = _luna_servico.obter_projeto_id_chat(
                g.usuario["id"], chat_id_bruto
            )
        except (ValueError, TypeError):
            projeto_id = None

    contexto: ContextoLuna | None = None
    mensagem_erro: str | None = None
    try:
        contexto = _luna_servico.preparar_stream(
            g.usuario["id"],
            mensagem,
            request.form.get("chat_id") or None,
            request.form.get("modelo") or None,
            request.form.get("thinking_level") or None,
            nome_usuario=(g.usuario.get("nome") or ""),
            anexo=anexo,
            projeto_id=projeto_id,
        )
    except ModeloIndisponivelError as erro:
        mensagem_erro = erro.mensagem
    except AnexoMultimodalError as erro:
        return {"erro": erro.mensagem, "codigo": "VALIDACAO"}, 400
    except ConversaNaoEncontradaError as erro:
        return {"erro": erro.mensagem, "codigo": "NAO_ENCONTRADO"}, 404
    except LimiteExcedidoError as erro:
        return {"erro": erro.mensagem, "codigo": "CONFLITO"}, 429

    fila = None
    if contexto is not None:
        fila = gevent.queue.Queue()

        contexto.ferramentas = FERRAMENTAS
        contexto.dispatch_ferramenta = _portao.criar_dispatch_gated(
            contexto, fila, FERRAMENTAS_MUTADORAS
        )
        gevent.spawn(_consumir_adapter, fila, contexto)

    def gerador():
        terminal_emitido = False
        if mensagem_erro is not None:
            yield _frame({"tipo": "erro", "conteudo": mensagem_erro})
            return
        assert contexto is not None  # noqa: S101 — invariante dos 2 ramos
        yield _frame(
            {
                "tipo": "chat_criado",
                "chat_id": str(contexto.chat_id),
                "titulo": contexto.titulo,
                "modelo": contexto.modelo,
                "thinking_level": contexto.thinking_level,
            }
        )
        primeiro = fila.get() if fila is not None else None
        if primeiro is SENTINELA_FIM:
            yield _frame({"tipo": "erro", "conteudo": MSG_FALHA_STREAM})
            return
        if primeiro is not None:
            terminal_emitido = primeiro.get("tipo") in TIPOS_TERMINAIS
            yield _frame(primeiro)

        while fila is not None:
            try:
                evento = fila.get(timeout=TEMPO_PING_SEGUNDOS)
            except gevent.queue.Empty:
                yield PING_SSE
                continue
            if evento is SENTINELA_FIM:
                break
            yield _frame(evento)
            terminal_emitido = terminal_emitido or (
                evento.get("tipo") in TIPOS_TERMINAIS
            )

        if not terminal_emitido:
            yield _frame({"tipo": "erro", "conteudo": MSG_FALHA_STREAM})

    resposta = Response(
        stream_with_context(gerador()),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
    return resposta


@luna_bp.route("/chats", methods=["GET"])
@luna_bp.route("/chats/", methods=["GET"])
@login_obrigatorio
def listar_chats():
    limite = _limite_do_query(LIMITE_PADRAO_CHATS)
    chats = _luna_servico.listar_chats(
        g.usuario["id"], limite=limite, cursor=_cursor_da_query()
    )
    proximo = None
    if len(chats) == limite:
        ancora = chats[-1]
        proximo = _token_opaco(ancora.get("atualizado_em"), ancora.get("id"))
    return {"chats": chats, "proximo_cursor": proximo}, 200


@luna_bp.route("/chats", methods=["POST"])
@login_obrigatorio
def criar_chat():
    uid = uuid.UUID(str(g.usuario["id"]))
    documento = request.get_json(silent=True)
    if not isinstance(documento, dict):
        documento = {}
    projeto_id = documento.get("projeto_id")
    pid = None
    if projeto_id is not None:
        try:
            pid = uuid.UUID(str(projeto_id))
        except (ValueError, TypeError):
            return {
                "erro": "projeto_id inválido.",
                "codigo": "VALIDACAO",
            }, 400

        ProjetoServico().obter_projeto(str(uid), str(pid))

    chat, _ = _luna_servico._resolver_ou_criar_chat(
        uid, None, None, None, None, pid
    )

    return {"id": str(chat.id), "projeto_id": str(chat.projeto_id) if chat.projeto_id else None}, 201


@luna_bp.route("/chats/<uuid:chat_id>/projeto", methods=["PUT"])
@login_obrigatorio
def vincular_projeto(chat_id):
    uid = uuid.UUID(str(g.usuario["id"]))
    cid = uuid.UUID(str(chat_id))
    documento = request.get_json(silent=True)
    if not isinstance(documento, dict):
        documento = {}
    projeto_id = documento.get("projeto_id")
    pid = None
    if projeto_id is not None:
        try:
            pid = uuid.UUID(str(projeto_id))
        except (ValueError, TypeError):
            return {
                "erro": "projeto_id inválido.",
                "codigo": "VALIDACAO",
            }, 400

        ProjetoServico().obter_projeto(str(uid), str(pid))

    chat = _luna_servico._repo.buscar_chat(uid, cid)
    if chat is None:
        return {"erro": "Conversa não encontrada.", "codigo": "NAO_ENCONTRADO"}, 404

    atualizado = _luna_servico._repo.atualizar_chat(uid, cid, {"projeto_id": pid})
    if not atualizado:
        return {"erro": "Conversa não encontrada.", "codigo": "NAO_ENCONTRADO"}, 404

    return {"sucesso": True, "projeto_id": str(pid) if pid else None}, 200


@luna_bp.route("/chats/<uuid:chat_id>/mensagens", methods=["GET"])
@login_obrigatorio
def listar_mensagens(chat_id):
    limite = _limite_do_query(LIMITE_PADRAO_MENSAGENS)
    try:
        mensagens = _luna_servico.listar_mensagens(
            g.usuario["id"], chat_id, limite=limite, cursor=_cursor_da_query()
        )
    except ConversaNaoEncontradaError as erro:
        return {"erro": erro.mensagem, "codigo": "NAO_ENCONTRADO"}, 404
    proximo = None
    if len(mensagens) == limite:
        ancora = mensagens[-1]
        proximo = _token_opaco(ancora.get("criado_em"), ancora.get("id"))
    return {"mensagens": mensagens, "proximo_cursor": proximo}, 200


@luna_bp.route("/chats/<uuid:chat_id>", methods=["DELETE"])
@login_obrigatorio
def deletar_chat(chat_id):
    try:
        _luna_servico.deletar_chat(g.usuario["id"], chat_id)
    except ConversaNaoEncontradaError as erro:
        return {"erro": erro.mensagem, "codigo": "NAO_ENCONTRADO"}, 404
    return {"sucesso": True}, 200


@luna_bp.route("/catalogo", methods=["GET"])
@login_obrigatorio
def catalogo():
    return {"catalogo": _luna_servico.catalogo()}, 200


@luna_bp.route("/ideias", methods=["POST"])
@limiter.limit(RATE_LIMIT_IA)
@login_obrigatorio
def stream_ideias():
    usuario_id = g.usuario["id"]

    documento = None
    corpo_bytes = request.get_data(cache=True)
    if corpo_bytes:
        documento = request.get_json(silent=True)
        if not isinstance(documento, dict):
            raise ValidacaoError(
                "Envie um objeto JSON com o tema, "
                'por exemplo {"tema": "energia solar"}.'
            )

    tema = ""
    modelo = None
    thinking_level = None
    if documento:
        tema = str(documento.get("tema") or "").strip()
        modelo = str(documento.get("modelo") or "").strip() or None
        thinking_level = str(documento.get("thinking_level") or "").strip() or None

    try:
        _uso_ideias.verificar_limite_diario(
            usuario_id,
            ideias_servico.TIPO_USO_IDEIAS,
            MAX_SUGESTOES_IDEIAS_DIA,
            ideias_servico.NOME_RECURSO_IDEIAS,
        )
    except LimiteExcedidoError as erro:
        return {"erro": erro.mensagem, "codigo": "CONFLITO"}, 429

    _uso_ideias.registrar_uso(usuario_id, ideias_servico.TIPO_USO_IDEIAS)

    def gerador_ideias():
        for evento in ideias_servico.gerar_ideias_stream(
            usuario_id,
            tema=tema,
            modelo=modelo,
            thinking_level=thinking_level,
        ):
            yield _frame(evento)

    return Response(
        stream_with_context(gerador_ideias()),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@luna_bp.route("/correcao", methods=["POST"])
@login_obrigatorio
def corrigir_texto():
    documento = request.get_json(silent=True)
    if not isinstance(documento, dict):
        raise ValidacaoError(
            'Envie um objeto JSON, por exemplo {"texto": "o texto aqui"}.'
        )
    texto = documento.get("texto")
    if not isinstance(texto, str):
        raise ValidacaoError(
            "Envie o campo \"texto\" como um texto (string) para corrigir."
        )

    limite = corretor_servico.LIMITE_TEXTO_CORRECAO
    if len(texto) > limite:
        contagem = f"{limite:,}".replace(",", ".")
        raise ValidacaoError(
            "Texto acima do limite para verificação ortográfica "
            f"(máximo {contagem} caracteres)."
        )
    return {"erros": corretor_servico.verificar_ortografia(texto)}, 200
