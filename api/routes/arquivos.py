import os
from uuid import UUID

from flask import Blueprint, abort, g, request, send_from_directory

from api import configuracoes
from api.seguranca import extrair_usuario_sessao, login_obrigatorio
from api.services.storage_local import caminho_absoluto, nome_seguro
from api.utils.excecoes import AcessoNegadoError

arquivos_bp = Blueprint("api_arquivos", __name__)


@arquivos_bp.before_request
def antes_de_cada_request():
    extrair_usuario_sessao()


def _eh_uuid(valor: str) -> bool:
    try:
        UUID(valor)
    except (ValueError, AttributeError, TypeError):
        return False
    return True


def _eh_membro_do_projeto_do_documento(
    usuario_url: str, nome: str, usuario_sessao_id: str
) -> bool:
    try:
        from api.repositories.participante_repo import ParticipanteRepo
        from api.repositories.projeto_repo import ProjetoRepo

        uid_canonico = UUID(usuario_url)
        from sqlalchemy import select

        from api.banco import Sessao
        from api.models.documentos import DocumentoProjeto

        s = Sessao()
        documento = s.scalar(
            select(DocumentoProjeto).where(
                DocumentoProjeto.autor_id == uid_canonico,
                DocumentoProjeto.url.like(f"%/{nome}"),
                DocumentoProjeto.estado == "ativo",
            )
        )
        if documento is None:
            return False

        pid = documento.projeto_id
        uid_sessao = UUID(usuario_sessao_id)

        projeto = ProjetoRepo().buscar_por_id(pid)
        if projeto is not None and projeto.lider_id == uid_sessao:
            return True

        participante = ParticipanteRepo().buscar_por_projeto_e_usuario(
            pid, uid_sessao
        )
        return (
            participante is not None
            and getattr(participante, "status_convite", None) == "aceito"
        )
    except Exception:  # noqa: BLE001 — falha de leitura nega o acesso
        return False


def _resposta_arquivo(usuario_id: str, tipo: str, nome: str):
    resposta = send_from_directory(
        _pasta(usuario_id, tipo), nome, as_attachment="download" in request.args
    )
    if tipo == "avatares":
        resposta.headers["Cache-Control"] = "public, max-age=60"
    return resposta


def _pasta(usuario_id: str, tipo: str) -> str:
    return os.path.join(configuracoes.STORAGE_LOCAL_RAIZ, usuario_id, tipo)


@arquivos_bp.route("/api/arquivos/<usuario_id>/<tipo>/<nome>", methods=["GET"])
@login_obrigatorio
def servir_arquivo(usuario_id: str, tipo: str, nome: str):
    if tipo not in configuracoes.TIPOS_STORAGE:
        abort(404)

    if not _eh_uuid(usuario_id) or not nome_seguro(nome):
        abort(404)

    uid_canonico = str(UUID(usuario_id))
    usuario_sessao_id = g.usuario["id"]

    if tipo == "avatares":
        pass
    elif tipo == "documentos":
        if not _eh_membro_do_projeto_do_documento(
            uid_canonico, nome, usuario_sessao_id
        ):
            raise AcessoNegadoError("Você não tem permissão para esta ação.")
    else:
        if usuario_sessao_id != uid_canonico:
            raise AcessoNegadoError("Você não tem permissão para esta ação.")

    nome_servido = nome
    if tipo == "documentos" and request.args.get("variante") == "webp":
        nome_base = os.path.splitext(nome)[0]
        nome_webp = nome_base + ".webp"
        try:
            caminho_webp = caminho_absoluto(uid_canonico, tipo, nome_webp)
            if os.path.isfile(caminho_webp):
                nome_servido = nome_webp
        except Exception:  # noqa: BLE001 — caminho inseguro, cai ao original
            pass

    return _resposta_arquivo(uid_canonico, tipo, nome_servido)
