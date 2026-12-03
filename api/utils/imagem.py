from io import BytesIO

from PIL import Image

TAMANHO_PERFIL = 256
QUALIDADE_JPEG = 85
TAMANHO_MAX_PIXELS = 4096 * 4096


def processar_foto_perfil(dados_imagem: bytes) -> bytes:
    try:
        img = Image.open(BytesIO(dados_imagem))
        if img.width * img.height > TAMANHO_MAX_PIXELS:
            raise ValueError("Formato de imagem inválido.")
        img.load()
    except ValueError:
        raise
    except Exception as err:
        raise ValueError("Formato de imagem inválido.") from err

    if img.mode in ("RGBA", "P", "LA"):
        img = img.convert("RGB")

    img = _crop_centralizado(img)
    img = img.resize((TAMANHO_PERFIL, TAMANHO_PERFIL), Image.LANCZOS)

    buffer = BytesIO()
    img.save(buffer, format="JPEG", quality=QUALIDADE_JPEG, optimize=True)
    buffer.seek(0)
    return buffer.read()


def _crop_centralizado(img: Image.Image) -> Image.Image:
    largura, altura = img.size
    lado = min(largura, altura)

    esquerda = (largura - lado) // 2
    topo = (altura - lado) // 2
    direita = esquerda + lado
    base = topo + lado

    return img.crop((esquerda, topo, direita, base))
