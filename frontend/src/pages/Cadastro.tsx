import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { CircleCheck, Eye, EyeOff } from 'lucide-react'
import { apiChamada, ApiErro } from '../api/cliente'
import type { RespostaAuth } from '../api/tipos'
import { Botao } from '../components/Botao'
import { Campo } from '../components/Campo'
import { MascoteOrbit } from '../components/MascoteOrbit'

import estilosLogin from './Login.module.css'

export default function Cadastro() {
  const navegar = useNavigate()
  const [nome, setNome] = useState('')
  const [email, setEmail] = useState('')
  const [senha, setSenha] = useState('')
  const [confirmarSenha, setConfirmarSenha] = useState('')
  const [mostrarSenha, setMostrarSenha] = useState(false)
  const [erro, setErro] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [cadastrado, setCadastrado] = useState(false)
  const [mensagemSucesso, setMensagemSucesso] = useState('')
  const [reenviando, setReenviando] = useState(false)
  const [mensagemReenvio, setMensagemReenvio] = useState('')

  async function aoSubmeter(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    if (enviando) return
    setErro('')

    if (senha !== confirmarSenha) {
      setErro('As senhas não coincidem.')
      return
    }

    setEnviando(true)
    try {
      const resposta = await apiChamada<RespostaAuth>('/api/auth/cadastro', {
        metodo: 'POST',
        corpo: { nome, email, senha },
        semRedirect: true,
      })
      setMensagemSucesso(
        resposta.mensagem ??
          'Conta criada. Confirme seu email para fazer login.',
      )
      setCadastrado(true)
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
        '/api/auth/reenviar-confirmacao',
        {
          metodo: 'POST',
          corpo: { email },
          semRedirect: true,
        },
      )
      setMensagemReenvio(
        resposta.mensagem ?? 'Se o email existir e ainda não estiver confirmado, um novo link será enviado.',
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
    <div className={estilosLogin.wrapper}>

      <MascoteOrbit
        expressao="empolgado"
        frases={[
          'Novo por aqui? Cadastre-se e a gente faz história!',
          'Leva menos tempo que uma volta em órbita baixa.',
          'Bem a bordo da nave em construção!',
          'Nome, email, senha — e pronto, gravidade conquistada.',
          'É só preencher... eu espero. Sem pressa orbital.',
        ]}
      />
      <div className={`${estilosLogin.card} vidro`}>

        <div className={estilosLogin.marca}>
          <img src="/favicon.svg" alt="IF ORBIT" className={estilosLogin.marcaIcone} />
          <h1 className={estilosLogin.marcaTitulo}>Criar Conta</h1>
          <p className={estilosLogin.marcaSubtitulo}>Junte-se à comunidade IF orbit</p>
        </div>

        {cadastrado ? (
          <div className={estilosLogin.marca} role="status">
            <CircleCheck size={48} className={estilosLogin.neon} aria-hidden="true" />

            <p className={estilosLogin.marcaSubtitulo}>{mensagemSucesso}</p>

            <p className={estilosLogin.marcaSubtitulo}>
              Verifique também a pasta de spam.
            </p>
            <Botao
              type="button"
              bloqueia
              className={estilosLogin.submit}
              onClick={() => navegar('/login')}
            >
              Fazer login
            </Botao>

            <p className={estilosLogin.rodape}>
              Não recebeu o email de confirmação?{' '}
              <button
                type="button"
                className={estilosLogin.rodapeAcao}
                disabled={reenviando}
                onClick={aoReenviar}
              >
                Reenviar email
              </button>
            </p>
            {mensagemReenvio ? (
              <p className={estilosLogin.marcaSubtitulo} role="status">
                {mensagemReenvio}
              </p>
            ) : null}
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
                rotulo="Nome"
                type="text"
                placeholder="Seu nome"
                minLength={3}
                autoFocus
                required
                value={nome}
                onChange={(evento) => setNome(evento.target.value)}
              />
              <Campo
                rotulo="Email"
                type="email"
                placeholder="seu.nome@gmail.com"
                autoComplete="email"
                required
                value={email}
                onChange={(evento) => setEmail(evento.target.value)}
              />

              <div className={estilosLogin.grupoSenha}>
                <Campo
                  rotulo="Senha"
                  type={mostrarSenha ? 'text' : 'password'}
                  placeholder="Mínimo 8 caracteres"
                  minLength={8}
                  autoComplete="new-password"
                  required
                  value={senha}
                  onChange={(evento) => setSenha(evento.target.value)}
                />
                <button
                  type="button"
                  className={estilosLogin.toggleSenha}
                  aria-label={mostrarSenha ? 'Ocultar senha' : 'Mostrar senha'}
                  onClick={() => setMostrarSenha((atual) => !atual)}
                >
                  {mostrarSenha ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
              <div className={estilosLogin.grupoSenha}>
                <Campo
                  rotulo="Confirmar senha"
                  type={mostrarSenha ? 'text' : 'password'}
                  placeholder="Repita a senha"
                  minLength={8}
                  autoComplete="new-password"
                  required
                  value={confirmarSenha}
                  onChange={(evento) => setConfirmarSenha(evento.target.value)}
                />
              </div>
              <Botao
                type="submit"
                bloqueia
                carregando={enviando}
                className={estilosLogin.submit}
              >
                Criar Conta
              </Botao>
            </form>

            <p className={estilosLogin.rodape}>
              Já tem uma conta?{' '}
              <Link to="/login" className={estilosLogin.rodapeAcao}>
                Faça login
              </Link>
            </p>
          </>
        )}
      </div>
    </div>
  )
}
