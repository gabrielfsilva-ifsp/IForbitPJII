import io
import os
import textwrap
import uuid

import requests
from PIL import Image, ImageDraw, ImageFont

from api.utils.excecoes import IFOrbitError

KROKI_BASE_URL = "https://kroki.io/plantuml"

_TIPO_SLUG = {
    "classe": "class",
    "sequencia": "sequence",
    "atividade": "activity",
    "caso_de_uso": "usecase",
}

CARD_WIDTH = 900
CARD_HEIGHT = 520
PADDING = 36

COLOR_BG = "#FFFFFF"
COLOR_TABLE_BORDER = "#000000"
COLOR_CLASS_BG = "#B8D8F8"
COLOR_CLASS_TEXT = "#000000"
COLOR_DESC_BG = "#FFFFFF"
COLOR_DESC_TEXT = "#000000"
COLOR_COL_HEADER_BG = "#F0F0F0"
COLOR_COL_HEADER_TEXT = "#000000"
COLOR_BODY_TEXT = "#000000"

_DIR_FONTES = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "fontes")
)


class ErroDiagrama(IFOrbitError):
    def __init__(
        self,
        mensagem: str = "Não foi possível gerar o diagrama. Tente novamente.",
    ):
        super().__init__(mensagem, tipo="error")


def renderizar_png_kroki(codigo_puml: str, fmt: str = "png") -> bytes:
    url = f"{KROKI_BASE_URL}/{fmt}"
    try:
        response = requests.post(
            url,
            headers={"Content-Type": "text/plain; charset=utf-8"},
            data=codigo_puml.encode("utf-8"),
            timeout=20,
        )
        response.raise_for_status()
        return response.content
    except ErroDiagrama:
        raise
    except Exception as erro:  # noqa: BLE001 — erros do motor são canônicos
        raise ErroDiagrama() from erro


def _get_fonts():
    regular_font_path = os.path.join(_DIR_FONTES, "DejaVuSans.ttf")
    bold_font_path = os.path.join(_DIR_FONTES, "DejaVuSans-Bold.ttf")

    try:
        font_bold = ImageFont.truetype(bold_font_path, 20)
        font_regular = ImageFont.truetype(regular_font_path, 18)
        font_small = ImageFont.truetype(regular_font_path, 16)
        font_title = ImageFont.truetype(bold_font_path, 26)
        font_id = ImageFont.truetype(bold_font_path, 18)
    except OSError:
        font_bold = ImageFont.load_default()
        font_regular = ImageFont.load_default()
        font_small = ImageFont.load_default()
        font_title = ImageFont.load_default()
        font_id = ImageFont.load_default()
    return font_title, font_bold, font_regular, font_small, font_id


def _wrap_text(text: str, max_chars: int) -> list[str]:
    return textwrap.wrap(text, width=max_chars) or [""]


class CRCCardRenderer:
    def gerar_cartao_bytes(self, historia: dict) -> bytes:
        font_title, _, font_regular, _, _ = _get_fonts()

        classe_nome = historia.get("classe", "Classe")
        responsabilidades = historia.get("responsabilidades", [])
        colaboradores = historia.get("colaboradores", [])

        pad_x = 20
        pad_y = 20
        width = CARD_WIDTH
        height = CARD_HEIGHT

        row1_h = 50
        row2_h = 30
        row3_h = 40

        resp_lines = []
        for r in responsabilidades:
            wrapped = _wrap_text(r, 40)
            resp_lines.append(wrapped)

        colab_lines = []
        for c in colaboradores:
            wrapped = _wrap_text(c, 40)
            colab_lines.append(wrapped)

        num_rows = max(max(len(resp_lines), len(colab_lines)), 5)

        row_heights = []
        for i in range(num_rows):
            r_len = len(resp_lines[i]) if i < len(resp_lines) else 1
            c_len = len(colab_lines[i]) if i < len(colab_lines) else 1
            max_lines = max(r_len, c_len)
            h = max(40, 20 + (max_lines * 22))
            row_heights.append(h)

        img = Image.new("RGB", (width, height), COLOR_BG)
        draw = ImageDraw.Draw(img)

        x1 = pad_x
        x2 = width - pad_x
        y = pad_y

        def desenhar_celula(coords, text, font, fill_bg, fill_text, anchor="mm", align="center"):
            bx1, by1, bx2, by2 = coords
            draw.rectangle([bx1, by1, bx2, by2], fill=fill_bg, outline=COLOR_TABLE_BORDER, width=2)
            if text:
                if anchor == "mm":
                    tx = bx1 + (bx2 - bx1) // 2
                    ty = by1 + (by2 - by1) // 2
                elif anchor == "lm":
                    tx = bx1 + 10
                    ty = by1 + (by2 - by1) // 2
                else:
                    tx = bx1 + 10
                    ty = by1 + 10
                draw.text((tx, ty), text, font=font, fill=fill_text, anchor=anchor, align=align)

        y_next = y + row1_h
        desenhar_celula((x1, y, x2, y_next), classe_nome, font_title, COLOR_CLASS_BG, COLOR_CLASS_TEXT)
        y = y_next

        y_next = y + row2_h
        desenhar_celula((x1, y, x2, y_next), "Responsibilities:", font_regular, COLOR_COL_HEADER_BG, COLOR_COL_HEADER_TEXT, anchor="lm", align="left")
        y = y_next

        y_next = y + row3_h
        mid_x = x1 + (x2 - x1) // 2
        desenhar_celula((x1, y, mid_x, y_next), "Name", font_regular, COLOR_DESC_BG, COLOR_BODY_TEXT)
        desenhar_celula((mid_x, y, x2, y_next), "Collaborator", font_regular, COLOR_DESC_BG, COLOR_BODY_TEXT)
        y = y_next

        for i in range(num_rows):
            h = row_heights[i]
            y_next = y + h

            draw.rectangle([x1, y, mid_x, y_next], fill=COLOR_DESC_BG, outline=COLOR_TABLE_BORDER, width=2)
            draw.rectangle([mid_x, y, x2, y_next], fill=COLOR_DESC_BG, outline=COLOR_TABLE_BORDER, width=2)

            if i < len(resp_lines):
                ty = y + 10
                for line in resp_lines[i]:
                    draw.text((x1 + 10, ty), line, font=font_regular, fill=COLOR_BODY_TEXT)
                    ty += 22

            if i < len(colab_lines):
                ty = y + 10
                for line in colab_lines[i]:
                    draw.text((mid_x + 10, ty), line, font=font_regular, fill=COLOR_BODY_TEXT)
                    ty += 22

            y = y_next

        img_byte_arr = io.BytesIO()
        img.save(img_byte_arr, format='PNG', dpi=(150, 150))
        return img_byte_arr.getvalue()


_renderizador = CRCCardRenderer()


def gerar_crc_card_bytes(historia: dict) -> bytes:
    return _renderizador.gerar_cartao_bytes(historia)


def _titulo_slug(titulo: str) -> str:
    return (str(titulo or "").lower().replace(" ", "_").replace("/", "_"))[:30]


def salvar_diagrama(
    usuario_id: str, tipo: str, titulo: str, png_bytes: bytes, puml_texto: str
) -> dict:
    tipo_slug = _TIPO_SLUG.get(tipo, tipo)
    diagrama_id = uuid.uuid4().hex[:8]
    base_name = f"{diagrama_id}_{tipo_slug}_{_titulo_slug(titulo)}"
    nome_png = f"{base_name}.png"
    nome_puml = f"{base_name}.puml"

    from api.services import storage_local

    storage_local.salvar_arquivo(
        usuario_id, "diagramas", nome_puml, puml_texto.encode("utf-8")
    )
    storage_local.salvar_arquivo(usuario_id, "diagramas", nome_png, png_bytes)
    return {"id": diagrama_id, "nome_png": nome_png, "nome_puml": nome_puml}


def salvar_crc(
    usuario_id: str, titulo: str, png_bytes: bytes, prefixo: str | None = None
) -> dict:
    prefixo = prefixo or uuid.uuid4().hex[:8]
    slug = str(titulo or "").lower().replace("-", "").replace(" ", "")
    nome = f"{prefixo}_crc_{slug}.png"

    from api.services import storage_local

    storage_local.salvar_arquivo(usuario_id, "diagramas", nome, png_bytes)
    return {"prefixo": prefixo, "nome": nome}
