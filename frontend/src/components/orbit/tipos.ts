export type ExpressaoOrbit =
  | 'feliz'
  | 'empolgado'
  | 'curioso'
  | 'pensativo'
  | 'nerd'
  | 'orgulhoso'
  | 'brincalhao'
  | 'sonolento'
  | 'focado'
  | 'surpreso'
  | 'apaixonado'

export type ModoOrbit = 'canto' | 'hero'

export interface MascoteOrbitProps {
  expressao?: ExpressaoOrbit
  frases?: string[]
  modo?: ModoOrbit
  tamanho?: number
}
