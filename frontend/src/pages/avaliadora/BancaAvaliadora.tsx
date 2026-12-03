import type { CSSProperties } from 'react'
import { ClipboardCheck, FlaskConical, Lightbulb, MessagesSquare, Scale, Trash2 } from 'lucide-react'
import type { AvaliacaoDetalhe } from '../../api/tipos'
import { MensagemMarkdown } from '../../components/MensagemMarkdown'
import estilos from '../Avaliadora.module.css'

const PAPEIS = [
  { nome: 'Inovação & Impacto', descricao: 'Originalidade, relevância e alcance', icone: Lightbulb },
  { nome: 'Técnica & Metodologia', descricao: 'Método, fundamentação e evidências', icone: FlaskConical },
  { nome: 'Alinhamento & Comunicação', descricao: 'Clareza, formato e apresentação', icone: MessagesSquare },
]

export function BancaAvaliadora({
  avaliacao,
  aoApagar,
}: {
  avaliacao: AvaliacaoDetalhe
  aoApagar: (id: string) => void
}) {
  const emCurso = ['pendente', 'em_andamento'].includes(avaliacao.estado)
  const nota = avaliacao.nota_valor
  const percentual = nota === null ? 0 : Math.max(0, Math.min(100, nota * 10))
  const estiloNota = { '--nota-progresso': `${percentual}%` } as CSSProperties

  return (
    <section className={`${estilos.run} vidro`} aria-label="Banca avaliadora" aria-busy={emCurso}>
      <header className={estilos.cabecalhoRun}>
        <div>
          <span className={estilos.eyebrow}>BANCA BRAGANTEC</span>
          <h2>{avaliacao.projeto_nome ?? 'Projeto selecionado'}</h2>
        </div>
        <div className={estilos.statusGrupo}>
          <span className={estilos.rodada} data-modelo={avaliacao.modelo} title="Modelo desta avaliação">
            {avaliacao.modelo}
          </span>
          {emCurso || avaliacao.rodada > 0 ? <span className={estilos.rodada}>Rodada {avaliacao.rodada}</span> : null}
          <span className={estilos.estado} data-estado={avaliacao.estado}>
            {emCurso ? 'Discussão em andamento' : avaliacao.estado === 'concluida' ? 'Parecer concluído' : 'Avaliação interrompida'}
          </span>
        </div>
      </header>
      <p className={estilos.srOnly} role="status">
        {emCurso ? `Banca em discussão na rodada ${avaliacao.rodada}` : avaliacao.estado === 'concluida' ? 'Avaliação concluída' : 'Avaliação interrompida'}
      </p>
      <div className={estilos.palcoBanca}>
        <div className={estilos.nucleo} aria-hidden="true">
          <Scale size={25} />
          <span>PROJETO</span>
        </div>
        <ol className={estilos.assentos} aria-label="Avaliadores da banca">
          {PAPEIS.map((papel, indice) => {
            const Icone = papel.icone
            return (
              <li key={papel.nome} data-ativa={emCurso || undefined}>
                <span className={estilos.avatarAvaliador}><Icone size={21} aria-hidden="true" /></span>
                <span className={estilos.numeroAvaliador}>0{indice + 1}</span>
                <strong>{papel.nome}</strong>
                <p>{papel.descricao}</p>
              </li>
            )
          })}
        </ol>
      </div>
      {emCurso ? <p className={estilos.aviso}>A banca continua em segundo plano. Saia e volte quando quiser: a discussão fica persistida.</p> : null}
      {avaliacao.erro ? <p className={estilos.erroForm} role="alert">{avaliacao.erro}</p> : null}
      {avaliacao.estado === 'concluida' ? (
        <section className={estilos.resultado} aria-label="Resultado da avaliação">
          {nota !== null ? (
            <div className={estilos.anelNota} style={estiloNota} aria-label={`Nota ${nota.toFixed(1).replace('.', ',')} de 10`}>
              <div><strong>{nota.toFixed(1).replace('.', ',')}</strong><span>/10</span></div>
            </div>
          ) : null}
          <div className={estilos.parecer}>
            <span className={estilos.eyebrow}>PARECER CONSOLIDADO</span>
            <h3><ClipboardCheck size={19} aria-hidden="true" /> Convergência da banca</h3>
            {avaliacao.nota ? <p>{avaliacao.nota}</p> : <p>A avaliação foi concluída, mas o parecer textual não ficou disponível.</p>}
          </div>
        </section>
      ) : null}
      {!emCurso ? (
        <button type="button" className={estilos.apagar} onClick={() => aoApagar(avaliacao.id)}>
          <Trash2 size={15} aria-hidden="true" /> Apagar avaliação
        </button>
      ) : null}
      {avaliacao.discussao ? (
        <details className={estilos.transcript} open={emCurso}>
          <summary>Transcrição da discussão <span>ver falas e revisões</span></summary>
          <div className={estilos.transcriptConteudo}>
            <MensagemMarkdown conteudo={avaliacao.discussao} variante="artigo" />
          </div>
        </details>
      ) : null}
    </section>
  )
}
