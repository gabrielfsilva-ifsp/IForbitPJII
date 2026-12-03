import io
import json
import re

from flask import Blueprint, g, request, send_file

from api.erros import ValidacaoError
from api.seguranca import extrair_usuario_sessao, login_obrigatorio
from api.services.exportacao_servico import ExportacaoServico
from api.services.projeto_servico import ProjetoServico

exportacao_bp = Blueprint("api_exportacao", __name__)

_exportacao_servico = ExportacaoServico()
_projeto_servico = ProjetoServico()


@exportacao_bp.before_request
def antes_de_cada_request():
    extrair_usuario_sessao()


def _nome_para_arquivo(nome_projeto) -> str:
    nome = nome_projeto or "projeto"
    return re.sub(r"[^a-zA-Z0-9_\-]", "_", str(nome))[:50].strip("_")

def _detalhe_para_exportacao(projeto_id) -> dict:
    return _projeto_servico.obter_projeto(g.usuario["id"], str(projeto_id))


@exportacao_bp.route(
    "/api/projetos/<uuid:projeto_id>/exportar-pdf", methods=["GET"]
)
@login_obrigatorio
def exportar_pdf(projeto_id):
    detalhe = _detalhe_para_exportacao(projeto_id)
    nome_seguro = _nome_para_arquivo(detalhe["projeto"]["nome"])
    pdf_bytes = _exportacao_servico.gerar_pdf(str(projeto_id), g.usuario["id"])
    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{nome_seguro}.pdf",
    )


@exportacao_bp.route(
    "/api/projetos/<uuid:projeto_id>/exportar-word", methods=["GET"]
)
@login_obrigatorio
def exportar_word(projeto_id):
    detalhe = _detalhe_para_exportacao(projeto_id)
    nome_seguro = _nome_para_arquivo(detalhe["projeto"]["nome"])
    word_bytes = _exportacao_servico.gerar_word(str(projeto_id), g.usuario["id"])
    return send_file(
        io.BytesIO(word_bytes),
        mimetype=(
            "application/vnd.openxmlformats-officedocument"
            ".wordprocessingml.document"
        ),
        as_attachment=True,
        download_name=f"{nome_seguro}.docx",
    )

@exportacao_bp.route(
    "/api/projetos/<uuid:projeto_id>/exportar-project", methods=["GET"]
)
@login_obrigatorio
def exportar_project(projeto_id):
    detalhe = _detalhe_para_exportacao(projeto_id)
    nome_seguro = _nome_para_arquivo(detalhe["projeto"]["nome"])
    resultado = _exportacao_servico.exportar_project_file(
        str(projeto_id), g.usuario["id"]
    )
    conteudo = json.dumps(resultado, ensure_ascii=False, indent=2).encode("utf-8")
    return send_file(
        io.BytesIO(conteudo),
        mimetype="application/json",
        as_attachment=True,
        download_name=f"{nome_seguro}.project",
    )


@exportacao_bp.route("/api/projetos/importar", methods=["POST"])
@login_obrigatorio
def importar():
    arquivo = request.files.get("arquivo_project")
    if arquivo is None or not (arquivo.filename or "").endswith(".project"):
        raise ValidacaoError("Selecione um arquivo .project válido.")
    try:
        conteudo = arquivo.read().decode("utf-8")
    except UnicodeDecodeError as err:
        raise ValidacaoError(
            "Arquivo .project inválido (JSON malformado)."
        ) from err
    resultado = _exportacao_servico.importar_project_file(
        conteudo, g.usuario["id"]
    )
    return resultado, 201
