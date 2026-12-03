import type { NivelPensamento } from '../api/tipos'
import { NIVEIS_FALLBACK, ROTULO_NIVEL } from '../pages/luna/modelos'

interface SeletorNivelProps {
  id: string
  nivel: NivelPensamento
  niveis: NivelPensamento[]
  aoMudar: (nivel: NivelPensamento) => void
  rotulo?: string
  disabled?: boolean
  className?: string
  rotuloClassName?: string
}

export function SeletorNivel({
  id,
  nivel,
  niveis,
  aoMudar,
  rotulo = 'Raciocínio',
  disabled = false,
  className,
  rotuloClassName,
}: SeletorNivelProps) {
  const opcoes = niveis.length > 0 ? niveis : NIVEIS_FALLBACK
  return (
    <label className={rotuloClassName} htmlFor={id}>
      {rotulo}
      <select
        id={id}
        className={className}
        value={nivel}
        disabled={disabled}
        onChange={(evento) => aoMudar(evento.target.value as NivelPensamento)}
      >
        {opcoes.map((opcao) => (
          <option key={opcao} value={opcao}>{ROTULO_NIVEL[opcao] ?? opcao}</option>
        ))}
      </select>
    </label>
  )
}
