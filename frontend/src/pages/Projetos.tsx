import { useEffect, useState } from 'react'
import { NavLink, useNavigate } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { Calendar, Crown, FolderPlus, Lock, Users } from 'lucide-react'
import { apiChamada, ApiErro } from '../api/cliente'
import type { Projeto, RespostaProjetos } from '../api/tipos'
import { Botao } from '../components/Botao'
import { Navbar } from '../components/Navbar'
import estilos from './Projetos.module.css'

type Aba = 'lider' | 'participando'

const formatarData = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short' })

function rotuloStatus(status: string): string {
  const rotulos: Record<string, string> = {
    rascunho: 'Rascunho',
    em_andamento: 'Em Andamento',
    concluido: 'Concluído',
  }
  return rotulos[status] ?? status.replace(/_/g, ' ')
}

function classesBadgeStatus(status: string): string {
  if (status === 'em_andamento') {
    return `${estilos.badgeStatus} ${estilos.statusAndamento}`
  }
  if (status === 'concluido') {
    return `${estilos.badgeStatus} ${estilos.statusConcluido}`
  }
  return `${estilos.badgeStatus} ${estilos.statusRascunho}`
}

export default function Projetos() {
  const navegar = useNavigate()
  const [aba, setAba] = useState<Aba>('lider')

  const consulta = useQuery({
    queryKey: ['projetos'],
    queryFn: () =>
      apiChamada<RespostaProjetos>('/api/projetos', { semRedirect: true }),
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

  const dados = consulta.data
  const podeCriar = dados?.pode_criar ?? false
  const comoLider = dados?.como_lider ?? []
  const participando = dados?.participando ?? []

  return (
    <div className={estilos.pagina}>
      <Navbar />
      <main className={estilos.conteudo}>
        <div className={estilos.cabecalho}>
          <div>
            <h1 className={estilos.titulo}>Meus Projetos</h1>
            <p className={estilos.subtitulo}>
              Gerencie seus projetos científicos e convites de equipe.
            </p>
          </div>
          <div className={estilos.cabecalhoAcoes}>
            {podeCriar ? (
              <Botao
                variante="primario"
                onClick={() => navegar('/projetos/novo')}
              >
                Novo Projeto
              </Botao>
            ) : (
              <span
                className={estilos.botaoLimite}
                title="Limite de 10 projetos atingido"
                aria-disabled="true"
              >
                <Lock size={16} aria-hidden="true" />
                Limite Atingido
              </span>
            )}
            <Botao
              variante="secundario"
              onClick={() => navegar('/projetos/importar')}
            >
              Importar .project
            </Botao>
          </div>
        </div>

        <div className={estilos.tabs} role="tablist" aria-label="Filtro de projetos">
          <button
            type="button"
            role="tab"
            aria-selected={aba === 'lider'}
            className={
              aba === 'lider'
                ? `${estilos.tab} ${estilos.tabAtiva}`
                : estilos.tab
            }
            onClick={() => setAba('lider')}
          >
            <Crown size={16} aria-hidden="true" />
            Meus Projetos
            <span className={estilos.tabContagem}>{comoLider.length}</span>
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={aba === 'participando'}
            className={
              aba === 'participando'
                ? `${estilos.tab} ${estilos.tabAtiva}`
                : estilos.tab
            }
            onClick={() => setAba('participando')}
          >
            <Users size={16} aria-hidden="true" />
            Participando
            <span className={estilos.tabContagem}>{participando.length}</span>
          </button>
        </div>

        {aba === 'lider' ? (
          comoLider.length === 0 ? (
            <div className={estilos.vazio}>
              <FolderPlus size={32} aria-hidden="true" />
              <span>Você ainda não criou nenhum projeto.</span>
              {podeCriar ? (
                <Botao
                  variante="primario"
                  onClick={() => navegar('/projetos/novo')}
                >
                  Criar Projeto
                </Botao>
              ) : null}
            </div>
          ) : (
            <div className={estilos.grade}>
              {comoLider.map((projeto) => (
                <CardProjeto key={projeto.id} projeto={projeto} aba="lider" />
              ))}
            </div>
          )
        ) : participando.length === 0 ? (
          <div className={estilos.vazio}>
            <Users size={32} aria-hidden="true" />
            <span>Você não participa de nenhum projeto ainda.</span>
          </div>
        ) : (
          <div className={estilos.grade}>
            {participando.map((projeto) => (
              <CardProjeto
                key={projeto.id}
                projeto={projeto}
                aba="participando"
              />
            ))}
          </div>
        )}
      </main>
    </div>
  )
}

function CardProjeto({ projeto, aba }: { projeto: Projeto; aba: Aba }) {
  const status = projeto.status ?? 'rascunho'
  return (
    <NavLink to={`/projetos/${projeto.id}`} className={estilos.card}>
      <span className={classesBadgeStatus(status)}>
        {rotuloStatus(status)}
      </span>
      <h3 className={estilos.cardNome} title={projeto.nome}>
        {projeto.nome}
      </h3>
      <p className={estilos.cardCategoria}>{projeto.categoria}</p>
      <div className={estilos.cardRodape}>
        <span className={estilos.cardData}>
          <Calendar size={12} aria-hidden="true" />
          {projeto.criado_em
            ? formatarData.format(new Date(projeto.criado_em))
            : '-'}
        </span>
        {aba === 'lider' ? (
          <span className={estilos.cardLider}>
            <Crown size={12} aria-hidden="true" />
            Líder
          </span>
        ) : null}
      </div>
    </NavLink>
  )
}
