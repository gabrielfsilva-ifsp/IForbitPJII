import logging
import time
from typing import Any, Iterator

from google import genai
from google.genai import types

from api.configuracoes import GEMINI_API_KEY
from api.services.motor_backoff import Provedor429

logger = logging.getLogger(__name__)

_PAUSA_ENTRE_TURNOS_FERRAMENTA = 3.0

ERRO_SEM_DISPATCH = "Erro: dispatch de ferramentas não configurado."


def _niveis_de_thinking(entrada: dict) -> list[str]:
    niveis = entrada.get("thinking_levels")
    if niveis is None:
        niveis = (entrada.get("params") or {}).get("thinking_levels")
    return list(niveis or [])


def _declaracoes_para_gemini(ferramentas: list[dict]) -> list:
    declaracoes = []
    for item in ferramentas or []:
        funcao = item.get("function") or item
        declaracoes.append(
            types.FunctionDeclaration(
                name=funcao.get("name", ""),
                description=funcao.get("description", ""),
                parameters=funcao.get("parameters"),
            )
        )
    return [types.Tool(function_declarations=declaracoes)]


def _skills_para_sistema() -> str:
    from api.services.luna_ferramentas import carregar_skills_system_prompt

    return "Ferramentas de suporte disponíveis:\n" + carregar_skills_system_prompt()


class TransporteGemini:
    def __init__(self, entrada: dict) -> None:
        self._entrada = entrada
        self._modelo_id = entrada.get("modelo_id") or ""
        self._niveis = _niveis_de_thinking(entrada)
        self._modelo_fallback = (entrada.get("params") or {}).get("modelo_fallback")

        self._modelo_ativo = self._modelo_id

    def stream(
        self,
        mensagem: str,
        historico: list[dict] | None = None,
        thinking_level: str | None = None,
        nome_usuario: str = "Usuário",
        **extras: Any,
    ) -> Iterator[dict]:
        ferramentas = extras.pop("ferramentas", None) or None
        dispatch_ferramenta = extras.pop("dispatch_ferramenta", None) or None
        em_loop = bool(ferramentas) and bool(dispatch_ferramenta)

        if not GEMINI_API_KEY:
            yield {
                "tipo": "erro",
                "conteudo": "GEMINI_API_KEY não configurada.",
            }
            return

        nivel = self._normalizar_thinking(thinking_level)
        try:
            client = genai.Client(api_key=GEMINI_API_KEY)
        except Exception as exc:  # pragma: no cover — falha de configuração
            logger.error("[luna] falha ao criar o client do Gemini: %s", type(exc).__name__)
            yield {"tipo": "erro", "conteudo": "Erro na API."}
            return

        sistema = self._system_instruction(nome_usuario, nivel)
        system_override = str(extras.pop("system_override", "") or "").strip()
        if system_override:
            sistema += "\n\n" + system_override
        if em_loop:
            sistema += "\n\n" + _skills_para_sistema()
            yield from self._stream_com_ferramentas(
                client,
                mensagem,
                historico or [],
                types.GenerateContentConfig(
                    system_instruction=sistema,
                    tools=_declaracoes_para_gemini(ferramentas),
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(
                        disable=True
                    ),
                    thinking_config=types.ThinkingConfig(
                        thinking_level=nivel,
                        include_thoughts=True,
                    ),
                ),
                dispatch_ferramenta,
            )
            return

        yield from self._stream_simples(
            client,
            mensagem,
            historico or [],
            types.GenerateContentConfig(
                system_instruction=sistema,
                thinking_config=types.ThinkingConfig(
                    thinking_level=nivel,
                    include_thoughts=True,
                ),
            ),
        )

    def _mensagem_fallback(self) -> str:
        nome = self._entrada.get("nome_exibicao") or "do modelo"
        return (
            f"O modelo {nome} está instável no momento. "
            "Iniciando fallback para o modelo de reserva..."
        )

    @staticmethod
    def _e_instabilidade_provedor(exc: Exception) -> bool:
        mensagem = str(exc)
        return (
            "500" in mensagem
            or "503" in mensagem
            or "Internal error" in mensagem
        )

    def _abrir_com_fallback(
        self,
        client: Any,
        contents: list,
        config: types.GenerateContentConfig,
    ) -> Iterator[dict]:
        self._modelo_ativo = self._modelo_id
        while True:
            try:
                stream = client.models.generate_content_stream(
                    model=self._modelo_ativo,
                    contents=contents,
                    config=config,
                )
                return stream
            except Exception as exc:
                if _e_429(exc):
                    retry_after = _retry_after(exc)
                    logger.warning("[luna] provedor respondeu 429")
                    raise Provedor429(
                        retry_after_segundos=retry_after
                    ) from exc
                if (
                    self._modelo_ativo == self._modelo_id
                    and self._modelo_fallback
                    and self._e_instabilidade_provedor(exc)
                ):
                    self._modelo_ativo = self._modelo_fallback
                    logger.warning(
                        "[luna] instabilidade no modelo primário (%s); "
                        "executando fallback para o modelo de reserva",
                        type(exc).__name__,
                    )
                    yield {
                        "tipo": "fallback",
                        "conteudo": self._mensagem_fallback(),
                    }
                    continue
                raise

    def _stream_simples(
        self,
        client: Any,
        mensagem: str,
        historico: list[dict],
        config: types.GenerateContentConfig,
    ) -> Iterator[dict]:
        conteudios = self._montar_historico(historico)
        conteudios.append(
            types.Content(role="user", parts=[types.Part.from_text(text=mensagem)])
        )

        texto_completo = ""
        pensamento_completo = ""
        tokens_entrada = 0
        tokens_saida = 0
        assinatura_final = None

        try:
            resposta = yield from self._abrir_com_fallback(
                client, conteudios, config
            )
            for chunk in resposta:
                uso = getattr(chunk, "usage_metadata", None)
                if uso is not None:
                    tokens_entrada = int(getattr(uso, "prompt_token_count", 0) or 0)
                    tokens_saida = int(getattr(uso, "candidates_token_count", 0) or 0)
                for parte in getattr(chunk, "candidates", None) or []:
                    conteudo = getattr(parte, "content", None)
                    for parte_interna in getattr(conteudo, "parts", None) or []:
                        if getattr(parte_interna, "thought", False):
                            pensamento_completo += parte_interna.text or ""
                            yield {
                                "tipo": "pensamento",
                                "conteudo": parte_interna.text or "",
                            }
                        elif getattr(parte_interna, "text", None):
                            texto_completo += parte_interna.text
                            yield {"tipo": "texto", "conteudo": parte_interna.text}
                        assinatura = getattr(parte_interna, "thought_signature", None)
                        if assinatura:
                            assinatura_final = assinatura
        except Provedor429:
            raise
        except Exception as exc:
            if _e_429(exc):
                retry_after = _retry_after(exc)
                logger.warning("[luna] provedor respondeu 429")
                raise Provedor429(retry_after_segundos=retry_after) from exc
            logger.error("[luna] erro do provedor Gemini: %s", type(exc).__name__)
            yield {"tipo": "erro", "conteudo": f"Erro na API: {exc}"}
            return

        yield {
            "tipo": "fim",
            "conteudo": texto_completo,
            "metadata": {
                "modelo_usado": self._modelo_ativo,
                "tokens_entrada": tokens_entrada,
                "tokens_saida": tokens_saida,
                "thinking_process": pensamento_completo,
                "thought_signature": _assinagem_para_hex(assinatura_final),
            },
        }

    def _stream_com_ferramentas(
        self,
        client: Any,
        mensagem: str,
        historico: list[dict],
        config: types.GenerateContentConfig,
        dispatch_ferramenta: Any,
    ) -> Iterator[dict]:
        hist = self._montar_historico(historico)
        pergunta_atual = [types.Part.from_text(text=mensagem)]
        texto_completo = ""
        pensamento_completo = ""
        tokens_entrada = 0
        tokens_saida = 0
        primeiro_turno = True

        while True:
            try:
                if primeiro_turno:
                    resposta = yield from self._abrir_com_fallback(
                        client,
                        hist + [types.Content(role="user", parts=pergunta_atual)],
                        config,
                    )
                    primeiro_turno = False
                else:
                    resposta = client.models.generate_content_stream(
                        model=self._modelo_ativo,
                        contents=hist
                        + [types.Content(role="user", parts=pergunta_atual)],
                        config=config,
                    )
            except Provedor429:
                raise
            except Exception as exc:
                if _e_429(exc):
                    retry_after = _retry_after(exc)
                    logger.warning("[luna] provedor respondeu 429")
                    raise Provedor429(retry_after_segundos=retry_after) from exc
                logger.error(
                    "[luna] erro do provedor Gemini (tool loop): %s",
                    type(exc).__name__,
                )
                yield {"tipo": "erro", "conteudo": f"Erro na API: {exc}"}
                return

            function_calls: list = []
            resposta_chunk = ""
            parts_para_hist: list = []
            assinatura_rodada = None

            try:
                for chunk in resposta:
                    uso = getattr(chunk, "usage_metadata", None)
                    if uso is not None:
                        tokens_entrada = int(getattr(uso, "prompt_token_count", 0) or 0)
                        tokens_saida = int(getattr(uso, "candidates_token_count", 0) or 0)
                    for parte in getattr(chunk, "candidates", None) or []:
                        conteudo = getattr(parte, "content", None)
                        for parte_interna in getattr(conteudo, "parts", None) or []:
                            assinatura = getattr(parte_interna, "thought_signature", None)
                            if assinatura:
                                assinatura_rodada = assinatura
                            if getattr(parte_interna, "thought", False):
                                trace = parte_interna.text or ""
                                if trace:
                                    pensamento_completo += trace
                                    parts_para_hist.append(parte_interna)
                                    yield {
                                        "tipo": "pensamento",
                                        "conteudo": trace,
                                    }
                                continue
                            if getattr(parte_interna, "function_call", None):
                                function_calls.append(parte_interna)
                                parts_para_hist.append(parte_interna)
                                continue
                            texto = getattr(parte_interna, "text", None)
                            if texto:
                                resposta_chunk += texto
                                yield {"tipo": "texto", "conteudo": texto}
            except Exception as exc:
                if _e_429(exc):
                    retry_after = _retry_after(exc)
                    logger.warning("[luna] provedor respondeu 429")
                    raise Provedor429(retry_after_segundos=retry_after) from exc
                logger.error("[luna] erro no stream Gemini (tool loop): %s", type(exc).__name__)
                yield {"tipo": "erro", "conteudo": f"Erro no stream: {exc}"}
                return

            if resposta_chunk and not any(
                getattr(p, "text", None) == resposta_chunk for p in parts_para_hist
            ):
                parts_para_hist.append(
                    types.Part(
                        text=resposta_chunk,
                        thought_signature=assinatura_rodada,
                    )
                )
            hist.append(types.Content(role="user", parts=pergunta_atual))
            hist.append(types.Content(role="model", parts=parts_para_hist))
            texto_completo += resposta_chunk

            if not function_calls:
                break

            for parte_funcao in function_calls:
                chamada = parte_funcao.function_call
                yield {
                    "tipo": "ferramenta",
                    "conteudo": chamada.name,
                    "args": dict(chamada.args or {}),
                }

            time.sleep(_PAUSA_ENTRE_TURNOS_FERRAMENTA)

            partes_resposta = []
            for parte_funcao in function_calls:
                chamada = parte_funcao.function_call
                try:
                    resultado = dispatch_ferramenta(
                        chamada.name, dict(chamada.args or {})
                    )
                except Exception as erro:  # noqa: BLE001 — tool não 500
                    resultado = f"Erro: {erro}"
                partes_resposta.append(
                    types.Part.from_function_response(
                        name=chamada.name,
                        response={"result": resultado},
                    )
                )
            pergunta_atual = partes_resposta

        yield {
            "tipo": "fim",
            "conteudo": texto_completo,
            "metadata": {
                "modelo_usado": self._modelo_ativo,
                "tokens_entrada": tokens_entrada,
                "tokens_saida": tokens_saida,
                "thinking_process": pensamento_completo,
                "thought_signature": _assinagem_para_hex(assinatura_rodada),
            },
        }

    def _normalizar_thinking(self, thinking_level: str | None) -> str:
        from api.configuracoes import THINKING_LEVEL_PADRAO

        if self._niveis:
            if thinking_level in self._niveis:
                return thinking_level
            return self._niveis[0]
        return thinking_level or THINKING_LEVEL_PADRAO

    @staticmethod
    def _system_instruction(nome_usuario: str, nivel: str) -> str:
        return (
            "Você é a Luna, assistente de projetos científicos do IFSP "
            "Bragança Paulista. Responda em português do Brasil, de forma "
            "clara e prática, ajudando o estudante a levar uma ideia de "
            f"projeto do papel até o formato da feira. Usuário: {nome_usuario}. "
            f"Nível de raciocínio: {nivel}."
        )

    @staticmethod
    def _montar_historico(historico: list[dict]) -> list:
        conteudos = []
        for mensagem in historico:
            papel = "user" if mensagem.get("role") == "user" else "model"
            partes = []
            if papel == "model":
                trace = mensagem.get("thinking_process")
                if trace:
                    partes.append(types.Part(text=trace, thought=True))
                assinatura = mensagem.get("thought_signature")
                if isinstance(assinatura, str) and assinatura:
                    try:
                        assinatura = bytes.fromhex(assinatura)
                    except ValueError:
                        assinatura = assinatura.encode()
                partes.append(
                    types.Part(
                        text=mensagem.get("conteudo") or "",
                        thought_signature=assinatura or None,
                    )
                )
            else:
                partes.append(types.Part(text=mensagem.get("conteudo") or ""))
            conteudos.append(types.Content(role=papel, parts=partes))
        return conteudos


def _e_429(exc: Exception) -> bool:
    codigo = getattr(exc, "code", None)
    status = getattr(exc, "status_code", None)
    return codigo == 429 or status == 429


def _retry_after(exc: Exception) -> int | None:
    resposta = getattr(exc, "response", None)
    cabecalhos = getattr(resposta, "headers", None)
    if not cabecalhos:
        return None
    try:
        return int(cabecalhos.get("Retry-After"))
    except (TypeError, ValueError):
        return None


def _assinagem_para_hex(assinatura: Any) -> str | None:
    if not assinatura:
        return None
    if isinstance(assinatura, (bytes, bytearray)):
        return bytes(assinatura).hex()
    return str(assinatura)
