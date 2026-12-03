import base64
import logging
import os
import uuid
from datetime import datetime

from docx import Document as DocxDocument
from PIL import Image
from PyPDF2 import PdfReader

try:
    from PIL.Image import features as _pil_features

    WEBP_DISPONIVEL = _pil_features.check("webp")
except (ImportError, AttributeError):  # noqa: BLE001
    WEBP_DISPONIVEL = False

from api.erros import ValidacaoError
from api.repositories.documento_repo import DocumentoRepo
from api.repositories.participante_repo import ParticipanteRepo
from api.repositories.perfil_repo import PerfilRepo
from api.repositories.projeto_repo import ProjetoRepo
from api.services import storage_local
from api.utils.excecoes import (
    AcessoNegadoError,
    LimiteExcedidoError,
    ProjetoNotFoundError,
)

logger = logging.getLogger(__name__)

LIMITE_CARACTERES_EXTRACAO = 50_000

LIMITE_PAGINAS_PDF = 200

LIMITE_PARAGRAFOS_DOCX = 2000

CAP_DOCUMENTOS_POR_PROJETO = 30

TIPO_DOCUMENTO = "texto"

TIPO_IMAGEM = "imagem"


def _eh_membro_ou_lider(
    usuario_id: uuid.UUID, projeto_id: uuid.UUID
) -> bool:
    try:
        projeto = ProjetoRepo().buscar_por_id(projeto_id)
        if projeto is not None and projeto.lider_id == usuario_id:
            return True
    except Exception:  # noqa: BLE001 — validação defensiva
        logger.exception("falha ao verificar liderança do projeto %s", projeto_id)

    try:
        participante = ParticipanteRepo().buscar_por_projeto_e_usuario(
            projeto_id, usuario_id
        )
        if (
            participante is not None
            and getattr(participante, "status_convite", None) == "aceito"
        ):
            return True
    except Exception:  # noqa: BLE001 — validação defensiva
        logger.exception(
            "falha ao verificar participação do usuário %s no projeto %s",
            usuario_id,
            projeto_id,
        )

    return False


def _contar_documentos_projeto(projeto_id: uuid.UUID) -> int:
    return DocumentoRepo().contar_por_projeto(projeto_id)


def _nome_fisico_seguro(nome_arquivo: str, usuario_id: uuid.UUID) -> str:
    slug = "".join(c for c in nome_arquivo if c.isalnum() or c in (" ", "-", "_")).strip()
    slug = slug.replace(" ", "-").lower() or "documento"
    return f"{slug}-{uuid.uuid4().hex[:8]}{os.path.splitext(nome_arquivo)[1].lower()}"


def _tipo_para_banco(extensao: str, categoria: str | None) -> str:
    if categoria == TIPO_IMAGEM:
        return "imagem"
    if extensao in (".pdf", ".docx"):
        return TIPO_DOCUMENTO
    if categoria == "texto":
        return TIPO_DOCUMENTO
    return categoria or TIPO_DOCUMENTO


def _caminho_variante_webp(usuario_id: str, nome_fisico: str) -> str:
    return storage_local.caminho_absoluto(
        usuario_id, "documentos", nome_fisico + ".webp"
    )


def _gerar_variante_webp(usuario_id: str, nome_fisico: str, dados: bytes) -> str | None:
    if not WEBP_DISPONIVEL:
        return None
    try:
        import io

        imagem = Image.open(io.BytesIO(dados))
        caminho_webp = _caminho_variante_webp(usuario_id, nome_fisico)
        os.makedirs(os.path.dirname(caminho_webp), exist_ok=True)
        imagem.save(caminho_webp, format="WEBP", lossless=True)
        return f"/api/arquivos/{usuario_id}/documentos/{nome_fisico}.webp"
    except Exception:  # noqa: BLE001 — WebP falha não impede o upload
        logger.exception("falha ao gerar variante WebP de %s", nome_fisico)
        return None


def _extrair_texto_pdf(arquivo_bytes: bytes) -> str:
    import io

    leitor = PdfReader(io.BytesIO(arquivo_bytes))
    partes: list[str] = []
    for i, pagina in enumerate(leitor.pages):
        if i >= LIMITE_PAGINAS_PDF:
            break
        try:
            texto = pagina.extract_text() or ""
        except Exception:  # noqa: BLE001 — página corrompida não trava tudo
            texto = ""
        if texto:
            partes.append(texto)
    return "\n".join(partes)


def _extrair_texto_docx(arquivo_bytes: bytes) -> str:
    import io

    documento = DocxDocument(io.BytesIO(arquivo_bytes))
    partes: list[str] = []
    for i, paragrafo in enumerate(documento.paragraphs):
        if i >= LIMITE_PARAGRAFOS_DOCX:
            break
        if paragrafo.text:
            partes.append(paragrafo.text)
    return "\n".join(partes)


def enviar_documento(
    usuario_id: str | uuid.UUID,
    projeto_id: str | uuid.UUID,
    arquivo,
) -> dict:
    try:
        uid = uuid.UUID(str(usuario_id))
        pid = uuid.UUID(str(projeto_id))
    except (ValueError, TypeError):
        raise ValidacaoError("Identificador inválido.")

    if not _eh_membro_ou_lider(uid, pid):
        raise AcessoNegadoError("Você não é membro deste projeto.")

    nome_arquivo = (getattr(arquivo, "filename", None) or "").strip()
    if not nome_arquivo:
        raise ValidacaoError("Nome de arquivo ausente.")

    extensao = os.path.splitext(nome_arquivo)[1].lower()
    categoria = storage_local.categoria_da_extensao(extensao)
    if categoria is None:
        raise ValidacaoError(
            f"Extensão '{extensao}' não é aceita. "
            "Use texto, .pdf/.docx ou imagem."
        )

    dados = arquivo.read()
    tamanho_bytes = len(dados)
    if tamanho_bytes > storage_local.LIMITE_ANEXO_BYTES:
        raise ValidacaoError(
            f"Arquivo excede o teto de "
            f"{storage_local.LIMITE_ANEXO_BYTES // (1024 * 1024)} MB."
        )

    if _contar_documentos_projeto(pid) >= CAP_DOCUMENTOS_POR_PROJETO:
        raise LimiteExcedidoError(
            "Limite de 30 documentos por projeto atingido. "
            "Remova um documento antes de enviar outro."
        )

    nome_fisico = _nome_fisico_seguro(nome_arquivo, uid)
    storage_local.salvar_arquivo(str(uid), "documentos", nome_fisico, dados)

    url_webp = None
    if categoria == TIPO_IMAGEM:
        url_webp = _gerar_variante_webp(str(uid), nome_fisico, dados)

    tipo = _tipo_para_banco(extensao, categoria)

    url = f"/api/arquivos/{uid}/documentos/{nome_fisico}"
    repo = DocumentoRepo()
    documento = repo.criar(
        usuario_id=uid,
        projeto_id=pid,
        tipo=tipo,
        tamanho_bytes=tamanho_bytes,
        resumo=nome_arquivo,
        url=url,
        nome_fisico=nome_fisico,
    )

    return {
        "sucesso": True,
        "url": url,
        "tipo": tipo,
        "tamanho": tamanho_bytes,
        "id": str(documento.id),
        "url_webp": url_webp,
    }


def serializar_documento(documento, perfil=None) -> dict:
    return {
        "id": str(documento.id),
        "autor_id": str(documento.autor_id),
        "autor_nome": getattr(perfil, "nome", None),
        "tipo": documento.tipo,
        "tamanho_bytes": documento.tamanho_bytes,
        "resumo": documento.resumo,
        "url": documento.url,
        "criado_em": documento.criado_em.isoformat() if documento.criado_em else None,
        "estado": documento.estado,
    }


def listar_por_projeto(
    projeto_id: str | uuid.UUID,
    usuario_id: str | uuid.UUID,
    limite: int = 30,
    cursor: tuple | None = None,
) -> dict:
    try:
        pid = uuid.UUID(str(projeto_id))
        uid = uuid.UUID(str(usuario_id))
    except (ValueError, TypeError):
        raise ValidacaoError("Identificador inválido.")

    if not _eh_membro_ou_lider(uid, pid):
        raise AcessoNegadoError("Você não é membro deste projeto.")

    projeto = ProjetoRepo().buscar_por_id(pid)
    if projeto is None:
        raise ProjetoNotFoundError("Projeto não encontrado.")

    cursor_decodificado = None
    if cursor is not None:
        try:
            if isinstance(cursor, str):
                cru = base64.urlsafe_b64decode(
                    cursor.encode("ascii") + b"=" * (-len(cursor) % 4)
                ).decode("utf-8")
                iso, id_bruto = cru.split("|", 1)
                cursor_decodificado = (
                    datetime.fromisoformat(iso),
                    uuid.UUID(id_bruto),
                )
            else:
                cursor_decodificado = cursor
        except (ValueError, UnicodeError):
            cursor_decodificado = None

    documentos = DocumentoRepo().listar_por_projeto(
        projeto_id=pid,
        usuario_id=uid,
        limite=limite,
        cursor=cursor_decodificado,
    )

    proximo_cursor = None
    if len(documentos) == limite:
        ultimo = documentos[-1]
        proximo_cursor = base64.urlsafe_b64encode(
            f"{ultimo.criado_em.isoformat()}|{ultimo.id}".encode("utf-8")
        ).decode("ascii").rstrip("=")

    perfis = PerfilRepo().buscar_por_ids(d.autor_id for d in documentos)
    return {
        "documentos": [
            serializar_documento(d, perfis.get(d.autor_id)) for d in documentos
        ],
        "proximo_cursor": proximo_cursor,
    }


def remover_documento(
    usuario_id: str | uuid.UUID,
    documento_id: str | uuid.UUID,
) -> dict:
    try:
        uid = uuid.UUID(str(usuario_id))
        did = uuid.UUID(str(documento_id))
    except (ValueError, TypeError):
        raise ValidacaoError("Identificador inválido.")

    repo = DocumentoRepo()

    documento = repo.buscar_por_id_com_posse(did, uid)
    if documento is None:
        raise ProjetoNotFoundError(
            "Documento não encontrado ou você não é o autor."
        )

    try:
        nome_fisico = documento.url.rsplit("/", 1)[-1]
        storage_local.deletar_arquivo(str(uid), "documentos", nome_fisico)

        try:
            storage_local.deletar_arquivo(
                str(uid), "documentos", nome_fisico + ".webp"
            )
        except Exception:  # noqa: BLE001 — best-effort
            pass
    except Exception:  # noqa: BLE001 — I/O falha não bloqueia a remoção lógica
        logger.exception("falha ao deletar arquivo físico de %s", documento_id)

    repo.deletar(uid, did)

    return {"sucesso": True}


def extrair_texto(
    arquivo_bytes: bytes,
    extensao: str,
) -> dict:
    extensao = (extensao or "").lower()

    if extensao == ".pdf":
        texto_bruto = _extrair_texto_pdf(arquivo_bytes)
    elif extensao == ".docx":
        texto_bruto = _extrair_texto_docx(arquivo_bytes)
    else:
        raise ValidacaoError(
            f"Extensão '{extensao}' não suportada para extração de texto."
        )

    total = len(texto_bruto)
    texto_truncado = False
    if total > LIMITE_CARACTERES_EXTRACAO:
        texto_bruto = texto_bruto[:LIMITE_CARACTERES_EXTRACAO]
        texto_truncado = True

    return {
        "texto": texto_bruto,
        "texto_truncado": texto_truncado,
        "total_caracteres": total,
    }


def gerar_documento_ia(
    usuario_id: str | uuid.UUID,
    projeto_id: str | uuid.UUID,
    tipo: str,
    pedido: str,
    modelo: str | None = None,
    nivel: str | None = None,
    chamador_agente=None,
    limites_servico=None,
    uso_servico=None,
) -> dict:
    from api.services.agentes_pesquisa import _chamar_agente, entrada_modelo
    from api.services.limites_ia_servico import LimitesIAServico
    from api.services.uso_ia_servico import UsoIAServico

    try:
        uid = uuid.UUID(str(usuario_id))
        pid = uuid.UUID(str(projeto_id))
    except (ValueError, TypeError) as erro:
        raise ValidacaoError("Identificador inválido.") from erro
    if not _eh_membro_ou_lider(uid, pid):
        raise AcessoNegadoError("Você não é membro deste projeto.")
    titulos = {
        "requisitos": "Requisitos do Projeto",
        "estorias": "Histórias de Usuário",
        "resumos": "Resumo do Projeto",
        "diagrama": "Diagrama de Classes",
    }
    if tipo not in titulos:
        raise ValidacaoError("Tipo de documento inválido.")
    pedido_limpo = (pedido or "").strip()
    if not pedido_limpo:
        raise ValidacaoError("Descreva o documento que a Luna deve gerar.")
    if len(pedido_limpo) > 2000:
        raise ValidacaoError("Pedido muito longo — use até 2.000 caracteres.")

    limites = limites_servico or LimitesIAServico()
    limites.verificar(str(uid), "doc_geracao", "documentos gerados por IA")
    chamar = chamador_agente or _chamar_agente
    entrada = entrada_modelo(modelo)
    sistema = (
        "Você é a Luna, redatora de documentos científicos. Produza somente "
        "o conteúdo Markdown solicitado, sem comentários sobre o processo."
    )
    texto = chamar(entrada, sistema, pedido_limpo, nivel=nivel).strip()
    if not texto:
        raise ValidacaoError("A Luna não devolveu conteúdo para o documento.")

    uso = uso_servico or UsoIAServico()
    uso.registrar_uso(str(uid), "doc_geracao")
    return {
        "sucesso": True,
        "proposto": True,
        "tipo": tipo,
        "titulo": titulos[tipo],
        "conteudo_markdown": gerar_conteudo_md(tipo, texto),
    }


def gravar_documento(
    usuario_id: str | uuid.UUID,
    projeto_id: str | uuid.UUID,
    titulo: str,
    conteudo: str,
) -> dict:
    try:
        uid = uuid.UUID(str(usuario_id))
        pid = uuid.UUID(str(projeto_id))
    except (ValueError, TypeError):
        return {"sucesso": False, "erro": "Identificador inválido."}

    if not _eh_membro_ou_lider(uid, pid):
        return {
            "sucesso": False,
            "erro": "Você não é membro deste projeto.",
        }
    if _contar_documentos_projeto(pid) >= 30:
        return {
            "sucesso": False,
            "erro": "Limite de 30 documentos por projeto. Remova um antes de salvar outro.",
        }

    slug = "".join(c for c in titulo if c.isalnum() or c in (" ", "-", "_")).strip()
    slug = slug.replace(" ", "-").lower() or "documento"
    nome_fisico = f"{slug}-{uuid.uuid4().hex[:8]}.md"
    dados = conteudo.encode("utf-8")
    tamanho_bytes = len(dados)

    try:
        storage_local.salvar_arquivo(str(uid), "documentos", nome_fisico, dados)
    except Exception:  # noqa: BLE001 — I/O falha vira erro, não exceção
        logger.exception("falha ao gravar documento no storage")
        return {"sucesso": False, "erro": "Falha ao gravar o arquivo."}

    url = f"/api/arquivos/{uid}/documentos/{nome_fisico}"

    try:
        repo = DocumentoRepo()
        repo.criar(
            usuario_id=uid,
            projeto_id=pid,
            tipo="texto",
            tamanho_bytes=tamanho_bytes,
            resumo=titulo,
            url=url,
            nome_fisico=nome_fisico,
        )
    except Exception:  # noqa: BLE001
        logger.exception("falha ao inserir row de documento")

        try:
            storage_local.deletar_arquivo(str(uid), "documentos", nome_fisico)
        except Exception:  # noqa: BLE001 — best-effort
            pass
        return {"sucesso": False, "erro": "Falha ao registrar o documento."}

    return {
        "sucesso": True,
        "url": url,
        "nome_fisico": nome_fisico,
        "tamanho_bytes": tamanho_bytes,
    }


def gerar_conteudo_md(tipo: str, conteudo: str) -> str:
    tipo_titulo = {
        "requisitos": "Requisitos do Projeto",
        "estorias": "Histórias de Usuário",
        "resumos": "Resumo do Projeto",
        "diagrama": "Diagrama de Classes",
    }.get(tipo, tipo.title())

    linhas = [
        f"# {tipo_titulo}",
        "",
        "_Gerado por IA (Luna) — aprovação explícita do usuário (PERM-01)._",
        "",
    ]
    if conteudo:
        linhas.append(conteudo.strip())
        linhas.append("")
    linhas.append(
        f"---\n\n*Documento gerado em {datetime.now().strftime('%d/%m/%Y %H:%M')} UTC.*"
    )
    return "\n".join(linhas)


def salvar_diagrama_como_documento(
    usuario_id: str | uuid.UUID,
    projeto_id: str | uuid.UUID,
    tipo_diagrama: str,
    titulo: str,
    png_bytes: bytes,
    puml_texto: str,
) -> dict:
    try:
        uid = uuid.UUID(str(usuario_id))
        pid = uuid.UUID(str(projeto_id))
    except (ValueError, TypeError):
        raise ValidacaoError("Identificador inválido.")

    if not _eh_membro_ou_lider(uid, pid):
        raise AcessoNegadoError("Você não é membro deste projeto.")

    if _contar_documentos_projeto(pid) >= CAP_DOCUMENTOS_POR_PROJETO:
        raise LimiteExcedidoError(
            "Limite de 30 documentos por projeto atingido. "
            "Remova um documento antes de salvar outro."
        )

    slug = "".join(c for c in titulo if c.isalnum() or c in (" ", "-", "_")).strip()
    slug = slug.replace(" ", "-").lower() or "diagrama"
    nome_fisico = f"{slug}-{uuid.uuid4().hex[:8]}.png"
    dados = png_bytes
    tamanho_bytes = len(dados)

    try:
        storage_local.salvar_arquivo(str(uid), "documentos", nome_fisico, dados)
    except Exception:  # noqa: BLE001 — I/O falha vira erro, não exceção
        logger.exception("falha ao gravar diagrama como documento no storage")
        return {"sucesso": False, "erro": "Falha ao gravar o arquivo."}

    url = f"/api/arquivos/{uid}/documentos/{nome_fisico}"

    tipo = "diagrama" if tipo_diagrama else "imagem"

    try:
        repo = DocumentoRepo()
        documento = repo.criar(
            usuario_id=uid,
            projeto_id=pid,
            tipo=tipo,
            tamanho_bytes=tamanho_bytes,
            resumo=titulo,
            url=url,
            nome_fisico=nome_fisico,
        )
    except Exception:  # noqa: BLE001
        logger.exception("falha ao inserir row de diagrama como documento")

        try:
            storage_local.deletar_arquivo(str(uid), "documentos", nome_fisico)
        except Exception:  # noqa: BLE001 — best-effort
            pass
        return {"sucesso": False, "erro": "Falha ao registrar o documento."}

    return {
        "sucesso": True,
        "url": url,
        "nome_fisico": nome_fisico,
        "tipo": tipo,
        "tamanho_bytes": tamanho_bytes,
        "id": str(documento.id),
    }


def listar_resumos_projeto(projeto_id: str | uuid.UUID) -> list[dict]:
    try:
        pid = uuid.UUID(str(projeto_id))
    except (ValueError, TypeError):
        return []

    documentos = DocumentoRepo().listar_por_projeto(projeto_id=pid)
    resumos = []
    for d in documentos:
        resumos.append(
            {
                "id": str(d.id),
                "nome": d.resumo or "",
                "tipo": d.tipo,
                "tamanho_bytes": d.tamanho_bytes,
                "resumo_um_linha": _resumo_um_linha(d.resumo or ""),
            }
        )
    return resumos


def _resumo_um_linha(texto: str, max_chars: int = 120) -> str:
    texto = (texto or "").replace("\n", " ").strip()
    if len(texto) > max_chars:
        return texto[:max_chars].rstrip() + "..."
    return texto


def ler_documento_conteudo(
    documento_id: str | uuid.UUID, usuario_id: str | uuid.UUID
) -> dict:
    try:
        did = uuid.UUID(str(documento_id))
        uid = uuid.UUID(str(usuario_id))
    except (ValueError, TypeError):
        raise ValidacaoError("Identificador inválido.")

    documento = DocumentoRepo().buscar_por_id_com_posse(did, uid)
    if documento is None:
        raise ProjetoNotFoundError("Documento não encontrado ou sem acesso.")

    nome_fisico = documento.url.rsplit("/", 1)[-1]
    try:
        dados = storage_local.ler_arquivo(str(uid), "documentos", nome_fisico)
    except FileNotFoundError:
        raise ProjetoNotFoundError("Arquivo do documento não encontrado no storage.")
    except Exception:  # noqa: BLE001 — I/O falha vira erro claro
        logger.exception("falha ao ler arquivo do documento %s", documento_id)
        raise ProjetoNotFoundError("Falha ao ler o arquivo do documento.")

    conteudo_bruto = dados.decode("utf-8", errors="replace")
    total = len(conteudo_bruto)
    texto_truncado = False
    if total > LIMITE_CARACTERES_EXTRACAO:
        conteudo_bruto = conteudo_bruto[:LIMITE_CARACTERES_EXTRACAO]
        texto_truncado = True

    return {
        "conteudo": conteudo_bruto,
        "texto_truncado": texto_truncado,
        "total_caracteres": total,
    }
