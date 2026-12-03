from api.erros import ValidacaoError
from api.services.agentes_pesquisa import _chamar_agente, entrada_modelo
from api.services.luna_servico import _resolver_contexto_modelo_persistido

TIPO_USO_OPINIAO = "sugestoes_ideias"
NOME_RECURSO_OPINIAO = "opiniões da Luna"

MIN_TEXTO_OPINIAO = 20
MAX_TEXTO_OPINIAO = 12_000

_SISTEMA_OPINIAO = """Você é a Luna, mentora de projetos de feira de ciências \
do IFSP. Dê uma OPINIÃO TEXTUAL SIMPLES sobre o rascunho enviado, em \
português do Brasil, com até 180 palavras: 2 pontos fortes, 2 melhorias \
prioritárias e um próximo passo concreto. Seja direta, construtiva e não \
atribua nota. Não altere o texto do usuário e não invente resultados."""


def gerar_opiniao(
    texto: str,
    modelo: str | None = None,
    thinking_level: str | None = None,
) -> str:
    limpo = (texto or "").strip()
    if len(limpo) < MIN_TEXTO_OPINIAO:
        raise ValidacaoError(
            "Descreva o projeto em pelo menos 20 caracteres para pedir uma opinião."
        )
    if len(limpo) > MAX_TEXTO_OPINIAO:
        raise ValidacaoError("Texto muito longo — use até 12.000 caracteres.")
    modelo_efetivo, nivel = _resolver_contexto_modelo_persistido(
        modelo, thinking_level
    )
    entrada = entrada_modelo(modelo_efetivo)
    return _chamar_agente(
        entrada,
        _SISTEMA_OPINIAO,
        f"RASCUNHO DO PROJETO:\n{limpo}",
        nivel=nivel,
    ).strip()
