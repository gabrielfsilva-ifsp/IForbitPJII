import { useEffect, useRef, useState } from 'react'
import { NavLink } from 'react-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bell, BellOff } from 'lucide-react'
import { apiChamada, ApiErro } from '../api/cliente'
import type { RespostaContagem, RespostaNotificacoes } from '../api/tipos'
import { ItemNotificacao } from './ItemNotificacao'
import estilos from './Sino.module.css'

const LIMITE_DROPDOWN = 15

export function Sino() {
  const queryCliente = useQueryClient()
  const [aberto, setAberto] = useState(false)
  const [erroMarcarTodas, setErroMarcarTodas] = useState<string | null>(null)
  const envoltorioRef = useRef<HTMLDivElement>(null)
  const botaoRef = useRef<HTMLButtonElement>(null)

  const { data: contagem } = useQuery({
    queryKey: ['notif-contar'],
    queryFn: () =>
      apiChamada<RespostaContagem>('/api/notificacoes/contar', { semRedirect: true }),
    refetchInterval: 30_000,
  })
  const naoLidas = contagem?.contagem ?? 0
  const rotuloBadge = naoLidas === 0 ? null : naoLidas > 99 ? '99+' : String(naoLidas)

  const consultaLista = useQuery({
    queryKey: ['notif-lista'],
    queryFn: () =>
      apiChamada<RespostaNotificacoes>(
        `/api/notificacoes?limite=${LIMITE_DROPDOWN}`,
        { semRedirect: true },
      ),
    enabled: aberto,
  })

  function invalidarTudo() {
    void queryCliente.invalidateQueries({ queryKey: ['notif-contar'] })
    void queryCliente.invalidateQueries({ queryKey: ['notif-lista'] })
    void queryCliente.invalidateQueries({ queryKey: ['notif-todas'] })
  }

  const marcarLida = useMutation({
    mutationFn: (id: string) =>
      apiChamada(`/api/notificacoes/${id}/marcar-lida`, { metodo: 'POST' }),
    onSuccess: invalidarTudo,
    onError: (erro) => {
      if (erro instanceof ApiErro && erro.status === 404) {
        void consultaLista.refetch()
      }
    },
  })

  const marcarTodas = useMutation({
    mutationFn: () =>
      apiChamada('/api/notificacoes/marcar-todas-lidas', { metodo: 'POST' }),
    onSuccess: () => {
      setErroMarcarTodas(null)
      invalidarTudo()
    },
    onError: (erro) => {
      setErroMarcarTodas(
        erro instanceof ApiErro ? erro.erro : 'Erro de conexão. Tente novamente.',
      )
    },
  })

  useEffect(() => {
    if (!aberto) return
    function aoClicarFora(evento: MouseEvent) {
      if (
        envoltorioRef.current &&
        !envoltorioRef.current.contains(evento.target as Node)
      ) {
        setAberto(false)
      }
    }
    function aoPressionarTecla(evento: KeyboardEvent) {
      if (evento.key === 'Escape') {
        setAberto(false)
        botaoRef.current?.focus()
      }
    }
    document.addEventListener('mousedown', aoClicarFora)
    document.addEventListener('keydown', aoPressionarTecla)
    return () => {
      document.removeEventListener('mousedown', aoClicarFora)
      document.removeEventListener('keydown', aoPressionarTecla)
    }
  }, [aberto])

  const notificacoes = consultaLista.data?.notificacoes ?? []

  return (
    <div className={estilos.envoltorio} ref={envoltorioRef}>
      <button
        ref={botaoRef}
        type="button"
        className={estilos.botao}
        aria-label="Notificações"
        aria-haspopup="true"
        aria-expanded={aberto}
        onClick={() => setAberto((atual) => !atual)}
      >
        <Bell size={20} />
        {rotuloBadge ? <span className={estilos.badge}>{rotuloBadge}</span> : null}
      </button>

      {aberto ? (
        <div className={estilos.painel} role="dialog" aria-label="Notificações recentes">
          <header className={estilos.cabecalho}>
            <span className={estilos.cabecalhoTitulo}>Notificações</span>
            <div className={estilos.cabecalhoAcoes}>
              {naoLidas > 0 ? (
                <button
                  type="button"
                  className={estilos.acaoTexto}
                  onClick={() => marcarTodas.mutate()}
                  disabled={marcarTodas.isPending}
                >
                  Marcar todas como lidas
                </button>
              ) : null}
              <NavLink
                to="/notificacoes"
                className={estilos.acaoTexto}
                onClick={() => setAberto(false)}
              >
                Ver todas →
              </NavLink>
            </div>
          </header>

          {erroMarcarTodas ? (
            <p className={estilos.erroAcao} role="alert">
              {erroMarcarTodas}
            </p>
          ) : null}

          <div className={estilos.lista}>
            {consultaLista.isPending ? (
              <>
                <div className={estilos.esqueleto} aria-hidden="true" />
                <div className={estilos.esqueleto} aria-hidden="true" />
                <div className={estilos.esqueleto} aria-hidden="true" />
              </>
            ) : consultaLista.error ? (
              <div className={estilos.erroBloco}>
                <p className={estilos.erroTexto} role="alert">
                  {consultaLista.error instanceof ApiErro
                    ? consultaLista.error.erro
                    : 'Erro de conexão. Tente novamente.'}
                </p>
                <button
                  type="button"
                  className={estilos.acaoTexto}
                  onClick={() => void consultaLista.refetch()}
                >
                  Tentar novamente
                </button>
              </div>
            ) : notificacoes.length === 0 ? (
              <div className={estilos.vazio}>
                <BellOff size={32} aria-hidden="true" />
                <span>Nenhuma notificação recente</span>
              </div>
            ) : (
              notificacoes.map((notificacao) => (
                <ItemNotificacao
                  key={notificacao.id}
                  notificacao={notificacao}
                  variante="dropdown"
                  marcarLida={(id) => marcarLida.mutate(id)}
                />
              ))
            )}
          </div>
        </div>
      ) : null}
    </div>
  )
}
