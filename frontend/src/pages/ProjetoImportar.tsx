import { useState } from 'react'
import type { ChangeEvent, FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertTriangle,
  ArrowLeft,
  Check,
  CircleCheck,
  FileUp,
  ShieldCheck,
} from 'lucide-react'
import { apiChamada, ApiErro } from '../api/cliente'
import type {
  RespostaImportacaoProjeto,
  RespostaProjetos,
} from '../api/tipos'
import { Botao } from '../components/Botao'
import { Navbar } from '../components/Navbar'
import estilos from './ProjetoImportar.module.css'

const CHECKS_IMPORTACAO = [
  'O arquivo .project é verificado via assinatura HMAC-SHA256.',
  'Arquivos adulterados são rejeitados automaticamente.',
  'Você se torna líder do projeto importado.',
  'Metadados do criador original são preservados no histórico.',
]

export default function ProjetoImportar() {
  const navegar = useNavigate()
  const queryCliente = useQueryClient()

  const consulta = useQuery({
    queryKey: ['projetos'],
    queryFn: () => apiChamada<RespostaProjetos>('/api/projetos'),
  })

  const [arquivo, setArquivo] = useState<File | null>(null)
  const [erro, setErro] = useState('')
  const [enviando, setEnviando] = useState(false)

  function aoSelecionarArquivo(evento: ChangeEvent<HTMLInputElement>) {
    const selecionado = evento.target.files?.[0] ?? null

    evento.target.value = ''
    setErro('')
    if (!selecionado) {
      setArquivo(null)
      return
    }

    if (!selecionado.name.endsWith('.project')) {
      setArquivo(null)
      setErro('Selecione um arquivo .project válido.')
      return
    }
    setArquivo(selecionado)
  }

  async function aoSubmeter(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    if (enviando) return
    if (arquivo === null) {
      setErro('Selecione um arquivo .project para importar.')
      return
    }
    setErro('')
    setEnviando(true)
    try {
      const formulario = new FormData()
      formulario.append('arquivo_project', arquivo)
      const resposta = await apiChamada<RespostaImportacaoProjeto>(
        '/api/projetos/importar',
        { metodo: 'POST', formulario },
      )
      void queryCliente.invalidateQueries({ queryKey: ['projetos'] })
      navegar(`/projetos/${resposta.projeto.id}`)
    } catch (excecao) {
      if (excecao instanceof ApiErro) {
        setErro(excecao.erro)
      } else {
        setErro('Erro de conexão. Tente novamente.')
      }
    } finally {
      setEnviando(false)
    }
  }

  if (consulta.isPending) {
    return (
      <div className={estilos.pagina}>
        <Navbar />
        <main className={estilos.conteudo}>
          <p className={estilos.centro}>Carregando…</p>
        </main>
      </div>
    )
  }

  const falhaCarregamento = consulta.error
  if (falhaCarregamento !== null) {
    return (
      <div className={estilos.pagina}>
        <Navbar />
        <main className={estilos.conteudo}>
          <div className={estilos.painelErro} role="alert">
            <p className={estilos.painelErroTexto}>
              {falhaCarregamento instanceof ApiErro
                ? falhaCarregamento.erro
                : 'Erro de conexão. Tente novamente.'}
            </p>
            <div className={estilos.acoes}>
              <Botao
                variante="primario"
                onClick={() => void consulta.refetch()}
              >
                Tentar novamente
              </Botao>
              <Botao
                variante="secundario"
                onClick={() => navegar('/projetos')}
              >
                Voltar aos Projetos
              </Botao>
            </div>
          </div>
        </main>
      </div>
    )
  }

  const podeCriar = consulta.data?.pode_criar ?? false

  return (
    <div className={estilos.pagina}>
      <Navbar />
      <main className={estilos.conteudo}>
        <div className={estilos.cabecalho}>
          <button
            type="button"
            className={estilos.voltar}
            onClick={() => navegar('/projetos')}
          >
            <ArrowLeft size={16} aria-hidden="true" />
            Voltar
          </button>
          <h1 className={estilos.titulo}>Importar Projeto</h1>
        </div>

        {podeCriar ? (
          <>
            {erro ? (
              <div className={estilos.painelErro} role="alert">
                <p className={estilos.painelErroTexto}>{erro}</p>
              </div>
            ) : null}

            <section className={estilos.cartaoInfo}>
              <div className={estilos.cartaoInfoCabecalho}>
                <ShieldCheck size={20} aria-hidden="true" />
                <h2 className={estilos.cartaoInfoTitulo}>
                  Importação Segura
                </h2>
              </div>
              <ul className={estilos.listaChecks}>
                {CHECKS_IMPORTACAO.map((check) => (
                  <li key={check} className={estilos.itemCheck}>
                    <Check size={16} aria-hidden="true" />
                    {check}
                  </li>
                ))}
              </ul>
            </section>

            <form className={estilos.formulario} onSubmit={aoSubmeter}>
              <div className={estilos.zonaArquivo}>
                <input
                  type="file"
                  id="arquivo_project"
                  accept=".project"
                  className={estilos.entradaArquivo}
                  onChange={aoSelecionarArquivo}
                />
                <label htmlFor="arquivo_project" className={estilos.rotuloArquivo}>
                  <span className={estilos.zonaConteudo}>
                    {arquivo === null ? (
                      <>
                        <FileUp size={32} aria-hidden="true" />
                        <span className={estilos.zonaTexto}>
                          Clique para selecionar ou arraste o arquivo
                        </span>
                      </>
                    ) : (
                      <>
                        <CircleCheck size={32} aria-hidden="true" />
                        <span className={estilos.nomeArquivo}>
                          {arquivo.name}
                        </span>
                        <span className={estilos.zonaTexto}>
                          Clique para alterar o arquivo
                        </span>
                      </>
                    )}
                  </span>
                </label>
              </div>

              <div className={estilos.acoes}>
                <Botao
                  variante="secundario"
                  type="button"
                  onClick={() => navegar('/projetos')}
                >
                  Voltar aos Projetos
                </Botao>
                <Botao
                  variante="primario"
                  type="submit"
                  carregando={enviando}
                >
                  {enviando ? 'Enviando...' : 'Importar Projeto'}
                </Botao>
              </div>
            </form>
          </>
        ) : (
          <div className={estilos.avisoLimite}>
            <AlertTriangle size={20} aria-hidden="true" />
            <p className={estilos.avisoLimiteTexto}>
              Limite de 10 projetos atingido. Não é possível importar.
            </p>
          </div>
        )}
      </main>
    </div>
  )
}
