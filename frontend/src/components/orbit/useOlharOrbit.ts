import { useEffect, useState } from 'react'
import type { RefObject } from 'react'

function setOlhar(elemento: HTMLDivElement, x: number, y: number) {
  elemento.style.setProperty('--orbit-pupila-x', `${x}px`)
  elemento.style.setProperty('--orbit-pupila-y', `${y}px`)
}

export function useOlharOrbit(
  referencia: RefObject<HTMLDivElement | null>,
  movimentoReduzido: boolean,
) {
  const [olharAtivo, setOlharAtivo] = useState(false)

  useEffect(() => {
    const elemento = referencia.current
    if (movimentoReduzido || window.matchMedia('(pointer: coarse)').matches) {
      elemento?.style.removeProperty('--orbit-pupila-x')
      elemento?.style.removeProperty('--orbit-pupila-y')
      return
    }
    let quadro = 0
    const aoMover = (evento: MouseEvent) => {
      if (quadro) return
      quadro = window.requestAnimationFrame(() => {
        quadro = 0
        const atual = referencia.current
        const retangulo = atual?.getBoundingClientRect()
        if (!atual || !retangulo) return
        const centroX = retangulo.left + retangulo.width / 2
        const centroY = retangulo.top + retangulo.height / 2
        const dx = evento.clientX - centroX
        const dy = evento.clientY - centroY
        const distancia = Math.hypot(dx, dy) || 1
        const intensidade = Math.min(distancia / 260, 1)
        setOlhar(
          atual,
          (dx / distancia) * intensidade * 3.6,
          (dy / distancia) * intensidade * 3.6,
        )
        setOlharAtivo(true)
      })
    }
    window.addEventListener('mousemove', aoMover, { passive: true })
    return () => {
      window.removeEventListener('mousemove', aoMover)
      if (quadro) window.cancelAnimationFrame(quadro)
      elemento?.style.removeProperty('--orbit-pupila-x')
      elemento?.style.removeProperty('--orbit-pupila-y')
    }
  }, [referencia, movimentoReduzido])

  return !movimentoReduzido && olharAtivo
}
