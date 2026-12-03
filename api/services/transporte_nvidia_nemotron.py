from typing import Any

from api.services.transporte_nvidia import TransporteNvidia


class TransporteNvidiaNemotron(TransporteNvidia):
    _esforcos = ("low", "high")

    def _normalizar_thinking(self, thinking_level: str | None) -> str:
        return thinking_level if thinking_level in self._esforcos else "high"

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
        override = (system_override or "").strip()
        if override:
            payload["messages"][0]["content"] += f"\n\n{override}"
        payload.pop("parallel_tool_calls", None)
        payload.pop("chat_template_kwargs", None)
        payload.pop("thinking", None)
        payload.pop("thinking_levels", None)
        payload["reasoning_effort"] = self._normalizar_thinking(nivel)
        return payload
