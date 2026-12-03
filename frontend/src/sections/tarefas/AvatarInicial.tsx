import estilos from '../Tarefas.module.css'

export interface AvatarInicialProps {
  nome: string | null | undefined
  fotoUrl: string | null | undefined

  tamanho?: number

  classeExtra?: string
  titulo?: string
}

export function inicialDe(nome: string | null | undefined): string {
  if (!nome || !nome.trim()) return '?'
  const partes = nome.trim().split(/\s+/)
  const letras = partes
    .slice(0, 2)
    .map((p) => p.charAt(0).toUpperCase())
  return letras.join('') || '?'
}

export function AvatarInicial({
  nome,
  fotoUrl,
  tamanho = 20,
  classeExtra,
  titulo,
}: AvatarInicialProps) {
  if (fotoUrl) {
    return (
      <img
        src={fotoUrl}
        alt={nome ?? ''}
        title={titulo ?? nome ?? ''}
        className={[estilos.avatarBase, classeExtra].filter(Boolean).join(' ')}
        style={{ width: tamanho, height: tamanho }}
      />
    )
  }
  return (
    <span
      aria-hidden={nome ? undefined : true}
      title={titulo ?? nome ?? ''}
      className={[
        estilos.avatarBase,
        estilos.avatarInicial,
        classeExtra,
      ]
        .filter(Boolean)
        .join(' ')}
      style={{ width: tamanho, height: tamanho, fontSize: Math.max(9, tamanho * 0.42) }}
    >
      {inicialDe(nome)}
    </span>
  )
}
