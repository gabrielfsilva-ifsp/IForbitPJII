export interface ResultadoPython {
  serial: string[]
  gpio: Record<number, boolean>
  erro?: string
}

export interface ExecutorPython {
  executar: (codigo: string) => Promise<ResultadoPython>
  parar: () => void
}

export function interpretarPythonFake(codigo: string): ResultadoPython {
  const serial: string[] = []
  const gpio: Record<number, boolean> = {}
  const pinoLed = Number(
    codigo.match(/led\s*=\s*Pin\(\s*(\d+)/)?.[1] ?? 2,
  )

  for (const linha of codigo.split(/\r?\n/u)) {
    const impressao = linha.match(/print\s*\(\s*(["'])(.*?)\1\s*\)/)
    if (impressao) serial.push(impressao[2])
    if (/led\.on\s*\(\s*\)/.test(linha)) gpio[pinoLed] = true
    if (/led\.off\s*\(\s*\)/.test(linha)) gpio[pinoLed] = false
    const valor = linha.match(/led\.value\s*\(\s*([01])\s*\)/)
    if (valor) gpio[pinoLed] = valor[1] === '1'
  }
  return { serial, gpio }
}

export function validarConexaoBreadboard(
  led: string,
  botao: string,
): string | null {
  if (led === botao) {
    return 'Conexão inválida: LED e botão não podem usar o mesmo pino.'
  }
  if (!led.startsWith('GPIO')) {
    return 'Conexão inválida: o LED precisa de um GPIO, não de GND/VCC.'
  }
  if (!botao.startsWith('GPIO') && botao !== 'GND') {
    return 'Conexão inválida: o botão precisa de GPIO ou GND, não de VCC.'
  }
  return null
}

export function criarExecutorPythonFake(): ExecutorPython {
  let cancelado = false
  return {
    async executar(codigo: string): Promise<ResultadoPython> {
      cancelado = false
      const resultado = interpretarPythonFake(codigo)
      if (cancelado) {
        return { serial: [], gpio: {}, erro: 'Execução interrompida.' }
      }
      return resultado
    },
    parar() {
      cancelado = true
    },
  }
}
