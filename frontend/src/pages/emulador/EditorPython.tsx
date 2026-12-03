import { useState } from 'react'
import { Play, Square, TerminalSquare } from 'lucide-react'
import { Botao } from '../../components/Botao'
import estilos from '../Emulador.module.css'
import { Breadboard } from './Breadboard'
import { criarExecutorPythonFake } from './executorPython'
import type { ExecutorPython } from './executorPython'

const CODIGO_INICIAL = `from machine import Pin

led = Pin(2, Pin.OUT)
print("ok")
led.on()
`

interface EditorPythonProps {
  executor?: ExecutorPython
}

export function EditorPython({ executor = criarExecutorPythonFake() }: EditorPythonProps) {
  const [codigo, setCodigo] = useState(CODIGO_INICIAL)
  const [serial, setSerial] = useState<string[]>([])
  const [gpio, setGpio] = useState<Record<number, boolean>>({})
  const [erro, setErro] = useState('')
  const [rodando, setRodando] = useState(false)

  async function aoExecutar() {
    setRodando(true)
    setErro('')
    try {
      const resultado = await executor.executar(codigo)
      setSerial(resultado.serial)
      setGpio(resultado.gpio)
      setErro(resultado.erro ?? '')
    } catch {
      setErro('Não foi possível executar o código didático.')
    } finally {
      setRodando(false)
    }
  }

  function aoParar() {
    executor.parar()
    setRodando(false)
    setErro('Execução interrompida.')
  }

  return (
    <section className={estilos.cartao} aria-label="Laboratório Python e breadboard">
      <h2 className={estilos.tituloCartao}>Python + breadboard</h2>
      <p className={estilos.subtitulo}>
        Executor didático local, sem runtime externo e sem cobertura completa de MicroPython.
      </p>
      <label className={estilos.campo} htmlFor="editor-python">Editor Python</label>
      <textarea
        id="editor-python"
        className={estilos.editorPython}
        value={codigo}
        onChange={(evento) => setCodigo(evento.target.value)}
        spellCheck={false}
        rows={10}
      />
      <div className={estilos.acoes}>
        <Botao variante="primario" onClick={() => void aoExecutar()} disabled={rodando}>
          <Play size={16} aria-hidden="true" /> Executar
        </Botao>
        <Botao variante="perigo" onClick={aoParar} disabled={!rodando}>
          <Square size={16} aria-hidden="true" /> Parar
        </Botao>
      </div>
      {erro ? <p className={estilos.erroCircuito} role="alert">{erro}</p> : null}
      <div>
        <h3 className={estilos.tituloConsolePython}>
          <TerminalSquare size={15} aria-hidden="true" /> Console serial Python
        </h3>
        <pre className={estilos.consolePython} aria-live="polite">
          {serial.length > 0 ? serial.join('\n') : 'Sem saída serial.'}
        </pre>
      </div>
      <Breadboard gpio={gpio} />
    </section>
  )
}
