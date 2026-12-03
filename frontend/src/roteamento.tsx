import { useEffect, useState } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router'
import { apiChamada } from './api/cliente'
import type { RespostaMe } from './api/tipos'
import Dashboard from './pages/Dashboard'
import Landing from './pages/Landing'
import ConfirmarEmail from './pages/ConfirmarEmail'
import RedefinirSenha from './pages/RedefinirSenha'
import RecuperarSenha from './pages/RecuperarSenha'
import Login from './pages/Login'
import Cadastro from './pages/Cadastro'
import Notificacoes from './pages/Notificacoes'
import Perfil from './pages/Perfil'
import Busca from './pages/Busca'
import Projetos from './pages/Projetos'
import ProjetoForm from './pages/ProjetoForm'
import ProjetoImportar from './pages/ProjetoImportar'
import ProjetoDetalhe from './pages/ProjetoDetalhe'
import Convite from './pages/Convite'
import Chats from './pages/Chats'
import ChatProjeto from './pages/ChatProjeto'
import Luna from './pages/Luna'
import Emulador from './pages/Emulador'
import Pesquisa from './pages/Pesquisa'
import Avaliadora from './pages/Avaliadora'
import Admin from './pages/Admin'
import estilos from './roteamento.module.css'

export default function Roteador() {
  const localizacao = useLocation()
  const [rodadaAnimacao, setRodadaAnimacao] = useState(0)
  useEffect(() => {
    void apiChamada<RespostaMe>('/api/auth/me', { semRedirect: true }).catch(() => {
    })
  }, [])

  useEffect(() => {
    window.scrollTo(0, 0)
    setRodadaAnimacao((atual) => atual + 1)
  }, [localizacao.pathname])

  return (
    <div
      className={`${estilos.paginaAnimada} ${
        rodadaAnimacao % 2 === 0 ? estilos.animadaA : estilos.animadaB
      }`}
    >
      <Routes>
      <Route path="/login" element={<Login />} />

      <Route path="/inicio" element={<Landing />} />

      <Route path="/confirmar-email" element={<ConfirmarEmail />} />
      <Route path="/redefinir-senha" element={<RedefinirSenha />} />

      <Route path="/recuperar-senha" element={<RecuperarSenha />} />

      <Route path="/cadastro" element={<Cadastro />} />

      <Route path="/convite/:token" element={<Convite />} />
      <Route path="/" element={<Dashboard />} />

      <Route path="/perfil" element={<Perfil />} />

      <Route path="/notificacoes" element={<Notificacoes />} />

      <Route path="/busca" element={<Busca />} />

      <Route path="/chats" element={<Chats />} />

      <Route path="/chats/:projetoId" element={<ChatProjeto />} />

      <Route path="/luna" element={<Luna />} />
      <Route path="/luna/c/:chatId" element={<Luna />} />

      <Route path="/emulador" element={<Emulador />} />
      <Route path="/pesquisa" element={<Pesquisa />} />
      <Route path="/avaliadora" element={<Avaliadora />} />

      <Route path="/admin" element={<Admin />} />

      <Route path="/projetos" element={<Projetos />} />

      <Route path="/projetos/novo" element={<ProjetoForm />} />
      <Route path="/projetos/:id/editar" element={<ProjetoForm />} />

      <Route path="/projetos/importar" element={<ProjetoImportar />} />

      <Route path="/projetos/:id" element={<ProjetoDetalhe />} />
      <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </div>
  )
}
