import json
import logging
import re
import uuid
from datetime import datetime, timezone

from api.configuracoes import CATALOGO_MODELOS_LUNA, MODELO_PADRAO_LUNA
from api.erros import ConflitoConcorrenteError, ValidacaoError
from api.repositories.modelo_repo import ModeloRepo
from api.services.limites_ia_servico import LimitesIAServico
from api.services.luna_ferramentas import load_skill
from api.services.uso_ia_servico import UsoIAServico
from api.utils.excecoes import (
    ErroInternoIAError,
    ProjetoNotFoundError,
)

logger = logging.getLogger(__name__)

NIVEL_CONCEITUAL = "conceitual"
NIVEL_LOGICO = "logico"

CLASSES_ATRIBUTO = (
    "chave",
    "chave_parcial",
    "simples",
    "composto",
    "multivalorado",
    "derivado",
)

TIPOS_COLUNA = (
    "INT",
    "BIGINT",
    "VARCHAR(40)",
    "VARCHAR(120)",
    "VARCHAR(255)",
    "TEXT",
    "CHAR(2)",
    "DATE",
    "DATETIME",
    "TIME",
    "DECIMAL(10,2)",
    "FLOAT",
    "DOUBLE",
    "BOOLEAN",
)

_TIPO_POR_CLASSE = {
    "chave": "INT",
    "chave_parcial": "VARCHAR(40)",
    "simples": "VARCHAR(120)",
    "composto": "VARCHAR(120)",
    "multivalorado": "VARCHAR(120)",
    "derivado": "VARCHAR(120)",
}

_TIPOS_AUTO = ("INT", "BIGINT")

MAX_ENTIDADES = 40
MAX_ATRIBUTOS_ENTIDADE = 24
MAX_RELACIONAMENTOS = 40
MAX_NOME = 60

_PADRAO_ID = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
_PADRAO_IDENTIFICADOR = re.compile(r"^[a-z][a-z0-9_]{0,59}$")

_TIPO_USO_MODELO_GERACAO = "modelo_geracao"
_NOME_RECURSO_MODELO_GERACAO = "modelos gerados por IA"

def _agora() -> datetime:
    return datetime.now(tz=timezone.utc)

def _snake(nome: str) -> str:
    texto = (
        nome.strip()
        .lower()
        .replace("ç", "c")
        .replace("á", "a").replace("à", "a").replace("ã", "a").replace("â", "a")
        .replace("é", "e").replace("ê", "e")
        .replace("í", "i").replace("ó", "o").replace("ô", "o").replace("õ", "o")
        .replace("ú", "u").replace("ü", "u")
    )
    texto = re.sub(r"[^a-z0-9]+", "_", texto).strip("_")
    if not texto:
        return "tabela"
    if texto[0].isdigit():
        texto = f"t_{texto}"
    return texto[:59]

class ModelagemServico:
    def __init__(
        self,
        modelo_repo: ModeloRepo | None = None,
        projeto_servico=None,
        limites_ia: LimitesIAServico | None = None,
        uso_ia: UsoIAServico | None = None,
        luna_servico=None,
    ) -> None:
        self._repo = modelo_repo or ModeloRepo()
        self._projetos = projeto_servico
        self._limites = limites_ia or LimitesIAServico()
        self._uso = uso_ia or UsoIAServico()
        self._luna = luna_servico

    def _garantir_membro_projeto(self, usuario_id: str, projeto_id: str) -> dict:
        if self._projetos is None:
            from api.services.projeto_servico import ProjetoServico

            self._projetos = ProjetoServico()
        return self._projetos.obter_projeto(usuario_id, projeto_id)

    @staticmethod
    def _para_uuid(valor: str | uuid.UUID) -> uuid.UUID:
        if isinstance(valor, uuid.UUID):
            return valor
        try:
            return uuid.UUID(str(valor))
        except (ValueError, AttributeError, TypeError):
            raise ValidacaoError("Identificador inválido.") from None

    @staticmethod
    def _para_dict(row) -> dict:
        return {
            "id": str(row.id),
            "projeto_id": str(row.projeto_id),
            "criado_por": str(row.criado_por),
            "nome": row.nome,
            "nivel": row.nivel,
            "origem_id": str(row.origem_id) if row.origem_id else None,
            "conteudo": row.conteudo or {},
            "criado_em": row.criado_em.isoformat() if row.criado_em else None,
            "atualizado_em": (
                row.atualizado_em.isoformat() if row.atualizado_em else None
            ),
        }

    def validar_documento_conceitual(self, conteudo: dict) -> dict:
        if not isinstance(conteudo, dict):
            raise ValidacaoError("Documento do modelo inválido.")
        entidades_brutas = conteudo.get("entidades")
        relacionamentos_brutos = conteudo.get("relacionamentos")
        if not isinstance(entidades_brutas, list):
            raise ValidacaoError("O modelo precisa de uma lista de entidades.")
        if not isinstance(relacionamentos_brutos, list):
            raise ValidacaoError(
                "O modelo precisa de uma lista de relacionamentos."
            )
        if len(entidades_brutas) > MAX_ENTIDADES:
            raise ValidacaoError(
                f"Máximo de {MAX_ENTIDADES} entidades por modelo."
            )
        if len(relacionamentos_brutos) > MAX_RELACIONAMENTOS:
            raise ValidacaoError(
                f"Máximo de {MAX_RELACIONAMENTOS} relacionamentos por modelo."
            )

        entidades: list[dict] = []
        ids_entidade: set[str] = set()
        ids_atributo: set[str] = set()

        for ent_bruta in entidades_brutas:
            if not isinstance(ent_bruta, dict):
                raise ValidacaoError("Entidade malformada.")
            eid = str(ent_bruta.get("id") or "")
            if not _PADRAO_ID.match(eid) or eid in ids_entidade:
                raise ValidacaoError(
                    "Identificador de entidade ausente ou repetido."
                )
            nome = str(ent_bruta.get("nome") or "").strip()
            if not (1 <= len(nome) <= MAX_NOME):
                raise ValidacaoError(
                    "Nome da entidade precisa de 1 a 60 caracteres."
                )
            tipo = ent_bruta.get("tipo") or "forte"
            if tipo not in ("forte", "fraca"):
                raise ValidacaoError("Tipo de entidade inválido.")
            try:
                x = int(ent_bruta.get("x") or 0)
                y = int(ent_bruta.get("y") or 0)
            except (ValueError, TypeError):
                raise ValidacaoError("Posição da entidade inválida.") from None

            attrs_brutos = ent_bruta.get("atributos") or []
            if not isinstance(attrs_brutos, list):
                raise ValidacaoError("Atributos da entidade malformados.")
            if len(attrs_brutos) > MAX_ATRIBUTOS_ENTIDADE:
                raise ValidacaoError(
                    f"Máximo de {MAX_ATRIBUTOS_ENTIDADE} atributos por entidade."
                )
            atributos: list[dict] = []
            ids_locais: set[str] = set()
            compostos: set[str] = set()
            for attr_bruto in attrs_brutos:
                if not isinstance(attr_bruto, dict):
                    raise ValidacaoError("Atributo malformado.")
                aid = str(attr_bruto.get("id") or "")
                if (
                    not _PADRAO_ID.match(aid)
                    or aid in ids_atributo
                    or aid in ids_locais
                ):
                    raise ValidacaoError(
                        "Identificador de atributo ausente ou repetido."
                    )
                anome = str(attr_bruto.get("nome") or "").strip()
                if not (1 <= len(anome) <= MAX_NOME):
                    raise ValidacaoError(
                        "Nome do atributo precisa de 1 a 60 caracteres."
                    )
                classe = attr_bruto.get("classe") or "simples"
                if classe not in CLASSES_ATRIBUTO:
                    raise ValidacaoError("Classe do atributo inválida.")
                if classe == "composto":
                    compostos.add(aid)
                pai = attr_bruto.get("pai")
                if pai is not None:
                    pai = str(pai)
                    if pai not in compostos:
                        raise ValidacaoError(
                            "Sub-atributo precisa de um atributo composto "
                            "como pai (declarado antes dele)."
                        )
                atributos.append(
                    {
                        "id": aid,
                        "nome": anome,
                        "classe": classe,
                        "pai": pai,
                    }
                )
                ids_locais.add(aid)
                ids_atributo.add(aid)
            entidades.append(
                {
                    "id": eid,
                    "nome": nome,
                    "tipo": tipo,
                    "x": max(0, min(4000, x)),
                    "y": max(0, min(4000, y)),
                    "atributos": atributos,
                }
            )
            ids_entidade.add(eid)

        relacionamentos: list[dict] = []
        ids_rel: set[str] = set()
        for rel_bruto in relacionamentos_brutos:
            if not isinstance(rel_bruto, dict):
                raise ValidacaoError("Relacionamento malformado.")
            rid = str(rel_bruto.get("id") or "")
            if not _PADRAO_ID.match(rid) or rid in ids_rel:
                raise ValidacaoError(
                    "Identificador de relacionamento ausente ou repetido."
                )
            nome = str(rel_bruto.get("nome") or "").strip()
            if not (1 <= len(nome) <= MAX_NOME):
                raise ValidacaoError(
                    "Nome do relacionamento precisa de 1 a 60 caracteres."
                )
            ea = str(rel_bruto.get("entidade_a") or "")
            eb = str(rel_bruto.get("entidade_b") or "")
            if ea not in ids_entidade or eb not in ids_entidade:
                raise ValidacaoError(
                    "Relacionamento liga entidades que não existem no modelo."
                )
            card_a = str(rel_bruto.get("card_a") or "1")
            card_b = str(rel_bruto.get("card_b") or "N")
            if card_a not in ("1", "N") or card_b not in ("1", "N"):
                raise ValidacaoError(
                    "Cardinalidades válidas: '1' ou 'N' (notação Heuser)."
                )
            attrs_brutos = rel_bruto.get("atributos") or []
            if not isinstance(attrs_brutos, list):
                raise ValidacaoError("Atributos do relacionamento malformados.")
            atributos: list[dict] = []
            ids_locais: set[str] = set()
            compostos: set[str] = set()
            for attr_bruto in attrs_brutos:
                if not isinstance(attr_bruto, dict):
                    raise ValidacaoError("Atributo malformado.")
                aid = str(attr_bruto.get("id") or "")
                if (
                    not _PADRAO_ID.match(aid)
                    or aid in ids_atributo
                    or aid in ids_locais
                ):
                    raise ValidacaoError(
                        "Identificador de atributo ausente ou repetido."
                    )
                anome = str(attr_bruto.get("nome") or "").strip()
                if not (1 <= len(anome) <= MAX_NOME):
                    raise ValidacaoError(
                        "Nome do atributo precisa de 1 a 60 caracteres."
                    )
                classe = attr_bruto.get("classe") or "simples"
                if classe not in CLASSES_ATRIBUTO:
                    raise ValidacaoError("Classe do atributo inválida.")
                if classe == "composto":
                    compostos.add(aid)
                pai = attr_bruto.get("pai")
                if pai is not None:
                    pai = str(pai)
                    if pai not in compostos:
                        raise ValidacaoError(
                            "Sub-atributo precisa de um atributo composto "
                            "como pai (declarado antes dele)."
                        )
                atributos.append(
                    {
                        "id": aid,
                        "nome": anome,
                        "classe": classe,
                        "pai": pai,
                    }
                )
                ids_locais.add(aid)
                ids_atributo.add(aid)
            relacionamentos.append(
                {
                    "id": rid,
                    "nome": nome,
                    "entidade_a": ea,
                    "entidade_b": eb,
                    "card_a": card_a,
                    "card_b": card_b,
                    "atributos": atributos,
                }
            )
            ids_rel.add(rid)

        return {
            "versao": 1,
            "entidades": entidades,
            "relacionamentos": relacionamentos,
        }

    def validar_documento_logico(self, conteudo: dict) -> dict:
        if not isinstance(conteudo, dict):
            raise ValidacaoError("Documento lógico inválido.")
        tabelas_brutas = conteudo.get("tabelas")
        if not isinstance(tabelas_brutas, list):
            raise ValidacaoError("O modelo lógico precisa de tabelas.")
        if len(tabelas_brutas) > 80:
            raise ValidacaoError("Máximo de 80 tabelas por modelo lógico.")
        ids_tabela: set[str] = set()
        nomes_tabela: set[str] = set()
        tabelas: list[dict] = []
        for tab_bruta in tabelas_brutas:
            if not isinstance(tab_bruta, dict):
                raise ValidacaoError("Tabela malformada.")
            tid = str(tab_bruta.get("id") or "")
            if not _PADRAO_ID.match(tid) or tid in ids_tabela:
                raise ValidacaoError(
                    "Identificador de tabela ausente ou repetido."
                )
            nome = str(tab_bruta.get("nome") or "").strip()
            if not _PADRAO_IDENTIFICADOR.match(nome):
                raise ValidacaoError(
                    "Nome da tabela deve ser snake_case (ex.: aluno)."
                )
            if nome in nomes_tabela:
                raise ValidacaoError(f"Nome de tabela repetido: {nome}.")
            colunas: list[dict] = []
            ids_col: set[str] = set()
            cols_brutas = tab_bruta.get("colunas") or []
            if not isinstance(cols_brutas, list):
                raise ValidacaoError("Colunas da tabela malformadas.")
            if len(cols_brutas) > 40:
                raise ValidacaoError("Máximo de 40 colunas por tabela.")
            for col_bruta in cols_brutas:
                if not isinstance(col_bruta, dict):
                    raise ValidacaoError("Coluna malformada.")
                cid = str(col_bruta.get("id") or "")
                if not _PADRAO_ID.match(cid) or cid in ids_col:
                    raise ValidacaoError(
                        "Identificador de coluna ausente ou repetido."
                    )
                cnome = str(col_bruta.get("nome") or "").strip()
                if not _PADRAO_IDENTIFICADOR.match(cnome):
                    raise ValidacaoError(
                        f"Nome de coluna inválido em {nome}: {cnome!r} "
                        "(use snake_case)."
                    )
                tipo = str(col_bruta.get("tipo") or "VARCHAR(120)")
                if tipo not in TIPOS_COLUNA:
                    raise ValidacaoError(
                        f"Tipo inválido em {nome}.{cnome}: {tipo}. "
                        "Use o catálogo de tipos."
                    )
                fk_tabela = col_bruta.get("fk_tabela")
                fk_coluna = col_bruta.get("fk_coluna")
                fk_tabela = str(fk_tabela) if fk_tabela else None
                fk_coluna = str(fk_coluna) if fk_coluna else None
                if (fk_tabela is None) != (fk_coluna is None):
                    raise ValidacaoError(
                        f"FK incompleta em {nome}.{cnome}."
                    )
                colunas.append(
                    {
                        "id": cid,
                        "nome": cnome,
                        "tipo": tipo,
                        "pk": bool(col_bruta.get("pk")),
                        "fk_tabela": fk_tabela,
                        "fk_coluna": fk_coluna,
                        "nulo": bool(col_bruta.get("nulo")) and not col_bruta.get("pk"),
                        "unico": bool(col_bruta.get("unico")),
                        "auto_increment": bool(col_bruta.get("auto_increment"))
                        and tipo in _TIPOS_AUTO,
                    }
                )
                ids_col.add(cid)
            tem_pk = any(c["pk"] for c in colunas)
            if not tem_pk:
                raise ValidacaoError(
                    f"Tabela {nome} sem chave primária — defina a PK."
                )
            tabelas.append(
                {
                    "id": tid,
                    "nome": nome,
                    "colunas": colunas,
                }
            )
            ids_tabela.add(tid)
            nomes_tabela.add(nome)
        notas = conteudo.get("notas") or []
        if not isinstance(notas, list):
            notas = []
        notas = [str(n)[:300] for n in notas if n][:40]
        return {"versao": 1, "tabelas": tabelas, "notas": notas}

    def listar(self, usuario_id: str, projeto_id: str) -> list[dict]:
        self._garantir_membro_projeto(usuario_id, projeto_id)
        pid = self._para_uuid(projeto_id)
        return [
            {
                "id": str(row.id),
                "nome": row.nome,
                "nivel": row.nivel,
                "origem_id": str(row.origem_id) if row.origem_id else None,
                "atualizado_em": (
                    row.atualizado_em.isoformat() if row.atualizado_em else None
                ),
            }
            for row in self._repo.listar_por_projeto(pid)
        ]

    def criar(
        self,
        usuario_id: str,
        projeto_id: str,
        nome: str,
        conteudo: dict,
    ) -> dict:
        detalhe = self._garantir_membro_projeto(usuario_id, projeto_id)
        _ = detalhe
        nome_limpo = (nome or "").strip()
        if not (1 <= len(nome_limpo) <= 120):
            raise ValidacaoError(
                "Nome do modelo precisa de 1 a 120 caracteres."
            )
        documento = self.validar_documento_conceitual(conteudo)
        row = self._repo.criar(
            projeto_id=self._para_uuid(projeto_id),
            usuario_id=self._para_uuid(usuario_id),
            nome=nome_limpo,
            nivel=NIVEL_CONCEITUAL,
            conteudo=documento,
        )
        return self._para_dict(row)

    def buscar(self, usuario_id: str, projeto_id: str, modelo_id: str) -> dict:
        self._garantir_membro_projeto(usuario_id, projeto_id)
        row = self._buscar_row(usuario_id, projeto_id, modelo_id)
        return self._para_dict(row)

    def _buscar_row(self, usuario_id: str, projeto_id: str, modelo_id: str):
        _ = usuario_id
        pid = self._para_uuid(projeto_id)
        mid = self._para_uuid(modelo_id)
        row = self._repo.buscar_por_id_e_projeto(mid, pid)
        if row is None:
            raise ProjetoNotFoundError("Modelo não encontrado.")
        return row

    def salvar(
        self,
        usuario_id: str,
        projeto_id: str,
        modelo_id: str,
        nome: str | None,
        conteudo: dict | None,
        token_atualizado_em: str | None,
    ) -> dict:
        self._garantir_membro_projeto(usuario_id, projeto_id)
        row = self._buscar_row(usuario_id, projeto_id, modelo_id)
        if token_atualizado_em:
            try:
                token = datetime.fromisoformat(token_atualizado_em)
            except ValueError:
                raise ValidacaoError("Token de edição inválido.") from None
            if row.atualizado_em and token != row.atualizado_em:
                raise ConflitoConcorrenteError(
                    "O modelo foi alterado por outra pessoa. Recarregue "
                    "o modelo vigente antes de salvar."
                )
        campos: dict = {}
        if nome is not None:
            nome_limpo = nome.strip()
            if not (1 <= len(nome_limpo) <= 120):
                raise ValidacaoError(
                    "Nome do modelo precisa de 1 a 120 caracteres."
                )
            campos["nome"] = nome_limpo
        if conteudo is not None:
            if row.nivel == NIVEL_CONCEITUAL:
                campos["conteudo"] = self.validar_documento_conceitual(conteudo)
            else:
                campos["conteudo"] = self.validar_documento_logico(conteudo)
        if not campos:
            raise ValidacaoError("Nada para salvar.")
        atualizado = self._repo.atualizar(
            self._para_uuid(modelo_id), self._para_uuid(projeto_id), campos
        )
        if atualizado is None:
            raise ProjetoNotFoundError("Modelo não encontrado.")
        return self._para_dict(atualizado)

    def apagar(self, usuario_id: str, projeto_id: str, modelo_id: str) -> bool:
        self._garantir_membro_projeto(usuario_id, projeto_id)
        self._buscar_row(usuario_id, projeto_id, modelo_id)
        return self._repo.apagar(
            self._para_uuid(modelo_id), self._para_uuid(projeto_id)
        )

    @staticmethod
    def _rel_identificador(rel: dict, entidades_por_id: dict) -> bool:
        ea = entidades_por_id.get(rel["entidade_a"])
        eb = entidades_por_id.get(rel["entidade_b"])
        if ea is None or eb is None:
            return False
        if ea["id"] == eb["id"]:
            return False
        if ea["tipo"] == "fraca" and eb["tipo"] == "forte" and rel["card_a"] == "N":
            return True
        if eb["tipo"] == "fraca" and ea["tipo"] == "forte" and rel["card_b"] == "N":
            return True
        return False

    def perguntas_mapeamento(self, usuario_id: str, projeto_id: str, modelo_id: str) -> dict:
        self._garantir_membro_projeto(usuario_id, projeto_id)
        row = self._buscar_row(usuario_id, projeto_id, modelo_id)
        if row.nivel != NIVEL_CONCEITUAL:
            raise ValidacaoError(
                "Só modelos conceituais podem ser mapeados para o lógico."
            )
        doc = row.conteudo or {}
        entidades_por_id = {e["id"]: e for e in doc.get("entidades", [])}
        perguntas: list[dict] = []
        for rel in doc.get("relacionamentos", []):
            if self._rel_identificador(rel, entidades_por_id):
                continue
            ea = entidades_por_id.get(rel["entidade_a"], {})
            eb = entidades_por_id.get(rel["entidade_b"], {})
            opcoes: list[dict]
            if rel["card_a"] == "1" and rel["card_b"] == "1":
                opcoes = [
                    {
                        "id": f"fk_em_{rel['entidade_a']}",
                        "rotulo": (
                            f"Chave estrangeira em {ea.get('nome', '?')} "
                            f"(lado de {rel['entidade_a']})"
                        ),
                    },
                    {
                        "id": f"fk_em_{rel['entidade_b']}",
                        "rotulo": (
                            f"Chave estrangeira em {eb.get('nome', '?')} "
                            f"(lado de {rel['entidade_b']})"
                        ),
                    },
                    {"id": "tabela_propria", "rotulo": "Tabela própria"},
                ]
                perguntas.append(
                    {
                        "chave": f"rel:{rel['id']}",
                        "tipo": "escolha",
                        "pergunta": (
                            f"Relacionamento 1:1 '{rel['nome']}' entre "
                            f"{ea.get('nome', '?')} e {eb.get('nome', '?')}: "
                            "onde colocar a chave estrangeira?"
                        ),
                        "opcoes": opcoes,
                        "default": opcoes[0]["id"],
                    }
                )
            elif rel["card_a"] == "1" or rel["card_b"] == "1":
                lado_n = (
                    rel["entidade_a"]
                    if rel["card_a"] == "N"
                    else rel["entidade_b"]
                )
                tabela_n = _snake(entidades_por_id.get(lado_n, {}).get("nome", "n"))
                opcoes = [
                    {
                        "id": "fk_no_n",
                        "rotulo": (
                            f"Chave estrangeira na tabela {tabela_n} (lado N)"
                        ),
                    },
                    {"id": "tabela_propria", "rotulo": "Tabela própria"},
                ]
                perguntas.append(
                    {
                        "chave": f"rel:{rel['id']}",
                        "tipo": "escolha",
                        "pergunta": (
                            f"Relacionamento 1:N '{rel['nome']}' entre "
                            f"{ea.get('nome', '?')} e {eb.get('nome', '?')}: "
                            "como mapear?"
                        ),
                        "opcoes": opcoes,
                        "default": "fk_no_n",
                    }
                )
            else:
                perguntas.append(
                    {
                        "chave": f"nome:rel:{rel['id']}",
                        "tipo": "texto",
                        "pergunta": (
                            f"Nome da tabela associativa do relacionamento "
                            f"N:N '{rel['nome']}':"
                        ),
                        "default": _snake(rel["nome"]),
                    }
                )
            for attr in rel.get("atributos", []):
                if attr["classe"] == "multivalorado":
                    perguntas.append(
                        {
                            "chave": f"attr:{attr['id']}",
                            "tipo": "escolha",
                            "pergunta": (
                                f"Atributo multivalorado '{attr['nome']}' do "
                                f"relacionamento '{rel['nome']}': como mapear?"
                            ),
                            "opcoes": [
                                {
                                    "id": "tabela_nova",
                                    "rotulo": "Tabela nova (mantém todos os valores)",
                                },
                                {
                                    "id": "coluna_unica",
                                    "rotulo": "Coluna única (só um valor por linha)",
                                },
                            ],
                            "default": "tabela_nova",
                        }
                    )
                    perguntas.append(
                        {
                            "chave": f"nome:attr:{attr['id']}",
                            "tipo": "texto",
                            "pergunta": (
                                f"Nome da tabela do multivalorado "
                                f"'{attr['nome']}':"
                            ),
                            "default": _snake(attr["nome"]),
                        }
                    )
        for ent in doc.get("entidades", []):
            for attr in ent.get("atributos", []):
                if attr["classe"] == "multivalorado" and attr.get("pai") is None:
                    perguntas.append(
                        {
                            "chave": f"attr:{attr['id']}",
                            "tipo": "escolha",
                            "pergunta": (
                                f"Atributo multivalorado '{attr['nome']}' de "
                                f"{ent['nome']}: como mapear?"
                            ),
                            "opcoes": [
                                {
                                    "id": "tabela_nova",
                                    "rotulo": "Tabela nova (mantém todos os valores)",
                                },
                                {
                                    "id": "coluna_unica",
                                    "rotulo": "Coluna única (só um valor por linha)",
                                },
                            ],
                            "default": "tabela_nova",
                        }
                    )
                    perguntas.append(
                        {
                            "chave": f"nome:attr:{attr['id']}",
                            "tipo": "texto",
                            "pergunta": (
                                f"Nome da tabela do multivalorado "
                                f"'{attr['nome']}':"
                            ),
                            "default": _snake(
                                f"{ent['nome']} {attr['nome']}"
                            ),
                        }
                    )
        return {"perguntas": perguntas}

    def mapear(
        self,
        usuario_id: str,
        projeto_id: str,
        modelo_id: str,
        escolhas: dict,
        nome_logico: str | None = None,
    ) -> dict:
        self._garantir_membro_projeto(usuario_id, projeto_id)
        row = self._buscar_row(usuario_id, projeto_id, modelo_id)
        if row.nivel != NIVEL_CONCEITUAL:
            raise ValidacaoError(
                "Só modelos conceituais podem ser mapeados para o lógico."
            )
        if not isinstance(escolhas, dict):
            raise ValidacaoError("Escolhas de mapeamento inválidas.")
        if not (row.conteudo or {}).get("entidades"):
            raise ValidacaoError(
                "O modelo não tem entidades — crie pelo menos uma antes "
                "de mapear para o lógico."
            )
        escolhas = {str(k): str(v) for k, v in escolhas.items() if str(v).strip()}
        documento = self._mapear_documento(row.conteudo or {}, escolhas)
        nome_final = (nome_logico or f"{row.nome} (lógico)").strip()
        if not (1 <= len(nome_final) <= 120):
            raise ValidacaoError(
                "Nome do modelo lógico precisa de 1 a 120 caracteres."
            )
        logico_row = self._repo.criar(
            projeto_id=self._para_uuid(projeto_id),
            usuario_id=self._para_uuid(usuario_id),
            nome=nome_final,
            nivel=NIVEL_LOGICO,
            conteudo=documento,
            origem_id=row.id,
        )
        return self._para_dict(logico_row)

    def _mapear_documento(self, doc: dict, escolhas: dict) -> dict:
        entidades = doc.get("entidades", [])
        relacionamentos = doc.get("relacionamentos", [])
        entidades_por_id = {e["id"]: e for e in entidades}

        contador = {"n": 0}

        def novo_id(prefixo: str) -> str:
            contador["n"] += 1
            return f"{prefixo}{contador['n']}"

        tabelas: list[dict] = []
        nomes_usados: set[str] = set()

        def nome_tabela_unico(base: str) -> str:
            nome = base
            n = 2
            while nome in nomes_usados:
                nome = f"{base[:55]}_{n}"
                n += 1
            nomes_usados.add(nome)
            return nome

        def nome_coluna_unico(tabela: dict, base: str) -> str:
            existentes = {c["nome"] for c in tabela["colunas"]}
            nome = base[:59]
            n = 2
            while nome in existentes:
                nome = f"{base[:55]}_{n}"
                n += 1
            existentes.add(nome)
            return nome

        def add_coluna(
            tabela: dict,
            nome: str,
            tipo: str,
            pk: bool = False,
            fk_tabela: str | None = None,
            fk_coluna: str | None = None,
            nulo: bool = True,
            unico: bool = False,
            auto: bool = False,
        ) -> dict:
            coluna = {
                "id": novo_id("c"),
                "nome": nome_coluna_unico(tabela, nome),
                "tipo": tipo if tipo in TIPOS_COLUNA else "VARCHAR(120)",
                "pk": pk,
                "fk_tabela": fk_tabela,
                "fk_coluna": fk_coluna,
                "nulo": nulo and not pk,
                "unico": unico,
                "auto_increment": auto if tipo in _TIPOS_AUTO else False,
            }
            tabela["colunas"].append(coluna)
            return coluna

        def colunas_chave(ent: dict) -> list[str]:
            tabela = tabelas_por_entidade[ent["id"]]
            return [
                c["nome"]
                for c in tabela["colunas"]
                if c["nome"] in pk_por_entidade.get(ent["id"], set())
            ]

        tabelas_por_entidade: dict[str, dict] = {}
        pk_por_entidade: dict[str, set[str]] = {}
        notas: list[str] = []

        for ent in entidades:
            tabela = {
                "id": novo_id("t"),
                "nome": nome_tabela_unico(_snake(ent["nome"])),
                "colunas": [],
            }
            tabelas_por_entidade[ent["id"]] = tabela
            pk_cols: set[str] = set()
            chaves: list[dict] = [
                a for a in ent["atributos"] if a["classe"] == "chave"
            ]
            for attr in ent["atributos"]:
                if attr.get("pai") is not None:
                    continue
                if attr["classe"] == "multivalorado":
                    continue
                if attr["classe"] == "composto":
                    filhos = [
                        a
                        for a in ent["atributos"]
                        if a.get("pai") == attr["id"]
                    ]
                    if not filhos:
                        notas.append(
                            f"Composto '{attr['nome']}' de {ent['nome']} sem "
                            "sub-atributos — virou coluna simples."
                        )
                        filhos = [attr]
                    for filho in filhos:
                        col = add_coluna(
                            tabela,
                            _snake(f"{attr['nome']} {filho['nome']}"),
                            _TIPO_POR_CLASSE.get(filho["classe"], "VARCHAR(120)"),
                            pk=(filho["classe"] == "chave"),
                            nulo=(filho["classe"] not in ("chave",)),
                        )
                        if filho["classe"] == "chave":
                            pk_cols.add(col["nome"])
                    continue
                if attr["classe"] in ("chave", "chave_parcial", "simples", "derivado"):
                    col = add_coluna(
                        tabela,
                        _snake(attr["nome"]),
                        _TIPO_POR_CLASSE.get(attr["classe"], "VARCHAR(120)"),
                        pk=attr["classe"] in ("chave", "chave_parcial"),
                        nulo=(attr["classe"] == "derivado"),
                    )
                    if attr["classe"] in ("chave", "chave_parcial"):
                        pk_cols.add(col["nome"])
                    if attr["classe"] == "derivado":
                        notas.append(
                            f"'{attr['nome']}' é derivado — coluna NULL "
                            f"(ou calcule na consulta, não grave)."
                        )
            if not pk_cols:
                if ent["tipo"] == "forte":
                    col = add_coluna(
                        tabela,
                        _snake(f"id {ent['nome']}"),
                        "INT",
                        pk=True,
                        auto=True,
                    )
                    pk_cols.add(col["nome"])
                    notas.append(
                        f"{ent['nome']} sem atributo chave — PK surrogate "
                        f"{col['nome']} criada."
                    )
                else:
                    pass
            tabelas.append(tabela)
            pk_por_entidade[ent["id"]] = pk_cols
            if (
                ent["tipo"] == "forte"
                and len(pk_cols) == 1
                and len(chaves) == 1
                and chaves[0].get("pai") is None
            ):
                alvo = next(
                    (c for c in tabela["colunas"] if c["pk"]), None
                )
                if alvo and alvo["tipo"] in _TIPOS_AUTO:
                    alvo["auto_increment"] = True

        for ent in entidades:
            if ent["tipo"] != "fraca":
                continue
            tabela = tabelas_por_entidade[ent["id"]]
            dono = None
            for rel in relacionamentos:
                if self._rel_identificador(rel, entidades_por_id):
                    if rel["entidade_a"] == ent["id"]:
                        dono = entidades_por_id.get(rel["entidade_b"])
                    elif rel["entidade_b"] == ent["id"]:
                        dono = entidades_por_id.get(rel["entidade_a"])
                    if dono and dono["tipo"] == "forte" and dono["id"] != ent["id"]:
                        break
            if dono is None:
                dono = next(
                    (e for e in entidades if e["tipo"] == "forte" and e["id"] != ent["id"]),
                    None,
                )
            if dono is None:
                notas.append(
                    f"Fraca {ent['nome']} sem dono forte — tratada como forte."
                )
                ent["tipo"] = "forte"
                tabela["colunas"].extend([])
                if not pk_por_entidade[ent["id"]]:
                    col = add_coluna(tabela, _snake(f"id {ent['nome']}"), "INT", pk=True, auto=True)
                    pk_por_entidade[ent["id"]] = {col["nome"]}
                continue
            tabela_dono = tabelas_por_entidade[dono["id"]]
            pk_dono = colunas_chave(dono)
            for col_dono in pk_dono:
                tipo = next(
                    (c["tipo"] for c in tabela_dono["colunas"] if c["nome"] == col_dono),
                    "INT",
                )
                col = add_coluna(
                    tabela,
                    nome_coluna_unico(tabela, col_dono),
                    tipo,
                    pk=True,
                    fk_tabela=tabela_dono["nome"],
                    fk_coluna=col_dono,
                    nulo=False,
                )
                pk_por_entidade[ent["id"]].add(col["nome"])
            notas.append(
                f"Fraca {ent['nome']} identificada por {dono['nome']} — "
                f"PK = PK do dono + parcial; FK CASCADE."
            )

        for ent in entidades:
            tabela = tabelas_por_entidade[ent["id"]]
            pk_cols = colunas_chave(ent)
            for attr in ent["atributos"]:
                if attr["classe"] != "multivalorado" or attr.get("pai") is not None:
                    continue
                decisao = escolhas.get(f"attr:{attr['id']}", "tabela_nova")
                if decisao == "coluna_unica":
                    add_coluna(tabela, _snake(attr["nome"]), "VARCHAR(120)")
                    notas.append(
                        f"Multivalorado '{attr['nome']}' de {ent['nome']} como "
                        "coluna única — perde os demais valores (decisão do "
                        "usuário)."
                    )
                    continue
                nome_escolhido = escolhas.get(
                    f"nome:attr:{attr['id']}",
                    _snake(f"{ent['nome']} {attr['nome']}"),
                )
                nova = {
                    "id": novo_id("t"),
                    "nome": nome_tabela_unico(_snake(nome_escolhido)),
                    "colunas": [],
                }
                pk_dono = colunas_chave(ent)
                tabela_dono = tabela
                for col_dono in pk_dono:
                    tipo = next(
                        (c["tipo"] for c in tabela_dono["colunas"] if c["nome"] == col_dono),
                        "INT",
                    )
                    col = add_coluna(
                        nova,
                        col_dono,
                        tipo,
                        pk=True,
                        fk_tabela=tabela_dono["nome"],
                        fk_coluna=col_dono,
                        nulo=False,
                    )
                    _ = col
                add_coluna(nova, _snake(attr["nome"]), "VARCHAR(120)", pk=True, nulo=False)
                tabelas.append(nova)
                notas.append(
                    f"Multivalorado '{attr['nome']}' de {ent['nome']} → tabela "
                    f"{nova['nome']} (FK + valor na PK)."
                )

        for rel in relacionamentos:
            ea = entidades_por_id.get(rel["entidade_a"])
            eb = entidades_por_id.get(rel["entidade_b"])
            if ea is None or eb is None:
                continue
            identificador = self._rel_identificador(rel, entidades_por_id)
            attrs_normais = [
                a
                for a in rel.get("atributos", [])
                if a["classe"] != "multivalorado"
            ]
            attrs_multivalorados = [
                a
                for a in rel.get("atributos", [])
                if a["classe"] == "multivalorado"
            ]
            if identificador:
                tabela_fraca = tabelas_por_entidade[
                    rel["entidade_a"]
                    if ea["tipo"] == "fraca"
                    else rel["entidade_b"]
                ]
                for attr in attrs_normais:
                    add_coluna(
                        tabela_fraca,
                        _snake(attr["nome"]),
                        _TIPO_POR_CLASSE.get(attr["classe"], "VARCHAR(120)"),
                    )
                for attr in attrs_multivalorados:
                    _criar_tabela_multivalorado_relacao(
                        attr, rel, tabelas_por_entidade, escolhas, notas,
                        novo_id, nome_tabela_unico, add_coluna,
                    )
                continue

            if rel["card_a"] == "1" and rel["card_b"] == "1":
                decisao = escolhas.get(
                    f"rel:{rel['id']}", f"fk_em_{rel['entidade_a']}"
                )
                if decisao == "tabela_propria":
                    nova = _tabela_associativa(
                        rel, ea, eb, attrs_normais, tabelas_por_entidade,
                        colunas_chave, novo_id, nome_tabela_unico, add_coluna,
                        pk_duple=True,
                    )
                    tabelas.append(nova)
                    notas.append(
                        f"1:1 '{rel['nome']}' → tabela própria {nova['nome']} "
                        "(FKs únicas)."
                    )
                else:
                    lado = decisao.replace("fk_em_", "")
                    alvo = entidades_por_id.get(lado, ea)
                    outro = eb if lado == rel["entidade_a"] else ea
                    tabela_alvo = tabelas_por_entidade.get(lado)
                    if tabela_alvo is None or alvo is None:
                        continue
                    pk_outro = colunas_chave(outro)
                    tabela_outro = tabelas_por_entidade[outro["id"]]
                    for col_dono in pk_outro:
                        tipo = next(
                            (
                                c["tipo"]
                                for c in tabela_outro["colunas"]
                                if c["nome"] == col_dono
                            ),
                            "INT",
                        )
                        add_coluna(
                            tabela_alvo,
                            nome_coluna_unico(tabela_alvo, col_dono),
                            tipo,
                            fk_tabela=tabela_outro["nome"],
                            fk_coluna=col_dono,
                            nulo=False,
                            unico=True,
                        )
                    for attr in attrs_normais:
                        add_coluna(
                            tabela_alvo,
                            _snake(attr["nome"]),
                            _TIPO_POR_CLASSE.get(attr["classe"], "VARCHAR(120)"),
                        )
                    notas.append(
                        f"1:1 '{rel['nome']}' → FK em {tabela_alvo['nome']} "
                        "(coluna UNIQUE)."
                    )
            elif rel["card_a"] == "1" or rel["card_b"] == "1":
                decisao = escolhas.get(f"rel:{rel['id']}", "fk_no_n")
                lado_n = (
                    rel["entidade_a"]
                    if rel["card_a"] == "N"
                    else rel["entidade_b"]
                )
                lado_1 = (
                    rel["entidade_b"]
                    if rel["card_a"] == "N"
                    else rel["entidade_a"]
                )
                if decisao == "tabela_propria":
                    nova = _tabela_associativa(
                        rel, ea, eb, attrs_normais, tabelas_por_entidade,
                        colunas_chave, novo_id, nome_tabela_unico, add_coluna,
                        pk_duple=True,
                    )
                    tabelas.append(nova)
                    notas.append(
                        f"1:N '{rel['nome']}' → tabela própria {nova['nome']} "
                        "(decisão do usuário)."
                    )
                else:
                    tabela_n = tabelas_por_entidade.get(lado_n)
                    ent_1 = entidades_por_id.get(lado_1)
                    if tabela_n is None or ent_1 is None:
                        continue
                    pk_1 = colunas_chave(ent_1)
                    tabela_1 = tabelas_por_entidade[lado_1]
                    for col_dono in pk_1:
                        tipo = next(
                            (
                                c["tipo"]
                                for c in tabela_1["colunas"]
                                if c["nome"] == col_dono
                            ),
                            "INT",
                        )
                        add_coluna(
                            tabela_n,
                            nome_coluna_unico(tabela_n, col_dono),
                            tipo,
                            fk_tabela=tabela_1["nome"],
                            fk_coluna=col_dono,
                            nulo=True,
                        )
                    for attr in attrs_normais:
                        add_coluna(
                            tabela_n,
                            _snake(attr["nome"]),
                            _TIPO_POR_CLASSE.get(attr["classe"], "VARCHAR(120)"),
                        )
                    notas.append(
                        f"1:N '{rel['nome']}' → FK em {tabela_n['nome']} "
                        f"(lado N)."
                    )
                    for attr in attrs_multivalorados:
                        _criar_tabela_multivalorado_relacao(
                            attr, rel, tabelas_por_entidade, escolhas, notas,
                            novo_id, nome_tabela_unico, add_coluna,
                        )
            else:
                nome_escolhido = escolhas.get(
                    f"nome:rel:{rel['id']}", _snake(rel["nome"])
                )
                nova = _tabela_associativa(
                    rel, ea, eb, attrs_normais, tabelas_por_entidade,
                    novo_id, nome_tabela_unico, add_coluna,
                    pk_duple=True,
                )
                nova["nome"] = nome_tabela_unico(_snake(nome_escolhido))
                tabelas.append(nova)
                notas.append(f"N:N '{rel['nome']}' → tabela {nova['nome']}.")
                for attr in attrs_multivalorados:
                    _criar_tabela_multivalorado_relacao(
                        attr, rel, tabelas_por_entidade, escolhas, notas,
                        novo_id, nome_tabela_unico, add_coluna,
                    )
        extras = tabelas_por_entidade.pop("__extras__", [])
        tabelas.extend(extras)

        return {"versao": 1, "tabelas": tabelas, "notas": notas}

    def gerar_ddl(self, documento: dict, dialeto: str) -> str:
        if dialeto not in ("mysql", "postgres"):
            raise ValidacaoError("Dialeto inválido — use mysql ou postgres.")
        tabelas = documento.get("tabelas", [])
        if not tabelas:
            raise ValidacaoError("O modelo lógico não tem tabelas.")
        linhas: list[str] = [
            "-- ==========================================================",
            "-- IF Orbit — Modelagem de Dados (Fase 10, MODEL-03)",
            f"-- Dialeto: {dialeto}",
            f"-- Gerado em: {_agora().strftime('%Y-%m-%d %H:%M UTC')}",
            "-- Editor visual ER/EER — engine esp32sim NÃO envolvida aqui.",
            "-- ==========================================================",
            "",
        ]
        notas = documento.get("notas") or []
        if notas:
            linhas.append("-- Decisões de mapeamento registradas:")
            for nota in notas:
                linhas.append(f"--   - {nota}")
            linhas.append("")
        for tab in tabelas:
            linhas.append(
                f"CREATE TABLE {self._quote(tab['nome'], dialeto)} ("
            )
            defs: list[str] = []
            for col in tab["colunas"]:
                def_sql = f"    {self._quote(col['nome'], dialeto)} {col['tipo']}"
                if col.get("auto_increment"):
                    def_sql += (
                        " AUTO_INCREMENT"
                        if dialeto == "mysql"
                        else " GENERATED BY DEFAULT AS IDENTITY"
                    )
                def_sql += " NULL" if col.get("nulo") else " NOT NULL"
                defs.append(def_sql)
            pks = [c["nome"] for c in tab["colunas"] if c.get("pk")]
            if pks:
                defs.append(
                    f"    PRIMARY KEY ({', '.join(self._quote(p, dialeto) for p in pks)})"
                )
            unicas = [
                c["nome"] for c in tab["colunas"] if c.get("unico") and not c.get("pk")
            ]
            for col_unic in unicas:
                defs.append(f"    UNIQUE ({self._quote(col_unic, dialeto)})")
            if dialeto == "mysql":
                defs.append("    ENGINE=InnoDB DEFAULT CHARSET=utf8mb4")
                defs.append("        COLLATE=utf8mb4_0900_ai_ci")
            linhas.append(",\n".join(defs))
            linhas.append(");")
            linhas.append("")
        num_fk = 0
        for tab in tabelas:
            for col in tab["colunas"]:
                if not col.get("fk_tabela"):
                    continue
                num_fk += 1
                on_delete = (
                    "ON DELETE CASCADE"
                    if col.get("nulo") is False
                    else "ON DELETE SET NULL"
                )
                linhas.append(
                    f"ALTER TABLE {self._quote(tab['nome'], dialeto)} ADD CONSTRAINT "
                    f"fk_{tab['nome'][:30]}_{num_fk} FOREIGN KEY "
                    f"({self._quote(col['nome'], dialeto)}) REFERENCES "
                    f"{self._quote(col['fk_tabela'], dialeto)} "
                    f"({self._quote(col['fk_coluna'] or 'id', dialeto)}) "
                    f"{on_delete};"
                )
        linhas.append("")
        return "\n".join(linhas)

    @staticmethod
    def _quote(identificador: str, dialeto: str) -> str:
        return (
            f"`{identificador}`" if dialeto == "mysql" else f'"{identificador}"'
        )

    def gerar_proposta_ia(
        self,
        usuario_id: str,
        projeto_id: str,
        pedido: str,
        modelo: str | None = None,
        nivel: str | None = None,
    ) -> dict:
        detalhe = self._garantir_membro_projeto(usuario_id, projeto_id)
        projeto = detalhe.get("projeto") or {}
        pedido_limpo = (pedido or "").strip()
        if not pedido_limpo:
            raise ValidacaoError(
                "Descreva o que o modelo deve cobrir (mínimo 3 letras)."
            )
        if len(pedido_limpo) > 600:
            raise ValidacaoError(
                "Pedido muito longo — use até 600 caracteres."
            )
        uid = self._para_uuid(usuario_id)

        self._limites.verificar(
            str(uid), _TIPO_USO_MODELO_GERACAO, _NOME_RECURSO_MODELO_GERACAO
        )

        descricao_projeto = " / ".join(
            filtro
            for filtro in (
                projeto.get("nome"),
                projeto.get("resumo"),
                projeto.get("objetivo_geral"),
            )
            if filtro
        )[:1200]
        mensagem = (
            f"Projeto: {descricao_projeto or '(sem descrição)'}\n"
            f"Pedido do usuário: {pedido_limpo}"
        )
        modelo_escolhido = modelo or MODELO_PADRAO_LUNA

        if self._luna is None:
            from api.services.luna_servico import LunaServico

            self._luna = LunaServico()
        adapter = self._luna.resolve_adapter(
            modelo_escolhido, CATALOGO_MODELOS_LUNA.get(modelo_escolhido)
        )
        partes: list[str] = []
        for evento in adapter.stream(
            mensagem=mensagem,
            historico=[],
            thinking_level=nivel,
            nome_usuario="",
            system_override=load_skill("uml-diagrams", "modelagem_er.md"),
        ):
            if evento.get("tipo") == "texto":
                partes.append(evento.get("conteudo") or "")
        texto = "".join(partes).strip()
        documento = self._extrair_json_modelo(texto)

        self._uso.registrar_uso(str(uid), _TIPO_USO_MODELO_GERACAO)
        nome_sugerido = (
            (documento.get("_nome") or "Modelo sugerido pela Luna").strip()
        )
        documento.pop("_nome", None)
        documento_validado = self.validar_documento_conceitual(documento)
        return {
            "sucesso": True,
            "proposto": True,
            "nome": nome_sugerido[:120],
            "conteudo": documento_validado,
        }

    @staticmethod
    def _normalizar_doc_ia(objeto: dict) -> dict:
        entidades_brutas = (
            objeto.get("entidades") if isinstance(objeto.get("entidades"), list) else []
        )
        rels_brutos = (
            objeto.get("relacionamentos")
            if isinstance(objeto.get("relacionamentos"), list)
            else []
        )
        if not entidades_brutas:
            raise ErroInternoIAError(
                "O modelo gerado pela Luna veio sem entidades."
            )

        mapa_entidades: dict[str, str] = {}
        entidades: list[dict] = []
        ids_atributo: dict[str, str] = {}
        compostos: set[str] = set()

        def id_limpo(prefixo: str, indice: int) -> str:
            return f"{prefixo}{indice}"

        for indice, ent_bruta in enumerate(entidades_brutas[:MAX_ENTIDADES], 1):
            if not isinstance(ent_bruta, dict):
                continue
            id_antigo = str(ent_bruta.get("id") or id_limpo("e", indice))
            id_novo = id_limpo("e", len(mapa_entidades) + 1)
            if id_antigo in mapa_entidades:
                continue
            mapa_entidades[id_antigo] = id_novo
            nome = str(ent_bruta.get("nome") or "").strip()[:MAX_NOME]
            if not nome:
                continue
            tipo = (
                "fraca"
                if str(ent_bruta.get("tipo") or "").lower().startswith("fra")
                else "forte"
            )
            x_bruto = ent_bruta.get("x")
            y_bruto = ent_bruta.get("y")
            x = (
                int(x_bruto)
                if isinstance(x_bruto, (int, float)) and x_bruto >= 0
                else 80 + ((len(entidades) % 5) * 200)
            )
            y = (
                int(y_bruto)
                if isinstance(y_bruto, (int, float)) and y_bruto >= 0
                else 60 + ((len(entidades) // 5) * 220)
            )
            atributos: list[dict] = []
            compostos_locais: set[str] = set()
            attrs_brutos = (
                ent_bruta.get("atributos")
                if isinstance(ent_bruta.get("atributos"), list)
                else []
            )
            for a_indice, attr_bruto in enumerate(
                attrs_brutos[:MAX_ATRIBUTOS_ENTIDADE], 1
            ):
                if not isinstance(attr_bruto, dict):
                    continue
                id_a_antigo = str(attr_bruto.get("id") or id_limpo("a", a_indice))
                if id_a_antigo in ids_atributo:
                    continue
                id_a = id_limpo("a", len(ids_atributo) + 1)
                ids_atributo[id_a_antigo] = id_a
                anome = str(attr_bruto.get("nome") or "").strip()[:MAX_NOME]
                if not anome:
                    continue
                classe_bruta = str(attr_bruto.get("classe") or "").lower()
                classe = (
                    classe_bruta
                    if classe_bruta in CLASSES_ATRIBUTO
                    else "simples"
                )
                pai = attr_bruto.get("pai")
                pai_limpo: str | None = None
                if classe != "composto" and pai is not None:
                    pai_str = str(pai)
                    if pai_str in compostos:
                        pai_limpo = ids_atributo.get(pai_str, pai_str)
                    elif pai_str in compostos_locais:
                        pai_limpo = ids_atributo.get(pai_str, pai_str)
                if classe == "composto":
                    compostos_locais.add(id_a_antigo)
                    compostos.add(id_a)
                    pai_limpo = None
                atributos.append(
                    {"id": id_a, "nome": anome, "classe": classe, "pai": pai_limpo}
                )
            entidades.append(
                {
                    "id": id_novo,
                    "nome": nome,
                    "tipo": tipo,
                    "x": max(0, min(4000, x)),
                    "y": max(0, min(4000, y)),
                    "atributos": atributos,
                }
            )
            compostos.update(compostos_locais)

        relacionamentos: list[dict] = []
        ids_rel: set[str] = set()
        for r_indice, rel_bruto in enumerate(rels_brutos[:MAX_RELACIONAMENTOS], 1):
            if not isinstance(rel_bruto, dict):
                continue
            id_r = id_limpo("r", r_indice)
            if id_r in ids_rel:
                continue
            ids_rel.add(id_r)
            ea = mapa_entidades.get(str(rel_bruto.get("entidade_a") or ""))
            eb = mapa_entidades.get(str(rel_bruto.get("entidade_b") or ""))
            if ea is None or eb is None:
                continue
            nome = str(rel_bruto.get("nome") or "").strip()[:MAX_NOME] or "relaciona-se"
            card_a_bruto = str(rel_bruto.get("card_a") or "").strip().lower()
            card_b_bruto = str(rel_bruto.get("card_b") or "").strip().lower()
            card_a = (
                "1"
                if card_a_bruto in ("1", "1:1", "um", "one", "n1", "1:1 (um)")
                else "N"
            )
            card_b = (
                "1"
                if card_b_bruto in ("1", "1:1", "um", "one", "n1", "1:1 (um)")
                else "N"
            )
            atributos: list[dict] = []
            attrs_brutos = (
                rel_bruto.get("atributos")
                if isinstance(rel_bruto.get("atributos"), list)
                else []
            )
            for a_indice, attr_bruto in enumerate(
                attrs_brutos[:MAX_ATRIBUTOS_ENTIDADE], 1
            ):
                if not isinstance(attr_bruto, dict):
                    continue
                id_a_antigo = str(attr_bruto.get("id") or id_limpo("a", 1000 + r_indice * 20 + a_indice))
                if id_a_antigo in ids_atributo:
                    continue
                id_a = id_limpo("a", len(ids_atributo) + 1)
                ids_atributo[id_a_antigo] = id_a
                anome = str(attr_bruto.get("nome") or "").strip()[:MAX_NOME]
                if not anome:
                    continue
                classe_bruta = str(attr_bruto.get("classe") or "").lower()
                classe = (
                    classe_bruta
                    if classe_bruta in CLASSES_ATRIBUTO
                    else "simples"
                )
                atributos.append(
                    {
                        "id": id_a,
                        "nome": anome,
                        "classe": "simples" if classe == "composto" else classe,
                        "pai": None,
                    }
                )
            relacionamentos.append(
                {
                    "id": id_r,
                    "nome": nome,
                    "entidade_a": ea,
                    "entidade_b": eb,
                    "card_a": card_a,
                    "card_b": card_b,
                    "atributos": atributos,
                }
            )
        if not entidades:
            raise ErroInternoIAError(
                "A resposta da Luna não produziu entidades utilizáveis."
            )
        return {
            "_nome": str(objeto.get("nome") or objeto.get("_nome") or "").strip(),
            "entidades": entidades,
            "relacionamentos": relacionamentos,
        }

    def _extrair_json_modelo(self, texto: str) -> dict:
        if not texto:
            raise ErroInternoIAError(
                "A Luna não devolveu conteúdo para o modelo."
            )
        bruto = texto.strip()
        if bruto.startswith("```"):
            bruto = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", bruto).strip()
        inicio = bruto.find("{")
        fim = bruto.rfind("}")
        if inicio < 0 or fim <= inicio:
            raise ErroInternoIAError(
                "A resposta da Luna não contém um modelo JSON válido."
            )
        try:
            objeto = json.loads(bruto[inicio : fim + 1])
        except json.JSONDecodeError:
            raise ErroInternoIAError(
                "Não consegui interpretar o modelo gerado pela Luna. "
                "Tente novamente."
            ) from None
        if not isinstance(objeto, dict) or not objeto.get("entidades"):
            raise ErroInternoIAError(
                "O modelo gerado pela Luna veio sem entidades."
            )
        return self._normalizar_doc_ia(objeto)

def _criar_tabela_multivalorado_relacao(
    attr: dict,
    rel: dict,
    tabelas_por_entidade: dict,
    escolhas: dict,
    notas: list[str],
    novo_id,
    nome_tabela_unico,
    add_coluna,
) -> None:
    _ = escolhas.get(f"attr:{attr['id']}", "tabela_nova")
    ea = tabelas_por_entidade.get(rel["entidade_a"])
    eb = tabelas_por_entidade.get(rel["entidade_b"])
    if ea is None or eb is None:
        return
    nome_escolhido = escolhas.get(
        f"nome:attr:{attr['id']}", _snake(f"{rel['nome']} {attr['nome']}")
    )
    nova = {
        "id": novo_id("t"),
        "nome": nome_tabela_unico(_snake(nome_escolhido)),
        "colunas": [],
    }
    for entidade_id in (rel["entidade_a"], rel["entidade_b"]):
        tabela_ent = tabelas_por_entidade.get(entidade_id)
        if tabela_ent is None:
            continue
        for col_pk in _pk_de_tabela(tabela_ent):
            col = add_coluna(
                nova,
                col_pk["nome"],
                col_pk["tipo"],
                pk=True,
                fk_tabela=tabela_ent["nome"],
                fk_coluna=col_pk["nome"],
                nulo=False,
            )
            _ = col
    add_coluna(nova, _snake(attr["nome"]), "VARCHAR(120)", pk=True, nulo=False)
    tabelas_por_entidade.setdefault("__extras__", [])
    tabelas_por_entidade["__extras__"].append(nova)
    notas.append(
        f"Multivalorado '{attr['nome']}' do relacionamento '{rel['nome']}' → "
        f"tabela {nova['nome']}."
    )

def _pk_de_tabela(tabela: dict) -> list[dict]:
    return [c for c in tabela.get("colunas", []) if c.get("pk")]

def _tabela_associativa(
    rel: dict,
    ea: dict,
    eb: dict,
    attrs_normais: list[dict],
    tabelas_por_entidade: dict,
    novo_id,
    nome_tabela_unico,
    add_coluna,
    pk_duple: bool = True,
) -> dict:
    nova = {
        "id": novo_id("t"),
        "nome": nome_tabela_unico(_snake(rel["nome"])),
        "colunas": [],
    }
    for entidade in (ea, eb):
        tabela_ent = tabelas_por_entidade.get(entidade["id"])
        if tabela_ent is None:
            continue
        for col_pk in _pk_de_tabela(tabela_ent):
            add_coluna(
                nova,
                col_pk["nome"],
                col_pk["tipo"],
                pk=pk_duple,
                fk_tabela=tabela_ent["nome"],
                fk_coluna=col_pk["nome"],
                nulo=False,
            )
    for attr in attrs_normais:
        add_coluna(
            nova,
            _snake(attr["nome"]),
            _TIPO_POR_CLASSE.get(attr["classe"], "VARCHAR(120)"),
        )
    return nova
