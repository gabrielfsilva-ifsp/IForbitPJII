import { useQuery } from '@tanstack/react-query'
import { HeartPulse } from 'lucide-react'
import { apiChamada } from '../api/cliente'
import estilos from './CardSaude.module.css'

interface RespostaHealthz {
  status?: string
  erro?: string
}

export function CardSaude() {
  const consulta = useQuery({
    queryKey: ['healthz'],
    queryFn: () => apiChamada<RespostaHealthz>('/api/healthz'),
    refetchInterval: 30_000,
    retry: false,
  })

  const operacional = consulta.isSuccess && consulta.data?.status === 'ok'

  const classeEstado = consulta.isPending
    ? estilos.pendente
    : operacional
      ? estilos.ok
      : estilos.falha

  const textoEstado = consulta.isPending
    ? 'Verificando…'
    : operacional
      ? 'Operacional'
      : 'Indisponível'

  return (
    <div className={`${estilos.card} ${classeEstado}`} role="status">
      <span className={estilos.ponto} aria-hidden="true" />
      <span className={estilos.rotulo}>
        <HeartPulse size={14} className={estilos.icone} aria-hidden="true" />
        Saúde do sistema
      </span>
      <span className={estilos.valor}>{textoEstado}</span>
    </div>
  )
}
