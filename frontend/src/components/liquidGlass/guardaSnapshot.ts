export interface ElementoConectado {
  isConnected: boolean
}

export interface ElementoComDimensoes {
  getBoundingClientRect(): { width: number; height: number }
}

export function snapshotSaudavel(
  conteudo: ElementoConectado | null,
  canvas: ElementoComDimensoes | null,
): boolean {
  if (!conteudo?.isConnected || !canvas) return false
  const { width, height } = canvas.getBoundingClientRect()
  return width > 0 && height > 0
}
