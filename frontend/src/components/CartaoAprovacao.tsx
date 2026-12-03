import { useState } from 'react'
import { apiChamada } from '../api/cliente'
import type { PedidoAprovacao } from '../api/tipos'
import { Botao } from './Botao'
import { MensagemMarkdown } from './MensagemMarkdown'
import { CircleCheck, CircleX, CircleAlert, ShieldCheck, Loader2 } from 'lucide-react'
import estilos from './CartaoAprovacao.module.css'

type EstadoCartao = 'pendente' | 'gravando' | 'aprovado' | 'recusado' | 'erro' | 'obsoleto'

interface CartaoAprovacaoProps {
  pedido: PedidoAprovacao

  onResolucao: (decisao: 'aprovar' | 'recusar' | 'obsoleto') => void
}

const ROTULO_ALVO: Record<string, string> = {
  documentos: 'Documentos do projeto',
  diario: 'Diário de bordo',
  tarefas: 'Tarefas Orbit',
  modelos: 'Modelagem',
  historias: 'Histórias de usuário',
}

export function CartaoAprovacao({ pedido, onResolucao }: CartaoAprovacaoProps) {
  const [estado, setEstado] = useState<EstadoCartao>('pendente')
  const [erroPost, setErroPost] = useState<string | null>(null)

  const alvoLabel = ROTULO_ALVO[pedido.alvo] ?? pedido.alvo

  const ehPendente = estado === 'pendente'
  const ehGravando = estado === 'gravando'
  const ehAprovado = estado === 'aprovado'
  const ehRecusado = estado === 'recusado'
  const ehErro = estado === 'erro'
  const ehObsoleto = estado === 'obsoleto'
  const mostrarPreview = ehPendente || ehGravando || ehErro
  const mostrarAcoes = ehPendente || ehErro

  async function decidir(decisao: 'aprovar' | 'recusar'): Promise<void> {
    setEstado('gravando')
    setErroPost(null)
    try {
      await apiChamada(`/api/luna/aprovacoes/${pedido.pedido_id}`, {
        metodo: 'POST',
        corpo: { decisao },
      })
      setEstado(decisao === 'aprovar' ? 'aprovado' : 'recusado')
      onResolucao(decisao)
    } catch (erro: any) {
      if (erro.status === 409 && erro.codigo === 'CONFLITO' && erro.obsoleto) {
        setEstado('obsoleto')
        onResolucao('obsoleto')
        return
      }

      setEstado('pendente')
      setErroPost('Não foi possível registrar a decisão. Tente novamente.')
    }
  }

  return (
    <div className={estilos.cartao} aria-busy={ehGravando}>
      <div className={estilos.label}>
        <ShieldCheck size={16} aria-hidden="true" />
        <span>Aprovação necessária</span>
      </div>
      <p className={estilos.explicacao}>
        A Luna quer gravar em {alvoLabel}. Nada é escrito sem a sua aprovação.
      </p>
      <div className={estilos.corpo}>
        {mostrarPreview ? (
          <>
            {pedido.preview.formato === 'imagem' && pedido.preview.url ? (
              <img
                src={pedido.preview.url}
                alt="Prévia do conteúdo"
                className={estilos.previewImagem}
              />
            ) : pedido.preview.formato === 'estruturado' ? (
              <div className={estilos.previewEstruturado}>
                <div className={estilos.previewEstruturadoRow}>
                  <span className={estilos.previewEstruturadoLabel}>Projeto</span>
                  <span className={estilos.previewEstruturadoValor}>
                    {pedido.preview.projeto?.nome ?? '—'}
                  </span>
                  {pedido.preview.historia_sugerida && (
                    <span
                      className={estilos.previewEstruturadoSugestao}
                      title="Sugerido pela Luna"
                    >
                      sugerido
                    </span>
                  )}
                </div>
                <div className={estilos.previewEstruturadoRow}>
                  <span className={estilos.previewEstruturadoLabel}>Título</span>
                  <span className={estilos.previewEstruturadoValor}>
                    {pedido.preview.titulo}
                  </span>
                </div>
                <div className={estilos.previewEstruturadoRow}>
                  <span className={estilos.previewEstruturadoLabel}>Descrição</span>
                  <span className={estilos.previewEstruturadoValor}>
                    {pedido.preview.descricao || '—'}
                  </span>
                </div>
                <div className={estilos.previewEstruturadoRow}>
                  <span className={estilos.previewEstruturadoLabel}>História</span>
                  <span className={estilos.previewEstruturadoValor}>
                    {pedido.preview.historia ? (
                      <>
                        {pedido.preview.historia.codigo} —{' '}
                        {pedido.preview.historia.titulo}
                      </>
                    ) : '—'}
                  </span>
                  {pedido.preview.historia_sugerida && (
                    <span
                      className={estilos.previewEstruturadoSugestao}
                      title="Sugerido pela Luna"
                    >
                      sugerido
                    </span>
                  )}
                </div>
                <div className={estilos.previewEstruturadoRow}>
                  <span className={estilos.previewEstruturadoLabel}>Responsáveis</span>
                  <span className={estilos.previewEstruturadoValor}>
                    {pedido.preview.responsaveis.length > 0 ? (
                      pedido.preview.responsaveis.map((r) => r.nome).join(', ')
                    ) : '—'}
                  </span>
                  {pedido.preview.responsaveis_sugeridos && (
                    <span
                      className={estilos.previewEstruturadoSugestao}
                      title="Sugerido pela Luna"
                    >
                      sugerido
                    </span>
                  )}
                </div>
                <div className={estilos.previewEstruturadoRow}>
                  <span className={estilos.previewEstruturadoLabel}>Prioridade</span>
                  <span className={estilos.previewEstruturadoValor}>
                    {pedido.preview.prioridade}
                  </span>
                </div>
                <div className={estilos.previewEstruturadoRow}>
                  <span className={estilos.previewEstruturadoLabel}>Prazo</span>
                  <span className={estilos.previewEstruturadoValor}>
                    {pedido.preview.prazo ? (
                      <span>
                        {new Date(pedido.preview.prazo).toLocaleDateString(
                          'pt-BR'
                        )}
                      </span>
                    ) : '—'}
                  </span>
                </div>
                <div className={estilos.previewEstruturadoRow}>
                  <span className={estilos.previewEstruturadoLabel}>Coluna de destino</span>
                  <span className={estilos.previewEstruturadoValor}>
                    {pedido.preview.coluna_destino}
                  </span>
                </div>
                {pedido.preview.acao === 'mover' && (
                  <>
                    <div className={estilos.previewEstruturadoRow}>
                      <span className={estilos.previewEstruturadoLabel}>Tarefa</span>
                      <span className={estilos.previewEstruturadoValor}>
                        {pedido.preview.tarefa?.titulo ?? '—'}
                      </span>
                    </div>
                    <div className={estilos.previewEstruturadoRow}>
                      <span className={estilos.previewEstruturadoLabel}>Transição</span>
                      <span className={estilos.previewEstruturadoValor}>
                        <span className={estilos.previewEstruturadoBadgeColuna}>
                          {pedido.preview.coluna_atual ?? '—'}
                        </span>
                        <span className={estilos.previewEstruturadoSeta}>
                          →
                        </span>
                        <span className={estilos.previewEstruturadoBadgeColuna}>
                          {pedido.preview.coluna_destino}
                        </span>
                      </span>
                    </div>
                  </>
                )}
              </div>
            ) : (
              <div className={estilos.previewTexto}>
                <MensagemMarkdown
                  conteudo={pedido.preview.conteudo ?? pedido.resumo}
                  className={estilos.markdown}
                />
                {pedido.preview.total_caracteres !== undefined &&
                  pedido.preview.total_caracteres > 200 ? (
                    <p className={estilos.truncamento}>
                      Prévia truncada — o conteúdo completo tem{' '}
                      {pedido.preview.total_caracteres} caracteres.
                    </p>
                  ) : null}
              </div>
            )}
            {erroPost ? (
              <p className={estilos.erroInline} role="alert">
                {erroPost}
              </p>
            ) : null}
          </>
        ) : null}

        {ehAprovado ? (
          <div className={`${estilos.resolved} ${estilos.resolvedAprovado}`}>
            <CircleCheck size={16} aria-hidden="true" />
            <span>Aprovado — gravado em {alvoLabel}.</span>
          </div>
        ) : null}
        {ehRecusado ? (
          <div className={`${estilos.resolved} ${estilos.resolvedRecusado}`}>
            <CircleX size={16} aria-hidden="true" />
            <span>Recusado — nada foi gravado.</span>
          </div>
        ) : null}
        {ehObsoleto ? (
          <div className={`${estilos.resolved} ${estilos.resolvedObsoleto}`}>
            <CircleAlert size={16} aria-hidden="true" />
            <span>
              O estado mudou desde a prévia. Peça à Luna novamente.
            </span>
          </div>
        ) : null}
      </div>

      {mostrarAcoes ? (
        <div className={estilos.acoes}>
          <Botao
            variante="primario"
            disabled={ehGravando}
            aria-busy={ehGravando || undefined}
            onClick={() => void decidir('aprovar')}
          >
            Aprovar
          </Botao>
          <Botao
            variante="secundario"
            disabled={ehGravando}
            onClick={() => void decidir('recusar')}
          >
            Recusar
          </Botao>
        </div>
      ) : null}

      {ehGravando && (
        <div className={estilos.gravando}>
          <Loader2 size={16} className={estilos.girando} aria-hidden="true" />
          <span>Gravando...</span>
        </div>
      )}
    </div>
  )
}
