import {
  ClipboardCheck,
  Cpu,
  FlaskConical,
  FolderKanban,
  LayoutDashboard,
  MessageSquare,
  Sparkles,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

export interface LinkNavbar {
  destino: string
  rotulo: string
  Icone: LucideIcon
  ariaLabel?: string
}

export const LINKS_PRINCIPAIS: LinkNavbar[] = [
  { destino: '/', rotulo: 'Dashboard', Icone: LayoutDashboard },
  { destino: '/projetos', rotulo: 'Projetos', Icone: FolderKanban, ariaLabel: 'Meus Projetos' },
  { destino: '/luna', rotulo: 'Luna', Icone: Sparkles, ariaLabel: 'Luna — Assistente IA do IF ORBIT' },
  { destino: '/pesquisa', rotulo: 'Pesquisa', Icone: FlaskConical, ariaLabel: 'Pesquisa Multi-Agente' },
]

export const LINKS_SECUNDARIOS: LinkNavbar[] = [
  { destino: '/chats', rotulo: 'Chats', Icone: MessageSquare },
  { destino: '/emulador', rotulo: 'Emulador', Icone: Cpu, ariaLabel: 'Emulador ESP32' },
  { destino: '/avaliadora', rotulo: 'Avaliadora', Icone: ClipboardCheck, ariaLabel: 'IA Avaliadora' },
]
