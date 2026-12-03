import type { CatalogoModelo } from '../api/tipos'

interface SeletorModeloProps {
  id: string
  modelo: string
  catalogo: CatalogoModelo[]
  aoMudar: (modelo: string) => void
  rotulo?: string
  disabled?: boolean
  className?: string
  rotuloClassName?: string
  fallback?: { id: string; nome: string }
}

export function SeletorModelo({
  id,
  modelo,
  catalogo,
  aoMudar,
  rotulo = 'Modelo',
  disabled = false,
  className,
  rotuloClassName,
  fallback = { id: 'gemini4', nome: 'Gemini 4 Hydrogen' },
}: SeletorModeloProps) {
  return (
    <label className={rotuloClassName} htmlFor={id}>
      {rotulo}
      <select
        id={id}
        className={className}
        value={modelo}
        disabled={disabled}
        onChange={(evento) => aoMudar(evento.target.value)}
      >
        {catalogo.length === 0 ? (
          <option value={fallback.id}>{fallback.nome}</option>
        ) : null}
        {catalogo.map((item) => (
          <option key={item.id} value={item.id}>{item.nome_exibicao}</option>
        ))}
      </select>
    </label>
  )
}
