import os

from api import configuracoes
from api.utils.excecoes import IFOrbitError


class ArmazenamentoLocalError(IFOrbitError):
    def __init__(self, mensagem: str = "Erro no armazenamento. Tente novamente."):
        super().__init__(mensagem, tipo="error")


LIMITE_ANEXO_BYTES = 10 * 1024 * 1024

_MIMES_POR_EXTENSAO: dict[str, str] = {
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".markdown": "text/markdown",
    ".py": "text/x-python",
    ".js": "text/javascript",
    ".jsx": "text/javascript",
    ".ts": "text/typescript",
    ".tsx": "text/typescript",
    ".json": "application/json",
    ".csv": "text/csv",
    ".html": "text/html",
    ".css": "text/css",
    ".yaml": "text/yaml",
    ".yml": "text/yaml",
    ".xml": "text/xml",
    ".sql": "text/x-sql",
    ".sh": "text/x-shellscript",
    ".ini": "text/plain",
    ".cfg": "text/plain",
    ".toml": "text/plain",
    ".log": "text/plain",
    ".tex": "text/x-tex",
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".bmp": "image/bmp",
    ".heic": "image/heic",
    ".avif": "image/avif",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
    ".m4v": "video/x-m4v",
    ".avi": "video/x-msvideo",
    ".mkv": "video/x-matroska",
}

_EXTENSOES_TEXTO: frozenset[str] = frozenset({
    ".txt",
    ".md",
    ".markdown",
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".json",
    ".csv",
    ".html",
    ".css",
    ".yaml",
    ".yml",
    ".xml",
    ".sql",
    ".sh",
    ".ini",
    ".cfg",
    ".toml",
    ".log",
    ".tex",
    ".pdf",
    ".docx",
})

_CAPABILIDADE_POR_EXTENSAO: dict[str, str] = {
    **{ext: "texto" for ext in _EXTENSOES_TEXTO},
    ".png": "imagem",
    ".jpg": "imagem",
    ".jpeg": "imagem",
    ".gif": "imagem",
    ".webp": "imagem",
    ".bmp": "imagem",
    ".heic": "imagem",
    ".avif": "imagem",
    ".mp4": "video",
    ".webm": "video",
    ".mov": "video",
    ".m4v": "video",
    ".avi": "video",
    ".mkv": "video",
}


def categoria_da_extensao(extensao: str) -> str | None:
    return _CAPABILIDADE_POR_EXTENSAO.get((extensao or "").lower())


def mime_da_extensao(extensao: str) -> str | None:
    return _MIMES_POR_EXTENSAO.get((extensao or "").lower())


def extensoes_texto() -> frozenset[str]:
    return _EXTENSOES_TEXTO


def extensao_habilitada(entrada: dict | list | tuple | None, extensao: str) -> bool:
    if entrada is None:
        return False
    if isinstance(entrada, dict):
        permitidas = entrada.get("arquivos_permitidos") or []
    elif isinstance(entrada, (list, tuple)):
        permitidas = entrada
    else:
        return False
    categoria = categoria_da_extensao(extensao)
    return categoria is not None and categoria in permitidas


def nome_seguro(nome: str) -> bool:
    return (
        bool(nome)
        and ".." not in nome
        and "/" not in nome
        and "\\" not in nome
        and nome.replace("_", "").replace("-", "").replace(".", "").isalnum()
    )


def _garantir_dentro_da_raiz(caminho: str) -> str:
    raiz_real = os.path.realpath(configuracoes.STORAGE_LOCAL_RAIZ) + os.sep
    if not caminho.startswith(raiz_real):
        raise ArmazenamentoLocalError(
            "Caminho de arquivo resolve fora da raiz do storage."
        )
    return caminho


def url_arquivo(usuario_id: str, tipo: str, nome: str) -> str:
    return f"/api/arquivos/{usuario_id}/{tipo}/{nome}"


def caminho_absoluto(usuario_id: str, tipo: str, nome: str) -> str:
    if tipo not in configuracoes.TIPOS_STORAGE:
        raise ArmazenamentoLocalError("Tipo de storage inválido.")
    if not nome_seguro(nome):
        raise ArmazenamentoLocalError("Nome de arquivo inválido.")
    caminho = os.path.realpath(
        os.path.join(configuracoes.STORAGE_LOCAL_RAIZ, usuario_id, tipo, nome)
    )
    return _garantir_dentro_da_raiz(caminho)


def salvar_arquivo(usuario_id: str, tipo: str, nome: str, dados: bytes) -> str:
    try:
        destino = caminho_absoluto(usuario_id, tipo, nome)
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        with open(destino, "wb") as f:
            f.write(dados)
    except ArmazenamentoLocalError:
        raise
    except OSError as err:
        raise ArmazenamentoLocalError("Falha ao gravar o arquivo.") from err
    return destino


def deletar_arquivo(usuario_id: str, tipo: str, nome: str) -> None:
    destino = caminho_absoluto(usuario_id, tipo, nome)
    try:
        os.remove(destino)
    except FileNotFoundError:
        return


def ler_arquivo(usuario_id: str, tipo: str, nome: str) -> bytes:
    destino = caminho_absoluto(usuario_id, tipo, nome)
    with open(destino, "rb") as f:
        return f.read()
