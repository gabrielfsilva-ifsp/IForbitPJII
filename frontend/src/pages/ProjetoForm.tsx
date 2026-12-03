import { Fragment, useEffect, useMemo, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { useNavigate, useParams } from 'react-router'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  ArrowLeft,
  Plus,
  SpellCheck,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react'
import { apiChamada, apiChamadaSSE, ApiErro } from '../api/cliente'
import type {
  NivelPensamento,
  Projeto,
  RespostaCatalogoLuna,
  RespostaProjetoDetalhe,
} from '../api/tipos'
import BannerBackoff from '../components/BannerBackoff'
import { Botao } from '../components/Botao'
import { Campo } from '../components/Campo'
import { CampoTexto } from '../components/CampoTexto'
import { Navbar } from '../components/Navbar'
import { SeletorModelo } from '../components/SeletorModelo'
import { SeletorNivel } from '../components/SeletorNivel'
import { NIVEL_PADRAO, resolverNivel, resolverNiveis } from './luna/modelos'
import { criarAgendadorCorrecao } from './projetos/corretorTempoReal'
import { formatarReferenciasAbnt } from './projetos/referenciasAbnt'
import estilos from './ProjetoForm.module.css'

const CATEGORIAS = [
  'Ciências da Natureza e Exatas',
  'Informática',
  'Ciências Humanas e Linguagens',
  'Engenharias',
]

const OPCOES_STATUS = [
  { valor: 'rascunho', rotulo: 'Rascunho' },
  { valor: 'em_andamento', rotulo: 'Em Andamento' },
  { valor: 'concluido', rotulo: 'Concluído' },
]

const MESES_CRONOGRAMA: { rotulo: string; numero: number }[] = [
  { rotulo: 'Mar', numero: 3 },
  { rotulo: 'Abr', numero: 4 },
  { rotulo: 'Mai', numero: 5 },
  { rotulo: 'Jun', numero: 6 },
  { rotulo: 'Jul', numero: 7 },
  { rotulo: 'Ago', numero: 8 },
  { rotulo: 'Set', numero: 9 },
  { rotulo: 'Out', numero: 10 },
  { rotulo: 'Nov', numero: 11 },
]

interface AtividadeCronograma {
  nome: string
  meses: number[]
}

function mapearErroCampo(mensagem: string): string | null {
  if (mensagem.startsWith('O nome do projeto')) {
    return 'nome'
  }
  if (mensagem.startsWith('A categoria do projeto')) {
    return 'categoria'
  }
  const limite = mensagem.match(/^O campo '([a-z_]+)' excede/)
  if (limite !== null) {
    return limite[1]
  }
  return null
}

function lerAtividades(
  cronograma: Record<string, unknown> | null,
): AtividadeCronograma[] {
  const bruto = cronograma?.atividades
  if (!Array.isArray(bruto)) {
    return []
  }
  return bruto.flatMap((item) => {
    if (typeof item !== 'object' || item === null) {
      return []
    }
    const registro = item as Record<string, unknown>
    const meses = Array.isArray(registro.meses)
      ? registro.meses.filter(
          (mes): mes is number => typeof mes === 'number',
        )
      : []
    return [
      {
        nome: typeof registro.nome === 'string' ? registro.nome : '',
        meses,
      },
    ]
  })
}

interface ErroOrtografico {
  palavra: string
  sugestoes: string[]
}

interface EstadoCorrecao {
  erros: ErroOrtografico[]
  verificado: boolean
  desatualizado: boolean
}

type ChaveCorrecao =
  | 'resumo'
  | 'introducao'
  | 'objetivoGeral'
  | 'metodologia'
  | 'resultadosEsperados'
  | 'referencias'

interface CampoConteudo {
  chave: ChaveCorrecao
  rotulo: string
  valor: string
  definir: (valor: string) => void
  erro: string | undefined
  rows: number
  placeholder: string
}

function lerErrosCorrecao(bruto: unknown): ErroOrtografico[] {
  if (!Array.isArray(bruto)) {
    return []
  }
  return bruto.flatMap((item) => {
    if (typeof item !== 'object' || item === null) {
      return []
    }
    const registro = item as Record<string, unknown>
    const palavra =
      typeof registro.palavra === 'string' ? registro.palavra : ''
    const sugestoes = Array.isArray(registro.sugestoes)
      ? registro.sugestoes
          .filter(
            (sugestao): sugestao is string =>
              typeof sugestao === 'string',
          )
          .slice(0, 3)
      : []
    if (palavra === '') {
      return []
    }
    return [{ palavra, sugestoes }]
  })
}

interface CartaIdeia {
  titulo: string
  resumo: string
  descartada: boolean
}

type EventoIdeias =
  | { tipo: 'cartas'; cartas?: unknown }
  | { tipo: 'backoff'; esperar_segundos?: unknown; tentativa?: unknown }
  | { tipo: 'erro'; conteudo?: unknown }

function lerCartas(bruto: unknown): CartaIdeia[] {
  if (!Array.isArray(bruto)) {
    return []
  }
  return bruto.flatMap((item) => {
    if (typeof item !== 'object' || item === null) {
      return []
    }
    const registro = item as Record<string, unknown>
    const titulo = typeof registro.titulo === 'string' ? registro.titulo : ''
    const resumo = typeof registro.resumo === 'string' ? registro.resumo : ''
    if (titulo === '') {
      return []
    }
    return [{ titulo, resumo, descartada: false }]
  })
}

export default function ProjetoForm() {
  const { id } = useParams()
  const modoEdicao = id !== undefined
  const navegar = useNavigate()
  const queryCliente = useQueryClient()

  const consulta = useQuery({
    queryKey: ['projeto', id],
    queryFn: () =>
      apiChamada<RespostaProjetoDetalhe>(`/api/projetos/${id}`),
    enabled: modoEdicao,
  })

  const [nome, setNome] = useState('')
  const [categoria, setCategoria] = useState('')
  const [status, setStatus] = useState('rascunho')
  const [palavrasChave, setPalavrasChave] = useState('')
  const [resumo, setResumo] = useState('')
  const [introducao, setIntroducao] = useState('')
  const [objetivoGeral, setObjetivoGeral] = useState('')
  const [objetivos, setObjetivos] = useState<string[]>([])
  const [metodologia, setMetodologia] = useState('')
  const [resultadosEsperados, setResultadosEsperados] = useState('')
  const [referencias, setReferencias] = useState('')
  const [cronograma, setCronograma] = useState<AtividadeCronograma[]>([])
  const [errosCampo, setErrosCampo] = useState<Record<string, string>>({})
  const [erro, setErro] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [salvo, setSalvo] = useState(false)
  const [formHidratado, setFormHidratado] = useState(false)

  const [correcoes, setCorrecoes] = useState<
    Partial<Record<ChaveCorrecao, EstadoCorrecao>>
  >({})

  const [cartas, setCartas] = useState<CartaIdeia[]>([])
  const [gerandoIdeias, setGerandoIdeias] = useState(false)
  const [modeloIdeias, setModeloIdeias] = useState('gemini4')
  const [nivelIdeias, setNivelIdeias] = useState<NivelPensamento>(NIVEL_PADRAO)
  const catalogoIdeias = useQuery({
    queryKey: ['luna-catalogo'],
    queryFn: () => apiChamada<RespostaCatalogoLuna>('/api/luna/catalogo'),
  })
  const [backoffIdeias, setBackoffIdeias] = useState<{
    esperarSegundos: number
    tentativa: number
  } | null>(null)

  const [regimeIdeias, setRegimeIdeias] = useState<'cap' | 'limiter' | null>(
    null,
  )
  const [falhaIdeias, setFalhaIdeias] = useState(false)
  const [mensagemIdeiaAplicada, setMensagemIdeiaAplicada] = useState(false)

  const controladorIdeiasRef = useRef<AbortController | null>(null)
  const [opiniao, setOpiniao] = useState('')
  const [gerandoOpiniao, setGerandoOpiniao] = useState(false)
  const [erroOpiniao, setErroOpiniao] = useState('')
  const verificarOrtografiaRef = useRef<
    (chave: ChaveCorrecao, texto: string, sinal?: AbortSignal) => Promise<void>
  >(async () => {})
  const agendadorCorrecao = useMemo(
    () => criarAgendadorCorrecao((chave, texto, sinal) =>
      verificarOrtografiaRef.current(chave as ChaveCorrecao, texto, sinal),
    ),
    [],
  )
  useEffect(() => () => agendadorCorrecao.cancelar(), [agendadorCorrecao])

  const camposConteudo: CampoConteudo[] = [
    {
      chave: 'resumo',
      rotulo: 'Resumo',
      valor: resumo,
      definir: setResumo,
      erro: errosCampo.resumo,
      rows: 4,
      placeholder: 'Resumo do projeto em até 300 palavras...',
    },
    {
      chave: 'introducao',
      rotulo: 'Introdução',
      valor: introducao,
      definir: setIntroducao,
      erro: errosCampo.introducao,
      rows: 5,
      placeholder: 'Contextualização e justificativa do projeto...',
    },
    {
      chave: 'objetivoGeral',
      rotulo: 'Objetivo Geral',
      valor: objetivoGeral,
      definir: setObjetivoGeral,
      erro: errosCampo.objetivo_geral,
      rows: 3,
      placeholder: 'O objetivo geral do projeto é...',
    },
    {
      chave: 'metodologia',
      rotulo: 'Metodologia',
      valor: metodologia,
      definir: setMetodologia,
      erro: errosCampo.metodologia,
      rows: 5,
      placeholder: 'Descreva a metodologia utilizada...',
    },
    {
      chave: 'resultadosEsperados',
      rotulo: 'Resultados Esperados',
      valor: resultadosEsperados,
      definir: setResultadosEsperados,
      erro: errosCampo.resultados_esperados,
      rows: 4,
      placeholder:
        'Quais resultados você obteve ou espera obter? (Ex: Tabelas, gráficos, dados experimentais...)',
    },
    {
      chave: 'referencias',
      rotulo: 'Referências Bibliográficas',
      valor: referencias,
      definir: setReferencias,
      erro: errosCampo.referencias_bibliograficas,
      rows: 4,
      placeholder: 'Adicione referências (ABNT, links, livros, etc.)...',
    },
  ]

  const projetoCarregado = consulta.data?.projeto
  if (modoEdicao && projetoCarregado !== undefined && !formHidratado) {
    setFormHidratado(true)
    setNome(projetoCarregado.nome)
    setCategoria(projetoCarregado.categoria)
    setStatus(projetoCarregado.status ?? 'rascunho')
    setPalavrasChave(projetoCarregado.palavras_chave ?? '')
    setResumo(projetoCarregado.resumo ?? '')
    setIntroducao(projetoCarregado.introducao ?? '')
    setObjetivoGeral(projetoCarregado.objetivo_geral ?? '')

    setObjetivos(
      Array.isArray(projetoCarregado.objetivos_especificos)
        ? projetoCarregado.objetivos_especificos.filter(
            (objetivo) => typeof objetivo === 'string',
          )
        : [],
    )
    setMetodologia(projetoCarregado.metodologia ?? '')
    setResultadosEsperados(projetoCarregado.resultados_esperados ?? '')
    setReferencias(projetoCarregado.referencias_bibliograficas ?? '')
    setCronograma(lerAtividades(projetoCarregado.cronograma))
  }

  function adicionarObjetivo() {
    setObjetivos((atual) => [...atual, ''])
  }

  function atualizarObjetivo(indice: number, valor: string) {
    setObjetivos((atual) =>
      atual.map((objetivo, i) => (i === indice ? valor : objetivo)),
    )
  }

  function removerObjetivo(indice: number) {
    setObjetivos((atual) => atual.filter((_, i) => i !== indice))
  }

  function adicionarAtividade() {
    setCronograma((atual) => [...atual, { nome: '', meses: [] }])
  }

  function atualizarAtividade(indice: number, valor: string) {
    setCronograma((atual) =>
      atual.map((atividade, i) =>
        i === indice ? { ...atividade, nome: valor } : atividade,
      ),
    )
  }

  function removerAtividade(indice: number) {
    setCronograma((atual) => atual.filter((_, i) => i !== indice))
  }

  function alternarMes(indice: number, mes: number) {
    setCronograma((atual) =>
      atual.map((atividade, i) => {
        if (i !== indice) {
          return atividade
        }
        const tem = atividade.meses.includes(mes)
        return {
          ...atividade,
          meses: tem
            ? atividade.meses.filter((m) => m !== mes)
            : [...atividade.meses, mes],
        }
      }),
    )
  }

  function marcarDesatualizado(chave: ChaveCorrecao): void {
    setCorrecoes((atual) => {
      const estado = atual[chave]
      if (!estado || estado.desatualizado) {
        return atual
      }
      return { ...atual, [chave]: { ...estado, desatualizado: true } }
    })
  }

  async function verificarOrtografia(
    chave: ChaveCorrecao,
    texto: string,
    sinal?: AbortSignal,
  ): Promise<void> {
    try {
      const resposta = await apiChamada<{ erros: unknown }>(
        '/api/luna/correcao',
        { metodo: 'POST', corpo: { texto }, sinal },
      )
      if (sinal?.aborted) return
      setCorrecoes((atual) => ({
        ...atual,
        [chave]: {
          erros: lerErrosCorrecao(resposta.erros),
          verificado: true,
          desatualizado: false,
        },
      }))
    } catch {
    }
  }

  useEffect(() => {
    verificarOrtografiaRef.current = verificarOrtografia
  })

  function agendarCorrecao(chave: ChaveCorrecao, texto: string): void {
    marcarDesatualizado(chave)
    agendadorCorrecao.agendar(chave, texto)
  }

  function aplicarSugestao(
    campo: CampoConteudo,
    palavra: string,
    sugestao: string,
  ): void {
    const indice = campo.valor.indexOf(palavra)
    if (indice === -1) {
      return
    }
    campo.definir(
      campo.valor.slice(0, indice) +
        sugestao +
        campo.valor.slice(indice + palavra.length),
    )
    marcarDesatualizado(campo.chave)
  }

  function acaoOrtografia(campo: CampoConteudo): ReactNode {
    const estado = correcoes[campo.chave]
    return (
      <button
        type="button"
        className={estilos.botaoOrtografia}
        aria-label={
          estado?.verificado
            ? `Reverificar ortografia de ${campo.rotulo}`
            : `Verificar ortografia de ${campo.rotulo}`
        }
        onClick={() => void verificarOrtografia(campo.chave, campo.valor)}
      >
        <SpellCheck size={16} aria-hidden="true" />
        {estado?.verificado ? 'Reverificar' : 'Verificar ortografia'}
      </button>
    )
  }

  function painelOrtografia(campo: CampoConteudo): ReactNode {
    const estado = correcoes[campo.chave]
    if (!estado) {
      return null
    }
    const desatualizado = estado.desatualizado
      ? ` ${estilos.painelCorrecaoDesatualizado}`
      : ''
    return (
      <div className={`${estilos.painelCorrecao}${desatualizado}`}>
        <p className={estilos.painelCorrecaoTitulo}>
          Correção ortográfica
        </p>
        {estado.erros.length > 0 ? (
          <>
            <p className={estilos.painelCorrecaoContagem}>
              {estado.erros.length} palavra(s) com possível erro
            </p>
            <ul className={estilos.linhasCorrecao}>
              {estado.erros.map((erroOrtografico, indice) => (
                <li
                  key={`${erroOrtografico.palavra}-${indice}`}
                  className={estilos.linhaCorrecao}
                >
                  <span className={estilos.chipPalavra}>
                    {erroOrtografico.palavra}
                  </span>
                  <span className={estilos.chipsSugestao}>
                    {erroOrtografico.sugestoes.map((sugestao) => (
                      <button
                        key={sugestao}
                        type="button"
                        className={estilos.chipSugestao}
                        aria-label={`Substituir ${erroOrtografico.palavra} por ${sugestao}`}
                        onClick={() =>
                          aplicarSugestao(
                            campo,
                            erroOrtografico.palavra,
                            sugestao,
                          )
                        }
                      >
                        {sugestao}
                      </button>
                    ))}
                  </span>
                </li>
              ))}
            </ul>
          </>
        ) : (
          <p className={estilos.correcaoVazia}>
            Nenhum erro de ortografia encontrado.
          </p>
        )}
        {estado.desatualizado ? (
          <p className={estilos.hintDesatualizado}>
            (desatualizado — reverificar)
          </p>
        ) : null}
      </div>
    )
  }

  function aoFormatarReferencias(): void {
    if (!referencias.trim()) return
    setReferencias(formatarReferenciasAbnt(referencias))
  }

  function campoComCorrecao(campo: CampoConteudo): ReactNode {
    return (
      <>
        <CampoTexto
          rotulo={campo.rotulo}
          rows={campo.rows}
          placeholder={campo.placeholder}
          value={campo.valor}
          onChange={(evento) => {
            campo.definir(evento.target.value)
            agendarCorrecao(campo.chave, evento.target.value)
          }}
          erro={campo.erro}
          rotuloAcao={acaoOrtografia(campo)}
        />
        {campo.chave === 'referencias' ? (
          <div className={estilos.ajudaAbnt}>
            <p>Uma fonte por linha: Autor | Título | Site | Ano | URL | Acesso (AAAA-MM-DD).</p>
            <Botao variante="secundario" type="button" onClick={aoFormatarReferencias}>
              Formatar referências ABNT
            </Botao>
          </div>
        ) : null}
        {painelOrtografia(campo)}
      </>
    )
  }

  const cartasVisiveis = cartas.filter(
    (carta) => !carta.descartada,
  )

  async function aoClicarSugerirIdeias(): Promise<void> {
    if (gerandoIdeias) {
      return
    }
    setFalhaIdeias(false)
    setRegimeIdeias(null)
    setBackoffIdeias(null)
    setMensagemIdeiaAplicada(false)
    setGerandoIdeias(true)
    const controlador = new AbortController()
    controladorIdeiasRef.current = controlador
    try {
      await apiChamadaSSE<EventoIdeias>(
        '/api/luna/ideias',
        {
          metodo: 'POST',
          corpo: {
            tema: nome.trim(),
            modelo: modeloIdeias,
            thinking_level: nivelIdeias,
          },
        },
        {
          onEvento: (evento) => {
            if (evento.tipo === 'cartas') {
              setBackoffIdeias(null)
              setCartas(lerCartas(evento.cartas))
            } else if (evento.tipo === 'backoff') {
              setBackoffIdeias({
                esperarSegundos:
                  typeof evento.esperar_segundos === 'number'
                    ? evento.esperar_segundos
                    : 0,
                tentativa:
                  typeof evento.tentativa === 'number'
                    ? evento.tentativa
                    : 1,
              })
            } else if (evento.tipo === 'erro') {
              setFalhaIdeias(true)
            }
          },
          sinal: controlador.signal,
        },
      )
    } catch (excecao) {
      if (excecao instanceof ApiErro && excecao.status === 429) {
        setBackoffIdeias(null)
        setRegimeIdeias(excecao.codigo === 'CONFLITO' ? 'cap' : 'limiter')
      } else {
        setFalhaIdeias(true)
      }
    } finally {
      const abortado = controlador.signal.aborted
      controladorIdeiasRef.current = null
      setGerandoIdeias(false)
      if (abortado) {
        setBackoffIdeias(null)
      }
    }
  }

  function cancelarGeracaoIdeias(): void {
    controladorIdeiasRef.current?.abort()
  }

  async function aoClicarOpiniao(): Promise<void> {
    if (gerandoOpiniao) return
    const texto = [
      `Nome do projeto: ${nome}`,
      `Categoria: ${categoria}`,
      `Resumo: ${resumo}`,
      `Introdução: ${introducao}`,
      `Objetivo geral: ${objetivoGeral}`,
      `Objetivos específicos: ${objetivos.join('; ')}`,
      `Metodologia: ${metodologia}`,
      `Resultados esperados: ${resultadosEsperados}`,
      `Cronograma: ${cronograma.map((atividade) => atividade.nome).join('; ')}`,
    ].join('\n').trim()
    if (texto.replace(/\s/g, '').length < 20) {
      setErroOpiniao('Preencha ao menos o resumo antes de pedir uma opinião.')
      return
    }
    setErroOpiniao('')
    setGerandoOpiniao(true)
    try {
      const resposta = await apiChamada<{ opiniao: string }>(
        '/api/opiniao',
        {
          metodo: 'POST',
          corpo: {
            texto,
            modelo: modeloIdeias,
            thinking_level: nivelIdeias,
          },
        },
      )
      setOpiniao(resposta.opiniao)
    } catch (excecao) {
      setErroOpiniao(
        excecao instanceof ApiErro
          ? excecao.erro
          : 'Não foi possível obter a opinião agora. Tente novamente.',
      )
    } finally {
      setGerandoOpiniao(false)
    }
  }

  function aplicarIdeia(carta: CartaIdeia): void {
    if (nome !== '' || resumo !== '') {
      const confirmado = window.confirm(
        'Substituir o Nome do Projeto e o Resumo atuais por esta ideia?',
      )
      if (!confirmado) {
        return
      }
    }
    setNome(carta.titulo)
    setResumo(carta.resumo)
    setMensagemIdeiaAplicada(true)

    marcarDesatualizado('resumo')
  }

  function descartarIdeia(carta: CartaIdeia): void {
    setCartas((atual) =>
      atual.map((item) =>
        item === carta ? { ...item, descartada: true } : item,
      ),
    )
  }

  async function aoSubmeter(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    if (enviando) return
    setErro('')
    setErrosCampo({})
    setSalvo(false)
    setEnviando(true)
    try {
      const corpo = {
        nome,
        categoria,
        resumo,
        palavras_chave: palavrasChave,
        introducao,
        objetivo_geral: objetivoGeral,
        objetivos_especificos: objetivos
          .map((objetivo) => objetivo.trim())
          .filter(Boolean),
        metodologia,
        cronograma: {
          atividades: cronograma
            .map((atividade) => ({
              nome: atividade.nome.trim(),
              meses: atividade.meses,
            }))
            .filter((atividade) => atividade.nome !== ''),
        },
        resultados_esperados: resultadosEsperados,
        referencias_bibliograficas: referencias,
        status,
      }
      if (modoEdicao) {
        await apiChamada<Projeto>(`/api/projetos/${id}`, {
          metodo: 'PUT',
          corpo,
        })
        setSalvo(true)
        void queryCliente.invalidateQueries({ queryKey: ['projetos'] })
        void queryCliente.invalidateQueries({ queryKey: ['projeto', id] })
      } else {
        const criado = await apiChamada<Projeto>('/api/projetos', {
          metodo: 'POST',
          corpo,
        })
        void queryCliente.invalidateQueries({ queryKey: ['projetos'] })
        navegar(`/projetos/${criado.id}`)
      }
    } catch (excecao) {
      if (excecao instanceof ApiErro) {
        const campo =
          excecao.codigo === 'VALIDACAO'
            ? mapearErroCampo(excecao.erro)
            : null
        if (campo !== null) {
          setErrosCampo({ [campo]: excecao.erro })
        } else {
          setErro(excecao.erro)
        }
      } else {
        setErro('Erro de conexão. Tente novamente.')
      }
    } finally {
      setEnviando(false)
    }
  }

  if (modoEdicao && consulta.isPending) {
    return (
      <div className={estilos.pagina}>
        <Navbar />
        <main className={estilos.conteudo}>
          <p className={estilos.centro}>Carregando…</p>
        </main>
      </div>
    )
  }

  const falhaCarregamento = modoEdicao ? consulta.error : null
  if (falhaCarregamento !== null) {
    return (
      <div className={estilos.pagina}>
        <Navbar />
        <main className={estilos.conteudo}>
          <div className={estilos.painelErro} role="alert">
            <p className={estilos.painelErroTexto}>
              {falhaCarregamento instanceof ApiErro
                ? falhaCarregamento.erro
                : 'Erro de conexão. Tente novamente.'}
            </p>
            <div className={estilos.acoes}>
              <Botao
                variante="primario"
                onClick={() => void consulta.refetch()}
              >
                Tentar novamente
              </Botao>
              <Botao
                variante="secundario"
                onClick={() => navegar('/projetos')}
              >
                Voltar aos Projetos
              </Botao>
            </div>
          </div>
        </main>
      </div>
    )
  }

  const destinoVoltar = modoEdicao ? `/projetos/${id}` : '/projetos'

  return (
    <div className={estilos.pagina}>
      <Navbar />
      <main className={estilos.conteudo}>
        <div className={estilos.cabecalho}>
          <button
            type="button"
            className={estilos.voltar}
            onClick={() => navegar(destinoVoltar)}
          >
            <ArrowLeft size={16} aria-hidden="true" />
            Voltar
          </button>
          <h1 className={estilos.titulo}>
            {modoEdicao ? 'Editar Projeto' : 'Criar Projeto'}
          </h1>
        </div>

        <section className={estilos.blocoIdeias}>
          <h2 className={estilos.tituloBlocoIdeias}>
            Sem ideia? A Luna te ajuda
          </h2>
          <p className={estilos.hintBlocoIdeias}>
            Ideias alinhadas às regras da BraganTec — nada é inserido sem o seu clique.
          </p>
          <div className={estilos.seletoresIdeias}>
            <SeletorModelo
              id="modelo-ideias"
              modelo={modeloIdeias}
              catalogo={catalogoIdeias.data?.catalogo ?? []}
              disabled={gerandoIdeias}
              className={estilos.entradaSeletor}
              rotuloClassName={estilos.campoSeletor}
              aoMudar={(modelo) => {
                setModeloIdeias(modelo)
                const entrada = catalogoIdeias.data?.catalogo.find((item) => item.id === modelo)
                setNivelIdeias((atual) => resolverNivel(atual, resolverNiveis(entrada?.thinking_levels)))
              }}
            />
            <SeletorNivel
              id="nivel-ideias"
              nivel={nivelIdeias}
              niveis={resolverNiveis(catalogoIdeias.data?.catalogo.find((item) => item.id === modeloIdeias)?.thinking_levels)}
              disabled={gerandoIdeias}
              className={estilos.entradaSeletor}
              rotuloClassName={estilos.campoSeletor}
              aoMudar={setNivelIdeias}
            />
          </div>
          <Botao
            variante="secundario"
            type="button"
            className={estilos.botaoIA}
            carregando={gerandoIdeias}
            onClick={() => void aoClicarSugerirIdeias()}
          >
            <Sparkles size={16} aria-hidden="true" />
            {gerandoIdeias ? 'Pensando...' : 'Sugerir ideias'}
          </Botao>
          <Botao
            variante="secundario"
            type="button"
            className={estilos.botaoIA}
            carregando={gerandoOpiniao}
            onClick={() => void aoClicarOpiniao()}
          >
            <Sparkles size={16} aria-hidden="true" />
            {gerandoOpiniao ? 'Lendo o rascunho...' : 'Pedir opinião da Luna'}
          </Botao>
          {erroOpiniao ? (
            <div className={estilos.painelEstadoIdeias} role="alert">
              <p>{erroOpiniao}</p>
            </div>
          ) : null}
          {opiniao ? (
            <div className={estilos.opiniaoPainel} role="status">
              <h3>Opinião da Luna</h3>
              <p className={estilos.opiniaoTexto}>{opiniao}</p>
            </div>
          ) : null}
          {backoffIdeias ? (
            <BannerBackoff
              esperarSegundos={backoffIdeias.esperarSegundos}
              tentativa={backoffIdeias.tentativa}
              onCancelar={cancelarGeracaoIdeias}
            />
          ) : null}
          {regimeIdeias === 'cap' ? (
            <div className={estilos.painelEstadoIdeias} role="alert">
              <p>
                Você atingiu o limite diário de 50 sugestões de ideias para este recurso. Tente novamente amanhã!
              </p>
            </div>
          ) : null}
          {regimeIdeias === 'limiter' ? (
            <div className={estilos.painelEstadoIdeias} role="alert">
              <p>Muitas requisições. Tente novamente em breve.</p>
            </div>
          ) : null}
          {falhaIdeias ? (
            <div className={estilos.painelEstadoIdeias} role="alert">
              <p>Não foi possível gerar ideias agora. Tente novamente.</p>
              <Botao
                variante="secundario"
                type="button"
                onClick={() => void aoClicarSugerirIdeias()}
              >
                Tentar novamente
              </Botao>
            </div>
          ) : null}
          {mensagemIdeiaAplicada ? (
            <p className={estilos.statusIdeiaAplicada} role="status">
              Ideia aplicada ao formulário. Revise antes de salvar.
            </p>
          ) : null}
          {cartasVisiveis.length > 0 ? (
            <div className={estilos.cartoesIdeias}>
              {cartasVisiveis.map((carta) => (
                <article
                  key={cartas.indexOf(carta)}
                  className={estilos.cartaoIdeia}
                >
                  <h3 className={estilos.cartaoTitulo}>{carta.titulo}</h3>
                  <p className={estilos.cartaoResumo}>{carta.resumo}</p>
                  <div className={estilos.cartaoAcoes}>
                    <Botao
                      variante="primario"
                      type="button"
                      onClick={() => aplicarIdeia(carta)}
                    >
                      Usar esta ideia
                    </Botao>
                    <button
                      type="button"
                      className={estilos.descartarIdeia}
                      aria-label="Descartar ideia"
                      onClick={() => descartarIdeia(carta)}
                    >
                      <X size={16} aria-hidden="true" />
                    </button>
                  </div>
                </article>
              ))}
            </div>
          ) : null}
        </section>

        {erro ? (
          <div className={estilos.painelErro} role="alert">
            <p className={estilos.painelErroTexto}>{erro}</p>
          </div>
        ) : null}

        {salvo ? (
          <p className={estilos.statusSalvo} role="status">
            Alterações salvas.
          </p>
        ) : null}

        <form className={estilos.formulario} onSubmit={aoSubmeter}>
          <section className={estilos.secao}>
            <h2 className={estilos.secaoTitulo}>Informações Básicas</h2>
            <Campo
              rotulo="Nome do Projeto *"
              type="text"
              required
              maxLength={200}
              placeholder="Ex: Análise de solos na região de Bragança..."
              value={nome}
              onChange={(evento) => setNome(evento.target.value)}
              erro={errosCampo.nome}
            />
            <div className={estilos.linhaCampos}>
              <div className={estilos.grupo}>
                <label htmlFor="categoria" className={estilos.rotuloCampo}>
                  Categoria do Projeto *
                </label>
                <select
                  id="categoria"
                  required
                  value={categoria}
                  onChange={(evento) => setCategoria(evento.target.value)}
                  className={
                    errosCampo.categoria
                      ? `${estilos.entrada} ${estilos.entradaErro}`
                      : estilos.entrada
                  }
                  aria-invalid={
                    errosCampo.categoria ? true : undefined
                  }
                >
                  <option value="">Selecione a categoria...</option>
                  {CATEGORIAS.map((nomeCategoria) => (
                    <option key={nomeCategoria} value={nomeCategoria}>
                      {nomeCategoria}
                    </option>
                  ))}
                </select>
                {errosCampo.categoria ? (
                  <p className={estilos.erroCampo}>
                    {errosCampo.categoria}
                  </p>
                ) : null}
              </div>
              <div className={estilos.grupo}>
                <label htmlFor="status" className={estilos.rotuloCampo}>
                  Status
                </label>
                <select
                  id="status"
                  value={status}
                  onChange={(evento) => setStatus(evento.target.value)}
                  className={estilos.entrada}
                >
                  {OPCOES_STATUS.map((opcao) => (
                    <option key={opcao.valor} value={opcao.valor}>
                      {opcao.rotulo}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <Campo
              rotulo="Palavras-chave"
              type="text"
              placeholder="Separadas por vírgula (ex: solo, pH, Bragança)"
              value={palavrasChave}
              onChange={(evento) =>
                setPalavrasChave(evento.target.value)
              }
              erro={errosCampo.palavras_chave}
            />
          </section>

          <section className={estilos.secao}>
            <h2 className={estilos.secaoTitulo}>Conteúdo Científico</h2>
            {camposConteudo.slice(0, 3).map((campo) => (
              <Fragment key={campo.chave}>
                {campoComCorrecao(campo)}
              </Fragment>
            ))}

            <div className={estilos.grupo}>
              <p className={estilos.rotuloCampo}>Objetivos Específicos</p>
              <div className={estilos.linhasDinamicas}>
                {objetivos.map((objetivo, indice) => (
                  <div key={indice} className={estilos.linhaDinamica}>
                    <input
                      type="text"
                      className={estilos.entrada}
                      placeholder="Objetivo específico..."
                      value={objetivo}
                      onChange={(evento) =>
                        atualizarObjetivo(indice, evento.target.value)
                      }
                    />
                    <button
                      type="button"
                      className={estilos.botaoRemover}
                      aria-label="Remover objetivo"
                      onClick={() => removerObjetivo(indice)}
                    >
                      <Trash2 size={16} aria-hidden="true" />
                    </button>
                  </div>
                ))}
              </div>
              <Botao
                variante="secundario"
                type="button"
                className={estilos.adicionarRow}
                onClick={adicionarObjetivo}
              >
                <Plus size={16} aria-hidden="true" />
                Adicionar Objetivo
              </Botao>
            </div>

            {camposConteudo.slice(3).map((campo) => (
              <Fragment key={campo.chave}>
                {campoComCorrecao(campo)}
              </Fragment>
            ))}
          </section>

          <section className={estilos.secao}>
            <h2 className={estilos.secaoTitulo}>
              Cronograma de Atividades
            </h2>
            <div className={estilos.cronogramaScroll}>
              <table className={estilos.cronogramaGrid}>
                <thead>
                  <tr>
                    <th className={estilos.thAtividade}>Atividade</th>
                    {MESES_CRONOGRAMA.map((mes) => (
                      <th key={mes.rotulo} className={estilos.thMes}>
                        {mes.rotulo}
                      </th>
                    ))}
                    <th className={estilos.thAcoes} aria-label="Ações" />
                  </tr>
                </thead>
                <tbody>
                  {cronograma.map((atividade, indice) => (
                    <tr key={indice}>
                      <td>
                        <input
                          type="text"
                          className={estilos.entradaAtividade}
                          placeholder="Descreva a atividade..."
                          value={atividade.nome}
                          onChange={(evento) =>
                            atualizarAtividade(indice, evento.target.value)
                          }
                        />
                      </td>
                      {MESES_CRONOGRAMA.map((mes) => (
                        <td key={mes.rotulo} className={estilos.tdMes}>
                          <input
                            type="checkbox"
                            className={estilos.cbMes}
                            checked={atividade.meses.includes(mes.numero)}
                            onChange={() =>
                              alternarMes(indice, mes.numero)
                            }
                            aria-label={`${mes.rotulo} da atividade ${indice + 1}`}
                          />
                        </td>
                      ))}
                      <td className={estilos.tdAcoes}>
                        <button
                          type="button"
                          className={estilos.botaoRemover}
                          aria-label="Remover atividade"
                          onClick={() => removerAtividade(indice)}
                        >
                          <X size={16} aria-hidden="true" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Botao
              variante="secundario"
              type="button"
              className={estilos.adicionarRow}
              onClick={adicionarAtividade}
            >
              <Plus size={16} aria-hidden="true" />
              Adicionar Atividade
            </Botao>
          </section>

          <div className={estilos.acoes}>
            <Botao
              variante="secundario"
              type="button"
              onClick={() => navegar(destinoVoltar)}
            >
              {modoEdicao ? 'Voltar ao Projeto' : 'Voltar aos Projetos'}
            </Botao>
            <Botao
              variante="primario"
              type="submit"
              carregando={enviando}
            >
              {modoEdicao
                ? enviando
                  ? 'Salvando...'
                  : 'Salvar Alterações'
                : enviando
                  ? 'Criando...'
                  : 'Criar Projeto'}
            </Botao>
          </div>
        </form>
      </main>
    </div>
  )
}
