import { useNavigate } from 'react-router'
import { useQueryClient } from '@tanstack/react-query'
import { apiChamada } from '../api/cliente'
import type { RespostaProjetos } from '../api/tipos'

export type SecaoProjeto = 'tarefas' | 'diario' | 'documentos' | 'modelagem'

export function useIrParaSecaoProjeto() {
  const navegar = useNavigate()
  const queryCliente = useQueryClient()

  return async function irParaSecaoProjeto(secao: SecaoProjeto): Promise<void> {
    let projetos: RespostaProjetos['como_lider'] = []
    try {
      const resposta = await queryCliente.fetchQuery({
        queryKey: ['projetos'],
        queryFn: () =>
          apiChamada<RespostaProjetos>('/api/projetos', { semRedirect: true }),
        staleTime: 30_000,
      })
      projetos = [...resposta.como_lider, ...resposta.participando]
    } catch {
      navegar('/projetos')
      return
    }

    if (projetos.length === 0) {
      navegar('/projetos')
      return
    }

    const maisRecente = projetos.reduce((melhor, atual) => {
      const dataMelhor = melhor.atualizado_em ?? melhor.criado_em ?? ''
      const dataAtual = atual.atualizado_em ?? atual.criado_em ?? ''
      return dataAtual > dataMelhor ? atual : melhor
    })
    navegar(`/projetos/${maisRecente.id}`, { state: { rolarPara: secao } })
  }
}
