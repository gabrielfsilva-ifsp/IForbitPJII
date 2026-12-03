import html
import io
import json
import re
import uuid
from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

try:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Inches, Pt, RGBColor
except ImportError:
    Document = None

from api.erros import ValidacaoError
from api.repositories import ParticipanteRepo, PerfilRepo, ProjetoRepo
from api.services.projeto_servico import ProjetoServico
from api.utils.criptografia import gerar_hmac, verificar_hmac
from api.utils.excecoes import (
    AcessoNegadoError,
    NomeProjetoDuplicadoError,
    ProjetoNotFoundError,
)

_ATIVOS_DIR = Path(__file__).resolve().parent.parent / "assets"


class ExportacaoServico:
    _ASSETS_DIR = _ATIVOS_DIR / "pdf"

    @staticmethod
    def _para_uuid(valor: str | uuid.UUID) -> uuid.UUID:
        try:
            return uuid.UUID(str(valor))
        except ValueError as err:
            raise ProjetoNotFoundError() from err

    @staticmethod
    def limpar_html_para_texto(texto):
        if not texto:
            return ""
        texto = str(texto)

        texto = re.sub(r'(?i)<br\s*/?>', '\n', texto)

        texto = re.sub(r'(?i)<li>', '\n- ', texto)

        texto = re.sub(r'(?i)</p>', '\n\n', texto)

        texto = re.sub(r'<[^>]+>', '', texto)

        texto = re.sub(r'\n{3,}', '\n\n', texto)
        return texto.strip()

    def __init__(self):
        self._projeto_repo = ProjetoRepo()
        self._participante_repo = ParticipanteRepo()
        self._perfil_repo = PerfilRepo()

        self._projeto_servico = ProjetoServico()

    def gerar_pdf(self, projeto_id: str, usuario_id: str) -> bytes:
        return self._gerar_pdf_internal(projeto_id, usuario_id)

    def _gerar_pdf_internal(self, projeto_id: str, usuario_id: str) -> bytes:
        projeto = self._projeto_repo.buscar_por_id(
            self._para_uuid(projeto_id)
        )
        if not projeto:
            raise ProjetoNotFoundError()

        buffer = io.BytesIO()

        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=2.0 * cm,
            leftMargin=2.0 * cm,
            topMargin=2.6 * cm,
            bottomMargin=2.0 * cm
        )

        estilos = getSampleStyleSheet()
        estilo_corpo = ParagraphStyle("Corpo", parent=estilos["Normal"], fontSize=10, leading=14, textColor=colors.black, wordWrap='CJK', splitLongWords=True)
        estilo_titulo_caixa = ParagraphStyle("T_BOX", parent=estilos["Normal"], fontSize=10, fontName="Helvetica-Bold", spaceAfter=4, textTransform='uppercase', textColor=colors.black, splitLongWords=True)
        estilo_titulo_grande = ParagraphStyle("T_BIG", parent=estilos["Normal"], fontSize=14, fontName="Helvetica-Bold", alignment=1, spaceAfter=12, textTransform='uppercase', textColor=colors.black, splitLongWords=True)
        estilo_plano_info = ParagraphStyle("P_INFO", parent=estilos["Normal"], fontSize=8, alignment=1, spaceAfter=20, fontName="Helvetica-Bold", textColor=colors.red, splitLongWords=True)
        estilo_pequeno = ParagraphStyle("T_SMALL", parent=estilos["Normal"], fontSize=8, leading=10, textColor=colors.black, textTransform='uppercase', splitLongWords=True)
        estilo_termo = ParagraphStyle("T_TERMO", parent=estilos["Normal"], fontSize=8, alignment=4, leading=11, textColor=colors.black, fontName="Helvetica-Bold", textTransform='uppercase', splitLongWords=True)

        def cabecalho(canvas, document):
            canvas.saveState()
            caminho_banner = self._ASSETS_DIR / "bannerpdf.jpg"
            if caminho_banner.exists():
                canvas.drawImage(str(caminho_banner), 0, A4[1] - 3.2*cm, width=A4[0], height=3.2*cm, preserveAspectRatio=True, anchor='n')
            canvas.restoreState()

        def criar_tabela_caixa(titulo, conteudo, width=17*cm, estilo=estilo_corpo):
            titulo_str = str(titulo) if titulo is not None else ""
            elementos_caixa = [Paragraph(f"<b>{html.escape(titulo_str)}:</b>", estilo_titulo_caixa), Spacer(1, 4)]

            if isinstance(conteudo, list):
                if not conteudo:
                    elementos_caixa.append(Paragraph("&nbsp;", estilo))
                for item in conteudo:
                    if isinstance(item, str):
                        item = self.limpar_html_para_texto(item)
                        safe_val = html.escape(item).replace('\n', '<br/>')
                        if not safe_val.strip():
                            safe_val = "&nbsp;"
                        elementos_caixa.append(Paragraph(safe_val, estilo))
                    elif item is None:
                        elementos_caixa.append(Paragraph("&nbsp;", estilo))
                    else:
                        elementos_caixa.append(item)
            elif isinstance(conteudo, str):
                conteudo = self.limpar_html_para_texto(conteudo)
                safe_str = html.escape(conteudo).replace('\n', '<br/>')
                if not safe_str.strip():
                    safe_str = "&nbsp;"
                elementos_caixa.append(Paragraph(safe_str, estilo))
            elif conteudo is None:
                elementos_caixa.append(Paragraph("&nbsp;", estilo))
            else:
                elementos_caixa.append(conteudo)

            t = Table([[elementos_caixa]], colWidths=[width])

            t.setStyle(TableStyle([
                ('BOX', (0,0), (-1,-1), 1, colors.black),
                ('VALIGN', (0,0), (-1,-1), 'TOP'),
                ('PADDING', (0,0), (-1,-1), 6),
                ('BOTTOMPADDING', (0,0), (-1,-1), 6)
            ]))
            return t

        elementos = []

        val = projeto.nome
        elementos.append(criar_tabela_caixa("TÍTULO DO PROJETO", val if val else ""))
        elementos.append(Spacer(1, 10))

        categorias = [
            "Ciências da Natureza e Exatas",
            "Informática",
            "Ciências Humanas e Linguagens",
            "Engenharias"
        ]
        projeto_cat = str(projeto.categoria) if projeto.categoria else ""
        cat_items = []
        for c in categorias:
            x_mark = "x" if c.lower() in projeto_cat.lower() else " "
            cat_items.append(f"( {x_mark} ) {c}")

        elementos.append(criar_tabela_caixa("CATEGORIA (MARCAR APENAS UMA)", cat_items, estilo=ParagraphStyle("CorpoPreto", parent=estilos["Normal"], fontSize=10, leading=14, textColor=colors.black)))
        elementos.append(Spacer(1, 10))

        val = projeto.resumo
        elementos.append(criar_tabela_caixa("RESUMO", val if val else ""))
        elementos.append(Spacer(1, 10))

        val = projeto.palavras_chave
        if isinstance(val, list):
            val = ", ".join(val)
        elementos.append(criar_tabela_caixa("PALAVRAS-CHAVE", val if val else ""))
        elementos.append(Spacer(1, 20))

        elementos.append(Paragraph("<u>PLANO DE PESQUISA</u>", estilo_titulo_grande))
        msg_plano = "O PLANO DE PESQUISA É O PLANEJAMENTO INICIAL DO QUE SERÁ EXECUTADO EM SUA PESQUISA. DEVE CONTER O OBJETIVO OU HIPÓTESE DA PESQUISA E OS MÉTODOS QUE SERÃO UTILIZADOS PARA SE ALCANÇAR ESSES OBJETIVOS."
        elementos.append(Paragraph(msg_plano, estilo_plano_info))

        val = projeto.introducao
        elementos.append(criar_tabela_caixa("INTRODUÇÃO", val if val else ""))
        elementos.append(Spacer(1, 10))

        objetivos_conteudo = []
        obj_geral = projeto.objetivo_geral
        if obj_geral:
            objetivos_conteudo.append(f"<b>Objetivo Geral:</b> {html.escape(str(obj_geral))}")
            objetivos_conteudo.append(Spacer(1, 4))

        obj_esp = projeto.objetivos_especificos or []
        if obj_esp:
            objetivos_conteudo.append("<b>Objetivos Específicos:</b>")
            for i, obj in enumerate(obj_esp, 1):
                if obj is not None:
                    objetivos_conteudo.append(f"{i}. {html.escape(str(obj))}")

        if not objetivos_conteudo:
            objetivos_conteudo = ""

        elementos.append(criar_tabela_caixa("OBJETIVOS", objetivos_conteudo))
        elementos.append(Spacer(1, 10))

        val = projeto.metodologia
        elementos.append(criar_tabela_caixa("METODOLOGIA", val if val else ""))
        elementos.append(Spacer(1, 10))

        cronograma = projeto.cronograma or {}
        meses_cabecalho = ["Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov"]
        dados_tabela_crono = [["Etapa\nDefinição do tema"] + meses_cabecalho]

        if isinstance(cronograma, dict) and "atividades" in cronograma:
            for atv in cronograma["atividades"]:
                if isinstance(atv, dict):
                    fase = html.escape(str(atv.get("fase", atv.get("nome", ""))))
                    row = [Paragraph(fase, ParagraphStyle("P_T", parent=estilos["Normal"], fontSize=8, leading=10, wordWrap='CJK', splitLongWords=True))]
                    meses_atv = atv.get("meses", [])
                    for m in range(3, 12):
                        if isinstance(meses_atv, list) and (m in meses_atv or str(m) in meses_atv):
                            row.append("x")
                        else:
                            row.append("")
                    dados_tabela_crono.append(row)
        else:
            dados_tabela_crono.append([Paragraph("Ver dados no sistema online", ParagraphStyle("P_T", parent=estilos["Normal"], fontSize=8, wordWrap='CJK', splitLongWords=True)), "", "", "", "", "", "", "", "", ""])

        t_crono = Table(dados_tabela_crono, colWidths=[5.3*cm] + [1.2*cm]*9)
        t_crono.setStyle(TableStyle([
            ('GRID', (0,0), (-1,-1), 0.5, colors.black),
            ('ALIGN', (1,0), (-1,-1), 'CENTER'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('FONTSIZE', (0,0), (-1,-1), 8)
        ]))

        elementos.append(criar_tabela_caixa("CRONOGRAMA", t_crono))
        elementos.append(Spacer(1, 10))

        val = projeto.resultados_esperados
        elementos.append(criar_tabela_caixa("RESULTADOS ESPERADOS", val if val else ""))
        elementos.append(Spacer(1, 10))

        refs = projeto.referencias_bibliograficas
        elementos.append(criar_tabela_caixa("REFERÊNCIAS BIBLIOGRÁFICAS", refs if refs else ""))
        elementos.append(Spacer(1, 20))

        elementos.append(Paragraph("<u>CONTINUAÇÃO DE PROJETO ANTERIOR</u>", estilo_titulo_grande))
        elementos.append(Spacer(1, 10))

        elementos.append(criar_tabela_caixa("TÍTULO DO PROJETO DE PESQUISA ANTERIOR", ""))
        elementos.append(Spacer(1, 10))
        elementos.append(criar_tabela_caixa("RESUMO DO PROJETO DE PESQUISA ANTERIOR", "", width=17*cm))
        elementos.append(Spacer(1, 10))

        caixa_periodo = [
            Paragraph("<b>PERÍODO DE DESENVOLVIMENTO DO PROJETO DE PESQUISA ANTERIOR:</b>", estilo_titulo_caixa),
            Spacer(1, 8),
            Paragraph("<b>INÍCIO:</b>", estilo_pequeno),
            Spacer(1, 8),
            Paragraph("<b>TÉRMINO:</b>", estilo_pequeno),
            Spacer(1, 8)
        ]
        t_periodo = Table([[caixa_periodo]], colWidths=[17*cm])
        t_periodo.setStyle(TableStyle([
            ('BOX', (0,0), (-1,-1), 1, colors.black),
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ('PADDING', (0,0), (-1,-1), 6)
        ]))
        elementos.append(t_periodo)
        elementos.append(Spacer(1, 20))

        termo_txt = (
            "AO INSCREVER O PROJETO CONCORDAMOS COM O REGULAMENTO DA 15ª BRAGANTEC E DECLARAMOS "
            "QUE AS INFORMAÇÕES ACIMA ESTÃO CORRETAS E O RESUMO E PÔSTER REFLETEM APENAS O TRABALHO "
            "REALIZADO AO LONGO DOS ÚLTIMOS 12 (DOZE) MESES. ESTAMOS CIENTES DE QUE A NÃO VERACIDADE "
            "DAS INFORMAÇÕES FORNECIDAS PODERÁ IMPLICAR NA DESCLASSIFICAÇÃO DO PROJETO."
        )
        elementos.append(Paragraph(termo_txt, estilo_termo))

        doc.build(elementos, onFirstPage=cabecalho, onLaterPages=cabecalho)

        pdf_bytes = buffer.getvalue()
        buffer.close()
        return pdf_bytes

    def gerar_word(self, projeto_id: str, usuario_id: str) -> bytes:
        if Document is None:
             raise ValidacaoError("Biblioteca 'python-docx' não instalada.")

        projeto = self._projeto_repo.buscar_por_id(
            self._para_uuid(projeto_id)
        )
        if not projeto:
            raise ProjetoNotFoundError()

        document = Document()

        sections = document.sections
        for section in sections:
            section.top_margin = Inches(1.2)
            section.bottom_margin = Inches(1.0)
            section.left_margin = Inches(0.8)
            section.right_margin = Inches(0.8)
            section.header_distance = Inches(0.0)

        caminho_banner = self._ASSETS_DIR / "bannerpdf.jpg"
        if caminho_banner.exists():
            section = document.sections[0]
            header = section.header
            p_header = header.paragraphs[0]
            p_header.alignment = WD_ALIGN_PARAGRAPH.LEFT

            p_header.paragraph_format.space_before = Pt(0)
            p_header.paragraph_format.space_after = Pt(0)
            p_header.paragraph_format.line_spacing = 1.0
            p_header.paragraph_format.first_line_indent = Pt(0)

            p_header.paragraph_format.left_indent = -section.left_margin
            p_header.paragraph_format.right_indent = -section.right_margin

            p_header.add_run().add_picture(str(caminho_banner), width=section.page_width)

        def add_caixa(titulo, conteudo_str_or_list):
            table = document.add_table(rows=1, cols=1)
            table.style = 'Table Grid'
            cell = table.cell(0, 0)

            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            runner = p.add_run(f"{titulo.upper()}:\n")
            runner.bold = True
            runner.font.size = Pt(10)

            p2 = cell.add_paragraph()
            if isinstance(conteudo_str_or_list, list):
                val = "\n".join([self.limpar_html_para_texto(str(i)) for i in conteudo_str_or_list if i is not None])
            else:
                val = self.limpar_html_para_texto(str(conteudo_str_or_list)) if conteudo_str_or_list else ""

            run_val = p2.add_run(val)
            run_val.font.color.rgb = RGBColor(255, 0, 0)
            run_val.font.size = Pt(9)

            document.add_paragraph()

        add_caixa("TÍTULO DO PROJETO", projeto.nome if projeto.nome else "")

        categorias = [
            "Ciências da Natureza e Exatas",
            "Informática",
            "Ciências Humanas e Linguagens",
            "Engenharias"
        ]
        projeto_cat = str(projeto.categoria) if projeto.categoria else ""
        cat_items = []
        for c in categorias:
            x_mark = "x" if c.lower() in projeto_cat.lower() else " "
            cat_items.append(f"( {x_mark} ) {c}")

        table_cat = document.add_table(rows=1, cols=1)
        table_cat.style = 'Table Grid'
        cell_cat = table_cat.cell(0, 0)
        p_cat_h = cell_cat.paragraphs[0]
        run_cat_h = p_cat_h.add_run("CATEGORIA (MARCAR APENAS UMA):\n")
        run_cat_h.bold = True
        run_cat_h.font.size = Pt(9)

        p_cat_list = cell_cat.add_paragraph()
        for ci in cat_items:
            r = p_cat_list.add_run(ci + "\n")
            r.font.size = Pt(9)
            r.font.color.rgb = RGBColor(0, 0, 0)
        document.add_paragraph()

        add_caixa("RESUMO", projeto.resumo if projeto.resumo else "")

        val = projeto.palavras_chave
        if isinstance(val, list): val = ", ".join(val)
        add_caixa("PALAVRAS-CHAVE", val)

        p_plano = document.add_paragraph()
        p_plano.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run_plano = p_plano.add_run("PLANO DE PESQUISA")
        run_plano.bold = True
        run_plano.underline = True
        run_plano.font.size = Pt(14)

        add_caixa("INTRODUÇÃO", projeto.introducao if projeto.introducao else "")

        obj_text = []
        obj_geral = projeto.objetivo_geral
        if obj_geral:
            obj_text.append(f"Objetivo Geral: {obj_geral}")
        obj_esp = projeto.objetivos_especificos or []
        if obj_esp:
            obj_text.append("Objetivos Específicos:")
            for i, o in enumerate(obj_esp, 1):
                if o: obj_text.append(f"{i}. {o}")
        add_caixa("OBJETIVOS", "\n".join(obj_text))

        add_caixa("METODOLOGIA", projeto.metodologia if projeto.metodologia else "")

        p_c = document.add_paragraph()
        p_c.add_run("CRONOGRAMA:").bold = True

        meses_cabecalho = ["Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov"]
        table = document.add_table(rows=1, cols=10)
        table.style = 'Table Grid'
        hdr_cells = table.rows[0].cells
        hdr_cells[0].text = "Etapa\nDefinição do tema"
        hdr_cells[0].paragraphs[0].runs[0].font.size = Pt(7)
        for i, m in enumerate(meses_cabecalho):
            hdr_cells[i+1].text = m
            hdr_cells[i+1].paragraphs[0].runs[0].font.size = Pt(7)

        cronograma = projeto.cronograma or {}
        if isinstance(cronograma, dict) and "atividades" in cronograma:
            for atv in cronograma["atividades"]:
                if isinstance(atv, dict):
                    row_cells = table.add_row().cells
                    row_cells[0].text = str(atv.get("fase", atv.get("nome", "")))
                    meses_atv = atv.get("meses", [])
                    for m in range(3, 12):
                        if isinstance(meses_atv, list) and (m in meses_atv or str(m) in meses_atv):
                            cell_m = row_cells[m-2]
                            cell_m.text = "x"
                            cell_m.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                            cell_m.paragraphs[0].runs[0].font.size = Pt(7)
                        else:
                            row_cells[m-2].paragraphs[0].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER

                    row_cells[0].paragraphs[0].runs[0].font.size = Pt(7)

        for row in table.rows:
            row.cells[0].width = Inches(2.5)
            for i in range(1, 10):
                row.cells[i].width = Inches(0.4)
        document.add_paragraph()

        add_caixa("RESULTADOS ESPERADOS", projeto.resultados_esperados if projeto.resultados_esperados else "")

        refs = projeto.referencias_bibliograficas
        if isinstance(refs, list): refs = "\n".join(refs)
        add_caixa("REFERÊNCIAS BIBLIOGRÁFICAS", refs)

        p_cont = document.add_paragraph()
        p_cont.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run_cont = p_cont.add_run("CONTINUAÇÃO DE PROJETO ANTERIOR")
        run_cont.bold = True
        run_cont.underline = True
        run_cont.font.size = Pt(14)

        add_caixa("TÍTULO DO PROJETO DE PESQUISA ANTERIOR", "")
        add_caixa("RESUMO DO PROJETO DE PESQUISA ANTERIOR", "")

        p_per = document.add_paragraph()
        p_per.add_run("PERÍODO DE DESENVOLVIMENTO DO PROJETO DE PESQUISA ANTERIOR:\n").bold = True
        p_per.add_run("INÍCIO:\n")
        p_per.add_run("TÉRMINO:")
        document.add_paragraph()

        termo_txt = (
            "AO INSCREVER O PROJETO CONCORDAMOS COM O REGULAMENTO DA 15ª BRAGANTEC E DECLARAMOS "
            "QUE AS INFORMAÇÕES ACIMA ESTÃO CORRETAS E O RESUMO E PÔSTER REFLETEM APENAS O TRABALHO "
            "REALIZADO AO LONGO DOS ÚLTIMOS 12 (DOZE) MESES. ESTAMOS CIENTES DE QUE A NÃO VERACIDADE "
            "DAS INFORMAÇÕES FORNECIDAS PODERÁ IMPLICAR NA DESCLASSIFICAÇÃO DO PROJETO."
        )
        p_termo = document.add_paragraph(termo_txt)
        p_termo.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p_termo.runs[0].font.size = Pt(8)
        p_termo.runs[0].bold = True

        buffer = io.BytesIO()
        document.save(buffer)
        docx_bytes = buffer.getvalue()
        buffer.close()

        return docx_bytes

    def exportar_project_file(self, projeto_id: str, usuario_id: str) -> dict:
        pid = self._para_uuid(projeto_id)
        uid = self._para_uuid(usuario_id)
        projeto = self._projeto_repo.buscar_por_id(pid)
        if not projeto:
            raise ProjetoNotFoundError()

        eh_lider = projeto.lider_id == uid
        if not eh_lider:
            participacao = (
                self._participante_repo.buscar_por_projeto_e_usuario(
                    pid, uid
                )
            )
            if not participacao or participacao.status_convite != "aceito":
                raise AcessoNegadoError("Sem acesso a este projeto.")

        perfil_criador = self._perfil_repo.buscar_por_id(projeto.lider_id)
        nome_criador = perfil_criador.nome if perfil_criador else ""

        dados_exportacao = {
            "versao_formato": "1.0",
            "plataforma": "IF ORBIT",
            "exportado_em": datetime.now().isoformat(),
            "criador_original_id": str(projeto.lider_id),
            "criador_nome": nome_criador,
            "projeto": {
                "nome": projeto.nome if projeto.nome else "",
                "categoria": projeto.categoria if projeto.categoria else "",
                "resumo": projeto.resumo if projeto.resumo else "",
                "palavras_chave": projeto.palavras_chave if projeto.palavras_chave else "",
                "introducao": projeto.introducao if projeto.introducao else "",
                "objetivo_geral": projeto.objetivo_geral if projeto.objetivo_geral else "",
                "objetivos_especificos": projeto.objetivos_especificos or [],
                "metodologia": projeto.metodologia if projeto.metodologia else "",
                "cronograma": projeto.cronograma or {},
                "resultados_esperados": projeto.resultados_esperados if projeto.resultados_esperados else "",
                "referencias_bibliograficas": projeto.referencias_bibliograficas if projeto.referencias_bibliograficas else "",
            },
        }

        dados_json = json.dumps(dados_exportacao, ensure_ascii=False, sort_keys=True)
        hmac_hash = gerar_hmac(dados_json)

        return {
            "dados": dados_exportacao,
            "hmac": hmac_hash,
        }

    def importar_project_file(self, conteudo_arquivo: str, usuario_id: str) -> dict:
        try:
            arquivo = json.loads(conteudo_arquivo)
        except json.JSONDecodeError:
            raise ValidacaoError("Arquivo .project inválido (JSON malformado).")

        if "dados" not in arquivo or "hmac" not in arquivo:
            raise ValidacaoError("Formato de arquivo .project inválido.")

        dados = arquivo["dados"]
        hmac_hash = arquivo["hmac"]

        if not isinstance(hmac_hash, str) or not isinstance(dados, dict):
            raise ValidacaoError("Formato de arquivo .project inválido.")

        dados_json = json.dumps(dados, ensure_ascii=False, sort_keys=True)
        if not verificar_hmac(dados_json, hmac_hash):
            raise ValidacaoError(
                "Assinatura HMAC inválida — o arquivo foi adulterado."
            )

        if dados.get("versao_formato") != "1.0":
            raise ValidacaoError("Versão do formato .project não suportada.")

        projeto_dados = dados.get("projeto", {})
        if not projeto_dados.get("nome"):
            raise ValidacaoError("Arquivo .project não contém nome do projeto.")

        nome_original = projeto_dados.get("nome", "Projeto Importado")

        dados_insercao = {
            "nome": nome_original,
            "categoria": projeto_dados.get("categoria", "Importado"),
            "resumo": projeto_dados.get("resumo", ""),
            "palavras_chave": projeto_dados.get("palavras_chave", ""),
            "introducao": projeto_dados.get("introducao", ""),
            "objetivo_geral": projeto_dados.get("objetivo_geral", ""),
            "objetivos_especificos": projeto_dados.get("objetivos_especificos") or [],
            "metodologia": projeto_dados.get("metodologia", ""),
            "cronograma": projeto_dados.get("cronograma") or {},
            "resultados_esperados": projeto_dados.get("resultados_esperados", ""),
            "referencias_bibliograficas": projeto_dados.get(
                "referencias_bibliograficas", ""
            ),
            "status": "rascunho",
        }

        try:
            projeto_criado = self._projeto_servico.criar_projeto(
                usuario_id, dados_insercao
            )
        except NomeProjetoDuplicadoError:
            dados_insercao["nome"] = f"{nome_original} (Importado)"
            try:
                projeto_criado = self._projeto_servico.criar_projeto(
                    usuario_id, dados_insercao
                )
            except NomeProjetoDuplicadoError:
                raise NomeProjetoDuplicadoError(
                    f"Você já tem projetos com o nome "
                    f"'{nome_original}' e '{dados_insercao['nome']}'."
                )

        return {
            "projeto": projeto_criado,
            "criador_original": dados.get("criador_nome", "Desconhecido"),
        }
