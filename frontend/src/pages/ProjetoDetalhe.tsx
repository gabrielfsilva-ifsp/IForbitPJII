import { useEffect, useState } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlignLeft,
  ArrowLeft,
  BookMarked,
  BookOpen,
  Calendar,
  Check,
  Copy,
  Crown,
  Download,
  FileDown,
  FlaskConical,
  GanttChart,
  ListChecks,
  MessageSquare,
  Pencil,
  Sparkles,
  Tag,
  Target,
  Trash2,
  UserMinus,
  Users,
  Link as IconeLink,
} from 'lucide-react'
import { apiChamada, apiChamadaArquivo, ApiErro } from '../api/cliente'
import type {
  Convite,
  ParticipanteProjeto,
  RespostaConviteGerado,
  RespostaConvites,
  RespostaMe,
  RespostaProjetoDetalhe,
  RespostaSucesso,
} from '../api/tipos'
import { Botao } from '../components/Botao'
import { Navbar } from '../components/Navbar'
import { MascoteOrbit } from '../components/MascoteOrbit'
import Diario from '../sections/Diario'
import DocumentosProjeto from '../sections/DocumentosProjeto'
import Modelagem from '../sections/Modelagem'
import Tarefas from '../sections/Tarefas'
import { CronogramaProjeto } from './projeto/CronogramaProjeto'
import { CorpoSecao, Secao } from './projeto/SecaoProjeto'
import estilos from './ProjetoDetalhe.module.css'

type Exportacao = 'pdf' | 'word' | 'project'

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

const EXPORTACOES: Record<Exportacao, { rota: string; extensao: string }> = {
  pdf: { rota: '/exportar-pdf', extensao: '.pdf' },
  word: { rota: '/exportar-word', extensao: '.docx' },
  project: { rota: '/exportar-project', extensao: '.project' },
}

export default function ProjetoDetalhe() {
  const { id } = useParams()
  const navegar = useNavigate()
  const location = useLocation()
  const queryCliente = useQueryClient()
  const [exportando, setExportando] = useState<Exportacao | null>(null)
  const [erroExport, setErroExport] = useState('')
  const [copiou, setCopiou] = useState<string | null>(null)

  const consulta = useQuery({
    queryKey: ['projeto', id],
    queryFn: () =>
      apiChamada<RespostaProjetoDetalhe>(`/api/projetos/${id}`),
  })

  const consultaMe = useQuery({
    queryKey: ['me'],
    queryFn: () =>
      apiChamada<RespostaMe>('/api/auth/me', { semRedirect: true }),
  })

  const ehLider = consulta.data?.eh_lider ?? false
  const projeto = consulta.data?.projeto
  const participantes = consulta.data?.participantes ?? []
  const membros = participantes.filter(
    (participante) => participante.status_convite === 'aceito',
  )
  const usuarioSessao = consultaMe.data?.usuario

  useEffect(() => {
    const alvo = (location.state as { rolarPara?: string } | null)?.rolarPara
    if (
      alvo !== 'tarefas' &&
      alvo !== 'diario' &&
      alvo !== 'documentos' &&
      alvo !== 'modelagem'
    )
      return
    const atraso = window.setTimeout(() => {
      const ancora =
        alvo === 'tarefas'
          ? document.getElementById('secao-tarefas-orbit')
          : alvo === 'documentos'
            ? document.getElementById('secao-documentos')
            : alvo === 'modelagem'
              ? document.getElementById('secao-modelagem')
              : document.getElementById('secao-diario-bordo')
      const movimento = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'
      ancora?.scrollIntoView({ behavior: movimento, block: 'start' })
      navegar(`/projetos/${id}`, { replace: true, state: null })
    }, 400)
    return () => window.clearTimeout(atraso)
  }, [location.state, id, navegar])

  const consultaConvites = useQuery({
    queryKey: ['convites', id],
    queryFn: () =>
      apiChamada<RespostaConvites>(`/api/projetos/${id}/convites`),
    enabled: ehLider,
  })

  const mutationDeletar = useMutation({
    mutationFn: () =>
      apiChamada<RespostaSucesso>(`/api/projetos/${id}`, {
        metodo: 'DELETE',
      }),
    onSuccess: () => {
      void queryCliente.invalidateQueries({ queryKey: ['projetos'] })
      navegar('/projetos')
    },
  })

  const mutationRemover = useMutation({
    mutationFn: (usuarioId: string) =>
      apiChamada<RespostaSucesso>(
        `/api/projetos/${id}/participantes/${usuarioId}`,
        { metodo: 'DELETE' },
      ),
    onSuccess: () => {
      void queryCliente.invalidateQueries({ queryKey: ['projeto', id] })
    },
  })

  const mutationSair = useMutation({
    mutationFn: () =>
      apiChamada<RespostaSucesso>(`/api/projetos/${id}/sair`, {
        metodo: 'POST',
      }),
    onSuccess: () => {
      void queryCliente.invalidateQueries({ queryKey: ['projetos'] })
      navegar('/projetos')
    },
  })

  const mutationGerar = useMutation({
    mutationFn: () =>
      apiChamada<RespostaConviteGerado>(`/api/projetos/${id}/convites`, {
        metodo: 'POST',
      }),
    onSuccess: () => {
      void queryCliente.invalidateQueries({ queryKey: ['convites', id] })
    },
  })

  const mutationRevogar = useMutation({
    mutationFn: (conviteId: string) =>
      apiChamada<RespostaSucesso>(
        `/api/projetos/${id}/convites/${conviteId}`,
        { metodo: 'DELETE' },
      ),
    onSuccess: () => {
      void queryCliente.invalidateQueries({ queryKey: ['convites', id] })
    },
  })

  async function aoExportar(tipo: Exportacao) {
    if (exportando !== null || projeto === undefined) {
      return
    }
    setErroExport('')
    setExportando(tipo)
    try {
      const { rota, extensao } = EXPORTACOES[tipo]
      await apiChamadaArquivo(
        `/api/projetos/${id}${rota}`,
        projeto.nome.replaceAll(' ', '_') + extensao,
      )
    } catch (excecao) {
      setErroExport(
        excecao instanceof ApiErro
          ? excecao.erro
          : 'Erro ao baixar o arquivo. Tente novamente.',
      )
    } finally {
      setExportando(null)
    }
  }

  function aoDeletar() {
    if (
      !window.confirm(
        'Tem certeza que deseja deletar este projeto? Esta ação é irreversível.',
      )
    ) {
      return
    }
    mutationDeletar.mutate()
  }

  function aoRemover(participante: ParticipanteProjeto) {
    const nome = participante.nome || 'Sem nome'
    if (!window.confirm(`Remover ${nome} da equipe?`)) {
      return
    }
    mutationRemover.mutate(participante.usuario_id)
  }

  function aoSair() {
    if (
      !window.confirm(
        'Sair deste projeto? O histórico do chat permanece no servidor.',
      )
    ) {
      return
    }
    mutationSair.mutate()
  }

  function aoRevogar(convite: Convite) {
    if (
      !window.confirm(
        'Revogar este link de convite? Quem usá-lo não conseguirá mais entrar.',
      )
    ) {
      return
    }
    mutationRevogar.mutate(convite.id)
  }

  async function aoCopiar(convite: Convite) {
    try {
      await navigator.clipboard.writeText(
        `${window.location.origin}/convite/${convite.token}`,
      )
      setCopiou(convite.id)
      window.setTimeout(() => setCopiou(null), 1500)
    } catch {
    }
  }

  if (consulta.isPending) {
    return <p className={estilos.centro}>Carregando…</p>
  }

  const erro = consulta.error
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
              <Botao
                variante="primario"
                onClick={() => void consulta.refetch()}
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

  if (projeto === undefined) {
    return null
  }

  const objetivos = (Array.isArray(projeto.objetivos_especificos)
    ? projeto.objetivos_especificos
    : []
  ).filter((objetivo) => typeof objetivo === 'string' && objetivo.trim() !== '')

  const totalMembros = membros.length + 1
  const convites = consultaConvites.data?.convites ?? []
  const erroAcao =
    mutationDeletar.error ??
    mutationRemover.error ??
    mutationSair.error ??
    mutationGerar.error ??
    mutationRevogar.error

  return (
    <div className={estilos.pagina}>
      <Navbar />

      <MascoteOrbit
        expressao="sonolento"
        frases={[
          'Hub do projeto: centro de gravidade da equipe.',
          'Sono em órbita baixa... chama se precisar.',
          'Documentos, diário, tarefas... que hub organizado.',
          'One ring to rule the project. Brincadeira, é o meu anel.',
          'Dormindo de olho aberto na frequência 39FF14...',
        ]}
      />
      <main className={estilos.conteudo}>

        <div className={estilos.cabecalho}>
          <Botao
            variante="secundario"
            onClick={() => navegar('/projetos')}
          >
            <ArrowLeft size={16} aria-hidden="true" /> Voltar
          </Botao>
          <div className={estilos.cabecalhoAcoes}>
            <Botao
              variante="secundario"
              carregando={exportando === 'pdf'}
              onClick={() => void aoExportar('pdf')}
            >
              <FileDown size={16} aria-hidden="true" /> PDF
            </Botao>
            <Botao
              variante="secundario"
              carregando={exportando === 'word'}
              onClick={() => void aoExportar('word')}
            >
              <FileDown size={16} aria-hidden="true" /> Word
            </Botao>
            <Botao
              variante="secundario"
              carregando={exportando === 'project'}
              onClick={() => void aoExportar('project')}
            >
              <Download size={16} aria-hidden="true" /> .project
            </Botao>
            {ehLider ? (
              <>
                <Botao
                  variante="secundario"
                  onClick={() => navegar(`/projetos/${id}/editar`)}
                >
                  <Pencil size={16} aria-hidden="true" /> Editar
                </Botao>
                <button
                  type="button"
                  className={estilos.botaoPerigoTexto}
                  disabled={mutationDeletar.isPending}
                  onClick={aoDeletar}
                >
                  <Trash2 size={16} aria-hidden="true" /> Deletar
                </button>
              </>
            ) : null}
          </div>
        </div>

        {erroExport ? (
          <p className={estilos.erroExport} role="alert">
            {erroExport}
          </p>
        ) : null}

        {erroAcao ? (
          <div className={estilos.painelErro} role="alert">
            <p className={estilos.painelErroTexto}>
              {erroAcao instanceof ApiErro
                ? erroAcao.erro
                : 'Erro de conexão. Tente novamente.'}
            </p>
          </div>
        ) : null}

        <section className={estilos.card}>
          <h1 className={estilos.titulo} title={projeto.nome}>
            {projeto.nome}
          </h1>
          <div className={estilos.badges}>
            <span className={classesBadgeStatus(projeto.status ?? 'rascunho')}>
              {rotuloStatus(projeto.status ?? 'rascunho')}
            </span>
            <span className={estilos.badgeCategoria}>
              {projeto.categoria}
            </span>
          </div>
          <div className={estilos.meta}>
            <div className={estilos.metaItem}>
              <Crown size={14} aria-hidden="true" />
              {ehLider ? (
                <span>
                  Líder: <strong>{usuarioSessao?.nome || 'Sem nome'}</strong>
                  <span className={estilos.badgeVoce}>Você</span>
                </span>
              ) : (
                <span>Líder</span>
              )}
            </div>
            {projeto.palavras_chave ? (
              <div className={estilos.metaItem}>
                <Tag size={14} aria-hidden="true" />
                <span>{projeto.palavras_chave}</span>
              </div>
            ) : null}
            <div className={estilos.metaItem}>
              <Calendar size={14} aria-hidden="true" />
              <span>
                Criado em{' '}
                {projeto.criado_em
                  ? formatarData.format(new Date(projeto.criado_em))
                  : '-'}
              </span>
            </div>
          </div>

          <section className={estilos.secao}>
            <h3 className={estilos.secaoTitulo}>
              <Users size={16} aria-hidden="true" /> Equipe
            </h3>
            {membros.length === 0 ? (
              <p className={estilos.secaoVazia}>
                Nenhum participante na equipe.
              </p>
            ) : (
              <ul className={estilos.equipe}>
                {membros.map((membro) => (
                  <li key={membro.id} className={estilos.membro}>
                    {membro.foto_perfil_url ? (
                      <img
                        src={membro.foto_perfil_url}
                        alt=""
                        className={estilos.avatar}
                      />
                    ) : (
                      <span className={estilos.avatar} aria-hidden="true">
                        {Array.from(membro.nome || 'Sem nome')[0]
                          ?.toUpperCase() ?? '?'}
                      </span>
                    )}
                    <span className={estilos.membroNome}>
                      {membro.nome || 'Sem nome'}
                    </span>
                    <span className={estilos.badgeParticipante}>
                      Participante
                    </span>
                    {membro.usuario_id === usuarioSessao?.id ? (
                      <span className={estilos.badgeVoce}>Você</span>
                    ) : null}
                    {ehLider ? (
                      <button
                        type="button"
                        className={estilos.botaoRemover}
                        aria-label={`Remover ${
                          membro.nome || 'Sem nome'
                        } do projeto`}
                        onClick={() => aoRemover(membro)}
                      >
                        <UserMinus size={14} aria-hidden="true" />
                      </button>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
            {!ehLider ? (
              <Botao
                variante="secundario"
                carregando={mutationSair.isPending}
                onClick={aoSair}
              >
                Sair do projeto
              </Botao>
            ) : null}
          </section>

          {ehLider ? (
            <section className={estilos.secao}>
              <div className={estilos.secaoTopo}>
                <h3 className={estilos.secaoTitulo}>
                  <IconeLink size={16} aria-hidden="true" /> Convites
                </h3>
                <Botao
                  variante="primario"
                  carregando={mutationGerar.isPending}
                  onClick={() => mutationGerar.mutate()}
                >
                  Gerar novo link
                </Botao>
              </div>
              {consultaConvites.isPending ? (
                <p className={estilos.secaoVazia}>Carregando…</p>
              ) : convites.length === 0 ? (
                <p className={estilos.secaoVazia}>
                  Nenhum link de convite ativo.
                </p>
              ) : (
                <ul className={estilos.convites}>
                  {convites.map((convite) => (
                    <li key={convite.id} className={estilos.convite}>
                      <span className={estilos.token}>
                        {convite.token.slice(0, 8)}…
                        {convite.token.slice(-4)}
                      </span>
                      <span className={estilos.conviteExpira}>
                        Expira em{' '}
                        {formatarData.format(new Date(convite.expira_em))}
                      </span>
                      <button
                        type="button"
                        className={estilos.botaoCopiar}
                        aria-label="Copiar link do convite"
                        onClick={() => void aoCopiar(convite)}
                      >
                        {copiou === convite.id ? (
                          <Check size={14} aria-hidden="true" />
                        ) : (
                          <>
                            <Copy size={14} aria-hidden="true" />
                            Copiar link
                          </>
                        )}
                      </button>
                      <button
                        type="button"
                        className={estilos.botaoPerigoTexto}
                        aria-label="Revogar link do convite"
                        onClick={() => aoRevogar(convite)}
                      >
                        Revogar
                      </button>
                    </li>
                  ))}
                </ul>
              )}
              <p className={estilos.notaCap}>
                Portador entra pelo link e respeita o teto de 10 membros.
              </p>
            </section>
          ) : null}

          {totalMembros >= 2 ? (
            <Botao
              variante="secundario"
              onClick={() => navegar(`/chats/${id}`)}
            >
              <MessageSquare size={16} aria-hidden="true" /> Abrir chat do
              projeto
            </Botao>
          ) : null}

          <Secao icone={AlignLeft} titulo="Resumo">
            <CorpoSecao conteudo={projeto.resumo} />
          </Secao>
          <Secao icone={BookOpen} titulo="Introdução">
            <CorpoSecao conteudo={projeto.introducao} />
          </Secao>
          <Secao icone={Target} titulo="Objetivo Geral">
            <CorpoSecao conteudo={projeto.objetivo_geral} />
          </Secao>
          <Secao icone={ListChecks} titulo="Objetivos Específicos">
            {objetivos.length > 0 ? (
              <ol className={estilos.listaObjetivos}>
                {objetivos.map((objetivo, indice) => (
                  <li key={indice}>{objetivo}</li>
                ))}
              </ol>
            ) : (
              <p className={estilos.secaoVazia}>
                O projeto ainda não definiu conteúdo para esta seção.
              </p>
            )}
          </Secao>
          <Secao icone={FlaskConical} titulo="Metodologia">
            <CorpoSecao conteudo={projeto.metodologia} />
          </Secao>
          <Secao icone={Sparkles} titulo="Resultados Esperados">
            <CorpoSecao conteudo={projeto.resultados_esperados} />
          </Secao>
          <Secao icone={BookMarked} titulo="Referências Bibliográficas">
            <CorpoSecao conteudo={projeto.referencias_bibliograficas} />
          </Secao>
          <Secao icone={GanttChart} titulo="Cronograma">
            <CronogramaProjeto cronograma={projeto.cronograma} />
          </Secao>

          <section id="secao-diario-bordo">
            <Diario />
          </section>

          <section id="secao-tarefas-orbit">
            <Tarefas />
          </section>

          <section id="secao-documentos">
            <DocumentosProjeto projetoId={id} />
          </section>

          <section id="secao-modelagem">
            <Modelagem />
          </section>
        </section>
      </main>
    </div>
  )
}
