import { useRef, useState } from 'react'
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { FileText, Plus, Sparkles, Upload } from 'lucide-react'
import { apiChamada, apiChamadaArquivo, ApiErro } from '../../api/cliente'
import type {
  DocumentoProjeto,
  NivelPensamento,
  RespostaCatalogoLuna,
  RespostaDocumentos,
  RespostaMe,
  RespostaSucesso,
  RespostaUploadDocumento,
} from '../../api/tipos'
import { Botao } from '../../components/Botao'
import { SeletorModelo } from '../../components/SeletorModelo'
import { SeletorNivel } from '../../components/SeletorNivel'
import { NIVEL_PADRAO, resolverNivel, resolverNiveis } from '../../pages/luna/modelos'
import { ItemDocumento } from './ItemDocumento'
import {
  EXTENSOES_DOCUMENTO,
  validarArquivoDocumento,
} from './documentos.utils'
import estilos from './DocumentosProjeto.module.css'

interface DocumentosProjetoProps {
  projetoId?: string
}

interface PropostaDocumentoIA {
  proposto: boolean
  tipo: string
  titulo: string
  conteudo_markdown: string
}

export default function DocumentosProjeto({ projetoId }: DocumentosProjetoProps) {
  const queryCliente = useQueryClient()
  const entradaArquivo = useRef<HTMLInputElement>(null)
  const [erroAcao, setErroAcao] = useState('')
  const [baixandoId, setBaixandoId] = useState<string | null>(null)
  const [modeloLuna, setModeloLuna] = useState('gemini4')
  const [nivelLuna, setNivelLuna] = useState<NivelPensamento>(NIVEL_PADRAO)
  const [iaAberta, setIaAberta] = useState(false)
  const [tipo, setTipo] = useState('requisitos')
  const [pedido, setPedido] = useState('')
  const [proposta, setProposta] = useState<PropostaDocumentoIA | null>(null)
  const [gerandoIA, setGerandoIA] = useState(false)
  const [salvandoProposta, setSalvandoProposta] = useState(false)
  const base = `/api/projetos/${projetoId}/documentos`

  const catalogoLuna = useQuery({
    queryKey: ['luna-catalogo'],
    queryFn: () => apiChamada<RespostaCatalogoLuna>('/api/luna/catalogo'),
    enabled: Boolean(projetoId),
  })

  const consultaMe = useQuery({
    queryKey: ['me'],
    queryFn: () => apiChamada<RespostaMe>('/api/auth/me', { semRedirect: true }),
  })

  const documentos = useInfiniteQuery({
    queryKey: ['documentos', projetoId],
    queryFn: ({ pageParam }) => apiChamada<RespostaDocumentos>(
      `${base}/lista?limite=30${pageParam ? `&cursor=${encodeURIComponent(pageParam)}` : ''}`,
    ),
    initialPageParam: null as string | null,
    getNextPageParam: (ultima) => ultima.proximo_cursor ?? undefined,
    enabled: Boolean(projetoId),
    refetchOnWindowFocus: true,
  })

  const upload = useMutation({
    mutationFn: (arquivo: File) => {
      const formulario = new FormData()
      formulario.append('arquivo', arquivo, arquivo.name)
      return apiChamada<RespostaUploadDocumento>(`${base}/upload`, {
        metodo: 'POST',
        formulario,
      })
    },
    onSuccess: async () => {
      setErroAcao('')
      await queryCliente.invalidateQueries({ queryKey: ['documentos', projetoId] })
    },
    onError: (erro) => {
      setErroAcao(erro instanceof ApiErro ? erro.erro : 'Erro ao enviar o documento. Tente novamente.')
    },
  })

  const remocao = useMutation({
    mutationFn: (documento: DocumentoProjeto) => apiChamada<RespostaSucesso>(`${base}/${documento.id}`, {
      metodo: 'DELETE',
    }),
    onSuccess: async () => {
      setErroAcao('')
      await queryCliente.invalidateQueries({ queryKey: ['documentos', projetoId] })
    },
    onError: (erro) => {
      setErroAcao(erro instanceof ApiErro ? erro.erro : 'Erro ao remover o documento. Tente novamente.')
    },
  })

  const itens = documentos.data?.pages.flatMap((pagina) => pagina.documentos) ?? []
  const usuarioId = consultaMe.data?.usuario?.id

  function aoSelecionar(arquivo?: File) {
    if (!arquivo) return
    const erro = validarArquivoDocumento(arquivo)
    if (erro) {
      setErroAcao(erro)
    } else {
      setErroAcao('')
      upload.mutate(arquivo)
    }
    if (entradaArquivo.current) entradaArquivo.current.value = ''
  }

  async function aoBaixar(documento: DocumentoProjeto) {
    setErroAcao('')
    setBaixandoId(documento.id)
    try {
      await apiChamadaArquivo(
        `${documento.url}?download=1`,
        documento.resumo || `documento-${documento.id}`,
      )
    } catch (erro) {
      setErroAcao(erro instanceof ApiErro ? erro.erro : 'Erro ao baixar o documento. Tente novamente.')
    } finally {
      setBaixandoId(null)
    }
  }

  function aoRemover(documento: DocumentoProjeto) {
    const nome = documento.resumo || 'Documento sem nome'
    if (window.confirm(`Remover o documento "${nome}"? Esta ação não pode ser desfeita.`)) {
      remocao.mutate(documento)
    }
  }

  function gerarComLuna() {
    setIaAberta((atual) => !atual)
  }

  async function gerarProposta() {
    if (!pedido.trim()) {
      setErroAcao('Descreva o documento que a Luna deve gerar.')
      return
    }
    setErroAcao('')
    setGerandoIA(true)
    try {
      const resposta = await apiChamada<PropostaDocumentoIA>(`${base}/gerar-ia`, {
        metodo: 'POST',
        corpo: { tipo, pedido, modelo: modeloLuna, nivel: nivelLuna },
      })
      setProposta(resposta)
    } catch (erro) {
      setErroAcao(erro instanceof ApiErro ? erro.erro : 'Não foi possível gerar a proposta agora.')
    } finally {
      setGerandoIA(false)
    }
  }

  function rejeitarProposta() {
    setProposta(null)
  }

  async function aprovarProposta() {
    if (!proposta) return
    setErroAcao('')
    setSalvandoProposta(true)
    try {
      await apiChamada(`${base}/gravar-aprovado`, {
        metodo: 'POST',
        corpo: {
          titulo: proposta.titulo,
          conteudo_markdown: proposta.conteudo_markdown,
        },
      })
      setProposta(null)
      setPedido('')
      setIaAberta(false)
      await queryCliente.invalidateQueries({ queryKey: ['documentos', projetoId] })
    } catch (erro) {
      setErroAcao(erro instanceof ApiErro ? erro.erro : 'Não foi possível salvar o documento.')
    } finally {
      setSalvandoProposta(false)
    }
  }

  return (
    <section className={estilos.secao} aria-labelledby="titulo-documentos">
      <div className={estilos.cabecalho}>
        <div className={estilos.tituloGrupo}>
          <span className={estilos.iconeTitulo} aria-hidden="true"><FileText size={18} /></span>
          <div>
            <div className={estilos.tituloLinha}>
              <h3 id="titulo-documentos" className={estilos.titulo}>Documentos</h3>
              <span className={estilos.contador}>{itens.length}/30</span>
            </div>
            <p className={estilos.subtitulo}>Arquivos que orientam a equipe e a Luna.</p>
          </div>
        </div>
        <div className={estilos.ctaCluster}>
          <Botao variante="secundario" onClick={gerarComLuna} disabled={!projetoId}>
            <Sparkles size={16} aria-hidden="true" /> Gerar com a Luna
          </Botao>
          <Botao onClick={() => entradaArquivo.current?.click()} carregando={upload.isPending} disabled={!projetoId}>
            <Upload size={16} aria-hidden="true" /> Enviar documento
          </Botao>
        </div>
      </div>
      <div className={estilos.seletores} aria-label="Modelo usado pela Luna">
        <SeletorModelo
          id="modelo-documentos"
          modelo={modeloLuna}
          catalogo={catalogoLuna.data?.catalogo ?? []}
          disabled={!projetoId}
          className={estilos.entradaSeletor}
          rotuloClassName={estilos.campo}
          aoMudar={(id) => {
            setModeloLuna(id)
            const entrada = catalogoLuna.data?.catalogo.find((item) => item.id === id)
            setNivelLuna((atual) => resolverNivel(atual, resolverNiveis(entrada?.thinking_levels)))
          }}
        />
        <SeletorNivel
          id="nivel-documentos"
          nivel={nivelLuna}
          niveis={resolverNiveis(catalogoLuna.data?.catalogo.find((item) => item.id === modeloLuna)?.thinking_levels)}
          disabled={!projetoId}
          className={estilos.entradaSeletor}
          rotuloClassName={estilos.campo}
          aoMudar={setNivelLuna}
        />
      </div>
      {iaAberta ? (
        <div className={estilos.painelIa}>
          <label className={estilos.campo}>
            Tipo de documento
            <select className={estilos.entradaSeletor} value={tipo} onChange={(evento) => setTipo(evento.target.value)}>
              <option value="requisitos">Requisitos</option>
              <option value="estorias">Histórias de usuário</option>
              <option value="resumos">Resumo</option>
            </select>
          </label>
          <label className={estilos.campo}>
            Pedido para a Luna
            <textarea
              className={estilos.textoIa}
              rows={4}
              value={pedido}
              onChange={(evento) => setPedido(evento.target.value)}
              placeholder="Ex.: requisitos funcionais e não funcionais para a biblioteca"
            />
          </label>
          <div className={estilos.acoesIa}>
            <Botao variante="primario" onClick={() => void gerarProposta()} carregando={gerandoIA} disabled={!pedido.trim()}>
              <Sparkles size={15} aria-hidden="true" /> Gerar proposta
            </Botao>
          </div>
        </div>
      ) : null}
      {proposta ? (
        <div className={estilos.painelIa}>
          <label className={estilos.campo}>
            Título do documento
            <input
              className={estilos.entradaSeletor}
              value={proposta.titulo}
              onChange={(evento) => setProposta({ ...proposta, titulo: evento.target.value })}
            />
          </label>
          <label className={estilos.campo}>
            Preview — revise antes de salvar
            <textarea
              className={estilos.textoIa}
              rows={12}
              value={proposta.conteudo_markdown}
              onChange={(evento) => setProposta({ ...proposta, conteudo_markdown: evento.target.value })}
            />
          </label>
          <div className={estilos.acoesIa}>
            <Botao variante="primario" onClick={() => void aprovarProposta()} carregando={salvandoProposta}>
              Aprovar e salvar
            </Botao>
            <Botao variante="secundario" onClick={rejeitarProposta} disabled={salvandoProposta}>
              Rejeitar proposta
            </Botao>
          </div>
        </div>
      ) : null}
      <input
        ref={entradaArquivo}
        className={estilos.entrada}
        type="file"
        accept={EXTENSOES_DOCUMENTO.join(',')}
        onChange={(evento) => aoSelecionar(evento.target.files?.[0])}
        tabIndex={-1}
        aria-hidden="true"
      />
      <div className={estilos.status} aria-live="polite">
        {upload.isPending ? 'Enviando documento…' : remocao.isPending ? 'Atualizando documentos…' : ''}
      </div>
      {erroAcao ? <p className={estilos.erro} role="alert">{erroAcao}</p> : null}
      {documentos.isPending ? (
        <div className={estilos.carregando} role="status">Carregando documentos…</div>
      ) : documentos.isError ? (
        <div className={estilos.vazio} role="alert">
          <strong>Não foi possível carregar os documentos.</strong>
          <p>{documentos.error instanceof ApiErro ? documentos.error.erro : 'Verifique sua conexão e tente novamente.'}</p>
          <Botao variante="secundario" onClick={() => void documentos.refetch()}>Tentar novamente</Botao>
        </div>
      ) : itens.length === 0 ? (
        <div className={estilos.vazio}>
          <Plus size={22} aria-hidden="true" />
          <strong>Nenhum documento no projeto.</strong>
          <p>Envie arquivos do seu projeto ou peça à Luna para gerar requisitos, estórias e diagramas.</p>
        </div>
      ) : (
        <ul className={estilos.lista}>
          {itens.map((documento) => (
            <ItemDocumento
              key={documento.id}
              documento={documento}
              podeRemover={documento.autor_id === usuarioId}
              removendo={remocao.isPending && remocao.variables?.id === documento.id}
              baixando={baixandoId === documento.id}
              aoBaixar={(item) => void aoBaixar(item)}
              aoRemover={aoRemover}
            />
          ))}
        </ul>
      )}
      {documentos.hasNextPage ? (
        <Botao
          variante="secundario"
          className={estilos.mais}
          carregando={documentos.isFetchingNextPage}
          onClick={() => void documentos.fetchNextPage()}
        >
          Carregar mais
        </Botao>
      ) : null}
    </section>
  )
}
