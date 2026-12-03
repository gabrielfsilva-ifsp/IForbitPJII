import type { ButtonHTMLAttributes, ReactNode } from 'react'
import estilos from './Botao.module.css'

export interface BotaoProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variante?: 'primario' | 'secundario' | 'perigo'

  bloqueia?: boolean

  carregando?: boolean
  children: ReactNode
}

export function Botao({
  variante = 'primario',
  bloqueia = false,
  carregando = false,
  className,
  disabled,
  children,
  ...resto
}: BotaoProps) {
  const classes = [
    estilos.btn,
    estilos[variante],
    bloqueia ? estilos.bloqueia : '',
    className ?? '',
  ]
    .filter(Boolean)
    .join(' ')

  return (
    <button
      className={classes}
      disabled={disabled || carregando}
      aria-busy={carregando || undefined}
      {...resto}
    >
      {children}
    </button>
  )
}
