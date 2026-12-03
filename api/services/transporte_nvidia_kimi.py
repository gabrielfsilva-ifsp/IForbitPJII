import logging
from typing import Any

from api.services.transporte_nvidia import TransporteNvidia

logger = logging.getLogger(__name__)

CAMPOS_PROIBIDOS: tuple[str, ...] = (
    "temperature",
    "thinking",
    "chat_template_kwargs",
    "thinking_levels",
)
ESFORCOS_VALIDOS: tuple[str, ...] = ("low", "high", "max")
ESFORCO_PADRAO = "high"


class TransporteNvidiaKimi(TransporteNvidia):
    _campos_proibidos = CAMPOS_PROIBIDOS
    _esforcos = ESFORCOS_VALIDOS
    _esforco_padrao = ESFORCO_PADRAO

    def _normalizar_thinking(self, thinking_level: str | None) -> str:
        if thinking_level in self._esforcos:
            return thinking_level
        return self._esforco_padrao

    def _montar_payload(
        self,
        mensagem: str | list,
        historico: list[dict],
        nome_usuario: str,
        nivel: str,
        usuario_id: str | None,
        system_override: str | None = None,
    ) -> dict[str, Any]:
        payload = super()._montar_payload(
            mensagem, historico, nome_usuario, nivel, usuario_id
        )
        mensagens = payload["messages"]

        override = (system_override or "").strip()
        if override:
            mensagens[0]["content"] = f"{mensagens[0]['content']}\n\n{override}"

        for indice, item in enumerate(historico):
            posicao = 1 + indice
            if posicao >= len(mensagens) - 1:
                break
            reasoning = (item or {}).get("thinking_process")
            if reasoning and mensagens[posicao].get("role") == "assistant":
                mensagens[posicao]["reasoning_content"] = reasoning

        for campo in self._campos_proibidos:
            payload.pop(campo, None)

        esforco = nivel if nivel in self._esforcos else self._esforco_padrao
        payload["reasoning_effort"] = esforco
        return payload

    def _montar_mensagem_assistant(
        self,
        texto_turno: str,
        tool_calls: dict[int, dict],
        pensamento_rodada: str,
    ) -> dict[str, Any]:
        mensagem = super()._montar_mensagem_assistant(
            texto_turno, tool_calls, pensamento_rodada
        )
        if pensamento_rodada:
            mensagem["reasoning_content"] = pensamento_rodada
        return mensagem
