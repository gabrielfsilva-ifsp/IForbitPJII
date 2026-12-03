import { useEffect } from 'react'
import { useNavigate } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import {
  ArrowUpRight,
  ClipboardCheck,
  Cpu,
  Database,
  FileText,
  FlaskConical,
  ListChecks,
  NotebookPen,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { apiChamada, ApiErro } from '../api/cliente'
import type { RespostaMe } from '../api/tipos'
import { useIrParaSecaoProjeto } from '../hooks/useIrParaSecaoProjeto'
import type { SecaoProjeto } from '../hooks/useIrParaSecaoProjeto'
import { CardSaude } from '../components/CardSaude'
import { MascoteOrbit } from '../components/MascoteOrbit'
import { Navbar } from '../components/Navbar'
import estilos from './Dashboard.module.css'

const FRASES_ORBIT_DASHBOARD = [
  'Missão do dia: algo pequeno que aproxime do grande final.',
  'Sua central de comando tá linda hoje, né?',
  'Tarefas, diário, pesquisa — tudo girando em harmonia.',
  'Se precisar de mim, tô aqui no canto. Girando.',
  'Projeto novo ou antigo, o importante é orbitar.',
]

interface RecursoDashboard {
  icone: LucideIcon
  nome: string
  hint: string
  secao?: SecaoProjeto
  destino?: string
}

const RECURSOS: RecursoDashboard[] = [
  { icone: ListChecks, nome: 'Tarefas Orbit', hint: 'Abrir no projeto', secao: 'tarefas' },
  { icone: NotebookPen, nome: 'Diário de Bordo', hint: 'Abrir no projeto', secao: 'diario' },
  { icone: FileText, nome: 'Documentos', hint: 'Abrir no projeto', secao: 'documentos' },
  { icone: FlaskConical, nome: 'Pesquisa', hint: 'Multi-agente + fontes', destino: '/pesquisa' },
  { icone: ClipboardCheck, nome: 'IA Avaliadora', hint: 'Banca da BraganTec', destino: '/avaliadora' },
  { icone: Database, nome: 'Modelagem', hint: 'ER/EER + SQL no projeto', secao: 'modelagem' },
  { icone: Cpu, nome: 'Emulador ESP32', hint: 'S3 e clássico no navegador', destino: '/emulador' },
]

export default function Dashboard() {
  const navegar = useNavigate()
  const irParaSecaoProjeto = useIrParaSecaoProjeto()
  const consultaMe = useQuery({
    queryKey: ['me'],
    queryFn: () => apiChamada<RespostaMe>('/api/auth/me', { semRedirect: true }),
  })

  useEffect(() => {
    if (consultaMe.error instanceof ApiErro && consultaMe.error.status === 401) {
      navegar('/inicio', { replace: true })
    }
  }, [consultaMe.error, navegar])

  if (consultaMe.isPending) {
    return <p className={estilos.centro}>Carregando…</p>
  }

  const erro = consultaMe.error
  if (erro instanceof ApiErro && erro.status === 401) {
    return <p className={estilos.centro}>Redirecionando…</p>
  }

  if (erro || !consultaMe.data?.usuario) {
    return (
      <p className={estilos.centroFalha} role="alert">
        {erro instanceof ApiErro ? erro.erro : 'Não foi possível carregar seus dados. Tente novamente.'}
      </p>
    )
  }

  const usuario = consultaMe.data.usuario

  return (
    <div className={estilos.pagina}>
      <Navbar />
      <MascoteOrbit expressao="orgulhoso" frases={FRASES_ORBIT_DASHBOARD} />
      <main className={estilos.conteudo}>
        <section className={`${estilos.heroDash} vidro`} aria-labelledby="saudacao">
          <div className={estilos.heroTexto}>
            <span className={estilos.eyebrow}>CENTRAL DE MISSÃO</span>
            <h1 id="saudacao" className={estilos.saudacao}>Olá, <span className={estilos.neon}>{usuario.nome}</span></h1>
            <p className={estilos.subtitulo}>
              Escolha um instrumento e continue de onde sua equipe parou. Projetos, pesquisa, documentação e avaliação ficam na mesma órbita.
            </p>
          </div>
          <CardSaude />
        </section>
        <section aria-label="Seções do IF Orbit" className={estilos.grade}>
          {RECURSOS.map((recurso, indice) => {
            const Icone = recurso.icone
            return (
              <button
                key={recurso.nome}
                type="button"
                className={`${estilos.cardSecao} vidro`}
                onClick={() => {
                  if (recurso.destino) {
                    navegar(recurso.destino)
                  } else if (recurso.secao) {
                    void irParaSecaoProjeto(recurso.secao)
                  }
                }}
              >
                <span className={estilos.cardTopo}>
                  <span className={estilos.cardIcone} aria-hidden="true"><Icone size={21} /></span>
                  <ArrowUpRight size={17} className={estilos.cardSeta} aria-hidden="true" />
                </span>
                <span className={estilos.cardNome}>{recurso.nome}</span>
                <span className={estilos.cardHint}>{recurso.hint}</span>
                <span className={estilos.cardIndice}>0{indice + 1}</span>
              </button>
            )
          })}
        </section>
      </main>
    </div>
  )
}
