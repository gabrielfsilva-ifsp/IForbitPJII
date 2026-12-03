import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router'
import {
  Calendar,
  ClipboardCheck,
  Cpu,
  Download,
  Edit as IconeEditar,
  NotebookPen,
  Plus,
  Sparkles,
  Trash2,
} from 'lucide-react'
import { apiChamada, apiChamadaArquivo } from '../api/cliente'
import type {
  CatalogoModelo,
  NivelPensamento,
  RespostaSucesso,
} from '../api/tipos'
import { Botao } from '../components/Botao'
import { SeletorModelo } from '../components/SeletorModelo'
import { SeletorNivel } from '../components/SeletorNivel'
import { NIVEL_PADRAO, resolverNivel, resolverNiveis } from '../pages/luna/modelos'
import { Campo } from '../components/Campo'
import EditorRico from '../components/EditorRico'
import estilos from './Diario.module.css'

interface EntradaDiario {
  id: string
  projeto_id: string
  autor_id: string
  data: string
  titulo: string
  texto_html: string
  criado_em: string | null
  atualizado_em: string | null
}

interface AvaliacaoDiario {
  id: string
  modelo: string
  conteudo: string
  criado_em: string | null
}

type ModoForm = 'criar' | 'editar'

const formatarData = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short' })

export default function Diario() {
  const { id: projetoId } = useParams()
  const navegar = useNavigate()

  const [entradas, setEntradas] = useState<EntradaDiario[]>([])
  const [carregando, setCarregando] = useState(false)
  const [erroLista, setErroLista] = useState('')

  const [carregandoPDF, setCarregandoPDF] = useState(false)
  const [erroPDF, setErroPDF] = useState('')

  const [aberto, setAberto] = useState(false)
  const [modo, setModo] = useState<ModoForm>('criar')
  const [editandoId, setEditandoId] = useState<string | null>(null)
  const [titulo, setTitulo] = useState('')
  const [dataSelecionada, setDataSelecionada] = useState('')
  const [conteudo, setConteudo] = useState('')
  const [salvando, setSalvando] = useState(false)
  const [erroForm, setErroForm] = useState('')

  const [avaliacaoAberta, setAvaliacaoAberta] = useState(false)
  const [modeloSelecionado, setModeloSelecionado] = useState<string>('')
  const [nivelSelecionado, setNivelSelecionado] = useState<NivelPensamento>(NIVEL_PADRAO)
  const [catalogo, setCatalogo] = useState<CatalogoModelo[]>([])
  const [carregandoCatalogo, setCarregandoCatalogo] = useState(false)
  const [carregandoAvaliacao, setCarregandoAvaliacao] = useState(false)
  const [avaliacao, setAvaliacao] = useState<AvaliacaoDiario | null>(null)
  const [avaliacaoVisivel, setAvaliacaoVisivel] = useState(false)
  const [erroAvaliacao, setErroAvaliacao] = useState('')

  useEffect(() => {
    void listarEntradas()
  }, [projetoId])

  useEffect(() => {
    void carregarCatalogo()
  }, [])

  async function listarEntradas() {
    if (!projetoId) return
    setCarregando(true)
    setErroLista('')
    try {
      const resposta = await apiChamada<{ entradas: EntradaDiario[] }>(
        `/api/projetos/${projetoId}/diario/entradas`,
      )
      setEntradas(resposta.entradas ?? [])
    } catch {
      setErroLista('Não foi possível carregar as entradas do diário.')
    } finally {
      setCarregando(false)
    }
  }

  async function carregarCatalogo() {
    setCarregandoCatalogo(true)
    try {
      const resposta = await apiChamada<{ catalogo: CatalogoModelo[] }>(
        '/api/luna/catalogo',
        { semRedirect: true },
      )
      setCatalogo(resposta.catalogo ?? [])

      if (resposta.catalogo?.length && !modeloSelecionado) {
        setModeloSelecionado(resposta.catalogo[0].id)
      }
    } catch {
      setCatalogo([])
    } finally {
      setCarregandoCatalogo(false)
    }
  }

  function abrirCriar() {
    setModo('criar')
    setEditandoId(null)
    setTitulo('')
    setDataSelecionada(new Date().toISOString().slice(0, 10))
    setConteudo('')
    setErroForm('')
    setAberto(true)
  }

  function abrirEditar(entrada: EntradaDiario) {
    setModo('editar')
    setEditandoId(entrada.id)
    setTitulo(entrada.titulo)
    setDataSelecionada(entrada.data)
    setConteudo(entrada.texto_html)
    setErroForm('')
    setAberto(true)
  }

  function fecharFormulario() {
    setAberto(false)
    setEditandoId(null)
    setTitulo('')
    setConteudo('')
    setErroForm('')
  }

  function aoMudarConteudo(html: string) {
    setConteudo(html)
  }

  async function salvarEntrada() {
    if (!projetoId) return
    const tituloLimpo = (titulo || '').trim()
    if (!tituloLimpo) {
      setErroForm('O título da entrada não pode ficar vazio.')
      return
    }
    setSalvando(true)
    setErroForm('')
    try {
      if (modo === 'criar') {
        await apiChamada<RespostaSucesso>(
          `/api/projetos/${projetoId}/diario/entradas`,
          {
            metodo: 'POST',
            corpo: {
              data: dataSelecionada,
              titulo: tituloLimpo,
              texto_html: conteudo,
            },
          },
        )
      } else if (editandoId) {
        await apiChamada<RespostaSucesso>(
          `/api/projetos/${projetoId}/diario/entradas/${editandoId}`,
          {
            metodo: 'PUT',
            corpo: {
              data: dataSelecionada,
              titulo: tituloLimpo,
              texto_html: conteudo,
            },
          },
        )
      }
      void listarEntradas()
      fecharFormulario()
    } catch (excecao: any) {
      setErroForm(
        excecao?.erro ?? 'Erro ao salvar a entrada. Tente novamente.',
      )
    } finally {
      setSalvando(false)
    }
  }

  async function removerEntrada(entrada: EntradaDiario) {
    const nome = entrada.titulo || 'sem título'
    if (
      !window.confirm(
        `Apagar a entrada "${nome}" do diário? Esta ação não pode ser desfeita.`,
      )
    ) {
      return
    }
    if (!projetoId) return
    try {
      await apiChamada<RespostaSucesso>(
        `/api/projetos/${projetoId}/diario/entradas/${entrada.id}`,
        { metodo: 'DELETE' },
      )
      void listarEntradas()
    } catch {
      setErroLista('Erro ao remover a entrada. Tente novamente.')
    }
  }

  function pedirALuna() {
    if (!projetoId) return
    navegar('/luna', {
      state: {
        rascunho:
          'Escreva uma entrada detalhada no diário do projeto a partir deste resumo: ',
      },
    })
  }

  function abrirAvaliacao() {
    setErroAvaliacao('')
    setAvaliacaoAberta(true)
  }

  function fecharAvaliacaoStrip() {
    setAvaliacaoAberta(false)
  }

  async function executarAvaliacao() {
    if (!projetoId || !modeloSelecionado) return
    setCarregandoAvaliacao(true)
    setErroAvaliacao('')
    try {
      const resposta = await apiChamada<
        AvaliacaoDiario & { sucesso: boolean; persistido: boolean }
      >(
        `/api/projetos/${projetoId}/diario/avaliar`,
        {
          metodo: 'POST',
          corpo: { modelo: modeloSelecionado, nivel: nivelSelecionado },
        },
      )
      if (resposta.sucesso) {
        setAvaliacao({
          id: resposta.id,
          modelo: resposta.modelo,
          conteudo: resposta.conteudo,
          criado_em: resposta.criado_em ?? null,
        })
        setAvaliacaoVisivel(true)
        setAvaliacaoAberta(false)
        void listarEntradas()
      }
    } catch (excecao: any) {
      setErroAvaliacao(
        excecao?.erro ??
          'Não foi possível avaliar o diário agora. Tente novamente.',
      )
    } finally {
      setCarregandoAvaliacao(false)
    }
  }

  function fecharPainelAvaliacao() {
    setAvaliacaoVisivel(false)
  }

  async function exportarPDF() {
    if (!projetoId) return
    setCarregandoPDF(true)
    setErroPDF('')
    try {
      const nomeArquivo = `${projetoId.replaceAll('-', '_')}_diario_bordo.pdf`
      await apiChamadaArquivo(
        `/api/projetos/${projetoId}/diario/pdf`,
        nomeArquivo,
      )
    } catch (excecao: any) {
      setErroPDF(
        excecao?.erro ?? 'Erro ao baixar o arquivo. Tente novamente.',
      )
    } finally {
      setCarregandoPDF(false)
    }
  }

  return (
    <section className={estilos.secao}>
      <div className={estilos.cabecalho}>
        <div className={estilos.tituloGrupo}>
          <NotebookPen size={16} aria-hidden="true" />
          <h3 className={estilos.tituloSecao}>Diário de Bordo</h3>
        </div>
        <div className={estilos.ctaCluster}>
          <Botao
            variante="secundario"
            onClick={() => void listarEntradas()}
          >
            <Calendar size={14} aria-hidden="true" /> Recarregar
          </Botao>
          <Botao
            variante="secundario"
            onClick={() => void abrirAvaliacao()}
          >
            <ClipboardCheck size={14} aria-hidden="true" />
            Avaliar diário
          </Botao>
          <Botao
            variante="secundario"
            onClick={() => void pedirALuna()}
          >
            <Sparkles size={14} aria-hidden="true" />
            Pedir à Luna
          </Botao>
          <Botao
            variante="secundario"
            carregando={carregandoPDF}
            onClick={() => void exportarPDF()}
          >
            <Download size={14} aria-hidden="true" />
            Exportar PDF
          </Botao>
          <Botao variante="primario" onClick={() => void abrirCriar()}>
            <Plus size={14} aria-hidden="true" />
            Nova entrada
          </Botao>
        </div>
      </div>

      {erroPDF ? (
        <p className={estilos.erroInline} role="alert">
          {erroPDF}
        </p>
      ) : null}

      {erroLista ? (
        <p className={estilos.erroInline} role="alert">
          {erroLista}
        </p>
      ) : null}

      {erroAvaliacao ? (
        <p className={estilos.erroInline} role="alert">
          {erroAvaliacao}
          <button
            type="button"
            className={estilos.botaoEditar}
            onClick={() => void setErroAvaliacao('')}
          >
            Tentar novamente
          </button>
        </p>
      ) : null}

      {avaliacaoAberta && (
        <div className={estilos.avaliacaoStrip}>
          <div className={estilos.avaliacaoStripHeader}>
            <Cpu size={14} aria-hidden="true" />
            <span className={estilos.avaliacaoModeloLabel}>
              Modelo de avaliação:
            </span>
          </div>
          {carregandoCatalogo ? (
            <p className={estilos.vazio}>Carregando modelos…</p>
          ) : catalogo.length === 0 ? (
            <p className={estilos.vazio}>
              Nenhum modelo disponível no catálogo.
            </p>
          ) : (
            <>
              <SeletorModelo
                id="modelo-diario"
                modelo={modeloSelecionado}
                catalogo={catalogo}
                aoMudar={(id) => {
                  setModeloSelecionado(id)
                  const entrada = catalogo.find((item) => item.id === id)
                  setNivelSelecionado((atual) => resolverNivel(atual, resolverNiveis(entrada?.thinking_levels)))
                }}
              />
              <SeletorNivel
                id="nivel-diario"
                nivel={nivelSelecionado}
                niveis={resolverNiveis(catalogo.find((item) => item.id === modeloSelecionado)?.thinking_levels)}
                aoMudar={setNivelSelecionado}
              />
              <div className={estilos.avaliacaoCta}>
                <Botao
                  variante="primario"
                  carregando={carregandoAvaliacao}
                  disabled={carregandoAvaliacao}
                  onClick={() => void executarAvaliacao()}
                >
                  Avaliar diário
                </Botao>
              </div>
            </>
          )}
          <button
            type="button"
            className={estilos.botaoFechar}
            aria-label="Fechar strip de avaliação"
            onClick={() => void fecharAvaliacaoStrip()}
          >
            ✕
          </button>
        </div>
      )}

      {avaliacao && avaliacaoVisivel && (
        <div className={estilos.avaliacaoPanel}>
          <div className={estilos.avaliacaoPanelHeader}>
            <h4 className={estilos.avaliacaoPanelHeading}>
              Avaliação do diário
            </h4>
            <span className={estilos.avaliacaoPanelBadge}>
              {avaliacao.modelo}
            </span>
          </div>
          <span className={estilos.avaliacaoPanelData}>
            {avaliacao.criado_em
              ? formatarData.format(new Date(avaliacao.criado_em))
              : '-'}
          </span>
          <ul className={estilos.avaliacaoItens}>
            {avaliacao.conteudo
              .split('\n')
              .filter((linha) => linha.trim())
              .map((linha, idx) => (
                <li key={idx} className={estilos.avaliacaoItem}>
                  <span className={estilos.avaliacaoItemTitulo}>
                    Sugestão {idx + 1}
                  </span>
                  <p className={estilos.avaliacaoItemCorpo}>{linha}</p>
                </li>
              ))}
          </ul>
          <div className={estilos.avaliacaoAcoes}>
            <Botao
              variante="secundario"
              onClick={() => void fecharPainelAvaliacao()}
            >
              Fechar
            </Botao>
          </div>
        </div>
      )}

      {avaliacao && !avaliacaoVisivel && (
        <div className={estilos.avaliacaoCta}>
          <Botao
            variante="secundario"
            onClick={() => void setAvaliacaoVisivel(true)}
          >
            Ver avaliação
          </Botao>
        </div>
      )}

      {carregando ? (
        <p className={estilos.vazio}>Carregando…</p>
      ) : entradas.length === 0 ? (
        <div className={estilos.vazioBloco}>
          <p className={estilos.vazioTitulo}>Nenhuma entrada no diário.</p>
          <p className={estilos.vazioCorpo}>
            Registre o dia a dia do projeto: esboços, coletas, testes e
            resultados — a feira pede o registro cronológico.
          </p>
        </div>
      ) : (
        <ul className={estilos.listaEntradas}>
          {entradas.map((entrada) => (
            <li key={entrada.id} className={estilos.itemEntrada}>
              <div className={estilos.corpoEntrada}>
                <span className={estilos.badgeData}>
                  {formatarData.format(new Date(entrada.data))}
                </span>
                <h4 className={estilos.tituloEntrada}>{entrada.titulo}</h4>
                <span className={estilos.metaEntrada}>
                  por {entrada.autor_id.slice(0, 8)}
                </span>
                <div
                  className={estilos.corpoHtml}
                  dangerouslySetInnerHTML={{ __html: entrada.texto_html }}
                />
              </div>
              <div className={estilos.acoesEntrada}>
                {editandoId === entrada.id ? null : (
                  <>
                    <button
                      type="button"
                      className={estilos.botaoEditar}
                      aria-label={`Editar entrada de ${entrada.data}`}
                      onClick={() => void abrirEditar(entrada)}
                    >
                      <IconeEditar size={14} aria-hidden="true" />
                      Editar
                    </button>
                    <button
                      type="button"
                      className={estilos.botaoRemover}
                      aria-label={`Remover entrada de ${entrada.data}`}
                      onClick={() => void removerEntrada(entrada)}
                    >
                      <Trash2 size={14} aria-hidden="true" />
                      Remover
                    </button>
                  </>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}

      {aberto && (
        <div className={estilos.formulario}>
          <div className={estilos.formCabecalho}>
            <span className={estilos.formModo}>
              {modo === 'criar' ? 'Nova entrada' : 'Editar entrada'}
            </span>
            <button
              type="button"
              className={estilos.botaoFechar}
              aria-label="Fechar formulário"
              onClick={() => void fecharFormulario()}
            >
              ✕
            </button>
          </div>
          <Campo
            rotulo="Título"
            erro={erroForm || undefined}
            className={estilos.inputTitulo}
            value={titulo}
            onChange={(e) => setTitulo(e.target.value)}
            placeholder="Título da entrada"
          />
          <div className={estilos.linhaData}>
            <label className={estilos.labelData}>Data</label>
            <input
              type="date"
              className={estilos.inputData}
              value={dataSelecionada}
              onChange={(e) => setDataSelecionada(e.target.value)}
            />
          </div>
          <EditorRico
            key={editandoId ?? 'nova-entrada'}
            valorInicial={conteudo}
            placeholder="Escreva o que aconteceu hoje no projeto..."
            ariaLabel="Corpo da entrada do diário"
            aoMudarConteudo={aoMudarConteudo}
            painelVisivel
          />
          <div className={estilos.formAcoes}>
            <Botao
              variante="secundario"
              onClick={() => void fecharFormulario()}
            >
              {modo === 'criar'
                ? 'Descartar rascunho'
                : 'Descartar alterações'}
            </Botao>
            <Botao
              variante="primario"
              carregando={salvando}
              disabled={salvando}
              onClick={() => void salvarEntrada()}
            >
              Salvar entrada
            </Botao>
          </div>
        </div>
      )}
    </section>
  )
}
