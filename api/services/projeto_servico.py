import logging
import uuid

from sqlalchemy.exc import IntegrityError

from api.configuracoes import MAX_PROJETOS_POR_LIDER
from api.erros import ValidacaoError
from api.repositories import (
    ParticipanteRepo,
    PerfilRepo,
    ProjetoRepo,
)
from api.services.notificacao_servico import NotificacaoServico
from api.utils.excecoes import (
    AcessoNegadoError,
    LimiteExcedidoError,
    NomeProjetoDuplicadoError,
    ProjetoNotFoundError,
)

logger = logging.getLogger(__name__)

CAMPOS_TEXTO: tuple[str, ...] = (
    "resumo",
    "palavras_chave",
    "introducao",
    "objetivo_geral",
    "metodologia",
    "resultados_esperados",
    "referencias_bibliograficas",
)

LIMITE_CAMPO_TEXTO = 10_000

STATUS_VALIDOS: tuple[str, ...] = ("rascunho", "em_andamento", "concluido")

CAMPOS_EDITAVEIS: tuple[str, ...] = (
    "nome",
    "categoria",
    "resumo",
    "palavras_chave",
    "introducao",
    "objetivo_geral",
    "objetivos_especificos",
    "metodologia",
    "cronograma",
    "resultados_esperados",
    "referencias_bibliograficas",
    "status",
)


class ProjetoServico:
    def __init__(self) -> None:
        self._projeto_repo = ProjetoRepo()
        self._participante_repo = ParticipanteRepo()
        self._perfil_repo = PerfilRepo()
        self._notificacao_servico = NotificacaoServico()

    @staticmethod
    def _para_uuid(valor: str | uuid.UUID) -> uuid.UUID:
        try:
            return uuid.UUID(str(valor))
        except ValueError as err:
            raise ProjetoNotFoundError() from err

    @staticmethod
    def _para_dict(projeto) -> dict:
        return {
            "id": str(projeto.id),
            "lider_id": str(projeto.lider_id),
            "nome": projeto.nome,
            "categoria": projeto.categoria,
            "resumo": projeto.resumo,
            "palavras_chave": projeto.palavras_chave,
            "introducao": projeto.introducao,
            "objetivo_geral": projeto.objetivo_geral,
            "objetivos_especificos": projeto.objetivos_especificos,
            "metodologia": projeto.metodologia,
            "cronograma": projeto.cronograma,
            "resultados_esperados": projeto.resultados_esperados,
            "referencias_bibliograficas": projeto.referencias_bibliograficas,
            "status": projeto.status,
            "criado_em": (
                projeto.criado_em.isoformat()
                if projeto.criado_em is not None
                else None
            ),
            "atualizado_em": (
                projeto.atualizado_em.isoformat()
                if projeto.atualizado_em is not None
                else None
            ),
            "pensamento_ia": projeto.pensamento_ia,
        }

    @staticmethod
    def _eh_duplicado(err: IntegrityError) -> bool:
        return "projeto_nome_unico_por_lider" in str(
            getattr(err, "orig", "") or err
        )

    def _validar_dados_criacao(self, dados: dict) -> None:
        nome = str(dados.get("nome") or "")
        if not nome.strip():
            raise ValidacaoError("O nome do projeto é obrigatório.")
        if len(nome) > 200:
            raise ValidacaoError(
                "O nome do projeto deve ter no máximo 200 caracteres."
            )
        if not str(dados.get("categoria") or "").strip():
            raise ValidacaoError("A categoria do projeto é obrigatória.")
        for campo in CAMPOS_TEXTO:
            valor = str(dados.get(campo) or "")
            if len(valor) > LIMITE_CAMPO_TEXTO:
                raise ValidacaoError(
                    f"O campo '{campo}' excede o limite de "
                    f"{LIMITE_CAMPO_TEXTO} caracteres."
                )
        status = str(dados.get("status") or "rascunho")
        if status not in STATUS_VALIDOS:
            raise ValidacaoError("Status inválido.")
        self._validar_campos_jsonb(dados)

    def _validar_dados_edicao(self, dados_update: dict) -> None:
        if "nome" in dados_update:
            nome = dados_update["nome"]
            if not isinstance(nome, str) or not nome.strip():
                raise ValidacaoError("O nome do projeto é obrigatório.")
            if len(nome) > 200:
                raise ValidacaoError(
                    "O nome do projeto deve ter no máximo 200 caracteres."
                )
        if "categoria" in dados_update:
            categoria = dados_update["categoria"]
            if not isinstance(categoria, str) or not categoria.strip():
                raise ValidacaoError("A categoria do projeto é obrigatória.")
        for campo in CAMPOS_TEXTO:
            if campo in dados_update:
                valor = dados_update[campo]
                if valor is None:
                    continue
                if not isinstance(valor, str):
                    raise ValidacaoError(
                        f"O campo '{campo}' deve ser texto."
                    )
                if len(valor) > LIMITE_CAMPO_TEXTO:
                    raise ValidacaoError(
                        f"O campo '{campo}' excede o limite de "
                        f"{LIMITE_CAMPO_TEXTO} caracteres."
                    )
        self._validar_campos_jsonb(dados_update)

    def _validar_campos_jsonb(self, dados: dict) -> None:
        objetivos = dados.get("objetivos_especificos")
        if objetivos is not None:
            if not isinstance(objetivos, list):
                raise ValidacaoError(
                    "O campo 'objetivos_especificos' deve ser uma lista "
                    "de textos."
                )
            if any(not isinstance(item, str) for item in objetivos):
                raise ValidacaoError(
                    "O campo 'objetivos_especificos' deve conter apenas "
                    "textos."
                )
        cronograma = dados.get("cronograma")
        if cronograma is not None:
            if not isinstance(cronograma, dict):
                raise ValidacaoError(
                    "O campo 'cronograma' deve ser um objeto."
                )

    def criar_projeto(self, usuario_id: str, dados: dict) -> dict:
        lider_id = self._para_uuid(usuario_id)

        qtd_atual = self._projeto_repo.contar_por_lider(lider_id)
        if qtd_atual >= MAX_PROJETOS_POR_LIDER:
            raise LimiteExcedidoError(
                f"Você já atingiu o limite de "
                f"{MAX_PROJETOS_POR_LIDER} projetos como líder."
            )

        self._validar_dados_criacao(dados)

        dados_projeto = {
            "lider_id": lider_id,
            "nome": str(dados.get("nome") or "").strip(),
            "categoria": str(dados.get("categoria") or "").strip(),
            "resumo": str(dados.get("resumo") or "").strip(),
            "palavras_chave": str(dados.get("palavras_chave") or "").strip(),
            "introducao": str(dados.get("introducao") or "").strip(),
            "objetivo_geral": str(dados.get("objetivo_geral") or "").strip(),
            "objetivos_especificos": dados.get("objetivos_especificos") or [],
            "metodologia": str(dados.get("metodologia") or "").strip(),
            "cronograma": dados.get("cronograma") or {},
            "resultados_esperados": str(
                dados.get("resultados_esperados") or ""
            ).strip(),
            "referencias_bibliograficas": str(
                dados.get("referencias_bibliograficas") or ""
            ).strip(),
            "status": str(dados.get("status") or "rascunho"),
        }

        try:
            projeto = self._projeto_repo.inserir(dados_projeto)
        except IntegrityError as err:
            if self._eh_duplicado(err):
                raise NomeProjetoDuplicadoError(
                    "Já existe um projeto seu com este nome."
                ) from err
            raise
        return self._para_dict(projeto)

    def listar_meus_projetos(self, usuario_id: str) -> dict:
        uid = self._para_uuid(usuario_id)
        como_lider = self._projeto_repo.listar_por_lider(uid)
        participando = self._projeto_repo.listar_por_participante(uid)
        pode_criar = self._projeto_repo.contar_por_lider(uid) < (
            MAX_PROJETOS_POR_LIDER
        )
        return {
            "como_lider": [self._para_dict(p) for p in como_lider],
            "participando": [self._para_dict(p) for p in participando],
            "pode_criar": pode_criar,
        }

    def obter_projeto(self, usuario_id: str, projeto_id: str) -> dict:
        uid = self._para_uuid(usuario_id)
        pid = self._para_uuid(projeto_id)

        projeto = self._projeto_repo.buscar_por_id(pid)
        if projeto is None:
            raise ProjetoNotFoundError()

        eh_lider = projeto.lider_id == uid
        if not eh_lider:
            participacao = self._participante_repo.buscar_por_projeto_e_usuario(
                pid, uid
            )
            if participacao is None or participacao.status_convite != "aceito":
                raise AcessoNegadoError("Você não tem acesso a este projeto.")

        participantes = self._projeto_repo.listar_participantes(pid)

        lider = self._perfil_repo.buscar_por_id(projeto.lider_id)
        return {
            "projeto": self._para_dict(projeto),
            "participantes": participantes,
            "eh_lider": eh_lider,
            "lider": {
                "id": str(projeto.lider_id),
                "nome": lider.nome if lider else None,
                "foto_perfil_url": lider.foto_perfil_url if lider else None,
            },
        }

    def atualizar_projeto(
        self, usuario_id: str, projeto_id: str, dados: dict
    ) -> dict:
        uid = self._para_uuid(usuario_id)
        pid = self._para_uuid(projeto_id)

        projeto = self._projeto_repo.buscar_por_id(pid)
        if projeto is None:
            raise ProjetoNotFoundError()
        if projeto.lider_id != uid:
            raise AcessoNegadoError("Apenas o líder pode editar este projeto.")

        dados_update: dict = {}
        for campo in CAMPOS_EDITAVEIS:
            if campo in dados:
                valor = dados[campo]
                if isinstance(valor, str):
                    valor = valor.strip()
                dados_update[campo] = valor

        self._validar_dados_edicao(dados_update)

        if "status" in dados_update and dados_update["status"] not in (
            STATUS_VALIDOS
        ):
            raise ValidacaoError("Status inválido.")

        if not dados_update:
            return self._para_dict(projeto)

        try:
            atualizado = self._projeto_repo.atualizar(pid, uid, dados_update)
        except IntegrityError as err:
            if self._eh_duplicado(err):
                raise NomeProjetoDuplicadoError(
                    "Já existe um projeto seu com este nome."
                ) from err
            raise
        if atualizado is None:
            raise ProjetoNotFoundError()
        return self._para_dict(atualizado)

    def deletar_projeto(self, usuario_id: str, projeto_id: str) -> dict:
        uid = self._para_uuid(usuario_id)
        pid = self._para_uuid(projeto_id)

        projeto = self._projeto_repo.buscar_por_id(pid)
        if projeto is None:
            raise ProjetoNotFoundError()
        if projeto.lider_id != uid:
            raise AcessoNegadoError("Apenas o líder pode deletar este projeto.")

        removido = self._projeto_repo.deletar(pid, uid)
        if not removido:
            raise ProjetoNotFoundError()
        return {"sucesso": True}

    def sair_do_projeto(self, usuario_id: str, projeto_id: str) -> dict:
        uid = self._para_uuid(usuario_id)
        pid = self._para_uuid(projeto_id)

        projeto = self._projeto_repo.buscar_por_id(pid)
        if projeto is None:
            raise ProjetoNotFoundError()
        if projeto.lider_id == uid:
            raise AcessoNegadoError("O líder não pode sair do próprio projeto.")

        participacao = self._participante_repo.buscar_por_projeto_e_usuario(
            pid, uid
        )
        if participacao is None or participacao.status_convite != "aceito":
            raise AcessoNegadoError("Você não tem acesso a este projeto.")

        saiu = self._participante_repo.deletar(pid, uid)
        if not saiu:
            raise ProjetoNotFoundError()
        return {"sucesso": True}

    def remover_participante(
        self, lider_id: str, projeto_id: str, usuario_alvo: str
    ) -> dict:
        uid_lider = self._para_uuid(lider_id)
        pid = self._para_uuid(projeto_id)
        alvo = self._para_uuid(usuario_alvo)

        projeto = self._projeto_repo.buscar_por_id(pid)
        if projeto is None:
            raise ProjetoNotFoundError()
        if projeto.lider_id != uid_lider:
            raise AcessoNegadoError(
                "Apenas o líder pode remover participantes."
            )

        participacao = self._participante_repo.buscar_por_projeto_e_usuario(
            pid, alvo
        )
        if participacao is None:
            raise ValidacaoError("Participante não encontrado neste projeto.")

        perfil_alvo = self._perfil_repo.buscar_por_id(alvo)
        nome_alvo = perfil_alvo.nome if perfil_alvo else ""

        removido = self._participante_repo.deletar(pid, alvo)
        if not removido:
            raise ValidacaoError("Participante não encontrado neste projeto.")

        mensagem = f"{nome_alvo} foi removido da equipe do projeto."
        membros_restantes = self._participante_repo.listar_por_projeto(pid)
        destinatarios = {
            m.usuario_id
            for m in membros_restantes
            if m.status_convite == "aceito"
        }
        destinatarios.add(projeto.lider_id)
        destinatarios.discard(uid_lider)
        for destinatario in destinatarios:
            try:
                self._notificacao_servico.criar_notificacao(
                    usuario_id=str(destinatario),
                    tipo="membro_projeto",
                    mensagem=mensagem,
                    referencia_id=str(pid),
                )
            except Exception:
                logger.exception(
                    "Falha ao notificar %s sobre a remoção no projeto %s",
                    destinatario,
                    pid,
                )
        return {"sucesso": True}
