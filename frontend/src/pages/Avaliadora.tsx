import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { ClipboardCheck, FolderKanban, Loader2 } from 'lucide-react'
import { apiChamada, ApiErro } from '../api/cliente'
import type {
  NivelPensamento,
  RespostaAvaliacaoCriada,
  RespostaAvaliacoes,
  RespostaCatalogoLuna,
} from '../api/tipos'
import { Navbar } from '../components/Navbar'
import { MascoteOrbit } from '../components/MascoteOrbit'
import { SeletorModelo } from '../components/SeletorModelo'
import { SeletorNivel } from '../components/SeletorNivel'
import { NIVEL_PADRAO, resolverNivel, resolverNiveis } from './luna/modelos'
import { BancaAvaliadora } from './avaliadora/BancaAvaliadora'
import { HistoricoAvaliacoes } from './avaliadora/HistoricoAvaliacoes'
import { criarPayloadAvaliacao } from './avaliadora/payload'
import estilos from './Avaliadora.module.css'

const FRASES_ORBIT_AVALIADORA = [
  'Uau! Três pareceres e uma convergência.',
  'A banca está em órbita. Vou acompanhar daqui.',
  'Nota é importante, mas o próximo passo é o mais valioso.',
  'Critério científico com jeitinho de missão espacial.',
  'Que seu projeto faça a banca inteira olhar duas vezes.',
]

export default function Avaliadora() {
  const navegar = useNavigate()
  const queryCliente = useQueryClient()
  const [projetoId, setProjetoId] = useState('')
  const [modelo, setModelo] = useState('gemini4')
  const [nivel, setNivel] = useState<NivelPensamento>(NIVEL_PADRAO)
  const [detalheId, setDetalheId] = useState<string | null>(null)
  const [erroForm, setErroForm] = useState<string | null>(null)
  const [iniciando, setIniciando] = useState(false)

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
    queryKey: ['avaliacoes'],
    queryFn: () => apiChamada<RespostaAvaliacoes>('/api/avaliacoes'),
    enabled: consultaMe.isSuccess,
  })

  const catalogo = useQuery({
    queryKey: ['luna-catalogo'],
    queryFn: () => apiChamada<RespostaCatalogoLuna>('/api/luna/catalogo'),
    enabled: consultaMe.isSuccess,
  })

  const projetos = useQuery({
    queryKey: ['projetos'],
    queryFn: () => apiChamada<{
      como_lider: Array<{ id: string; nome: string }>
      participando: Array<{ id: string; nome: string }>
    }>('/api/projetos'),
    enabled: consultaMe.isSuccess,
  })

  const avaliacoes = lista.data?.avaliacoes ?? []
  const ativa = avaliacoes.find((avaliacao) => ['pendente', 'em_andamento'].includes(avaliacao.estado))
  const detalheAtivoId = detalheId ?? ativa?.id ?? null
  const detalhe = useQuery({
    queryKey: ['avaliacao', detalheAtivoId],
    queryFn: () => apiChamada<import('../api/tipos').AvaliacaoDetalhe>(`/api/avaliacoes/${detalheAtivoId}`),
    enabled: detalheAtivoId !== null,
    refetchInterval: (consulta) => {
      const estado = consulta.state.data?.estado
      return estado && ['pendente', 'em_andamento'].includes(estado) ? 4000 : false
    },
  })

  async function avaliar() {
    if (!projetoId) {
      setErroForm('Escolha um projeto para avaliar.')
      return
    }
    setErroForm(null)
    setIniciando(true)
    try {
      const resposta = await apiChamada<RespostaAvaliacaoCriada>('/api/avaliacoes', {
        metodo: 'POST',
        corpo: criarPayloadAvaliacao(projetoId, modelo, nivel),
      })
      setDetalheId(resposta.id)
      void queryCliente.invalidateQueries({ queryKey: ['avaliacoes'] })
    } catch (erro) {
      setErroForm(erro instanceof ApiErro ? erro.erro : 'Não foi possível iniciar a avaliação.')
    } finally {
      setIniciando(false)
    }
  }

  async function apagarAvaliacao(id: string) {
    if (!window.confirm('Apagar esta avaliação e toda a transcrição da banca?')) return
    try {
      await apiChamada(`/api/avaliacoes/${id}`, { metodo: 'DELETE' })
      setDetalheId(null)
      setErroForm(null)
      await queryCliente.invalidateQueries({ queryKey: ['avaliacoes'] })
    } catch (erro) {
      setErroForm(erro instanceof ApiErro ? erro.erro : 'Não foi possível apagar a avaliação.')
    }
  }

  if (consultaMe.isPending) {
    return <p className={estilos.centro}>Carregando…</p>
  }

  if (consultaMe.error && !(consultaMe.error instanceof ApiErro && consultaMe.error.status === 401)) {
    return <p className={estilos.centro} role="alert">Não foi possível validar sua sessão. Tente novamente.</p>
  }

  const modelos = catalogo.data?.catalogo ?? []
  const todosProjetos = [
    ...(projetos.data?.como_lider ?? []),
    ...(projetos.data?.participando ?? []),
  ]

  return (
    <div className={estilos.pagina}>
      <Navbar />
      <MascoteOrbit expressao="surpreso" frases={FRASES_ORBIT_AVALIADORA} />
      <main className={estilos.conteudo}>
        <header className={estilos.cabecalhoPagina}>
          <span className={estilos.eyebrow}>REVISÃO EM ÓRBITA</span>
          <h1 className={estilos.titulo}>
            <ClipboardCheck size={26} className={estilos.iconeTitulo} aria-hidden="true" />
            IA Avaliadora
          </h1>
          <p className={estilos.subtitulo}>Três perspectivas, uma banca: critérios da BraganTec discutidos até a convergência.</p>
        </header>

        <section className={`${estilos.formulario} vidro`} aria-label="Nova avaliação">
          <div className={estilos.formCabecalho}>
            <span className={estilos.etiquetaForm}>CONVOCAR BANCA</span>
            <span className={estilos.formDica}>Inovação · técnica · comunicação</span>
          </div>
          <div className={estilos.camposForm}>
            <label className={estilos.rotulo} htmlFor="projeto">
              Projeto
              <select id="projeto" className={estilos.campo} value={projetoId} onChange={(evento) => setProjetoId(evento.target.value)}>
                <option value="">Escolha um projeto…</option>
                {todosProjetos.map((projeto) => <option key={projeto.id} value={projeto.id}>{projeto.nome}</option>)}
              </select>
            </label>
            <SeletorModelo
              id="modelo-aval"
              modelo={modelo}
              catalogo={modelos}
              className={estilos.campo}
              rotuloClassName={estilos.rotulo}
              aoMudar={(id) => {
                setModelo(id)
                const entrada = modelos.find((item) => item.id === id)
                setNivel((atual) => resolverNivel(atual, resolverNiveis(entrada?.thinking_levels)))
              }}
            />
            <SeletorNivel
              id="nivel-aval"
              nivel={nivel}
              niveis={resolverNiveis(modelos.find((item) => item.id === modelo)?.thinking_levels)}
              className={estilos.campo}
              rotuloClassName={estilos.rotulo}
              aoMudar={setNivel}
            />
          </div>
          {catalogo.isError ? <p className={estilos.aviso} role="alert">O catálogo não respondeu. O modelo padrão será usado.</p> : null}
          {projetos.isError ? <p className={estilos.erroForm} role="alert">Não foi possível carregar seus projetos. Recarregue a página para tentar novamente.</p> : null}
          {projetos.isSuccess && todosProjetos.length === 0 ? (
            <div className={estilos.semProjetos}>
              <p>Você ainda não participa de um projeto. Crie o primeiro antes de convocar a banca.</p>
              <button type="button" onClick={() => navegar('/projetos')}><FolderKanban size={16} /> Ir para Projetos</button>
            </div>
          ) : null}
          {erroForm ? <p className={estilos.erroForm} role="alert">{erroForm}</p> : null}
          <button
            type="button"
            className={estilos.cta}
            onClick={() => void avaliar()}
            disabled={iniciando || projetos.isPending || todosProjetos.length === 0}
            aria-busy={iniciando || undefined}
          >
            {iniciando ? <Loader2 size={17} className={estilos.girando} aria-hidden="true" /> : null}
            {iniciando ? 'Reunindo banca…' : 'Avaliar projeto'}
          </button>
        </section>

        {detalhe.data ? <BancaAvaliadora avaliacao={detalhe.data} aoApagar={(id) => void apagarAvaliacao(id)} /> : null}
        {detalheAtivoId && detalhe.isPending ? <div className={`${estilos.carregando} vidroLeve`} role="status">Abrindo a transcrição da banca…</div> : null}
        {detalheAtivoId && detalhe.isError ? (
          <div className={`${estilos.carregando} vidroLeve`} role="alert">
            <p>{detalhe.error instanceof ApiErro ? detalhe.error.erro : 'Não foi possível abrir a avaliação.'}</p>
            <button type="button" onClick={() => void detalhe.refetch()}>Tentar novamente</button>
          </div>
        ) : null}
        {lista.isError ? (
          <div className={estilos.erroLista} role="alert">
            <p>{lista.error instanceof ApiErro ? lista.error.erro : 'Não foi possível carregar o histórico.'}</p>
            <button type="button" onClick={() => void lista.refetch()}>Recarregar histórico</button>
          </div>
        ) : null}
        <HistoricoAvaliacoes avaliacoes={avaliacoes} aoAbrir={setDetalheId} />
      </main>
    </div>
  )
}
