import logging
import re

from spellchecker import SpellChecker

logger = logging.getLogger(__name__)

ALLOW_LIST: list[str] = [
    "bragantec",
    "ifsp",
    "iforbit",
    "ufsj",
    "bragança",
    "braganca",
    "luna",
    "campus",
    "kanban",
    "scrum",
    "sprint",
    "poster",
    "iot",
    "qr",
    "ia",
    "app",
    "web",
    "postgrest",
    "sqlalchemy",
    "supabase",
    "postgres",
    "flask",
    "jinja",
    "react",
    "vite",
    "htmx",
    "alpine",
    "python",
    "arduino",
    "esp32",
    "mqtt",
    "markdown",
    "plantuml",
    "crc",
    "uml",
    "api",
    "json",
    "sql",
    "http",
    "https",
    "html",
    "css",
    "csv",
    "pdf",
    "pptx",
    "docx",
    "git",
    "github",
    "docker",
    "linux",
    "pt",
    "br",
    "pt-br",
]

_spell = SpellChecker(language="pt", distance=1)
_spell.word_frequency.load_words(ALLOW_LIST)

_PERMITIDAS_CASEFOLD = frozenset(palavra.casefold() for palavra in ALLOW_LIST)

_PADRAO_PALAVRA = re.compile(r"[0-9A-Za-zÀ-ÿ]+")

LIMITE_TEXTO_CORRECAO = 200_000


def verificar_ortografia(texto: str, limite_sugestoes: int = 3) -> list[dict]:
    if not texto:
        return []

    limite = max(0, limite_sugestoes)
    palavras = [palavra.casefold() for palavra in _PADRAO_PALAVRA.findall(texto)]
    desconhecidas = _spell.unknown(palavras)

    erros: list[dict] = []
    for palavra in sorted(desconhecidas):
        if palavra in _PERMITIDAS_CASEFOLD:
            continue
        candidatas = _spell.candidates(palavra) or set()
        ordenadas = sorted(
            candidatas,
            key=lambda c: (-_spell.word_frequency[c], c),
        )[:limite]
        erros.append({"palavra": palavra, "sugestoes": ordenadas})
    return erros
