import logging
import uuid
from datetime import datetime

from api.erros import ValidacaoError
from api.models.mensagem_chat_projeto import MensagemChatProjeto
from api.repositories.mensagem_chat_projeto_repo import MensagemChatProjetoRepo
from api.repositories.participante_repo import ParticipanteRepo
from api.repositories.projeto_repo import ProjetoRepo
from api.services.notificacao_servico import NotificacaoServico
from api.services.projeto_servico import ProjetoServico
from api.utils.excecoes import ProjetoNotFoundError

logger = logging.getLogger(__name__)

LIMITE_CONTEUDO = 2000

LIMITE_PAGINA_MENSAGENS = 50


class ChatServico:
    def __init__(self) -> None:
        self._mensagem_repo = MensagemChatProjetoRepo()
        self._participante_repo = ParticipanteRepo()
        self._projeto_repo = ProjetoRepo()
        self._projeto_servico = ProjetoServico()
        self._notificacao_servico = NotificacaoServico()

    @staticmethod
    def _para_uuid(valor: str | uuid.UUID) -> uuid.UUID:
        try:
            return uuid.UUID(str(valor))
        except ValueError as err:
            raise ProjetoNotFoundError() from err

    @staticmethod
    def _decodificar_cursor(cursor: str | None) -> tuple[datetime, uuid.UUID] | None:
        if not cursor:
            return None
        partes = cursor.split("|")
        if len(partes) != 2:
            return None
        try:
            criado_em = datetime.fromisoformat(partes[0].replace("Z", "+00:00"))
            mensagem_id = uuid.UUID(partes[1])
        except ValueError:
            return None
        return (criado_em, mensagem_id)

    @staticmethod
    def _para_dict(mensagem: MensagemChatProjeto) -> dict:
        return {
            "id": str(mensagem.id),
            "projeto_id": str(mensagem.projeto_id),
            "remetente_id": str(mensagem.remetente_id),
            "conteudo": mensagem.conteudo,
            "criado_em": (
                mensagem.criado_em.isoformat()
                if mensagem.criado_em is not None
                else None
            ),
        }

    @staticmethod
    def _serializar_ultima(mensagem: MensagemChatProjeto | None) -> dict | None:
        if mensagem is None:
            return None
        return {
            "conteudo": mensagem.conteudo,
            "remetente_id": str(mensagem.remetente_id),
            "criado_em": (
                mensagem.criado_em.isoformat()
                if mensagem.criado_em is not None
                else None
            ),
        }

    def listar_conversas(self, usuario_id: str) -> dict:
        uid = self._para_uuid(usuario_id)
        projetos = self._projeto_repo.listar_por_lider(uid)
        ja_vistos = {projeto.id for projeto in projetos}
        for projeto in self._projeto_repo.listar_por_participante(uid):
            if projeto.id not in ja_vistos:
                ja_vistos.add(projeto.id)
                projetos.append(projeto)

        conversas: list[dict] = []
        for projeto in projetos:
            aceitos = self._participante_repo.contar_aceitos(projeto.id)
            if aceitos < 1:
                continue
            ultima = self._mensagem_repo.buscar_ultima(projeto.id)
            conversas.append(
                {
                    "projeto_id": str(projeto.id),
                    "titulo": projeto.nome,
                    "total_membros": aceitos + 1,
                    "nao_lidas": self._mensagem_repo.contar_nao_lidas(
                        projeto.id, uid
                    ),
                    "ultima_mensagem": self._serializar_ultima(ultima),
                }
            )
        return {"conversas": conversas}

    def listar_mensagens(
        self,
        usuario_id: str,
        projeto_id: str,
        cursor: str | None = None,
        limite: int = LIMITE_PAGINA_MENSAGENS,
    ) -> dict:
        uid = self._para_uuid(usuario_id)
        pid = self._para_uuid(projeto_id)

        self._projeto_servico.obter_projeto(usuario_id, projeto_id)

        self._participante_repo.garantir_marcador(pid, uid)
        mensagens = self._mensagem_repo.listar_keyset(
            pid, cursor=self._decodificar_cursor(cursor), limite=limite
        )

        proximo_cursor = None
        if len(mensagens) == limite:
            ultimo = mensagens[-1]
            proximo_cursor = f"{ultimo.criado_em.isoformat()}|{ultimo.id}"
        return {
            "mensagens": [self._para_dict(m) for m in mensagens],
            "proximo_cursor": proximo_cursor,
        }

    def enviar_mensagem(
        self, usuario_id: str, projeto_id: str, conteudo: str
    ) -> dict:
        uid = self._para_uuid(usuario_id)
        pid = self._para_uuid(projeto_id)
        detalhe = self._projeto_servico.obter_projeto(usuario_id, projeto_id)

        texto = str(conteudo or "").strip()
        if not texto:
            raise ValidacaoError("A mensagem não pode estar vazia.")
        if len(texto) > LIMITE_CONTEUDO:
            raise ValidacaoError(
                f"A mensagem deve ter no máximo {LIMITE_CONTEUDO} caracteres."
            )

        persistida = self._mensagem_repo.inserir(
            MensagemChatProjeto(
                projeto_id=pid,
                remetente_id=uid,
                conteudo=texto,
            )
        )

        titulo_projeto = str(detalhe["projeto"]["nome"] or "Projeto")
        destinatarios = {
            participante.usuario_id
            for participante in self._participante_repo.listar_por_projeto(pid)
            if participante.status_convite == "aceito"
        }
        destinatarios.add(uuid.UUID(str(detalhe["projeto"]["lider_id"])))
        destinatarios.discard(uid)
        for destinatario in destinatarios:
            try:
                quantidade = self._mensagem_repo.contar_nao_lidas(
                    pid, destinatario
                )
                self._notificacao_servico.criar_ou_atualizar_notificacao_mensagens(
                    usuario_id=str(destinatario),
                    projeto_id=str(pid),
                    titulo_projeto=titulo_projeto,
                    quantidade=quantidade,
                )
            except Exception:
                logger.exception(
                    "Falha ao consolidar a notificação do chat para %s "
                    "no projeto %s",
                    destinatario,
                    pid,
                )
        return self._para_dict(persistida)
