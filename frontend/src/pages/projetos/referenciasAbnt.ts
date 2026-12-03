export interface ReferenciaWeb {
  autor?: string
  titulo: string
  site?: string
  ano?: string
  url: string
  acesso?: string | Date
}

const MESES_ABNT = [
  'jan.', 'fev.', 'mar.', 'abr.', 'mai.', 'jun.',
  'jul.', 'ago.', 'set.', 'out.', 'nov.', 'dez.',
]

function limpar(valor?: string): string {
  return (valor ?? '').trim().replace(/[.\s]+$/u, '')
}

export function formatarDataAbnt(valor?: string | Date): string {
  if (valor instanceof Date) {
    return `${valor.getDate()} ${MESES_ABNT[valor.getMonth()]} ${valor.getFullYear()}`
  }
  const texto = (valor ?? '').trim().replace(/\.$/u, '')
  if (!texto) return formatarDataAbnt(new Date())
  const iso = texto.match(/^(\d{4})-(\d{2})-(\d{2})$/)
  if (iso) {
    const dia = Number(iso[3])
    const mes = Number(iso[2])
    return `${dia} ${MESES_ABNT[mes - 1]} ${iso[1]}`
  }
  return texto
}

export function formatarReferenciaAbnt(referencia: ReferenciaWeb): string {
  const autor = limpar(referencia.autor)
  const titulo = limpar(referencia.titulo)
  const site = limpar(referencia.site)
  const ano = limpar(referencia.ano)
  const url = limpar(referencia.url)
  const prefixo = autor ? `${autor.toUpperCase()}. ` : ''
  const publicacao = site || ano
    ? ` ${site || '[s.l.]'}, ${ano || '[s.d.]'}.`
    : ''
  return `${prefixo}${titulo}.${publicacao} Disponível em: ${url}. Acesso em: ${formatarDataAbnt(referencia.acesso)}.`
}

function analisarLinhaReferencia(linha: string): ReferenciaWeb {
  const partes = linha.split('|').map((parte) => parte.trim())
  const indiceUrl = partes.findIndex((parte) => /^https?:\/\//i.test(parte))
  if (indiceUrl >= 0) {
    const antes = partes.slice(0, indiceUrl)
    return {
      autor: antes[0] && antes.length > 1 ? antes[0] : undefined,
      titulo: antes.length > 1 ? antes[1] : antes[0] || partes[indiceUrl],
      site: antes[2],
      ano: antes[3],
      url: partes[indiceUrl],
      acesso: partes[indiceUrl + 1],
    }
  }
  const url = linha.match(/https?:\/\/\S+/i)?.[0] ?? ''
  return { titulo: linha.replace(url, '').trim() || url, url }
}

export function formatarReferenciasAbnt(linhas: string | string[]): string {
  const lista = typeof linhas === 'string' ? linhas.split(/\r?\n/u) : linhas
  return lista
    .map((linha) => linha.trim())
    .filter(Boolean)
    .map((linha) => formatarReferenciaAbnt(analisarLinhaReferencia(linha)))
    .join('\n')
}
