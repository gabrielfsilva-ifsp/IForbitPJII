import logging

import requests

from api.configuracoes import MAX_BYTES_IMAGEM_EXPORT, MAX_IMAGENS_ARTIGO

logger = logging.getLogger(__name__)

_TIMEOUT_SEGUNDOS = 8
_UA_IMAGEM = "Mozilla/5.0 (compatible; IFOrbit/2.0; +https://iforbit.app)"


def _resposta_imagem_ok(resposta) -> bool:
    if resposta.status_code != 200:
        return False
    content_type = (resposta.headers.get("Content-Type") or "").lower()
    if not content_type.startswith("image/") or "svg" in content_type:
        return False
    tamanho = resposta.headers.get("Content-Length")
    if tamanho:
        try:
            if int(tamanho) > MAX_BYTES_IMAGEM_EXPORT:
                return False
        except ValueError:
            return False
    return True


def validar_imagem(candidata: dict, sessao=None) -> dict | None:
    cliente = sessao or requests
    url = str(candidata.get("url") or "").strip()
    if not url.startswith(("http://", "https://")):
        return None
    headers = {"User-Agent": _UA_IMAGEM}
    try:
        resposta = cliente.head(
            url,
            timeout=_TIMEOUT_SEGUNDOS,
            allow_redirects=True,
            headers=headers,
        )
        if resposta.status_code in {403, 405, 501}:
            resposta = cliente.get(
                url,
                timeout=_TIMEOUT_SEGUNDOS,
                allow_redirects=True,
                stream=True,
                headers=headers,
            )
        try:
            if not _resposta_imagem_ok(resposta):
                return None
        finally:
            fechar = getattr(resposta, "close", None)
            if callable(fechar):
                fechar()
    except Exception as erro:
        logger.info("[pesquisa] imagem rejeitada (%s): %s", url, erro)
        return None
    return {
        "url": url,
        "pagina": candidata.get("pagina") or None,
        "descricao": candidata.get("descricao") or None,
    }


def validar_imagens(
    candidatas: list[dict],
    limite: int = MAX_IMAGENS_ARTIGO,
    sessao=None,
) -> list[dict]:
    validadas: list[dict] = []
    vistas: set[str] = set()
    for candidata in candidatas:
        url = str(candidata.get("url") or "")
        if not url or url in vistas:
            continue
        vistas.add(url)
        imagem = validar_imagem(candidata, sessao=sessao)
        if imagem is not None:
            validadas.append(imagem)
        if len(validadas) >= limite:
            break
    return validadas
