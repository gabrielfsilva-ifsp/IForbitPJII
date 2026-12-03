import estilos from '../ProjetoDetalhe.module.css'

interface AtividadeCronograma {
  nome: string
  meses: number[]
}

const NOME_MESES = [
  'Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun',
  'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez',
]

function lerAtividades(cronograma: Record<string, unknown> | null): AtividadeCronograma[] {
  if (cronograma === null || typeof cronograma !== 'object') return []
  const bruto = (cronograma as { atividades?: unknown }).atividades
  if (!Array.isArray(bruto)) return []
  const atividades: AtividadeCronograma[] = []
  for (const item of bruto) {
    if (typeof item !== 'object' || item === null) continue
    const registro = item as Record<string, unknown>
    if (typeof registro.nome !== 'string') continue
    const meses = Array.isArray(registro.meses)
      ? registro.meses.filter((mes): mes is number => typeof mes === 'number')
      : []
    atividades.push({ nome: registro.nome, meses })
  }
  return atividades
}

function mesesParaTexto(meses: number[]): string {
  return [...meses]
    .sort((a, b) => a - b)
    .filter((mes) => mes >= 1 && mes <= 12)
    .map((mes) => NOME_MESES[mes - 1])
    .join(', ')
}

export function CronogramaProjeto({ cronograma }: { cronograma: Record<string, unknown> | null }) {
  const atividades = lerAtividades(cronograma)
  if (atividades.length === 0) {
    return <p className={estilos.secaoVazia}>O projeto ainda não definiu conteúdo para esta seção.</p>
  }

  return (
    <div className={estilos.cronogramaScroll}>
      <table className={estilos.tabela}>
        <thead>
          <tr>
            <th className={estilos.tabelaCelula}>Fase / Atividade</th>
            <th className={estilos.tabelaCelula}>Meses</th>
          </tr>
        </thead>
        <tbody>
          {atividades.map((atividade, indice) => (
            <tr key={`${atividade.nome}-${indice}`}>
              <td className={estilos.tabelaCelula}>{atividade.nome}</td>
              <td className={`${estilos.tabelaCelula} ${estilos.tabelaMeses}`}>
                {mesesParaTexto(atividade.meses)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
