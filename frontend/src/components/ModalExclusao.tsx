import { useEffect, useRef, useState } from 'react'
import type { MouseEvent as MouseEventReact } from 'react'
import { Botao } from './Botao'
import { CampoTexto } from './CampoTexto'
import estilos from './ModalExclusao.module.css'

export interface ProjetoModalExclusao {
  nome: string
  lider_nome: string
}

export interface ModalExclusaoProps {
  aberto: boolean

  projeto: ProjetoModalExclusao | null

  onConfirmar: (justificativa: string) => void

  onFechar: () => void

  confirmando?: boolean

  erro?: string | null
}
export function ModalExclusao({
  aberto,
  projeto,
  onConfirmar,
  onFechar,
  confirmando = false,
  erro = null,
}: ModalExclusaoProps) {
  const [justificativa, setJustificativa] = useState('')
  const refDialogo = useRef<HTMLDivElement | null>(null)
  const refTrigger = useRef<Element | null>(null)

  function fechar() {
    onFechar()
    if (refTrigger.current instanceof HTMLElement) {
      refTrigger.current.focus()
    }
  }

  useEffect(() => {
    if (!aberto) return
    refTrigger.current = document.activeElement
    setJustificativa('')
    refDialogo.current?.focus()
    function aoPressionarTecla(evento: KeyboardEvent) {
      if (evento.key === 'Escape') {
        fechar()
      }
    }
    document.addEventListener('keydown', aoPressionarTecla)
    return () => {
      document.removeEventListener('keydown', aoPressionarTecla)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [aberto])

  function aoClicarNoOverlay(evento: MouseEventReact<HTMLDivElement>) {
    if (evento.target === evento.currentTarget) {
      fechar()
    }
  }

  if (!aberto || !projeto) {
    return null
  }

  return (
    <div
      ref={refDialogo}
      className={estilos.envoltorio}
      role="dialog"
      aria-modal="true"
      aria-label="Excluir projeto"
      tabIndex={-1}
      onClick={aoClicarNoOverlay}
    >
      <div className={estilos.card}>
        <h2 className={estilos.titulo}>Excluir projeto</h2>
        <p className={estilos.corpo}>
          Excluir o projeto "{projeto.nome}" de {projeto.lider_nome}? Esta ação
          é irreversível. O líder será notificado dentro do app e por email.
        </p>
        <CampoTexto
          rotulo="Justificativa (obrigatória)"
          placeholder="Motivo obrigatório..."
          rows={3}
          value={justificativa}
          onChange={(evento) => setJustificativa(evento.target.value)}
        />
        {erro ? (
          <p className={estilos.erro} role="alert">
            {erro}
          </p>
        ) : null}
        <div className={estilos.acoes}>
          <Botao
            variante="perigo"

            disabled={justificativa.trim() === ''}
            carregando={confirmando}
            onClick={() => onConfirmar(justificativa)}
          >
            {confirmando ? 'Excluindo...' : 'Excluir projeto'}
          </Botao>
          <Botao variante="secundario" onClick={fechar}>
            Fechar
          </Botao>
        </div>
      </div>
    </div>
  )
}
