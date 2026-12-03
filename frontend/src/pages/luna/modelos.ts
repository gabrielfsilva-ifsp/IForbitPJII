import { Atom, Brain, Flame, Moon, Sparkles, Zap } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { NivelPensamento } from '../../api/tipos'

export const MODELO_PADRAO = 'gemini4'

export const NIVEL_PADRAO: NivelPensamento = 'high'

export const NIVEIS_FALLBACK: NivelPensamento[] = ['low', 'medium', 'high', 'max', 'xhigh']

export const ROTULO_NIVEL: Record<string, string> = {
  low: 'Básico',
  medium: 'Médio',
  high: 'Avançado',
  max: 'Máximo',
  xhigh: 'Extremo',
}

export const ROTULO_NIVEL_COMPLETO: Record<string, string> = {
  low: 'Básico (Rápido)',
  medium: 'Médio (Equilibrado)',
  high: 'Avançado (Profundo)',
  max: 'Máximo (Exaustivo)',
  xhigh: 'Extremo (Raciocínio máximo)',
}

export const ICONE_NIVEL: Record<NivelPensamento, LucideIcon> = {
  low: Zap,
  medium: Brain,
  high: Sparkles,
  max: Flame,
  xhigh: Flame,
}

export const ICONE_MODELO: Record<string, LucideIcon> = {
  gemini4: Sparkles,
  gemma: Atom,
  kimi: Moon,
  nemotron: Atom,
}

export const ICONE_MODELO_PADRAO: LucideIcon = Sparkles

const ACCEPT_CAPABILIDADE: Record<string, string> = {
  texto:
    '.txt,.md,.markdown,.json,.csv,.html,.css,.xml,.yaml,.yml,.sql,' +
    '.sh,.toml,.ini,.cfg,.log,.tex,.py,.js,.jsx,.ts,.tsx',
  imagem: 'image/png,image/jpeg,image/gif,image/webp,image/bmp,image/heic,image/avif',
  video: 'video/mp4,video/webm,video/quicktime,video/x-m4v,video/x-msvideo,video/x-matroska',
}

export function resolverNiveis(
  niveis?: readonly string[] | null,
): NivelPensamento[] {
  const conhecidos = (niveis ?? []).filter((nivel): nivel is NivelPensamento =>
    Object.prototype.hasOwnProperty.call(ROTULO_NIVEL, nivel),
  )
  return conhecidos.length > 0 ? conhecidos : [...NIVEIS_FALLBACK]
}

export function resolverNivel(
  nivel: string | null | undefined,
  disponiveis: readonly string[],
): NivelPensamento {
  if (
    nivel &&
    disponiveis.includes(nivel) &&
    Object.prototype.hasOwnProperty.call(ROTULO_NIVEL, nivel)
  ) {
    return nivel as NivelPensamento
  }
  return NIVEL_PADRAO
}

export function definirAccept(arquivosPermitidos: string[]): string {
  const categorias = new Set(['texto', ...arquivosPermitidos])
  return [...categorias]
    .map((categoria) => ACCEPT_CAPABILIDADE[categoria] ?? '')
    .filter((accept) => accept !== '')
    .join(',')
}
