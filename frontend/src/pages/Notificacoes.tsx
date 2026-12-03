import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import {
  useInfiniteQuery,
  useMutation,
  useQueryClient,
} from '@tanstack/react-query'
import { BellOff } from 'lucide-react'
import { apiChamada, ApiErro } from '../api/cliente'
import type { RespostaNotificacoes } from '../api/tipos'
import { Botao } from '../components/Botao'
import { ItemNotificacao } from '../components/ItemNotificacao'
import { Navbar } from '../components/Navbar'
import { MascoteOrbit } from '../components/MascoteOrbit'
import estilos from './Notificacoes.module.css'

function buscarPagina(cursor: string | null): Promise<RespostaNotificacoes> {
  const url =
    cursor === null
      ? '/api/notificacoes/todas'
      : `/api/notificacoes/todas?cursor=${encodeURIComponent(cursor)}`
  return apiChamada<RespostaNotificacoes>(url, { semRedirect: true })
}

export default function Notificacoes() {
  const navegar = useNavigate()
  const queryCliente = useQueryClient()
  const [erroMarcarTodas, setErroMarcarTodas] = useState<string | null>(null)

  const consulta = useInfiniteQuery({
    queryKey: ['notif-todas'],
    queryFn: ({ pageParam }) => buscarPagina(pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (ultimaPagina: RespostaNotificacoes) =>
      ultimaPagina.proximo_cursor,
  })

  function invalidarConsultas() {
    void queryCliente.invalidateQueries({ queryKey: ['notif-contar'] })
    void queryCliente.invalidateQueries({ queryKey: ['notif-todas'] })
    void queryCliente.invalidateQueries({ queryKey: ['notif-lista'] })
  }

  const marcarTodas = useMutation({
    mutationFn: () =>
      apiChamada('/api/notificacoes/marcar-todas-lidas', { metodo: 'POST' }),
    onSuccess: () => {
      setErroMarcarTodas(null)
      invalidarConsultas()
    },
    onError: (erro) => {
      setErroMarcarTodas(
        erro instanceof ApiErro ? erro.erro : 'Erro de conexão. Tente novamente.',
      )
    },
  })

  const marcarLida = useMutation({
    mutationFn: (id: string) =>
      apiChamada(`/api/notificacoes/${id}/marcar-lida`, { metodo: 'POST' }),
    onSuccess: invalidarConsultas,
    onError: (erro) => {
      if (erro instanceof ApiErro && erro.status === 404) {
        invalidarConsultas()
      }
    },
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

  const notificacoes =
    consulta.data?.pages.flatMap((pagina) => pagina.notificacoes) ?? []
  const haNaoLidas = notificacoes.some((item) => item.lida !== true)

  return (
    <div className={estilos.pagina}>
      <Navbar />

      <MascoteOrbit
        expressao="brincalhao"
        frases={[
          'Piscadinha! Tudo aqui tá lido ou quase.',
          'Me acordaram pra olhar notificações... valeu a pena.',
          'O Sino da navbar toca antes de mim, mas eu sou mais fofo.',
          'Nada como um histórico limpo pra dormir tranquilo.',
          'Zzz... ah, tem notificação nova? Que soninho bom.',
        ]}
      />
      <main className={estilos.conteudo}>
        <h1 className={estilos.titulo}>Todas as Notificações</h1>
        <p className={estilos.subtitulo}>Histórico completo — 30 por página.</p>

        {haNaoLidas ? (
          <div className={estilos.topoAcoes}>
            <Botao
              variante="secundario"
              onClick={() => marcarTodas.mutate()}
              carregando={marcarTodas.isPending}
            >
              Marcar todas como lidas
            </Botao>
            {erroMarcarTodas ? (
              <p className={estilos.erroAcao} role="alert">
                {erroMarcarTodas}
              </p>
            ) : null}
          </div>
        ) : null}

        {notificacoes.length === 0 ? (
          <div className={estilos.vazio}>
            <BellOff size={32} aria-hidden="true" />
            <span>Nenhuma notificação no histórico</span>
          </div>
        ) : (
          <div className={estilos.lista}>
            {notificacoes.map((notificacao) => (
              <ItemNotificacao
                key={notificacao.id}
                notificacao={notificacao}
                variante="pagina"
                marcarLida={(id) => marcarLida.mutate(id)}
              />
            ))}
          </div>
        )}

        {consulta.hasNextPage ? (
          <div className={estilos.carregarMais}>
            <Botao
              variante="secundario"
              onClick={() => void consulta.fetchNextPage()}
              carregando={consulta.isFetchingNextPage}
            >
              {consulta.isFetchingNextPage ? 'Carregando…' : 'Carregar mais'}
            </Botao>
          </div>
        ) : null}
      </main>
    </div>
  )
}
