import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { FlaskConical, Plus } from 'lucide-react'
import { apiChamada, apiChamadaSSE, ApiErro } from '../api/cliente'
import type {
  EventoPesquisa,
  FontePesquisa,
  NivelPensamento,
  PesquisaDetalhe,
  RespostaCatalogoLuna,
  RespostaPesquisas,
  SubtopicoPlano,
} from '../api/tipos'
import { Navbar } from '../components/Navbar'
import { MascoteOrbit } from '../components/MascoteOrbit'
import { SeletorModelo } from '../components/SeletorModelo'
import { SeletorNivel } from '../components/SeletorNivel'
import { NIVEL_PADRAO, resolverNivel, resolverNiveis } from './luna/modelos'
import { ExecucaoPesquisa } from './pesquisa/ExecucaoPesquisa'
import type { ExecucaoView } from './pesquisa/ExecucaoPesquisa'
import { HistoricoPesquisas } from './pesquisa/HistoricoPesquisas'
import { recuperarFalhaStream } from './pesquisa/recuperacao'
import type { RunEmCurso } from './pesquisa/recuperacao'
import estilos from './Pesquisa.module.css'

const PRESETS = [
  { id: 'blog', rotulo: 'Blog Post Engajador' },
  { id: 'academico', rotulo: 'Relatório Técnico-Acadêmico' },
  { id: 'dossie', rotulo: 'Executivo-Dossiê' },
] as const

const FRASES_ORBIT_PESQUISA = [
  'Modo foco: máximo. Agentes a caminho.',
  'Planejador, pesquisador, redator — a trindade científica.',
  'Fontes de verdade de verdade, sem fake news orbital.',
  'Artigo saindo quentinho com fontes e tudo.',
  'Shh, os agentes estão trabalhando.',
]

export default function Pesquisa() {
  const navegar = useNavigate()
  const queryCliente = useQueryClient()
  const [tema, setTema] = useState('')
  const [preset, setPreset] = useState('blog')
  const [modeloPlanejador, setModeloPlanejador] = useState('gemini4')
  const [modeloExecutor, setModeloExecutor] = useState('gemini4')
  const [nivelPlanejador, setNivelPlanejador] = useState<NivelPensamento>(NIVEL_PADRAO)
  const [nivelExecutor, setNivelExecutor] = useState<NivelPensamento>(NIVEL_PADRAO)
  const [run, setRun] = useState<RunEmCurso | null>(null)
  const [backoff, setBackoff] = useState<{ espera: number; tentativa: number } | null>(null)
  const [erroForm, setErroForm] = useState<string | null>(null)
  const [detalheId, setDetalheId] = useState<string | null>(null)
  const [retomadaIgnorada, setRetomadaIgnorada] = useState(false)
  const abortRef = useRef<AbortController | null>(null)
  const runRef = useRef<RunEmCurso | null>(null)

  useEffect(() => {
    runRef.current = run
  }, [run])

  useEffect(() => () => {
    abortRef.current?.abort()
  }, [])

  const consultaMe = useQuery({
    queryKey: ['me'],
    queryFn: () => apiChamada<{ usuario?: { nome: string } }>('/api/auth/me', { semRedirect: true }),
    retry: false,
  })

  useEffect(() => {
    if (consultaMe.error instanceof ApiErro && consultaMe.error.status === 401) {
      navegar('/inicio', { replace: true })
    }
  }, [consultaMe.error, navegar])

  const lista = useQuery({
    queryKey: ['pesquisas'],
    queryFn: () => apiChamada<RespostaPesquisas>('/api/pesquisas'),
    enabled: consultaMe.isSuccess,
  })

  const catalogo = useQuery({
    queryKey: ['luna-catalogo'],
    queryFn: () => apiChamada<RespostaCatalogoLuna>('/api/luna/catalogo'),
    enabled: consultaMe.isSuccess,
  })

  const runs = lista.data?.pesquisas ?? []
  const ativa = runs.find((pesquisa) => !['concluida', 'falha', 'abortada'].includes(pesquisa.estado))
  const detalheAtivoId = detalheId ?? (!retomadaIgnorada && !run ? ativa?.id ?? null : null)
  const detalhe = useQuery({
    queryKey: ['pesquisa', detalheAtivoId],
    queryFn: () => apiChamada<PesquisaDetalhe>(`/api/pesquisas/${detalheAtivoId}`),
    enabled: detalheAtivoId !== null && run === null,
    refetchInterval: (consulta) => {
      const estado = consulta.state.data?.estado
      return estado && !['concluida', 'falha', 'abortada'].includes(estado) ? 4000 : false
    },
  })

  function abrirHistorica(id: string) {
    setRun(null)
    setErroForm(null)
    setRetomadaIgnorada(false)
    setDetalheId(id)
  }

  function novaPesquisa() {
    abortRef.current?.abort()
    setRun(null)
    setDetalheId(null)
    setRetomadaIgnorada(true)
    setErroForm(null)
    setBackoff(null)
    setTema('')
  }

  async function abortar(id: string) {
    if (!id) return
    abortRef.current?.abort()
    try {
      await apiChamada(`/api/pesquisas/${id}/abortar`, { metodo: 'POST' })
    } catch (erro) {
      if (!(erro instanceof ApiErro && erro.status === 409)) {
        setErroForm(erro instanceof ApiErro ? erro.erro : 'Não foi possível abortar agora.')
      }
    }
    setRetomadaIgnorada(false)
    setDetalheId(id)
    setRun(null)
    void queryCliente.invalidateQueries({ queryKey: ['pesquisas'] })
    void queryCliente.invalidateQueries({ queryKey: ['pesquisa', id] })
  }

  function gerar() {
    const temaLimpo = tema.trim()
    if (temaLimpo.length < 3) {
      setErroForm('Escreva o tema da pesquisa (mínimo 3 letras).')
      return
    }
    setErroForm(null)
    setDetalheId(null)
    setRetomadaIgnorada(false)
    setBackoff(null)
    const novaRun: RunEmCurso = {
      pesquisaId: '',
      estado: 'planejando',
      plano: null,
      angulo: null,
      progresso: null,
      fontes: [],
      artigo: '',
      erro: null,
    }
    runRef.current = novaRun
    setRun(novaRun)
    const controlador = new AbortController()
    abortRef.current = controlador
    const formulario = new FormData()
    formulario.append('tema', temaLimpo)
    formulario.append('preset', preset)
    formulario.append('modelo', modeloExecutor)
    formulario.append('modelo_planejador', modeloPlanejador)
    formulario.append('modelo_executor', modeloExecutor)
    formulario.append('thinking_level_planejador', nivelPlanejador)
    formulario.append('thinking_level_executor', nivelExecutor)

    const recuperar = (mensagem: string) => {
      const atual = runRef.current
      if (atual && ['concluida', 'falha', 'abortada'].includes(atual.estado)) return
      setBackoff(null)
      const falha = recuperarFalhaStream(atual, mensagem)
      runRef.current = null
      setRun(null)
      setErroForm(mensagem)
      if (falha) {
        setRetomadaIgnorada(false)
        setDetalheId(falha.pesquisaId)
      }
    }

    void apiChamadaSSE<EventoPesquisa>(
      '/api/pesquisas',
      { metodo: 'POST', formulario },
      {
        sinal: controlador.signal,
        onEvento: (evento) => {
          const atual = runRef.current
          if (!atual) return
          const proximo = { ...atual }
          switch (evento.tipo) {
              case 'criada':
                proximo.pesquisaId = evento.pesquisa_id as string
                break
              case 'estado':
                proximo.estado = evento.estado as string
                break
              case 'plano': {
                const plano = evento.plano as { angulo: string; subtopicos: SubtopicoPlano[] }
                proximo.plano = plano.subtopicos
                proximo.angulo = plano.angulo
                break
              }
              case 'subtopico':
                proximo.progresso = `Pesquisando ${evento.indice}/${evento.total}: ${evento.titulo}`
                break
              case 'fontes':
                proximo.fontes = [...proximo.fontes, ...(evento.novas as FontePesquisa[])]
                break
              case 'artigo_chunk':
                proximo.artigo += evento.texto as string
                break
              case 'artigo_reset':
                proximo.artigo = ''
                break
              case 'erro':
                proximo.erro = evento.conteudo as string
                proximo.estado = 'falha'
                break
              case 'abortado':
                proximo.estado = 'abortada'
                break
              default:
                break
            }
          runRef.current = proximo
          setRun(proximo)
          if (evento.tipo === 'backoff') {
            setBackoff({ espera: evento.espera as number, tentativa: evento.tentativa as number })
          } else {
            setBackoff(null)
          }
          if (evento.tipo === 'concluido') {
            const concluida = runRef.current ? { ...runRef.current, estado: 'concluida' } : null
            runRef.current = concluida
            setRun(concluida)
            void queryCliente.invalidateQueries({ queryKey: ['pesquisas'] })
          }
        },
      },
    ).then(() => {
      const atual = runRef.current
      if (atual && !['concluida', 'falha', 'abortada'].includes(atual.estado)) {
        recuperar('A conexão foi encerrada antes da conclusão.')
      }
    }).catch((erro) => {
      recuperar(erro instanceof ApiErro
        ? erro.erro
        : 'A conexão do stream caiu. Tente novamente.')
    }).finally(() => {
      abortRef.current = null
      void queryCliente.invalidateQueries({ queryKey: ['pesquisas'] })
    })
  }

  if (consultaMe.isPending) {
    return <p className={estilos.centro}>Carregando…</p>
  }

  if (consultaMe.error && !(consultaMe.error instanceof ApiErro && consultaMe.error.status === 401)) {
    return <p className={estilos.centro} role="alert">Não foi possível validar sua sessão. Tente novamente.</p>
  }

  const modelos = catalogo.data?.catalogo ?? []
  const detalheData = detalhe.data
  const execucao: ExecucaoView | null = run ? {
    id: run.pesquisaId,
    tema,
    estado: run.estado,
    plano: run.plano,
    angulo: run.angulo,
    progresso: run.progresso,
    fontes: run.fontes,
    artigo: run.artigo,
    erro: run.erro,
  } : detalheData ? {
    id: detalheData.id,
    tema: detalheData.tema,
    estado: detalheData.estado,
    plano: detalheData.plano?.subtopicos ?? null,
    angulo: detalheData.plano?.angulo ?? null,
    progresso: ['concluida', 'falha', 'abortada'].includes(detalheData.estado)
      ? null
      : 'A pesquisa continua em segundo plano. Você pode sair e voltar.',
    fontes: detalheData.fontes ?? [],
    artigo: detalheData.artigo ?? '',
    erro: detalheData.erro,
  } : null

  return (
    <div className={estilos.pagina}>
      <Navbar />
      <MascoteOrbit expressao="focado" frases={FRASES_ORBIT_PESQUISA} />
      <main className={estilos.conteudo}>
        <header className={estilos.cabecalhoPagina}>
          <span className={estilos.eyebrow}>LABORATÓRIO DE FONTES</span>
          <h1 className={estilos.titulo}>
            <FlaskConical size={26} className={estilos.iconeTitulo} aria-hidden="true" />
            Pesquisa Multi-Agente
          </h1>
          <p className={estilos.subtitulo}>Plano → fontes → artigo, com a Luna coordenando agentes.</p>
        </header>

        {run === null && !detalheAtivoId ? (
          <section className={`${estilos.formulario} vidro`} aria-label="Nova pesquisa">
            <div className={estilos.formCabecalho}>
              <span className={estilos.etiquetaForm}>NOVA EXECUÇÃO</span>
              <span className={estilos.formDica}>3–5 recortes de pesquisa</span>
            </div>
            <label className={estilos.rotulo} htmlFor="tema">Tema da pesquisa</label>
            <textarea
              id="tema"
              className={estilos.campo}
              value={tema}
              onChange={(evento) => setTema(evento.target.value)}
              placeholder="Ex.: Aplicações de IA generativa no ensino médio técnico"
              rows={3}
              maxLength={300}
            />
            <div className={estilos.linha}>
              <fieldset className={estilos.presets}>
                <legend className={estilos.rotulo}>Estilo do artigo</legend>
                {PRESETS.map((item) => (
                  <label key={item.id} className={estilos.preset}>
                    <input
                      type="radio"
                      name="preset"
                      value={item.id}
                      checked={preset === item.id}
                      onChange={() => setPreset(item.id)}
                    />
                    {item.rotulo}
                  </label>
                ))}
              </fieldset>
              <SeletorModelo
                id="modelo-planejador"
                rotulo="Planejador"
                modelo={modeloPlanejador}
                catalogo={modelos}
                fallback={{ id: 'gemini4', nome: 'Gemini 4 Hydrogen' }}
                className={estilos.campo}
                rotuloClassName={estilos.rotulo}
                aoMudar={(id) => {
                  setModeloPlanejador(id)
                  const entrada = modelos.find((item) => item.id === id)
                  setNivelPlanejador((atual) => resolverNivel(atual, resolverNiveis(entrada?.thinking_levels)))
                }}
              />
              <SeletorNivel
                id="nivel-planejador"
                rotulo="Raciocínio do planejador"
                nivel={nivelPlanejador}
                niveis={resolverNiveis(modelos.find((item) => item.id === modeloPlanejador)?.thinking_levels)}
                className={estilos.campo}
                rotuloClassName={estilos.rotulo}
                aoMudar={setNivelPlanejador}
              />
              <SeletorModelo
                id="modelo-executor"
                rotulo="Executores"
                modelo={modeloExecutor}
                catalogo={modelos}
                className={estilos.campo}
                rotuloClassName={estilos.rotulo}
                aoMudar={(id) => {
                  setModeloExecutor(id)
                  const entrada = modelos.find((item) => item.id === id)
                  setNivelExecutor((atual) => resolverNivel(atual, resolverNiveis(entrada?.thinking_levels)))
                }}
              />
              <SeletorNivel
                id="nivel-executor"
                rotulo="Raciocínio dos executores"
                nivel={nivelExecutor}
                niveis={resolverNiveis(modelos.find((item) => item.id === modeloExecutor)?.thinking_levels)}
                className={estilos.campo}
                rotuloClassName={estilos.rotulo}
                aoMudar={setNivelExecutor}
              />
            </div>
            {catalogo.isError ? <p className={estilos.aviso} role="alert">O catálogo não respondeu. O modelo padrão será usado.</p> : null}
            {erroForm ? <p className={estilos.erroForm} role="alert">{erroForm}</p> : null}
            <button type="button" className={estilos.cta} onClick={gerar} disabled={catalogo.isPending}>
              <Plus size={17} aria-hidden="true" /> Gerar artigo
            </button>
          </section>
        ) : null}

        {execucao ? (
          <ExecucaoPesquisa
            execucao={execucao}
            backoff={backoff}
            aoAbortar={(id) => void abortar(id)}
            aoNova={novaPesquisa}
          />
        ) : detalheAtivoId && detalhe.isPending ? (
          <div className={`${estilos.carregandoDetalhe} vidroLeve`} role="status">Reabrindo a pesquisa…</div>
        ) : detalheAtivoId && detalhe.isError ? (
          <div className={`${estilos.carregandoDetalhe} vidroLeve`} role="alert">
            <p>{detalhe.error instanceof ApiErro ? detalhe.error.erro : 'Não foi possível reabrir a pesquisa.'}</p>
            <div className={estilos.acoesRun}>
              <button type="button" className={estilos.abortar} onClick={() => void detalhe.refetch()}>Tentar novamente</button>
              <button type="button" className={estilos.nova} onClick={novaPesquisa}>Nova pesquisa</button>
            </div>
          </div>
        ) : null}

        {lista.isError ? (
          <div className={estilos.erroLista} role="alert">
            <p>{lista.error instanceof ApiErro ? lista.error.erro : 'Não foi possível carregar o histórico.'}</p>
            <button type="button" onClick={() => void lista.refetch()}>Recarregar histórico</button>
          </div>
        ) : null}
        {run === null ? <HistoricoPesquisas runs={runs} aoAbrir={abrirHistorica} /> : null}
      </main>
    </div>
  )
}
