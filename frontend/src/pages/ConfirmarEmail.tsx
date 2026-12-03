import { useEffect, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { CircleCheck } from 'lucide-react'
import { apiChamada, ApiErro } from '../api/cliente'
import type { RespostaAuth, RespostaMe } from '../api/tipos'
import { Botao } from '../components/Botao'

import estilosLogin from './Login.module.css'

type Estado = 'confirmando' | 'confirmado' | 'falha'

export default function ConfirmarEmail() {
  const [parametros] = useSearchParams()
  const navegar = useNavigate()
  const token = parametros.get('token') ?? ''
  const tokenAusente = token === ''
  const [estado, setEstado] = useState<Estado>('confirmando')
  const [erro, setErro] = useState('')

  const jaIniciado = useRef(false)

  useEffect(() => {
    if (tokenAusente || jaIniciado.current) return
    jaIniciado.current = true

    async function confirmar() {
      try {
        await apiChamada<RespostaMe>('/api/auth/me', { semRedirect: true }).catch(
          () => null,
        )
        await apiChamada<RespostaAuth>('/api/auth/confirmar-email', {
          metodo: 'POST',
          corpo: { token },
          semRedirect: true,
        })
        setEstado('confirmado')
      } catch (excecao) {
        setEstado('falha')
        if (excecao instanceof ApiErro) {
          setErro(excecao.erro)
        } else {
          setErro('Erro de conexão. Tente abrir o link novamente.')
        }
      }
    }

    void confirmar()
  }, [token, tokenAusente])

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

        {estado === 'confirmando' && !tokenAusente ? (
          <p className={estilosLogin.marcaSubtitulo} role="status">
            Confirmando seu email…
          </p>
        ) : null}

        {estado === 'confirmado' ? (
          <div className={estilosLogin.marca} role="status">
            <CircleCheck size={48} className={estilosLogin.neon} aria-hidden="true" />
            {                                    }
            <p className={estilosLogin.marcaSubtitulo}>Email confirmado, faça login.</p>
            <Botao
              type="button"
              bloqueia
              className={estilosLogin.submit}
              onClick={() => navegar('/login')}
            >
              Fazer login
            </Botao>
          </div>
        ) : null}

        {tokenAusente || estado === 'falha' ? (
          <div className={estilosLogin.erro} role="alert">
            {tokenAusente ? 'Token ausente no link.' : erro}
          </div>
        ) : null}
      </div>
    </div>
  )
}
