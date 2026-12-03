import { useRef, useState } from 'react'
import type { LucideIcon } from 'lucide-react'
import {
  Database,
  FileText,
  ListChecks,
  LogOut,
  Menu,
  NotebookPen,
  Search,
  ShieldCheck,
  X,
} from 'lucide-react'
import { NavLink, useNavigate } from 'react-router'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { apiChamada } from '../api/cliente'
import type { RespostaChats, RespostaMe } from '../api/tipos'
import { useIrParaSecaoProjeto } from '../hooks/useIrParaSecaoProjeto'
import { Sino } from './Sino'
import { useLiquidGlass } from './liquidGlass/useLiquidGlass'
import { LINKS_PRINCIPAIS, LINKS_SECUNDARIOS } from './navbarLinks'
import type { LinkNavbar } from './navbarLinks'
import estilos from './Navbar.module.css'
import estilosChats from '../pages/Chats.module.css'

export interface SecaoFutura {
  nome: string
  icone: LucideIcon
}

export const SECOES_FUTURAS: SecaoFutura[] = []

export function Navbar() {
  const navegar = useNavigate()
  const queryCliente = useQueryClient()
  const [menuAberto, setMenuAberto] = useState(false)
  const [saindo, setSaindo] = useState(false)
  const navbarRef = useRef<HTMLElement>(null)
  useLiquidGlass(navbarRef, '[data-liquid-glass="navbar"]')

  const irParaSecaoProjeto = useIrParaSecaoProjeto()

  const { data } = useQuery({
    queryKey: ['me'],
    queryFn: () => apiChamada<RespostaMe>('/api/auth/me', { semRedirect: true }),
  })
  const usuario = data?.usuario

  const { data: dadosChats } = useQuery({
    queryKey: ['chats'],
    queryFn: () => apiChamada<RespostaChats>('/api/chats', { semRedirect: true }),
    enabled: usuario !== undefined,
  })
  const naoLidasChats = (dadosChats?.conversas ?? []).reduce(
    (total, conversa) => total + (conversa.nao_lidas ?? 0),
    0,
  )
  const rotuloChats =
    naoLidasChats === 0 ? null : naoLidasChats > 99 ? '99+' : String(naoLidasChats)

  async function sair() {
    if (saindo) return
    setSaindo(true)
    try {
      await apiChamada('/api/auth/logout', { metodo: 'POST', semRedirect: true })
    } catch (erro) {
      console.error('Falha ao encerrar a sessão:', erro)
    } finally {
      queryCliente.clear()
      navegar('/login')
    }
  }

  function renderLink({ destino, rotulo, Icone, ariaLabel }: LinkNavbar) {
    return (
      <li key={destino}>
        <NavLink
          to={destino}
          aria-label={ariaLabel ?? rotulo}
          className={({ isActive }) =>
            isActive ? `${estilos.link} ${estilos.ativo}` : estilos.link
          }
          onClick={() => setMenuAberto(false)}
        >
          <Icone size={16} className={estilos.icone} />
          {rotulo}
          {destino === '/chats' && rotuloChats ? (
            <span className={estilosChats.badgeNav} aria-hidden="true">
              {rotuloChats}
            </span>
          ) : null}
        </NavLink>
      </li>
    )
  }

  const secoesProjeto = [
    { id: 'tarefas', rotulo: 'Tarefas Orbit', Icone: ListChecks },
    { id: 'diario', rotulo: 'Diário de Bordo', Icone: NotebookPen },
    { id: 'documentos', rotulo: 'Documentos', Icone: FileText },
    { id: 'modelagem', rotulo: 'Modelagem', Icone: Database },
  ] as const

  return (
    <nav ref={navbarRef} className={estilos.navbar} data-liquid-glass="navbar">
      <div className={estilos.interna} data-liquid-content="navbar">
        <NavLink to="/" className={estilos.logo}>
          <img src="/favicon.svg" alt="IF Orbit" className={estilos.logoIcone} />
          <span className={estilos.logoTexto}>
            IF <span className={estilos.neon}>ORBIT</span>
          </span>
        </NavLink>

        <ul className={estilos.linksPrincipais}>
          {LINKS_PRINCIPAIS.map(renderLink)}
        </ul>

        <button
          type="button"
          className={estilos.hamburger}
          aria-label={menuAberto ? 'Fechar menu' : 'Abrir menu'}
          aria-expanded={menuAberto}
          aria-controls="menu-navegacao"
          onClick={() => setMenuAberto((atual) => !atual)}
        >
          {menuAberto ? <X size={22} /> : <Menu size={22} />}
        </button>

        <div className={estilos.direita}>
          <NavLink
            to="/busca"
            aria-label="Buscar projetos"
            className={({ isActive }) =>
              isActive ? `${estilos.iconeNav} ${estilos.iconeNavAtivo}` : estilos.iconeNav
            }
          >
            <Search size={20} aria-hidden="true" />
          </NavLink>
          <Sino />
          {usuario ? (
            <NavLink to="/perfil" className={estilos.usuario} aria-label="Meu Perfil">
              {usuario.foto_perfil_url ? (
                <img src={usuario.foto_perfil_url} alt="" className={estilos.avatar} />
              ) : (
                <span className={estilos.avatar} aria-hidden="true">
                  {usuario.nome.charAt(0).toUpperCase()}
                </span>
              )}
              <span className={estilos.nome}>{usuario.nome}</span>
            </NavLink>
          ) : null}
          <button
            type="button"
            className={estilos.sair}
            onClick={sair}
            disabled={saindo}
            aria-busy={saindo || undefined}
            aria-label="Sair"
          >
            <LogOut size={16} />
            <span className={estilos.sairTexto}>Sair</span>
          </button>
        </div>
      </div>

      {menuAberto ? (
        <div id="menu-navegacao" className={estilos.menuCompleto}>
          <ul className={estilos.linksPrincipaisMobile}>
            {LINKS_PRINCIPAIS.map(renderLink)}
          </ul>
          <ul className={estilos.linksSecundarios}>
            {LINKS_SECUNDARIOS.map(renderLink)}
            {usuario?.role === 'admin' ? (
              <li>
                <NavLink
                  to="/admin"
                  aria-label="Painel Admin"
                  className={({ isActive }) =>
                    isActive ? `${estilos.link} ${estilos.ativo}` : estilos.link
                  }
                  onClick={() => setMenuAberto(false)}
                >
                  <ShieldCheck size={16} className={estilos.icone} />
                  Painel Admin
                </NavLink>
              </li>
            ) : null}
            {secoesProjeto.map(({ id, rotulo, Icone }) => (
              <li key={id}>
                <button
                  type="button"
                  className={`${estilos.link} ${estilos.botaoSecao}`}
                  aria-label={`${rotulo} — abrir no projeto`}
                  onClick={() => {
                    setMenuAberto(false)
                    void irParaSecaoProjeto(id)
                  }}
                >
                  <Icone size={16} className={estilos.icone} />
                  {rotulo}
                </button>
              </li>
            ))}
            {SECOES_FUTURAS.map((secao) => {
              const Icone = secao.icone
              return (
                <li key={secao.nome}>
                  <span className={estilos.itemBreve} aria-disabled="true">
                    <Icone size={16} className={estilos.icone} />
                    {secao.nome}
                    <span className={estilos.emBreve}>em breve</span>
                  </span>
                </li>
              )
            })}
          </ul>
        </div>
      ) : null}
    </nav>
  )
}
