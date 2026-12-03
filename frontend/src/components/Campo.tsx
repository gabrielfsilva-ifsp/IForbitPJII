import { useId } from 'react'
import type { InputHTMLAttributes, ReactNode } from 'react'
import estilos from './Campo.module.css'

export interface CampoProps extends InputHTMLAttributes<HTMLInputElement> {
  rotulo: ReactNode

  erro?: string | null
}

export function Campo({ rotulo, erro, className, id, ...resto }: CampoProps) {
  const idGerado = useId()
  const idFinal = id ?? idGerado

  const classes = [
    estilos.entrada,
    erro ? estilos.entradaErro : '',
    className ?? '',
  ]
    .filter(Boolean)
    .join(' ')

  return (
    <div className={estilos.grupo}>
      <label htmlFor={idFinal} className={estilos.rotulo}>
        {rotulo}
      </label>
      <input id={idFinal} className={classes} aria-invalid={erro ? true : undefined} {...resto} />
      {erro ? <p className={estilos.erro}>{erro}</p> : null}
    </div>
  )
}
