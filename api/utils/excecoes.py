class IFOrbitError(Exception):
    def __init__(self, mensagem: str, tipo: str = "error"):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.tipo = tipo


class ProjetoNotFoundError(IFOrbitError):
    def __init__(self, mensagem: str = "Projeto não encontrado."):
        super().__init__(mensagem, tipo="error")


class AcessoNegadoError(IFOrbitError):
    def __init__(self, mensagem: str = "Você não tem permissão para esta ação."):
        super().__init__(mensagem, tipo="error")


class LimiteExcedidoError(IFOrbitError):
    def __init__(self, mensagem: str, tipo: str = "warning"):
        super().__init__(mensagem, tipo=tipo)


class ErroInternoIAError(IFOrbitError):
    def __init__(self, mensagem: str = "Erro na inteligência artificial. Tente novamente."):
        super().__init__(mensagem, tipo="error")


class NomeProjetoDuplicadoError(IFOrbitError):
    def __init__(self, mensagem: str = "Você já possui um projeto com este nome."):
        super().__init__(mensagem, tipo="warning")
