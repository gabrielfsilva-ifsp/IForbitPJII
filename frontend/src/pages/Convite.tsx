import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Unlink } from 'lucide-react'
import { apiChamada, ApiErro } from '../api/cliente'
import type { PreviewConvite, RespostaEntrar } from '../api/tipos'
import { Botao } from '../components/Botao'

import estilosLogin from './Login.module.css'
import estilos from './Convite.module.css'

const MENSAGEM_LIMITE = 'O projeto já atingiu o limite de 10 participantes.'

const TEXTOS_INVALIDO: Record<string, { titulo: string; corpo: string }> = {
  expirado: {
    titulo: 'Este link de convite expirou.',
    corpo:
      'Links de convite valem por 7 dias. Peça um novo link ao líder do projeto.',
  },
  revogado: {
    titulo: 'Este link foi revogado pelo líder.',
    corpo: 'Peça um novo link ao líder do projeto.',
  },
  inexistente: {
    titulo: 'Convite não encontrado.',
    corpo: 'Este link não existe ou foi removido.',
  },
}

export default function Convite() {
  const { token } = useParams()
  const navegar = useNavigate()
  const queryCliente = useQueryClient()
  const [erroEntrada, setErroEntrada] = useState('')
  const [entrando, setEntrando] = useState(false)

  const consulta = useQuery({
    queryKey: ['convite', token],
    queryFn: () =>
      apiChamada<PreviewConvite>(`/api/convite/${token}`, {
        semRedirect: true,
      }),
  })

  useEffect(() => {
    if (consulta.error instanceof ApiErro && consulta.error.status === 401) {
      navegar(`/login?redirecionar=/convite/${token}`, { replace: true })
    }
  }, [consulta.error, navegar, token])

  async function aoEntrar() {
    if (entrando) return
    setErroEntrada('')
    setEntrando(true)
    try {
      const resposta = await apiChamada<RespostaEntrar>(
        `/api/convite/${token}/entrar`,
        { metodo: 'POST', semRedirect: true },
      )

      if (!('estado' in resposta)) {
        void queryCliente.invalidateQueries({ queryKey: ['projetos'] })
        navegar(`/projetos/${resposta.projeto_id}`)
        return
      }

      queryCliente.setQueryData(['convite', token], resposta)
    } catch (excecao) {
      if (excecao instanceof ApiErro) {
        if (excecao.status === 401) {
          navegar(`/login?redirecionar=/convite/${token}`, {
            replace: true,
          })
          return
        }

        setErroEntrada(
          excecao.status === 409 ? MENSAGEM_LIMITE : excecao.erro,
        )
      } else {
        setErroEntrada('Erro de conexão. Tente novamente.')
      }
    } finally {
      setEntrando(false)
    }
  }

  if (consulta.isPending) {
    return (
      <div className={estilosLogin.wrapper}>
        <div className={estilosLogin.card}>
          <p className={estilos.carregando}>Carregando…</p>
        </div>
      </div>
    )
  }

  const erro = consulta.error
  if (erro instanceof ApiErro && erro.status === 401) {
    return (
      <div className={estilosLogin.wrapper}>
        <div className={estilosLogin.card}>
          <p className={estilos.carregando}>
            Redirecionando para o login…
          </p>
        </div>
      </div>
    )
  }

  if (erro) {
    return (
      <div className={estilosLogin.wrapper}>
        <div className={estilosLogin.card}>
          <div className={estilosLogin.erro} role="alert">
            {erro instanceof ApiErro
              ? erro.erro
              : 'Erro de conexão. Tente novamente.'}
          </div>
          <Botao
            variante="secundario"
            bloqueia
            onClick={() => void consulta.refetch()}
          >
            Tentar novamente
          </Botao>
        </div>
      </div>
    )
  }

  const preview = consulta.data
  if (preview === undefined) {
    return null
  }

  if (preview.estado === 'confirmacao') {
    return (
      <div className={estilosLogin.wrapper}>
        <div className={estilosLogin.card}>
          <div className={estilos.corpo}>
            <h2 className={estilos.titulo}>{preview.titulo}</h2>
            <p className={estilos.meta}>
              Líder: <strong>{preview.lider_nome || 'Sem nome'}</strong>
            </p>
            <p className={estilos.meta}>{preview.total_membros}/10 membros</p>
            <p className={estilos.conviteTexto}>
              Você foi convidado(a) para este projeto.
            </p>
            <p className={estilos.dica}>
              Ao entrar, você passa a fazer parte da equipe e do chat do projeto.
            </p>
            {erroEntrada ? (
              <p className={estilos.erroInline} role="alert">
                {erroEntrada}
              </p>
            ) : null}
            <Botao
              type="button"
              variante="primario"
              bloqueia
              carregando={entrando}
              onClick={() => void aoEntrar()}
            >
              Entrar no projeto
            </Botao>
          </div>
        </div>
      </div>
    )
  }

  if (preview.estado === 'ja_membro') {
    return (
      <div className={estilosLogin.wrapper}>
        <div className={estilosLogin.card}>
          <div className={estilos.corpo}>
            <h2 className={estilos.titulo}>
              Você já é membro deste projeto
            </h2>
            <p className={estilos.dica}>
              Nada a fazer — você já participa. Abra o projeto pelo botão abaixo.
            </p>
            <Botao
              type="button"
              variante="primario"
              bloqueia
              onClick={() => navegar(`/projetos/${preview.projeto_id}`)}
            >
              Ir para o projeto
            </Botao>
          </div>
        </div>
      </div>
    )
  }

  const textos =
    TEXTOS_INVALIDO[preview.motivo] ?? TEXTOS_INVALIDO.inexistente
  return (
    <div className={estilosLogin.wrapper}>
      <div className={estilosLogin.card}>
        <div className={estilos.corpo}>
          <Unlink
            size={32}
            className={estilos.iconeInvalido}
            aria-hidden="true"
          />
          <h2 className={estilos.titulo}>{textos.titulo}</h2>
          <p className={estilos.dica}>{textos.corpo}</p>
          <Botao
            type="button"
            variante="secundario"
            bloqueia
            onClick={() => navegar('/')}
          >
            Voltar ao início
          </Botao>
        </div>
      </div>
    </div>
  )
}
