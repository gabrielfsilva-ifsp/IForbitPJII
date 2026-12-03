import { useEffect, useRef, useState } from 'react'
import { useDraggable } from '@dnd-kit/core'
import { Ellipsis, MoveRight, Pencil, Trash2 } from 'lucide-react'
import type { ColunaQuadro, TarefaQuadro } from '../../api/tipos'
import estilos from '../Tarefas.module.css'
import { AvatarInicial } from './AvatarInicial'

export interface CartaoTarefaProps {
  tarefa: TarefaQuadro
  codigoHistoria?: string
  tituloHistoria?: string
  atividade?: { acao: 'editando' | 'movendo'; nome: string }
  destacado?: boolean
  colunas: { token: ColunaQuadro; label: string }[]
  onEditar: (tarefa: TarefaQuadro) => void
  onMoverPara: (tarefa: TarefaQuadro, coluna: ColunaQuadro) => void
  onApagar: (tarefa: TarefaQuadro) => void
}

function hojeIso(): string {
  return new Date().toISOString().slice(0, 10)
}

export function CartaoTarefa({
  tarefa,
  codigoHistoria,
  tituloHistoria,
  atividade,
  destacado,
  colunas,
  onEditar,
  onMoverPara,
  onApagar,
}: CartaoTarefaProps) {
  const { attributes, listeners, setNodeRef, isDragging } = useDraggable({
    id: tarefa.id,
  })

  const [menuAberto, setMenuAberto] = useState(false)
  const [submenuAberto, setSubmenuAberto] = useState(false)
  const refMenu = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    if (!menuAberto) return
    const fora = (e: MouseEvent) => {
      if (refMenu.current && !refMenu.current.contains(e.target as Node)) {
        setMenuAberto(false)
        setSubmenuAberto(false)
      }
    }
    const esc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setMenuAberto(false)
        setSubmenuAberto(false)
      }
    }
    document.addEventListener('mousedown', fora)
    document.addEventListener('keydown', esc)
    return () => {
      document.removeEventListener('mousedown', fora)
      document.removeEventListener('keydown', esc)
    }
  }, [menuAberto])

  const prioClasse =
    tarefa.prioridade === 'baixa'
      ? estilos.prioBaixa
      : tarefa.prioridade === 'media'
        ? estilos.prioMedia
        : estilos.prioAlta

  const prazoVencido =
    !!tarefa.prazo &&
    tarefa.prazo < hojeIso() &&
    tarefa.coluna !== 'done'

  const classes = [
    estilos.cartao,
    destacado ? estilos.cartaoDestaque : '',
    atividade ? estilos.cartaoOcupado : '',
    isDragging ? estilos.cartaoArrastando : '',
    tarefa.coluna === 'done' ? estilos.cartaoDone : '',
  ]
    .filter(Boolean)
    .join(' ')

  return (
    <div
      ref={setNodeRef}
      className={classes}
      {...listeners}
      {...attributes}
      aria-roledescription="Cartão arrastável"
    >
      <div className={estilos.cartaoCabecalho}>
        {codigoHistoria && (
          <span
            className={estilos.badgeHistoria}
            title={tituloHistoria ? `História: ${tituloHistoria}` : undefined}
          >
            {codigoHistoria}
          </span>
        )}
        <span className={`${estilos.badgePrioridade} ${prioClasse}`}>
          {tarefa.prioridade.charAt(0).toUpperCase() +
            tarefa.prioridade.slice(1)}
        </span>
        {tarefa.prazo && (
          <span
            className={
              prazoVencido
                ? `${estilos.prazo} ${estilos.prazoVencido}`
                : estilos.prazo
            }
            title={
              prazoVencido
                ? 'Prazo vencido'
                : new Date(tarefa.prazo).toLocaleDateString('pt-BR')
            }
          >
            {new Date(tarefa.prazo).toLocaleDateString('pt-BR')}
          </span>
        )}
        <div className={estilos.menuWrapper} ref={refMenu}>
          <button
            type="button"
            className={estilos.botaoMenu}
            aria-label={`Ações de ${tarefa.titulo}`}
            aria-expanded={menuAberto}
            onPointerDown={(e) => e.stopPropagation()}
            onClick={() => {
              setMenuAberto((v) => !v)
              setSubmenuAberto(false)
            }}
          >
            <Ellipsis size={14} />
          </button>
          {menuAberto && (
            <div className={estilos.menu} role="menu">
              <button
                type="button"
                role="menuitem"
                className={estilos.menuItem}
                onPointerDown={(e) => e.stopPropagation()}
                onClick={() => {
                  setMenuAberto(false)
                  onEditar(tarefa)
                }}
              >
                <Pencil size={14} /> Editar
              </button>
              <div className={estilos.menuSeparador} />
              <button
                type="button"
                role="menuitem"
                className={estilos.menuItem}
                aria-expanded={submenuAberto}
                onPointerDown={(e) => e.stopPropagation()}
                onClick={() => setSubmenuAberto((v) => !v)}
              >
                <MoveRight size={14} /> Mover para
              </button>
              {submenuAberto && (
                <div className={estilos.submenuMover}>
                  {colunas.map((c) => (
                    <button
                      key={c.token}
                      type="button"
                      role="menuitem"
                      className={`${estilos.menuItem} ${
                        c.token === tarefa.coluna ? estilos.menuItemAtual : ''
                      }`}
                      disabled={c.token === tarefa.coluna}
                      onPointerDown={(e) => e.stopPropagation()}
                      onClick={() => {
                        setMenuAberto(false)
                        setSubmenuAberto(false)
                        if (c.token !== tarefa.coluna) onMoverPara(tarefa, c.token)
                      }}
                    >
                      <MoveRight size={13} /> {c.label}
                    </button>
                  ))}
                </div>
              )}
              {tarefa.pode_apagar && (
                <>
                  <div className={estilos.menuSeparador} />
                  <button
                    type="button"
                    role="menuitem"
                    className={`${estilos.menuItem} ${estilos.menuItemPerigo}`}
                    onPointerDown={(e) => e.stopPropagation()}
                    onClick={() => {
                      setMenuAberto(false)
                      onApagar(tarefa)
                    }}
                  >
                    <Trash2 size={14} /> Apagar
                  </button>
                </>
              )}
            </div>
          )}
        </div>
      </div>
      <h4 className={estilos.cartaoTitulo}>{tarefa.titulo}</h4>
      {tarefa.descricao && (
        <p className={estilos.cartaoDescricao}>{tarefa.descricao}</p>
      )}
      <div className={estilos.cartaoResponsaveis}>
        {tarefa.responsaveis.slice(0, 3).map((r) => (
          <AvatarInicial
            key={r.usuario_id}
            nome={r.nome}
            fotoUrl={r.foto_perfil_url}
            tamanho={20}
            classeExtra={estilos.avatar}
            titulo={r.nome ?? undefined}
          />
        ))}
        {tarefa.responsaveis.length > 3 && (
          <span className={estilos.maisResponsaveis}>
            +{tarefa.responsaveis.length - 3}
          </span>
        )}
      </div>
      {atividade && (
        <span className={estilos.atividadeLinha}>
          <span className={estilos.atividadeDot} aria-hidden />
          {atividade.acao === 'editando'
            ? `${atividade.nome || 'Alguém'} está editando…`
            : `${atividade.nome || 'Alguém'} está movendo…`}
        </span>
      )}
    </div>
  )
}
