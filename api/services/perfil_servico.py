import logging
import uuid

from api.erros import ValidacaoError
from api.repositories import PerfilRepo
from api.services.storage_servico import (
    MIMES_AVATARES,
    TAMANHO_MAX_AVATAR,
    upload_avatar,
)
from api.utils.excecoes import ProjetoNotFoundError
from api.utils.imagem import processar_foto_perfil

logger = logging.getLogger(__name__)


class PerfilServico:
    def __init__(self) -> None:
        self._perfil_repo = PerfilRepo()

    def obter_perfil_proprio(self, usuario_id: str) -> dict:
        perfil = self._perfil_repo.buscar_por_id(uuid.UUID(str(usuario_id)))
        if perfil is None:
            raise ProjetoNotFoundError("Perfil não encontrado.")
        return {
            "id": str(perfil.id),
            "nome": perfil.nome,
            "bio": perfil.bio,
            "foto_perfil_url": perfil.foto_perfil_url,
        }

    def atualizar_perfil(self, usuario_id: str, nome: str, bio: str) -> dict:
        erros = self._validar_campos_perfil(nome, bio)
        if erros:
            raise ValidacaoError("; ".join(erros))
        perfil = self._perfil_repo.buscar_por_id(uuid.UUID(str(usuario_id)))
        if perfil is None:
            raise ProjetoNotFoundError("Perfil não encontrado.")
        perfil.nome = nome
        perfil.bio = bio

        self._perfil_repo.atualizar(perfil, campos_permitidos=("nome", "bio"))
        return {"nome": nome, "bio": bio}

    def processar_e_salvar_foto(self, usuario_id: str, arquivo) -> dict:
        if not arquivo or not arquivo.filename:
            raise ValidacaoError("Nenhum arquivo selecionado.")
        if arquivo.content_type not in MIMES_AVATARES:
            raise ValidacaoError("Formato inválido. Use JPEG, PNG ou WebP.")

        dados_crus = arquivo.read()
        if len(dados_crus) > TAMANHO_MAX_AVATAR:
            raise ValidacaoError("Imagem excede o limite de 2MB.")

        perfil = self._perfil_repo.buscar_por_id(uuid.UUID(str(usuario_id)))
        if perfil is None:
            raise ProjetoNotFoundError("Perfil não encontrado.")

        try:
            dados_processados = processar_foto_perfil(dados_crus)
        except ValueError as err:
            raise ValidacaoError(str(err)) from err

        url_foto = upload_avatar(dados_processados, str(usuario_id))

        perfil.foto_perfil_url = url_foto

        self._perfil_repo.atualizar(
            perfil, campos_permitidos=("foto_perfil_url",)
        )
        return {"sucesso": True, "url_foto": url_foto}

    @staticmethod
    def _validar_campos_perfil(nome: str, bio: str) -> list[str]:
        erros = []
        if not nome:
            erros.append("O nome é obrigatório.")
        elif len(nome) < 2:
            erros.append("O nome deve ter pelo menos 2 caracteres.")
        elif len(nome) > 100:
            erros.append("O nome deve ter no máximo 100 caracteres.")
        if len(bio) > 500:
            erros.append("A bio deve ter no máximo 500 caracteres.")
        return erros
