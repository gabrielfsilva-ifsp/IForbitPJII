import logging
import uuid

from sqlalchemy.exc import IntegrityError

from api.erros import AcessoNegadoError, ValidacaoError
from api.models.historia import HistoriaUsuario
from api.repositories import HistoriaRepo, PerfilRepo
from api.services.projeto_servico import ProjetoServico
from api.services.quadro_tempo_real import hub
from api.services.tarefa_servico import TarefaServico
from api.utils.excecoes import ProjetoNotFoundError

logger = logging.getLogger(__name__)

UNIQUE_CODIGO_CONSTRAINT = "historias_usuario_projeto_codigo_key"

MAX_RETRY_CODIGO = 3


class HistoriaServico:
    def __init__(self) -> None:
        self._historia_repo = HistoriaRepo()
        self._projeto_servico = ProjetoServico()

    @staticmethod
    def _para_uuid(valor) -> uuid.UUID:
        try:
            return uuid.UUID(str(valor))
        except ValueError as err:
            raise ProjetoNotFoundError() from err

    def _guard(self, usuario_id: str, projeto_id: str) -> None:
        self._projeto_servico.obter_projeto(usuario_id, projeto_id)

    def _para_dict(self, h: HistoriaUsuario, pode_apagar: bool = False) -> dict:
        return {
            "id": str(h.id),
            "codigo": h.codigo,
            "titulo": h.titulo,
            "frase": h.frase,
            "criterios": h.criterios,
            "descricao": h.descricao,
            "status": h.status,
            "criador_id": str(h.criador_id),
            "pode_apagar": pode_apagar,
            "criado_em": h.criado_em.isoformat() if h.criado_em else None,
            "atualizado_em": h.atualizado_em.isoformat() if h.atualizado_em else None,
        }

    def _pode_apagar(self, h: HistoriaUsuario, usuario_id: str, projeto_id: str) -> bool:
        if h.criador_id == self._para_uuid(usuario_id):
            return True
        try:
            detalhe = self._projeto_servico.obter_projeto(usuario_id, projeto_id)
            return bool(detalhe.get("eh_lider"))
        except Exception:
            return False

    def listar_historias(
        self, usuario_id: str, projeto_id: str, limite: int = 30, cursor=None
    ) -> dict:
        self._guard(usuario_id, projeto_id)
        pid = self._para_uuid(projeto_id)
        historias = self._historia_repo.listar_por_projeto(pid, limite=limite, cursor=cursor)
        proximo_cursor = None
        if historias:
            ultimo = historias[-1]
            proximo_cursor = (
                f"{ultimo.criado_em.isoformat()}|{ultimo.id}"
                if ultimo.criado_em is not None
                else None
            )
        return {
            "historias": [
                self._para_dict(
                    h, pode_apagar=self._pode_apagar(h, usuario_id, projeto_id)
                )
                for h in historias
            ],
            "proximo_cursor": proximo_cursor,
        }

    def gerar_png(self, usuario_id: str, projeto_id: str, historia_id: str) -> tuple[bytes, str]:
        from api.services.historia_exportador import gerar_historia_png

        self._guard(usuario_id, projeto_id)
        pid = self._para_uuid(projeto_id)
        hid = self._para_uuid(historia_id)
        historia = self._historia_repo.buscar_por_id_e_projeto(hid, pid)
        if historia is None:
            raise ProjetoNotFoundError()
        return gerar_historia_png(self._para_dict(historia)), historia.codigo

    def _resolver_autor_nome(self, autor_nome: str | None, usuario_id: str) -> str:
        if autor_nome is not None:
            return autor_nome
        try:
            perfil = PerfilRepo().buscar_por_id(self._para_uuid(usuario_id))
            return perfil.nome if perfil else ""
        except Exception:
            logger.exception("Falha ao resolver nome do autor para evento WS")
            return ""

    def _publicar_sincronia(self, projeto_id: str, usuario_id: str, autor_nome: str | None) -> None:
        try:
            tarefas = TarefaServico().listar_tarefas(usuario_id, projeto_id)["tarefas"]
            historias = self.listar_historias(usuario_id, projeto_id)["historias"]
            nome = self._resolver_autor_nome(autor_nome, usuario_id)
            hub().publicar(
                projeto_id,
                {
                    "tipo": "sincronia",
                    "tarefas": tarefas,
                    "historias": historias,
                    "autor_id": str(usuario_id),
                    "autor_nome": nome,
                },
            )
        except Exception:
            logger.warning(
                "Falha ao publicar sincronia (fire-and-forget) — CRUD não é afetado"
            )

    def criar_historia(
        self,
        usuario_id: str,
        projeto_id: str,
        titulo: str,
        frase: str,
        criterios: str,
        descricao: str | None = None,
        autor_nome: str | None = None,
    ) -> dict:
        self._guard(usuario_id, projeto_id)
        pid = self._para_uuid(projeto_id)

        if not titulo or not str(titulo).strip():
            raise ValidacaoError("O título da história é obrigatório.")
        if not frase or not str(frase).strip():
            raise ValidacaoError("A frase da história é obrigatória.")

        criador_id = self._para_uuid(usuario_id)
        tentativa = 0
        while True:
            tentativa += 1
            codigo = self._historia_repo.proximo_codigo(pid)
            try:
                h = self._historia_repo.criar(
                    projeto_id=pid,
                    criador_id=criador_id,
                    codigo=codigo,
                    titulo=str(titulo).strip(),
                    frase=str(frase).strip(),
                    criterios=str(criterios or "").strip(),
                    descricao=str(descricao).strip() if descricao else None,
                )
                h_dict = self._para_dict(
                    h,
                    pode_apagar=True,
                )
                self._publicar_sincronia(pid, usuario_id, autor_nome)
                return h_dict
            except IntegrityError as err:
                if tentativa >= MAX_RETRY_CODIGO:
                    raise
                mensagem_erro = str(getattr(err, "orig", "") or err)
                if UNIQUE_CODIGO_CONSTRAINT not in mensagem_erro:
                    raise

                logger.warning("Colisão de código US-### (tentativa %s) — re-tentando", tentativa)
                continue

    def atualizar_historia(
        self,
        usuario_id: str,
        projeto_id: str,
        historia_id: str,
        campos: dict,
        atualizado_em_token: str | None = None,
        autor_nome: str | None = None,
    ) -> dict:
        self._guard(usuario_id, projeto_id)
        pid = self._para_uuid(projeto_id)
        hid = self._para_uuid(historia_id)

        h = self._historia_repo.buscar_por_id_e_projeto(hid, pid)
        if h is None:
            raise ProjetoNotFoundError()

        if atualizado_em_token is not None:
            vigente = h.atualizado_em.isoformat() if h.atualizado_em else None
            if str(atualizado_em_token) != vigente:
                from api.erros import ConflitoConcorrenteError

                raise ConflitoConcorrenteError(
                    "Esta história mudou desde a sua última visualização.",
                    estado=self._para_dict(
                        h,
                        pode_apagar=self._pode_apagar(h, usuario_id, projeto_id),
                    ),
                )

        if "status" in campos and campos["status"] not in ("pendente", "ativa", "concluida"):
            raise ValidacaoError("Status inválido.")

        ok = self._historia_repo.atualizar(hid, pid, campos)
        if not ok:
            raise ProjetoNotFoundError()
        h_atualizada = self._historia_repo.buscar_por_id_e_projeto(hid, pid)
        h_dict = self._para_dict(
            h_atualizada,
            pode_apagar=self._pode_apagar(h_atualizada, usuario_id, projeto_id),
        )
        self._publicar_sincronia(pid, usuario_id, autor_nome)
        return h_dict

    def apagar_historia(
        self,
        usuario_id: str,
        projeto_id: str,
        historia_id: str,
        autor_nome: str | None = None,
    ) -> dict:
        self._guard(usuario_id, projeto_id)
        pid = self._para_uuid(projeto_id)
        hid = self._para_uuid(historia_id)

        h = self._historia_repo.buscar_por_id_e_projeto(hid, pid)
        if h is None:
            raise ProjetoNotFoundError()

        uid = self._para_uuid(usuario_id)
        if h.criador_id != uid:
            detalhe = self._projeto_servico.obter_projeto(usuario_id, projeto_id)
            if not detalhe.get("eh_lider"):
                raise AcessoNegadoError("Apenas o criador ou o líder podem apagar esta história.")

        ok = self._historia_repo.apagar(hid, pid)
        if not ok:
            raise ProjetoNotFoundError()
        self._publicar_sincronia(pid, usuario_id, autor_nome)
        return {"sucesso": True}
