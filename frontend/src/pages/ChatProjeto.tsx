import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'
import { ArrowLeft, Loader2, MessageSquare, Send } from 'lucide-react'
import { apiChamada, ApiErro } from '../api/cliente'
import type {
  MensagemChat,
  RespostaMe,
  RespostaMensagens,
  RespostaProjetoDetalhe,
} from '../api/tipos'
import { Botao } from '../components/Botao'
import { Navbar } from '../components/Navbar'
import estilos from './ChatProjeto.module.css'

const INTERVALO_POLLING = 4_000

const LIMITE_PAGINAS_AUTO = 20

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

function buscarPagina(
  projetoId: string,
  cursor: string | null,
): Promise<RespostaMensagens> {
  const url =
    cursor === null
      ? `/api/chats/${projetoId}/mensagens`
      : `/api/chats/${projetoId}/mensagens?cursor=${encodeURIComponent(cursor)}`
  return apiChamada<RespostaMensagens>(url)
}

export default function ChatProjeto() {
  const navegar = useNavigate()
  const queryCliente = useQueryClient()
  const parametros = useParams()
  const projetoId = parametros.projetoId ?? ''
  const [rascunho, setRascunho] = useState('')
  const [erroEnvio, setErroEnvio] = useState(false)

  const consultaProjeto = useQuery({
    queryKey: ['projeto', projetoId],
    queryFn: () =>
      apiChamada<RespostaProjetoDetalhe>(`/api/projetos/${projetoId}`),
    enabled: projetoId !== '',
  })

  const { data: dadosMe } = useQuery({
    queryKey: ['me'],
    queryFn: () => apiChamada<RespostaMe>('/api/auth/me', { semRedirect: true }),
  })
  const meuId = dadosMe?.usuario?.id

  const consulta = useInfiniteQuery({
    queryKey: ['chat-mensagens', projetoId],
    queryFn: ({ pageParam }) => buscarPagina(projetoId, pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (ultimaPagina) => ultimaPagina.proximo_cursor,
    refetchInterval: INTERVALO_POLLING,
    enabled: projetoId !== '',
  })

  const mensagens =
    consulta.data?.pages.flatMap((pagina) => pagina.mensagens) ?? []
  const totalPaginas = consulta.data?.pages.length ?? 0

  const deveAvancar =
    consulta.hasNextPage &&
    !consulta.isFetchingNextPage &&
    totalPaginas < LIMITE_PAGINAS_AUTO
  const avancoEmVoo = useRef(false)
  useEffect(() => {
    if (!deveAvancar || avancoEmVoo.current) return
    avancoEmVoo.current = true
    void consulta.fetchNextPage().finally(() => {
      avancoEmVoo.current = false
    })
  }, [deveAvancar, totalPaginas, consulta])

  const jaSincronizei = useRef(false)
  useEffect(() => {
    if (jaSincronizei.current || !consulta.isSuccess) return
    jaSincronizei.current = true
    void queryCliente.invalidateQueries({ queryKey: ['chats'] })
  }, [consulta.isSuccess, queryCliente])

  const enviar = useMutation({
    mutationFn: (conteudo: string) =>
      apiChamada<MensagemChat>(`/api/chats/${projetoId}/mensagens`, {
        metodo: 'POST',
        corpo: { conteudo },
      }),
    onSuccess: () => {
      setErroEnvio(false)
      setRascunho('')
      void queryCliente.invalidateQueries({
        queryKey: ['chat-mensagens', projetoId],
      })
      void queryCliente.invalidateQueries({ queryKey: ['chats'] })
    },
    onError: () => setErroEnvio(true),
  })

  function aoEnviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    const conteudo = rascunho.trim()

    if (!conteudo || enviar.isPending) return
    enviar.mutate(conteudo)
  }

  const listaRef = useRef<HTMLDivElement>(null)
  const primeiraCarga = useRef(true)
  useEffect(() => {
    const elemento = listaRef.current
    if (!elemento || mensagens.length === 0) return
    const noFim =
      elemento.scrollHeight - elemento.scrollTop - elemento.clientHeight < 48
    if (primeiraCarga.current || noFim || deveAvancar) {
      elemento.scrollTop = elemento.scrollHeight
    }
    primeiraCarga.current = false
  }, [mensagens.length, deveAvancar])

  if (consultaProjeto.isPending || consulta.isPending) {
    return <p className={estilos.centro}>Carregando…</p>
  }

  const erroFatal =
    consultaProjeto.error ??
    (consulta.error && !consulta.data ? consulta.error : null)
  if (erroFatal instanceof ApiErro && erroFatal.status === 401) {
    return <p className={estilos.centro}>Redirecionando para o login…</p>
  }
  if (erroFatal) {
    return (
      <div className={estilos.pagina}>
        <Navbar />
        <main className={estilos.conteudoErro}>
          <div className={estilos.painelErro} role="alert">
            <p className={estilos.painelErroTexto}>
              {erroFatal instanceof ApiErro
                ? erroFatal.erro
                : 'Erro de conexão. Tente novamente.'}
            </p>
            <div className={estilos.acoes}>
              <Botao
                variante="primario"
                onClick={() => {
                  void consultaProjeto.refetch()
                  void consulta.refetch()
                }}
              >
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

  const tituloProjeto = consultaProjeto.data?.projeto.nome ?? ''
  const participantes = consultaProjeto.data?.participantes ?? []
  const lider = consultaProjeto.data?.lider

  const nomesPorId = new Map(
    participantes
      .filter((participante) => participante.status_convite === 'aceito')
      .map((participante) => [
        participante.usuario_id,
        participante.nome || 'Sem nome',
      ]),
  )
  if (lider) {
    nomesPorId.set(lider.id, lider.nome || 'Sem nome')
  }

  const aoVivo = consulta.data !== undefined && !consulta.isError

  return (
    <div className={estilos.pagina}>
      <Navbar />
      <div className={estilos.principal}>
        <header className={estilos.cabecalho}>
          <Link to="/chats" className={estilos.voltar} aria-label="Voltar">
            <ArrowLeft size={20} aria-hidden="true" />
            <span className={estilos.voltarTexto}>Voltar</span>
          </Link>
          <h1
            className={estilos.titulo}
            title={`Chat do projeto: ${tituloProjeto}`}
          >
            Chat do projeto: {tituloProjeto}
          </h1>
          {aoVivo ? (
            <span className={estilos.aoVivo}>
              <span className={estilos.aoVivoPonto} aria-hidden="true" />
              ao vivo
            </span>
          ) : null}
        </header>

        <div className={estilos.mensagens} ref={listaRef}>
          {consulta.isFetchingNextPage ? (
            <div className={estilos.carregandoAnteriores}>
              <Loader2
                size={16}
                className={estilos.girando}
                aria-hidden="true"
              />
              Carregando anteriores...
            </div>
          ) : null}

          {mensagens.length === 0 ? (
            <div className={estilos.vazio}>
              <MessageSquare size={32} aria-hidden="true" />
              <span className={estilos.vazioTitulo}>
                Nenhuma mensagem ainda.
              </span>
              <span className={estilos.vazioTexto}>
                Envie a primeira mensagem para a equipe.
              </span>
            </div>
          ) : (
            <>
              {mensagens.map((mensagem, indice) => {
                const propria = mensagem.remetente_id === meuId
                const cabeca =
                  indice === 0 ||
                  mensagens[indice - 1].remetente_id !==
                    mensagem.remetente_id
                const autor = propria
                  ? 'Você'
                  : (nomesPorId.get(mensagem.remetente_id) ?? 'Sem nome')
                const hora = formatarHora(mensagem.criado_em)
                return (
                  <div
                    key={mensagem.id}
                    className={`${propria ? estilos.linhaPropria : estilos.linhaOutro} ${
                      cabeca ? estilos.linhaCabeca : estilos.linhaSequencia
                    }`}
                  >
                    {cabeca ? (
                      <p className={estilos.autoria}>
                        <span className={estilos.autor}>{autor}</span>
                        {hora ? (
                          <span className={estilos.hora}>{hora}</span>
                        ) : null}
                      </p>
                    ) : null}
                    <div
                      className={
                        propria ? estilos.bolhaPropria : estilos.bolhaOutro
                      }
                    >
                      {mensagem.conteudo}
                    </div>
                  </div>
                )
              })}
              {consulta.hasNextPage && totalPaginas >= LIMITE_PAGINAS_AUTO ? (
                <div className={estilos.carregarMais}>
                  <Botao
                    variante="secundario"
                    onClick={() => void consulta.fetchNextPage()}
                    carregando={consulta.isFetchingNextPage}
                  >
                    {consulta.isFetchingNextPage
                      ? 'Carregando…'
                      : 'Carregar mais'}
                  </Botao>
                </div>
              ) : null}
            </>
          )}
        </div>

        <form className={estilos.composer} onSubmit={aoEnviar}>
          <input
            type="text"
            className={estilos.entrada}
            placeholder="Digite uma mensagem..."
            autoComplete="off"
            maxLength={2000}
            value={rascunho}
            onChange={(evento) => {
              setRascunho(evento.target.value)
              if (erroEnvio) setErroEnvio(false)
            }}
          />
          <button
            type="submit"
            className={estilos.enviar}
            aria-label="Enviar mensagem"
            disabled={enviar.isPending || rascunho.trim() === ''}
            aria-busy={enviar.isPending || undefined}
          >
            <Send size={18} aria-hidden="true" />
          </button>
        </form>
        {erroEnvio ? (
          <p className={estilos.erroEnvio} role="alert">
            Erro ao enviar. Tente novamente.
          </p>
        ) : null}
      </div>
    </div>
  )
}
