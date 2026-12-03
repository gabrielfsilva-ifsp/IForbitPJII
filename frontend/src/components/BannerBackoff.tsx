import { useEffect, useState } from 'react'
import { RefreshCw } from 'lucide-react'
import { Botao } from './Botao'
import estilos from './BannerBackoff.module.css'

export interface BannerBackoffProps {
  esperarSegundos: number

  tentativa: number

  onCancelar: () => void
}

export default function BannerBackoff({
  esperarSegundos,
  tentativa,
  onCancelar,
}: BannerBackoffProps) {
  const [segundos, setSegundos] = useState(esperarSegundos)

  useEffect(() => {
    setSegundos(esperarSegundos)
    const intervalo = window.setInterval(() => {
      setSegundos((atual) => (atual <= 1 ? 0 : atual - 1))
    }, 1000)
    return () => window.clearInterval(intervalo)
  }, [esperarSegundos, tentativa])

  return (
    <div className={estilos.banner} role="status">
      <RefreshCw size={16} aria-hidden="true" className={estilos.icone} />
      <span className={estilos.texto}>
        Servidor ocupado — tentando de novo em{' '}
        <span className={estilos.digitos}>{segundos}</span>s, tentativa{' '}
        {tentativa} de 10
      </span>
      <Botao
        variante="secundario"
        onClick={onCancelar}
        className={estilos.acao}
      >
        Cancelar
      </Botao>
    </div>
  )
}
