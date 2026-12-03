import logging
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from math import ceil

from api.banco import Sessao
from api.configuracoes import MAX_PARTICIPANTES_POR_PROJETO
from api.models.convite import ConviteProjeto
from api.models.projeto import Projeto
from api.repositories import ParticipanteRepo, PerfilRepo
from api.repositories.convite_repo import ConviteRepo
from api.repositories.projeto_repo import ProjetoRepo
from api.services.notificacao_servico import NotificacaoServico
from api.services.projeto_servico import ProjetoServico
from api.utils.excecoes import (
    AcessoNegadoError,
    LimiteExcedidoError,
    ProjetoNotFoundError,
)

logger = logging.getLogger(__name__)

TTL_CONVITE_DIAS = 7

_ERRO_SO_LIDER = "Apenas o líder pode convidar participantes."


class ConviteServico:
    def __init__(self) -> None:
        self._convite_repo = ConviteRepo()
        self._participante_repo = ParticipanteRepo()
        self._perfil_repo = PerfilRepo()
        self._projeto_repo = ProjetoRepo()
        self._notificacao_servico = NotificacaoServico()
        self._projeto_servico = ProjetoServico()

    def _exigir_lider(self, usuario_id: str, projeto_id: str) -> uuid.UUID:
        detalhe = self._projeto_servico.obter_projeto(usuario_id, projeto_id)
        if not detalhe["eh_lider"]:
            raise AcessoNegadoError(_ERRO_SO_LIDER)
        return uuid.UUID(str(usuario_id))

    def gerar_convite(self, lider_id: str, projeto_id: str) -> dict:
        pid = uuid.UUID(str(projeto_id))
        self._exigir_lider(lider_id, projeto_id)
        convite = ConviteProjeto(
            projeto_id=pid,
            token=secrets.token_urlsafe(32),
            expira_em=datetime.now(tz=timezone.utc)
            + timedelta(days=TTL_CONVITE_DIAS),
        )
        convite = self._convite_repo.inserir(convite)
        return {
            "token": convite.token,
            "expira_em": convite.expira_em.isoformat(),
        }

    def listar_convites(self, lider_id: str, projeto_id: str) -> dict:
        uid = self._exigir_lider(lider_id, projeto_id)
        pid = uuid.UUID(str(projeto_id))
        agora = datetime.now(tz=timezone.utc)
        convites = self._convite_repo.listar_ativos(pid, uid)
        return {
            "convites": [
                {
                    "id": str(c.id),
                    "token": c.token,
                    "criado_em": c.criado_em.isoformat(),
                    "expira_em": c.expira_em.isoformat(),
                    "dias_restantes": self._dias_restantes(c.expira_em, agora),
                }
                for c in convites
            ]
        }

    def revogar_convite(
        self, lider_id: str, projeto_id: str, convite_id: str
    ) -> dict:
        self._exigir_lider(lider_id, projeto_id)
        try:
            cid = uuid.UUID(str(convite_id))
        except ValueError as err:
            raise ProjetoNotFoundError("Convite não encontrado.") from err
        pid = uuid.UUID(str(projeto_id))
        if not self._convite_repo.revogar(cid, pid):
            raise ProjetoNotFoundError("Convite não encontrado.")
        return {"sucesso": True}

    def preview_convite(self, usuario_id: str, token: str) -> dict:
        payload, _ = self._resolver(uuid.UUID(str(usuario_id)), token)
        return payload

    def entrar_no_projeto(self, usuario_id: str, token: str) -> dict:
        uid = uuid.UUID(str(usuario_id))
        payload, projeto = self._resolver(uid, token)
        if payload["estado"] != "confirmacao":
            return payload
        pid = projeto.id

        self._projeto_repo.travar_para_resgate(pid)

        if (
            self._participante_repo.contar_aceitos(pid)
            >= MAX_PARTICIPANTES_POR_PROJETO
        ):
            Sessao().rollback()
            raise LimiteExcedidoError(
                "O projeto já atingiu o limite de "
                f"{MAX_PARTICIPANTES_POR_PROJETO} participantes."
            )

        existente = self._participante_repo.buscar_por_projeto_e_usuario(
            pid, uid
        )
        if existente is not None:
            self._participante_repo.ativar(pid, uid)
        else:
            self._participante_repo.inserir(pid, uid)

        self._notificar_entrada(uid, projeto)
        return {"projeto_id": str(pid), "titulo": projeto.nome}

    def _notificar_entrada(
        self, entrante_id: uuid.UUID, projeto: Projeto
    ) -> None:
        perfil = self._perfil_repo.buscar_por_id(entrante_id)
        nome_entrante = perfil.nome if perfil else ""
        mensagem = f"{nome_entrante} entrou na equipe do projeto."
        destinatarios = {
            m.usuario_id
            for m in self._participante_repo.listar_por_projeto(projeto.id)
            if m.status_convite == "aceito"
        }
        destinatarios.add(projeto.lider_id)
        destinatarios.discard(entrante_id)
        for destinatario in destinatarios:
            try:
                self._notificacao_servico.criar_notificacao(
                    usuario_id=str(destinatario),
                    tipo="membro_projeto",
                    mensagem=mensagem,
                    referencia_id=str(projeto.id),
                )
            except Exception:
                logger.exception(
                    "Falha ao notificar %s sobre a entrada no projeto %s",
                    destinatario,
                    projeto.id,
                )

    def _resolver(
        self, uid: uuid.UUID, token: str
    ) -> tuple[dict, Projeto | None]:
        linha = self._convite_repo.buscar_por_token(token)
        if linha is None:
            return {"estado": "invalido", "motivo": "inexistente"}, None
        convite, projeto = linha
        if convite.revogado_em is not None:
            return {"estado": "invalido", "motivo": "revogado"}, None
        if convite.expira_em <= datetime.now(tz=timezone.utc):
            return {"estado": "invalido", "motivo": "expirado"}, None

        if projeto.lider_id == uid:
            return self._payload_ja_membro(projeto), projeto
        participacao = self._participante_repo.buscar_por_projeto_e_usuario(
            projeto.id, uid
        )
        if participacao is not None and participacao.status_convite == "aceito":
            return self._payload_ja_membro(projeto), projeto

        perfil_lider = self._perfil_repo.buscar_por_id(projeto.lider_id)
        return (
            {
                "estado": "confirmacao",
                "titulo": projeto.nome,
                "lider_nome": perfil_lider.nome if perfil_lider else "",
                "total_membros": (
                    self._participante_repo.contar_aceitos(projeto.id) + 1
                ),
            },
            projeto,
        )

    @staticmethod
    def _payload_ja_membro(projeto: Projeto) -> dict:
        return {
            "estado": "ja_membro",
            "projeto_id": str(projeto.id),
            "titulo": projeto.nome,
        }

    @staticmethod
    def _dias_restantes(expira_em: datetime, agora: datetime) -> int:
        return ceil((expira_em - agora).total_seconds() / 86_400)
