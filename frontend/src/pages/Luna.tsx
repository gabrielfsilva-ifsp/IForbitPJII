import { useEffect, useMemo, useRef, useState } from 'react'
import type { ChangeEvent } from 'react'
import {
  extrairModeloLuna,
  extrairNivelLuna,
  extrairRascunhoLuna,
} from './luna/rascunho'
import {
  ICONE_MODELO,
  ICONE_MODELO_PADRAO,
  ICONE_NIVEL,
  MODELO_PADRAO,
  NIVEL_PADRAO,
  ROTULO_NIVEL,
  ROTULO_NIVEL_COMPLETO,
  definirAccept,
  resolverNivel,
  resolverNiveis,
} from './luna/modelos'
import { useLocation, useNavigate, useParams, Link } from 'react-router'
import { useInfiniteQuery, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertTriangle,
  Brain,
  BookOpen,
  ChevronDown,
  Check,
  CircleCheck,
  CircleX,
  ClipboardCheck,
  Cpu,
  FilePlus2,
  FileSearch,
  FileText,
  FolderOpen,
  FolderSearch,
  GitBranch,
  LayoutGrid,
  Loader2,
  Menu,
  Music,
  MoveRight,
  NotebookPen,
  Paperclip,
  Plus,
  Search,
  Send,
  SquarePlus,
  Trash2,
  Video,
  Wrench,
  X,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { apiChamada, apiChamadaSSE, ApiErro } from '../api/cliente'
import type {
  EventoStreamLuna,
  MensagemLuna,
  PedidoAprovacao,
  RespostaCatalogoLuna,
  RespostaChatsLuna,
  RespostaMe,
  RespostaMensagensLuna,
  SugestaoModelo,
} from '../api/tipos'
import { Botao } from '../components/Botao'
import { CartaoAprovacao } from '../components/CartaoAprovacao'
import BannerBackoff from '../components/BannerBackoff'
import { MensagemMarkdown } from '../components/MensagemMarkdown'
import { Navbar } from '../components/Navbar'
import { MascoteOrbit } from '../components/MascoteOrbit'
import estilos from './Luna.module.css'

const ROTULO_FERRAMENTA: Record<string, { rotulo: string; Icone: LucideIcon }> = {
  gerar_diagrama: { rotulo: 'Gerando diagrama UML', Icone: GitBranch },
  gerar_crc_cards: { rotulo: 'Criando CRC Cards', Icone: LayoutGrid },
  obter_projetos_usuario: { rotulo: 'Buscando seus projetos', Icone: FolderOpen },
  search_online: { rotulo: 'Pesquisando na web', Icone: Search },
  load_skill: { rotulo: 'Carregando habilidade', Icone: Cpu },
  gravar_documento: { rotulo: 'Gravando documento', Icone: FilePlus2 },
  ler_documento: { rotulo: 'Lendo documento', Icone: FileSearch },
  listar_documentos: { rotulo: 'Listando documentos', Icone: FolderSearch },
  escrever_entrada_diario: { rotulo: 'Escrevendo no diário', Icone: NotebookPen },
  avaliar_diario: { rotulo: 'Avaliando o diário', Icone: ClipboardCheck },
  salvar_diagrama: { rotulo: 'Salvando diagrama no projeto', Icone: GitBranch },
  criar_tarefa: { rotulo: 'Criando tarefa', Icone: SquarePlus },
  mover_tarefa: { rotulo: 'Movendo tarefa', Icone: MoveRight },
  listar_historias: { rotulo: 'Listando histórias de usuário', Icone: BookOpen },
  gerar_historia: { rotulo: 'Gerando histórias de usuário', Icone: NotebookPen },
}

const LIMITE_ANEXO_BYTES = 10 * 1024 * 1024

function mensagemAnexoGrande(bytes: number): string {
  return `Arquivo muito grande. O limite é 10 MB (este arquivo tem ${(bytes / 1024 / 1024).toFixed(1)} MB).`
}

function nomeAnexoPersistido(arquivoUrl: string): string {
  const cru = arquivoUrl.split('/').pop() ?? ''
  let nome = cru
  try {
    nome = decodeURIComponent(cru)
  } catch {
  }
  return nome.length > 40 ? nome.slice(0, 40) : nome
}

interface ArquivoAnexado {
  arquivo: File
  nome: string

  preview: string | null
}

interface CamposAnexo {
  arquivo_url?: string | null
  arquivo_tipo?: string | null
}

function camposAnexo(mensagem: MensagemLuna): CamposAnexo {
  return mensagem as MensagemLuna & CamposAnexo
}

const TEXTO_ESTADO_VAZIO =
  'Estou pronta para te ajudar com seu projeto BraganTec, dúvidas acadêmicas ou pesquisas em geral. Como posso te apoiar hoje?'

const SUGESTOES = [
  'Quais são as regras da BraganTec?',
  'Me ajude com meu projeto',
  'O que é o IF ORBIT?',
]

const MENSAGENS_BLOQUEIO = {
  creditos:
    'Chat encerrado — créditos esgotados. Você atingiu o limite de uso neste período. Inicie uma nova conversa e escolha outro modelo (Gemini ou Gemma).',
  altaDemanda:
    'Chat encerrado — IA com alta demanda. Este modelo está sob alta demanda temporária (servidores sobrecarregados). Por favor, aguarde alguns instantes e tente novamente em uma nova conversa.',
  servidor:
    'Chat encerrado — servidor indisponível. A IA encontrou um erro interno no servidor. Isso costuma ser temporário — inicie uma nova conversa para continuar.',
  inesperado:
    'Chat encerrado. Ocorreu um erro inesperado. Inicie uma nova conversa para continuar.',
}

const CONTEUDO_CAP_DIARIO =
  'Você atingiu o limite diário de 100 mensagens para este recurso. Tente novamente amanhã!'

const CONTEUDO_LIMITER = 'Muitas requisições. Tente novamente em breve.'

function _regime429(erro: ApiErro): 'cap' | 'limiter' {
  return erro.codigo === 'CONFLITO' ? 'cap' : 'limiter'
}

const LIMITE_HISTORICO = 50

const JANELA_COALESCENCIA_MS = 50

interface FerramentaView {
  nome: string
  rodando: boolean
}

function formatarData(iso: string | null): string {
  if (!iso) return ''
  const data = new Date(iso)
  if (Number.isNaN(data.getTime())) return ''
  return new Intl.DateTimeFormat('pt-BR', {
    day: '2-digit',
    month: '2-digit',
  }).format(data)
}

function formatarHora(iso: string | null): string {
  if (!iso) return ''
  const data = new Date(iso)
  if (Number.isNaN(data.getTime())) return ''
  return new Intl.DateTimeFormat('pt-BR', {
    hour: '2-digit',
    minute: '2-digit',
  }).format(data)
}

function buscarPaginaHistorico(
  chatId: string,
  cursor: string | null,
): Promise<RespostaMensagensLuna> {
  const base = `/api/luna/chats/${chatId}/mensagens?limite=${LIMITE_HISTORICO}`
  const url =
    cursor === null ? base : `${base}&cursor=${encodeURIComponent(cursor)}`
  return apiChamada<RespostaMensagensLuna>(url)
}

function AnexoPersistido({ mensagem }: { mensagem: MensagemLuna }) {
  const campos = camposAnexo(mensagem)
  const url = campos.arquivo_url
  const tipo = campos.arquivo_tipo ?? ''
  if (url === undefined || url === null || url === '') return null
  if (tipo.startsWith('image/')) {
    return (
      <img
        src={url}
        alt="Imagem enviada"
        className={estilos.anexoImagem}
        loading="lazy"
      />
    )
  }
  if (tipo.startsWith('audio/')) {
    return (
      <a
        href={url}
        target="_blank"
        rel="noopener noreferrer"
        className={estilos.chipAnexo}
      >
        <Music size={14} aria-hidden="true" />
        Áudio anexado
      </a>
    )
  }
  if (tipo.startsWith('video/')) {
    return (
      <a
        href={url}
        target="_blank"
        rel="noopener noreferrer"
        className={estilos.chipAnexo}
      >
        <Video size={14} aria-hidden="true" />
        Vídeo anexado
      </a>
    )
  }
  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      className={estilos.chipAnexo}
    >
      <FileText size={14} aria-hidden="true" />
      {nomeAnexoPersistido(url)}
    </a>
  )
}

export default function Luna() {
  const parametros = useParams()
  const chatId = parametros.chatId ?? ''
  const navegar = useNavigate()
  const localizacao = useLocation()
  const queryCliente = useQueryClient()

  const [rascunho, setRascunho] = useState(() => extrairRascunhoLuna(localizacao.state))
  useEffect(() => {
    if (!extrairRascunhoLuna(localizacao.state)) return
    navegar(localizacao.pathname, { replace: true, state: null })
  }, [localizacao.pathname, localizacao.state, navegar])
  const [streamando, setStreamando] = useState(false)
  const [textoParcial, setTextoParcial] = useState('')
  const [trace, setTrace] = useState('')
  const [traceAberto, setTraceAberto] = useState(false)
  const [ferramentas, setFerramentas] = useState<FerramentaView[]>([])
  const [notas, setNotas] = useState<string[]>([])
  const [erroStream, setErroStream] = useState<string | null>(null)
  const [quotaTarefas, setQuotaTarefas] = useState<string | null>(null)
  const [bloqueado, setBloqueado] = useState(false)
  const [mensagemBloqueio, setMensagemBloqueio] = useState<string | null>(null)
  const [sugestaoFalha, setSugestaoFalha] = useState<SugestaoModelo | null>(null)
  const [backoff, setBackoff] = useState<{ segundos: number; tentativa: number } | null>(
    null,
  )

  const [limiteAtingido, setLimiteAtingido] = useState<'cap' | 'limiter' | null>(
    null,
  )
  const [mensagemLocal, setMensagemLocal] = useState<string | null>(null)
  const [tituloLocal, setTituloLocal] = useState<string | null>(null)
  const [erroEnvio, setErroEnvio] = useState<string | null>(null)
  const [erroSidebar, setErroSidebar] = useState<string | null>(null)

  const [anexo, setAnexo] = useState<ArquivoAnexado | null>(null)
  const [erroAnexo, setErroAnexo] = useState<string | null>(null)

  const [aprovacaoPendente, setAprovacaoPendente] = useState<PedidoAprovacao | null>(
    null,
  )

  const [aprovacoesResolvidas, setAprovacoesResolvidas] = useState<Array<{
    pedidoId: string
    decisao: 'aprovar' | 'recusar' | 'obsoleto'
    alvo: string
    resolvidoEm: number
    preview?: PedidoAprovacao['preview']
  }>>([])

  function aoResolverAprovacao(decisao: 'aprovar' | 'recusar' | 'obsoleto'): void {
    if (!aprovacaoPendente) return
    const { pedido_id, alvo, preview } = aprovacaoPendente
    setAprovacoesResolvidas((atuais) => [
      ...atuais,
      {
        pedidoId: pedido_id,
        decisao,
        alvo,
        resolvidoEm: Date.now(),
        preview,
      },
    ])
    setAprovacaoPendente(null)
  }

  const [aprovacaoDisclosureAberta, setAprovacaoDisclosureAberta] = useState<
    string | null
  >(null)

  const [drawerAberto, setDrawerAberto] = useState(false)
  const [menuAberto, setMenuAberto] = useState<'modelo' | 'nivel' | null>(null)
  const [modeloEscolhido, setModeloEscolhido] = useState(() => extrairModeloLuna(localizacao.state))
  const [nivelEscolhido, setNivelEscolhido] = useState(() => extrairNivelLuna(localizacao.state) ?? NIVEL_PADRAO)

  const veioDoStreamRef = useRef(false)

  const { data: dadosMe } = useQuery({
    queryKey: ['me'],
    queryFn: () => apiChamada<RespostaMe>('/api/auth/me', { semRedirect: true }),
  })
  const nomeUsuario = dadosMe?.usuario?.nome ?? ''

  const { data: dadosCatalogo } = useQuery({
    queryKey: ['luna-catalogo'],
    queryFn: () => apiChamada<RespostaCatalogoLuna>('/api/luna/catalogo'),
  })
  const catalogo = useMemo(() => dadosCatalogo?.catalogo ?? [], [dadosCatalogo])

  const { data: dadosChats } = useQuery({
    queryKey: ['luna-chats'],
    queryFn: () => apiChamada<RespostaChatsLuna>('/api/luna/chats'),
  })
  const conversas = useMemo(() => {
    const lista = dadosChats?.chats ?? []

    return [...lista].sort((a, b) => {
      const ta = a.atualizado_em ?? a.criado_em ?? ''
      const tb = b.atualizado_em ?? b.criado_em ?? ''
      if (ta === tb) {
        if (a.id === b.id) return 0
        return a.id < b.id ? 1 : -1
      }
      return ta < tb ? 1 : -1
    })
  }, [dadosChats])

  const historico = useInfiniteQuery({
    queryKey: ['luna-mensagens', chatId],
    queryFn: ({ pageParam }) => buscarPaginaHistorico(chatId, pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (ultimaPagina) => ultimaPagina.proximo_cursor,
    enabled: chatId !== '',
  })

  const mensagens = useMemo(() => {
    const paginas = historico.data?.pages ?? []
    return [...paginas]
      .reverse()
      .flatMap((pagina) => [...pagina.mensagens].reverse())
  }, [historico.data])

  const conversaAtual = useMemo(
    () => conversas.find((conversa) => conversa.id === chatId) ?? null,
    [conversas, chatId],
  )

  const travado = chatId !== '' || streamando
  const modeloAtivo = travado
    ? (conversaAtual?.modelo ?? modeloEscolhido)
    : modeloEscolhido
  const nivelAtivo = travado
    ? (conversaAtual?.thinking_level ?? nivelEscolhido)
    : nivelEscolhido

  const modeloDoCatalogo = useMemo(
    () => catalogo.find((modelo) => modelo.id === modeloAtivo) ?? null,
    [catalogo, modeloAtivo],
  )
  const rotuloModelo = modeloDoCatalogo?.nome_exibicao ?? modeloAtivo
  const niveisDisponiveis = resolverNiveis(modeloDoCatalogo?.thinking_levels)

  const acceptAtivo = useMemo(
    () => definirAccept(modeloDoCatalogo?.arquivos_permitidos ?? []),
    [modeloDoCatalogo],
  )

  useEffect(() => {
    if (modeloEscolhido !== '' || catalogo.length === 0) return
    const padrao =
      catalogo.find((modelo) => modelo.id === MODELO_PADRAO) ?? catalogo[0]
    setModeloEscolhido(padrao.id)
  }, [catalogo, modeloEscolhido])

  const tituloConversa = tituloLocal ?? conversaAtual?.titulo ?? 'Luna'

  const controladorRef = useRef<AbortController | null>(null)
  const chatIdRef = useRef(chatId)
  useEffect(() => {
    chatIdRef.current = chatId
  }, [chatId])

  useEffect(() => {
    if (veioDoStreamRef.current) {
      veioDoStreamRef.current = false
      return
    }
    controladorRef.current?.abort()
    setTextoParcial('')
    setTrace('')
    setTraceAberto(false)
    setFerramentas([])
    setNotas([])
    setErroStream(null)
    setSugestaoFalha(null)
    setBackoff(null)
    setLimiteAtingido(null)
    setMensagemLocal(null)
    setTituloLocal(null)
    setErroEnvio(null)
    setQuotaTarefas(null)
    setBloqueado(false)
    setMensagemBloqueio(null)
    setAprovacaoPendente(null)
    setAprovacoesResolvidas([])
    setAprovacaoDisclosureAberta(null)
    setMenuAberto(null)
  }, [chatId])

  useEffect(() => {
    if (conversaAtual?.bloqueado) {
      setBloqueado(true)
      setMensagemBloqueio(MENSAGENS_BLOQUEIO.inesperado)
    }
  }, [conversaAtual?.bloqueado])

  useEffect(() => {
    return () => {
      controladorRef.current?.abort()
      cancelarAgendamentosDeFlush()
    }
  }, [])

  const ultimaUsuarioHistorico = useMemo(() => {
    for (let indice = mensagens.length - 1; indice >= 0; indice -= 1) {
      if (mensagens[indice].role === 'user') return mensagens[indice]
    }
    return null
  }, [mensagens])
  const ultimaAssistenteHistorico = useMemo(() => {
    for (let indice = mensagens.length - 1; indice >= 0; indice -= 1) {
      if (mensagens[indice].role === 'assistant') return mensagens[indice]
    }
    return null
  }, [mensagens])

  const mostrarUsuarioLocal =
    mensagemLocal !== null && mensagemLocal !== ultimaUsuarioHistorico?.conteudo
  const mostrarAssistenteLocal =
    textoParcial !== '' && textoParcial !== ultimaAssistenteHistorico?.conteudo
  const mostrarTraceLocal = trace !== '' && trace !== (ultimaAssistenteHistorico?.thinking_process ?? '')

  useEffect(() => {
    if (menuAberto === null) return
    function aoClicarFora(evento: MouseEvent): void {
      if (!(evento.target instanceof HTMLElement)) return
      if (!evento.target.closest('[data-menu-luna]')) setMenuAberto(null)
    }
    function aoTeclar(evento: KeyboardEvent): void {
      if (evento.key === 'Escape') setMenuAberto(null)
    }
    document.addEventListener('mousedown', aoClicarFora)
    document.addEventListener('keydown', aoTeclar)
    return () => {
      document.removeEventListener('mousedown', aoClicarFora)
      document.removeEventListener('keydown', aoTeclar)
    }
  }, [menuAberto])

  useEffect(() => {
    if (!drawerAberto) return
    function aoTeclarDrawer(evento: KeyboardEvent): void {
      if (evento.key === 'Escape') setDrawerAberto(false)
    }
    document.addEventListener('keydown', aoTeclarDrawer)
    return () => document.removeEventListener('keydown', aoTeclarDrawer)
  }, [drawerAberto])

  const bufferTextoRef = useRef('')

  const bufferPensamentoRef = useRef('')

  const temporizadorFlushRef = useRef<number | null>(null)

  const ultimoFlushRef = useRef(0)

  function cancelarAgendamentosDeFlush(): void {
    if (temporizadorFlushRef.current !== null) {
      window.clearTimeout(temporizadorFlushRef.current)
      temporizadorFlushRef.current = null
    }
  }

  function descarregarBuffers(): void {
    cancelarAgendamentosDeFlush()
    const texto = bufferTextoRef.current
    const pensamento = bufferPensamentoRef.current
    bufferTextoRef.current = ''
    bufferPensamentoRef.current = ''
    ultimoFlushRef.current = performance.now()
    if (texto !== '') setTextoParcial((atual) => atual + texto)
    if (pensamento !== '') setTrace((atual) => atual + pensamento)
  }

  function agendarFlush(): void {
    if (temporizadorFlushRef.current !== null) return
    const resta = Math.max(
      0,
      JANELA_COALESCENCIA_MS - (performance.now() - ultimoFlushRef.current),
    )
    temporizadorFlushRef.current = window.setTimeout(() => {
      temporizadorFlushRef.current = null
      descarregarBuffers()
    }, resta)
  }

  useEffect(() => {
    function aoVoltarAba(): void {
      if (document.visibilityState === 'visible') descarregarBuffers()
    }
    document.addEventListener('visibilitychange', aoVoltarAba)
    return () => document.removeEventListener('visibilitychange', aoVoltarAba)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  function tratarEvento(evento: EventoStreamLuna): void {
    switch (evento.tipo) {
      case 'chat_criado': {
        setTituloLocal(evento.titulo)
        chatIdRef.current = evento.chat_id

        veioDoStreamRef.current = true
        navegar(`/luna/c/${evento.chat_id}`, { replace: true })
        break
      }
      case 'pensamento':
        bufferPensamentoRef.current += evento.conteudo
        agendarFlush()
        break
      case 'texto':
        bufferTextoRef.current += evento.conteudo
        agendarFlush()

        const textoBruto = bufferTextoRef.current
        if (
          textoBruto.includes('Você atingiu o limite diário de') &&
          textoBruto.includes('pedidos de tarefas')
        ) {
          const inicio = textoBruto.indexOf('Você atingiu o limite diário de')
          const fim = textoBruto.indexOf('Tente novamente amanhã!')
          if (inicio !== -1 && fim !== -1) {
            const trechoServidor = textoBruto.slice(inicio, fim + 'Tente novamente amanhã!'.length)
            setQuotaTarefas(trechoServidor)
          }
        }

        setFerramentas((atuais) =>
          atuais.map((ferramenta) =>
            ferramenta.rodando ? { ...ferramenta, rodando: false } : ferramenta,
          ),
        )
        break
      case 'ferramenta':
        setFerramentas((atuais) => [...atuais, { nome: evento.conteudo, rodando: true }])
        break
      case 'fim':
        descarregarBuffers()
        setTraceAberto(false)
        setFerramentas((atuais) =>
          atuais.map((ferramenta) => ({ ...ferramenta, rodando: false })),
        )
        break
      case 'erro': {
        descarregarBuffers()
        setFerramentas((atuais) =>
          atuais.map((ferramenta) => ({ ...ferramenta, rodando: false })),
        )
        const cruErro = (evento.conteudo ?? '').trim()
        if (chatIdRef.current !== '') {
          setErroStream(null)
          setTextoParcial('')
          setTrace('')
          setBloqueado(true)
          setMensagemBloqueio(
            cruErro !== '' ? cruErro : MENSAGENS_BLOQUEIO.inesperado,
          )
        } else {
          setErroStream(evento.conteudo)
        }
        break
      }
      case 'fallback':
        setNotas((atuais) => [...atuais, evento.conteudo])
        break
      case 'bloqueado': {
        descarregarBuffers()
        const cru = (evento.conteudo ?? '').trim()
        setBloqueado(true)
        setMensagemBloqueio(cru !== '' ? cru : MENSAGENS_BLOQUEIO.inesperado)
        setTextoParcial('')
        setTrace('')
        setFerramentas((atuais) =>
          atuais.map((ferramenta) => ({ ...ferramenta, rodando: false })),
        )
        break
      }
      case 'backoff':
        descarregarBuffers()
        setTextoParcial('')
        setTrace('')
        setBackoff({ segundos: evento.esperar_segundos, tentativa: evento.tentativa })
        break
      case 'falha_final': {
        descarregarBuffers()
        setBackoff(null)
        if (
          evento.sugerir_modelo === undefined &&
          typeof evento.conteudo === 'string' &&
          evento.conteudo.trim() !== ''
        ) {
          setTextoParcial('')
          setTrace('')
          const cruFalha = evento.conteudo.trim()
          if (chatIdRef.current !== '') {
            setErroStream(null)
            setBloqueado(true)
            setMensagemBloqueio(
              cruFalha !== '' ? cruFalha : MENSAGENS_BLOQUEIO.inesperado,
            )
          } else {
            setErroStream(evento.conteudo)
          }
        } else {
          setSugestaoFalha(evento.sugerir_modelo ?? null)
          setBloqueado(true)
        }
        break
      }
      case 'aprovacao': {
        setAprovacaoPendente(evento)
        break
      }
    }
  }

  async function enviar(texto: string): Promise<void> {
    const conteudo = texto.trim()

    if (
      (!conteudo && anexo === null) ||
      streamando ||
      bloqueado ||
      aprovacaoPendente !== null
    )
      return

    setRascunho('')
    setMensagemLocal(conteudo)
    setTextoParcial('')
    setTrace('')
    setFerramentas([])
    setNotas([])
    setErroStream(null)
    setSugestaoFalha(null)
    setBackoff(null)
    setBloqueado(false)
    setMensagemBloqueio(null)
    setErroEnvio(null)
    setLimiteAtingido(null)
    setStreamando(true)

    setAnexo(null)
    if (arquivoInputRef.current) arquivoInputRef.current.value = ''

    const formulario = new FormData()
    formulario.append('mensagem', conteudo)
    if (chatIdRef.current) formulario.append('chat_id', chatIdRef.current)
    formulario.append('modelo', modeloAtivo)
    formulario.append('thinking_level', resolverNivel(nivelAtivo, niveisDisponiveis))
    if (anexo) formulario.append('arquivo', anexo.arquivo, anexo.nome)

    const controlador = new AbortController()
    controladorRef.current = controlador
    try {
      await apiChamadaSSE<EventoStreamLuna>(
        '/api/luna/chat/stream',
        { metodo: 'POST', formulario },
        { onEvento: tratarEvento, sinal: controlador.signal },
      )
    } catch (erro) {
      setTextoParcial('')
      setTrace('')
      if (erro instanceof ApiErro) {
        if (erro.status === 429) {
          setBackoff(null)
          setLimiteAtingido(_regime429(erro))
        } else if (chatIdRef.current !== '') {
          setErroEnvio(null)
          setBloqueado(true)
          setMensagemBloqueio(
            erro.erro?.trim() !== ''
              ? (erro.erro ?? MENSAGENS_BLOQUEIO.inesperado)
              : MENSAGENS_BLOQUEIO.inesperado,
          )
        } else {
          setErroEnvio(erro.erro)
        }
      } else {
        setErroEnvio('Erro de conexão. Tente novamente.')
      }
    } finally {
      descarregarBuffers()
      const abortado = controlador.signal.aborted
      controladorRef.current = null
      setStreamando(false)
      if (abortado) {
        setTextoParcial('')
        setTrace('')
        setBackoff(null)
      }
      void queryCliente.invalidateQueries({ queryKey: ['luna-chats'] })
      void queryCliente.invalidateQueries({
        queryKey: ['luna-mensagens', chatIdRef.current],
      })
    }
  }

  async function apagarConversa(id: string): Promise<void> {
    const confirmado = window.confirm(
      'Tem certeza que deseja apagar esta conversa? Esta ação não pode ser desfeita.',
    )
    if (!confirmado) return
    try {
      await apiChamada(`/api/luna/chats/${id}`, { metodo: 'DELETE' })
      setErroSidebar(null)
      void queryCliente.invalidateQueries({ queryKey: ['luna-chats'] })
      if (id === chatId) navegar('/luna')
    } catch {
      setErroSidebar('Erro ao deletar.')
    }
  }

  const arquivoInputRef = useRef<HTMLInputElement>(null)

  function selecionarArquivo(evento: ChangeEvent<HTMLInputElement>): void {
    const arquivo = evento.target.files?.[0]
    if (!arquivo) return
    evento.target.value = ''
    setErroAnexo(null)
    if (arquivo.size > LIMITE_ANEXO_BYTES) {
      setErroAnexo(mensagemAnexoGrande(arquivo.size))
      return
    }
    const entrada: ArquivoAnexado = { arquivo, nome: arquivo.name, preview: null }
    setAnexo(entrada)

    if (arquivo.type.startsWith('image/')) {
      const leitor = new FileReader()
      leitor.onload = (resultado) => {
        setAnexo((atual) =>
          atual && atual.arquivo === arquivo
            ? { ...atual, preview: (resultado.target?.result as string) ?? null }
            : atual,
        )
      }
      leitor.readAsDataURL(arquivo)
    }
  }

  function removerArquivo(): void {
    setAnexo(null)
    setErroAnexo(null)
    if (arquivoInputRef.current) arquivoInputRef.current.value = ''
  }

  const listaRef = useRef<HTMLDivElement>(null)

  const prependRef = useRef<{ contagem: number } | null>(null)

  const pertoDoFimRef = useRef(true)

  function aoRolar(): void {
    const elemento = listaRef.current
    if (!elemento) return

    pertoDoFimRef.current =
      elemento.scrollHeight - elemento.scrollTop - elemento.clientHeight < 64
    if (
      elemento.scrollTop <= 8 &&
      historico.hasNextPage &&
      !historico.isFetchingNextPage
    ) {
      prependRef.current = { contagem: mensagens.length }
      void historico.fetchNextPage()
    }
  }

  useEffect(() => {
    const elemento = listaRef.current
    if (!elemento) return
    const marca = prependRef.current
    if (marca !== null) {
      if (mensagens.length > marca.contagem) {
        prependRef.current = null
        return
      }
      if (!historico.isFetchingNextPage) {
        prependRef.current = null
      }
    }

    if (pertoDoFimRef.current) elemento.scrollTop = elemento.scrollHeight
  }, [
    mensagens.length,
    textoParcial,
    trace,
    historico.isFetchingNextPage,
  ])

  const erroFatal = historico.error
  const conversaInexistente = erroFatal instanceof ApiErro && erroFatal.status === 404

  return (
    <div className={estilos.pagina}>
      <Navbar />

      <MascoteOrbit
        expressao="pensativo"
        frases={[
          'A Luna tá ocupada pilotando a IA. Eu só observo.',
          'Shhh... preciso pensar. A Luna resolve, eu confio.',
          'Streaming na rede: fique de olho na resposta aparecer.',
          'Sou só o mascote, mas adorei esse papo sobre IA.',
          'Se a resposta sumir, volta aqui. O universo conserta.',
        ]}
      />
      <div className={estilos.shell}>

        {drawerAberto ? (
          <button
            type="button"
            className={estilos.overlay}
            aria-label="Fechar menu"
            onClick={() => setDrawerAberto(false)}
          />
        ) : null}

        <aside
          className={`${estilos.sidebar} ${
            drawerAberto ? estilos.sidebarAberta : ''
          }`}
          aria-label="Conversas da Luna"
        >
          <div className={estilos.sidebarCabecalho}>
            <Botao
              variante="secundario"
              bloqueia
              className={estilos.novaConversa}
              onClick={() => {
                setDrawerAberto(false)
                navegar('/luna')
              }}
            >
              <Plus size={16} aria-hidden="true" />
              Nova Conversa
            </Botao>
          </div>

          <div className={estilos.listaConversas}>
            {conversas.length === 0 ? (
              <p className={estilos.vazioSidebar}>Nenhuma conversa iniciada.</p>
            ) : (
              conversas.map((conversa) => {
                const nivel = conversa.thinking_level ?? ''
                const rotuloCatalogo =
                  catalogo.find((modelo) => modelo.id === conversa.modelo)
                    ?.nome_exibicao ?? conversa.modelo
                return (
                  <div
                    key={conversa.id}
                    className={`${estilos.conversaItem} ${
                      conversa.id === chatId ? estilos.conversaAtiva : ''
                    }`}
                  >
                    <Link
                      to={`/luna/c/${conversa.id}`}
                      className={estilos.conversaLink}
                      onClick={() => setDrawerAberto(false)}
                    >
                      <span className={estilos.conversaTitulo}>{conversa.titulo}</span>
                      <span className={estilos.conversaMeta}>
                        <span
                          className={estilos.badgeNivel}
                          data-nivel={nivel}
                          title={ROTULO_NIVEL[nivel] ?? nivel}
                        >
                          {ROTULO_NIVEL[nivel] ?? nivel}
                        </span>
                        <span className={estilos.badgeModelo} data-modelo={conversa.modelo}>
                          {rotuloCatalogo}
                        </span>
                        <span className={estilos.dataConversa}>
                          {formatarData(conversa.atualizado_em ?? conversa.criado_em)}
                        </span>
                      </span>
                    </Link>
                    <button
                      type="button"
                      className={estilos.apagarConversa}
                      aria-label="Deletar conversa"
                      onClick={() => void apagarConversa(conversa.id)}
                    >
                      <Trash2 size={16} aria-hidden="true" />
                    </button>
                  </div>
                )
              })
            )}
            {erroSidebar ? (
              <p className={estilos.erroSidebar} role="alert">
                {erroSidebar}
              </p>
            ) : null}
          </div>
        </aside>

        <div className={estilos.principal}>
          <header className={estilos.cabecalho}>
            <button
              type="button"
              className={estilos.menuDrawer}
              aria-label={drawerAberto ? 'Fechar menu' : 'Abrir menu'}
              aria-expanded={drawerAberto}
              onClick={() => setDrawerAberto((atual) => !atual)}
            >
              {drawerAberto ? (
                <X size={20} aria-hidden="true" />
              ) : (
                <Menu size={20} aria-hidden="true" />
              )}
            </button>

            <img src="/favicon.svg" alt="" className={estilos.avatarLuna} />

            <div className={estilos.tituloBloco}>
              <div className={estilos.tituloLinha}>
                <h1 className={estilos.titulo}>{tituloConversa}</h1>

                {chatId !== '' ? (
                  <span
                    className={estilos.badgeNivel}
                    data-nivel={nivelAtivo}
                    title={ROTULO_NIVEL[nivelAtivo] ?? nivelAtivo}
                  >
                    {ROTULO_NIVEL[nivelAtivo] ?? nivelAtivo}
                  </span>
                ) : null}
              </div>
              <p className={estilos.subtitulo}>Assistente IA do IF ORBIT</p>
            </div>

            <div className={estilos.seletores} data-menu-luna>
              <div className={estilos.seletor}>
                <button
                  type="button"
                  className={estilos.seletorTrigger}
                  aria-haspopup="true"
                  aria-expanded={menuAberto === 'modelo'}
                  disabled={travado}
                  title={
                    travado
                      ? 'Modelo travado após a primeira mensagem (D-12).'
                      : undefined
                  }
                  onClick={() =>
                    setMenuAberto((atual) => (atual === 'modelo' ? null : 'modelo'))
                  }
                >
                  <Cpu size={16} aria-hidden="true" />
                  <span className={estilos.seletorRotulo}>{rotuloModelo}</span>
                  <ChevronDown size={14} aria-hidden="true" />
                </button>
                {menuAberto === 'modelo' ? (
                  <div className={estilos.menu} role="menu" aria-label="Modelo de IA">
                    <p className={estilos.menuCabecalho}>Modelo de IA</p>
                    {catalogo.map((modelo) => {
                      const IconeModelo = ICONE_MODELO[modelo.id] ?? ICONE_MODELO_PADRAO
                      return (
                        <button
                          key={modelo.id}
                          type="button"
                          role="menuitem"
                          className={`${estilos.menuItem} ${
                            modelo.id === modeloAtivo ? estilos.menuItemAtivo : ''
                          }`}
                          disabled={travado}
                          aria-disabled={travado}
                          onClick={() => {
                            setModeloEscolhido(modelo.id)
                            setMenuAberto(null)
                          }}
                        >
                          <IconeModelo size={14} aria-hidden="true" />
                          {modelo.nome_exibicao}
                        </button>
                      )
                    })}
                    {travado ? (
                      <p className={estilos.menuNota}>
                        Modelo bloqueado para esta conversa.
                      </p>
                    ) : null}
                  </div>
                ) : null}
              </div>

              <div className={estilos.seletor}>
                <button
                  type="button"
                  className={estilos.seletorTrigger}
                  aria-haspopup="true"
                  aria-expanded={menuAberto === 'nivel'}
                  disabled={travado}
                  title={
                    travado
                      ? 'Nível de raciocínio travado após a primeira mensagem (D-12).'
                      : undefined
                  }
                  onClick={() =>
                    setMenuAberto((atual) => (atual === 'nivel' ? null : 'nivel'))
                  }
                >
                  <Brain size={16} aria-hidden="true" />
                  <span className={estilos.seletorRotulo}>
                    {ROTULO_NIVEL[nivelAtivo] ?? nivelAtivo}
                  </span>
                  <ChevronDown size={14} aria-hidden="true" />
                </button>
                {menuAberto === 'nivel' ? (
                  <div className={estilos.menu} role="menu" aria-label="Nível de pensamento">
                    <p className={estilos.menuCabecalho}>Configurações</p>
                    {niveisDisponiveis.map((nivel) => {
                      const IconeNivel = ICONE_NIVEL[nivel] ?? Brain
                      return (
                        <button
                          key={nivel}
                          type="button"
                          role="menuitem"
                          className={`${estilos.menuItem} ${
                            nivel === nivelAtivo ? estilos.menuItemAtivo : ''
                          }`}
                          disabled={travado}
                          aria-disabled={travado}
                          onClick={() => {
                            setNivelEscolhido(nivel)
                            setMenuAberto(null)
                          }}
                        >
                          <IconeNivel size={14} aria-hidden="true" />
                          {ROTULO_NIVEL_COMPLETO[nivel] ?? ROTULO_NIVEL[nivel] ?? nivel}
                        </button>
                      )
                    })}

                    {modeloDoCatalogo?.nota ? (
                      <p className={estilos.menuNota}>{modeloDoCatalogo.nota}</p>
                    ) : null}
                    {travado ? (
                      <p className={estilos.menuNota}>
                        Nível bloqueado para esta conversa.
                      </p>
                    ) : null}
                  </div>
                ) : null}
              </div>
            </div>
          </header>

          <div
            className={estilos.mensagens}
            ref={listaRef}
            onScroll={aoRolar}
            aria-live="polite"
          >
            {conversaInexistente ? (
              <div className={estilos.cartaoAviso} role="alert">
                <p className={estilos.cartaoAvisoTexto}>Conversa não encontrada.</p>
                <Botao variante="secundario" onClick={() => navegar('/luna')}>
                  Nova conversa
                </Botao>
              </div>
            ) : null}

            {historico.isPending && chatId !== '' ? (
              <p className={estilos.centro}>Carregando…</p>
            ) : null}

            {mensagens.length === 0 && !mostrarAssistenteLocal && !streamando && !conversaInexistente ? (
              <div className={estilos.vazio}>
                <img src="/favicon.svg" alt="" className={estilos.vazioIcone} />
                <h3 className={estilos.vazioTitulo}>Olá! Eu sou a Luna.</h3>
                <p className={estilos.vazioTexto}>{TEXTO_ESTADO_VAZIO}</p>
                <div className={estilos.sugestoes}>
                  {SUGESTOES.map((sugestao) => (
                    <button
                      key={sugestao}
                      type="button"
                      className={estilos.sugestao}
                      onClick={() => void enviar(sugestao)}
                    >
                      {sugestao}
                    </button>
                  ))}
                </div>
              </div>
            ) : null}

            {mensagens.map((mensagem) => {
              const doUsuario = mensagem.role === 'user'
              return (
                <div
                  key={mensagem.id}
                  className={`${estilos.linha} ${
                    doUsuario ? estilos.linhaUsuario : estilos.linhaAssistente
                  }`}
                >
                  {doUsuario ? (
                    <span className={estilos.avatarUsuario} aria-hidden="true">
                      {(nomeUsuario || '?').charAt(0).toUpperCase()}
                    </span>
                  ) : (
                    <img
                      src="/favicon.svg"
                      alt=""
                      className={estilos.avatarMensagem}
                    />
                  )}
                  <div className={estilos.coluna}>
                    {doUsuario ? (
                      <>
                        <AnexoPersistido mensagem={mensagem} />
                        {mensagem.conteudo.trim() === '' ? null : (
                          <div className={estilos.balaoUsuario}>
                            {mensagem.conteudo}
                          </div>
                        )}
                      </>
                    ) : (
                      <>

                        {mensagem.thinking_process ? (
                          <div className={estilos.trace}>
                            <button
                              type="button"
                              className={estilos.traceCabecalho}
                              aria-expanded={traceAberto}
                              onClick={() => setTraceAberto((atual) => !atual)}
                            >
                              <Brain size={14} aria-hidden="true" />
                              Pensamento
                              <ChevronDown size={14} aria-hidden="true" />
                            </button>
                            {traceAberto ? (
                              <div className={estilos.traceCorpo}>
                                <MensagemMarkdown conteudo={mensagem.thinking_process} />
                              </div>
                            ) : null}
                          </div>
                        ) : null}
                        <div className={estilos.balaoAssistente}>
                          <MensagemMarkdown conteudo={mensagem.conteudo} />
                        </div>
                      </>
                    )}
                    <div className={estilos.meta}>
                      {formatarHora(mensagem.criado_em) ? (
                        <span>{formatarHora(mensagem.criado_em)}</span>
                      ) : null}
                      {!doUsuario && mensagem.modelo_usado ? (
                        <span className={estilos.metaModelo}>{mensagem.modelo_usado}</span>
                      ) : null}
                    </div>
                  </div>
                </div>
              )
            })}

            {aprovacoesResolvidas.map((resolucao) => {
              const aprovado = resolucao.decisao === 'aprovar'
              const disclosureAberta =
                aprovacaoDisclosureAberta === resolucao.pedidoId
              return (
                <div
                  key={resolucao.pedidoId}
                  className={`${estilos.linha} ${estilos.linhaAssistente}`}
                >
                  <img
                    src="/favicon.svg"
                    alt=""
                    className={estilos.avatarMensagem}
                  />
                  <div className={estilos.coluna}>
                    <div className={estilos.balaoAssistente}>
                      <div
                        className={estilos.aprovacaoResolvida}
                        data-tipo={aprovado ? 'aprovado' : 'recusado'}
                      >
                        {aprovado ? (
                          <CircleCheck size={14} aria-hidden="true" />
                        ) : (
                          <CircleX size={14} aria-hidden="true" />
                        )}
                        <span>
                          {aprovado
                            ? `Aprovado — gravado em ${resolucao.alvo}.`
                            : 'Recusado — nada foi gravado.'}
                        </span>
                        <span className={estilos.aprovacaoTimestamp}>
                          {new Date(resolucao.resolvidoEm).toLocaleTimeString(
                            'pt-BR',
                            { hour: '2-digit', minute: '2-digit' },
                          )}
                        </span>
                      </div>
                      {resolucao.preview ? (
                        <div className={estilos.aprovacaoDisclosure}>
                          <button
                            type="button"
                            className={estilos.aprovacaoDisclosureTrigger}
                            aria-expanded={disclosureAberta}
                            onClick={() =>
                              setAprovacaoDisclosureAberta(
                                disclosureAberta
                                  ? null
                                  : resolucao.pedidoId,
                              )
                            }
                          >
                            <ChevronDown
                              size={14}
                              className={
                                disclosureAberta
                                  ? estilos.aprovacaoChevronAberto
                                  : ''
                              }
                              aria-hidden="true"
                            />
                            Prévia
                          </button>
                          {disclosureAberta && (
                            <div className={estilos.aprovacaoPreview}>
                              <MensagemMarkdown
                                conteudo={
                                  resolucao.preview.conteudo ??
                                  resolucao.preview.url ??
                                  ''
                                }
                              />
                            </div>
                          )}
                        </div>
                      ) : null}
                    </div>
                    <div className={estilos.meta}>
                      <span
                        className={estilos.aprovacaoTimestampMeta}>
                        {new Date(resolucao.resolvidoEm).toLocaleTimeString(
                          'pt-BR',
                          { hour: '2-digit', minute: '2-digit' },
                        )}
                      </span>
                    </div>
                  </div>
                </div>
              )
            })}

            {mostrarUsuarioLocal ? (
              <div className={`${estilos.linha} ${estilos.linhaUsuario}`}>
                <span className={estilos.avatarUsuario} aria-hidden="true">
                  {(nomeUsuario || '?').charAt(0).toUpperCase()}
                </span>
                <div className={estilos.coluna}>
                  <div className={estilos.balaoUsuario}>{mensagemLocal}</div>
                </div>
              </div>
            ) : null}

            {mostrarAssistenteLocal ||
            mostrarTraceLocal ||
            ferramentas.length > 0 ||
            notas.length > 0 ||
            erroStream !== null ||
            mensagemBloqueio !== null ||
            sugestaoFalha !== null ? (
              <div className={`${estilos.linha} ${estilos.linhaAssistente}`}>
                <img src="/favicon.svg" alt="" className={estilos.avatarMensagem} />
                <div className={estilos.coluna}>

                  {mostrarTraceLocal ? (
                    <div className={estilos.traceVivo}>
                      <p className={estilos.traceVivoCabecalho}>
                        <Loader2
                          size={14}
                          className={estilos.girando}
                          aria-hidden="true"
                        />
                        Pensando...
                      </p>
                      <p className={estilos.traceVivoTexto}>{trace}</p>
                    </div>
                  ) : null}

                  {ferramentas.length > 0 ? (
                    <div className={estilos.chips}>
                      {ferramentas.map((ferramenta, indice) => {
                        const definicao = ROTULO_FERRAMENTA[ferramenta.nome]
                        const rotulo = definicao?.rotulo ?? `Usando ${ferramenta.nome}`
                        const Icone = definicao?.Icone ?? Wrench
                        return (
                          <span
                            key={`${ferramenta.nome}-${indice}`}
                            className={
                              ferramenta.rodando
                                ? estilos.chipRodando
                                : estilos.chipConcluido
                            }
                          >
                            {ferramenta.rodando ? (
                              <Icone size={14} aria-hidden="true" />
                            ) : (
                              <Check size={14} aria-hidden="true" />
                            )}
                            {rotulo}
                          </span>
                        )
                      })}
                    </div>
                  ) : null}

                  {mostrarAssistenteLocal ? (
                    <div className={estilos.balaoAssistente}>
                      <MensagemMarkdown conteudo={textoParcial} />
                    </div>
                  ) : null}

                  {notas.map((nota) => (
                    <p key={nota} className={estilos.notaFallback}>
                      {nota}
                    </p>
                  ))}

                  {erroStream !== null ? (
                    <div className={estilos.balaoErro} role="alert">
                      <AlertTriangle size={16} aria-hidden="true" />
                      <span>{erroStream}</span>
                    </div>
                  ) : null}

                  {mensagemBloqueio !== null ? (
                    <div className={estilos.balaoAssistente}>
                      <MensagemMarkdown conteudo={mensagemBloqueio} />
                    </div>
                  ) : null}

                  {sugestaoFalha !== null ? (
                    <div className={estilos.balaoErro} role="alert">
                      <AlertTriangle size={16} aria-hidden="true" />
                      <div>
                        <p>Servidor ocupado após 10 tentativas.</p>
                        <p>
                          Nada foi perdido — sua mensagem está no histórico. O modelo
                          desta conversa fica travado (lock D-12):
                        </p>
                        <p>
                          Sugestão: inicie uma nova conversa com{' '}
                          <strong>{sugestaoFalha.nome}</strong>.
                        </p>
                        <div className={estilos.acoes}>
                          <Botao
                            variante="primario"
                            onClick={() => {
                              setModeloEscolhido(sugestaoFalha.id)
                              navegar('/luna')
                            }}
                          >
                            Nova conversa com {sugestaoFalha.nome}
                          </Botao>
                          <Botao variante="secundario" onClick={() => setSugestaoFalha(null)}>
                            Fechar
                          </Botao>
                        </div>
                      </div>
                    </div>
                  ) : null}
                </div>
              </div>
            ) : null}

            {aprovacaoPendente !== null ? (
              <div className={`${estilos.linha} ${estilos.linhaAssistente}`}>
                <img
                  src="/favicon.svg"
                  alt=""
                  className={estilos.avatarMensagem}
                />
                <div className={estilos.coluna}>
                  <CartaoAprovacao
                    pedido={aprovacaoPendente}
                    onResolucao={aoResolverAprovacao}
                  />
                </div>
              </div>
            ) : null}
          </div>

          <div className={estilos.composerArea}>
            {backoff ? (
              <BannerBackoff
                esperarSegundos={backoff.segundos}
                tentativa={backoff.tentativa}
                onCancelar={() => controladorRef.current?.abort()}
              />
            ) : null}

            {limiteAtingido ? (
              <div className={estilos.painelQuota} role="alert">
                <AlertTriangle size={16} aria-hidden="true" />
                <span>
                  {limiteAtingido === 'cap'
                    ? CONTEUDO_CAP_DIARIO
                    : CONTEUDO_LIMITER}
                </span>
              </div>
            ) : null}

            {bloqueado ? (
              <div className={estilos.bannerBloqueado} role="alert">
                <AlertTriangle size={16} aria-hidden="true" />
                <span>
                  Chat encerrado. <strong>Inicie uma nova conversa</strong> para
                  continuar.
                </span>
                <button
                  type="button"
                  className={estilos.bannerAcao}
                  onClick={() => navegar('/luna')}
                >
                  Nova conversa
                </button>
              </div>
            ) : null}

            {erroEnvio ? (
              <p className={estilos.erroInline} role="alert">
                {erroEnvio}
              </p>
            ) : null}

            {anexo ? (
              <div className={estilos.anexos}>
                <div className={estilos.chipAnexoPendente}>
                  {anexo.preview ? (
                    <img
                      src={anexo.preview}
                      alt={anexo.nome}
                      className={estilos.miniaturaAnexo}
                    />
                  ) : null}
                  <span className={estilos.nomeAnexo}>{anexo.nome}</span>
                  <button
                    type="button"
                    className={estilos.removerAnexo}
                    aria-label="Remover arquivo"
                    onClick={() => removerArquivo()}
                  >
                    <X size={14} aria-hidden="true" />
                  </button>
                </div>
              </div>
            ) : null}
            {erroAnexo ? (
              <p className={estilos.painelAnexoGrande} role="alert">
                <AlertTriangle size={16} aria-hidden="true" />
                {erroAnexo}
              </p>
            ) : null}

            {quotaTarefas ? (
              <p className={estilos.painelQuotaTarefas} role="alert">
                {quotaTarefas}
              </p>
            ) : null}

            <form
              className={estilos.composer}
              onSubmit={(e) => {
                e.preventDefault()
                void enviar(rascunho)
              }}
            >

              <input
                ref={arquivoInputRef}
                type="file"
                accept={acceptAtivo}
                className={estilos.arquivoInput}
                onChange={(e) => selecionarArquivo(e)}
              />
              <button
                type="button"
                className={estilos.anexar}
                aria-label="Anexar arquivo"
                onClick={() => arquivoInputRef.current?.click()}
              >
                <Paperclip size={18} aria-hidden="true" />
              </button>
              <textarea
                className={estilos.area}
                placeholder="Pergunte algo à Luna..."
                aria-label="Mensagem para a Luna"
                rows={1}
                value={rascunho}
                disabled={
                  streamando || bloqueado || aprovacaoPendente !== null
                }
                onChange={(e) => {
                  setRascunho(e.target.value)
                  const elemento = e.target
                  elemento.style.height = 'auto'
                  elemento.style.height = `${Math.min(
                    Math.max(elemento.scrollHeight, 40),
                    160,
                  )}px`
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault()
                    void enviar(rascunho)
                  }
                }}
              />
              <button
                type="submit"
                className={estilos.enviar}
                aria-label="Enviar mensagem"
                disabled={
                  streamando ||
                  bloqueado ||
                  aprovacaoPendente !== null ||
                  (rascunho.trim() === '' && anexo === null)
                }
                aria-busy={
                  streamando || aprovacaoPendente !== null || undefined
                }
              >
                <Send size={18} aria-hidden="true" />
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  )
}
