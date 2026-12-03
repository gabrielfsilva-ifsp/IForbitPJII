import json
import logging
import os
import uuid
from typing import Any, Iterator

import requests

from api.services.motor_backoff import Provedor429

logger = logging.getLogger(__name__)

INVOKE_URL = "https://integrate.api.nvidia.com/v1/chat/completions"

TEMPO_ESPERA = (10, 600)


class ErroProvedor(Exception):
    pass


def _chave_api() -> str:
    return os.environ.get("NVIDIA_API_KEY") or ""


def _retry_after_da_resposta(resp: Any) -> int | None:
    bruto = (getattr(resp, "headers", None) or {}).get("Retry-After")
    try:
        return int(bruto)
    except (TypeError, ValueError):
        return None


def _niveis_de_thinking(entrada: dict) -> list[str]:
    niveis = entrada.get("thinking_levels")
    if niveis is None:
        niveis = (entrada.get("params") or {}).get("thinking_levels")
    return list(niveis or [])


def _parsear_argumentos(brutos: str) -> dict:
    if not brutos:
        return {}
    try:
        return json.loads(brutos)
    except json.JSONDecodeError:
        return {}


def _parsear_argumentos_ou_none(brutos: str) -> dict | None:
    if not brutos:
        return {}
    try:
        parseado = json.loads(brutos)
    except json.JSONDecodeError:
        return None
    if not isinstance(parseado, dict):
        return None
    return parseado


def _acumular_tool_call(tool_calls: dict[int, dict], pedaco: dict) -> None:
    indice = pedaco.get("index")
    if indice is None:
        indice = len(tool_calls)
    acumulada = tool_calls.setdefault(
        indice, {"id": None, "name": "", "args": ""}
    )
    funcao = pedaco.get("function") or {}
    if pedaco.get("id"):
        acumulada["id"] = pedaco["id"]
    if funcao.get("name"):
        acumulada["name"] = funcao["name"]
    argumentos = funcao.get("arguments")
    if argumentos:
        acumulada["args"] += argumentos


class TransporteNvidia:
    def __init__(self, entrada: dict) -> None:
        self._entrada = entrada
        self._modelo_id = entrada.get("modelo_id") or ""
        self._params = dict(entrada.get("params") or {})
        self._niveis = _niveis_de_thinking(entrada)

    def stream(
        self,
        mensagem: str | list,
        historico: list[dict] | None = None,
        thinking_level: str | None = None,
        nome_usuario: str = "Usuário",
        usuario_id: str | None = None,
        **extras: Any,
    ) -> Iterator[dict]:
        if not self._modelo_id:
            logger.error("[luna-nvidia] entrada do catálogo sem modelo_id")
            yield {
                "tipo": "erro",
                "conteudo": "Modelo indisponível nesta conversa — inicie uma nova.",
            }
            return

        chave = _chave_api()
        if not chave:
            logger.error(
                "[luna-nvidia] sem chave do provedor (NVIDIA_API_KEY)"
            )
            yield {
                "tipo": "erro",
                "conteudo": "Chave do provedor NVIDIA não configurada no .env.",
            }
            return

        ferramentas = extras.pop("ferramentas", None) or None
        dispatch_ferramenta = extras.pop("dispatch_ferramenta", None) or None
        system_override = extras.pop("system_override", None)
        em_loop = bool(ferramentas) and bool(dispatch_ferramenta)

        if not self._modelo_id:
            logger.error("[luna-nvidia] entrada do catálogo sem modelo_id")
            yield {
                "tipo": "erro",
                "conteudo": "Modelo indisponível nesta conversa — inicie uma nova.",
            }
            return

        chave = _chave_api()
        if not chave:
            logger.error(
                "[luna-nvidia] sem chave do provedor (NVIDIA_API_KEY)"
            )
            yield {
                "tipo": "erro",
                "conteudo": "Chave do provedor NVIDIA não configurada no .env.",
            }
            return

        nivel = self._normalizar_thinking(thinking_level)
        payload = self._montar_payload(
            mensagem,
            historico or [],
            nome_usuario,
            nivel,
            usuario_id,
            system_override=system_override,
        )
        if ferramentas:
            payload["tools"] = ferramentas
            payload["tool_choice"] = "auto"
            from api.services.luna_ferramentas import carregar_skills_system_prompt

            nomes_ferramentas = ", ".join(
                item["function"]["name"] for item in ferramentas
            )
            payload["messages"][0]["content"] += (
                f"\n\nFerramentas de suporte disponíveis ({nomes_ferramentas}):\n"
                + carregar_skills_system_prompt()
            )
        headers = {
            "Authorization": f"Bearer {chave}",
            "Accept": "text/event-stream",
        }

        pensamento_completo = ""

        while True:
            texto_turno = ""
            pensamento_rodada = ""
            tool_calls: dict[int, dict] = {}
            resp = None

            try:
                resp = requests.post(
                    INVOKE_URL,
                    headers=headers,
                    json=payload,
                    stream=True,
                    timeout=TEMPO_ESPERA,
                )
                if resp.status_code == 429:
                    logger.warning("[luna-nvidia] provedor respondeu 429")
                    raise Provedor429(
                        retry_after_segundos=_retry_after_da_resposta(resp)
                    )
                if resp.status_code != 200:
                    logger.error(
                        "[luna-nvidia] provedor respondeu HTTP %s",
                        resp.status_code,
                    )
                    raise ErroProvedor(
                        f"Provedor NVIDIA indisponível (HTTP {resp.status_code})."
                    )

                for raw in resp.iter_lines(chunk_size=1):
                    if not raw:
                        continue
                    linha = raw.decode("utf-8")
                    if not linha.startswith("data:"):
                        continue
                    dados = linha[5:].strip()
                    if dados == "[DONE]":
                        break
                    try:
                        chunk = json.loads(dados)
                    except json.JSONDecodeError:
                        continue

                    choices = chunk.get("choices") or []
                    if not choices:
                        continue
                    delta = (choices[0] or {}).get("delta") or {}

                    reasoning = delta.get("reasoning_content")
                    if reasoning:
                        pensamento_completo += reasoning
                        pensamento_rodada += reasoning
                        yield {"tipo": "pensamento", "conteudo": reasoning}

                    conteudo = delta.get("content")
                    if conteudo:
                        texto_turno += conteudo
                        yield {"tipo": "texto", "conteudo": conteudo}

                    for pedaco in delta.get("tool_calls") or []:
                        _acumular_tool_call(tool_calls, pedaco)
            finally:
                if resp is not None:
                    resp.close()

            if not tool_calls:
                yield {
                    "tipo": "fim",
                    "conteudo": texto_turno,
                    "metadata": {
                        "modelo_usado": self._modelo_id,
                        "thinking_process": pensamento_completo,
                    },
                }
                break

            if not em_loop:
                for indice in sorted(tool_calls):
                    chamada = tool_calls[indice]
                    id_resolvido = chamada["id"] or f"call_{uuid.uuid4().hex[:12]}"
                    yield {
                        "tipo": "ferramenta",
                        "id": id_resolvido,
                        "conteudo": chamada["name"],
                        "args": _parsear_argumentos(chamada["args"]),
                    }
                yield {
                    "tipo": "fim",
                    "conteudo": texto_turno,
                    "metadata": {
                        "modelo_usado": self._modelo_id,
                        "thinking_process": pensamento_completo,
                    },
                }
                break

            assistant_msg: dict[str, Any] = self._montar_mensagem_assistant(
                texto_turno, tool_calls, pensamento_rodada
            )
            for indice in sorted(tool_calls):
                chamada = tool_calls[indice]
                if not chamada.get("id_enviar"):
                    chamada["id_enviar"] = (
                        chamada["id"] or f"call_{uuid.uuid4().hex[:12]}"
                    )

                yield {
                    "tipo": "ferramenta",
                    "id": chamada["id_enviar"],
                    "conteudo": chamada["name"],
                    "args": _parsear_argumentos(chamada["args"]),
                }

            payload["messages"].append(assistant_msg)

            for indice in sorted(tool_calls):
                chamada = tool_calls[indice]
                args_parseados = _parsear_argumentos_ou_none(chamada["args"])
                if args_parseados is None:
                    resposta_ferramenta = (
                        "Erro: argumentos JSON inválidos. Reenvie a chamada."
                    )
                else:
                    try:
                        resposta_ferramenta = dispatch_ferramenta(
                            chamada["name"], args_parseados
                        )
                    except Exception as erro:  # noqa: BLE001 — tool não 500
                        resposta_ferramenta = f"Erro: {erro}"
                payload["messages"].append(
                    {
                        "role": "tool",
                        "tool_call_id": chamada["id_enviar"],
                        "name": chamada["name"],
                        "content": resposta_ferramenta,
                    }
                )

    def _normalizar_thinking(self, thinking_level: str | None) -> str:
        from api.configuracoes import THINKING_LEVEL_PADRAO

        if self._niveis:
            if thinking_level in self._niveis:
                return thinking_level
            return self._niveis[0]
        return thinking_level or THINKING_LEVEL_PADRAO

    def _montar_mensagem_assistant(
        self,
        texto_turno: str,
        tool_calls: dict[int, dict],
        pensamento_rodada: str,
    ) -> dict:
        mensagem: dict[str, Any] = {
            "role": "assistant",
            "content": texto_turno or None,
            "tool_calls": [],
        }
        for indice in sorted(tool_calls):
            chamada = tool_calls[indice]
            id_resolvido = (
                chamada.get("id_enviar")
                or chamada.get("id")
                or f"call_{uuid.uuid4().hex[:12]}"
            )
            mensagem["tool_calls"].append(
                {
                    "id": id_resolvido,
                    "type": "function",
                    "function": {
                        "name": chamada["name"],
                        "arguments": chamada["args"],
                    },
                }
            )
        return mensagem

    def _montar_payload(
        self,
        mensagem: str | list,
        historico: list[dict],
        nome_usuario: str,
        nivel: str,
        usuario_id: str | None,
        system_override: str | None = None,
    ) -> dict:
        mensagens: list[dict] = [
            {
                "role": "system",
                "content": self._system_instruction(nome_usuario, nivel),
            }
        ]
        for item in historico:
            papel = "user" if item.get("role") == "user" else "assistant"
            mensagens.append(
                {"role": papel, "content": item.get("conteudo") or ""}
            )

        mensagens.append({"role": "user", "content": mensagem})

        payload: dict[str, Any] = {"model": self._modelo_id, "messages": mensagens}
        payload.update(self._params)
        payload["stream"] = True
        if usuario_id:
            payload["user"] = str(usuario_id)[:8]
        return payload

    @staticmethod
    def _system_instruction(nome_usuario: str, nivel: str) -> str:
        return (
            "Você é a Luna, assistente de projetos científicos do IFSP "
            "Bragança Paulista. Responda em português do Brasil, de forma "
            "clara e prática, ajudando o estudante a levar uma ideia de "
            f"projeto do papel até o formato da feira. Usuário: {nome_usuario}. "
            f"Nível de raciocínio: {nivel}."
        )
