import { useEffect } from 'react'
import { NavLink, useNavigate } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { MessageSquare } from 'lucide-react'
import { apiChamada, ApiErro } from '../api/cliente'
import type { Conversa, RespostaChats } from '../api/tipos'
import { Botao } from '../components/Botao'
import { Navbar } from '../components/Navbar'
import estilos from './Chats.module.css'

function rotuloBadge(naoLidas: number): string | null {
  if (naoLidas <= 0) return null
  return naoLidas > 99 ? '99+' : String(naoLidas)
}

const FORMATADOR_HORA = new Intl.DateTimeFormat('pt-BR', {
  dateStyle: 'short',
  timeStyle: 'short',
})

function formatarHora(iso: string | null): string {
  if (!iso) return ''
  const data = new Date(iso)
  if (Number.isNaN(data.getTime())) return ''
  return FORMATADOR_HORA.format(data)
}

function RowConversa({ conversa }: { conversa: Conversa }) {
  const rotulo = rotuloBadge(conversa.nao_lidas)
  const ultima = conversa.ultima_mensagem
  const hora = formatarHora(ultima?.criado_em ?? null)
  return (
    <NavLink to={`/chats/${conversa.projeto_id}`} className={estilos.row}>
      <span className={estilos.rowCorpo}>
        <span className={estilos.rowTitulo}>{conversa.titulo}</span>
        {ultima ? (
          <span className={estilos.rowPreview}>{ultima.conteudo}</span>
        ) : null}
      </span>
      <span className={estilos.rowMeta}>
        {hora ? <span className={estilos.rowHora}>{hora}</span> : null}
        {rotulo ? (
          <span className={estilos.badge} aria-hidden="true">
            {rotulo}
          </span>
        ) : null}
      </span>
    </NavLink>
  )
}

export default function Chats() {
  const navegar = useNavigate()

  const consulta = useQuery({
    queryKey: ['chats'],
    queryFn: () => apiChamada<RespostaChats>('/api/chats', { semRedirect: true }),
  })

  useEffect(() => {
    if (consulta.error instanceof ApiErro && consulta.error.status === 401) {
      navegar('/login', { replace: true })
    }
  }, [consulta.error, navegar])

  if (consulta.isPending) {
    return <p className={estilos.centro}>Carregando…</p>
  }

  const erro = consulta.error
  if (erro instanceof ApiErro && erro.status === 401) {
    return <p className={estilos.centro}>Redirecionando para o login…</p>
  }

  if (erro) {
    return (
      <div className={estilos.pagina}>
        <Navbar />
        <main className={estilos.conteudo}>
          <div className={estilos.painelErro} role="alert">
            <p className={estilos.painelErroTexto}>
              {erro instanceof ApiErro
                ? erro.erro
                : 'Erro de conexão. Tente novamente.'}
            </p>
            <div className={estilos.acoes}>
              <Botao variante="primario" onClick={() => void consulta.refetch()}>
                Tentar novamente
              </Botao>
              <Botao variante="secundario" onClick={() => navegar('/')}>
                Voltar ao Dashboard
              </Botao>
            </div>
          </div>
        </main>
      </div>
    )
  }

  const conversas = consulta.data?.conversas ?? []

  return (
    <div className={estilos.pagina}>
      <Navbar />
      <main className={estilos.conteudo}>
        <h1 className={estilos.titulo}>Chats</h1>

        {conversas.length === 0 ? (
          <div className={estilos.vazio}>
            <MessageSquare size={32} aria-hidden="true" />
            <span className={estilos.vazioTitulo}>Nenhuma conversa ainda</span>
            <span className={estilos.vazioTexto}>
              Conversas aparecem quando seu projeto tiver 2+ membros.
            </span>
            <Botao
              variante="secundario"
              className={estilos.vazioAcao}
              onClick={() => navegar('/projetos')}
            >
              Ver meus projetos
            </Botao>
          </div>
        ) : (
          <div className={estilos.lista}>
            {conversas.map((conversa) => (
              <RowConversa key={conversa.projeto_id} conversa={conversa} />
            ))}
          </div>
        )}
      </main>
    </div>
  )
}
