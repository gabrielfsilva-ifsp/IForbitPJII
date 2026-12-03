import { Check, ExternalLink, Plus, Square } from 'lucide-react'
import type { FontePesquisa, SubtopicoPlano } from '../../api/tipos'
import BannerBackoff from '../../components/BannerBackoff'
import { MensagemMarkdown } from '../../components/MensagemMarkdown'
import { AcoesDownloadPesquisa } from './AcoesDownloadPesquisa'
import estilos from '../Pesquisa.module.css'
import { rotuloProgressoPesquisa } from './progresso'

const TERMINAIS = ['concluida', 'falha', 'abortada']
const ETAPAS = [
  { id: 'planejando', rotulo: 'Plano' },
  { id: 'pesquisando', rotulo: 'Fontes' },
  { id: 'redigindo', rotulo: 'Artigo' },
  { id: 'concluida', rotulo: 'Entrega' },
]
export interface ExecucaoView {
  id: string
  tema?: string
  estado: string
  plano: SubtopicoPlano[] | null
  angulo: string | null
  progresso: string | null
  fontes: FontePesquisa[]
  artigo: string
  erro: string | null
}

interface ExecucaoPesquisaProps {
  execucao: ExecucaoView
  backoff: { espera: number; tentativa: number } | null
  aoAbortar: (id: string) => void
  aoNova: () => void
}

export function ExecucaoPesquisa({ execucao, backoff, aoAbortar, aoNova }: ExecucaoPesquisaProps) {
  const terminal = TERMINAIS.includes(execucao.estado)
  const etapaAtual = execucao.estado === 'pendente'
    ? 0
    : Math.max(0, ETAPAS.findIndex((etapa) => etapa.id === execucao.estado))

  return (
    <section className={`${estilos.run} vidro`} aria-label="Execução da pesquisa" aria-busy={!terminal}>
      <header className={estilos.cabecalhoRun}>
        <div className={estilos.runTitulo}>
          <span className={estilos.eyebrow}>PIPELINE DOS AGENTES</span>
          <h2>{execucao.tema || 'Nova pesquisa'}</h2>
        </div>
        <span className={estilos.estado} data-estado={execucao.estado}>
          {rotuloProgressoPesquisa(execucao.estado)}
        </span>
      </header>
      <p className={estilos.srOnly} role="status">
        {rotuloProgressoPesquisa(execucao.estado)}
      </p>
      <ol className={estilos.etapas} aria-label="Etapas da pesquisa">
        {ETAPAS.map((etapa, indice) => {
          const concluida = execucao.estado === 'concluida' || indice < etapaAtual
          const ativa = !terminal && indice === etapaAtual
          return (
            <li key={etapa.id} data-concluida={concluida || undefined} data-ativa={ativa || undefined}>
              <span className={estilos.etapaNo}>{concluida ? <Check size={14} /> : indice + 1}</span>
              <span>{etapa.rotulo}</span>
            </li>
          )
        })}
      </ol>
      {backoff ? (
        <BannerBackoff
          esperarSegundos={backoff.espera}
          tentativa={backoff.tentativa}
          onCancelar={() => aoAbortar(execucao.id)}
        />
      ) : null}
      {execucao.progresso ? <p className={estilos.progresso}>{execucao.progresso}</p> : null}
      {execucao.angulo ? <p className={estilos.angulo}><strong>Recorte:</strong> {execucao.angulo}</p> : null}
      {execucao.plano ? (
        <div className={estilos.planoBloco}>
          <h3>Plano estruturado</h3>
          <ol className={estilos.plano}>
            {execucao.plano.map((subtopico, indice) => (
              <li key={`${subtopico.titulo}-${indice}`}>
                <span>{String(indice + 1).padStart(2, '0')}</span>
                <div><strong>{subtopico.titulo}</strong>{subtopico.justificativa ? <p>{subtopico.justificativa}</p> : null}</div>
              </li>
            ))}
          </ol>
        </div>
      ) : null}
      {execucao.fontes.length > 0 ? (
        <div className={estilos.fontesBloco}>
          <h3>Fontes coletadas <span>{execucao.fontes.length}</span></h3>
          <ol className={estilos.fontes}>
            {execucao.fontes.map((fonte, indice) => (
              <li key={`${fonte.url}-${indice}`}>
                <span>{indice + 1}</span>
                <a href={fonte.url} target="_blank" rel="noopener noreferrer">
                  {fonte.titulo}<ExternalLink size={13} aria-hidden="true" />
                </a>
              </li>
            ))}
          </ol>
        </div>
      ) : null}
      {execucao.erro ? <p className={estilos.erroForm} role="alert">{execucao.erro}</p> : null}
      {execucao.estado === 'abortada' ? <p className={estilos.aviso}>A execução foi abortada. O material parcial foi preservado.</p> : null}
      {execucao.artigo ? (
        <article className={estilos.artigo}>
          <MensagemMarkdown conteudo={execucao.artigo} variante="artigo" />
        </article>
      ) : execucao.estado === 'concluida' ? (
        <p className={estilos.aviso}>O artigo não ficou disponível nesta execução. Você pode iniciar uma nova pesquisa.</p>
      ) : null}
      <div className={estilos.acoesRun}>
        {!terminal && execucao.id ? (
          <button type="button" className={estilos.abortar} onClick={() => aoAbortar(execucao.id)}>
            <Square size={14} aria-hidden="true" /> Abortar
          </button>
        ) : null}
        {execucao.estado === 'concluida' && execucao.id ? <AcoesDownloadPesquisa pesquisaId={execucao.id} /> : null}
        {terminal ? (
          <button type="button" className={estilos.nova} onClick={aoNova}>
            <Plus size={16} aria-hidden="true" /> Nova pesquisa
          </button>
        ) : null}
      </div>
    </section>
  )
}
