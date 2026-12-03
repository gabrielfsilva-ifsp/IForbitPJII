import logging
import re
import uuid
from datetime import datetime
from io import BytesIO
from pathlib import Path

import bleach
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    ListFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

from api.configuracoes import CATALOGO_MODELOS_LUNA, MODELO_PADRAO_LUNA
from api.erros import AcessoNegadoError, ValidacaoError
from api.models.diario import EntradaDiario
from api.repositories.diario_repo import DiarioRepo
from api.services.corretor_servico import verificar_ortografia
from api.services.limites_ia_servico import LimitesIAServico
from api.services.luna_ferramentas import load_skill
from api.services.luna_servico import LunaServico
from api.services.projeto_servico import ProjetoServico
from api.services.uso_ia_servico import UsoIAServico
from api.utils.excecoes import ErroInternoIAError, ProjetoNotFoundError

logger = logging.getLogger(__name__)

TIPO_USO_DIARIO_ESCRITA = "diario_escrita"

NOME_RECURSO_DIARIO_ESCRITA = "escritas no diário"

TIPO_USO_DIARIO_AVALIACAO = "diario_avaliacao"

NOME_RECURSO_DIARIO_AVALIACAO = "avaliações do diário"

_TAGS_SEGURAS = [
    "p", "br", "strong", "b", "em", "i", "u", "s",
    "ul", "ol", "li", "blockquote", "code", "pre", "a",
    "h1", "h2", "h3", "h4",
]

_ATRIBUTOS_SEGUROS = {
    "a": ["href", "title", "rel"],
    "*": ["class"],
}

_ATIVOS_DIR = Path(__file__).resolve().parent.parent / "assets"
_ASSETS_PDF = _ATIVOS_DIR / "pdf"
_FONTES_DIR = _ATIVOS_DIR / "fontes"

_BANNER_PDF = _ASSETS_PDF / "bannerpdf.jpg"

_TAGS_PDF = _TAGS_SEGURAS


def _registrar_fontes_dejavu() -> None:
    fonte_regular = _FONTES_DIR / "DejaVuSans.ttf"
    fonte_bold = _FONTES_DIR / "DejaVuSans-Bold.ttf"
    if fonte_regular.exists():
        pdfmetrics.registerFont(TTFont("DejaVu", str(fonte_regular)))
    if fonte_bold.exists():
        pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(fonte_bold)))


_registrar_fontes_dejavu()


def _sanitizar_html(texto_html: str) -> str:
    return bleach.clean(
        texto_html or "",
        tags=_TAGS_SEGURAS,
        attributes=_ATRIBUTOS_SEGUROS,
        strip=True,
    )


_TAG_TO_FONT = {
    "strong": "DejaVu-Bold",
    "b": "DejaVu-Bold",
    "em": "DejaVu-BoldOblique",
    "i": "DejaVu-BoldOblique",
    "u": None,
    "s": None,
    "code": "DejaVu",
    "pre": "DejaVu",
}


def _escape_texto(texto: str) -> str:
    return (
        texto.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


class _No:
    def __init__(self, tag: str | None, attrs: dict | None = None):
        self.tag = tag
        self.attrs = attrs or {}
        self.filhos: list["_No | str"] = []

    def adicionar(self, item: "_No | str") -> None:
        self.filhos.append(item)


class _ParserHTML:
    _BLOCO = {"p", "br", "ul", "ol", "li", "blockquote", "pre", "h1", "h2", "h3", "h4"}

    def __init__(self) -> None:
        self.raiz = _No(None)
        self.pilha: list[_No] = [self.raiz]

    def alimentar(self, html: str) -> None:
        from html.parser import HTMLParser

        class _P(HTMLParser):
            def __init__(self, externo: "_ParserHTML"):
                super().__init__(convert_charrefs=True)
                self.e = externo

            def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]):
                if tag not in _TAGS_SEGURAS:
                    return
                no = _No(tag, dict(attrs))
                self.e.pilha[-1].adicionar(no)
                if tag in self.e._BLOCO and tag != "li":
                    pass
                self.e.pilha.append(no)

            def handle_endtag(self, tag: str):
                if tag not in _TAGS_SEGURAS:
                    return

                while self.e.pilha and self.e.pilha[-1].tag != tag:
                    self.e.pilha.pop()
                if self.e.pilha and self.e.pilha[-1].tag == tag:
                    self.e.pilha.pop()

            def handle_data(self, data: str):
                if data.strip() or data == " ":
                    self.e.pilha[-1].adicionar(data)

        _P(self).feed(html)


def _no_para_markup(no: _No) -> str:
    partes: list[str] = []
    for filho in no.filhos:
        if isinstance(filho, str):
            partes.append(_escape_texto(filho))
        else:
            tag = filho.tag
            if tag == "br":
                partes.append("<br/>")
            elif tag in ("strong", "b"):
                partes.append(f"<b>{_no_para_markup(filho)}</b>")
            elif tag in ("em", "i"):
                partes.append(f"<i>{_no_para_markup(filho)}</i>")
            elif tag == "u":
                partes.append(f"<u>{_no_para_markup(filho)}</u>")
            elif tag == "s":
                partes.append(f"<strike>{_no_para_markup(filho)}</strike>")
            elif tag == "code":
                partes.append(
                    f'<font face="DejaVu">{_no_para_markup(filho)}</font>'
                )
            elif tag == "a":
                href = filho.attrs.get("href", "")
                partes.append(
                    f'<a href="{_escape_texto(href)}">{_no_para_markup(filho)}</a>'
                )
            elif tag in ("h1", "h2", "h3", "h4"):
                partes.append(f"<b>{_no_para_markup(filho)}</b>")
            elif tag == "blockquote":
                partes.append(f"<i>{_no_para_markup(filho)}</i>")
            elif tag == "pre":
                partes.append(
                    f'<font face="DejaVu">{_no_para_markup(filho)}</font>'
                )
            elif tag in ("ul", "ol", "li", "p"):
                partes.append(_no_para_markup(filho))
            else:
                partes.append(_no_para_markup(filho))
    return "".join(partes)


def _li_para_item(no_li: _No, estilo: ParagraphStyle, ordem: int | None) -> Paragraph:
    conteudo = _no_para_markup(no_li)
    if not conteudo.strip():
        conteudo = "&nbsp;"
    if ordem is not None:
        conteudo = f"{ordem}. {conteudo}"
    else:
        conteudo = f"&bull; {conteudo}"
    return Paragraph(conteudo, estilo)


def converter_html_para_flowables(
    html: str,
    estilo_corpo: ParagraphStyle,
    estilo_lista: ParagraphStyle,
) -> list:
    if not html or not html.strip():
        return [Spacer(1, 6)]

    parser = _ParserHTML()
    parser.alimentar(html)

    flowables: list = []
    lista_itens: list[Paragraph] = []
    lista_ordenada: bool | None = None
    contador_ol = 0

    def _flush_lista():
        nonlocal lista_itens, lista_ordenada, contador_ol
        if lista_itens:
            tipo = "1" if lista_ordenada else "bullet"
            lista = ListFlowable(
                lista_itens,
                bulletType=tipo,
                start=contador_ol + 1 if lista_ordenada else None,
                bulletFontName="DejaVu",
                bulletFontSize=8,
            )
            flowables.append(lista)
            flowables.append(Spacer(1, 6))
            lista_itens = []
            lista_ordenada = None
            contador_ol = 0

    for no in parser.raiz.filhos:
        if isinstance(no, str):
            texto = no.strip()
            if texto:
                _flush_lista()
                flowables.append(Paragraph(texto, estilo_corpo))
                flowables.append(Spacer(1, 6))
            continue

        tag = no.tag
        if tag == "p":
            _flush_lista()
            conteudo = _no_para_markup(no) or "&nbsp;"
            flowables.append(Paragraph(conteudo, estilo_corpo))
            flowables.append(Spacer(1, 6))
        elif tag == "br":
            _flush_lista()
            flowables.append(Spacer(1, 4))
        elif tag == "ul":
            _flush_lista()
            lista_ordenada = False
            contador_ol = 0
            for filho in no.filhos:
                if isinstance(filho, _No) and filho.tag == "li":
                    lista_itens.append(_li_para_item(filho, estilo_lista, None))
            _flush_lista()
        elif tag == "ol":
            _flush_lista()
            lista_ordenada = True
            contador_ol = 1
            for filho in no.filhos:
                if isinstance(filho, _No) and filho.tag == "li":
                    lista_itens.append(_li_para_item(filho, estilo_lista, contador_ol))
                    contador_ol += 1
            _flush_lista()
        elif tag == "blockquote":
            _flush_lista()
            estilo_bq = ParagraphStyle(
                "BQ", parent=estilo_corpo, leftIndent=14, spaceBefore=4, spaceAfter=8
            )
            conteudo = _no_para_markup(no) or "&nbsp;"
            flowables.append(Paragraph(conteudo, estilo_bq))
            flowables.append(Spacer(1, 6))
        elif tag == "pre":
            _flush_lista()
            estilo_pre = ParagraphStyle(
                "PRE", parent=estilo_corpo, fontName="DejaVu", fontSize=8,
                leftIndent=10, spaceBefore=4, spaceAfter=8,
            )
            conteudo = _no_para_markup(no) or "&nbsp;"
            flowables.append(Paragraph(conteudo, estilo_pre))
            flowables.append(Spacer(1, 6))
        elif tag in ("h1", "h2", "h3", "h4"):
            _flush_lista()
            estilo_h = ParagraphStyle(
                "H", parent=estilo_corpo, fontName="DejaVu-Bold",
                fontSize=12, spaceBefore=8, spaceAfter=4,
            )
            conteudo = _no_para_markup(no) or "&nbsp;"
            flowables.append(Paragraph(conteudo, estilo_h))
            flowables.append(Spacer(1, 4))
        elif tag == "li":
            _flush_lista()
            lista_itens.append(_li_para_item(no, estilo_lista, None))
            _flush_lista()
        else:
            _flush_lista()
            conteudo = _no_para_markup(no) or "&nbsp;"
            flowables.append(Paragraph(conteudo, estilo_corpo))
            flowables.append(Spacer(1, 6))

    _flush_lista()
    return flowables


def _agrupar_entradas_por_dia(entradas: list[dict]) -> list[tuple[str, list[dict]]]:
    grupos: dict[str, list[dict]] = {}
    ordem: list[str] = []
    for entrada in entradas:
        data_str = entrada.get("data")
        if not data_str:
            continue
        if data_str not in grupos:
            grupos[data_str] = []
            ordem.append(data_str)
        grupos[data_str].append(entrada)
    return [(d, grupos[d]) for d in ordem]


class DiarioServico:
    def __init__(
        self,
        diario_repo: DiarioRepo | None = None,
        projeto_servico: ProjetoServico | None = None,
        limites_ia: LimitesIAServico | None = None,
        uso_ia: UsoIAServico | None = None,
        luna_servico: LunaServico | None = None,
    ) -> None:
        self._diario_repo = diario_repo or DiarioRepo()
        self._projeto_servico = projeto_servico or ProjetoServico()
        self._limites_ia = limites_ia or LimitesIAServico()
        self._uso_ia = uso_ia or UsoIAServico()
        self._luna_servico = luna_servico or LunaServico(UsoIAServico())

    @staticmethod
    def _para_uuid(valor: str | uuid.UUID) -> uuid.UUID:
        try:
            if isinstance(valor, uuid.UUID):
                return valor
            return uuid.UUID(str(valor))
        except ValueError as err:
            raise ProjetoNotFoundError() from err

    def _garantir_membro_projeto(self, usuario_id: str, projeto_id: str) -> None:
        try:
            self._projeto_servico.obter_projeto(usuario_id, projeto_id)
        except ProjetoNotFoundError:
            raise
        except AcessoNegadoError:
            raise

    def criar_entrada(
        self,
        usuario_id: str,
        projeto_id: str,
        data,
        titulo: str,
        texto_html: str,
    ) -> dict:
        uid = self._para_uuid(usuario_id)
        pid = self._para_uuid(projeto_id)

        self._garantir_membro_projeto(uid, pid)

        titulo_limpo = (titulo or "").strip()
        if not titulo_limpo:
            raise ValidacaoError("O título da entrada não pode ficar vazio.")

        texto_sanitizado = _sanitizar_html(texto_html)

        entrada = self._diario_repo.criar_entrada(
            usuario_id=uid,
            projeto_id=pid,
            data=data,
            titulo=titulo_limpo,
            texto_html=texto_sanitizado,
        )
        return {
            "sucesso": True,
            "entrada": self._para_dict(entrada),
        }

    def listar_entradas(
        self,
        usuario_id: str,
        projeto_id: str,
        limite: int = 30,
        cursor=None,
    ) -> dict:
        uid = self._para_uuid(usuario_id)
        pid = self._para_uuid(projeto_id)

        self._garantir_membro_projeto(uid, pid)

        entradas = self._diario_repo.listar_entradas(
            projeto_id=pid,
            usuario_id=uid,
            limite=limite,
            cursor=cursor,
        )
        proximo_cursor = None
        if len(entradas) == limite:
            ultimo = entradas[-1]
            proximo_cursor = self._cursor_opaco(ultimo.criado_em, ultimo.id)
        return {
            "entradas": [self._para_dict(e) for e in entradas],
            "proximo_cursor": proximo_cursor,
        }

    def listar_entradas_para_pdf(
        self,
        usuario_id: str,
        projeto_id: str,
    ) -> list[dict]:
        uid = self._para_uuid(usuario_id)
        pid = self._para_uuid(projeto_id)

        self._garantir_membro_projeto(uid, pid)

        entradas = self._diario_repo.listar_entradas(
            projeto_id=pid,
            usuario_id=uid,
            limite=1000,
        )

        entradas.reverse()
        return [self._para_dict(e) for e in entradas]

    def gerar_pdf(self, projeto_id: str, usuario_id: str) -> bytes:
        uid = self._para_uuid(usuario_id)
        pid = self._para_uuid(projeto_id)

        self._garantir_membro_projeto(uid, pid)

        projeto = self._projeto_servico.obter_projeto(uid, pid)
        nome_projeto = (
            (projeto or {}).get("projeto") or {}
        ).get("nome") or "Projeto"

        entradas = self.listar_entradas_para_pdf(uid, pid)
        grupos_por_dia = _agrupar_entradas_por_dia(entradas)

        buffer = BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=2.0 * cm,
            leftMargin=2.0 * cm,
            topMargin=3.6 * cm,
            bottomMargin=2.0 * cm,
            title=f"Diário de Bordo — {nome_projeto}",
            author=usuario_id,
        )

        estilos_base = ParagraphStyle(
            "BaseDiario",
            fontName="DejaVu",
            fontSize=9.5,
            leading=13,
            textColor=colors.black,
            spaceAfter=4,
        )
        estilo_data = ParagraphStyle(
            "DataCabecalho",
            parent=estilos_base,
            fontName="DejaVu-Bold",
            fontSize=10,
            textColor=colors.HexColor("#1a1a2e"),
            spaceBefore=10,
            spaceAfter=6,
        )
        estilo_titulo_entrada = ParagraphStyle(
            "TituloEntrada",
            parent=estilos_base,
            fontName="DejaVu-Bold",
            fontSize=11,
            textColor=colors.black,
            spaceBefore=6,
            spaceAfter=2,
        )
        estilo_meta = ParagraphStyle(
            "MetaEntrada",
            parent=estilos_base,
            fontSize=8,
            leading=10,
            textColor=colors.HexColor("#555555"),
            spaceAfter=4,
        )
        estilo_corpo = ParagraphStyle(
            "CorpoEntrada",
            parent=estilos_base,
            fontSize=9.5,
            leading=13,
            spaceAfter=6,
        )
        estilo_lista = ParagraphStyle(
            "ListaEntrada",
            parent=estilos_base,
            fontSize=9.5,
            leading=13,
            leftIndent=14,
            spaceAfter=2,
        )

        titulo_ref = [nome_projeto]

        def _desenhar_banner(canvas, _documento):
            canvas.saveState()
            if _BANNER_PDF.exists():
                canvas.drawImage(
                    str(_BANNER_PDF),
                    0,
                    A4[1] - 3.2 * cm,
                    width=A4[0],
                    height=3.2 * cm,
                    preserveAspectRatio=True,
                    anchor="n",
                )
            canvas.restoreState()

        def _cabecalho_primeira_pagina(canvas, _documento):
            _desenhar_banner(canvas, _documento)
            canvas.saveState()
            canvas.setFont("DejaVu-Bold", 16)
            canvas.setFillColor(colors.HexColor("#1a1a2e"))
            canvas.drawCentredString(
                A4[0] / 2.0,
                A4[1] - 4.2 * cm,
                f"Diário de Bordo — {titulo_ref[0]}",
            )
            canvas.setFont("DejaVu", 9)
            canvas.setFillColor(colors.HexColor("#555555"))
            canvas.drawCentredString(
                A4[0] / 2.0,
                A4[1] - 4.8 * cm,
                "IFSP Bragança Paulista — Feira BraganTec",
            )
            canvas.restoreState()

        def _cabecalho_paginas_seguintes(canvas, _documento):
            _desenhar_banner(canvas, _documento)

        elementos: list = []

        if not grupos_por_dia:
            elementos.append(
                Paragraph(
                    "Nenhuma entrada registrada no diário deste projeto.",
                    estilo_corpo,
                )
            )
        else:
            for data_str, entradas_dia in grupos_por_dia:
                try:
                    data_obj = datetime.strptime(data_str, "%Y-%m-%d").date()
                    data_label = data_obj.strftime("%d/%m/%Y")
                except (ValueError, TypeError):
                    data_label = data_str
                elementos.append(
                    Paragraph(f"Data: {data_label}", estilo_data)
                )

                for entrada in entradas_dia:
                    titulo = entrada.get("titulo") or "sem título"
                    autor = entrada.get("autor_id", "")[:8]
                    criado_em = entrada.get("criado_em") or ""
                    elementos.append(
                        Paragraph(titulo, estilo_titulo_entrada)
                    )
                    elementos.append(
                        Paragraph(
                            f"por {autor} · {criado_em[:16]}",
                            estilo_meta,
                        )
                    )
                    texto_html = entrada.get("texto_html") or ""
                    flowables_entrada = converter_html_para_flowables(
                        texto_html, estilo_corpo, estilo_lista
                    )
                    elementos.extend(flowables_entrada)
                    elementos.append(Spacer(1, 8))

        doc.build(
            elementos,
            onFirstPage=_cabecalho_primeira_pagina,
            onLaterPages=_cabecalho_paginas_seguintes,
        )

        pdf_bytes = buffer.getvalue()
        buffer.close()
        return pdf_bytes

    def atualizar_entrada(
        self,
        usuario_id: str,
        entrada_id: str,
        data=None,
        titulo: str | None = None,
        texto_html: str | None = None,
    ) -> dict:
        uid = self._para_uuid(usuario_id)
        eid = self._para_uuid(entrada_id)

        if titulo is not None:
            titulo_limpo = titulo.strip()
            if not titulo_limpo:
                raise ValidacaoError("O título da entrada não pode ficar vazio.")
            titulo = titulo_limpo

        texto_sanitizado = None
        if texto_html is not None:
            texto_sanitizado = _sanitizar_html(texto_html)

        atualizou = self._diario_repo.atualizar_entrada(
            usuario_id=uid,
            entrada_id=eid,
            data=data,
            titulo=titulo,
            texto_html=texto_sanitizado,
        )
        if not atualizou:
            raise ProjetoNotFoundError(
                "Entrada não encontrada ou não é sua."
            )
        return {"sucesso": True}

    def deletar_entrada(self, usuario_id: str, entrada_id: str) -> dict:
        uid = self._para_uuid(usuario_id)
        eid = self._para_uuid(entrada_id)

        removeu = self._diario_repo.deletar_entrada(usuario_id=uid, entrada_id=eid)
        if not removeu:
            raise ProjetoNotFoundError(
                "Entrada não encontrada ou não é sua."
            )
        return {"sucesso": True}

    def escrever_entrada_ia(
        self,
        usuario_id: str,
        projeto_id: str,
        resumo: str,
        modelo: str | None = None,
        nivel: str | None = None,
    ) -> dict:
        uid = self._para_uuid(usuario_id)
        pid = self._para_uuid(projeto_id)

        self._garantir_membro_projeto(uid, pid)

        resumo_limpo = (resumo or "").strip()
        if not resumo_limpo:
            raise ValidacaoError("Informe o resumo para a entrada do diário.")

        self._limites_ia.verificar(
            str(uid), TIPO_USO_DIARIO_ESCRITA, NOME_RECURSO_DIARIO_ESCRITA
        )

        mensagem = self._montar_mensagem_entrada_diario(resumo_limpo)
        modelo_escolhido = modelo or MODELO_PADRAO_LUNA

        conteudo = self._gerar_texto_ia(
            mensagem,
            modelo_escolhido,
            nivel=nivel,
            system_override=load_skill("diario-bordo", "escrita.md"),
        )

        self._uso_ia.registrar_uso(str(uid), TIPO_USO_DIARIO_ESCRITA)

        return {
            "sucesso": True,
            "conteudo": conteudo,
            "proposto": True,
        }

    def gravar_entrada_ia_aprovada(
        self,
        usuario_id: str,
        projeto_id: str,
        data,
        titulo: str,
        texto_html: str,
    ) -> dict:
        uid = self._para_uuid(usuario_id)
        pid = self._para_uuid(projeto_id)

        self._garantir_membro_projeto(uid, pid)

        titulo_limpo = (titulo or "").strip()
        if not titulo_limpo:
            raise ValidacaoError("O título da entrada não pode ficar vazio.")

        texto_sanitizado = _sanitizar_html(texto_html)

        if isinstance(data, str):
            from datetime import date as _date

            data = _date.fromisoformat(data)

        entrada = self._diario_repo.criar_entrada(
            usuario_id=uid,
            projeto_id=pid,
            data=data,
            titulo=titulo_limpo,
            texto_html=texto_sanitizado,
        )
        return {
            "sucesso": True,
            "entrada": self._para_dict(entrada),
        }

    def avaliar_diario(
        self,
        usuario_id: str,
        projeto_id: str,
        modelo: str | None = None,
        nivel: str | None = None,
    ) -> dict:
        uid = self._para_uuid(usuario_id)
        pid = self._para_uuid(projeto_id)

        self._garantir_membro_projeto(uid, pid)

        self._limites_ia.verificar(
            str(uid), TIPO_USO_DIARIO_AVALIACAO, NOME_RECURSO_DIARIO_AVALIACAO
        )

        modelo_escolhido = modelo or MODELO_PADRAO_LUNA
        entrada_modelo = CATALOGO_MODELOS_LUNA.get(modelo_escolhido)
        if not entrada_modelo:
            raise ErroInternoIAError(
                f"Modelo '{modelo_escolhido}' não está no catálogo."
            )

        entradas = self._diario_repo.listar_entradas(
            projeto_id=pid, usuario_id=uid, limite=1000
        )
        entradas.reverse()
        entradas_dict = [self._para_dict(e) for e in entradas]

        mensagem = self._montar_mensagem_avaliacao(entradas_dict)
        instrucoes = "\n\n".join(
            (
                load_skill("diario-bordo", "avaliacao.md"),
                load_skill("regras-da-bragantec"),
            )
        )

        conteudo = self._gerar_texto_ia(
            mensagem,
            modelo_escolhido,
            nivel=nivel,
            system_override=instrucoes,
        )

        self._uso_ia.registrar_uso(str(uid), TIPO_USO_DIARIO_AVALIACAO)

        avaliacao = self._diario_repo.criar_avaliacao(
            usuario_id=uid,
            projeto_id=pid,
            modelo=modelo_escolhido,
            conteudo=conteudo,
        )

        return {
            "sucesso": True,
            "modelo": modelo_escolhido,
            "conteudo": conteudo,
            "persistido": True,
            "id": str(avaliacao.id),
        }

    def _gerar_texto_ia(
        self,
        mensagem: str,
        modelo: str,
        nivel: str | None = None,
        system_override: str = "",
    ) -> str:
        adapter = self._luna_servico.resolve_adapter(
            modelo, CATALOGO_MODELOS_LUNA.get(modelo)
        )
        partes: list[str] = []
        for evento in adapter.stream(
            mensagem=mensagem,
            historico=[],
            thinking_level=nivel,
            nome_usuario="",
            system_override=system_override,
        ):
            if evento.get("tipo") == "texto":
                partes.append(evento.get("conteudo") or "")
        texto = "".join(partes).strip()
        if not texto:
            raise ErroInternoIAError(
                "O modelo não devolveu conteúdo para o diário."
            )
        return texto

    @staticmethod
    def _montar_mensagem_entrada_diario(resumo: str) -> str:
        return f'Resumo do que aconteceu no projeto:\n"{resumo}"'

    @staticmethod
    def _montar_mensagem_avaliacao(entradas: list[dict]) -> str:
        linhas: list[str] = []
        for e in entradas:
            data = e.get("data") or "data não informada"
            titulo = e.get("titulo") or "sem título"
            texto = (e.get("texto_html") or "").strip()

            texto_plano = re.sub(r"<[^>]+>", " ", texto)
            texto_plano = " ".join(texto_plano.split())
            linhas.append(f"- [{data}] {titulo}: {texto_plano[:500]}")

        entradas_texto = "\n".join(linhas) if linhas else "(sem entradas ainda)"
        return f"Entradas do diário em ordem cronológica:\n\n{entradas_texto}"

    def corrigir_texto(self, texto: str) -> list[dict]:
        return verificar_ortografia(texto)

    @staticmethod
    def _para_dict(entrada: EntradaDiario) -> dict:
        return {
            "id": str(entrada.id),
            "projeto_id": str(entrada.projeto_id),
            "autor_id": str(entrada.autor_id),
            "data": entrada.data.isoformat() if entrada.data else None,
            "titulo": entrada.titulo,
            "texto_html": entrada.texto_html,
            "criado_em": (
                entrada.criado_em.isoformat()
                if entrada.criado_em is not None
                else None
            ),
            "atualizado_em": (
                entrada.atualizado_em.isoformat()
                if entrada.atualizado_em is not None
                else None
            ),
        }

    @staticmethod
    def _cursor_opaco(criado_em, entrada_id) -> str | None:
        if criado_em is None or entrada_id is None:
            return None
        cru = f"{criado_em.isoformat()}|{entrada_id}"
        import base64

        return base64.urlsafe_b64encode(cru.encode("utf-8")).decode("ascii")
