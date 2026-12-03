import estilos from '../Tarefas.module.css'
import { AvatarInicial } from './AvatarInicial'

export interface UsuarioPresenca {
  usuario_id: string
  nome: string
  foto_perfil_url: string | null
}

export function Presenca({
  usuarios,
  meuUsuarioId,
}: {
  usuarios: UsuarioPresenca[]
  meuUsuarioId?: string | null
}) {
  const unicos: UsuarioPresenca[] = []
  const vistos = new Set<string>()
  for (const u of usuarios) {
    if (!u || vistos.has(u.usuario_id)) continue
    vistos.add(u.usuario_id)
    unicos.push(u)
  }

  const ordenados = meuUsuarioId
    ? [...unicos].sort((a, b) =>
        a.usuario_id === meuUsuarioId
          ? -1
          : b.usuario_id === meuUsuarioId
            ? 1
            : 0,
      )
    : unicos

  const n = ordenados.length
  const ehSingular = n === 1
  const nomesParaAria = ordenados
    .map((u) => u.nome || 'Conectado')
    .filter(Boolean)
    .join(', ')
  const restantes = n - 4

  const avatares = ordenados.slice(0, 4).map((u) => (
    <AvatarInicial
      key={u.usuario_id}
      nome={u.nome}
      fotoUrl={u.foto_perfil_url}
      tamanho={24}
      classeExtra={estilos.avatarPresenca}
    />
  ))

  return (
    <div
      className={estilos.presenca}
      aria-label={`Conectados: ${nomesParaAria || 'só você'}`}
      title={nomesParaAria || 'Conectados'}
    >
      <span className={estilos.presencaTexto}>
        {ehSingular ? '1 conectado' : `${n} conectados`}
      </span>
      <div className={estilos.presencaStack}>
        {avatares}
        {restantes > 0 && (
          <span className={estilos.maisConectados}>+{restantes}</span>
        )}
      </div>
    </div>
  )
}
