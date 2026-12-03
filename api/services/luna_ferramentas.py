import logging
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tavily import TavilyClient

from api.repositories.projeto_repo import ProjetoRepo
from api.services import documentos_servico

logger = logging.getLogger(__name__)

_SKILLS_DIR = str(Path(__file__).resolve().parents[1] / "skills")

_SKILLS_BASE_REAL = os.path.realpath(_SKILLS_DIR)

_EXTENSOES_SKILL = (".md", ".txt", ".csv")

skills_cache: str | None = None

FERRAMENTA_GERAR_GRAFICO = {
    "type": "function",
    "function": {
        "name": "gerar_grafico",
        "description": "Gera um gráfico PNG transparente com dados quantitativos reais e retorna seu Markdown local.",
        "parameters": {
            "type": "object",
            "properties": {
                "tipo": {"type": "string", "enum": ["bar", "line", "pie", "percentage"]},
                "titulo": {"type": "string"},
                "rotulos": {"type": "array", "items": {"type": "string"}},
                "valores": {"type": "array", "items": {"type": "number"}},
            },
            "required": ["tipo", "titulo", "rotulos", "valores"],
        },
    },
}

FERRAMENTAS = [
    {
        "type": "function",
        "function": {
            "name": "load_skill",
            "description": "Consulta conhecimento local sobre BraganTec, diagramas UML ou cartões CRC.",
            "parameters": {
                "type": "object",
                "properties": {
                    "skill_nome": {"type": "string"},
                    "arquivo": {"type": "string"}
                },
                "required": ["skill_nome"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_online",
            "description": "Pesquisa na internet via Tavily (motor de busca para IA, dados em tempo real).",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"}
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "orquestrar_ferramentas",
            "description": "Executa em paralelo até 4 ferramentas de leitura (não mutantes), padronizando chamadas múltiplas em uma única tool.",
            "parameters": {
                "type": "object",
                "properties": {
                    "chamadas": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "nome": {"type": "string"},
                                "argumentos": {"type": "object"},
                            },
                            "required": ["nome", "argumentos"],
                        },
                    }
                },
                "required": ["chamadas"],
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "buscar_projeto",
            "description": "Busca um projeto específico por nome aproximado, evitando carregar todos os projetos. Retorna detalhes completos apenas dos correspondentes.",
            "parameters": {
                "type": "object",
                "properties": {
                    "nome": {"type": "string"}
                },
                "required": ["nome"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "obter_projetos_usuario",
            "description": "Busca os projetos do usuário atual.",
            "parameters": {"type": "object", "properties": {}}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "gerar_diagrama",
            "description": "Gera diagramas UML/PlantUML (classe, sequencia, atividade, caso_de_uso).",
            "parameters": {
                "type": "object",
                "properties": {
                    "tipo": {"type": "string"},
                    "titulo": {"type": "string"},
                    "codigo_puml": {"type": "string"}
                },
                "required": ["tipo", "titulo", "codigo_puml"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "gerar_crc_cards",
            "description": "Gera Cartões CRC como imagens PNG.",
            "parameters": {
                "type": "object",
                "properties": {
                    "historias_usuario": {"type": "array", "items": {"type": "object"}}
                },
                "required": ["historias_usuario"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "gravar_documento",
            "description": "Grava um documento de texto/markdown na seção de documentos de um projeto (precisa de aprovação do usuário antes de escrever).",
            "parameters": {
                "type": "object",
                "properties": {
                    "projeto_id": {"type": "string"},
                    "titulo": {"type": "string"},
                    "conteudo_markdown": {"type": "string"},
                    "alvo": {"type": "string"}
                },
                "required": ["projeto_id", "titulo", "conteudo_markdown"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "listar_documentos",
            "description": "Lista os documentos (nome, tipo, tamanho, resumo de uma linha) de um projeto — metadados apenas, sem o conteúdo dos arquivos.",
            "parameters": {
                "type": "object",
                "properties": {
                    "projeto_id": {"type": "string"}
                },
                "required": ["projeto_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "ler_documento",
            "description": "Lê o conteúdo integral de UM documento do projeto (trunca em ~50.000 caracteres com aviso quando excede).",
            "parameters": {
                "type": "object",
                "properties": {
                    "documento_id": {"type": "string"}
                },
                "required": ["documento_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "salvar_diagrama",
            "description": "Salva o PNG de um diagrama já gerado como documento da seção de documentos de um projeto (precisa de aprovação do usuário antes de escrever).",
            "parameters": {
                "type": "object",
                "properties": {
                    "projeto_id": {"type": "string"},
                    "titulo": {"type": "string"},
                    "tipo_diagrama": {"type": "string"},
                    "nome_png": {"type": "string"}
                },
                "required": ["projeto_id", "titulo", "tipo_diagrama", "nome_png"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "criar_tarefa",
            "description": "Cria uma tarefa no quadro Orbit de um projeto (precisa de aprovação do usuário antes de escrever).",
            "parameters": {
                "type": "object",
                "properties": {
                    "projeto_id": {"type": "string"},
                    "titulo": {"type": "string"},
                    "descricao": {"type": "string"},
                    "historia_id": {"type": "string"},
                    "responsaveis": {"type": "array", "items": {"type": "string"}},
                    "prioridade": {"type": "string"},
                    "prazo": {"type": "string"},
                    "coluna_destino": {"type": "string"}
                },
                "required": ["projeto_id", "titulo"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "mover_tarefa",
            "description": "Move uma tarefa existente do quadro Orbit para outra coluna (precisa de aprovação do usuário antes de escrever).",
            "parameters": {
                "type": "object",
                "properties": {
                    "projeto_id": {"type": "string"},
                    "tarefa_id": {"type": "string"},
                    "coluna_destino": {"type": "string"}
                },
                "required": ["projeto_id", "tarefa_id", "coluna_destino"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "gerar_historia",
            "description": "Gera uma ou mais histórias de usuário no backlog do projeto como entidade estruturada (US-### automático — a história NÃO é um documento markdown). No máximo 10 histórias por pedido. (precisa de aprovação do usuário antes de escrever).",
            "parameters": {
                "type": "object",
                "properties": {
                    "projeto_id": {"type": "string"},
                    "historias": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "titulo": {"type": "string"},
                                "frase": {"type": "string"},
                                "criterios": {"type": "string"},
                                "descricao": {"type": "string"}
                            },
                            "required": ["titulo", "frase"]
                        }
                    }
                },
                "required": ["projeto_id", "historias"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "listar_historias",
            "description": "Lista as histórias de usuário do backlog de um projeto (títulos e frases).",
            "parameters": {
                "type": "object",
                "properties": {
                    "projeto_id": {"type": "string"}
                },
                "required": ["projeto_id"]
            }
        }
    },
    FERRAMENTA_GERAR_GRAFICO,
]


def parse_skill_md(conteudo: str, nome_pasta: str) -> tuple[str, str, str]:
    nome = nome_pasta
    descricao = ""
    corpo = conteudo.strip()
    if not corpo.startswith("---"):
        return nome, descricao, corpo

    partes = corpo.split("---", 2)
    if len(partes) != 3:
        return nome, descricao, corpo

    frontmatter = partes[1]
    corpo = partes[2].strip()
    for linha in frontmatter.splitlines():
        if ":" not in linha:
            continue
        chave, valor = linha.split(":", 1)
        valor = valor.strip().strip("\"'")
        if chave.strip() == "name":
            nome = valor
        elif chave.strip() == "description":
            descricao = valor
    return nome, descricao, corpo


def carregar_skills_system_prompt() -> str:
    global skills_cache
    if skills_cache is not None:
        return skills_cache

    raiz = Path(_SKILLS_DIR)
    try:
        pastas = sorted(p for p in raiz.iterdir() if p.is_dir())
    except OSError:
        return "Nenhuma skill encontrada."

    partes: list[str] = []
    for pasta in pastas:
        cabecalho = pasta / "SKILL.md"
        if not cabecalho.is_file():
            continue
        try:
            conteudo = cabecalho.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        nome, descricao, corpo = parse_skill_md(conteudo, pasta.name)
        cabecalho_skill = f"### skill: {nome}"
        if descricao:
            cabecalho_skill += f"\n{descricao}"
        partes.append(f"{cabecalho_skill}\n\n{corpo}")

    skills_cache = "\n\n".join(partes) if partes else "Nenhuma skill encontrada."
    return skills_cache


def contida_na_base_de_skills(caminho: str) -> bool:
    resolvido = os.path.realpath(caminho)
    return resolvido == _SKILLS_BASE_REAL or resolvido.startswith(_SKILLS_BASE_REAL + os.sep)


def _arquivos_da_skill(pasta: Path) -> list[Path]:
    arquivos: list[Path] = []
    for item in sorted(pasta.iterdir()):
        if not item.is_file() or item.name == "SKILL.md":
            continue
        if item.suffix.lower() in _EXTENSOES_SKILL:
            arquivos.append(item)
    return arquivos


def _ler_texto(caminho: Path) -> str:
    try:
        return caminho.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def _definir_skill(pasta: Path, skill_nome: str, arquivos: list[Path]) -> str:
    partes = [f"--- [SKILL COMPLETA: {skill_nome}] ---"]
    skilmd = _ler_texto(pasta / "SKILL.md")
    partes.append(f"REGRAS (SKILL.md): {skilmd}")
    for arquivo in arquivos:
        partes.append(f"{arquivo.name}:\n{_ler_texto(arquivo)}")
    return "\n\n".join(partes)


def load_skill(skill_nome: str, arquivo: str = "") -> str:
    bruto = str(skill_nome or "").strip()
    if (
        not bruto
        or bruto.startswith("/")
        or bruto.startswith("\\")
        or Path(bruto).is_absolute()
        or Path(bruto).drive
    ):
        return ""
    skill_nome = bruto.replace("\\", "/").strip("/ ")
    pasta = os.path.join(_SKILLS_DIR, skill_nome)
    if not contida_na_base_de_skills(pasta):
        return ""
    alvo = Path(pasta)
    if not alvo.is_dir():
        return f"Erro: Skill '{skill_nome}' não encontrada."

    if arquivo:
        nome = (arquivo or "").strip().replace("\\", "/").lstrip("/ ")
        if not contida_na_base_de_skills(os.path.join(_SKILLS_DIR, skill_nome, nome)):
            return ""
        extensao = os.path.splitext(nome)[1].lower()
        if extensao not in _EXTENSOES_SKILL:
            return ""
        alvo_arquivo = alvo / nome
        mesmo = f"{alvo_arquivo.name}:\n{_ler_texto(alvo_arquivo)}"
        return f"--- [ARQUIVO DA SKILL: {skill_nome}/{nome}] ---\n{mesmo}"

    return _definir_skill(alvo, skill_nome, _arquivos_da_skill(alvo))


def search_online(query: str) -> str:
    from api.configuracoes import TAVILY_API_KEY
    if not TAVILY_API_KEY:
        return "Erro: TAVILY_API_KEY não configurada. Adicione ao .env."

    try:
        cliente = TavilyClient(api_key=TAVILY_API_KEY)
        resposta = cliente.search(
            query=query,
            search_depth="advanced",
            max_results=5,
            chunks_per_source=5,
        )
    except Exception as erro:  # noqa: BLE001 — ferramenta nunca explode
        return f"Erro ao pesquisar: {erro}"

    resultados = resposta.get("results") or []
    if not resultados:
        return "Nenhum resultado encontrado."

    partes = []
    for indice, item in enumerate(resultados, start=1):
        titulo = item.get("title") or "Sem título"
        url = item.get("url") or ""
        conteudo = item.get("content") or ""
        partes.append(f"[{indice}] {titulo}\nURL: {url}\n{conteudo}")
    return "\n\n".join(partes)


def _campo(item, nome: str, padrao: str = "") -> str:
    if isinstance(item, dict):
        valor = item.get(nome, padrao)
    else:
        valor = getattr(item, nome, padrao)
    return str(valor) if valor is not None else padrao


def _secao_projetos(titulo: str, itens: list) -> list[str]:
    linhas = [titulo]
    for item in itens:
        nome = _campo(item, "nome", "Projeto sem nome")
        status = _campo(item, "status", "-")
        projeto_id = _campo(item, "id")
        categoria = _campo(item, "categoria", "-")
        resumo = _campo(item, "resumo")[:240]
        linhas.append(
            f"- id={projeto_id} | {nome} (Status: {status}, {categoria})"
        )
        if resumo:
            linhas.append(f"  Resumo: {resumo}")
    return linhas


def obter_projetos_usuario(usuario_id: str) -> str:
    try:
        repo = ProjetoRepo()
        bruto = str(usuario_id)
        try:
            alvo = uuid.UUID(bruto)
        except (ValueError, TypeError):
            alvo = bruto
        como_lider = repo.listar_por_lider(alvo) or []
        como_participante = repo.listar_por_participante(alvo) or []
    except Exception as erro:  # noqa: BLE001 — ferramenta nunca explode
        return f"Erro ao buscar projetos: {erro}"

    if not como_lider and not como_participante:
        return "O usuário não possui nenhum projeto."

    linhas: list[str] = []
    if como_lider:
        linhas.extend(_secao_projetos("Projetos onde é líder:", como_lider))
    if como_participante:
        linhas.append("")
        linhas.extend(
            _secao_projetos("Projetos onde participa:", como_participante)
        )
    return "\n".join(linhas)


def buscar_projeto(args, contexto) -> str:
    nome = str((args or {}).get("nome") or "").strip()
    if not nome:
        return "Erro: informe parte do nome do projeto."

    repo = ProjetoRepo()
    try:
        projetos = repo.buscar_por_nome(
            uuid.UUID(str(contexto.usuario_id)), nome
        )
    except Exception as erro:  # noqa: BLE001 — ferramenta nunca explode
        return f"Erro ao buscar projeto: {erro}"

    if not projetos:
        return f"Nenhum projeto encontrado com o nome '{nome}'."

    partes = []
    for projeto in projetos:
        partes.append(
            f"id={projeto.id}\nNome: {projeto.nome}\n"
            f"Status: {projeto.status}\nCategoria: {projeto.categoria}\n"
            f"Resumo: {projeto.resumo or ''}\n"
            f"Metodologia: {projeto.metodologia or ''}\n"
            f"Cronograma: {projeto.cronograma or ''}"
        )
    return "\n\n".join(partes)


def gerar_grafico(args, usuario_id: str) -> str:
    from api.services import grafico_servico

    return grafico_servico.gerar_grafico(args, usuario_id)


def gerar_diagrama(args, usuario_id: str) -> str:
    from api.services import diagrama_servico

    argumentos = dict(args or {})
    tipo = str(argumentos.get("tipo", ""))
    titulo = str(argumentos.get("titulo", ""))
    codigo_puml = str(argumentos.get("codigo_puml", ""))
    try:
        png_bytes = diagrama_servico.renderizar_png_kroki(codigo_puml)
        salvo = diagrama_servico.salvar_diagrama(
            usuario_id=usuario_id,
            tipo=tipo,
            titulo=titulo,
            png_bytes=png_bytes,
            puml_texto=codigo_puml,
        )
    except diagrama_servico.ErroDiagrama as erro:
        return f"Erro ao gerar diagrama: {erro}"
    except Exception as erro:  # noqa: BLE001 — ferramenta nunca explode
        logger.exception("falha interna na tool gerar_diagrama")
        return f"Erro ao gerar diagrama: {erro}"

    from api.services import storage_local

    base_local = storage_local.url_arquivo(
        usuario_id, "diagramas", salvo["nome_png"]
    )
    puml_local = storage_local.url_arquivo(
        usuario_id, "diagramas", salvo["nome_puml"]
    )
    return (
        f"Diagrama gerado com sucesso!\n\n"
        f"![{titulo}]({base_local})\n\n"
        f"- Imagem PNG: {base_local}\n"
        f"- Código PlantUML: {puml_local}"
    )


def gerar_crc_cards(args, usuario_id: str) -> str:
    from api.services import diagrama_servico

    historias = (args or {}).get("historias_usuario")
    if not isinstance(historias, list) or not historias:
        return "Erro ao gerar CRC cards: informe as histórias de usuário."

    prefixo = uuid.uuid4().hex[:8]
    cartoes: list[tuple[str, str, str]] = []
    try:
        for historia in historias:
            dados = historia if isinstance(historia, dict) else dict(historia)
            png_bytes = diagrama_servico.gerar_crc_card_bytes(dados)
            salvo = diagrama_servico.salvar_crc(
                usuario_id=usuario_id,
                titulo=str(dados.get("id", "")),
                png_bytes=png_bytes,
                prefixo=prefixo,
            )
            cartoes.append(
                (str(dados.get("id", "")), str(dados.get("classe", "")), salvo["nome"])
            )
    except Exception as erro:  # noqa: BLE001 — ferramenta nunca explode
        logger.exception("falha interna na tool gerar_crc_cards")
        return f"Erro ao gerar CRC cards: {erro}"

    from api.services import storage_local

    linhas = []
    for historia_id, classe, nome in cartoes:
        local = storage_local.url_arquivo(usuario_id, "diagramas", nome)
        linhas.append(f"- **{classe}** ({historia_id}): {local}")
    return f"Cartões CRC gerados ({len(cartoes)}):\n\n" + "\n".join(linhas)


def gravar_documento(args, usuario_id: str) -> str:
    argumentos = dict(args or {})
    projeto_id = str(argumentos.get("projeto_id", ""))
    titulo = str(argumentos.get("titulo", ""))
    conteudo = str(argumentos.get("conteudo_markdown", ""))

    if not projeto_id or not titulo or not conteudo:
        return "Erro: informe projeto_id, titulo e conteudo_markdown."

    try:
        resultado = documentos_servico.gravar_documento(
            usuario_id=usuario_id,
            projeto_id=projeto_id,
            titulo=titulo,
            conteudo=conteudo,
        )
    except Exception as erro:  # noqa: BLE001 — ferramenta nunca explode
        logger.exception("falha interna na tool gravar_documento")
        return f"Erro ao gravar documento: {erro}"

    if not resultado.get("sucesso"):
        return f"Erro ao gravar documento: {resultado.get('erro')}"

    return (
        f"Documento '{titulo}' gravado com sucesso!\n\n"
        f"- URL: {resultado.get('url')}\n"
        f"- Tamanho: {resultado.get('tamanho_bytes', 0)} bytes"
    )


def salvar_diagrama(args, usuario_id: str) -> str:
    argumentos = dict(args or {})
    projeto_id = str(argumentos.get("projeto_id", ""))
    titulo = str(argumentos.get("titulo", ""))
    tipo_diagrama = str(argumentos.get("tipo_diagrama", "classe"))
    nome_png = str(argumentos.get("nome_png", ""))

    if not projeto_id or not titulo or not nome_png:
        return "Erro: informe projeto_id, titulo, tipo_diagrama e nome_png."

    try:
        from api.services import storage_local

        caminho_png = storage_local.caminho_absoluto(
            usuario_id, "diagramas", nome_png
        )
        with open(caminho_png, "rb") as f:
            png_bytes = f.read()

        from api.services import documentos_servico

        resultado = documentos_servico.salvar_diagrama_como_documento(
            usuario_id=usuario_id,
            projeto_id=projeto_id,
            tipo_diagrama=tipo_diagrama,
            titulo=titulo,
            png_bytes=png_bytes,
            puml_texto="",
        )
    except Exception as erro:  # noqa: BLE001 — ferramenta nunca explode
        logger.exception("falha interna na tool salvar_diagrama")
        return f"Erro ao salvar diagrama como documento: {erro}"

    if not resultado.get("sucesso"):
        return f"Erro ao salvar diagrama como documento: {resultado.get('erro')}"

    return (
        f"Diagrama '{titulo}' salvo como documento com sucesso!\n\n"
        f"- URL: {resultado.get('url')}\n"
        f"- Tipo: {resultado.get('tipo')}\n"
        f"- Tamanho: {resultado.get('tamanho_bytes', 0)} bytes"
    )


def criar_tarefa(args, usuario_id: str) -> str:
    argumentos = dict(args or {})
    projeto_id = str(argumentos.get("projeto_id", ""))
    titulo = str(argumentos.get("titulo", ""))
    descricao = str(argumentos.get("descricao") or "")
    coluna = str(argumentos.get("coluna_destino") or "to_do")
    prioridade = str(argumentos.get("prioridade") or "media")
    prazo = str(argumentos.get("prazo") or "")
    historia_id = str(argumentos.get("historia_id") or "")
    responsaveis = [
        str(r) for r in (argumentos.get("responsaveis") or [])
    ]

    if not projeto_id or not titulo:
        return "Erro: informe projeto_id e titulo."

    try:
        from api.services.tarefa_servico import TarefaServico

        tarefa = TarefaServico().criar_tarefa(
            usuario_id=usuario_id,
            projeto_id=projeto_id,
            titulo=titulo,
            descricao=descricao or None,
            coluna=coluna,
            prioridade=prioridade,
            prazo=prazo or None,
            historia_id=historia_id or None,
            responsaveis=[uuid.UUID(r) for r in responsaveis],
            autor_nome=None,
        )
    except Exception as erro:  # noqa: BLE001 — ferramenta nunca explode
        logger.exception("falha interna na tool criar_tarefa")
        return f"Erro ao criar tarefa: {erro}"

    return (
        f"Tarefa '{tarefa['titulo']}' criada na coluna {tarefa['coluna']} "
        f"(US da história: {tarefa.get('historia_id') or '—'})."
    )


def mover_tarefa(args, usuario_id: str) -> str:
    argumentos = dict(args or {})
    projeto_id = str(argumentos.get("projeto_id", ""))
    tarefa_id = str(argumentos.get("tarefa_id", ""))
    coluna_destino = str(argumentos.get("coluna_destino", ""))

    if not projeto_id or not tarefa_id or not coluna_destino:
        return "Erro: informe projeto_id, tarefa_id e coluna_destino."

    try:
        from api.services.tarefa_servico import TarefaServico

        tarefa = TarefaServico().mover_tarefa(
            usuario_id=usuario_id,
            projeto_id=projeto_id,
            tarefa_id=tarefa_id,
            coluna=coluna_destino,
            autor_nome=None,
        )
    except Exception as erro:  # noqa: BLE001 — ferramenta nunca explode
        logger.exception("falha interna na tool mover_tarefa")
        return f"Erro ao mover tarefa: {erro}"

    return f"Tarefa '{tarefa['titulo']}' movida para {tarefa['coluna']}."


MAX_HISTORIAS_POR_PEDIDO = 10


def gerar_historia(args, usuario_id: str) -> str:
    argumentos = dict(args or {})
    projeto_id = str(argumentos.get("projeto_id", ""))
    historias = argumentos.get("historias")

    if not projeto_id:
        return "Erro: informe o projeto_id."
    if not isinstance(historias, list) or len(historias) == 0:
        return "Erro: informe as histórias de usuário."
    if len(historias) > MAX_HISTORIAS_POR_PEDIDO:
        return (
            f"Erro: informe no máximo {MAX_HISTORIAS_POR_PEDIDO} histórias "
            "por pedido — nada foi gravado."
        )

    try:
        from api.services.historia_servico import HistoriaServico

        service = HistoriaServico()
        gravadas = 0
        linhas = []
        for item in historias:
            titulo = str(item.get("titulo", "") or "")
            frase = str(item.get("frase", "") or "")
            if not titulo or not frase:
                return f"Erro: informe título e frase da história #{gravadas + 1}."
            criterios = str(item.get("criterios") or "")
            descricao = str(item.get("descricao") or "")
            h = service.criar_historia(
                usuario_id=usuario_id,
                projeto_id=projeto_id,
                titulo=titulo,
                frase=frase,
                criterios=criterios,
                descricao=descricao,
                autor_nome=None,
            )
            gravadas += 1
            linhas.append(f"{h['codigo']} — {h['titulo']}")
    except Exception as erro:  # noqa: BLE001 — ferramenta nunca explode
        logger.exception("falha interna na tool gerar_historia")
        return f"Erro: {erro} ({gravadas} histórias gravadas antes da falha)"

    return "Histórias gravadas:\n" + "\n".join(linhas)


def listar_historias(args, usuario_id: str, contexto) -> str:
    argumentos = dict(args or {})
    projeto_id = str(
        argumentos.get("projeto_id")
        or getattr(contexto, "projeto_id", None)
        or ""
    )
    if not projeto_id:
        return "Erro: informe o projeto_id para listar as histórias."

    try:
        from api.services.projeto_servico import ProjetoServico

        ProjetoServico().obter_projeto(usuario_id, projeto_id)
    except Exception:
        return f"Erro: não há acesso ao projeto {projeto_id}."

    try:
        from api.repositories import HistoriaRepo

        historias = HistoriaRepo().listar_por_projeto(
            uuid.UUID(str(projeto_id)), limite=30
        )
    except Exception as erro:  # noqa: BLE001 — ferramenta nunca explode
        logger.exception("falha na tool listar_historias")
        return f"Erro ao listar histórias: {erro}"

    if not historias:
        return "Este projeto não tem histórias de usuário."

    linhas = ["Histórias de usuário do projeto:"]
    for historia in historias:
        linhas.append(
            f"{historia.codigo} — {historia.titulo} ({historia.status}): {historia.frase}"
        )
    return "\n".join(linhas)


def listar_documentos(args, usuario_id: str, contexto) -> str:
    argumentos = dict(args or {})
    projeto_id = str(
        argumentos.get("projeto_id")
        or getattr(contexto, "projeto_id", None)
        or ""
    )
    if not projeto_id:
        return "Erro: informe o projeto_id para listar os documentos."

    try:
        resumos = documentos_servico.listar_resumos_projeto(projeto_id)
    except Exception as erro:  # noqa: BLE001 — ferramenta nunca explode
        logger.exception("falha na tool listar_documentos")
        return f"Erro ao listar documentos: {erro}"

    if not resumos:
        return "Este projeto ainda não possui documentos."

    linhas = ["Documentos do projeto:"]
    for doc in resumos:
        linhas.append(
            f"- {doc['nome']} ({doc['tipo']}, {doc['tamanho_bytes']} bytes): "
            f"{doc['resumo_um_linha']}"
        )
    return "\n".join(linhas)


def ler_documento(args, usuario_id: str, contexto) -> str:
    argumentos = dict(args or {})
    documento_id = str(argumentos.get("documento_id", ""))
    if not documento_id:
        return "Erro: informe o documento_id para ler o documento."

    try:
        resultado = documentos_servico.ler_documento_conteudo(
            documento_id=documento_id,
            usuario_id=usuario_id,
        )
    except Exception as erro:  # noqa: BLE001 — ferramenta nunca explode
        logger.exception("falha na tool ler_documento")
        return f"Erro ao ler documento: {erro}"

    conteudo = resultado.get("conteudo", "")
    texto_truncado = resultado.get("texto_truncado", False)
    total = resultado.get("total_caracteres", 0)

    if texto_truncado:
        aviso = (
            f"\n\n[AVISO: o documento tem {total} caracteres e foi truncado "
            f"em ~{documentos_servico.LIMITE_CARACTERES_EXTRACAO:,} caracteres. "
            f"Peça um trecho específico se precisar de mais.]"
        )
    else:
        aviso = ""

    return f"Conteúdo do documento ({total} caracteres):\n\n{conteudo}{aviso}"


FERRAMENTAS_PARALELAS_PERMITIDAS = frozenset(
    {
        "load_skill",
        "search_online",
        "obter_projetos_usuario",
        "buscar_projeto",
        "listar_documentos",
        "ler_documento",
        "listar_historias",
    }
)


def orquestrar_ferramentas(args, contexto) -> str:
    chamadas = (args or {}).get("chamadas")
    if not isinstance(chamadas, list) or not chamadas:
        raise ValueError("Informe de 1 a 4 chamadas de leitura.")
    if len(chamadas) > 4:
        raise ValueError("No máximo 4 chamadas paralelas.")

    for chamada in chamadas:
        if not isinstance(chamada, dict):
            raise ValueError("Cada chamada deve ser um objeto.")
        nome = chamada.get("nome")
        if nome not in FERRAMENTAS_PARALELAS_PERMITIDAS:
            raise ValueError(f"Ferramenta não permitida em paralelo: {nome}")
        if not isinstance(chamada.get("argumentos", {}), dict):
            raise ValueError("Os argumentos devem ser um objeto.")

    with ThreadPoolExecutor(max_workers=len(chamadas)) as pool:
        futuros = [
            pool.submit(
                dispatch_tool,
                chamada["nome"],
                chamada.get("argumentos", {}),
                contexto,
            )
            for chamada in chamadas
        ]
    resultados = [futuro.result() for futuro in futuros]
    return "\n\n".join(
        f"### {chamada['nome']}\n{resultado}"
        for chamada, resultado in zip(chamadas, resultados, strict=True)
    )


def dispatch_tool(nome: str, args, contexto) -> str:
    argumentos = dict(args or {})
    try:
        if nome == "orquestrar_ferramentas":
            return orquestrar_ferramentas(argumentos, contexto)
        if nome == "load_skill":
            return load_skill(
                str(argumentos.get("skill_nome", "")),
                str(argumentos.get("arquivo", "")),
            )
        if nome == "search_online":
            return search_online(str(argumentos.get("query", "")))
        if nome == "obter_projetos_usuario":
            return obter_projetos_usuario(str(contexto.usuario_id))
        if nome == "buscar_projeto":
            return buscar_projeto(argumentos, contexto)
        if nome == "gerar_diagrama":
            return gerar_diagrama(argumentos, str(contexto.usuario_id))
        if nome == "gerar_grafico":
            return gerar_grafico(argumentos, str(contexto.usuario_id))
        if nome == "gerar_crc_cards":
            return gerar_crc_cards(argumentos, str(contexto.usuario_id))
        if nome == "gravar_documento":
            return gravar_documento(argumentos, str(contexto.usuario_id))
        if nome == "salvar_diagrama":
            return salvar_diagrama(argumentos, str(contexto.usuario_id))
        if nome == "listar_documentos":
            return listar_documentos(
                argumentos, str(contexto.usuario_id), contexto
            )
        if nome == "ler_documento":
            return ler_documento(
                argumentos, str(contexto.usuario_id), contexto
            )
        if nome == "criar_tarefa":
            return criar_tarefa(argumentos, str(contexto.usuario_id))
        if nome == "mover_tarefa":
            return mover_tarefa(argumentos, str(contexto.usuario_id))
        if nome == "gerar_historia":
            return gerar_historia(argumentos, str(contexto.usuario_id))
        if nome == "listar_historias":
            return listar_historias(
                argumentos, str(contexto.usuario_id), contexto
            )
    except Exception as erro:  # noqa: BLE001 — nunca 500 no turn de tool
        return f"Erro: {erro}"
    return f"Erro: Função '{nome}' não encontrada."
