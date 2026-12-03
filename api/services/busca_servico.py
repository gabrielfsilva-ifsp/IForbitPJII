import logging

from sqlalchemy import or_, select

from api.banco import Sessao
from api.models.projeto import Projeto

logger = logging.getLogger(__name__)

TERMO_MINIMO = 2

LIMITE_BUSCA = 20


class BuscaServico:
    def buscar_projetos(self, termo: str, limite: int = LIMITE_BUSCA) -> list[dict]:
        termo = (termo or "").strip()
        if len(termo) < TERMO_MINIMO:
            return []
        padrao = f"%{self._escapar_like(termo)}%"
        consulta = (
            select(
                Projeto.id,
                Projeto.nome,
                Projeto.categoria,
                Projeto.status,
                Projeto.lider_id,
            )
            .where(
                or_(
                    Projeto.nome.ilike(padrao),
                    Projeto.resumo.ilike(padrao),
                    Projeto.palavras_chave.ilike(padrao),
                )
            )
            .order_by(Projeto.criado_em.desc())
            .limit(limite)
        )
        sessao = Sessao()
        linhas = sessao.execute(consulta).all()
        return [self._para_dict(linha) for linha in linhas]

    @staticmethod
    def _escapar_like(termo: str) -> str:
        return termo.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    @staticmethod
    def _para_dict(linha) -> dict:
        return {
            "id": str(linha.id),
            "nome": linha.nome,
            "categoria": linha.categoria,
            "status": linha.status,
            "lider_id": str(linha.lider_id),
        }
