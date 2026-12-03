import logging
import re
from concurrent.futures import ThreadPoolExecutor

from api.configuracoes import (
    AVALIADORA_MAX_RODADAS,
    AVALIADORA_TOLERANCIA_CONVERGENCIA,
)
from api.repositories.avaliacao_repo import AvaliacaoRepo
from api.services.agentes_pesquisa import _chamar_agente, entrada_modelo
from api.utils.excecoes import IFOrbitError

logger = logging.getLogger(__name__)

MSG_FALHA_AVALIACAO = (
    "Não foi possível concluir a avaliação agora. Tente novamente."
)

_POLL_INTERO = 0.5

AVALIADORES: list[dict] = [
    {
        "id": "inovacao",
        "rotulo": "Avaliador 1 — Inovação & Impacto",
        "foco": (
            "originalidade do problema, relevância social/comunitária, "
            "impacto potencial e alinhamento com o propósito da feira"
        ),
    },
    {
        "id": "tecnica",
        "rotulo": "Avaliador 2 — Técnica & Metodologia",
        "foco": (
            "método científico, objetivos/hipóteses, fundamentação, "
            "viabilidade técnica, dados e resultados"
        ),
    },
    {
        "id": "alinhamento",
        "rotulo": "Avaliador 3 — Alinhamento & Comunicação",
        "foco": (
            "clareza e organização do documento, comunicação científica, "
            "cronograma/orçamento coerentes e aderência ao formato da "
            "BraganTec"
        ),
    },
]

CRITERIOS_PADRAO = """CRITÉRIOS OFICIAIS DE AVALIAÇÃO DA BRAGANTEC (fallback):
1. Problema e relevância (0-10): o problema é real, localizável e \
importante para a comunidade?
2. Método e fundamentação (0-10): objetivos claros, método adequado, \
referências confiáveis?
3. Execução e resultados (0-10): o que foi construído/medido é coerente \
com o proposto? Resultados sustentam as conclusões?
4. Comunicação e formato (0-10): documento organizado, linguagem \
científica acessível, dentro do formato da feira?
5. Viabilidade e continuidade (0-10): cronograma/orçamento realistas, \
potencial de continuidade?
A NOTA FINAL é a média ponderada dos critérios (pesos iguais) na escala \
0-10 com UMA casa decimal."""

_SKILL_CRITERIOS = "criterios-de-avaliação-da-bragantec"

_MODO_DISCUSSAO = """Você é um dos 3 avaliadores oficiais da feira de \
ciências BraganTec, avaliando o projeto de um estudante do IFSP Bragança \
Paulista. Aplique os critérios oficiais com rigor e franqueza \
construtiva. Escreva em português do Brasil.

FORMATO OBRIGATÓRIO DA SUA FALA (máximo 180 palavras):
**Nota: <0-10, uma casa decimal>**
<justificativa citando critérios específicos — pontos fortes e as 1-2 \
melhorias mais importantes>"""

def _raiz_skills():
    from pathlib import Path

    return Path(__file__).resolve().parents[1] / "skills"


def _pasta_criterios():
    raiz = _raiz_skills()
    canonica = raiz / _SKILL_CRITERIOS
    if canonica.is_dir():
        return canonica

    nome_extraido = _SKILL_CRITERIOS.encode("utf-8").decode("cp850")
    return raiz / nome_extraido


def carregar_criterios() -> str:
    pasta = _pasta_criterios()
    try:
        if pasta.is_dir():
            partes: list[str] = []
            skilmd = pasta / "SKILL.md"
            if skilmd.is_file():
                partes.append(skilmd.read_text(encoding="utf-8", errors="replace"))
            for arquivo in sorted(pasta.glob("*")):
                if arquivo.name == "SKILL.md" or not arquivo.is_file():
                    continue
                if arquivo.suffix.lower() in (".md", ".txt", ".csv"):
                    partes.append(
                        f"{arquivo.name}:\n"
                        + arquivo.read_text(encoding="utf-8", errors="replace")
                    )
            texto = "\n\n".join(parte.strip() for parte in partes if parte.strip())
            if texto:
                return texto
    except OSError:
        logger.info("[avaliadora] skill de critérios indisponível no disco")
    return CRITERIOS_PADRAO

class AvaliadoraError(IFOrbitError):
    def __init__(self, mensagem: str = MSG_FALHA_AVALIACAO):
        super().__init__(mensagem, tipo="error")

def _nota_de(texto: str) -> float:
    trecho = texto[:600]
    padroes = (
        r"Nota:\s*([0-9]+(?:[.,][0-9])?)",
        r"nota\s*(?:final)?\s*(?:de|:|=)\s*([0-9]+(?:[.,][0-9])?)",
    )
    for padrao in padroes:
        achou = re.search(padrao, trecho, re.IGNORECASE)
        if achou:
            valor = float(achou.group(1).replace(",", "."))
            if 0.0 <= valor <= 10.0:
                return round(valor, 1)
    raise ValueError("nota não encontrada")

def _contexto_do_projeto(projeto: dict) -> str:
    campos = (
        ("nome", "Nome"),
        ("area", "Área"),
        ("resumo", "Resumo"),
        ("metodologia", "Metodologia"),
        ("resultados", "Resultados esperados"),
        ("cronograma", "Cronograma"),
        ("orcamento", "Orçamento"),
        ("referencias", "Referências"),
    )
    linhas = []
    for chave, rotulo in campos:
        valor = str(projeto.get(chave) or "").strip()
        if valor:
            linhas.append(f"{rotulo}: {valor}")
    return "\n".join(linhas) or "(projeto sem detalhes preenchidos)"

def _falar_avaliador(
    entrada: dict,
    criterios: str,
    contexto_projeto: str,
    foco: str,
    pares: str | None,
    nivel: str | None = None,
) -> str:
    sistema = (
        f"{_MODO_DISCUSSAO}\n\nSEU FOCO PRINCIPAL: {foco}.\n\n"
        f"CRITÉRIOS OFICIAIS DA FEIRA:\n{criterios}\n\n"
        f"PROJETO SOB AVALIAÇÃO:\n{contexto_projeto}"
    )
    if pares:
        sistema += (
            f"\n\nRODADA DE REVISÃO — os comentários dos seus pares "
            f"(responda concordando/refutando PONTUALMENTE e ajuste a "
            f"nota se convencido):\n{pares}"
        )
    return _chamar_agente(entrada, sistema, "Apresente sua avaliação.", nivel=nivel)

def _moderador(
    entrada: dict,
    criterios: str,
    contexto_projeto: str,
    transcript: str,
    nivel: str | None = None,
) -> tuple[float, str]:
    sistema = (
        "Você é o MODERADOR da banca da BraganTec. Os 3 avaliadores "
        "discutiram o projeto; consolide a NOTA FINAL na escala 0-10 "
        "(uma casa decimal, coerente com as notas finais dos "
        "avaliadores — a média é o piso da decisão) e escreva o "
        "PARECER CONCLUSIVO em até 150 palavras: pontos fortes, "
        "melhorias prioritárias e recomendação para a feira.\n\n"
        f"CRITÉRIOS OFICIAIS:\n{criterios}\n\n"
        f"PROJETO:\n{contexto_projeto}\n\n"
        f"TRANSCRIÇÃO DA DISCUSSÃO:\n{transcript}\n\n"
        "FORMATO OBRIGATÓRIO:\n**Nota final: <0-10, uma casa decimal>**\n"
        "<parecer conclusivo>"
    )
    texto = _chamar_agente(entrada, sistema, "Consolide a avaliação.", nivel=nivel)
    try:
        nota = _nota_de(texto)
    except ValueError as erro:
        logger.warning("[avaliadora] moderador sem nota parseável")
        raise AvaliadoraError(
            "A banca não conseguiu consolidar a nota desta vez. Tente novamente."
        ) from erro
    return nota, texto

def _por_titulo(nome_avaliador: str, texto: str) -> str:
    return f"### {nome_avaliador}\n\n{texto.strip()}\n"

def _obter_projeto(usuario_id: str, projeto_id: str) -> dict:
    from api.services.projeto_servico import ProjetoServico

    return ProjetoServico().obter_projeto(usuario_id, projeto_id)

def executar_avaliacao(
    avaliacao_id,
    usuario_id,
    projeto_id,
    modelo: str,
    thinking_level: str | None = None,
) -> None:
    repo = AvaliacaoRepo()
    try:
        from api.services.luna_servico import _resolver_contexto_modelo_persistido

        modelo_efetivo, nivel_efetivo = _resolver_contexto_modelo_persistido(
            modelo, thinking_level
        )
        entrada = entrada_modelo(modelo_efetivo)
        repo.atualizar_campos(
            avaliacao_id, usuario_id, estado="em_andamento", rodada=0
        )

        projeto_detalhe = _obter_projeto(str(usuario_id), str(projeto_id))
        projeto = projeto_detalhe.get("projeto") or {}
        contexto_projeto = _contexto_do_projeto(projeto)
        criterios = carregar_criterios()

        notas: dict[str, float] = {}
        falas: dict[str, str] = {}
        transcript: list[str] = []
        convergiu = False

        for rodada in range(1, AVALIADORA_MAX_RODADAS + 1):
            repo.atualizar_campos(avaliacao_id, usuario_id, rodada=rodada)

            pares = None
            if rodada > 1:
                pares = "\n\n".join(
                    f"### {a['rotulo']}\n{falas[a['id']]}"
                    for a in AVALIADORES
                    if a["id"] in falas
                )
            with ThreadPoolExecutor(max_workers=3) as pool:
                futuros = {
                    avaliador["id"]: pool.submit(
                        _falar_avaliador,
                        entrada,
                        criterios,
                        contexto_projeto,
                        avaliador["foco"],
                        pares,
                        nivel=nivel_efetivo,
                    )
                    for avaliador in AVALIADORES
                }
            for avaliador in AVALIADORES:
                fala = futuros[avaliador["id"]].result()
                falas[avaliador["id"]] = fala
                transcript.append(_por_titulo(avaliador["rotulo"], fala))
                notas[avaliador["id"]] = _nota_de(fala)
                repo.atualizar_campos(
                    avaliacao_id,
                    usuario_id,
                    discussao="\n\n".join(transcript),
                )

            valores = list(notas.values())
            amplitude = max(valores) - min(valores)
            if amplitude <= AVALIADORA_TOLERANCIA_CONVERGENCIA:
                convergiu = True
                break
            if rodada < AVALIADORA_MAX_RODADAS:
                transcript.append(
                    "### Banca\n\nAmplitude "
                    f"{amplitude:.1f} — nova rodada de discussão.\n"
                )
                repo.atualizar_campos(
                    avaliacao_id,
                    usuario_id,
                    discussao="\n\n".join(transcript),
                )

        if not convergiu:
            transcript.append(
                "### Banca\n\nSem convergência após "
                f"{AVALIADORA_MAX_RODADAS} rodadas — o moderador consolida.\n"
            )
            repo.atualizar_campos(
                avaliacao_id, usuario_id, discussao="\n\n".join(transcript)
            )

        nota, parecer = _moderador(
            entrada,
            criterios,
            contexto_projeto,
            "\n\n".join(transcript),
            nivel=nivel_efetivo,
        )
        transcript.append(_por_titulo("Moderador — Nota Final", parecer))
        repo.atualizar_campos(
            avaliacao_id,
            usuario_id,
            estado="concluida",
            discussao="\n\n".join(transcript),
            nota_valor=nota,
            nota=parecer,
        )
    except AvaliadoraError as erro:
        logger.warning("[avaliadora] falha amigável: %s", erro.mensagem)
        try:
            repo.atualizar_campos(
                avaliacao_id, usuario_id, estado="falha", erro=erro.mensagem
            )
        except Exception:
            logger.exception("[avaliadora] falha ao persistir erro")
    except Exception as erro:
        logger.exception(
            "[avaliadora] falha inesperada (%s)", type(erro).__name__
        )
        try:
            repo.atualizar_campos(
                avaliacao_id, usuario_id, estado="falha", erro=MSG_FALHA_AVALIACAO
            )
        except Exception:
            logger.exception("[avaliadora] falha ao persistir erro inesperado")
