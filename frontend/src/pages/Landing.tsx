import { Link, Navigate } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { ArrowRight } from 'lucide-react'
import { apiChamada } from '../api/cliente'
import type { RespostaMe } from '../api/tipos'
import { MascoteOrbit } from '../components/MascoteOrbit'
import estilos from './Landing.module.css'

const TAGLINE = 'a comunidade onde um ajuda o Outro'

const FRASES_ORBIT_LANDING = [
  'Bem-vindo ao IF ORBIT! Aqui seu projeto sai do papel.',
  'Órbita estabilizada — pronto para decolar com a gente?',
  'Eu sou o Orbit AI. Do planeta dos projetos, um abraço.',
  'Do rascunho à entrega: é aqui que a mágica acontece.',
  'Cria conta lá embaixo — o céu não é o limite, é o começo.',
]

interface Recurso {
  nome: string
  descricao: string
}

const RECURSOS: Recurso[] = [
  {
    nome: 'Projetos científicos',
    descricao: 'Monte o projeto com resumo, objetivos, metodologia, cronograma e referências — e exporte em PDF ou Word na hora de entregar.',
  },
  {
    nome: 'Tarefas Orbit',
    descricao: 'Quadro Kanban por projeto: colunas, drag-and-drop, responsáveis, prazos, histórias de usuário e presença em tempo real.',
  },
  {
    nome: 'Diário de Bordo',
    descricao: 'Registre o progresso do projeto em entradas datadas e acompanhe o histórico da equipe.',
  },
  {
    nome: 'Chats da equipe',
    descricao: 'Converse com os membros do projeto, com badge de não lidas e notificações integradas.',
  },
  {
    nome: 'Documentos',
    descricao: 'Biblioteca do projeto: envie PDFs, textos e imagens (até 10 MB) e a equipe baixa tudo de um só lugar.',
  },
  {
    nome: 'Luna — Assistente IA',
    descricao: 'Pesquisa na web, apoia o diário, cria e move tarefas, gera histórias de usuário e conversa com você por streaming.',
  },
  {
    nome: 'Modelagem de Dados',
    descricao: 'Editor visual ER/EER: entidades, atributos e relacionamentos, mapeamento para o lógico com suas escolhas e script SQL pronto.',
  },
  {
    nome: 'Pesquisa Multi-Agente',
    descricao: 'Planejador, pesquisador e redator em pipeline: artigo com fontes, imagens e exportação .docx/.pdf.',
  },
  {
    nome: 'IA Avaliadora',
    descricao: 'Três avaliadores simulam a banca da BraganTec, discutem o projeto e convergem numa nota com parecer.',
  },
  {
    nome: 'Emulador ESP32',
    descricao: 'Firmware real de ESP32 e ESP32-S3 no navegador: display, toque e console serial para planejar eletrônica.',
  },
]

export default function Landing() {
  const consultaMe = useQuery({
    queryKey: ['me'],
    queryFn: () => apiChamada<RespostaMe>('/api/auth/me', { semRedirect: true }),
  })

  if (consultaMe.data?.usuario) {
    return <Navigate to="/" replace />
  }

  return (
    <div className={estilos.pagina}>
      <header className={estilos.barra}>
        <Link to="/inicio" className={estilos.marca} aria-label="IF Orbit — início">
          <img src="/favicon.svg" alt="" className={estilos.marcaIcone} />
          <span className={estilos.marcaTexto}>IF <span className={estilos.neon}>ORBIT</span></span>
        </Link>
        <span className={estilos.identificacao}>BRAGANTEC · IFSP BRAGANÇA PAULISTA</span>
        <nav className={estilos.acoesBarra} aria-label="Acesso">
          <Link to="/login" className={estilos.entrarLink}>Entrar</Link>
          <Link to="/cadastro" className={estilos.criarLink}>Criar conta</Link>
        </nav>
      </header>

      <main className={estilos.conteudo}>
        <section className={estilos.hero} aria-labelledby="titulo-principal">
          <div className={`${estilos.heroConteudo} vidro`}>
            <span className={estilos.eyebrow}>CENTRAL DE PROJETOS CIENTÍFICOS</span>
            <h1 id="titulo-principal" className={estilos.heroTitulo}>
              Seu projeto tem uma missão. <span className={estilos.neon}>Leve ele até a entrega.</span>
            </h1>
            <p className={estilos.heroTagline}>{TAGLINE}</p>
            <p className={estilos.heroTexto}>
              Planeje a pesquisa, organize a equipe, registre cada descoberta e prepare os arquivos da BraganTec sem perder o fio da ideia.
            </p>
            <div className={estilos.ctas}>
              <Link to="/cadastro" className={estilos.ctaPrimario}>
                Começar meu projeto <ArrowRight size={17} aria-hidden="true" />
              </Link>
              <Link to="/login" className={estilos.ctaSecundario}>Entrar na minha conta</Link>
            </div>
            <ul className={estilos.trilha} aria-label="Etapas do projeto">
              <li><span>01</span> Ideia</li>
              <li><span>02</span> Construção</li>
              <li><span>03</span> Entrega</li>
            </ul>
          </div>
          <div className={estilos.heroVisual} aria-label="Orbit AI, mascote do IF Orbit">
            <span className={`${estilos.orbita} ${estilos.orbitaExterna}`} aria-hidden="true" />
            <span className={`${estilos.orbita} ${estilos.orbitaInterna}`} aria-hidden="true" />
            <MascoteOrbit
              modo="hero"
              expressao="feliz"
              tamanho={190}
              frases={FRASES_ORBIT_LANDING}
            />
            <div className={`${estilos.painelMissao} vidroLeve`}>
              <span className={estilos.painelRotulo}>STATUS DA MISSÃO</span>
              <strong>Pronto para decolar</strong>
              <span className={estilos.painelDetalhe}><i /> Todos os instrumentos disponíveis</span>
            </div>
          </div>
        </section>

        <section aria-label="Ferramentas do IF Orbit" className={estilos.secao}>
          <div className={estilos.secaoCabecalho}>
            <span className={estilos.eyebrow}>INSTRUMENTOS DE BORDO</span>
            <h2 className={estilos.secaoTitulo}>Uma estação completa para a BraganTec</h2>
            <p>Da organização diária à revisão final, cada ferramenta trabalha no mesmo projeto.</p>
          </div>
          <div className={estilos.secoesEditoriais}>
            {RECURSOS.map((recurso) => (
              <section key={recurso.nome} className={estilos.secaoEditorial}>
                <span className={estilos.eyebrow}>{recurso.nome}</span>
                <p className={estilos.descricaoSecao}>{recurso.descricao}</p>
              </section>
            ))}
          </div>
        </section>
      </main>

      <footer className={estilos.rodape}>
        <p>IF <span className={estilos.neon}>ORBIT</span> — {TAGLINE}.</p>
        <p className={estilos.rodapeAcoes}>
          <Link to="/login" className={estilos.rodapeLink}>Entrar</Link>
          <span aria-hidden="true">·</span>
          <Link to="/cadastro" className={estilos.rodapeLink}>Criar conta</Link>
        </p>
      </footer>
    </div>
  )
}
