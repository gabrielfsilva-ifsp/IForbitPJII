export interface Usuario {
  id: string
  email: string
  nome: string
  foto_perfil_url: string | null
  bio: string | null
  role: string
}

export interface RespostaErro {
  erro: string
  codigo: 'VALIDACAO' | 'AUTH' | 'PERMISSAO' | 'NAO_ENCONTRADO' | 'CONFLITO' | 'INTERNO'
}

export interface RespostaAuth {
  sucesso: boolean
  usuario?: Usuario
  mensagem?: string
}

export interface RespostaMe {
  usuario?: Usuario
  csrf_token: string
  erro?: string
  codigo?: string
}

export interface Perfil {
  id: string
  nome: string
  bio: string | null
  foto_perfil_url: string | null
}

export interface RespostaPerfil {
  perfil: Perfil
}

export interface Notificacao {
  id: string
  tipo: string
  titulo: string
  mensagem: string
  lida: boolean | null
  criado_em: string | null
  dados_extra: Record<string, unknown> | null
}

export interface RespostaContagem {
  contagem: number
}

export interface RespostaNotificacoes {
  notificacoes: Notificacao[]
  proximo_cursor: string | null
}

export interface RespostaSucesso {
  sucesso: boolean
  marcadas?: number
}

export interface ProjetoResultado {
  id: string
  nome: string
  categoria: string
  status: string | null
  lider_id: string
}

export interface RespostaBusca {
  resultados: ProjetoResultado[]
}

export interface Projeto {
  id: string
  lider_id: string
  nome: string
  categoria: string
  resumo: string | null
  palavras_chave: string | null
  introducao: string | null
  objetivo_geral: string | null

  objetivos_especificos: string[] | null
  metodologia: string | null

  cronograma: Record<string, unknown> | null
  resultados_esperados: string | null
  referencias_bibliograficas: string | null
  status: string | null
  criado_em: string | null
  atualizado_em: string | null
  pensamento_ia: string | null
}

export interface RespostaProjetos {
  como_lider: Projeto[]
  participando: Projeto[]
  pode_criar: boolean
}

export interface ParticipanteProjeto {
  id: string
  usuario_id: string
  nome: string | null
  foto_perfil_url: string | null
  status_convite: string | null
  data_entrada: string | null
}

export interface RespostaProjetoDetalhe {
  projeto: Projeto
  participantes: ParticipanteProjeto[]
  eh_lider: boolean

  lider: {
    id: string
    nome: string | null
    foto_perfil_url: string | null
  }
}

export interface Convite {
  id: string
  token: string
  criado_em: string
  expira_em: string
  dias_restantes: number
}

export interface RespostaConvites {
  convites: Convite[]
}

export interface RespostaConviteGerado {
  token: string
  expira_em: string
}

export type PreviewConvite =
  | {
      estado: 'confirmacao'
      titulo: string
      lider_nome: string
      total_membros: number
    }
  | { estado: 'ja_membro'; projeto_id: string; titulo: string }
  | { estado: 'invalido'; motivo: string }

export type RespostaEntrar =
  | { projeto_id: string; titulo: string }
  | PreviewConvite

export interface UltimaMensagemChat {
  conteudo: string
  remetente_id: string
  criado_em: string | null
}

export interface Conversa {
  projeto_id: string
  titulo: string

  total_membros: number
  nao_lidas: number
  ultima_mensagem: UltimaMensagemChat | null
}

export interface RespostaChats {
  conversas: Conversa[]
}

export interface MensagemChat {
  id: string
  projeto_id: string
  remetente_id: string
  conteudo: string
  criado_em: string | null
}

export interface RespostaMensagens {
  mensagens: MensagemChat[]
  proximo_cursor: string | null
}

export interface UsuarioAdmin {
  id: string
  nome: string | null
  email: string
  role: string
  ativo: boolean
  criado_em: string | null
}

export interface RespostaAdminUsuarios {
  usuarios: UsuarioAdmin[]
  proximo_cursor: string | null
}

export interface ProjetoAdmin {
  id: string
  nome: string
  categoria: string
  status: string
  lider_nome: string
  criado_em: string | null
}

export interface RespostaAdminProjetos {
  projetos: ProjetoAdmin[]
  proximo_cursor: string | null
}

export interface RespostaAdminAtivo {
  ativo: boolean
}

export interface RespostaAdminExclusao {
  sucesso: boolean
  mensagem: string
}

export interface LimiteIA {
  tipo_uso: string
  limite_max: number
}

export interface RespostaAdminLimitesIA {
  limites: LimiteIA[]
}

export interface RespostaAdminAtualizaLimitesIA {
  sucesso: boolean
}

export interface RespostaImportacaoProjeto {
  projeto: Projeto
  criador_original: string
}

export type NivelPensamento = 'low' | 'medium' | 'high' | 'max' | 'xhigh'

export interface CatalogoModelo {
  id: string

  nome_exibicao: string

  multimodal: boolean

  arquivos_permitidos: string[]

  thinking_levels: NivelPensamento[]

  nota: string
}

export interface RespostaCatalogoLuna {
  catalogo: CatalogoModelo[]
}

export interface ChatLunaResumo {
  id: string
  titulo: string

  modelo: string
  thinking_level: string | null
  bloqueado: boolean
  criado_em: string | null
  atualizado_em: string | null
}

export interface RespostaChatsLuna {
  chats: ChatLunaResumo[]
  proximo_cursor: string | null
}

export interface MensagemLuna {
  id: string
  role: string
  conteudo: string
  thinking_level: string | null

  thinking_process: string | null
  thought_signature: string | null
  tokens_entrada: number | null
  tokens_saida: number | null
  modelo_usado: string | null
  criado_em: string | null
}

export interface RespostaMensagensLuna {
  mensagens: MensagemLuna[]
  proximo_cursor: string | null
}

export interface MetadataFimLuna {
  modelo_usado?: string
  tokens_entrada?: number
  tokens_saida?: number
  thinking_process?: string
  thought_signature?: string
}

export interface SugestaoModelo {
  id: string
  nome: string
}

export type EventoStreamLuna =
  | {
      tipo: 'chat_criado'
      chat_id: string
      titulo: string
      modelo: string
      thinking_level: string | null
    }
  | { tipo: 'pensamento'; conteudo: string }
  | { tipo: 'texto'; conteudo: string }
  | { tipo: 'ferramenta'; id?: string; conteudo: string; args?: Record<string, unknown> }
  | { tipo: 'fim'; conteudo: string; metadata?: MetadataFimLuna }
  | { tipo: 'erro'; conteudo: string }
  | { tipo: 'fallback'; conteudo: string }
  | { tipo: 'bloqueado'; conteudo: string }
  | { tipo: 'backoff'; esperar_segundos: number; tentativa: number }
  | { tipo: 'falha_final'; conteudo?: string; sugerir_modelo?: SugestaoModelo | null }
  | {
      tipo: 'aprovacao'
      pedido_id: string
      ferramenta: string
      alvo: string
      resumo: string
      preview: PreviewAprovacao
    }

export type PedidoAprovacao = Extract<EventoStreamLuna, { tipo: 'aprovacao' }>

export interface ErroOrtografia {
  palavra: string
  sugestoes: string[]
}

export interface RequisicaoCorrecao {
  texto: string
}

export interface RespostaCorrecao {
  erros: ErroOrtografia[]
}

export type ColunaQuadro =
  | 'to_do'
  | 'in_progress'
  | 'review'
  | 'blocked'
  | 'done'

export type PrioridadeTarefa = 'baixa' | 'media' | 'alta'

export type StatusHistoria = 'pendente' | 'ativa' | 'concluida'

export interface MembroQuadro {
  usuario_id: string
  nome: string
  foto_perfil_url: string | null
}

export interface TarefaQuadro {
  id: string
  titulo: string
  descricao: string | null
  coluna: ColunaQuadro
  prioridade: PrioridadeTarefa
  prazo: string | null
  historia_id: string | null
  responsaveis: MembroQuadro[]
  criador_id: string
  pode_apagar: boolean
  criado_em: string | null
  atualizado_em: string | null
}

export interface HistoriaQuadro {
  id: string
  codigo: string
  titulo: string
  frase: string
  criterios: string
  descricao: string | null
  status: StatusHistoria
  pode_apagar: boolean
  criado_em: string | null
  atualizado_em: string | null
}

export interface RespostaTarefas {
  tarefas: TarefaQuadro[]
}
export interface RespostaMembrosQuadro {
  membros: MembroQuadro[]
}
export interface RespostaHistoriasQuadro {
  historias: HistoriaQuadro[]
}

export interface PreviewEstruturadoTarefa {
  formato: 'estruturado'
  acao: 'criar' | 'mover'
  projeto: { id: string; nome: string } | null
  titulo: string
  descricao: string
  historia: { codigo: string; titulo: string } | null
  historia_sugerida: boolean
  responsaveis: { usuario_id: string; nome: string }[]
  responsaveis_sugeridos: boolean
  prioridade: string
  prazo: string | null
  coluna_destino: string
  tarefa?: { id: string; titulo: string; coluna: string; atualizado_em: string }
  coluna_atual?: string
  snapshot: Record<string, string>
  conteudo?: never
  url?: never
  total_caracteres?: never
}

export type PreviewAprovacao =
  | {
      formato: 'markdown' | 'texto' | 'imagem'
      conteudo?: string
      url?: string
      total_caracteres?: number
    }
  | PreviewEstruturadoTarefa

export type EventoPresencaWs = {
  tipo: 'presenca'
  usuarios: {
    usuario_id: string
    nome: string
    foto_perfil_url: string | null
  }[]
}

export type EventoAtividadeWs = {
  tipo: 'atividade'
  tarefa_id: string
  acao: 'editando' | 'movendo'
  usuario_id: string
  nome: string
}

export type EventoTarefaAlteradaWs = {
  tipo: 'tarefa_alterada'
  mudanca: 'criada' | 'atualizada' | 'movida' | 'excluida'
  tarefa: TarefaQuadro
  autor_id: string
  autor_nome: string
}

export type EventoSincroniaWs = {
  tipo: 'sincronia'
  tarefas: TarefaQuadro[]
  historias: HistoriaQuadro[]
}

export type EventoQuadroWs =
  | EventoPresencaWs
  | EventoAtividadeWs
  | EventoTarefaAlteradaWs
  | EventoSincroniaWs

export interface DocumentoProjeto {
  id: string

  tipo: string
  tamanho_bytes: number

  resumo: string | null

  url: string
  criado_em: string | null

  estado: string
  autor_id: string | null
  autor_nome: string | null
}

export interface RespostaDocumentos {
  documentos: DocumentoProjeto[]
  proximo_cursor: string | null
}

export interface RespostaUploadDocumento {
  sucesso: boolean
  url: string
  tipo: string
  tamanho: number
  id: string
  url_webp?: string | null
}

export interface PesquisaResumo {
  id: string
  tema: string
  preset: string
  estado: string
  modelo: string
  modelo_planejador?: string
  modelo_executor?: string
  criado_em: string | null
}

export interface SubtopicoPlano {
  titulo: string
  justificativa: string
  consulta: string
}

export interface FontePesquisa {
  titulo: string
  url: string
}

export interface PesquisaDetalhe extends PesquisaResumo {
  plano: { angulo: string; subtopicos: SubtopicoPlano[] } | null
  artigo: string | null
  fontes: FontePesquisa[] | null
  erro: string | null
  atualizado_em: string | null
}

export interface RespostaPesquisas {
  pesquisas: PesquisaResumo[]
}

export type EventoPesquisa =
  | { tipo: 'criada'; pesquisa_id: string; estado: string }
  | { tipo: 'estado'; estado: string }
  | { tipo: 'plano'; plano: { angulo: string; subtopicos: SubtopicoPlano[] } }
  | { tipo: 'subtopico'; indice: number; total: number; titulo: string }
  | { tipo: 'fontes'; indice: number; novas: FontePesquisa[] }
  | { tipo: 'artigo_chunk'; texto: string }
  | { tipo: 'artigo_reset' }
  | { tipo: 'backoff'; espera: number; tentativa: number }
  | { tipo: 'concluido' }
  | { tipo: 'erro'; conteudo: string }
  | { tipo: 'abortado' }

export interface AvaliacaoResumo {
  id: string
  projeto_id: string
  projeto_nome: string | null
  estado: string
  rodada: number
  nota_valor: number | null
  modelo: string
  criado_em: string | null
}

export interface AvaliacaoDetalhe extends AvaliacaoResumo {
  discussao: string | null
  nota: string | null
  erro: string | null
  atualizado_em: string | null
}

export interface RespostaAvaliacoes {
  avaliacoes: AvaliacaoResumo[]
}

export interface RespostaAvaliacaoCriada {
  id: string
  estado: string
}

export type ClasseAtributo =
  | 'chave'
  | 'chave_parcial'
  | 'simples'
  | 'composto'
  | 'multivalorado'
  | 'derivado'

export interface AtributoModelo {
  id: string
  nome: string
  classe: ClasseAtributo

  pai: string | null
}

export interface EntidadeModelo {
  id: string
  nome: string
  tipo: 'forte' | 'fraca'
  x: number
  y: number
  atributos: AtributoModelo[]
}

export interface RelacionamentoModelo {
  id: string
  nome: string
  entidade_a: string
  entidade_b: string
  card_a: '1' | 'N'
  card_b: '1' | 'N'
  atributos: AtributoModelo[]
}

export interface DocumentoConceitual {
  versao: number
  entidades: EntidadeModelo[]
  relacionamentos: RelacionamentoModelo[]
}

export interface ColunaLogica {
  id: string
  nome: string
  tipo: string
  pk: boolean
  fk_tabela: string | null
  fk_coluna: string | null
  nulo: boolean
  unico: boolean
  auto_increment: boolean
}

export interface TabelaLogica {
  id: string
  nome: string
  colunas: ColunaLogica[]
}

export interface DocumentoLogico {
  versao: number
  tabelas: TabelaLogica[]
  notas: string[]
}

export type NivelModelo = 'conceitual' | 'logico'

export interface ModeloDados {
  id: string
  projeto_id: string
  criado_por: string
  nome: string
  nivel: NivelModelo
  origem_id: string | null
  conteudo: DocumentoConceitual | DocumentoLogico
  criado_em: string | null
  atualizado_em: string | null
}

export interface ItemModeloLista {
  id: string
  nome: string
  nivel: NivelModelo
  origem_id: string | null
  atualizado_em: string | null
}

export interface RespostaModelos {
  modelos: ItemModeloLista[]
}

export interface RespostaModelo {
  modelo: ModeloDados
}

export interface PerguntaMapeamento {
  chave: string
  tipo: 'escolha' | 'texto'
  pergunta: string
  opcoes?: { id: string; rotulo: string }[]
  default?: string
}

export interface RespostaPerguntasMapeamento {
  perguntas: PerguntaMapeamento[]
}

export interface PropostaModeloIA {
  sucesso: boolean
  proposto: boolean
  nome: string
  conteudo: DocumentoConceitual
}
