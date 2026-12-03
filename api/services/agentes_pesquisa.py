import json
import logging
import time
from typing import Iterator

from api.configuracoes import (
    CATALOGO_MODELOS_LUNA,
    MAX_IMAGENS_ARTIGO,
    MAX_SUBTOPICOS_PESQUISA,
    MIN_SUBTOPICOS_PESQUISA,
    MODELO_PADRAO_AGENTES,
    PRESETS_PESQUISA,
)
from api.repositories.pesquisa_repo import PesquisaRepo
from api.services.motor_backoff import MotorBackoff, Provedor429
from api.utils.excecoes import IFOrbitError

logger = logging.getLogger(__name__)

MSG_FALHA_PADRAO = (
    "Não foi possível concluir a pesquisa agora. Tente novamente."
)

MSG_SEM_TAVILY = (
    "Busca na web não configurada (TAVILY_API_KEY ausente no .env). "
    "Peça ao administrador para configurá-la."
)

_POLL_ABORTO_A_CADA = 12

class PesquisaError(IFOrbitError):
    def __init__(self, mensagem: str = MSG_FALHA_PADRAO):
        super().__init__(mensagem, tipo="error")

class PesquisaAbortada(Exception):
    pass

def entrada_modelo(modelo_id: str | None) -> dict:
    chave = modelo_id or MODELO_PADRAO_AGENTES
    entrada = CATALOGO_MODELOS_LUNA.get(chave)
    if entrada is None:
        raise PesquisaError("Modelo indisponível para os agentes da pesquisa.")
    return entrada

def _criar_transporte(entrada: dict):
    transporte = (entrada.get("transporte") or "").lower()
    if transporte == "requests-nvidia-kimi":
        from api.services.transporte_nvidia_kimi import TransporteNvidiaKimi

        return TransporteNvidiaKimi(entrada)
    if transporte == "requests-nvidia-nemotron":
        from api.services.transporte_nvidia_nemotron import (
            TransporteNvidiaNemotron,
        )

        return TransporteNvidiaNemotron(entrada)
    if transporte == "requests-nvidia":
        from api.services.transporte_nvidia import TransporteNvidia

        return TransporteNvidia(entrada)
    if transporte == "google-genai":
        from api.services.transporte_gemini import TransporteGemini

        return TransporteGemini(entrada)
    raise PesquisaError("Transporte de IA desconhecido para os agentes da pesquisa.")

def _chamar_agente(
    entrada: dict,
    sistema: str,
    prompt: str,
    fila=None,
    nivel: str | None = None,
) -> str:
    motor = MotorBackoff()
    while True:
        tentativa = motor.proxima_tentativa()
        try:
            transporte = _criar_transporte(entrada)
            pedacos: list[str] = []
            for evento in transporte.stream(
                mensagem=prompt,
                historico=None,
                thinking_level=nivel,
                nome_usuario="IF Orbit",
                system_override=sistema,
            ):
                tipo = evento.get("tipo")
                if tipo == "texto":
                    pedacos.append(evento.get("conteudo") or "")
                elif tipo == "erro":
                    raise PesquisaError(
                        str(evento.get("conteudo") or MSG_FALHA_PADRAO)
                    )
            return "".join(pedacos)
        except Provedor429 as erro:
            if motor.esgotado:
                raise PesquisaError(
                    "Provedor de IA sobrecarregado após várias tentativas. "
                    "Tente novamente em instantes."
                ) from erro
            espera = motor.calcular_max_espera(erro.retry_after_segundos)
            if fila is not None:
                fila.put({"tipo": "backoff", "espera": espera, "tentativa": tentativa})
            logger.warning(
                "[pesquisa] 429 do provedor — tentativa %d, espera %ds",
                tentativa,
                espera,
            )
            time.sleep(espera)

_PLANEJADOR_SISTEMA = """Você coordena uma equipe de pesquisa no estilo \
STORM (Stanford): simule INTERNAMENTE um diálogo de até 6 trocas entre \
um JORNALISTA (curioso, desconfia do ângulo óbvio, pergunta o que o \
público quer saber de verdade) e um ESPECIALISTA (profundo, aponta \
ângulos não óbvios, dados, controvérsias e lacunas do tema). Consolide \
o diálogo num Plano de Pesquisa Estruturado em português do Brasil.

SAÍDA OBRIGATÓRIA: APENAS um JSON válido (sem markdown, sem texto antes \
ou depois) no formato:
{"angulo": "<recorte editorial do plano em 1 frase>", "subtopicos": \
[{"titulo": "<título do sub-tópico>", "justificativa": "<por que este \
ângulo importa>", "consulta": "<query em linguagem natural para busca \
web>"}]}
com ENTRE 3 E 5 subtopicos, cada consulta curta (≤ 12 palavras), \
cobrindo ângulos NÃO óbvios do tema."""

_RETRY_JSON_SISTEMA = (
    "Devolva APENAS um objeto JSON válido — sem markdown, sem cercas de "
    "código, sem comentários, sem texto antes ou depois. Formato: "
    '{"angulo": "...", "subtopicos": [{"titulo": "...", '
    '"justificativa": "...", "consulta": "..."}]} com entre 3 e 5 '
    "subtópicos."
)

def _extrair_json(texto: str) -> dict | None:
    inicio = texto.find("{")
    if inicio < 0:
        return None
    profundidade = 0
    dentro_string = False
    escape = False
    for indice in range(inicio, len(texto)):
        caractere = texto[indice]
        if dentro_string:
            if escape:
                escape = False
            elif caractere == "\\":
                escape = True
            elif caractere == '"':
                dentro_string = False
            continue
        if caractere == '"':
            dentro_string = True
        elif caractere == "{":
            profundidade += 1
        elif caractere == "}":
            profundidade -= 1
            if profundidade == 0:
                candidato = texto[inicio : indice + 1]
                try:
                    return json.loads(candidato)
                except (ValueError, TypeError):
                    return None
    return None

def _validar_plano(plano: object) -> dict | None:
    if not isinstance(plano, dict):
        return None
    subtopicos = plano.get("subtopicos")
    if not isinstance(subtopicos, list):
        return None
    if not (
        MIN_SUBTOPICOS_PESQUISA
        <= len(subtopicos)
        <= MAX_SUBTOPICOS_PESQUISA
    ):
        return None
    limpos: list[dict] = []
    for item in subtopicos:
        if not isinstance(item, dict):
            return None
        titulo = str(item.get("titulo") or "").strip()
        consulta = str(item.get("consulta") or "").strip() or titulo
        if not titulo or not consulta:
            return None
        limpos.append(
            {
                "titulo": titulo,
                "justificativa": str(item.get("justificativa") or "").strip(),
                "consulta": consulta,
            }
        )
    return {
        "angulo": str(plano.get("angulo") or "").strip(),
        "subtopicos": limpos,
    }

def planejar(entrada: dict, tema: str, fila=None, nivel: str | None = None) -> dict:
    prompt = (
        f"Tema da pesquisa: {tema}\n\nGere o Plano de Pesquisa "
        "Estruturado no formato pedido."
    )
    ultimo_erro: str | None = None
    for tentativa, sistema in enumerate(
        (_PLANEJADOR_SISTEMA, _RETRY_JSON_SISTEMA), start=1
    ):
        bruto = _chamar_agente(entrada, sistema, prompt, fila, nivel=nivel)
        plano = _validar_plano(_extrair_json(bruto))
        if plano is not None:
            return plano
        ultimo_erro = bruto[:200]
        logger.warning(
            "[pesquisa] plano não parseou (tentativa %d, %d chars)",
            tentativa,
            len(bruto),
        )
    logger.error("[pesquisa] plano inválido após 2 tentativas: %r", ultimo_erro)
    raise PesquisaError(
        "O Planejador não conseguiu estruturar o plano desta vez. "
        "Tente reformular o tema."
    )

def pesquisar_subtopico(consulta: str, com_imagens: bool = True) -> dict:
    from api.configuracoes import TAVILY_API_KEY

    if not TAVILY_API_KEY:
        raise PesquisaError(MSG_SEM_TAVILY)

    from tavily import TavilyClient

    cliente = TavilyClient(api_key=TAVILY_API_KEY)
    resposta = cliente.search(
        query=consulta,
        search_depth="advanced",
        include_images=com_imagens,
        max_results=8,
    )
    resultados = []
    for item in resposta.get("results") or []:
        url = str(item.get("url") or "").strip()
        if not url:
            continue
        resultados.append(
            {
                "titulo": str(item.get("title") or "Sem título").strip(),
                "url": url,
                "conteudo": str(item.get("content") or "").strip(),
            }
        )
    imagens: list[dict] = []
    if com_imagens:
        for imagem in resposta.get("images") or []:
            if isinstance(imagem, dict):
                url = str(imagem.get("url") or "").strip()
                pagina = (
                    imagem.get("source")
                    or imagem.get("page_url")
                    or imagem.get("pagina")
                )
                descricao = (
                    imagem.get("description")
                    or imagem.get("alt")
                    or imagem.get("title")
                )
            else:
                url = str(imagem or "").strip()
                pagina = None
                descricao = None
            if url.startswith(("http://", "https://")):
                imagens.append(
                    {
                        "url": url,
                        "pagina": pagina or None,
                        "descricao": descricao or None,
                    }
                )
    return {"resultados": resultados, "imagens": imagens}

def pesquisar_topicos_paralelo(
    subtopicos: list[dict], com_imagens: bool = True
) -> list[dict]:
    saida: list[dict] = []
    for subtopico in subtopicos:
        try:
            saida.append(
                pesquisar_subtopico(
                    subtopico["consulta"], com_imagens=com_imagens
                )
            )
        except PesquisaError:
            raise
        except Exception as erro:
            logger.warning("[pesquisa] busca falhou e segue vazia: %s", erro)
            saida.append({"resultados": [], "imagens": []})
    return saida

_SINTESE_SISTEMA = """Você é o Pesquisador da equipe. Recebe os achados \
brutos da busca web de UM sub-tópico e produz uma síntese de pesquisa em \
português do Brasil: filtra o que é relevante, resume com precisão, \
destaca números/dados, marca citações curtas entre aspas e referencia \
cada fato com o índice [n] da fonte correspondente. NUNCA invente fonte \
ou fato: só use o material fornecido. Se o material estiver vazio, \
escreva uma linha dizendo que a busca não retornou material e qual \
fonte oficial você pesquisaria. Máximo 250 palavras."""

def sintetizar_subtopico(
    entrada: dict,
    subtopico: dict,
    fontes_do_topico: list[dict],
    fila=None,
    nivel: str | None = None,
) -> str:
    partes = [f"Sub-tópico: {subtopico['titulo']}"]
    if fontes_do_topico:
        partes.append("Fontes (índices [n] para citar):")
        for indice, fonte in enumerate(fontes_do_topico, start=1):
            partes.append(
                f"[{indice}] {fonte['titulo']} — {fonte['url']}\n"
                f"Trecho: {fonte['conteudo'][:600]}"
            )
    else:
        partes.append("A busca não retornou resultados.")
    return _chamar_agente(
        entrada,
        _SINTESE_SISTEMA,
        "\n\n".join(partes),
        fila,
        nivel=nivel,
    )

def _sistema_redator(instrucoes_preset: str) -> str:
    return f"""Você é o Redator da equipe de pesquisa. Escreva o ARTIGO \
FINAL em português do Brasil, em Markdown rico, usando EXCLUSIVAMENTE o \
material das sínteses fornecidas (nunca invente fatos ou fontes).

ESTILO PEDIDO: {instrucoes_preset}

REGRAS DE FORMATO:
- Comece com um título # e uma abertura de 1-2 parágrafos;
- Seções ## coerentes com os sub-tópicos; parágrafos densos e curtos;
- Use PELO MENOS uma tabela markdown quando comparar dados;
- Use quotes (> com citação curta entre aspas) e callouts \
(> **Destaque:** ...) onde agregarem;
- Imagens contextuais: se houver imagens verificadas no material, insira \
NO MÁXIMO {MAX_IMAGENS_ARTIGO}, distribuídas nos trechos relevantes, \
SEMPRE no formato ![<legenda>](<url exata fornecida>) — NUNCA invente \
URL nem legenda; use a descrição real fornecida e, se ela estiver \
ausente, use apenas "Imagem relacionada à fonte" e cite a página de \
origem no texto;
- Referências: seção final "## Referências" listando TODAS as fontes \
fornecidas na ordem numerada, no formato `[n] Título — URL`.
- Cite no corpo com [n] referindo-se à lista de Referências.
- Gráficos: quando houver dados quantitativos REAIS nas sínteses e eles \
melhorarem a leitura, chame a ferramenta `gerar_grafico` com tipo \
`bar`, `line`, `pie` ou `percentage`, usando SOMENTE esses valores. \
Copie o Markdown retornado pela ferramenta no artigo, sem alterar a URL. \
Não gere gráfico se faltarem dados reais suficientes."""

def redigir_artigo(
    entrada: dict,
    tema: str,
    preset: str,
    sinteses: list[dict],
    fontes: list[dict],
    imagens: list[dict | str],
    fila=None,
    nivel: str | None = None,
    usuario_id=None,
) -> Iterator[str]:
    instrucoes = (PRESETS_PESQUISA.get(preset) or {}).get(
        "instrucoes", ""
    )
    partes_prompt = [f"Tema: {tema}"]
    for indice, sintese in enumerate(sinteses, start=1):
        partes_prompt.append(
            f"### Síntese {indice} — {sintese['titulo']}\n{sintese['sintese']}"
        )
    if fontes:
        partes_prompt.append("### Fontes (para a seção Referências)")
        for indice, fonte in enumerate(fontes, start=1):
            partes_prompt.append(f"[{indice}] {fonte['titulo']} — {fonte['url']}")
    if imagens:
        partes_prompt.append(
            "### Imagens verificadas (use até "
            f"{MAX_IMAGENS_ARTIGO}; somente estas URLs e descrições reais)"
        )
        for imagem in imagens[:MAX_IMAGENS_ARTIGO]:
            if isinstance(imagem, dict):
                linha = f"- URL: {imagem['url']}"
                if imagem.get("pagina"):
                    linha += f" | Página de origem: {imagem['pagina']}"
                if imagem.get("descricao"):
                    linha += f" | Descrição real: {imagem['descricao']}"
                else:
                    linha += " | Sem descrição real fornecida"
                partes_prompt.append(linha)
            else:
                partes_prompt.append(f"- URL: {imagem}")

    motor = MotorBackoff()
    prompt = "\n\n".join(partes_prompt)
    while True:
        tentativa = motor.proxima_tentativa()
        try:
            transporte = _criar_transporte(entrada)
            extras = {}
            if usuario_id is not None:
                from types import SimpleNamespace

                from api.services.luna_ferramentas import (
                    FERRAMENTA_GERAR_GRAFICO,
                    dispatch_tool,
                )

                extras = {
                    "ferramentas": [FERRAMENTA_GERAR_GRAFICO],
                    "dispatch_ferramenta": (
                        lambda nome, argumentos: dispatch_tool(
                            nome,
                            argumentos,
                            SimpleNamespace(usuario_id=usuario_id),
                        )
                    ),
                }
            for evento in transporte.stream(
                mensagem=prompt,
                historico=None,
                thinking_level=nivel,
                nome_usuario="IF Orbit",
                system_override=_sistema_redator(instrucoes),
                **extras,
            ):
                tipo = evento.get("tipo")
                if tipo == "texto":
                    yield evento.get("conteudo") or ""
                elif tipo == "erro":
                    raise PesquisaError(
                        str(evento.get("conteudo") or MSG_FALHA_PADRAO)
                    )
            return
        except Provedor429 as erro:
            if motor.esgotado:
                raise PesquisaError(
                    "Provedor de IA sobrecarregado após várias tentativas. "
                    "Tente novamente em instantes."
                ) from erro
            espera = motor.calcular_max_espera(erro.retry_after_segundos)
            if fila is not None:
                fila.put({"tipo": "backoff", "espera": espera, "tentativa": tentativa})
                fila.put({"tipo": "artigo_reset"})
            logger.warning(
                "[pesquisa] 429 do provedor no Redator — tentativa %d, espera %ds",
                tentativa,
                espera,
            )
            time.sleep(espera)

def _verificar_aborto(repo: PesquisaRepo, pesquisa_id) -> None:
    if repo.estado(pesquisa_id) == "abortada":
        raise PesquisaAbortada()

def executar_pesquisa(
    pesquisa_id,
    usuario_id,
    tema: str,
    preset: str,
    modelo: str,
    fila,
    modelo_planejador: str | None = None,
    modelo_executor: str | None = None,
    thinking_level_planejador: str | None = None,
    thinking_level_executor: str | None = None,
) -> None:
    repo = PesquisaRepo()
    try:
        from api.services.luna_servico import _resolver_contexto_modelo_persistido

        planejador_efetivo, nivel_planejador = _resolver_contexto_modelo_persistido(
            modelo_planejador or modelo, thinking_level_planejador
        )
        executor_efetivo, nivel_executor = _resolver_contexto_modelo_persistido(
            modelo_executor or modelo, thinking_level_executor
        )
        entrada_planejador = entrada_modelo(planejador_efetivo)
        entrada_executor = entrada_modelo(executor_efetivo)

        repo.atualizar_campos(pesquisa_id, usuario_id, estado="planejando")
        fila.put({"tipo": "estado", "estado": "planejando"})
        _verificar_aborto(repo, pesquisa_id)
        plano = planejar(entrada_planejador, tema, fila, nivel=nivel_planejador)
        plano["modelo_planejador"] = planejador_efetivo
        plano["modelo_executor"] = executor_efetivo
        plano["thinking_level_planejador"] = nivel_planejador
        plano["thinking_level_executor"] = nivel_executor
        repo.atualizar_campos(pesquisa_id, usuario_id, plano=plano)
        fila.put({"tipo": "plano", "plano": plano})

        repo.atualizar_campos(pesquisa_id, usuario_id, estado="pesquisando")
        fila.put({"tipo": "estado", "estado": "pesquisando"})

        subtopicos = plano["subtopicos"]
        total = len(subtopicos)
        com_imagens = entrada_executor.get("multimodal") is True
        achados_por_topico = pesquisar_topicos_paralelo(
            subtopicos, com_imagens=com_imagens
        )

        fontes: list[dict] = []
        urls_vistas: set[str] = set()
        imagens: list[dict] = []
        imagens_vistas: set[str] = set()
        sinteses: list[dict] = []

        for indice, subtopico in enumerate(subtopicos):
            _verificar_aborto(repo, pesquisa_id)
            fila.put(
                {
                    "tipo": "subtopico",
                    "indice": indice + 1,
                    "total": total,
                    "titulo": subtopico["titulo"],
                }
            )
            achados = achados_por_topico[indice]

            fontes_do_topico: list[dict] = []
            for resultado in achados.get("resultados") or []:
                url = resultado["url"]
                if url in urls_vistas:
                    continue
                urls_vistas.add(url)
                fonte = {
                    "titulo": resultado["titulo"],
                    "url": url,
                    "conteudo": resultado["conteudo"],
                }
                fontes.append(fonte)
                fontes_do_topico.append(fonte)
            for candidata in achados.get("imagens") or []:
                url_imagem = (
                    candidata.get("url")
                    if isinstance(candidata, dict)
                    else str(candidata)
                )
                if url_imagem and url_imagem not in imagens_vistas:
                    imagens_vistas.add(url_imagem)
                    imagens.append(
                        candidata
                        if isinstance(candidata, dict)
                        else {"url": url_imagem, "pagina": None, "descricao": None}
                    )

            if fontes_do_topico:
                fontes_parciais = [
                    {"titulo": f["titulo"], "url": f["url"]} for f in fontes
                ]
                repo.atualizar_campos(
                    pesquisa_id, usuario_id, fontes=fontes_parciais
                )
                fila.put(
                    {
                        "tipo": "fontes",
                        "indice": indice + 1,
                        "novas": [
                            {"titulo": f["titulo"], "url": f["url"]}
                            for f in fontes_do_topico
                        ],
                    }
                )

            sintese = sintetizar_subtopico(
                entrada_executor, subtopico, fontes_do_topico, fila, nivel=nivel_executor
            )
            sinteses.append({"titulo": subtopico["titulo"], "sintese": sintese})

        fontes_publicas = [{"titulo": f["titulo"], "url": f["url"]} for f in fontes]

        repo.atualizar_campos(pesquisa_id, usuario_id, estado="redigindo")
        fila.put({"tipo": "estado", "estado": "redigindo"})
        _verificar_aborto(repo, pesquisa_id)

        from api.services import imagens_pesquisa

        imagens_validadas = (
            imagens_pesquisa.validar_imagens(imagens) if com_imagens else []
        )

        pedacos: list[str] = []

        class FilaComReset:
            def put(self, evento):
                if evento.get("tipo") == "artigo_reset":
                    pedacos.clear()
                fila.put(evento)

        for contador, pedaco in enumerate(
            redigir_artigo(
                entrada_executor,
                tema,
                preset,
                sinteses,
                fontes_publicas,
                imagens_validadas,
                FilaComReset(),
                nivel=nivel_executor,
                usuario_id=usuario_id,
            ),
            start=1,
        ):
            pedacos.append(pedaco)
            fila.put({"tipo": "artigo_chunk", "texto": pedaco})
            if contador % _POLL_ABORTO_A_CADA == 0:
                _verificar_aborto(repo, pesquisa_id)

        artigo = "".join(pedacos)
        repo.atualizar_campos(
            pesquisa_id,
            usuario_id,
            estado="concluida",
            artigo=artigo,
            fontes=fontes_publicas,
        )
        fila.put({"tipo": "concluido"})
    except PesquisaAbortada:
        try:
            repo.atualizar_campos(pesquisa_id, usuario_id, estado="abortada")
        except Exception:
            logger.exception("[pesquisa] falha ao persistir abortada")
        fila.put({"tipo": "abortado"})
    except PesquisaError as erro:
        logger.warning("[pesquisa] falha amigável: %s", erro.mensagem)
        try:
            repo.atualizar_campos(
                pesquisa_id, usuario_id, estado="falha", erro=erro.mensagem
            )
        except Exception:
            logger.exception("[pesquisa] falha ao persistir erro")
        fila.put({"tipo": "erro", "conteudo": erro.mensagem})
    except Exception as erro:
        logger.exception("[pesquisa] falha inesperada (%s)", type(erro).__name__)
        try:
            repo.atualizar_campos(
                pesquisa_id, usuario_id, estado="falha", erro=MSG_FALHA_PADRAO
            )
        except Exception:
            logger.exception("[pesquisa] falha ao persistir erro inesperado")
        fila.put({"tipo": "erro", "conteudo": MSG_FALHA_PADRAO})
