import type { ReactNode } from 'react'
import type { LucideIcon } from 'lucide-react'
import estilos from '../ProjetoDetalhe.module.css'

export function Secao({
  icone: Icone,
  titulo,
  children,
}: {
  icone: LucideIcon
  titulo: string
  children: ReactNode
}) {
  return (
    <section className={estilos.secao}>
      <h3 className={estilos.secaoTitulo}>
        <Icone size={16} aria-hidden="true" /> {titulo}
      </h3>
      {children}
    </section>
  )
}

export function CorpoSecao({ conteudo }: { conteudo: string | null }) {
  if (conteudo) {
    return <p className={estilos.secaoConteudo}>{conteudo}</p>
  }
  return <p className={estilos.secaoVazia}>O projeto ainda não definiu conteúdo para esta seção.</p>
}
