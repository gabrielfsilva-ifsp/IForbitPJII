TETO_TENTATIVAS = 10

_SERIE_FIXA: tuple[int, ...] = (5, 10, 20, 40, 60)


class Provedor429(Exception):
    def __init__(
        self,
        mensagem: str = "Provedor sobrecarregado.",
        retry_after_segundos: int | None = None,
    ) -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.retry_after_segundos = retry_after_segundos


def segundos_de_espera(tentativa: int) -> int:
    if tentativa <= len(_SERIE_FIXA):
        return _SERIE_FIXA[tentativa - 1]
    return 60 + 20 * (tentativa - len(_SERIE_FIXA))


class MotorBackoff:
    def __init__(self, teto: int = TETO_TENTATIVAS) -> None:
        self._teto = teto
        self.tentativa = 0

    @property
    def teto(self) -> int:
        return self._teto

    @property
    def esgotado(self) -> bool:
        return self.tentativa >= self._teto

    def proxima_tentativa(self) -> int:
        self.tentativa += 1
        return self.tentativa

    def calcular_max_espera(self, retry_after_segundos: int | None) -> int:
        return max(
            segundos_de_espera(self.tentativa), int(retry_after_segundos or 0)
        )
