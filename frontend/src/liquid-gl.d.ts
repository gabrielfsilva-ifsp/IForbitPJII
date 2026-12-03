declare module 'liquid-gl' {
  export interface LiquidGLInstance {
    destroy(): void
    setTint(tint: string | null): void
    setDraggable(draggable: boolean): void
  }

  export interface LiquidGLOptions {
    engine?: 'auto' | 'webgpu' | 'webgl2' | 'webgl'
    snapshot?: string
    target: string
    resolution?: number
    zIndex?: number
    content?: string | boolean
    refraction?: number
    aberration?: number
    bevelDepth?: number
    bevelWidth?: number
    frost?: number
    shadow?: boolean
    specular?: boolean
    reveal?: 'none' | 'fade'
    tilt?: boolean
    tiltFactor?: number
    tiltEase?: number
    draggable?: boolean
    interaction?: 'none' | 'fluid'
    interactionStrength?: number
    interactionRadius?: number
    interactionViscosity?: number
    magnify?: number
    tint?: string | null
    helper?: boolean
    on?: {
      init?: (instance: LiquidGLInstance) => void
    }
  }

  export default function liquidGL(options: LiquidGLOptions): LiquidGLInstance
}
