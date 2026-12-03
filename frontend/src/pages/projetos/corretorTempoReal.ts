export interface AgendadorCorrecao {
  agendar: (chave: string, texto: string) => void
  cancelar: (chave?: string) => void
}

export function criarAgendadorCorrecao(
  verificar: (chave: string, texto: string, sinal: AbortSignal) => Promise<void>,
  atrasoMs = 700,
): AgendadorCorrecao {
  const temporizadores = new Map<string, ReturnType<typeof setTimeout>>()
  const controladores = new Map<string, AbortController>()

  function cancelarCampo(chave: string) {
    const temporizador = temporizadores.get(chave)
    if (temporizador) clearTimeout(temporizador)
    temporizadores.delete(chave)
    controladores.get(chave)?.abort()
    controladores.delete(chave)
  }

  function agendar(chave: string, texto: string) {
    cancelarCampo(chave)
    if (texto.trim() === '') return
    const controlador = new AbortController()
    controladores.set(chave, controlador)
    temporizadores.set(chave, setTimeout(() => {
      temporizadores.delete(chave)
      controladores.delete(chave)
      void verificar(chave, texto, controlador.signal).catch(() => {})
    }, atrasoMs))
  }

  function cancelar(chave?: string) {
    if (chave !== undefined) {
      cancelarCampo(chave)
      return
    }
    for (const campo of [...temporizadores.keys(), ...controladores.keys()]) {
      cancelarCampo(campo)
    }
  }

  return { agendar, cancelar }
}
