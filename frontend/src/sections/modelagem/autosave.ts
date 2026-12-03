export interface FilaAutosave<T> {
  agendar: (valor: T) => void
  cancelar: () => void
}

export function criarFilaAutosave<T>(
  salvar: (valor: T) => Promise<void>,
  atrasoMs = 800,
): FilaAutosave<T> {
  let temporizador: ReturnType<typeof setTimeout> | null = null
  let pendente: T | null = null
  let salvando = false

  async function drenar() {
    if (salvando || pendente === null) return
    const valor = pendente
    pendente = null
    salvando = true
    try {
      await salvar(valor)
    } finally {
      salvando = false
      if (pendente !== null) agendar(pendente)
    }
  }

  function agendar(valor: T) {
    pendente = valor
    if (temporizador !== null) clearTimeout(temporizador)
    temporizador = setTimeout(() => {
      temporizador = null
      void drenar()
    }, atrasoMs)
  }

  function cancelar() {
    if (temporizador !== null) clearTimeout(temporizador)
    temporizador = null
    pendente = null
  }

  return { agendar, cancelar }
}
