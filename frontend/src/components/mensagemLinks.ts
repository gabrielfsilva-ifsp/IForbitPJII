const EXTENSOES_DOWNLOAD = ['.png', '.puml']

export type TipoLink = 'download' | 'externo' | 'interno'

export function classificarLink(href: string, origem: string): TipoLink {
  if (!href) return 'interno'
  let url: URL
  try {
    url = new URL(href, origem)
  } catch {
    return 'interno'
  }
  if (url.origin !== origem) return 'externo'
  const caminho = url.pathname.toLowerCase()
  return EXTENSOES_DOWNLOAD.some((extensao) => caminho.endsWith(extensao))
    ? 'download'
    : 'interno'
}
