import type { LucideIcon } from 'lucide-react'
import {
  Bell,
  Check,
  CheckCheck,
  FolderPlus,
  MessageSquare,
  Trash2,
  UserPlus,
  Users,
} from 'lucide-react'
import type { Notificacao } from '../api/tipos'
import estilos from './ItemNotificacao.module.css'

export type VarianteItem = 'dropdown' | 'pagina'

const FORMATADOR_HORA = new Intl.DateTimeFormat('pt-BR', {
  dateStyle: 'short',
  timeStyle: 'short',
})

interface MapaIcone {
  icone: LucideIcon
  classe: string
}

export interface ItemNotificacaoProps {
  notificacao: Notificacao
  variante?: VarianteItem

  marcarLida: (id: string) => void
}

const ICONES_POR_TIPO: Record<string, { icone: LucideIcon; classe: string }> = {
  convite_amizade: { icone: UserPlus, classe: estilos.iconeInfo },
  aceite_amizade: { icone: UserPlus, classe: estilos.iconeInfo },
  convite_projeto: { icone: FolderPlus, classe: estilos.iconeNeon },
  projeto: { icone: FolderPlus, classe: estilos.iconeNeon },
  projeto_excluido: { icone: Trash2, classe: estilos.iconePerigo },
  membro_projeto: { icone: Users, classe: estilos.iconeInfo },
  mensagem_chat: { icone: MessageSquare, classe: estilos.iconeNeon },
}

function formatarHora(iso: string | null): string {
  if (!iso) return ''
  const data = new Date(iso)
  if (Number.isNaN(data.getTime())) return ''
  return FORMATADOR_HORA.format(data)
}

export function ItemNotificacao({
  notificacao,
  variante = 'dropdown',
  marcarLida,
}: ItemNotificacaoProps) {
  const lida = notificacao.lida === true
  const titulo = notificacao.titulo || 'Notificação'
  const hora = formatarHora(notificacao.criado_em)

  const mapa: MapaIcone = ICONES_POR_TIPO[notificacao.tipo] ?? {
    icone: Bell,
    classe: estilos.iconeNeutro,
  }
  const Icone = mapa.icone

  const classesItem = [estilos.item, lida ? estilos.itemLida : estilos.itemNaoLida].join(
    ' ',
  )

  return (
    <div className={classesItem}>
      <span className={`${estilos.iconeCaixa} ${mapa.classe}`} aria-hidden="true">
        <Icone size={18} />
      </span>

      <div className={estilos.corpo}>
        <p className={estilos.titulo}>{titulo}</p>
        {notificacao.mensagem ? (
          <p
            className={
              variante === 'dropdown'
                ? `${estilos.mensagem} ${estilos.mensagemClamp}`
                : estilos.mensagem
            }
          >
            {notificacao.mensagem}
          </p>
        ) : null}
        {hora ? <span className={estilos.hora}>{hora}</span> : null}
      </div>

      <div className={estilos.acao}>
        {lida ? (
          <span className={estilos.lidaIndicador} title="Lida" aria-label="Lida">
            <CheckCheck size={16} />
          </span>
        ) : (
          <button
            type="button"
            className={estilos.botaoCheck}
            aria-label="Marcar como lida"
            title="Marcar como lida"
            onClick={() => marcarLida(notificacao.id)}
          >
            <Check size={16} />
          </button>
        )}
      </div>
    </div>
  )
}
