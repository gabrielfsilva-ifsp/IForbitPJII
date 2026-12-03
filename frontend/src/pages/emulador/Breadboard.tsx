import { useState } from 'react'
import estilos from '../Emulador.module.css'
import { validarConexaoBreadboard } from './executorPython'

interface BreadboardProps {
  gpio: Record<number, boolean>
}

const PINOS_LED = ['GPIO2', 'GPIO13', 'GND', 'VCC']
const PINOS_BOTAO = ['GPIO4', 'GPIO0', 'GND', 'VCC']

export function Breadboard({ gpio }: BreadboardProps) {
  const [pinoLed, setPinoLed] = useState('GPIO2')
  const [pinoBotao, setPinoBotao] = useState('GPIO4')
  const [pressionado, setPressionado] = useState(false)
  const erro = validarConexaoBreadboard(pinoLed, pinoBotao)
  const numeroLed = Number(pinoLed.replace('GPIO', ''))
  const aceso = !erro && gpio[numeroLed] === true

  return (
    <div className={estilos.breadboard} aria-label="Breadboard didática">
      <div className={estilos.trilhas} aria-hidden="true">
        <span>VCC</span><span>GND</span>
      </div>
      <div className={estilos.circuito}>
        <div className={estilos.componente}>
          <span
            className={aceso ? estilos.ledAceso : estilos.ledApagado}
            role="img"
            aria-label={aceso ? 'LED aceso' : 'LED apagado'}
          />
          <strong>LED</strong>
          <label className={estilos.campo}>
            Pino do LED
            <select
              className={estilos.campoTexto}
              value={pinoLed}
              onChange={(evento) => setPinoLed(evento.target.value)}
            >
              {PINOS_LED.map((pino) => <option key={pino}>{pino}</option>)}
            </select>
          </label>
          <small>LED → {pinoLed} · resistor → GND</small>
        </div>
        <div className={estilos.componente}>
          <button
            type="button"
            className={pressionado ? estilos.botaoPressionado : estilos.botaoBreadboard}
            aria-pressed={pressionado}
            onClick={() => setPressionado((atual) => !atual)}
          >
            Botão
          </button>
          <label className={estilos.campo}>
            Pino do botão
            <select
              className={estilos.campoTexto}
              value={pinoBotao}
              onChange={(evento) => setPinoBotao(evento.target.value)}
            >
              {PINOS_BOTAO.map((pino) => <option key={pino}>{pino}</option>)}
            </select>
          </label>
          <small>{pressionado ? 'Pressionado' : 'Solto'} · {pinoBotao} ↔ GND</small>
        </div>
      </div>
      {erro ? <p className={estilos.erroCircuito} role="alert">{erro}</p> : null}
    </div>
  )
}
