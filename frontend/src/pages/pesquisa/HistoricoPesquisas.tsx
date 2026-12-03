import { ArrowUpRight, Orbit } from 'lucide-react'
import type { PesquisaResumo } from '../../api/tipos'
import estilos from '../Pesquisa.module.css'

const ROTULO_ESTADO: Record<string, string> = {
  pendente: 'Na fila',
  planejando: 'Planejando',
  pesquisando: 'Pesquisando',
  redigindo: 'Redigindo',
  concluida: 'Concluída',
  falha: 'Falhou',
  abortada: 'Abortada',
}

interface HistoricoPesquisasProps {
  runs: PesquisaResumo[]
  aoAbrir: (id: string) => void
}

export function HistoricoPesquisas({ runs, aoAbrir }: HistoricoPesquisasProps) {
  return (
    <section className={`${estilos.historico} vidroLeve`} aria-labelledby="titulo-historico">
      <div className={estilos.historicoCabecalho}>
        <div>
          <span className={estilos.eyebrow}>ARQUIVO DE MISSÕES</span>
          <h2 id="titulo-historico" className={estilos.historicoTitulo}>Suas pesquisas</h2>
        </div>
        <span className={estilos.totalRuns}>{runs.length}</span>
      </div>
      {runs.length === 0 ? (
        <div className={estilos.vazio}>
          <Orbit size={24} aria-hidden="true" />
          <strong>Nenhuma pesquisa por aqui ainda.</strong>
          <p>Escreva um tema para montar sua primeira equipe de agentes.</p>
        </div>
      ) : (
        <ul className={estilos.lista}>
          {runs.map((pesquisa) => (
            <li key={pesquisa.id}>
              <button type="button" className={estilos.itemHistorico} onClick={() => aoAbrir(pesquisa.id)}>
                <span className={estilos.itemTema}>{pesquisa.tema}</span>
                <span className={estilos.itemEstado} data-estado={pesquisa.estado}>
                  {ROTULO_ESTADO[pesquisa.estado] ?? pesquisa.estado}
                </span>
                <ArrowUpRight size={16} className={estilos.itemSeta} aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
