import json
import logging
import re
import time
from typing import Iterator

from api.configuracoes import CATALOGO_MODELOS_LUNA, MODELO_PADRAO_LUNA
from api.services.luna_ferramentas import carregar_skills_system_prompt
from api.services.luna_servico import resolve_adapter
from api.services.motor_backoff import MotorBackoff, Provedor429

logger = logging.getLogger(__name__)

TIPO_USO_IDEIAS = "sugestoes_ideias"

NOME_RECURSO_IDEIAS = "sugestões de ideias"

MSG_ERRO_IDEIAS = "Não foi possível gerar ideias agora. Tente novamente."

QUANTIDADE_IDEIAS_MINIMA = 3
QUANTIDADE_IDEIAS_MAXIMA = 5

_SALVAR_CARTAS = re.compile(
    r'\{"titulo"\s*:\s*"((?:[^"\\]|\\.)*)"\s*,\s*"resumo"\s*:'
    r'\s*"((?:[^"\\]|\\.)*)"\s*\}'
)


def montar_instrucoes_ideias() -> str:
    skills = carregar_skills_system_prompt()
    return (
        "Você é a assistente de ideias da feira de ciências BraganTec "
        "do IFSP Bragança Paulista.\n\n"
        "Regras e critérios da feira (conteúdo de referência):\n\n"
        f"{skills}\n\n"
        'FORMATO OBRIGATÓRIO da resposta: SOMENTE um array JSON no '
        'formato exato [{"titulo": "<título curto>", "resumo": "<resumo '
        'em 1-2 frases>"}, ...] — sem cercas de código, sem texto antes '
        "ou depois, sem comentários. Cada \"resumo\" deve citar ao menos "
        "um critério da feira atendido.\n"
    )


def montar_prompt_ideias(tema: str) -> str:
    oferta = (
        f'Entre {QUANTIDADE_IDEIAS_MINIMA} e {QUANTIDADE_IDEIAS_MAXIMA} '
        "ideias de projeto de ciências para um estudante do IFSP "
        "submeter na BraganTec."
    )
    if tema:
        escopo = (
            f'TEMA pedido pelo usuário: "{tema}" — centre as ideias nele '
            "(pode desdobrá-lo em variações próximas)."
        )
    else:
        escopo = (
            f"{MARCADOR_GENERICO_DO_FLUXO}: proponha ideias VARIADAS e "
            "viáveis, alinhadas às regras e aos critérios da feira."
        )
    return f"Tarefa: {oferta}\n{escopo}"


MARCADOR_GENERICO_DO_FLUXO = "Sem tema definido"


def _carta_de(item: dict) -> dict | None:
    titulo = item.get("titulo")
    resumo = item.get("resumo")
    if not isinstance(titulo, str) or not isinstance(resumo, str):
        return None
    titulo = titulo.strip()
    resumo = resumo.strip()
    if not titulo:
        return None
    return {"titulo": titulo, "resumo": resumo}


def _recortes_de_json(bruto: str) -> list[str]:
    recortes = []
    inicio, fim = bruto.find("["), bruto.rfind("]")
    if inicio != -1 and fim > inicio:
        recortes.append(bruto[inicio : fim + 1])
    objeto_a, objeto_fim = bruto.find("{"), bruto.rfind("}")
    if objeto_a != -1 and objeto_fim > objeto_a:
        recortes.append(bruto[objeto_a : objeto_fim + 1])
    return recortes


def _carta_do_match(grupos: tuple[str, str]) -> dict | None:
    try:
        titulo = json.loads(f'"{grupos[0]}"')
        resumo = json.loads(f'"{grupos[1]}"')
    except ValueError:
        return None
    carta = _carta_de({"titulo": titulo, "resumo": resumo})
    return carta


def _extrair_cartas(texto: str) -> list[dict] | None:
    bruto = (texto or "").strip()
    if not bruto:
        return None

    for recorte in _recortes_de_json(bruto):
        try:
            dados = json.loads(recorte)
        except ValueError:
            continue
        if isinstance(dados, dict):
            dados = [dados]
        if isinstance(dados, list):
            cartas = [
                carta
                for item in dados
                if isinstance(item, dict) and (carta := _carta_de(item))
            ]
            if cartas:
                return cartas

    resgatadas = [
        carta
        for grupos in _SALVAR_CARTAS.findall(bruto)
        if (carta := _carta_do_match(grupos))
    ]
    return resgatadas or None


def gerar_ideias_stream(
    usuario_id: str,
    tema: str = "",
    modelo: str | None = None,
    thinking_level: str | None = None,
) -> Iterator[dict]:
    mensagem = montar_prompt_ideias(tema)
    try:
        modelo_escolhido = modelo or MODELO_PADRAO_LUNA
        adapter = resolve_adapter(
            modelo_escolhido, CATALOGO_MODELOS_LUNA.get(modelo_escolhido)
        )
    except Exception as exc:
        logger.warning(
            "[ideias] adapter indisponível (%s): %s", type(exc).__name__, exc
        )
        yield {"tipo": "erro", "conteudo": MSG_ERRO_IDEIAS}
        return

    motor = MotorBackoff()
    texto = ""
    while True:
        motor.proxima_tentativa()
        try:
            for evento in adapter.stream(
                mensagem=mensagem,
                historico=[],
                thinking_level=thinking_level,
                system_override=montar_instrucoes_ideias(),
            ):
                tipo = evento.get("tipo")
                if tipo == "texto":
                    texto += str(evento.get("conteudo") or "")
                elif tipo == "fim":
                    conteudo = str(evento.get("conteudo") or "")
                    if conteudo.strip():
                        texto = conteudo
            break
        except Provedor429 as erro:
            esperar = motor.calcular_max_espera(erro.retry_after_segundos)
            yield {
                "tipo": "backoff",
                "esperar_segundos": esperar,
                "tentativa": motor.tentativa,
            }
            if motor.esgotado:
                yield {"tipo": "erro", "conteudo": MSG_ERRO_IDEIAS}
                return
            time.sleep(esperar)
        except Exception as exc:
            logger.warning(
                "[ideias] falha do provedor no meio do stream (%s): %s",
                type(exc).__name__,
                exc,
            )
            yield {"tipo": "erro", "conteudo": MSG_ERRO_IDEIAS}
            return

    try:
        cartas = _extrair_cartas(texto)
    except Exception:
        logger.warning("[ideias] falha inesperada ao parsear as ideias")
        cartas = None
    if not cartas:
        yield {"tipo": "erro", "conteudo": MSG_ERRO_IDEIAS}
        return
    yield {"tipo": "cartas", "cartas": cartas}
