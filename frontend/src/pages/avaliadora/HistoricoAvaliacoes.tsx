import { ArrowUpRight, Loader2, Scale } from 'lucide-react'
import type { AvaliacaoResumo } from '../../api/tipos'
import estilos from '../Avaliadora.module.css'

const formatarData = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short' })

export function HistoricoAvaliacoes({
  avaliacoes,
  aoAbrir,
}: {
  avaliacoes: AvaliacaoResumo[]
  aoAbrir: (id: string) => void
}) {
  return (
    <section className={`${estilos.historico} vidroLeve`} aria-labelledby="titulo-avaliacoes">
      <div className={estilos.historicoCabecalho}>
        <div>
          <span className={estilos.eyebrow}>BANCAS ANTERIORES</span>
          <h2 id="titulo-avaliacoes" className={estilos.historicoTitulo}>Suas avaliações</h2>
        </div>
        <span className={estilos.total}>{avaliacoes.length}</span>
      </div>
      {avaliacoes.length === 0 ? (
        <div className={estilos.vazio}>
          <Scale size={24} aria-hidden="true" />
          <strong>Nenhuma avaliação ainda.</strong>
          <p>Escolha um projeto para reunir sua primeira banca.</p>
        </div>
      ) : (
        <ul className={estilos.lista}>
          {avaliacoes.map((avaliacao) => {
            const ativa = ['pendente', 'em_andamento'].includes(avaliacao.estado)
            return (
              <li key={avaliacao.id}>
                <button type="button" className={estilos.itemHistorico} onClick={() => aoAbrir(avaliacao.id)}>
                  <span className={estilos.itemPrincipal}>
                    <strong>{avaliacao.projeto_nome ?? 'Projeto'}</strong>
                    <span>{avaliacao.criado_em ? formatarData.format(new Date(avaliacao.criado_em)) : '-'}</span>
                  </span>
                  <span className={estilos.itemEstado} data-estado={avaliacao.estado}>
                    {ativa ? <Loader2 size={13} className={estilos.girando} aria-hidden="true" /> : null}
                    {avaliacao.nota_valor !== null
                      ? `Nota ${avaliacao.nota_valor.toFixed(1).replace('.', ',')}`
                      : ativa ? `Rodada ${avaliacao.rodada}` : 'Interrompida'}
                  </span>
                  <ArrowUpRight size={16} className={estilos.itemSeta} aria-hidden="true" />
                </button>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
