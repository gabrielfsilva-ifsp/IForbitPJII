import { useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { CircleCheck } from 'lucide-react'
import { apiChamada, ApiErro } from '../api/cliente'
import type { RespostaAuth } from '../api/tipos'
import { Botao } from '../components/Botao'
import { Campo } from '../components/Campo'

import estilos from './Login.module.css'

export default function RecuperarSenha() {
  const navegar = useNavigate()
  const [email, setEmail] = useState('')
  const [erro, setErro] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [enviado, setEnviado] = useState(false)
  const [mensagemSucesso, setMensagemSucesso] = useState('')
  const [reenviando, setReenviando] = useState(false)
  const [mensagemReenvio, setMensagemReenvio] = useState('')

  async function aoSubmeter(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    if (enviando) return
    setErro('')
    setEnviando(true)
    try {
      const resposta = await apiChamada<RespostaAuth>(
        '/api/auth/recuperar-senha',
        {
          metodo: 'POST',
          corpo: { email },
          semRedirect: true,
        },
      )
      setMensagemSucesso(
        resposta.mensagem ?? 'Se o email existir, você receberá um link.',
      )
      setEnviado(true)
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

  async function aoReenviar() {
    if (reenviando) return
    setReenviando(true)
    try {
      const resposta = await apiChamada<RespostaAuth>(
        '/api/auth/recuperar-senha',
        {
          metodo: 'POST',
          corpo: { email },
          semRedirect: true,
        },
      )
      setMensagemReenvio(
        resposta.mensagem ?? 'Se o email existir, você receberá um link.',
      )
    } catch (excecao) {
      if (excecao instanceof ApiErro) {
        setMensagemReenvio(excecao.erro)
      } else {
        setMensagemReenvio('Erro de conexão. Tente novamente.')
      }
    } finally {
      setReenviando(false)
    }
  }

  return (
    <div className={estilos.wrapper}>
      <div className={estilos.card}>
        {                                                                 }
        <div className={estilos.marca}>
          <img src="/favicon.svg" alt="IF ORBIT" className={estilos.marcaIcone} />
          <h1 className={estilos.marcaTitulo}>Recuperar Senha</h1>
          <p className={estilos.marcaSubtitulo}>
            Informe seu email para receber o link de redefinição.
          </p>
        </div>

        {enviado ? (
          <div className={estilos.marca} role="status">
            <CircleCheck size={48} className={estilos.neon} aria-hidden="true" />
            {                                                      }
            <p className={estilos.marcaSubtitulo}>{mensagemSucesso}</p>
            {                                                            }
            <p className={estilos.marcaSubtitulo}>
              Verifique também a pasta de spam.
            </p>
            {                                                          }
            <p className={estilos.rodape}>
              Não recebeu o email?{' '}
              <button
                type="button"
                className={estilos.rodapeAcao}
                disabled={reenviando}
                onClick={aoReenviar}
              >
                Reenviar link
              </button>
            </p>
            {mensagemReenvio ? (
              <p className={estilos.marcaSubtitulo} role="status">
                {mensagemReenvio}
              </p>
            ) : null}
            <Botao
              type="button"
              bloqueia
              className={estilos.submit}
              onClick={() => navegar('/login')}
            >
              Voltar ao login
            </Botao>
          </div>
        ) : (
          <>
            {                                                                   }
            {erro ? (
              <div className={estilos.erro} role="alert">
                {erro}
              </div>
            ) : null}

            <form className={estilos.form} onSubmit={aoSubmeter}>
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
              <Botao
                type="submit"
                bloqueia
                carregando={enviando}
                className={estilos.submit}
              >
                Enviar link
              </Botao>
            </form>
          </>
        )}
      </div>
    </div>
  )
}
