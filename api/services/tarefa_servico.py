import logging
import uuid
from datetime import date

from api.erros import AcessoNegadoError, ConflitoConcorrenteError, ValidacaoError
from api.models.tarefa import TarefaProjeto
from api.repositories import PerfilRepo, ProjetoRepo, TarefaRepo
from api.services.quadro_tempo_real import hub
from api.utils.excecoes import ProjetoNotFoundError

logger = logging.getLogger(__name__)

COLUNAS_VALIDAS: tuple[str, ...] = (
    "to_do",
    "in_progress",
    "review",
    "blocked",
    "done",
)

PRIORIDADES_VALIDAS: tuple[str, ...] = ("baixa", "media", "alta")
PRIORIDADE_PADRAO = "media"


class TarefaServico:
    def __init__(self) -> None:
        self._tarefa_repo = TarefaRepo()
        self._projeto_repo = ProjetoRepo()
        self._perfil_repo = PerfilRepo()
        self._projeto_servico = None

    @staticmethod
    def _para_uuid(valor) -> uuid.UUID:
        try:
            return uuid.UUID(str(valor))
        except ValueError as err:
            raise ProjetoNotFoundError() from err

    @staticmethod
    def _para_uuid_seguro(valor, rotulo: str) -> uuid.UUID:
        try:
            return uuid.UUID(str(valor))
        except ValueError as err:
            raise ValidacaoError(f"Id de {rotulo} inválido.") from err

    def _guard(self, usuario_id: str, projeto_id: str) -> None:
        from api.services.projeto_servico import ProjetoServico

        ProjetoServico().obter_projeto(usuario_id, projeto_id)

    def _eh_lider(self, usuario_id: str, projeto_id: str) -> bool:
        from api.services.projeto_servico import ProjetoServico

        detalhe = ProjetoServico().obter_projeto(usuario_id, projeto_id)
        return bool(detalhe.get("eh_lider"))

    def _membros_aceitos(self, projeto_id: uuid.UUID) -> list[dict]:
        return self._projeto_repo.listar_participantes(projeto_id)

    def _resolver_autor_nome(self, autor_nome: str | None, usuario_id: str) -> str:
        if autor_nome is not None:
            return autor_nome
        try:
            perfil = PerfilRepo().buscar_por_id(self._para_uuid(usuario_id))
            return perfil.nome if perfil else ""
        except Exception:
            logger.exception("Falha ao resolver nome do autor para evento WS")
            return ""

    def _publicar_tarefa_alterada(
        self,
        projeto_id: uuid.UUID,
        mudanca: str,
        tarefa_dict: dict,
        usuario_id: str,
        autor_nome: str | None,
    ) -> None:
        nome = self._resolver_autor_nome(autor_nome, usuario_id)
        try:
            hub().publicar(
                str(projeto_id),
                {
                    "tipo": "tarefa_alterada",
                    "mudanca": mudanca,
                    "tarefa": tarefa_dict,
                    "autor_id": str(usuario_id),
                    "autor_nome": nome,
                },
            )
        except Exception:
            logger.warning(
                "Falha ao publicar tarefa_alterada (fire-and-forget) — CRUD não é afetado"
            )

    def _para_dict(self, t: TarefaProjeto, pode_apagar: bool) -> dict:
        ids = list(getattr(t, "_responsaveis_ids", []) or [])
        perfis = self._perfil_repo.buscar_por_ids(ids)
        responsaveis = []
        for perfil_id in ids:
            p = perfis.get(perfil_id)
            responsaveis.append(
                {
                    "usuario_id": str(perfil_id),
                    "nome": p.nome if p is not None else None,
                    "foto_perfil_url": p.foto_perfil_url if p is not None else None,
                }
            )
        return {
            "id": str(t.id),
            "titulo": t.titulo,
            "descricao": t.descricao,
            "coluna": t.coluna,
            "prioridade": t.prioridade,
            "prazo": (
                t.prazo.isoformat()
                if hasattr(t.prazo, "isoformat")
                else (str(t.prazo) if t.prazo else None)
            ),
            "historia_id": str(t.historia_id) if t.historia_id else None,
            "responsaveis": responsaveis,
            "criador_id": str(t.criador_id),
            "pode_apagar": pode_apagar,
            "criado_em": t.criado_em.isoformat() if t.criado_em else None,
            "atualizado_em": t.atualizado_em.isoformat() if t.atualizado_em else None,
        }

    def listar_tarefas(self, usuario_id: str, projeto_id: str) -> dict:
        self._guard(usuario_id, projeto_id)
        pid = self._para_uuid(projeto_id)
        tarefas = self._tarefa_repo.listar_por_projeto(pid)

        return {
            "tarefas": [
                self._para_dict(
                    t,
                    pode_apagar=self._pode_apagar(t, usuario_id, projeto_id),
                )
                for t in tarefas
            ]
        }

    def listar_membros_aceitos(
        self, usuario_id: str, projeto_id: str
    ) -> dict:
        self._guard(usuario_id, projeto_id)
        pid = self._para_uuid(projeto_id)
        membros = self._membros_aceitos(pid)
        return {
            "membros": [
                {
                    "usuario_id": str(m["usuario_id"]),
                    "nome": m.get("nome"),
                    "foto_perfil_url": m.get("foto_perfil_url"),
                }
                for m in membros
                if m.get("status_convite") == "aceito"
            ]
        }

    def _pode_apagar(self, t: TarefaProjeto, usuario_id: str, projeto_id: str) -> bool:
        if t.criador_id == self._para_uuid(usuario_id):
            return True
        return self._eh_lider(usuario_id, projeto_id)

    def criar_tarefa(
        self,
        usuario_id: str,
        projeto_id: str,
        titulo: str,
        descricao: str | None,
        coluna: str,
        prioridade: str | None,
        prazo,
        historia_id,
        responsaveis: list[uuid.UUID],
        autor_nome: str | None = None,
    ) -> dict:
        self._guard(usuario_id, projeto_id)
        pid = self._para_uuid(projeto_id)
        uid = self._para_uuid(usuario_id)

        if not titulo or not str(titulo).strip():
            raise ValidacaoError("O título da tarefa é obrigatório.")
        if coluna not in COLUNAS_VALIDAS:
            raise ValidacaoError(
                f"Coluna inválida. Valores aceitos: {', '.join(COLUNAS_VALIDAS)}."
            )
        if prioridade is None:
            prioridade = PRIORIDADE_PADRAO
        if prioridade not in PRIORIDADES_VALIDAS:
            raise ValidacaoError(
                f"Prioridade inválida. Valores aceitos: {', '.join(PRIORIDADES_VALIDAS)}."
            )
        if prazo is not None and not isinstance(prazo, date):
            try:
                prazo = date.fromisoformat(str(prazo))
            except ValueError:
                raise ValidacaoError("Prazo inválido. Use o formato YYYY-MM-DD.")
        if historia_id is not None:
            from api.repositories import HistoriaRepo

            h = HistoriaRepo().buscar_por_id_e_projeto(
                self._para_uuid_seguro(historia_id, "história"), pid
            )
            if h is None:
                raise ValidacaoError("A história informada não pertence a este projeto.")

        membros = {m["usuario_id"] for m in self._membros_aceitos(pid)}
        for perfil_id in responsaveis:
            if str(perfil_id) not in membros:
                raise ValidacaoError(
                    f"Responsável {perfil_id} não é membro aceito do projeto."
                )

        t = self._tarefa_repo.criar(
            projeto_id=pid,
            criador_id=uid,
            titulo=str(titulo).strip(),
            descricao=str(descricao).strip() if descricao else None,
            coluna=coluna,
            prioridade=prioridade,
            prazo=prazo,
            historia_id=self._para_uuid_seguro(historia_id, "história")
            if historia_id
            else None,
            responsaveis=list(responsaveis),
        )
        t._responsaveis_ids = list(responsaveis)
        tarefa_dict = self._para_dict(
            t, pode_apagar=self._pode_apagar(t, usuario_id, projeto_id)
        )
        self._publicar_tarefa_alterada(
            pid, "criada", tarefa_dict, usuario_id, autor_nome
        )
        return tarefa_dict

    def atualizar_tarefa(
        self,
        usuario_id: str,
        projeto_id: str,
        tarefa_id: str,
        campos: dict,
        responsaveis: list[uuid.UUID] | None = None,
        atualizado_em_token: str | None = None,
        autor_nome: str | None = None,
    ) -> dict:
        self._guard(usuario_id, projeto_id)
        pid = self._para_uuid(projeto_id)
        tid = self._para_uuid(tarefa_id)

        t = self._tarefa_repo.buscar_por_id_e_projeto(tid, pid)
        if t is None:
            raise ProjetoNotFoundError()

        if atualizado_em_token is not None:
            vigente = t.atualizado_em.isoformat() if t.atualizado_em else None
            if str(atualizado_em_token) != vigente:
                raise ConflitoConcorrenteError(
                    "Esta tarefa mudou desde a sua última visualização.",
                    estado=self._para_dict(
                        t, pode_apagar=self._pode_apagar(t, usuario_id, projeto_id)
                    ),
                )

        if "coluna" in campos and campos["coluna"] not in COLUNAS_VALIDAS:
            raise ValidacaoError("Coluna inválida.")
        if "prioridade" in campos and campos["prioridade"] not in PRIORIDADES_VALIDAS:
            raise ValidacaoError("Prioridade inválida.")

        if "titulo" in campos:
            titulo = campos["titulo"]
            if titulo is None or not str(titulo).strip():
                raise ValidacaoError("O título da tarefa é obrigatório.")
            campos["titulo"] = str(titulo).strip()
        if "descricao" in campos and campos["descricao"] is not None:
            campos["descricao"] = str(campos["descricao"]).strip() or None
        if "prazo" in campos and campos["prazo"] is not None:
            try:
                campos["prazo"] = date.fromisoformat(str(campos["prazo"]))
            except (ValueError, TypeError):
                raise ValidacaoError("Prazo inválido. Use o formato YYYY-MM-DD.")
        if "historia_id" in campos and campos["historia_id"] is not None:
            from api.repositories import HistoriaRepo

            hid = self._para_uuid_seguro(campos["historia_id"], "história")
            h = HistoriaRepo().buscar_por_id_e_projeto(hid, pid)
            if h is None:
                raise ValidacaoError("A história informada não pertence a este projeto.")
            campos["historia_id"] = hid

        if responsaveis is not None:
            membros = {m["usuario_id"] for m in self._membros_aceitos(pid)}
            for perfil_id in responsaveis:
                if str(perfil_id) not in membros:
                    raise ValidacaoError(
                        f"Responsável {perfil_id} não é membro aceito do projeto."
                    )

        ok = self._tarefa_repo.atualizar_campos(tid, pid, campos, responsaveis)
        if not ok:
            raise ProjetoNotFoundError()
        tarefa_atualizada = self._tarefa_repo.buscar_por_id_e_projeto(tid, pid)
        tarefa_dict = self._para_dict(
            tarefa_atualizada,
            pode_apagar=self._pode_apagar(tarefa_atualizada, usuario_id, projeto_id),
        )
        self._publicar_tarefa_alterada(
            pid, "atualizada", tarefa_dict, usuario_id, autor_nome
        )
        return tarefa_dict

    def mover_tarefa(
        self,
        usuario_id: str,
        projeto_id: str,
        tarefa_id: str,
        coluna: str,
        autor_nome: str | None = None,
    ) -> dict:
        if coluna not in COLUNAS_VALIDAS:
            raise ValidacaoError("Coluna inválida.")

        self._guard(usuario_id, projeto_id)
        pid = self._para_uuid(projeto_id)
        tid = self._para_uuid(tarefa_id)

        t = self._tarefa_repo.buscar_por_id_e_projeto(tid, pid)
        if t is None:
            raise ProjetoNotFoundError()

        ok = self._tarefa_repo.mover_coluna(tid, pid, coluna)
        if not ok:
            raise ProjetoNotFoundError()
        tarefa_movida = self._tarefa_repo.buscar_por_id_e_projeto(tid, pid)
        tarefa_dict = self._para_dict(
            tarefa_movida,
            pode_apagar=self._pode_apagar(tarefa_movida, usuario_id, projeto_id),
        )
        self._publicar_tarefa_alterada(
            pid, "movida", tarefa_dict, usuario_id, autor_nome
        )
        return tarefa_dict

    def apagar_tarefa(
        self,
        usuario_id: str,
        projeto_id: str,
        tarefa_id: str,
        autor_nome: str | None = None,
    ) -> dict:
        self._guard(usuario_id, projeto_id)
        pid = self._para_uuid(projeto_id)
        tid = self._para_uuid(tarefa_id)

        t = self._tarefa_repo.buscar_por_id_e_projeto(tid, pid)
        if t is None:
            raise ProjetoNotFoundError()

        if not self._pode_apagar(t, usuario_id, projeto_id):
            raise AcessoNegadoError(
                "Apenas o criador ou o líder podem apagar esta tarefa."
            )

        tarefa_excluida = self._para_dict(
            t, pode_apagar=self._pode_apagar(t, usuario_id, projeto_id)
        )

        ok = self._tarefa_repo.apagar(tid, pid)
        if not ok:
            raise ProjetoNotFoundError()
        self._publicar_tarefa_alterada(
            pid, "excluida", tarefa_excluida, usuario_id, autor_nome
        )
        return {"sucesso": True}
