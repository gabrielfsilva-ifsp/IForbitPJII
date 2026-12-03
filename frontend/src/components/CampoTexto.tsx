import { useId } from 'react'
import type { ReactNode, TextareaHTMLAttributes } from 'react'
import estilos from './CampoTexto.module.css'

export interface CampoTextoProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  rotulo: ReactNode

  erro?: string | null

  hint?: string | null

  rotuloAcao?: ReactNode
}

export function CampoTexto({
  rotulo,
  erro,
  hint,
  rotuloAcao,
  className,
  id,
  rows,
  ...resto
}: CampoTextoProps) {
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
      {rotuloAcao ? (
        <div className={estilos.rotuloLinha}>
          <label htmlFor={idFinal} className={estilos.rotulo}>
            {rotulo}
          </label>
          {rotuloAcao}
        </div>
      ) : (
        <label htmlFor={idFinal} className={estilos.rotulo}>
          {rotulo}
        </label>
      )}
      <textarea
        id={idFinal}
        rows={rows ?? 4}
        className={classes}
        aria-invalid={erro ? true : undefined}
        {...resto}
      />
      {hint && !erro ? <p className={estilos.hint}>{hint}</p> : null}
      {erro ? <p className={estilos.erro}>{erro}</p> : null}
    </div>
  )
}
