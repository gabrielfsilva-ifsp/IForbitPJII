import { useCallback, useEffect, useRef } from 'react'
import type { EventoQuadroWs } from '../api/tipos'

export const BACKOFF_MS: number[] = [1000, 2000, 4000, 8000, 15000]

const CLOSE_CODES_GUARD: Set<number> = new Set([4400, 4401, 4403, 4404, 1000])

export function codigoTerminal(codigo: number): boolean {
  return CLOSE_CODES_GUARD.has(codigo)
}

export interface UseQuadroTempoRealCallbacks {
  aoAbrir: () => void
  aoEvento: (evento: EventoQuadroWs) => void
  aoQueda: (primeira: boolean) => void
}

export function useQuadroTempoReal(
  projetoId: string | undefined,
  callbacks: UseQuadroTempoRealCallbacks,
) {
  const callbacksRef = useRef(callbacks)
  callbacksRef.current = callbacks

  const wsRef = useRef<WebSocket | null>(null)
  const reconnectTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(
    null,
  )
  const backoffIndexRef = useRef(0)
  const primeiraConexaoRef = useRef(true)
  const conectouRef = useRef(false)

  const fechar = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current)
      reconnectTimeoutRef.current = null
    }
    if (wsRef.current) {
      try {
        wsRef.current.close(1000)
      } catch {
      }
      wsRef.current = null
    }
  }, [])

  const agendarReconexao = useCallback((primeira: boolean) => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current)
    }
    const atraso = BACKOFF_MS[Math.min(backoffIndexRef.current, BACKOFF_MS.length - 1)]
    backoffIndexRef.current = Math.min(
      backoffIndexRef.current + 1,
      BACKOFF_MS.length - 1,
    )
    reconnectTimeoutRef.current = setTimeout(() => {
      conectar()
    }, atraso)
    callbacksRef.current.aoQueda(primeira)
  }, [])

  const conectar = useCallback(() => {
    if (!projetoId) return

    const protocolo =
      window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const url = `${protocolo}//${window.location.host}/api/projetos/${projetoId}/quadro/ws`

    const ws = new WebSocket(url)
    wsRef.current = ws

    ws.onopen = () => {
      backoffIndexRef.current = 0
      conectouRef.current = true
      primeiraConexaoRef.current = false
      callbacksRef.current.aoAbrir()
    }

    ws.onmessage = (evento) => {
      try {
        const parseado = JSON.parse(evento.data) as EventoQuadroWs
        callbacksRef.current.aoEvento(parseado)
      } catch {
      }
    }

    ws.onclose = (event) => {
      const codigo = event.code

      if (codigoTerminal(codigo)) {
        wsRef.current = null
        callbacksRef.current.aoQueda(primeiraConexaoRef.current)
        return
      }

      agendarReconexao(primeiraConexaoRef.current)
    }

    ws.onerror = () => {
    }
  }, [projetoId, agendarReconexao])

  useEffect(() => {
    conectar()
    return () => {
      fechar()
    }
  }, [projetoId, conectar, fechar])

  const enviarAtividade = useCallback(
    (tarefaId: string, acao: 'editando' | 'movendo') => {
      const ws = wsRef.current
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ acao, tarefa_id: tarefaId }))
      }
    },
    [],
  )

  return { enviarAtividade }
}
