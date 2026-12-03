import hashlib
import hmac

from api.configuracoes import HMAC_SECRET_KEY


def gerar_hmac(dados_json: str) -> str:
    return hmac.new(
        key=HMAC_SECRET_KEY.encode("utf-8"),
        msg=dados_json.encode("utf-8"),
        digestmod=hashlib.sha256,
    ).hexdigest()


def verificar_hmac(dados_json: str, hmac_hash: str) -> bool:
    hmac_esperado = gerar_hmac(dados_json)
    return hmac.compare_digest(hmac_esperado, hmac_hash)
