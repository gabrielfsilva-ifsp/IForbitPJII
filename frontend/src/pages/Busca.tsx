import { useEffect, useState } from 'react'
import { NavLink, useNavigate } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { FileText, FolderX, Search, Telescope } from 'lucide-react'
import { apiChamada, ApiErro } from '../api/cliente'
import type { RespostaBusca } from '../api/tipos'
import { Botao } from '../components/Botao'
import { Navbar } from '../components/Navbar'
import { useDebounce } from '../hooks/useDebounce'
import estilos from './Busca.module.css'

const DELAY_BUSCA = 400

const TERMO_MINIMO = 2

export default function Busca() {
  const navegar = useNavigate()
  const [termo, setTermo] = useState('')
  const termoDebounced = useDebounce(termo, DELAY_BUSCA)
  const termoValido = termoDebounced.trim().length >= TERMO_MINIMO

  const consulta = useQuery({
    queryKey: ['busca', termoDebounced],
    queryFn: () =>
      apiChamada<RespostaBusca>(
        `/api/busca?q=${encodeURIComponent(termoDebounced)}`,
        { semRedirect: true },
      ),
    enabled: termoValido,
    placeholderData: (anterior: RespostaBusca | undefined) => anterior,
  })

  useEffect(() => {
    if (consulta.error instanceof ApiErro && consulta.error.status === 401) {
      navegar('/login', { replace: true })
    }
  }, [consulta.error, navegar])

  const erro = consulta.error
  const resultados = consulta.data?.resultados ?? []

  if (erro && !(erro instanceof ApiErro && erro.status === 401)) {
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

  if (erro instanceof ApiErro && erro.status === 401) {
    return <p className={estilos.centro}>Redirecionando para o login…</p>
  }

  return (
    <div className={estilos.pagina}>
      <Navbar />
      <main className={estilos.conteudo}>
        <h1 className={estilos.titulo}>Busca</h1>
        <p className={estilos.subtitulo}>Encontre projetos da plataforma.</p>

        <div className={estilos.campoBusca}>
          <Search size={16} className={estilos.campoBuscaIcone} aria-hidden="true" />
          <input
            type="text"
            className={estilos.campoBuscaEntrada}
            placeholder="Buscar projetos..."
            autoFocus
            value={termo}
            onChange={(evento) => setTermo(evento.target.value)}
            aria-label="Buscar projetos"
          />
        </div>

        {!termoValido ? (
          <div className={estilos.estadoVazio}>
            <Telescope size={48} className={estilos.iconePrincipal} aria-hidden="true" />
            <span>Digite pelo menos 2 caracteres para buscar.</span>
          </div>
        ) : consulta.isPending ? (
          <p className={estilos.buscando}>Buscando…</p>
        ) : resultados.length === 0 ? (
          <div className={estilos.estadoVazio}>
            <FolderX size={48} aria-hidden="true" />
            <span>Nenhum projeto encontrado para "{termoDebounced}".</span>
            <span className={estilos.dica}>Tente outro termo.</span>
          </div>
        ) : (
          <section aria-label="Projetos encontrados">
            <div className={estilos.cabecalhoResultados}>
              <h2 className={estilos.tituloSecao}>Projetos</h2>
              <span className={estilos.contagem}>· {resultados.length}</span>
            </div>
            {consulta.isFetching ? <p className={estilos.buscando}>Buscando…</p> : null}
            <div className={estilos.grade}>
              {resultados.map((projeto) => (
                <NavLink
                  key={projeto.id}
                  to={`/projetos/${projeto.id}`}
                  className={estilos.card}
                >
                  <span className={estilos.cardIcone} aria-hidden="true">
                    <FileText size={20} />
                  </span>
                  <h3 className={estilos.cardNome} title={projeto.nome}>
                    {projeto.nome}
                  </h3>
                  <div className={estilos.cardMeta}>
                    <span className={estilos.badgeCategoria}>{projeto.categoria}</span>
                    {projeto.status ? (
                      <span className={estilos.cardStatus}>{projeto.status}</span>
                    ) : null}
                  </div>
                </NavLink>
              ))}
            </div>
          </section>
        )}
      </main>
    </div>
  )
}
