import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(override=True)

FLASK_ENV = os.getenv("FLASK_ENV", "development")
if FLASK_ENV not in ("development", "production"):
    raise RuntimeError(
        f"FLASK_ENV inválida: '{FLASK_ENV}'. Use 'development' ou 'production'."
    )
_IS_PRODUCTION = FLASK_ENV == "production"

PROXY_TRUSTED_IPS = tuple(
    ip.strip()
    for ip in os.getenv("PROXY_TRUSTED_IPS", "").split(",")
    if ip.strip()
)

_CAMINHO_KEYFILE_DEV = Path(__file__).resolve().parent.parent / ".dev_secrets.env"


def _carregar_keyfile_dev() -> None:
    if not _CAMINHO_KEYFILE_DEV.exists():
        conteudo = (
            f"FLASK_SECRET_KEY={secrets.token_hex(32)}\n"
            f"HMAC_SECRET_KEY={secrets.token_hex(32)}\n"
        )
        try:
            fd = os.open(
                _CAMINHO_KEYFILE_DEV,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                0o600,
            )
        except FileExistsError:
            pass
        else:
            with os.fdopen(fd, "w", encoding="utf-8") as arquivo:
                arquivo.write(conteudo)

    load_dotenv(dotenv_path=_CAMINHO_KEYFILE_DEV, override=False)


if not _IS_PRODUCTION:
    _carregar_keyfile_dev()

FLASK_SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "" if _IS_PRODUCTION else None)
if not FLASK_SECRET_KEY:
    if not _IS_PRODUCTION and _CAMINHO_KEYFILE_DEV.exists():
        try:
            _CAMINHO_KEYFILE_DEV.unlink()
        except OSError:
            pass
        raise RuntimeError(
            f"FLASK_SECRET_KEY ausente em dev mesmo após carregar o keyfile "
            f"'{_CAMINHO_KEYFILE_DEV.name}' (arquivo truncado/corrompido). "
            "O keyfile foi removido — reinicie a aplicação para regenerá-lo."
        )
    raise RuntimeError("FLASK_SECRET_KEY não definida. Defina no .env para produção.")

HMAC_SECRET_KEY = os.getenv("HMAC_SECRET_KEY", "" if _IS_PRODUCTION else None)
if not HMAC_SECRET_KEY:
    raise RuntimeError("HMAC_SECRET_KEY não definida. Defina no .env para produção.")

MAX_PROJETOS_POR_LIDER = 10
MAX_PARTICIPANTES_POR_PROJETO = 10
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")
RATE_LIMIT_GERAL = "30 per minute"

DATABASE_URL = os.getenv("DATABASE_URL", "")
if not DATABASE_URL and _IS_PRODUCTION:
    raise RuntimeError(
        "DATABASE_URL não definida. Defina no .env "
        "(TiDB Cloud → Connection string) para produção."
    )

MYSQL_SSL_CA = os.getenv("MYSQL_SSL_CA", "")

SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USUARIO = os.getenv("SMTP_USUARIO", "")
SMTP_SENHA = os.getenv("SMTP_SENHA", "")
SMTP_REMETENTE = os.getenv("SMTP_REMETENTE", "")

APP_URL = os.getenv("APP_URL", "http://localhost:5173")

REDIS_URL = os.getenv("REDIS_URL", "memory://")

SOCK_SERVER_OPTIONS: dict = {"ping_interval": 25}

TTL_TOKEN_CONFIRMACAO_SEGUNDOS = 86400
TTL_TOKEN_RESET_SEGUNDOS = 3600

CATALOGO_MODELOS_LUNA: dict[str, dict] = {
    "gemini4": {
        "nome_exibicao": "Gemini 4 Hydrogen",
        "transporte": "google-genai",
        "modelo_id": "gemini-4-hydrogen",
        "thinking_levels": ["low", "medium", "high", "xhigh"],
        "multimodal": True,
        "arquivos_permitidos": ["texto", "imagem", "video"],
        "nota": "Gemini 4 Hydrogen com nível extra xhigh; slot Gemini padrão.",
    },
    "kimi": {
        "nome_exibicao": "Kimi K3.1 Pro",
        "transporte": "requests-nvidia-kimi",
        "modelo_id": "moonshotai/kimi-k3.1-pro",
        "thinking_levels": ["low", "high", "max"],
        "params": {"max_tokens": 16384, "seed": 0},
        "multimodal": True,
        "arquivos_permitidos": ["texto", "imagem"],
        "nota": "Slot NVIDIA com reasoning_effort low/high/max; aceita texto e imagem.",
    },
    "nemotron": {
        "nome_exibicao": "Nemotron 3.5 Super VL",
        "transporte": "requests-nvidia-nemotron",
        "modelo_id": "nvidia/nemotron-3.5-super-vl-120b-a12b",
        "thinking_levels": ["low", "high"],
        "params": {
            "temperature": 1,
            "top_p": 0.95,
            "max_tokens": 16384,
            "seed": 42,
        },
        "multimodal": True,
        "arquivos_permitidos": ["texto", "imagem"],
        "nota": "Nemotron VL com reasoning_effort low/high e orquestração explícita de ferramentas.",
    },
    "gemma": {
        "nome_exibicao": "Gemma 4",
        "transporte": "google-genai",
        "modelo_id": "gemma-4-31b-it",
        "thinking_levels": ["high"],
        "params": {"modelo_fallback": "gemma-4-26b-it"},
        "multimodal": True,
        "arquivos_permitidos": ["texto", "imagem", "video"],
        "nota": "Gemma 4 usa raciocínio profundo (HIGH) fixo.",
    },
}

MODELO_PADRAO_LUNA = "gemini4"
MODELO_PADRAO_AGENTES = "gemini4"

PRESETS_PESQUISA = {
    "blog": {
        "rotulo": "Blog Post Engajador",
        "instrucoes": (
            "Escreva um blog post engajador e acessível, com abertura envolvente, "
            "linguagem fluida e exemplos concretos, sem perder o rigor factual."
        ),
    },
    "academico": {
        "rotulo": "Relatório Técnico-Acadêmico",
        "instrucoes": (
            "Escreva um relatório técnico-acadêmico formal, com precisão "
            "terminológica, análise crítica, coesão lógica e evidências citadas."
        ),
    },
    "dossie": {
        "rotulo": "Executivo-Dossiê",
        "instrucoes": (
            "Escreva um dossiê executivo direto, com síntese estratégica, "
            "achados prioritários, riscos, evidências e recomendações acionáveis."
        ),
    },
}

MIN_SUBTOPICOS_PESQUISA = 3
MAX_SUBTOPICOS_PESQUISA = 5
MAX_IMAGENS_ARTIGO = 4
MAX_BYTES_IMAGEM_EXPORT = 10 * 1024 * 1024
AVALIADORA_TOLERANCIA_CONVERGENCIA = 1.0
AVALIADORA_MAX_RODADAS = 3

THINKING_LEVEL_PADRAO = "high"

MODELO_TITULO_CHAT = "nemotron"

MAX_MENSAGENS_LUNA_DIA = 100

MAX_SUGESTOES_IDEIAS_DIA = 50

MAX_DOC_GERACAO_DIA = 50

RATE_LIMIT_IA = "10 per minute"

STORAGE_LOCAL_RAIZ = os.getenv(
    "STORAGE_LOCAL_RAIZ",
    os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "storage_local"
    ),
)

TIPOS_STORAGE: tuple[str, ...] = (
    "avatares",
    "diagramas",
    "anexos",
    "diario",
    "documentos",
)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
