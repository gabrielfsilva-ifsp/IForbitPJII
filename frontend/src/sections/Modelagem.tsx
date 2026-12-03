import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useParams } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { Botao } from '../components/Botao'
import { SeletorModelo } from '../components/SeletorModelo'
import { SeletorNivel } from '../components/SeletorNivel'
import { NIVEL_PADRAO, resolverNivel, resolverNiveis } from '../pages/luna/modelos'
import { apiChamada, ApiErro } from '../api/cliente'
import type {
  DocumentoConceitual,
  ItemModeloLista,
  ModeloDados,
  NivelPensamento,
  PropostaModeloIA,
  RespostaCatalogoLuna,
  RespostaModelo,
  RespostaModelos,
} from '../api/tipos'
import { Database, FileDown, Plus, Save, Sparkles, Trash2, Wand2 } from 'lucide-react'
import EditorConceitual from './modelagem/EditorConceitual'
import { criarFilaAutosave } from './modelagem/autosave'
import AssistenteMapeamento from './modelagem/AssistenteMapeamento'
import VisaoLogica from './modelagem/VisaoLogica'
import estilosPai from './Modelagem.module.css'
import estilos from './modelagem/modelagem.module.css'

const DIAGRAMA_VAZIO: DocumentoConceitual = {
  versao: 1,
  entidades: [],
  relacionamentos: [],
}

export default function Modelagem() {
  const { id: projetoId } = useParams<{ id: string }>()

  const [modelos, setModelos] = useState<ItemModeloLista[]>([])
  const [carregando, setCarregando] = useState(true)
  const [erroLista, setErroLista] = useState<string | null>(null)

  const [modeloAtivo, setModeloAtivo] = useState<ModeloDados | null>(null)
  const [documento, setDocumento] = useState<DocumentoConceitual | null>(null)
  const [salvando, setSalvando] = useState(false)
  const [erroAcao, setErroAcao] = useState<string | null>(null)
  const [sucesso, setSucesso] = useState<string | null>(null)

  const [assistenteAberto, setAssistenteAberto] = useState(false)
  const [iaAberta, setIaAberta] = useState(false)
  const [pedidoIA, setPedidoIA] = useState('')
  const [gerandoIA, setGerandoIA] = useState(false)
  const [propostaIA, setPropostaIA] = useState<PropostaModeloIA | null>(null)
  const [modeloIA, setModeloIA] = useState('gemini4')
  const [nivelIA, setNivelIA] = useState<NivelPensamento>(NIVEL_PADRAO)

  const [nomeNovo, setNomeNovo] = useState('')

  const catalogoIA = useQuery({
    queryKey: ['luna-catalogo'],
    queryFn: () => apiChamada<RespostaCatalogoLuna>('/api/luna/catalogo'),
  })
  const referenciaNome = useRef<HTMLInputElement | null>(null)
  const [criando, setCriando] = useState(false)
  const documentoRef = useRef<DocumentoConceitual | null>(null)
  const modeloAtivoRef = useRef<ModeloDados | null>(null)
  const salvarDocumentoRef = useRef<
    (documento: DocumentoConceitual, automatico?: boolean) => Promise<void>
  >(async () => {})
  const filaAutosave = useMemo(
    () => criarFilaAutosave<DocumentoConceitual>(async (documentoSalvar) => {
      await salvarDocumentoRef.current(documentoSalvar, true)
    }),
    [],
  )

  useEffect(() => { documentoRef.current = documento }, [documento])
  useEffect(() => { modeloAtivoRef.current = modeloAtivo }, [modeloAtivo])
  useEffect(() => () => filaAutosave.cancelar(), [filaAutosave])

  const refetchar = useCallback(async () => {
    if (!projetoId) return
    try {
      const resposta = await apiChamada<RespostaModelos>(
        `/api/projetos/${projetoId}/modelagem`,
        { semRedirect: true },
      )
      setModelos(resposta.modelos ?? [])
      setErroLista(null)
    } catch (e) {
      if (e instanceof ApiErro && e.status === 401) return
      setErroLista(
        e instanceof ApiErro
          ? e.erro
          : 'Falha ao carregar os modelos. Tente novamente.',
      )
    } finally {
      setCarregando(false)
    }
  }, [projetoId])

  useEffect(() => {
    if (!projetoId) return
    void refetchar()
  }, [projetoId, refetchar])

  const abrir = useCallback(
    async (modeloId: string) => {
      if (!projetoId) return
      filaAutosave.cancelar()
      setErroAcao(null)
      setSucesso(null)
      setAssistenteAberto(false)
      setPropostaIA(null)
      try {
        const resposta = await apiChamada<RespostaModelo>(
          `/api/projetos/${projetoId}/modelagem/${modeloId}`,
          { semRedirect: true },
        )
        setModeloAtivo(resposta.modelo)
        setDocumento(
          resposta.modelo.nivel === 'conceitual'
            ? (resposta.modelo.conteudo as DocumentoConceitual)
            : null,
        )
      } catch (e) {
        setErroAcao(
          e instanceof ApiErro ? e.erro : 'Falha ao abrir o modelo.',
        )
      }
    },
    [projetoId, filaAutosave],
  )

  const salvarDocumento = useCallback(async (
    documentoSalvar: DocumentoConceitual,
    automatico = false,
  ) => {
    const modeloAtual = modeloAtivoRef.current
    if (!projetoId || !modeloAtual || modeloAtual.nivel !== 'conceitual') return
    setSalvando(true)
    setErroAcao(null)
    setSucesso(null)
    try {
      const resposta = await apiChamada<RespostaModelo>(
        `/api/projetos/${projetoId}/modelagem/${modeloAtual.id}`,
        {
          metodo: 'PUT',
          corpo: {
            nome: modeloAtual.nome,
            conteudo: documentoSalvar,
            atualizado_em: modeloAtual.atualizado_em,
          },
          semRedirect: true,
        },
      )
      setModeloAtivo(resposta.modelo)
      if (documentoRef.current === documentoSalvar) {
        setDocumento(resposta.modelo.conteudo as DocumentoConceitual)
      }
      setSucesso(automatico ? 'Alterações salvas automaticamente.' : 'Modelo salvo.')
      await refetchar()
    } catch (e) {
      if (e instanceof ApiErro) {
        setErroAcao(
          e.status === 409
            ? `${e.erro} Recarregue o modelo para continuar. Seu rascunho local foi preservado.`
            : e.erro,
        )
      } else {
        setErroAcao('Falha ao salvar. Tente novamente.')
      }
    } finally {
      setSalvando(false)
    }
  }, [projetoId, refetchar])

  useEffect(() => {
    salvarDocumentoRef.current = salvarDocumento
  }, [salvarDocumento])

  function aoMudarDocumento(novoDocumento: DocumentoConceitual) {
    documentoRef.current = novoDocumento
    setDocumento(novoDocumento)
    filaAutosave.agendar(novoDocumento)
  }

  const salvar = async () => {
    filaAutosave.cancelar()
    const documentoAtual = documentoRef.current
    if (!documentoAtual) return
    await salvarDocumento(documentoAtual)
  }

  const criar = async () => {
    if (!projetoId) return
    const nome = nomeNovo.trim()
    if (!nome) {
      setErroAcao('Dê um nome ao modelo (ex.: "Banco da livraria").')
      return
    }
    setCriando(true)
    setErroAcao(null)
    try {
      const resposta = await apiChamada<RespostaModelo>(
        `/api/projetos/${projetoId}/modelagem`,
        {
          metodo: 'POST',
          corpo: { nome, conteudo: DIAGRAMA_VAZIO },
          semRedirect: true,
        },
      )
      setNomeNovo('')
      await refetchar()
      await abrir(resposta.modelo.id)
    } catch (e) {
      setErroAcao(e instanceof ApiErro ? e.erro : 'Falha ao criar o modelo.')
    } finally {
      setCriando(false)
    }
  }

  const apagar = async () => {
    if (!projetoId || !modeloAtivo) return
    if (!window.confirm(`Apagar o modelo "${modeloAtivo.nome}"?`)) return
    setErroAcao(null)
    try {
      await apiChamada(
        `/api/projetos/${projetoId}/modelagem/${modeloAtivo.id}`,
        { metodo: 'DELETE', semRedirect: true },
      )
      setModeloAtivo(null)
      setDocumento(null)
      setSucesso('Modelo apagado.')
      await refetchar()
    } catch (e) {
      setErroAcao(e instanceof ApiErro ? e.erro : 'Falha ao apagar o modelo.')
    }
  }

  const gerarPropostaIA = async () => {
    if (!projetoId) return
    setGerandoIA(true)
    setErroAcao(null)
    setPropostaIA(null)
    try {
      const resposta = await apiChamada<PropostaModeloIA>(
        `/api/projetos/${projetoId}/modelagem/gerar-ia`,
        {
          metodo: 'POST',
          corpo: { pedido: pedidoIA, modelo: modeloIA, nivel: nivelIA },
          semRedirect: true,
        },
      )
      setPropostaIA(resposta)
    } catch (e) {
      if (e instanceof ApiErro) {
        setErroAcao(
          e.status === 429 ? `${e.erro} Tente amanhã.` : e.erro,
        )
      } else {
        setErroAcao('A Luna não conseguiu gerar o modelo agora. Tente novamente.')
      }
    } finally {
      setGerandoIA(false)
    }
  }

  const criarDaProposta = async () => {
    if (!projetoId || !propostaIA) return
    setCriando(true)
    try {
      const resposta = await apiChamada<RespostaModelo>(
        `/api/projetos/${projetoId}/modelagem`,
        {
          metodo: 'POST',
          corpo: { nome: propostaIA.nome, conteudo: propostaIA.conteudo },
          semRedirect: true,
        },
      )
      setPropostaIA(null)
      setIaAberta(false)
      setPedidoIA('')
      await refetchar()
      await abrir(resposta.modelo.id)
      setSucesso('Modelo criado a partir da proposta da Luna.')
    } catch (e) {
      setErroAcao(e instanceof ApiErro ? e.erro : 'Falha ao criar o modelo.')
    } finally {
      setCriando(false)
    }
  }

  if (!projetoId) {
    return (
      <p className={estilosPai.avisoErro}>
        Abra esta seção a partir de um projeto.
      </p>
    )
  }

  if (carregando) {
    return (
      <div className={estilosPai.conteudoCentro}>
        <p className={estilosPai.avisoNeutro}>Carregando…</p>
      </div>
    )
  }

  if (erroLista && modelos.length === 0) {
    return (
      <div className={estilosPai.conteudoCentro}>
        <p className={estilosPai.avisoErro}>{erroLista}</p>
        <Botao variante="secundario" onClick={() => void refetchar()}>
          Tentar novamente
        </Botao>
      </div>
    )
  }

  return (
    <div className={estilosPai.secao}>
      <div className={estilosPai.cabecalho}>
        <div className={estilosPai.tituloGrupo}>
          <Database size={18} className={estilosPai.iconeTitulo} aria-hidden="true" />
          <h2 className={estilosPai.tituloSecao}>Modelagem</h2>
        </div>
        <div className={estilosPai.ctaCluster}>
          <Botao variante="secundario" onClick={() => setIaAberta(!iaAberta)}>
            <Sparkles size={16} aria-hidden="true" /> Gerar com a Luna
          </Botao>
          {modeloAtivo && modeloAtivo.nivel === 'conceitual' && (
            <>
              <Botao
                variante="secundario"
                carregando={salvando}
                onClick={() => void salvar()}
              >
                <Save size={16} aria-hidden="true" /> Salvar
              </Botao>
              <Botao
                variante="secundario"
                onClick={() => setAssistenteAberto(!assistenteAberto)}
              >
                <Wand2 size={16} aria-hidden="true" /> Mapear
              </Botao>
            </>
          )}
          {modeloAtivo && modeloAtivo.nivel === 'logico' && (
            <span className={estilosPai.tagNivelLogico}>
              <FileDown size={14} aria-hidden="true" /> lógico — baixe o SQL
              abaixo
            </span>
          )}
          <Botao
            variante="primario"
            onClick={() => referenciaNome.current?.focus()}
          >
            <Plus size={16} aria-hidden="true" /> Novo modelo
          </Botao>
          {modeloAtivo && (
            <Botao variante="perigo" onClick={() => void apagar()}>
              <Trash2 size={16} aria-hidden="true" /> Apagar
            </Botao>
          )}
        </div>
      </div>

      {(erroAcao || sucesso) && (
        <p
          className={erroAcao ? estilosPai.avisoErro : estilosPai.avisoSucesso}
          role="status"
        >
          {erroAcao ?? sucesso}
          {erroAcao?.includes('Recarregue') && modeloAtivo && (
            <button
              type="button"
              className={estilosPai.linkAcao}
              onClick={() => void abrir(modeloAtivo.id)}
            >
              Recarregar modelo vigente
            </button>
          )}
        </p>
      )}

      <div className={estilosPai.faixaModelos}>
        {modelos.map((item) => (
          <button
            key={item.id}
            type="button"
            className={[
              estilosPai.chipModelo,
              modeloAtivo?.id === item.id ? estilosPai.chipAtivo : '',
            ]
              .filter(Boolean)
              .join(' ')}
            onClick={() => void abrir(item.id)}
            aria-label={`Abrir modelo ${item.nome} (${item.nivel})`}
          >
            {item.nome}
            <em className={estilosPai.tagNivel}>{item.nivel}</em>
          </button>
        ))}
        {modelos.length === 0 && (
          <p className={estilosPai.avisoNeutro}>
            Nenhum modelo ainda — crie o primeiro diagrama ER do projeto.
          </p>
        )}
      </div>

      <div className={estilosPai.formNovoCompacto}>
        <input
          ref={referenciaNome}
          className={estilos.campoTexto}
          placeholder="Nome do novo modelo…"
          value={nomeNovo}
          aria-label="Nome do novo modelo"
          onChange={(e) => setNomeNovo(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') void criar()
          }}
        />
        <Botao
          variante="primario"
          carregando={criando}
          disabled={!nomeNovo.trim()}
          onClick={() => void criar()}
        >
          <Plus size={14} aria-hidden="true" /> Criar conceitual
        </Botao>
      </div>

      {iaAberta && (
        <div className={estilos.assistente}>
          <div className={estilos.assistenteCabeca}>
            <Sparkles
              size={18}
              className={estilos.iconeTitulo}
              aria-hidden="true"
            />
            <h4 className={estilos.painelTitulo}>
              Luna gera a proposta — você aprova antes de criar (PERM-01)
            </h4>
          </div>
          <label className={estilos.campo}>
            O que o modelo deve cobrir? (a Luna também lê a descrição do
            projeto)
            <textarea
              className={estilos.campoTexto}
              rows={3}
              maxLength={600}
              value={pedidoIA}
              aria-label="Pedido de geração do modelo para a Luna"
              placeholder="Ex.: cadastro de alunos, cursos e matrículas com notas"
              onChange={(e) => setPedidoIA(e.target.value)}
            />
          </label>
          <SeletorModelo
            id="modelo-modelagem-ia"
            modelo={modeloIA}
            catalogo={catalogoIA.data?.catalogo ?? []}
            className={estilos.campoTexto}
            rotuloClassName={estilos.campo}
            aoMudar={(id) => {
              setModeloIA(id)
              const entrada = catalogoIA.data?.catalogo.find((item) => item.id === id)
              setNivelIA((atual) => resolverNivel(atual, resolverNiveis(entrada?.thinking_levels)))
            }}
          />
          <SeletorNivel
            id="nivel-modelagem-ia"
            nivel={nivelIA}
            niveis={resolverNiveis(catalogoIA.data?.catalogo.find((item) => item.id === modeloIA)?.thinking_levels)}
            className={estilos.campoTexto}
            rotuloClassName={estilos.campo}
            aoMudar={setNivelIA}
          />
          {!propostaIA && (
            <div className={estilos.painelBotoes}>
              <Botao
                variante="primario"
                carregando={gerandoIA}
                disabled={!pedidoIA.trim()}
                onClick={() => void gerarPropostaIA()}
              >
                Gerar proposta
              </Botao>
            </div>
          )}
          {propostaIA && (
            <div className={estilos.proposta}>
              <p className={estilos.painelLinha}>
                <strong>{propostaIA.nome}</strong> —{' '}
                {propostaIA.conteudo.entidades.length} entidades,{' '}
                {propostaIA.conteudo.relacionamentos.length} relacionamentos.
                Confira antes de criar:
              </p>
              <div className={estilos.propostaLista}>
                {propostaIA.conteudo.entidades.map((entidade) => (
                  <p key={entidade.id} className={estilos.propostaEntidade}>
                    <strong>{entidade.nome}</strong>{' '}
                    {entidade.tipo === 'fraca' ? '(fraca)' : ''} —{' '}
                    {entidade.atributos
                      .map((a) => `${a.nome}${a.classe === 'chave' ? ' 🔑' : ''}`)
                      .join(', ')}
                  </p>
                ))}
                {propostaIA.conteudo.relacionamentos.map((rel) => (
                  <p key={rel.id} className={estilos.propostaRel}>
                    {rel.nome}: {rel.entidade_a}:{rel.card_a} —{' '}
                    {rel.entidade_b}:{rel.card_b}
                  </p>
                ))}
              </div>
              <div className={estilos.painelBotoes}>
                <Botao
                  variante="primario"
                  carregando={criando}
                  onClick={() => void criarDaProposta()}
                >
                  Criar modelo
                </Botao>
                <Botao variante="secundario" onClick={() => setPropostaIA(null)}>
                  Descartar
                </Botao>
              </div>
            </div>
          )}
        </div>
      )}

      {assistenteAberto && modeloAtivo && modeloAtivo.nivel === 'conceitual' && (
        <AssistenteMapeamento
          projetoId={projetoId}
          modeloId={modeloAtivo.id}
          onCriado={(logico) => {
            setAssistenteAberto(false)
            void (async () => {
              await refetchar()
              await abrir(logico.id)
              setSucesso(
                'Modelo lógico gerado — revise as tabelas e baixe o SQL.',
              )
            })()
          }}
          onCancelar={() => setAssistenteAberto(false)}
        />
      )}

      {modeloAtivo && modeloAtivo.nivel === 'conceitual' && documento && !assistenteAberto && (
        <EditorConceitual
          documento={documento}
          modeloId={modeloAtivo.id}
          onChange={aoMudarDocumento}
        />
      )}
      {modeloAtivo && modeloAtivo.nivel === 'logico' && (
        <VisaoLogica projetoId={projetoId} modelo={modeloAtivo} />
      )}

      {!modeloAtivo && modelos.length > 0 && (
        <p className={estilosPai.avisoNeutro}>
          Selecione um modelo acima para editar ou mapear.
        </p>
      )}
    </div>
  )
}
