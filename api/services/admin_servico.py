import logging
import uuid
from datetime import datetime

from sqlalchemy import delete, or_, select, tuple_

from api.banco import Sessao
from api.erros import EmailEnvioError, ValidacaoError
from api.models.perfil import Perfil
from api.models.projeto import Projeto
from api.models.users import Usuario
from api.repositories import UsuarioRepo
from api.services.email_servico import enviar_email_exclusao_projeto
from api.services.notificacao_servico import NotificacaoServico
from api.utils.excecoes import ProjetoNotFoundError

logger = logging.getLogger(__name__)

LIMITE_PAINEL = 30

class AdminServico:
    def __init__(self) -> None:
        self._usuario_repo = UsuarioRepo()
        self._notificacao_servico = NotificacaoServico()

    def banir(self, admin_id: str, usuario_alvo_id: str) -> dict:
        return self._alternar_ativo(admin_id, usuario_alvo_id, ativo=False)

    def desbanir(self, admin_id: str, usuario_alvo_id: str) -> dict:
        return self._alternar_ativo(admin_id, usuario_alvo_id, ativo=True)

    def _alternar_ativo(
        self, admin_id: str, usuario_alvo_id: str, *, ativo: bool
    ) -> dict:
        try:
            alvo_id = uuid.UUID(str(usuario_alvo_id))
        except ValueError as err:
            raise ProjetoNotFoundError("Usuário não encontrado.") from err
        usuario = self._usuario_repo.buscar_por_id(alvo_id)
        if usuario is None:
            raise ProjetoNotFoundError("Usuário não encontrado.")

        usuario.ativo = ativo
        self._usuario_repo.atualizar(usuario)
        logger.info(
            "Admin %s %s o usuário %s.",
            admin_id,
            "desbaniu" if ativo else "baniu",
            alvo_id,
        )
        return {"ativo": ativo}

    def listar_usuarios(
        self,
        admin_id: str,
        busca: str | None = None,
        cursor: str | None = None,
        limite: int = LIMITE_PAINEL,
    ) -> dict:
        cursor_tupla = self._decodificar_cursor(cursor)
        sessao = Sessao()
        consulta = (
            select(
                Usuario.id,
                Usuario.email,
                Usuario.role,
                Usuario.ativo,
                Usuario.criado_em,
                Perfil.nome,
            )
            .join(Perfil, Perfil.id == Usuario.id)
            .where(Usuario.criado_em.isnot(None))
        )
        termo = (busca or "").strip()
        if termo:
            padrao = f"%{self._escapar_like(termo)}%"
            consulta = consulta.where(
                or_(
                    Perfil.nome.ilike(padrao),
                    Usuario.email.ilike(padrao),
                )
            )
        if cursor_tupla is not None:
            consulta = consulta.where(
                tuple_(Usuario.criado_em, Usuario.id) < cursor_tupla
            )
        consulta = consulta.order_by(
            Usuario.criado_em.desc(), Usuario.id.desc()
        ).limit(limite)
        linhas = sessao.execute(consulta).all()
        usuarios = [
            {
                "id": str(linha.id),
                "nome": linha.nome,
                "email": linha.email,
                "role": linha.role,
                "ativo": bool(linha.ativo),
                "criado_em": (
                    linha.criado_em.isoformat()
                    if linha.criado_em is not None
                    else None
                ),
            }
            for linha in linhas
        ]
        return {
            "usuarios": usuarios,
            "proximo_cursor": self._cursor_da_pagina(linhas, limite),
        }

    def listar_projetos(
        self,
        admin_id: str,
        cursor: str | None = None,
        limite: int = LIMITE_PAINEL,
    ) -> dict:
        cursor_tupla = self._decodificar_cursor(cursor)
        sessao = Sessao()
        consulta = (
            select(
                Projeto.id,
                Projeto.nome,
                Projeto.categoria,
                Projeto.status,
                Projeto.criado_em,
                Perfil.nome.label("lider_nome"),
            )
            .join(Perfil, Perfil.id == Projeto.lider_id)
            .where(Projeto.criado_em.isnot(None))
        )
        if cursor_tupla is not None:
            consulta = consulta.where(
                tuple_(Projeto.criado_em, Projeto.id) < cursor_tupla
            )
        consulta = consulta.order_by(
            Projeto.criado_em.desc(), Projeto.id.desc()
        ).limit(limite)
        linhas = sessao.execute(consulta).all()
        projetos = [
            {
                "id": str(linha.id),
                "nome": linha.nome,
                "categoria": linha.categoria,
                "status": linha.status,
                "lider_nome": linha.lider_nome,
                "criado_em": (
                    linha.criado_em.isoformat()
                    if linha.criado_em is not None
                    else None
                ),
            }
            for linha in linhas
        ]
        return {
            "projetos": projetos,
            "proximo_cursor": self._cursor_da_pagina(linhas, limite),
        }

    def excluir_projeto(
        self, admin_id: str, projeto_id: str, justificativa: object
    ) -> dict:
        aviso = justificativa.strip() if isinstance(justificativa, str) else ""
        if not aviso:
            raise ValidacaoError("O aviso é obrigatório ao excluir um projeto.")
        try:
            pid = uuid.UUID(str(projeto_id))
        except ValueError as err:
            raise ProjetoNotFoundError("Projeto não encontrado.") from err
        sessao = Sessao()
        try:
            projeto = sessao.get(Projeto, pid)
            if projeto is None:
                raise ProjetoNotFoundError("Projeto não encontrado.")
            lider_id = projeto.lider_id
            titulo = projeto.nome or "Projeto sem título"
            lider = sessao.get(Usuario, lider_id)

            resultado = sessao.execute(
                delete(Projeto).where(Projeto.id == pid)
            )
            if resultado.rowcount == 0:
                raise ProjetoNotFoundError("Projeto não encontrado.")
            self._notificacao_servico.criar_notificacao(
                usuario_id=str(lider_id),
                tipo="projeto_excluido",
                mensagem=(
                    f'Seu projeto "{titulo}" foi removido por um '
                    f"admin. Motivo: {aviso}"
                ),
                referencia_id=str(pid),
            )
        except Exception:
            sessao.rollback()
            raise
        logger.info("Admin %s excluiu o projeto %s.", admin_id, pid)

        if lider is not None:
            try:
                enviar_email_exclusao_projeto(lider.email, titulo, aviso)
            except EmailEnvioError:
                logger.warning(
                    "Email da exclusão do projeto %s falhou para %s — "
                    "exclusão e notificação in-app permanecem válidas.",
                    pid,
                    lider.email,
                )
        return {"sucesso": True, "mensagem": "Projeto excluído e líder notificado."}

    @staticmethod
    def _cursor_da_pagina(linhas: list, limite: int) -> str | None:
        if not linhas or len(linhas) < limite:
            return None
        ultimo = linhas[-1]
        return f"{ultimo.criado_em.isoformat()}|{ultimo.id}"

    @staticmethod
    def _decodificar_cursor(cursor: str | None) -> tuple[datetime, uuid.UUID] | None:
        if not cursor:
            return None
        partes = cursor.split("|")
        if len(partes) != 2:
            return None
        try:
            criado_em = datetime.fromisoformat(partes[0].replace("Z", "+00:00"))
            identidade = uuid.UUID(partes[1])
        except ValueError:
            return None
        return (criado_em, identidade)

    @staticmethod
    def _escapar_like(termo: str) -> str:
        return termo.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
