import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'
import type { InfiniteData } from '@tanstack/react-query'
import { FolderKanban, Trash2, UsersRound } from 'lucide-react'
import { apiChamada, ApiErro } from '../api/cliente'
import type {
  ProjetoAdmin,
  RespostaAdminAtivo,
  RespostaAdminAtualizaLimitesIA,
  RespostaAdminExclusao,
  RespostaAdminLimitesIA,
  RespostaAdminProjetos,
  RespostaAdminUsuarios,
  RespostaMe,
  UsuarioAdmin,
} from '../api/tipos'
import { Botao } from '../components/Botao'
import { Campo } from '../components/Campo'
import { ModalExclusao } from '../components/ModalExclusao'
import { Navbar } from '../components/Navbar'
import { useDebounce } from '../hooks/useDebounce'
import estilos from './Admin.module.css'

const DELAY_BUSCA = 400

function buscarUsuarios(
  termo: string,
  cursor: string | null,
): Promise<RespostaAdminUsuarios> {
  const parametros = new URLSearchParams()
  if (termo.trim() !== '') {
    parametros.set('busca', termo.trim())
  }
  if (cursor !== null) {
    parametros.set('cursor', cursor)
  }
  const querystring = parametros.toString()
  return apiChamada<RespostaAdminUsuarios>(
    querystring === ''
      ? '/api/admin/usuarios'
      : `/api/admin/usuarios?${querystring}`,
    { semRedirect: true },
  )
}

function buscarProjetos(cursor: string | null): Promise<RespostaAdminProjetos> {
  const url =
    cursor === null
      ? '/api/admin/projetos'
      : `/api/admin/projetos?cursor=${encodeURIComponent(cursor)}`
  return apiChamada<RespostaAdminProjetos>(url, { semRedirect: true })
}

export default function Admin() {
  const navegar = useNavigate()
  const queryCliente = useQueryClient()
  const [termo, setTermo] = useState('')
  const [projetoExcluido, setProjetoExcluido] =
    useState<ProjetoAdmin | null>(null)
  const [mensagemExclusao, setMensagemExclusao] = useState<string | null>(null)
  const termoDebounced = useDebounce(termo, DELAY_BUSCA)

  const consultaMe = useQuery({
    queryKey: ['me'],
    queryFn: () => apiChamada<RespostaMe>('/api/auth/me', { semRedirect: true }),
  })
  const usuario = consultaMe.data?.usuario
  const ehAdmin = usuario?.role === 'admin'

  const consultaUsuarios = useInfiniteQuery({
    queryKey: ['admin-usuarios', termoDebounced],
    queryFn: ({ pageParam }) => buscarUsuarios(termoDebounced, pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (ultimaPagina) => ultimaPagina.proximo_cursor,
    enabled: ehAdmin,
    placeholderData: (
      anterior: InfiniteData<RespostaAdminUsuarios, string | null> | undefined,
    ) => anterior,
  })

  const consultaProjetos = useInfiniteQuery({
    queryKey: ['admin-projetos'],
    queryFn: ({ pageParam }) => buscarProjetos(pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (ultimaPagina) => ultimaPagina.proximo_cursor,
    enabled: ehAdmin,
  })

  const consultaLimitesIA = useQuery<RespostaAdminLimitesIA>({
    queryKey: ['admin-limites-ia'],
    queryFn: () =>
      apiChamada<RespostaAdminLimitesIA>('/api/admin/limites-ia', {
        semRedirect: true,
      }),
    enabled: ehAdmin,
  })

  const atualizarLimitesIA = useMutation({
    mutationFn: (corpo: {
      doc_geracao: number
      diario_escrita: number
      diario_avaliacao: number
      tarefa_pedidos: number
    }) =>
      apiChamada<RespostaAdminAtualizaLimitesIA>('/api/admin/limites-ia', {
        metodo: 'PUT',
        corpo,
      }),
    onSuccess: () => {
      void consultaLimitesIA.refetch()
      setMensagemLimitesIA('Limites atualizados.')
    },
  })

  const [valoresLimites, setValoresLimites] = useState<{
    doc_geracao: number
    diario_escrita: number
    diario_avaliacao: number
    tarefa_pedidos: number
  }>({ doc_geracao: 50, diario_escrita: 50, diario_avaliacao: 20, tarefa_pedidos: 50 })
  const [mensagemLimitesIA, setMensagemLimitesIA] = useState<string | null>(null)
  const [erroLimitesIA, setErroLimitesIA] = useState<string | null>(null)

  useEffect(() => {
    const limites = consultaLimitesIA.data?.limites
    if (!limites) return
    const porTipo: Record<string, number> = {}
    for (const item of limites) {
      porTipo[item.tipo_uso] = item.limite_max
    }
    setValoresLimites({
      doc_geracao: porTipo['doc_geracao'] ?? 50,
      diario_escrita: porTipo['diario_escrita'] ?? 50,
      diario_avaliacao: porTipo['diario_avaliacao'] ?? 20,
      tarefa_pedidos: porTipo['tarefa_pedidos'] ?? 50,
    })
  }, [consultaLimitesIA.data])

  useEffect(() => {
    const eh401 = (erro: unknown) =>
      erro instanceof ApiErro && erro.status === 401
    if (
      eh401(consultaMe.error) ||
      eh401(consultaUsuarios.error) ||
      eh401(consultaProjetos.error) ||
      eh401(consultaLimitesIA.error)
    ) {
      navegar('/login', { replace: true })
    }
  }, [consultaMe.error, consultaUsuarios.error, consultaProjetos.error, navegar])

  const alternarBanimento = useMutation({
    mutationFn: ({ id, banir }: { id: string; banir: boolean }) =>
      apiChamada<RespostaAdminAtivo>(
        `/api/admin/usuarios/${id}/${banir ? 'banir' : 'desbanir'}`,
        { metodo: 'POST' },
      ),
    onSuccess: () => {
      void queryCliente.invalidateQueries({ queryKey: ['admin-usuarios'] })
    },
  })

  const excluirProjeto = useMutation({
    mutationFn: ({
      id,
      justificativa,
    }: {
      id: string
      justificativa: string
    }) =>
      apiChamada<RespostaAdminExclusao>(`/api/admin/projetos/${id}`, {
        metodo: 'DELETE',
        corpo: { justificativa },
      }),
    onSuccess: () => {
      setProjetoExcluido(null)
      setMensagemExclusao('Projeto excluído e líder notificado.')
      void queryCliente.invalidateQueries({ queryKey: ['admin-projetos'] })
    },
  })

  function aoBanir(alvo: UsuarioAdmin) {
    const nome = alvo.nome || 'Sem nome'
    if (!window.confirm(`Banir ${nome}? O acesso é bloqueado imediatamente.`)) {
      return
    }
    alternarBanimento.mutate({ id: alvo.id, banir: true })
  }

  function aoDesbanir(alvo: UsuarioAdmin) {
    alternarBanimento.mutate({ id: alvo.id, banir: false })
  }

  function aoAbrirExclusao(projeto: ProjetoAdmin) {
    setMensagemExclusao(null)
    excluirProjeto.reset()
    setProjetoExcluido(projeto)
  }

  function aoFecharExclusao() {
    setProjetoExcluido(null)
    excluirProjeto.reset()
  }

  const erroExclusao =
    excluirProjeto.error instanceof ApiErro
      ? excluirProjeto.error.erro
      : excluirProjeto.error
        ? 'Erro de conexão. Tente novamente.'
        : null

  if (consultaMe.isPending) {
    return <p className={estilos.centro}>Carregando…</p>
  }

  const erroMe = consultaMe.error
  const ehErro401 = (erro: unknown): boolean =>
    erro instanceof ApiErro && erro.status === 401

  if (ehErro401(erroMe) || ehErro401(consultaUsuarios.error) || ehErro401(consultaProjetos.error)) {
    return <p className={estilos.centro}>Redirecionando para o login…</p>
  }

  if (erroMe !== null) {
    return (
      <div className={estilos.pagina}>
        <Navbar />
        <main className={estilos.conteudo}>
          <div className={estilos.painelErro} role="alert">
            <p className={estilos.painelErroTexto}>
              {erroMe instanceof ApiErro
                ? erroMe.erro
                : 'Erro de conexão. Tente novamente.'}
            </p>
            <div className={estilos.acoes}>
              <Botao
                variante="primario"
                onClick={() => void consultaMe.refetch()}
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

  if (!ehAdmin) {
    return (
      <div className={estilos.pagina}>
        <Navbar />
        <main className={estilos.conteudo}>
          <div className={estilos.painelErro} role="alert">
            <p className={estilos.painelErroTexto}>
              Você não tem permissão para acessar este recurso.
            </p>
          </div>
        </main>
      </div>
    )
  }

  const usuarios =
    consultaUsuarios.data?.pages.flatMap((pagina) => pagina.usuarios) ?? []
  const projetos =
    consultaProjetos.data?.pages.flatMap((pagina) => pagina.projetos) ?? []

  const primeiraCargaFalhou =
    (consultaUsuarios.isError && consultaUsuarios.data === undefined) ||
    (consultaProjetos.isError && consultaProjetos.data === undefined)
  if (primeiraCargaFalhou) {
    const erro =
      consultaUsuarios.data === undefined
        ? consultaUsuarios.error
        : consultaProjetos.error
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
              <Botao
                variante="primario"
                onClick={() => {
                  void consultaUsuarios.refetch()
                  void consultaProjetos.refetch()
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

  return (
    <div className={estilos.pagina}>
      <Navbar />
      <main className={estilos.conteudo}>
        <h1 className={estilos.titulo}>Painel Admin</h1>
        <p className={estilos.subtitulo}>
          Visão geral da plataforma e ferramentas de moderação.
        </p>

        <section className={estilos.secao} aria-label="Usuários">
          <h2 className={estilos.secaoTitulo}>
            <UsersRound size={16} aria-hidden="true" /> Usuários
          </h2>
          <div className={estilos.busca}>
            <Campo
              rotulo={
                <span className={estilos.rotuloOculto}>Buscar por nome...</span>
              }
              placeholder="Buscar por nome..."
              value={termo}
              onChange={(evento) => setTermo(evento.target.value)}
            />
          </div>
          {alternarBanimento.error ? (
            <p className={estilos.erroAcao} role="alert">
              {alternarBanimento.error instanceof ApiErro
                ? alternarBanimento.error.erro
                : 'Erro de conexão. Tente novamente.'}
            </p>
          ) : null}
          {consultaUsuarios.error && consultaUsuarios.data !== undefined ? (
            <p className={estilos.erroAcao} role="alert">
              {consultaUsuarios.error instanceof ApiErro
                ? consultaUsuarios.error.erro
                : 'Erro de conexão. Tente novamente.'}
            </p>
          ) : null}
          {consultaUsuarios.isPending ? (
            <p className={estilos.centro}>Carregando…</p>
          ) : usuarios.length === 0 ? (
            <p className={estilos.vazio}>Nenhum usuário encontrado.</p>
          ) : (
            <ul className={estilos.lista}>
              {usuarios.map((usuarioPainel) => (
                <li key={usuarioPainel.id} className={estilos.row}>
                  <span className={estilos.rowIdentidade}>
                    <span className={estilos.avatar} aria-hidden="true">
                      {Array.from(usuarioPainel.nome || 'Sem nome')[0]
                        ?.toUpperCase() ?? '?'}
                    </span>
                    <span
                      className={estilos.nome}
                      title={usuarioPainel.nome ?? undefined}
                    >
                      {usuarioPainel.nome || 'Sem nome'}
                    </span>
                  </span>
                  <span
                    className={
                      usuarioPainel.ativo
                        ? estilos.badgeAtivo
                        : estilos.badgeBanido
                    }
                  >
                    {usuarioPainel.ativo ? 'Ativo' : 'Banido'}
                  </span>
                  {usuarioPainel.ativo ? (
                    <button
                      type="button"
                      className={estilos.botaoPerigoTexto}
                      disabled={alternarBanimento.isPending}
                      onClick={() => aoBanir(usuarioPainel)}
                    >
                      Banir
                    </button>
                  ) : (
                    <Botao
                      variante="secundario"
                      disabled={alternarBanimento.isPending}
                      onClick={() => aoDesbanir(usuarioPainel)}
                    >
                      Desbanir
                    </Botao>
                  )}
                </li>
              ))}
            </ul>
          )}
          {consultaUsuarios.hasNextPage ? (
            <div className={estilos.carregarMais}>
              <Botao
                variante="secundario"
                onClick={() => void consultaUsuarios.fetchNextPage()}
                carregando={consultaUsuarios.isFetchingNextPage}
              >
                {consultaUsuarios.isFetchingNextPage
                  ? 'Carregando…'
                  : 'Carregar mais'}
              </Botao>
            </div>
          ) : null}
        </section>

        <section className={estilos.secao} aria-label="Projetos">
          <h2 className={estilos.secaoTitulo}>
            <FolderKanban size={16} aria-hidden="true" /> Projetos
          </h2>
          {mensagemExclusao ? (
            <p className={estilos.sucesso} role="status">
              {mensagemExclusao}
            </p>
          ) : null}
          {consultaProjetos.error && consultaProjetos.data !== undefined ? (
            <p className={estilos.erroAcao} role="alert">
              {consultaProjetos.error instanceof ApiErro
                ? consultaProjetos.error.erro
                : 'Erro de conexão. Tente novamente.'}
            </p>
          ) : null}
          {consultaProjetos.isPending ? (
            <p className={estilos.centro}>Carregando…</p>
          ) : projetos.length === 0 ? (
            <p className={estilos.vazio}>Nenhum projeto na plataforma.</p>
          ) : (
            <ul className={estilos.lista}>
              {projetos.map((projeto) => (
                <li key={projeto.id} className={estilos.row}>
                  <span className={estilos.rowCorpo}>
                    <span className={estilos.projetoNome} title={projeto.nome}>
                      {projeto.nome}
                    </span>
                    <span className={estilos.projetoMeta}>
                      <span className={estilos.badgeCategoria}>
                        {projeto.categoria}
                      </span>
                      <span className={estilos.lider}>
                        Líder: {projeto.lider_nome || 'Sem nome'}
                      </span>
                    </span>
                  </span>
                  <button
                    type="button"
                    className={estilos.botaoPerigoTexto}
                    onClick={() => aoAbrirExclusao(projeto)}
                  >
                    <Trash2 size={14} aria-hidden="true" /> Excluir
                  </button>
                </li>
              ))}
            </ul>
          )}
          {consultaProjetos.hasNextPage ? (
            <div className={estilos.carregarMais}>
              <Botao
                variante="secundario"
                onClick={() => void consultaProjetos.fetchNextPage()}
                carregando={consultaProjetos.isFetchingNextPage}
              >
                {consultaProjetos.isFetchingNextPage
                  ? 'Carregando…'
                  : 'Carregar mais'}
              </Botao>
            </div>
          ) : null}
        </section>

        <section className={estilos.secao} aria-label="Limites de IA">
          <h2 className={estilos.secaoTitulo}>
            Limites de IA
          </h2>
          {mensagemLimitesIA ? (
            <p className={estilos.sucesso} role="status">
              {mensagemLimitesIA}
            </p>
          ) : null}
          {erroLimitesIA ? (
            <p className={estilos.erroAcao} role="alert">{erroLimitesIA}</p>
          ) : null}
          {consultaLimitesIA.isPending ? (
            <p className={estilos.centro}>Carregando…</p>
          ) : (
            <>
              <Campo
                rotulo="Geração de documentos (por dia)"
                type="number"
                min={0}
                max={10000}
                step={1}
                value={valoresLimites.doc_geracao}
                onChange={(evento) =>
                  setValoresLimites((atual) => ({
                    ...atual,
                    doc_geracao: Number(evento.target.value) || 0,
                  }))
                }
              />
              <Campo
                rotulo="Escrita de IA no diário (por dia)"
                type="number"
                min={0}
                max={10000}
                step={1}
                value={valoresLimites.diario_escrita}
                onChange={(evento) =>
                  setValoresLimites((atual) => ({
                    ...atual,
                    diario_escrita: Number(evento.target.value) || 0,
                  }))
                }
              />
              <Campo
                rotulo="Avaliação do diário (por dia)"
                type="number"
                min={0}
                max={10000}
                step={1}
                value={valoresLimites.diario_avaliacao}
                onChange={(evento) =>
                  setValoresLimites((atual) => ({
                    ...atual,
                    diario_avaliacao: Number(evento.target.value) || 0,
                  }))
                }
              />
              <Campo
                rotulo="Pedidos de tarefas à Luna (por dia)"
                type="number"
                min={0}
                max={10000}
                step={1}
                value={valoresLimites.tarefa_pedidos}
                onChange={(evento) =>
                  setValoresLimites((atual) => ({
                    ...atual,
                    tarefa_pedidos: Number(evento.target.value) || 0,
                  }))
                }
              />
              <Botao
                variante="primario"
                disabled={atualizarLimitesIA.isPending}
                onClick={() => {
                  setErroLimitesIA(null)
                  setMensagemLimitesIA(null)
                  atualizarLimitesIA.mutate(valoresLimites)
                }}
                carregando={atualizarLimitesIA.isPending}
              >
                Salvar limites
              </Botao>
              {atualizarLimitesIA.error ? (
                <p className={estilos.erroAcao} role="alert">
                  {atualizarLimitesIA.error instanceof ApiErro
                    ? atualizarLimitesIA.error.erro
                    : 'Erro de conexão. Tente novamente.'}
                </p>
              ) : null}
            </>
          )}
        </section>
      </main>

      <ModalExclusao
        aberto={projetoExcluido !== null}
        projeto={
          projetoExcluido === null
            ? null
            : {
                nome: projetoExcluido.nome,
                lider_nome: projetoExcluido.lider_nome || 'Sem nome',
              }
        }
        onConfirmar={(justificativa) => {
          if (projetoExcluido !== null) {
            excluirProjeto.mutate({ id: projetoExcluido.id, justificativa })
          }
        }}
        onFechar={aoFecharExclusao}
        confirmando={excluirProjeto.isPending}
        erro={erroExclusao}
      />
    </div>
  )
}
