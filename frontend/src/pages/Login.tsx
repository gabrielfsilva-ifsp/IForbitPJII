import { useState } from 'react'
import type { FormEvent } from 'react'
import { Eye, EyeOff } from 'lucide-react'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { apiChamada, ApiErro } from '../api/cliente'
import type { RespostaAuth } from '../api/tipos'
import { Botao } from '../components/Botao'
import { Campo } from '../components/Campo'
import { MascoteOrbit } from '../components/MascoteOrbit'
import estilos from './Login.module.css'

const PARAM_REDIRECIONAR = 'redirecionar'

function destinoInterno(valor: string | null): string | null {
  if (valor === null) return null
  if (valor.startsWith('/') && !valor.startsWith('//')) return valor
  return null
}

export default function Login() {
  const navegar = useNavigate()
  const [parametros] = useSearchParams()

  const destino = destinoInterno(parametros.get(PARAM_REDIRECIONAR))
  const [email, setEmail] = useState('')
  const [senha, setSenha] = useState('')
  const [mostrarSenha, setMostrarSenha] = useState(false)
  const [erro, setErro] = useState('')
  const [enviando, setEnviando] = useState(false)

  async function aoSubmeter(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    if (enviando) return
    setErro('')
    setEnviando(true)
    try {
      await apiChamada<RespostaAuth>('/api/auth/login', {
        metodo: 'POST',
        corpo: { email, senha },
        semRedirect: true,
      })

      navegar(destino || '/', { replace: true })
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

  return (
    <div className={estilos.wrapper}>

      <MascoteOrbit
        expressao="curioso"
        frases={[
          'Ahh, de volta à base? Que bom te ver.',
          'Sessão fresquinha saindo do forno. Só entrar!',
          'Se a senha fugiu da órbita, tem “Esqueci minha senha”.',
          'Credenciais na mão? Então decole.',
          'Tô de olho no cursor... viu? Eu AVISEI que estava de olho.',
        ]}
      />
      <div className={`${estilos.card} vidro`}>

        <div className={estilos.marca}>
          <img src="/favicon.svg" alt="IF ORBIT" className={estilos.marcaIcone} />
          <h1 className={estilos.marcaTitulo}>
            IF <span className={estilos.neon}>ORBIT</span>
          </h1>
          <p className={estilos.marcaSubtitulo}>a comunidade onde um ajuda o Outro</p>
        </div>

        {erro ? (
          <div className={estilos.erro} role="alert">
            {erro}
          </div>
        ) : null}

        <form className={estilos.form} onSubmit={aoSubmeter} noValidate={false}>
          <Campo
            rotulo="Email"
            type="email"
            placeholder="seu.nome@gmail.com"
            autoComplete="email"
            autoFocus
            required
            value={email}
            onChange={(evento) => setEmail(evento.target.value)}
          />

          <div className={estilos.grupoSenha}>
            <Campo
              rotulo="Senha"
              type={mostrarSenha ? 'text' : 'password'}
              placeholder="••••••••"
              autoComplete="current-password"
              required
              value={senha}
              onChange={(evento) => setSenha(evento.target.value)}
            />
            <button
              type="button"
              className={estilos.toggleSenha}
              aria-label={mostrarSenha ? 'Ocultar senha' : 'Mostrar senha'}
              onClick={() => setMostrarSenha((atual) => !atual)}
            >
              {mostrarSenha ? <EyeOff size={18} /> : <Eye size={18} />}
            </button>
          </div>

          <p className={estilos.rodapeSenha}>
            <Link to="/recuperar-senha" className={estilos.rodapeAcao}>
              Esqueceu a senha?
            </Link>
          </p>

          <Botao type="submit" bloqueia carregando={enviando} className={estilos.submit}>
            Entrar
          </Botao>
        </form>

        <p className={estilos.rodape}>
          Não tem conta?{' '}
          <Link to="/cadastro" className={estilos.rodapeAcao}>
            Crie uma agora
          </Link>
        </p>
        <p className={estilos.rodape}>
          <Link to="/inicio" className={estilos.rodapeAcao}>
            Conhecer o IF Orbit
          </Link>
        </p>
      </div>
    </div>
  )
}
