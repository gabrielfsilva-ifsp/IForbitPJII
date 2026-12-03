import io
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

_LARGURA = 1000
_MARGEM = 40
_TEXTO = (23, 35, 60)
_MUTED = (86, 103, 126)
_ACCENT = (38, 176, 108)
_FUNDO = (255, 255, 255)


def _fonte(tamanho: int, negrito: bool = False):
    nome = "DejaVuSans-Bold.ttf" if negrito else "DejaVuSans.ttf"
    caminho = Path(__file__).resolve().parent.parent / "assets" / "fontes" / nome
    try:
        return ImageFont.truetype(str(caminho), tamanho)
    except OSError:
        return ImageFont.load_default()


def _quebrar(texto: str, largura: int = 72) -> list[str]:
    linhas: list[str] = []
    for bruta in str(texto or "").splitlines() or [""]:
        linhas.extend(textwrap.wrap(bruta, width=largura) or [""])
    return linhas


def _quebrar_por_largura(desenho, texto: str, fonte, max_largura: int) -> list[str]:
    linhas: list[str] = []
    atual = ""
    for palavra in str(texto or "").split():
        candidata = f"{atual} {palavra}".strip()
        if desenho.textbbox((0, 0), candidata, font=fonte)[2] <= max_largura:
            atual = candidata
        else:
            if atual:
                linhas.append(atual)
            atual = palavra
    if atual:
        linhas.append(atual)
    return linhas or [""]


def gerar_historia_png(historia: dict) -> bytes:
    blocos: list[tuple[str, list[str]]] = [
        ("FRASE DA HISTÓRIA", _quebrar(historia.get("frase") or "—")),
        ("CRITÉRIOS DE ACEITAÇÃO", _quebrar(historia.get("criterios") or "—")),
    ]
    if historia.get("descricao"):
        blocos.append(("DESCRIÇÃO", _quebrar(historia["descricao"])))
    total_linhas = sum(len(linhas) for _, linhas in blocos)
    imagem = Image.new("RGB", (_LARGURA, 100), _FUNDO)
    desenho = ImageDraw.Draw(imagem)
    titulo = f"{historia.get('codigo') or 'US'} — {historia.get('titulo') or 'História de usuário'}"
    titulo_linhas = _quebrar_por_largura(desenho, titulo, _fonte(28, True), 900)
    total_linhas += len(titulo_linhas)
    altura = 190 + total_linhas * 28 + len(blocos) * 58 + _MARGEM
    imagem = Image.new("RGB", (_LARGURA, altura), _FUNDO)
    desenho = ImageDraw.Draw(imagem)
    desenho.rounded_rectangle(
        (20, 20, _LARGURA - 20, altura - 20),
        radius=24,
        outline=(215, 224, 232),
        width=2,
    )
    y = 42
    for linha in titulo_linhas:
        desenho.text((_MARGEM, y), linha, font=_fonte(28, True), fill=_TEXTO)
        y += 34
    desenho.text(
        (_MARGEM, y + 4),
        f"Status: {historia.get('status') or 'pendente'}",
        font=_fonte(18),
        fill=_MUTED,
    )
    y += 54
    for rotulo, linhas in blocos:
        desenho.text((_MARGEM, y), rotulo, font=_fonte(16, True), fill=_ACCENT)
        y += 30
        for linha in linhas:
            desenho.text((_MARGEM, y), linha, font=_fonte(19), fill=_TEXTO)
            y += 28
        y += 30

    buffer = io.BytesIO()
    imagem.save(buffer, format="PNG")
    return buffer.getvalue()
