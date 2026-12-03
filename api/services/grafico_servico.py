import math
import uuid

from PIL import Image, ImageDraw, ImageFont

from api.services import storage_local
from api.utils.excecoes import IFOrbitError

_TIPOS = {"bar", "line", "pie", "percentage"}
_MAX_PONTOS = 12
_LARGURA = 900
_ALTURA = 560
_FUNDO = (255, 255, 255, 246)
_TEXTO = (23, 35, 60, 255)
_GRADE = (210, 218, 228, 255)
_VERDE = (38, 176, 108, 255)
_AZUL = (65, 135, 220, 255)
_LARANJA = (240, 166, 62, 255)
_ROXO = (148, 104, 190, 255)
_CINZA = (224, 229, 235, 255)


class ErroGrafico(IFOrbitError):
    def __init__(self, mensagem="Dados inválidos para gerar o gráfico."):
        super().__init__(mensagem, tipo="error")


def _fonte(tamanho: int, negrito: bool = False):
    from pathlib import Path

    nome = "DejaVuSans-Bold.ttf" if negrito else "DejaVuSans.ttf"
    caminho = Path(__file__).resolve().parent.parent / "assets" / "fontes" / nome
    try:
        return ImageFont.truetype(str(caminho), tamanho)
    except OSError:
        return ImageFont.load_default()


def _limpar_dados(tipo, titulo, rotulos, valores):
    if tipo not in _TIPOS:
        raise ErroGrafico("Tipo de gráfico inválido.")
    if not isinstance(rotulos, list) or not isinstance(valores, list):
        raise ErroGrafico("Rótulos e valores devem ser listas.")
    if not rotulos or len(rotulos) != len(valores) or len(valores) > _MAX_PONTOS:
        raise ErroGrafico("Use de 1 a 12 pares de rótulos e valores.")
    if tipo == "percentage" and len(valores) != 1:
        raise ErroGrafico("Porcentagem exige exatamente um valor.")
    numeros = []
    for valor in valores:
        if isinstance(valor, bool) or not isinstance(valor, (int, float)):
            raise ErroGrafico("Os valores devem ser números finitos.")
        numero = float(valor)
        if not math.isfinite(numero):
            raise ErroGrafico("Os valores devem ser números finitos.")
        numeros.append(numero)
    if tipo == "percentage" and not 0 <= numeros[0] <= 100:
        raise ErroGrafico("A porcentagem deve ficar entre 0 e 100.")
    if tipo == "pie" and (any(v < 0 for v in numeros) or sum(numeros) <= 0):
        raise ErroGrafico("A pizza exige valores não negativos e soma positiva.")
    titulo_limpo = str(titulo or "").strip()[:90]
    if not titulo_limpo:
        raise ErroGrafico("Informe um título para o gráfico.")
    rotulos_limpos = [str(rotulo or "").strip()[:42] for rotulo in rotulos]
    return titulo_limpo, rotulos_limpos, numeros


def _base(titulo):
    imagem = Image.new("RGBA", (_LARGURA, _ALTURA), (0, 0, 0, 0))
    desenho = ImageDraw.Draw(imagem)
    desenho.rounded_rectangle(
        (20, 16, _LARGURA - 20, _ALTURA - 16),
        radius=24,
        fill=_FUNDO,
    )
    desenho.text((48, 34), titulo, font=_fonte(28, True), fill=_TEXTO)
    return imagem, desenho


def _grade(desenho, minimo, maximo):
    esquerda, topo, direita, base = 90, 104, 850, 452
    for indice in range(5):
        y = topo + indice * (base - topo) / 4
        desenho.line((esquerda, y, direita, y), fill=_GRADE, width=1)
        valor = maximo - indice * (maximo - minimo) / 4
        desenho.text((36, y - 8), f"{valor:g}", font=_fonte(14), fill=_TEXTO)
    return esquerda, topo, direita, base


def _rotulos(desenho, rotulos, posicoes, base=452):
    for rotulo, x in zip(rotulos, posicoes, strict=True):
        desenho.text((x - 12, base + 14), rotulo, font=_fonte(15), fill=_TEXTO)


def _barra(imagem, desenho, rotulos, valores):
    minimo = min(0.0, min(valores))
    maximo = max(0.0, max(valores))
    if maximo == minimo:
        maximo = minimo + 1.0
    esquerda, topo, direita, base = _grade(desenho, minimo, maximo)
    largura = (direita - esquerda) / len(valores)
    posicoes = []
    for indice, valor in enumerate(valores):
        x0 = esquerda + indice * largura + largura * 0.18
        x1 = esquerda + (indice + 1) * largura - largura * 0.18
        y = base - (valor - minimo) / (maximo - minimo) * (base - topo)
        zero = base - (0 - minimo) / (maximo - minimo) * (base - topo)
        y = max(topo, min(base, y))
        zero = max(topo, min(base, zero))
        desenho.rounded_rectangle(
            (x0, min(y, zero), x1, max(y, zero)),
            radius=8,
            fill=_VERDE if indice % 2 == 0 else _AZUL,
        )
        posicoes.append((x0 + x1) / 2)
        desenho.text((x0, min(y, zero) - 24), f"{valor:g}", font=_fonte(15, True), fill=_TEXTO)
    _rotulos(desenho, rotulos, posicoes)


def _linha(imagem, desenho, rotulos, valores):
    minimo = min(valores)
    maximo = max(valores)
    if maximo == minimo:
        maximo = minimo + 1.0
    esquerda, topo, direita, base = _grade(desenho, minimo, maximo)
    passo = (direita - esquerda) / max(1, len(valores) - 1)
    pontos = []
    for indice, valor in enumerate(valores):
        x = esquerda + indice * passo
        y = base - (valor - minimo) / (maximo - minimo) * (base - topo)
        pontos.append((x, y))
    if len(pontos) > 1:
        desenho.line(pontos, fill=_VERDE, width=5, joint="curve")
    for x, y in pontos:
        desenho.ellipse((x - 7, y - 7, x + 7, y + 7), fill=_AZUL)
    _rotulos(desenho, rotulos, [x for x, _ in pontos])


def _pizza(imagem, desenho, rotulos, valores):
    centro = (450, 288)
    raio = 150
    caixa = (centro[0] - raio, centro[1] - raio, centro[0] + raio, centro[1] + raio)
    total = sum(valores)
    inicio = -90.0
    cores = [_VERDE, _AZUL, _LARANJA, _ROXO]
    for indice, valor in enumerate(valores):
        fatia = valor / total * 360
        desenho.pieslice(
            caixa,
            start=inicio,
            end=inicio + fatia,
            fill=cores[indice % len(cores)],
        )
        inicio += fatia
    y = 104
    for indice, (rotulo, valor) in enumerate(zip(rotulos, valores, strict=True)):
        cor = cores[indice % len(cores)]
        desenho.rectangle((62, y + 3, 78, y + 17), fill=cor)
        desenho.text((88, y), f"{rotulo}: {valor:g}", font=_fonte(16), fill=_TEXTO)
        y += 28


def _porcentagem(imagem, desenho, rotulos, valores):
    valor = valores[0]
    caixa = (292, 130, 608, 446)
    desenho.arc(caixa, start=0, end=360, fill=_CINZA, width=34)
    desenho.arc(caixa, start=-90, end=-90 + valor * 3.6, fill=_VERDE, width=34)
    texto = f"{valor:g}%"
    fonte = _fonte(54, True)
    caixa_texto = desenho.textbbox((0, 0), texto, font=fonte)
    desenho.text(
        (450 - (caixa_texto[2] - caixa_texto[0]) / 2, 264),
        texto,
        font=fonte,
        fill=_TEXTO,
    )
    if rotulos and rotulos[0]:
        desenho.text((48, 478), rotulos[0], font=_fonte(18), fill=_TEXTO)


def gerar_grafico_bytes(tipo, titulo, rotulos, valores) -> bytes:
    titulo, rotulos, valores = _limpar_dados(tipo, titulo, rotulos, valores)
    imagem, desenho = _base(titulo)
    if tipo == "bar":
        _barra(imagem, desenho, rotulos, valores)
    elif tipo == "line":
        _linha(imagem, desenho, rotulos, valores)
    elif tipo == "pie":
        _pizza(imagem, desenho, rotulos, valores)
    else:
        _porcentagem(imagem, desenho, rotulos, valores)
    from io import BytesIO

    buffer = BytesIO()
    imagem.save(buffer, format="PNG")
    return buffer.getvalue()


def gerar_grafico(args, usuario_id: str) -> str:
    tipo = str((args or {}).get("tipo") or "")
    titulo = str((args or {}).get("titulo") or "")
    rotulos = (args or {}).get("rotulos")
    valores = (args or {}).get("valores")
    png = gerar_grafico_bytes(tipo, titulo, rotulos, valores)
    nome = f"grafico-{uuid.uuid4().hex}.png"
    storage_local.salvar_arquivo(usuario_id, "diagramas", nome, png)
    url = storage_local.url_arquivo(usuario_id, "diagramas", nome)
    alt = titulo.replace("[", "(").replace("]", ")")
    return f"![{alt}]({url})"
