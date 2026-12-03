import io
import ipaddress
import logging
import socket
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import markdown as md_lib
import requests
from bs4 import BeautifulSoup, NavigableString, Tag
from PIL import Image as PILImage

from api.configuracoes import MAX_BYTES_IMAGEM_EXPORT
from api.services import storage_local
from api.utils.excecoes import IFOrbitError

logger = logging.getLogger(__name__)

_DIR_FONTES = Path(__file__).resolve().parent.parent / "assets" / "fontes"

_UA_IMAGEM = "Mozilla/5.0 (compatible; IFOrbit/2.0; +https://iforbit.app)"

class ErroExportacao(IFOrbitError):
    def __init__(self, mensagem: str = "Não foi possível gerar o arquivo."):
        super().__init__(mensagem, tipo="error")

def _html_do_artigo(artigo_md: str) -> BeautifulSoup:
    html = md_lib.markdown(
        artigo_md or "",
        extensions=["tables", "fenced_code", "sane_lists"],
    )
    return BeautifulSoup(html, "html.parser")

def _texto_limpo(no) -> str:
    return " ".join(no.get_text(" ", strip=True).split())

def _validar_bytes_imagem(dados: bytes) -> bytes | None:
    if not dados or len(dados) > MAX_BYTES_IMAGEM_EXPORT:
        return None
    try:
        PILImage.open(io.BytesIO(dados)).verify()
        return dados
    except Exception as erro:
        logger.info("[export] imagem não rasterizável: %s", erro)
        return None


def _ler_imagem_local(url: str, usuario_id: str | None) -> bytes | None:
    caminho = url.split("?", 1)[0].strip("/")
    partes = caminho.split("/")
    if len(partes) != 5 or partes[:2] != ["api", "arquivos"]:
        return None
    dono, tipo, nome = partes[2:]
    if not usuario_id or dono != str(usuario_id):
        return None
    try:
        return storage_local.ler_arquivo(dono, tipo, nome)
    except Exception as erro:
        logger.info("[export] imagem local indisponível (%s): %s", url, erro)
        return None


def _ip_e_publico(endereco: str) -> bool:
    try:
        ip = ipaddress.ip_address(endereco)
    except ValueError:
        return False
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    )


def _url_publica(url: str) -> bool:
    partes = urlsplit(url)
    if partes.scheme != "https" or not partes.hostname:
        return False
    try:
        ipaddress.ip_address(partes.hostname)
    except ValueError:
        try:
            infos = socket.getaddrinfo(
                partes.hostname,
                partes.port or 443,
                type=socket.SOCK_STREAM,
            )
        except OSError:
            return False
        return all(_ip_e_publico(info[4][0]) for info in infos)
    return _ip_e_publico(partes.hostname)


def _baixar_imagem(
    url: str, cache: dict[str, bytes | None], usuario_id: str | None = None
) -> bytes | None:
    if url in cache:
        return cache[url]
    dados: bytes | None = None
    if url.startswith("/api/arquivos/"):
        dados = _validar_bytes_imagem(_ler_imagem_local(url, usuario_id) or b"")
        cache[url] = dados
        return dados
    try:
        atual = url
        for _ in range(4):
            if not _url_publica(atual):
                break
            resposta = requests.get(
                atual,
                timeout=15,
                headers={"User-Agent": _UA_IMAGEM},
                allow_redirects=False,
                stream=True,
            )
            try:
                if resposta.status_code in {301, 302, 303, 307, 308}:
                    destino = resposta.headers.get("Location")
                    if not destino:
                        break
                    atual = urljoin(atual, destino)
                    continue
                ctype = (resposta.headers.get("Content-Type") or "").lower()
                if resposta.status_code == 200 and ctype.startswith("image/") and "svg" not in ctype:
                    pedacos: list[bytes] = []
                    total = 0
                    for pedaco in resposta.iter_content(64 * 1024):
                        total += len(pedaco)
                        if total > MAX_BYTES_IMAGEM_EXPORT:
                            break
                        pedacos.append(pedaco)
                    if total <= MAX_BYTES_IMAGEM_EXPORT:
                        dados = _validar_bytes_imagem(b"".join(pedacos))
                break
            finally:
                resposta.close()
    except Exception as erro:
        logger.info("[export] imagem indisponível (%s): %s", url, erro)
    cache[url] = dados
    return dados

def _docx_paragrafo_inline(paragrafo, no) -> None:
    for filho in no.children:
        if isinstance(filho, NavigableString):
            texto = str(filho)
            if texto.strip() or texto == " ":
                paragrafo.add_run(texto)
            continue
        nome = getattr(filho, "name", "")
        conteudo = filho.get_text(" ", strip=True)
        if not conteudo:
            continue
        if nome in ("strong", "b"):
            paragrafo.add_run(conteudo).bold = True
        elif nome in ("em", "i"):
            paragrafo.add_run(conteudo).italic = True
        elif nome == "code":
            run = paragrafo.add_run(conteudo)
            run.font.name = "Courier New"
        elif nome == "a":
            paragrafo.add_run(conteudo)
        elif nome == "br":
            paragrafo.add_run("\n")
        else:
            paragrafo.add_run(conteudo)

def _docx_imagem(
    documento, url: str, cache: dict, usuario_id: str | None = None
) -> None:
    from docx.shared import Inches

    dados = _baixar_imagem(url, cache, usuario_id)
    if not dados:
        documento.add_paragraph("[imagem indisponível]")
        return
    try:
        documento.add_picture(io.BytesIO(dados), width=Inches(5.5))
    except Exception as erro:
        logger.info("[export] imagem não embeddável (%s): %s", url, erro)
        documento.add_paragraph("[imagem indisponível]")

def markdown_para_docx(artigo_md: str, usuario_id: str | None = None) -> bytes:
    from docx import Document
    from docx.shared import Pt, RGBColor

    soup = _html_do_artigo(artigo_md)
    documento = Document()
    cache: dict[str, bytes | None] = {}

    cor_texto = RGBColor(0x1A, 0x1A, 0x1A)
    for elemento in soup.children:
        if not isinstance(elemento, Tag):
            continue
        nome = elemento.name
        if nome in ("h1", "h2", "h3", "h4", "h5", "h6"):
            nivel = int(nome[1])
            if nivel == 1:
                titulo = documento.add_heading(_texto_limpo(elemento), level=0)
                for run in titulo.runs:
                    run.font.color.rgb = cor_texto
            else:
                documento.add_heading(_texto_limpo(elemento), level=nivel - 1)
        elif nome == "p":
            imagens_p = elemento.find_all("img")
            if _texto_limpo(elemento):
                paragrafo = documento.add_paragraph()
                _docx_paragrafo_inline(paragrafo, elemento)
            for img in imagens_p:
                _docx_imagem(documento, img.get("src") or "", cache, usuario_id)
                legenda = (img.get("alt") or "").strip()
                if legenda:
                    cap = documento.add_paragraph()
                    run = cap.add_run(legenda)
                    run.italic = True
                    run.font.size = Pt(9)
        elif nome in ("ul", "ol"):
            for item in elemento.find_all("li", recursive=False):
                estilo = "List Bullet" if nome == "ul" else "List Number"
                paragrafo = documento.add_paragraph(style=estilo)
                _docx_paragrafo_inline(paragrafo, item)
        elif nome == "blockquote":
            paragrafo = documento.add_paragraph(style="Intense Quote")
            _docx_paragrafo_inline(paragrafo, elemento)
        elif nome == "table":
            linhas = []
            for tr in elemento.find_all("tr"):
                celulas = [_texto_limpo(td) for td in tr.find_all(["td", "th"])]
                if celulas:
                    linhas.append(celulas)
            if linhas:
                largura = max(len(linha) for linha in linhas)
                tabela = documento.add_table(
                    rows=len(linhas), cols=largura, style="Table Grid"
                )
                for i, linha in enumerate(linhas):
                    for j, texto in enumerate(linha):
                        celula = tabela.cell(i, j)
                        celula.text = texto
                        if i == 0:
                            for run in celula.paragraphs[0].runs or []:
                                run.bold = True
        elif nome == "pre":
            texto = _texto_limpo(elemento)
            paragrafo = documento.add_paragraph()
            run = paragrafo.add_run(texto)
            run.font.name = "Courier New"
            run.font.size = Pt(9)
        elif nome == "img":
            _docx_imagem(documento, elemento.get("src") or "", cache, usuario_id)
        elif nome in ("hr",):
            documento.add_paragraph("—" * 30)

    alvo = io.BytesIO()
    documento.save(alvo)
    return alvo.getvalue()

_FONTES_REGISTRADAS = False

def _registrar_fontes():
    global _FONTES_REGISTRADAS
    if _FONTES_REGISTRADAS:
        return
    from reportlab.lib.fonts import addMapping
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    regular = str(_DIR_FONTES / "DejaVuSans.ttf")
    negrito = str(_DIR_FONTES / "DejaVuSans-Bold.ttf")
    pdfmetrics.registerFont(TTFont("DejaVu", regular))
    pdfmetrics.registerFont(TTFont("DejaVu-Bold", negrito))
    addMapping("DejaVu", 0, 0, "DejaVu")
    addMapping("DejaVu", 1, 0, "DejaVu-Bold")
    addMapping("DejaVu", 0, 1, "DejaVu")
    addMapping("DejaVu", 1, 1, "DejaVu-Bold")
    _FONTES_REGISTRADAS = True

def _inline_para_reportlab(no) -> str:
    partes: list[str] = []
    for filho in no.children:
        if isinstance(filho, NavigableString):
            texto = str(filho)
            texto = (
                texto.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
            )
            partes.append(texto)
            continue
        nome = getattr(filho, "name", "")
        conteudo = filho.get_text(" ", strip=True)
        conteudo = (
            conteudo.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
        if nome in ("strong", "b"):
            partes.append(f"<b>{conteudo}</b>")
        elif nome in ("em", "i"):
            partes.append(f"<i>{conteudo}</i>")
        elif nome == "br":
            partes.append("<br/>")
        else:
            partes.append(conteudo)
    return "".join(partes)

def _imagem_flowable(
    url: str, cache: dict, largura_max: float, usuario_id: str | None = None
):
    from reportlab.lib.utils import ImageReader
    from reportlab.platypus import Image

    dados = _baixar_imagem(url, cache, usuario_id)
    if not dados:
        return None
    try:
        leitor = ImageReader(io.BytesIO(dados))
        largura, altura = leitor.getSize()
        if largura <= 0 or altura <= 0:
            return None
        escala = min(largura_max / largura, 1.0)
        imagem = PILImage.open(io.BytesIO(dados))
        if imagem.mode in ("RGBA", "P"):
            buffer = io.BytesIO()
            imagem.convert("RGB").save(buffer, format="JPEG", quality=88)
            buffer.seek(0)
            return Image(
                buffer,
                width=largura * escala,
                height=altura * escala,
            )
        return Image(
            io.BytesIO(dados),
            width=largura * escala,
            height=altura * escala,
        )
    except Exception as erro:
        logger.info("[export] imagem não embeddável no PDF (%s): %s", url, erro)
        return None

def markdown_para_pdf(artigo_md: str, usuario_id: str | None = None) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        HRFlowable,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    _registrar_fontes()
    soup = _html_do_artigo(artigo_md)
    cache: dict[str, bytes | None] = {}

    estilo_base = dict(
        fontName="DejaVu",
        fontSize=10.5,
        leading=15,
        textColor=colors.HexColor("#1A1A1A"),
        alignment=TA_LEFT,
    )
    estilos = {
        "corpo": ParagraphStyle("corpo", **estilo_base),
        "h1": ParagraphStyle(
            "h1", fontName="DejaVu-Bold", fontSize=20, leading=26,
            spaceAfter=10, textColor=colors.HexColor("#111111"),
        ),
        "h2": ParagraphStyle(
            "h2", fontName="DejaVu-Bold", fontSize=15, leading=20,
            spaceBefore=14, spaceAfter=6, textColor=colors.HexColor("#111111"),
        ),
        "h3": ParagraphStyle(
            "h3", fontName="DejaVu-Bold", fontSize=12.5, leading=17,
            spaceBefore=10, spaceAfter=4, textColor=colors.HexColor("#111111"),
        ),
        "quote": ParagraphStyle(
            "quote", fontName="DejaVu", fontSize=10.5, leading=15,
            leftIndent=14, textColor=colors.HexColor("#333333"),
        ),
        "codigo": ParagraphStyle(
            "codigo", fontName="Courier", fontSize=8.5, leading=11,
            textColor=colors.HexColor("#222222"),
        ),
        "item": ParagraphStyle(
            "item", fontName="DejaVu", fontSize=10.5, leading=15,
            leftIndent=14,
        ),
        "legenda": ParagraphStyle(
            "legenda", fontName="DejaVu", fontSize=8.5, leading=11,
            textColor=colors.HexColor("#555555"),
        ),
    }

    historia: list = []
    largura_util = A4[0] - 4.6 * cm

    for elemento in soup.children:
        if not isinstance(elemento, Tag):
            continue
        nome = elemento.name
        if nome in ("h1", "h2", "h3", "h4"):
            chave = "h3" if nome in ("h3", "h4") else nome
            historia.append(
                Paragraph(_texto_limpo(elemento), estilos[chave])
            )
        elif nome == "p":
            imagens_p = elemento.find_all("img")
            if _texto_limpo(elemento):
                historia.append(
                    Paragraph(_inline_para_reportlab(elemento), estilos["corpo"])
                )
                historia.append(Spacer(1, 4))
            for img in imagens_p:
                flowable = _imagem_flowable(
                    img.get("src") or "", cache, largura_util, usuario_id
                )
                if flowable is not None:
                    historia.append(flowable)
                else:
                    historia.append(
                        Paragraph("[imagem indisponível]", estilos["corpo"])
                    )
                legenda = (img.get("alt") or "").strip()
                if legenda:
                    historia.append(
                        Paragraph(
                            legenda.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"),
                            estilos["legenda"],
                        )
                    )
                historia.append(Spacer(1, 6))
        elif nome in ("ul", "ol"):
            marcador = "•" if nome == "ul" else None
            for posicao, item in enumerate(
                elemento.find_all("li", recursive=False), start=1
            ):
                prefixo = f"{marcador} " if marcador else f"{posicao}. "
                historia.append(
                    Paragraph(
                        prefixo + _inline_para_reportlab(item), estilos["item"]
                    )
                )
            historia.append(Spacer(1, 4))
        elif nome == "blockquote":
            for paragrafo in elemento.find_all("p", recursive=False) or [elemento]:
                historia.append(
                    Paragraph(
                        "❝ " + _inline_para_reportlab(paragrafo),
                        estilos["quote"],
                    )
                )
            historia.append(Spacer(1, 4))
        elif nome == "table":
            dados_tabela = []
            for tr in elemento.find_all("tr"):
                celulas = [_texto_limpo(td) for td in tr.find_all(["td", "th"])]
                if celulas:
                    dados_tabela.append(celulas)
            if dados_tabela:
                largura = max(len(linha) for linha in dados_tabela)
                tabela = Table(dados_tabela, colWidths=[largura_util / largura] * largura)
                tabela.setStyle(
                    TableStyle(
                        [
                            ("FONTNAME", (0, 0), (-1, 0), "DejaVu-Bold"),
                            ("FONTNAME", (0, 1), (-1, -1), "DejaVu"),
                            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF3F0")),
                            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#BBBBBB")),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ]
                    )
                )
                historia.append(tabela)
                historia.append(Spacer(1, 6))
        elif nome == "pre":
            historia.append(
                Paragraph(_texto_limpo(elemento), estilos["codigo"])
            )
            historia.append(Spacer(1, 4))
        elif nome == "img":
            flowable = _imagem_flowable(
                elemento.get("src") or "", cache, largura_util, usuario_id
            )
            if flowable is not None:
                historia.append(flowable)
                historia.append(Spacer(1, 6))
            else:
                historia.append(
                    Paragraph("[imagem indisponível]", estilos["corpo"])
                )
        elif nome == "hr":
            historia.append(HRFlowable(width="100%", thickness=0.6))

    alvo = io.BytesIO()
    documento = SimpleDocTemplate(
        alvo,
        pagesize=A4,
        leftMargin=2.3 * cm,
        rightMargin=2.3 * cm,
        topMargin=2.0 * cm,
        bottomMargin=2.0 * cm,
        title="Artigo — Pesquisa Multi-Agente IF Orbit",
    )
    documento.build(historia)
    return alvo.getvalue()
