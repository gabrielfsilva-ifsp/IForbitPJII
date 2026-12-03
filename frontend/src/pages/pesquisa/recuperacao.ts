import type { FontePesquisa, SubtopicoPlano } from '../../api/tipos'

export interface RunEmCurso {
  pesquisaId: string
  estado: string
  plano: SubtopicoPlano[] | null
  angulo: string | null
  progresso: string | null
  fontes: FontePesquisa[]
  artigo: string
  erro: string | null
}

export function recuperarFalhaStream(
  run: RunEmCurso | null,
  mensagem: string,
): RunEmCurso | null {
  if (!run?.pesquisaId) return null
  return {
    ...run,
    estado: 'falha',
    erro: run.erro ?? mensagem,
  }
}
