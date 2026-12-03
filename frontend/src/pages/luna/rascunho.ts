import type { NivelPensamento } from '../../api/tipos'

const NIVEIS_CONHECIDOS: NivelPensamento[] = ['low', 'medium', 'high', 'max', 'xhigh']

export function extrairRascunhoLuna(estado: unknown): string {
  if (estado === null || typeof estado !== 'object' || !('rascunho' in estado)) {
    return ''
  }
  const rascunho = (estado as { rascunho?: unknown }).rascunho
  return typeof rascunho === 'string' ? rascunho : ''
}

export function extrairModeloLuna(estado: unknown): string {
  if (estado === null || typeof estado !== 'object' || !('modelo' in estado)) {
    return ''
  }
  const modelo = (estado as { modelo?: unknown }).modelo
  return typeof modelo === 'string' ? modelo : ''
}

export function extrairNivelLuna(estado: unknown): NivelPensamento | null {
  if (estado === null || typeof estado !== 'object' || !('nivel' in estado)) {
    return null
  }
  const nivel = (estado as { nivel?: unknown }).nivel
  return NIVEIS_CONHECIDOS.includes(nivel as NivelPensamento)
    ? (nivel as NivelPensamento)
    : null
}
