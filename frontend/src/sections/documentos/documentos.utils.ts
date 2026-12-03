export const LIMITE_DOCUMENTO_BYTES = 10 * 1024 * 1024

export const EXTENSOES_DOCUMENTO = [
  '.txt', '.md', '.markdown', '.py', '.js', '.jsx', '.ts', '.tsx',
  '.json', '.csv', '.html', '.css', '.yaml', '.yml', '.xml', '.sql',
  '.sh', '.ini', '.cfg', '.toml', '.log', '.tex', '.pdf', '.docx',
  '.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.heic', '.avif',
] as const

const EXTENSOES = new Set<string>(EXTENSOES_DOCUMENTO)

export function validarArquivoDocumento(arquivo: { name: string; size: number }): string | null {
  const nome = arquivo.name.toLowerCase()
  const ponto = nome.lastIndexOf('.')
  const extensao = ponto >= 0 ? nome.slice(ponto) : ''
  if (!EXTENSOES.has(extensao)) {
    return 'Formato não suportado. Envie documentos de texto, PDF, DOCX ou imagens.'
  }
  if (arquivo.size > LIMITE_DOCUMENTO_BYTES) {
    const tamanho = (arquivo.size / (1024 * 1024)).toFixed(2).replace('.', ',')
    return `Arquivo muito grande. O limite é 10 MB (este arquivo tem ${tamanho} MB).`
  }
  return null
}

export function formatarTamanho(bytes: number): string {
  const valor = Number.isFinite(bytes) ? Math.max(0, bytes) : 0
  if (valor < 1024) return `${Math.round(valor)} B`
  const unidades = ['KB', 'MB', 'GB']
  let tamanho = valor / 1024
  let indice = 0
  while (tamanho >= 1024 && indice < unidades.length - 1) {
    tamanho /= 1024
    indice += 1
  }
  const texto = tamanho.toFixed(1).replace('.0', '').replace('.', ',')
  return `${texto} ${unidades[indice]}`
}
