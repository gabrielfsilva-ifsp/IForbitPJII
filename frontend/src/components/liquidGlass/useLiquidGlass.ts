import { useEffect } from 'react'
import type { RefObject } from 'react'
import type { LiquidGLInstance } from 'liquid-gl'
import { useMediaPreference } from '../../hooks/useMediaPreference'
import { snapshotSaudavel } from './guardaSnapshot'

export function useLiquidGlass(
  referencia: RefObject<HTMLElement | null>,
  target: string,
) {
  const movimentoReduzido = useMediaPreference('(prefers-reduced-motion: reduce)')
  const transparenciaReduzida = useMediaPreference('(prefers-reduced-transparency: reduce)')

  useEffect(() => {
    if (movimentoReduzido || transparenciaReduzida) return
    const elemento = referencia.current
    if (!elemento) return
    const estiloOriginal = elemento.style.cssText
    let ativo = true
    let iniciado = false
    let destruido = false
    let efeito: LiquidGLInstance | null = null
    let timeout: number | null = null
    let revelacao: number | null = null
    let verificacao: number | null = null

    function destruirRestaurar() {
      if (destruido) return
      destruido = true
      if (verificacao !== null) {
        window.clearInterval(verificacao)
        verificacao = null
      }
      if (revelacao !== null) {
        window.clearTimeout(revelacao)
        revelacao = null
      }
      try {
        efeito?.destroy()
      } catch {
        return
      } finally {
        if (elemento) elemento.style.cssText = estiloOriginal
      }
    }

    function forcarRevelacao() {
      if (!ativo || destruido || !elemento) return
      if (!iniciado) {
        destruirRestaurar()
        return
      }
      elemento.style.opacity = '1'
      elemento.style.pointerEvents = 'auto'
      const canvas = document.querySelector('canvas[data-liquid-ignore]')
      if (canvas instanceof HTMLCanvasElement) canvas.style.opacity = '1'
    }

    function camadaSaudavel(): boolean {
      return snapshotSaudavel(
        document.querySelector('[data-liquid-content="navbar"]'),
        document.querySelector('canvas[data-liquid-ignore]'),
      )
    }

    async function iniciar() {
      try {
        await document.fonts.ready
        const { default: liquidGL } = await import('liquid-gl')
        if (!ativo || !elemento) return
        timeout = window.setTimeout(() => {
          if (!iniciado) destruirRestaurar()
        }, 4000)
        revelacao = window.setTimeout(forcarRevelacao, 4000)
        efeito = liquidGL({
          engine: 'auto',
          target,
          content: false,
          snapshot: 'body',
          resolution: 1,
          zIndex: 200,
          refraction: 0.008,
          aberration: 0,
          bevelDepth: 0.06,
          bevelWidth: 0.12,
          frost: 1.2,
          shadow: true,
          specular: true,
          reveal: 'none',
          tilt: false,
          interaction: 'none',
          tint: 'rgba(8, 12, 22, 0.28)',
          on: {
            init: (instancia) => {
              iniciado = true
              efeito = instancia
              forcarRevelacao()
              if (timeout !== null) window.clearTimeout(timeout)
              verificacao = window.setInterval(() => {
                if (!ativo || destruido) return
                if (!camadaSaudavel()) destruirRestaurar()
              }, 2000)
            },
          },
        })
      } catch {
        destruirRestaurar()
      }
    }

    void iniciar()
    return () => {
      ativo = false
      if (timeout !== null) window.clearTimeout(timeout)
      if (revelacao !== null) window.clearTimeout(revelacao)
      if (verificacao !== null) window.clearInterval(verificacao)
      destruirRestaurar()
    }
  }, [referencia, target, movimentoReduzido, transparenciaReduzida])
}
