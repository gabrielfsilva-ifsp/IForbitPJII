import base64
import logging
import re
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Iterator

from sqlalchemy import update

from api.banco import Sessao
from api.configuracoes import (
    CATALOGO_MODELOS_LUNA,
    MAX_MENSAGENS_LUNA_DIA,
    MODELO_PADRAO_LUNA,
    MODELO_TITULO_CHAT,
    THINKING_LEVEL_PADRAO,
)
from api.models.luna import ChatLuna
from api.repositories import HistoriaRepo, ModeloRepo
from api.repositories.luna_repo import LunaRepo
from api.services import documentos_servico, storage_local
from api.services.motor_backoff import MotorBackoff, Provedor429
from api.services.transporte_gemini import TransporteGemini
from api.services.transporte_nvidia import TransporteNvidia
from api.utils.excecoes import IFOrbitError

logger = logging.getLogger(__name__)

MSG_MODELO_INDISPONIVEL = "Modelo indisponível nesta conversa — inicie uma nova."
TITULO_PADRAO = "Nova Conversa"
TIPO_USO_LUNA_CHAT = "luna_chat"
NOME_RECURSO_LUNA = "mensagens"
MSG_BLOQUEADO_LUNA = (
    "Chat encerrado. Ocorreu um erro inesperado. "
    "Inicie uma nova conversa para continuar."
)

MAX_IMAGENS_POR_MENSAGEM = 8
MAX_VIDEOS_POR_MENSAGEM = 1
MSG_ANEXO_CAPABILIDADE = (
    "Este modelo não aceita arquivos de imagem ou vídeo. "
    "Troque de modelo ou anexe um documento de texto."
)
MSG_ANEXO_LIMITE_MIDIA = (
    "Muita mídia em uma mensagem: o máximo é 8 imagens e 1 vídeo."
)

_RE_LINK_ARQUIVOS = re.compile(r"/api/arquivos/([^/]+)/([^/]+)/([^)\?\" ]+)")

def _candidatos_de_armazenamento(texto: str | None) -> set[tuple[str, str, str]]:
    if not texto:
        return set()
    coletados: set[tuple[str, str, str]] = set()
    for match in _RE_LINK_ARQUIVOS.finditer(texto):
        dono, tipo, nome = match.group(1), match.group(2), match.group(3)
        try:
            uuid.UUID(dono)
        except ValueError:
            continue
        coletados.add((dono, tipo, nome))
    return coletados

class ModeloIndisponivelError(IFOrbitError):
    def __init__(self, mensagem: str = MSG_MODELO_INDISPONIVEL):
        super().__init__(mensagem, tipo="error")

class ConversaNaoEncontradaError(IFOrbitError):
    def __init__(self, mensagem: str = "Conversa não encontrada."):
        super().__init__(mensagem, tipo="error")

class ChatBloqueadoError(IFOrbitError):
    def __init__(self, mensagem: str = MSG_BLOQUEADO_LUNA):
        super().__init__(mensagem, tipo="error")

class AnexoMultimodalError(IFOrbitError):
    def __init__(self, mensagem: str = MSG_ANEXO_CAPABILIDADE):
        super().__init__(mensagem, tipo="error")

@dataclass
class ContextoLuna:
    usuario_id: uuid.UUID
    chat_id: uuid.UUID
    chat_novo: bool
    titulo: str
    modelo: str
    modelo_id: str
    thinking_level: str
    mensagem: str
    historico: list[dict]
    nome_usuario: str
    adapter: Any
    fabrica_curta: Any
    ferramentas: Any | None = None
    dispatch_ferramenta: Any | None = None
    mensagem_provedor: Any | None = None
    documentos_resumo: str | None = None
    historias_resumo: str | None = None
    modelos_resumo: str | None = None

def resolve_adapter(modelo: str, entrada: dict | None) -> Any:
    if not entrada:
        raise ModeloIndisponivelError()
    transporte = entrada.get("transporte")
    if transporte == "google-genai":
        return TransporteGemini(entrada)
    if transporte == "requests-nvidia-kimi":
        from api.services.transporte_nvidia_kimi import TransporteNvidiaKimi

        return TransporteNvidiaKimi(entrada)
    if transporte == "requests-nvidia-nemotron":
        from api.services.transporte_nvidia_nemotron import (
            TransporteNvidiaNemotron,
        )

        return TransporteNvidiaNemotron(entrada)
    if transporte == "requests-nvidia":
        return TransporteNvidia(entrada)
    raise ModeloIndisponivelError()

def _normalizar_titulo_chat(texto: str) -> str:
    linhas = [linha.strip() for linha in texto.splitlines() if linha.strip()]
    if not linhas:
        return ""
    titulo = re.sub(r"^t[ií]tulo\s*:\s*", "", linhas[0], flags=re.IGNORECASE)
    titulo = titulo.strip().strip("\"'`“”‘’")
    titulo = " ".join(titulo.split()[:6])
    return titulo.strip(" .!?;:-")


def gerar_titulo_chat(mensagem: str) -> str:
    try:
        adapter = resolve_adapter(
            MODELO_TITULO_CHAT, CATALOGO_MODELOS_LUNA.get(MODELO_TITULO_CHAT)
        )
        pedacos: list[str] = []
        for evento in adapter.stream(
            mensagem=mensagem[:1000],
            historico=None,
            thinking_level="low",
            nome_usuario="IF Orbit",
            system_override=(
                "Crie um título curto, com no máximo 6 palavras, e somente o título para "
                "a conversa, em português do Brasil, sem aspas, prefixos ou "
                "pontuação final. Não responda à mensagem do usuário, não "
                "explique e não acrescente comentários, mesmo quando ela for "
                "uma pergunta. Transforme o assunto em título. Exemplo: para "
                "'Qual é a capital da França?', a saída deve ser apenas "
                "'Capital da França'."
            ),
        ):
            tipo = evento.get("tipo")
            if tipo == "texto":
                pedacos.append(str(evento.get("conteudo") or ""))
            elif tipo == "erro":
                raise ModeloIndisponivelError()
        titulo = _normalizar_titulo_chat("".join(pedacos))
        return titulo or TITULO_PADRAO
    except Exception as exc:
        logger.warning(
            "[luna] falha ao gerar o título automático: %s", type(exc).__name__
        )
        return TITULO_PADRAO

def entrada_modelo_ativo(modelo: str | None) -> dict | None:
    chave = "gemini4" if modelo == "gemini" else (modelo or MODELO_PADRAO_LUNA)
    return CATALOGO_MODELOS_LUNA.get(chave)

def _validar_limites_multimodal(partes: list[dict]) -> None:
    imagens = sum(1 for parte in partes if parte.get("type") == "image_url")
    videos = sum(1 for parte in partes if parte.get("type") == "video_url")
    if imagens > MAX_IMAGENS_POR_MENSAGEM or videos > MAX_VIDEOS_POR_MENSAGEM:
        raise AnexoMultimodalError(MSG_ANEXO_LIMITE_MIDIA)

def _montar_mensagem_provedor(
    mensagem: str, anexo: dict, entrada: dict | None
) -> str | list[dict]:
    categoria = anexo.get("categoria") or "texto"
    permitidas = (entrada or {}).get("arquivos_permitidos") or []
    if categoria != "texto" and categoria not in permitidas:
        raise AnexoMultimodalError()

    if categoria == "texto":
        nome = anexo.get("nome_original") or anexo.get("nome") or "anexo"
        mime = anexo.get("tipo") or "text/plain"
        conteudo = (anexo.get("dados") or b"").decode("utf-8", errors="replace")
        transcricao = (
            f'O usuário anexou o arquivo "{nome}" (MIME {mime}). '
            f"Conteúdo do arquivo:\n\n{conteudo}\n"
        )
        return f"{mensagem}\n\n{transcricao}"

    dados = anexo.get("dados") or b""
    base64_payload = base64.b64encode(dados).decode("ascii")
    data_uri = (
        f"data:{anexo.get('tipo') or 'application/octet-stream'};"
        f"base64,{base64_payload}"
    )
    partes: list[dict] = [{"type": "text", "text": mensagem}]
    if categoria == "imagem":
        partes.append({"type": "image_url", "image_url": {"url": data_uri}})
    elif categoria == "video":
        partes.append({"type": "video_url", "video_url": {"url": data_uri}})
    _validar_limites_multimodal(partes)
    return partes

def _niveis_disponiveis(entrada: dict) -> list[str]:
    niveis = entrada.get("thinking_levels")
    if niveis is None:
        niveis = (entrada.get("params") or {}).get("thinking_levels")
    if not niveis:
        return [THINKING_LEVEL_PADRAO]
    return list(niveis)

ESTADOS_ATIVOS_PESQUISA: tuple[str, ...] = (
    "pendente",
    "planejando",
    "pesquisando",
    "redigindo",
)
ESTADOS_ATIVOS_AVALIACAO: tuple[str, ...] = ("pendente", "em_andamento")

def _resolver_contexto_modelo_persistido(
    modelo: str | None, thinking_level: str | None
) -> tuple[str, str]:
    chave = "gemini4" if modelo == "gemini" else (modelo or "")
    entrada = CATALOGO_MODELOS_LUNA.get(chave)
    if entrada is None:
        if chave == "minimax" and "kimi" in CATALOGO_MODELOS_LUNA:
            chave = "kimi"
        else:
            chave = MODELO_PADRAO_LUNA
        entrada = CATALOGO_MODELOS_LUNA.get(chave) or {}
    niveis = _niveis_disponiveis(entrada)
    nivel = thinking_level if thinking_level in niveis else THINKING_LEVEL_PADRAO
    return chave, nivel

def modelo_publico_trabalho(
    modelo: str, estado: str, estados_ativos: tuple[str, ...]
) -> str:
    if estado in estados_ativos:
        return _resolver_contexto_modelo_persistido(modelo, None)[0]
    return modelo

class LunaServico:
    def __init__(self, uso_servico: Any | None = None) -> None:
        self._repo = LunaRepo()
        self._uso_servico = uso_servico

    def resolve_adapter(self, modelo: str, entrada: dict | None) -> Any:
        return resolve_adapter(modelo, entrada)

    def preparar_stream(
        self,
        usuario_id: str | uuid.UUID,
        mensagem: str,
        chat_id: str | None,
        modelo: str | None,
        thinking_level: str | None,
        nome_usuario: str = "",
        anexo: dict | None = None,
        projeto_id: str | uuid.UUID | None = None,
    ) -> ContextoLuna:
        uid = uuid.UUID(str(usuario_id))

        self._verificar_cap_diario(uid)

        chat, chat_novo = self._resolver_ou_criar_chat(
            uid, mensagem, chat_id, modelo, thinking_level, projeto_id
        )

        projeto_id_efetivo: uuid.UUID | None = None
        if not chat_novo and getattr(chat, "projeto_id", None) is not None:
            projeto_id_efetivo = chat.projeto_id
        elif projeto_id is not None:
            try:
                projeto_id_efetivo = uuid.UUID(str(projeto_id))
            except (ValueError, TypeError):
                projeto_id_efetivo = None

        documentos_resumo_texto: str | None = None
        historias_resumo_texto: str | None = None
        modelos_resumo_texto: str | None = None
        if projeto_id_efetivo is not None:
            try:
                resumos = documentos_servico.listar_resumos_projeto(
                    str(projeto_id_efetivo)
                )
            except Exception:
                logger.exception(
                    "falha ao injetar lista de documentos no contexto do projeto %s",
                    projeto_id_efetivo,
                )
                resumos = []
            if resumos:
                linhas = [
                    "Documentos do projeto (contexto disponível para consulta):"
                ]
                for doc in resumos:
                    linhas.append(
                        f"- {doc['nome']} ({doc['tipo']}, {doc['tamanho_bytes']} bytes): {doc['resumo_um_linha']}"
                    )
                documentos_resumo_texto = "\n".join(linhas)

            try:
                historias = HistoriaRepo().listar_por_projeto(
                    uuid.UUID(str(projeto_id_efetivo)), limite=30
                )
            except Exception:
                logger.exception(
                    "falha ao injetar lista de histórias no contexto do projeto %s",
                    projeto_id_efetivo,
                )
                historias = []
            if historias:
                linhas_hist = [
                    "Histórias de usuário do projeto (contexto disponível para consulta):"
                ]
                for h in historias:
                    linhas_hist.append(
                        f"{h.codigo} — {h.titulo}: {h.frase}"
                    )
                historias_resumo_texto = "\n".join(linhas_hist)

            try:
                modelos_rows = ModeloRepo().listar_por_projeto(
                    uuid.UUID(str(projeto_id_efetivo)), limite=20
                )
            except Exception:
                logger.exception(
                    "falha ao injetar modelos de dados no contexto do projeto %s",
                    projeto_id_efetivo,
                )
                modelos_rows = []
            if modelos_rows:
                linhas_mod = [
                    "Modelos de dados do projeto (contexto disponível para consulta):"
                ]
                for m in modelos_rows:
                    conteudo = m.conteudo or {}
                    if m.nivel == "conceitual":
                        ents = ", ".join(
                            e.get("nome", "?")
                            for e in (conteudo.get("entidades") or [])[:12]
                        )
                        rels = ", ".join(
                            f"{r.get('nome')} ({r.get('card_a')}:{r.get('card_b')})"
                            for r in (conteudo.get("relacionamentos") or [])[:10]
                        )
                        linhas_mod.append(
                            f"- {m.nome} (conceitual, ER): entidades "
                            f"[{ents or '—'}]; relacionamentos [{rels or '—'}]."
                        )
                    else:
                        tabs = ", ".join(
                            t.get("nome", "?")
                            for t in (conteudo.get("tabelas") or [])[:12]
                        )
                        linhas_mod.append(
                            f"- {m.nome} (lógico): tabelas [{tabs or '—'}]."
                        )
                modelos_resumo_texto = "\n".join(linhas_mod)

        historico = self._montar_historico(uid, chat.id)

        modelo_efetivo, nivel_efetivo = _resolver_contexto_modelo_persistido(
            chat.modelo, chat.thinking_level
        )
        entrada = CATALOGO_MODELOS_LUNA.get(modelo_efetivo)
        mensagem_provedor: str | list[dict] | None = None
        arquivo_url: str | None = None
        arquivo_tipo: str | None = None
        if anexo:
            mensagem_provedor = _montar_mensagem_provedor(mensagem, anexo, entrada)
            arquivo_url = anexo.get("url")
            arquivo_tipo = anexo.get("tipo")

        self._repo.salvar_mensagem(
            uid,
            chat.id,
            role="user",
            conteudo=mensagem,
            thinking_level=nivel_efetivo,
            arquivo_url=arquivo_url,
            arquivo_tipo=arquivo_tipo,
        )

        self._registrar_uso(uid)

        adapter = self.resolve_adapter(modelo_efetivo, entrada)
        modelo_id = (entrada or {}).get("modelo_id") or modelo_efetivo

        fabrica_curta = Sessao.session_factory

        chat_uuid = chat.id
        titulo = chat.titulo
        modelo_final = modelo_efetivo
        thinking_final = nivel_efetivo

        Sessao.commit()
        Sessao.close()

        return ContextoLuna(
            usuario_id=uid,
            chat_id=chat_uuid,
            chat_novo=chat_novo,
            titulo=titulo,
            modelo=modelo_final,
            modelo_id=modelo_id,
            thinking_level=thinking_final,
            mensagem=mensagem,
            historico=historico,
            nome_usuario=nome_usuario,
            adapter=adapter,
            fabrica_curta=fabrica_curta,
            mensagem_provedor=mensagem_provedor,
            documentos_resumo=documentos_resumo_texto,
            historias_resumo=historias_resumo_texto,
            modelos_resumo=modelos_resumo_texto,
        )

    def _verificar_cap_diario(self, usuario_id: uuid.UUID) -> None:
        if self._uso_servico is None:
            return
        self._uso_servico.verificar_limite_diario(
            str(usuario_id),
            TIPO_USO_LUNA_CHAT,
            MAX_MENSAGENS_LUNA_DIA,
            NOME_RECURSO_LUNA,
        )

    def _registrar_uso(self, usuario_id: uuid.UUID) -> None:
        if self._uso_servico is None:
            return
        self._uso_servico.registrar_uso(str(usuario_id), TIPO_USO_LUNA_CHAT)

    def _resolver_ou_criar_chat(
        self,
        usuario_id: uuid.UUID,
        mensagem: str,
        chat_id: str | None,
        modelo: str | None,
        thinking_level: str | None,
        projeto_id: str | uuid.UUID | None = None,
    ) -> tuple[Any, bool]:
        if chat_id:
            chat = self._repo.buscar_chat(usuario_id, uuid.UUID(str(chat_id)))
            if chat is None:
                raise ConversaNaoEncontradaError()
            if chat.bloqueado:
                raise ChatBloqueadoError()
            return chat, False

        modelo_escolhido = (
            modelo if modelo in CATALOGO_MODELOS_LUNA else MODELO_PADRAO_LUNA
        )
        entrada = CATALOGO_MODELOS_LUNA[modelo_escolhido]
        niveis = _niveis_disponiveis(entrada)
        nivel = (
            thinking_level if thinking_level in niveis else THINKING_LEVEL_PADRAO
        )
        titulo = gerar_titulo_chat(mensagem)
        pid = uuid.UUID(str(projeto_id)) if projeto_id else None
        chat = self._repo.criar_chat(
            usuario_id, modelo_escolhido, nivel, titulo, projeto_id=pid
        )
        return chat, True

    def _montar_historico(
        self, usuario_id: uuid.UUID, chat_id: uuid.UUID
    ) -> list[dict]:
        mensagens = self._repo.listar_mensagens(usuario_id, chat_id, limite=50)
        return [
            {
                "role": mensagem.role,
                "conteudo": mensagem.conteudo,
                "thinking_process": mensagem.thinking_process,
                "thought_signature": mensagem.thought_signature,
            }
            for mensagem in reversed(mensagens)
        ]

    def stream_resposta(self, contexto: ContextoLuna) -> Iterator[dict]:
        texto_acumulado = ""
        pensamento_acumulado = ""
        metadata: dict = {}
        texto_final = ""
        motor = MotorBackoff()

        kwargs_extra: dict[str, Any] = {}
        if getattr(contexto, "ferramentas", None) and getattr(
            contexto, "dispatch_ferramenta", None
        ):
            kwargs_extra["ferramentas"] = contexto.ferramentas
            kwargs_extra["dispatch_ferramenta"] = contexto.dispatch_ferramenta

        mensagem_enviada = getattr(contexto, "mensagem_provedor", None)
        if mensagem_enviada is not None:
            kwargs_extra["usuario_id"] = str(contexto.usuario_id)
        else:
            mensagem_enviada = contexto.mensagem
        documentos_resumo = getattr(contexto, "documentos_resumo", None)
        if documentos_resumo and isinstance(mensagem_enviada, str):
            mensagem_enviada = (
                f"{documentos_resumo}\n\nUsuário diz: {mensagem_enviada}"
            )

        historias_resumo = getattr(contexto, "historias_resumo", None)
        if historias_resumo and isinstance(mensagem_enviada, str):
            mensagem_enviada = (
                f"{historias_resumo}\n\nUsuário diz: {mensagem_enviada}"
            )

        modelos_resumo = getattr(contexto, "modelos_resumo", None)
        if modelos_resumo and isinstance(mensagem_enviada, str):
            mensagem_enviada = (
                f"{modelos_resumo}\n\nUsuário diz: {mensagem_enviada}"
            )

        while True:
            motor.proxima_tentativa()
            try:
                for evento in contexto.adapter.stream(
                    mensagem=mensagem_enviada,
                    historico=contexto.historico,
                    thinking_level=contexto.thinking_level,
                    nome_usuario=contexto.nome_usuario,
                    **kwargs_extra,
                ):
                    tipo = evento.get("tipo")
                    if tipo == "texto":
                        texto_acumulado += evento.get("conteudo") or ""
                    elif tipo == "pensamento":
                        pensamento_acumulado += evento.get("conteudo") or ""
                    elif tipo == "fim":
                        metadata = dict(evento.get("metadata") or {})
                        texto_final = (evento.get("conteudo") or "").strip() or texto_acumulado
                    yield evento
                break
            except Provedor429 as erro_429:
                texto_acumulado = ""
                pensamento_acumulado = ""
                metadata = {}
                texto_final = ""
                espera = motor.calcular_max_espera(erro_429.retry_after_segundos)
                yield {
                    "tipo": "backoff",
                    "esperar_segundos": espera,
                    "tentativa": motor.tentativa,
                }
                if motor.esgotado:
                    yield {
                        "tipo": "falha_final",
                        "sugerir_modelo": self._sugerir_alternativa(contexto.modelo),
                    }
                    break
                time.sleep(espera)
            except Exception:
                self._bloquear_chat_curto(contexto)
                yield {"tipo": "bloqueado", "conteudo": MSG_BLOQUEADO_LUNA}
                break

        conteudo = (texto_final or texto_acumulado).strip()
        thinking_process = (
            metadata.get("thinking_process") or pensamento_acumulado or None
        )
        thought_signature = metadata.get("thought_signature")
        modelo_usado = metadata.get("modelo_usado") or contexto.modelo_id
        tokens_entrada = metadata.get("tokens_entrada")
        tokens_saida = metadata.get("tokens_saida")

        if conteudo:
            self._persistir_resposta(
                contexto,
                conteudo,
                thinking_process,
                thought_signature,
                modelo_usado,
                tokens_entrada,
                tokens_saida,
            )

    def _sugerir_alternativa(self, modelo_atual: str) -> dict | None:
        for chave, entrada in CATALOGO_MODELOS_LUNA.items():
            if chave != modelo_atual:
                return {"id": chave, "nome": entrada.get("nome_exibicao") or chave}
        return None

    def _bloquear_chat_curto(self, contexto: ContextoLuna) -> None:
        try:
            with contexto.fabrica_curta() as sessao_curta:
                sessao_curta.execute(
                    update(ChatLuna)
                    .where(
                        ChatLuna.id == contexto.chat_id,
                        ChatLuna.usuario_id == contexto.usuario_id,
                    )
                    .values(
                        bloqueado=True,
                        atualizado_em=datetime.now(tz=timezone.utc),
                    )
                )
                sessao_curta.commit()
        except Exception:
            logger.exception(
                "[luna] falha ao bloquear o chat %s após erro não-429",
                contexto.chat_id,
            )

    def _persistir_resposta(
        self,
        contexto: ContextoLuna,
        conteudo: str,
        thinking_process: str | None,
        thought_signature: str | None,
        modelo_usado: str | None,
        tokens_entrada: int | None,
        tokens_saida: int | None,
    ) -> None:
        with contexto.fabrica_curta() as sessao_curta:
            self._repo.salvar_mensagem(
                contexto.usuario_id,
                contexto.chat_id,
                role="assistant",
                conteudo=conteudo,
                thinking_level=contexto.thinking_level,
                thinking_process=thinking_process,
                tokens_entrada=tokens_entrada,
                tokens_saida=tokens_saida,
                modelo_usado=modelo_usado,
                thought_signature=thought_signature,
                sessao=sessao_curta,
            )

    def listar_chats(
        self,
        usuario_id: str | uuid.UUID,
        limite: int = 30,
        cursor: tuple[datetime, uuid.UUID] | None = None,
    ) -> list[dict]:
        uid = uuid.UUID(str(usuario_id))
        chats = self._repo.listar_chats(uid, limite=limite, cursor=cursor)
        itens = []
        for chat in chats:
            modelo_efetivo, nivel_efetivo = _resolver_contexto_modelo_persistido(
                chat.modelo, chat.thinking_level
            )
            itens.append(
                {
                    "id": str(chat.id),
                    "titulo": chat.titulo,
                    "modelo": modelo_efetivo,
                    "thinking_level": nivel_efetivo,
                    "bloqueado": bool(chat.bloqueado),
                    "projeto_id": (
                        str(chat.projeto_id) if chat.projeto_id else None
                    ),
                    "criado_em": (
                        chat.criado_em.isoformat() if chat.criado_em else None
                    ),
                    "atualizado_em": (
                        chat.atualizado_em.isoformat()
                        if chat.atualizado_em
                        else None
                    ),
                }
            )
        return itens

    def listar_mensagens(
        self,
        usuario_id: str | uuid.UUID,
        chat_id: str | uuid.UUID,
        limite: int = 50,
        cursor: tuple[datetime, uuid.UUID] | None = None,
    ) -> list[dict]:
        uid = uuid.UUID(str(usuario_id))
        cid = uuid.UUID(str(chat_id))
        if self._repo.buscar_chat(uid, cid) is None:
            raise ConversaNaoEncontradaError()
        mensagens = self._repo.listar_mensagens(
            uid, cid, limite=limite, cursor=cursor
        )
        return [
            {
                "id": str(mensagem.id),
                "role": mensagem.role,
                "conteudo": mensagem.conteudo,
                "thinking_level": mensagem.thinking_level,
                "thinking_process": mensagem.thinking_process,
                "thought_signature": mensagem.thought_signature,
                "tokens_entrada": mensagem.tokens_entrada,
                "tokens_saida": mensagem.tokens_saida,
                "modelo_usado": mensagem.modelo_usado,
                "criado_em": (
                    mensagem.criado_em.isoformat() if mensagem.criado_em else None
                ),
            }
            for mensagem in mensagens
        ]

    def deletar_chat(
        self, usuario_id: str | uuid.UUID, chat_id: str | uuid.UUID
    ) -> None:
        uid = uuid.UUID(str(usuario_id))
        cid = uuid.UUID(str(chat_id))
        if self._repo.buscar_chat(uid, cid) is None:
            raise ConversaNaoEncontradaError()
        self._varredura_arquivos_do_chat(uid, cid)
        if not self._repo.deletar_chat(uid, cid):
            raise ConversaNaoEncontradaError()

    def _varredura_arquivos_do_chat(
        self, uid: uuid.UUID, cid: uuid.UUID
    ) -> None:
        coletados: set[tuple[str, str, str]] = set()
        cursor: tuple[datetime, uuid.UUID] | None = None
        while True:
            pagina = self._repo.listar_mensagens(
                uid, cid, limite=200, cursor=cursor
            )
            if not pagina:
                break
            for mensagem in pagina:
                coletados.update(
                    _candidatos_de_armazenamento(mensagem.arquivo_url)
                )
                coletados.update(
                    _candidatos_de_armazenamento(mensagem.conteudo)
                )
            if len(pagina) < 200:
                break
            cursor = (pagina[-1].criado_em, pagina[-1].id)

        dono_do_chat = str(uid)
        for dono, tipo, nome in coletados:
            if dono != dono_do_chat:
                continue
            try:
                storage_local.deletar_arquivo(dono, tipo, nome)
            except Exception:
                logger.warning(
                    "sweep da conversa %s não apagou %s/%s/%s",
                    cid, dono, tipo, nome,
                )

    def obter_projeto_id_chat(
        self, usuario_id: str | uuid.UUID, chat_id: str | uuid.UUID
    ) -> uuid.UUID | None:
        uid = uuid.UUID(str(usuario_id))
        cid = uuid.UUID(str(chat_id))
        chat = self._repo.buscar_chat(uid, cid)
        if chat is None:
            return None
        return getattr(chat, "projeto_id", None)

    def entrada_anexo_para_chat(
        self,
        usuario_id: str | uuid.UUID,
        chat_id: str | uuid.UUID | None,
        modelo_form: str | None = None,
    ) -> dict | None:
        if chat_id:
            try:
                uid = uuid.UUID(str(usuario_id))
                cid = uuid.UUID(str(chat_id))
            except (ValueError, TypeError):
                return entrada_modelo_ativo(modelo_form)
            chat = self._repo.buscar_chat(uid, cid)
            if chat is not None:
                modelo_efetivo, _ = _resolver_contexto_modelo_persistido(
                    chat.modelo, chat.thinking_level
                )
                return CATALOGO_MODELOS_LUNA.get(modelo_efetivo)
        return entrada_modelo_ativo(modelo_form)

    def catalogo(self) -> list[dict]:
        entradas = []
        for chave, entrada in CATALOGO_MODELOS_LUNA.items():
            entradas.append(
                {
                    "id": chave,
                    "nome_exibicao": entrada.get("nome_exibicao") or chave,
                    "multimodal": bool(entrada.get("multimodal")),
                    "arquivos_permitidos": list(
                        entrada.get("arquivos_permitidos") or []
                    ),
                    "thinking_levels": _niveis_disponiveis(entrada),
                    "nota": entrada.get("nota") or "",
                }
            )
        return entradas
