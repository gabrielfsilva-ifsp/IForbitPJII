import { useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { CircleCheck } from 'lucide-react'
import { apiChamada, ApiErro } from '../api/cliente'
import type { RespostaAuth, RespostaMe } from '../api/tipos'
import { Botao } from '../components/Botao'
import { Campo } from '../components/Campo'

import estilosLogin from './Login.module.css'

export default function RedefinirSenha() {
  const [parametros] = useSearchParams()
  const navegar = useNavigate()
  const token = parametros.get('token') ?? ''
  const [senha, setSenha] = useState('')
  const [confirmarSenha, setConfirmarSenha] = useState('')
  const [erro, setErro] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [redefinida, setRedefinida] = useState(false)

  async function aoSubmeter(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    if (enviando) return
    setErro('')

    if (!token) {
      setErro('Token ausente no link.')
      return
    }

    if (senha !== confirmarSenha) {
      setErro('As senhas não coincidem.')
      return
    }

    setEnviando(true)
    try {
      await apiChamada<RespostaMe>('/api/auth/me', { semRedirect: true }).catch(
        () => null,
      )
      await apiChamada<RespostaAuth>('/api/auth/redefinir-senha', {
        metodo: 'POST',
        corpo: { token, senha },
        semRedirect: true,
      })
      setRedefinida(true)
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
    <div className={estilosLogin.wrapper}>
      <div className={estilosLogin.card}>
        {                                                }
        <div className={estilosLogin.marca}>
          <img src="/favicon.svg" alt="IF ORBIT" className={estilosLogin.marcaIcone} />
          <h1 className={estilosLogin.marcaTitulo}>
            IF <span className={estilosLogin.neon}>ORBIT</span>
          </h1>
          <p className={estilosLogin.marcaSubtitulo}>
            a comunidade onde um ajuda o Outro
          </p>
        </div>

        {redefinida ? (
          <div className={estilosLogin.marca} role="status">
            <CircleCheck size={48} className={estilosLogin.neon} aria-hidden="true" />
            {                                    }
            <p className={estilosLogin.marcaSubtitulo}>Senha redefinida. Faça login.</p>
            <Botao
              type="button"
              bloqueia
              className={estilosLogin.submit}
              onClick={() => navegar('/login')}
            >
              Fazer login
            </Botao>
          </div>
        ) : (
          <>
            {erro ? (
              <div className={estilosLogin.erro} role="alert">
                {erro}
              </div>
            ) : null}

            <form className={estilosLogin.form} onSubmit={aoSubmeter}>
              <Campo
                rotulo="Nova senha"
                type="password"
                placeholder="••••••••"
                autoComplete="new-password"
                required
                value={senha}
                onChange={(evento) => setSenha(evento.target.value)}
              />
              <Campo
                rotulo="Confirmar nova senha"
                type="password"
                placeholder="••••••••"
                autoComplete="new-password"
                required
                value={confirmarSenha}
                onChange={(evento) => setConfirmarSenha(evento.target.value)}
              />
              <Botao type="submit" bloqueia carregando={enviando} className={estilosLogin.submit}>
                Redefinir senha
              </Botao>
            </form>
          </>
        )}
      </div>
    </div>
  )
}
