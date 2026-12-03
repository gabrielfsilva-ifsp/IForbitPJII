import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { useParams, useNavigate } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import {
  DndContext,
  DragOverlay,
  PointerSensor,
  closestCorners,
  useDroppable,
  useSensor,
  useSensors,
} from '@dnd-kit/core'
import type { DragEndEvent, DragStartEvent } from '@dnd-kit/core'
import { Calendar, Clock, Plus, WifiOff } from 'lucide-react'
import type {
  ColunaQuadro,
  EventoAtividadeWs,
  EventoQuadroWs,
  EventoPresencaWs,
  EventoSincroniaWs,
  EventoTarefaAlteradaWs,
  HistoriaQuadro,
  RespostaHistoriasQuadro,
  RespostaMe,
  RespostaMembrosQuadro,
  RespostaTarefas,
  TarefaQuadro,
} from '../api/tipos'
import { ApiErro, apiChamada } from '../api/cliente'
import { Botao } from '../components/Botao'
import { useQuadroTempoReal } from '../hooks/useQuadroTempoReal'
import { CartaoTarefa } from './tarefas/CartaoTarefa'
import { FormularioTarefa } from './tarefas/FormularioTarefa'
import { HistoriasUsuario } from './tarefas/HistoriasUsuario'
import { Presenca } from './tarefas/Presenca'
import estilos from './Tarefas.module.css'

const COLUNAS: { token: ColunaQuadro; label: string }[] = [
  { token: 'to_do', label: 'To Do' },
  { token: 'in_progress', label: 'In Progress' },
  { token: 'review', label: 'Review' },
  { token: 'blocked', label: 'Blocked' },
  { token: 'done', label: 'Done' },
]

const DOT_CLASSE: Record<ColunaQuadro, string> = {
  to_do: estilos.dotToDo,
  in_progress: estilos.dotInProgress,
  review: estilos.dotReview,
  blocked: estilos.dotBlocked,
  done: estilos.dotDone,
}

const ROTULO_COLUNA = new Map(COLUNAS.map((c) => [c.token, c.label]))

export default function Tarefas() {
  const { id: projetoId } = useParams<{ id: string }>()
  const navigate = useNavigate()

  const [tarefas, setTarefas] = useState<TarefaQuadro[]>([])
  const [historias, setHistorias] = useState<HistoriaQuadro[]>([])
  const [carregando, setCarregando] = useState(true)
  const [erroLista, setErroLista] = useState<string | null>(null)

  const [usuariosPresenca, setUsuariosPresenca] = useState<
    { usuario_id: string; nome: string; foto_perfil_url: string | null }[]
  >([])
  const [estadoConexao, setEstadoConexao] = useState<
    'conectando' | 'aberto' | 'caido' | 'indisponivel'
  >('conectando')
  const [atividadeMap, setAtividadeMap] = useState<Map<
    string,
    { acao: 'editando' | 'movendo'; nome: string }
  >>(new Map())
  const [tarefasDestacadas, setTarefasDestacadas] = useState<Set<string>>(
    new Set(),
  )

  const [formTarefa, setFormTarefa] = useState<
    { modo: 'criar' } | { modo: 'editar'; tarefa: TarefaQuadro } | null
  >(null)
  const [formHistoria, setFormHistoria] = useState<
    boolean | HistoriaQuadro
  >(false)
  const [membros, setMembros] = useState<
    { usuario_id: string; nome: string; foto_perfil_url: string | null }[]
  >([])
  const [statusMover, setStatusMover] = useState<string | null>(null)
  const [erroMover, setErroMover] = useState<string | null>(null)
  const [tarefaArrastando, setTarefaArrastando] = useState<TarefaQuadro | null>(
    null,
  )

  const consultaMe = useQuery({
    queryKey: ['me'],
    queryFn: () => apiChamada<RespostaMe>('/api/auth/me', { semRedirect: true }),
    enabled: !!projetoId,
  })
  const meuUsuarioId = consultaMe.data?.usuario?.id ?? null

  const refetchar = useCallback(async () => {
    if (!projetoId) return
    const [t, h] = await Promise.all([
      apiChamada<RespostaTarefas>(`/api/projetos/${projetoId}/tarefas`, {
        semRedirect: true,
      }),
      apiChamada<RespostaHistoriasQuadro>(
        `/api/projetos/${projetoId}/historias`,
        { semRedirect: true },
      ),
    ])
    setTarefas(t.tarefas ?? [])
    setHistorias(h.historias ?? [])
  }, [projetoId])

  useEffect(() => {
    if (!projetoId) return
    let montado = true
    apiChamada<RespostaMembrosQuadro>(
      `/api/projetos/${projetoId}/tarefas/membros`,
      { semRedirect: true },
    )
      .then((r) => {
        if (montado) setMembros(r.membros ?? [])
      })
      .catch(() => {
      })
    return () => {
      montado = false
    }
  }, [projetoId, formTarefa])

  useEffect(() => {
    if (!projetoId) return
    let montado = true
    setCarregando(true)
    async function carregar() {
      try {
        const [t, h] = await Promise.all([
          apiChamada<RespostaTarefas>(
            `/api/projetos/${projetoId}/tarefas`,
            { semRedirect: true },
          ),
          apiChamada<RespostaHistoriasQuadro>(
            `/api/projetos/${projetoId}/historias`,
            { semRedirect: true },
          ),
        ])
        if (!montado) return
        setTarefas(t.tarefas ?? [])
        setHistorias(h.historias ?? [])
        setErroLista(null)
      } catch {
        if (!montado) return
        setErroLista('Não foi possível carregar o quadro. Tente novamente.')
      } finally {
        if (montado) setCarregando(false)
      }
    }
    carregar()
    return () => {
      montado = false
    }
  }, [projetoId])

  const { enviarAtividade } = useQuadroTempoReal(projetoId, {
    aoAbrir: () => {
      setEstadoConexao('aberto')
      void refetchar()
    },
    aoEvento: (evento: EventoQuadroWs) => {
      switch (evento.tipo) {
        case 'sincronia':
          setTarefas((evento as EventoSincroniaWs).tarefas)
          setHistorias((evento as EventoSincroniaWs).historias)
          break
        case 'presenca':
          setUsuariosPresenca((evento as EventoPresencaWs).usuarios)
          break
        case 'atividade': {
          const ev = evento as EventoAtividadeWs
          if (ev.usuario_id === meuUsuarioId) break
          setAtividadeMap((mapa) => {
            const novo = new Map(mapa)
            novo.set(ev.tarefa_id, { acao: ev.acao, nome: ev.nome })
            return novo
          })
          setTimeout(() => {
            setAtividadeMap((mapa) => {
              const novo = new Map(mapa)
              novo.delete(ev.tarefa_id)
              return novo
            })
          }, 5000)
          break
        }
        case 'tarefa_alterada': {
          const ev = evento as EventoTarefaAlteradaWs

          if (meuUsuarioId && ev.autor_id === meuUsuarioId) break
          setTarefas((tarefasAtuais) => {
            switch (ev.mudanca) {
              case 'criada':
                if (tarefasAtuais.some((t) => t.id === ev.tarefa.id)) {
                  return tarefasAtuais.map((t) =>
                    t.id === ev.tarefa.id ? ev.tarefa : t,
                  )
                }
                return [...tarefasAtuais, ev.tarefa]
              case 'atualizada':
              case 'movida':
                return tarefasAtuais.map((t) =>
                  t.id === ev.tarefa.id ? ev.tarefa : t,
                )
              case 'excluida':
                return tarefasAtuais.filter((t) => t.id !== ev.tarefa.id)
            }
          })
          setTarefasDestacadas((atual) => {
            const novo = new Set(atual)
            novo.add(ev.tarefa.id)
            setTimeout(() => {
              setTarefasDestacadas((atual2) => {
                const limpo = new Set(atual2)
                limpo.delete(ev.tarefa.id)
                return limpo
              })
            }, 1500)
            return novo
          })
          break
        }
      }
    },
    aoQueda: (primeira) => {
      setEstadoConexao(primeira ? 'indisponivel' : 'caido')
    },
  })

  const codigoPorHistoria = useMemo(
    () => new Map(historias.map((h) => [h.id, h])),
    [historias],
  )

  const salvarTarefaNoEstado = useCallback((tarefa: TarefaQuadro) => {
    setTarefas((atual) => {
      if (atual.some((t) => t.id === tarefa.id)) {
        return atual.map((t) => (t.id === tarefa.id ? tarefa : t))
      }
      return [...atual, tarefa]
    })
  }, [])

  const moverTarefa = useCallback(
    async (tarefa: TarefaQuadro, destino: ColunaQuadro) => {
      if (!projetoId || destino === tarefa.coluna) return
      const origem = tarefa.coluna
      setErroMover(null)

      setTarefas((atual) =>
        atual.map((t) =>
          t.id === tarefa.id
            ? { ...t, coluna: destino, atualizado_em: t.atualizado_em }
            : t,
        ),
      )
      enviarAtividade(tarefa.id, 'movendo')
      try {
        const r = await apiChamada<{ sucesso: boolean; tarefa: TarefaQuadro }>(
          `/api/projetos/${projetoId}/tarefas/${tarefa.id}/coluna`,
          { metodo: 'POST', corpo: { coluna: destino } },
        )
        salvarTarefaNoEstado(r.tarefa)
        setStatusMover(
          `Tarefa movida para ${ROTULO_COLUNA.get(destino) ?? destino}.`,
        )
        setTarefasDestacadas((atual) => {
          const novo = new Set(atual)
          novo.add(tarefa.id)
          setTimeout(() => {
            setTarefasDestacadas((atual2) => {
              const limpo = new Set(atual2)
              limpo.delete(tarefa.id)
              return limpo
            })
          }, 1500)
          return novo
        })
      } catch (e) {
        setTarefas((atual) =>
          atual.map((t) =>
            t.id === tarefa.id ? { ...t, coluna: origem } : t,
          ),
        )
        setErroMover(origem)
        void refetchar()
        if (!(e instanceof ApiErro)) throw e
      }
    },
    [projetoId, enviarAtividade, salvarTarefaNoEstado, refetchar],
  )

  const apagarTarefa = useCallback(
    async (tarefa: TarefaQuadro) => {
      if (!projetoId) return
      if (
        !window.confirm(
          `Apagar a tarefa "${tarefa.titulo}"? Esta ação não pode ser desfeita.`,
        )
      )
        return
      const snapshot = tarefas
      setTarefas((atual) => atual.filter((t) => t.id !== tarefa.id))
      try {
        await apiChamada(
          `/api/projetos/${projetoId}/tarefas/${tarefa.id}`,
          { metodo: 'DELETE' },
        )
      } catch (e) {
        setTarefas(snapshot)
        if (e instanceof ApiErro) window.alert(e.erro)
      }
    },
    [projetoId, tarefas],
  )

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 8 } }),
  )

  const aoIniciarDrag = useCallback(
    (evento: DragStartEvent) => {
      const t = tarefas.find((x) => x.id === evento.active.id)
      setTarefaArrastando(t ?? null)
      if (t) enviarAtividade(t.id, 'movendo')
    },
    [tarefas, enviarAtividade],
  )

  const aoTerminarDrag = useCallback(
    (evento: DragEndEvent) => {
      setTarefaArrastando(null)
      const destino = evento.over?.id as ColunaQuadro | undefined
      const t = tarefas.find((x) => x.id === evento.active.id)
      if (!destino || !t) return
      if (destino === t.coluna) return
      void moverTarefa(t, destino)
    },
    [tarefas, moverTarefa],
  )

  if (!projetoId) {
    return (
      <section className={estilos.secao}>
        <div className={estilos.painelErro}>
          <span className={estilos.textoErro}>
            Projeto não identificado.
          </span>
        </div>
      </section>
    )
  }

  if (carregando) {
    return (
      <section className={estilos.secao}>
        <div className={estilos.conteudoCentro}>
          <span className={estilos.iconeCarregando}>
            <Clock size={20} />
          </span>
          <span className={estilos.textoCarregando}>Carregando…</span>
        </div>
      </section>
    )
  }

  if (erroLista) {
    return (
      <section className={estilos.secao}>
        <div className={estilos.painelErro}>
          <span className={estilos.iconeErro}>
            <Calendar size={20} />
          </span>
          <span className={estilos.textoErro}>{erroLista}</span>
          <Botao
            variante="primario"
            onClick={() => {
              setErroLista(null)
              setCarregando(true)
              void refetchar().finally(() => setCarregando(false))
            }}
          >
            Tentar novamente
          </Botao>
        </div>
      </section>
    )
  }

  if (tarefas.length === 0 && !formTarefa && !formHistoria) {
    return (
      <section className={estilos.secao}>
        <div className={estilos.cabecalho}>
          <div className={estilos.tituloGrupo}>
            <Calendar size={18} className={estilos.iconeTitulo} />
            <h2 className={estilos.tituloSecao}>Tarefas Orbit</h2>
          </div>
          <div className={estilos.ctaCluster}>
            <Botao
              variante="primario"
              onClick={() => {
                setFormHistoria(false)
                setFormTarefa({ modo: 'criar' })
              }}
            >
              <Plus size={16} /> Nova tarefa
            </Botao>
            <Botao
              variante="secundario"
              onClick={() => {
                setFormTarefa(null)
                setFormHistoria(true)
              }}
            >
              Nova história
            </Botao>
            <Botao variante="secundario" onClick={() => navigate('/luna')}>
              <Plus size={16} /> Pedir à Luna
            </Botao>
          </div>
        </div>
        <div className={estilos.quadroVazio}>
          <span className={estilos.iconeVazio}>
            <Calendar size={32} />
          </span>
          <span className={estilos.textoVazio}>O quadro está vazio.</span>
          <p className={estilos.corpoVazio}>
            Crie a primeira tarefa, peça à Luna ou escreva histórias de
            usuário para orientar o trabalho do projeto.
          </p>
        </div>
      </section>
    )
  }

  const formTarefaEditando = formTarefa?.modo === 'editar' ? formTarefa.tarefa : null

  return (
    <section className={estilos.secao}>
      <div className={estilos.cabecalho}>
        <div className={estilos.tituloGrupo}>
          <Calendar size={18} className={estilos.iconeTitulo} />
          <h2 className={estilos.tituloSecao}>Tarefas Orbit</h2>
        </div>
        <Presenca usuarios={usuariosPresenca} meuUsuarioId={meuUsuarioId} />
        <div className={estilos.ctaCluster}>
          <Botao
            variante="primario"
            onClick={() => {
              setFormHistoria(false)
              setFormTarefa({ modo: 'criar' })
            }}
          >
            <Plus size={16} /> Nova tarefa
          </Botao>
          <Botao
            variante="secundario"
            onClick={() => {
              setFormTarefa(null)
              setFormHistoria(true)
            }}
          >
            Nova história
          </Botao>
          <Botao
            variante="secundario"
            onClick={() => navigate('/luna')}
          >
            <Plus size={16} /> Pedir à Luna
          </Botao>
        </div>
      </div>

      {estadoConexao === 'caido' && (
        <div className={estilos.stripReconexao}>
          <WifiOff size={16} className={estilos.iconeStrip} />
          <div>
            <span className={estilos.textoStripLinha1}>
              Reconexão ao quadro…
            </span>
            <span className={estilos.textoStripLinha2}>
              As alterações de outras pessoas podem estar desatualizadas —
              suas alterações continuam sendo salvas.
            </span>
          </div>
        </div>
      )}
      {estadoConexao === 'indisponivel' && (
        <div className={estilos.stripReconexao}>
          <WifiOff size={16} className={estilos.iconeStrip} />
          <div>
            <span className={estilos.textoStripLinha1}>
              Conexão ao vivo indisponível
            </span>
            <span className={estilos.textoStripLinha2}>
              O quadro pode ficar desatualizado.
            </span>
          </div>
        </div>
      )}

      {formTarefa && (
        <FormularioTarefa
          projetoId={projetoId}
          tarefaEditando={formTarefaEditando}
          historias={historias}
          membros={membros}
          colunas={COLUNAS}
          onCancelar={() => setFormTarefa(null)}
          onSalvo={(t) => {
            salvarTarefaNoEstado(t)

            if (formTarefa?.modo === 'editar') {
              setFormTarefa({ modo: 'editar', tarefa: t })
            } else {
              setFormTarefa(null)
            }
          }}
          aoDigitar={() => {
            if (formTarefaEditando)
              enviarAtividade(formTarefaEditando.id, 'editando')
          }}
        />
      )}

      <DndContext
        sensors={sensors}
        collisionDetection={closestCorners}
        onDragStart={aoIniciarDrag}
        onDragEnd={aoTerminarDrag}
        onDragCancel={() => setTarefaArrastando(null)}
      >
        <div className={estilos.quadro}>
          {COLUNAS.map((coluna) => {
            const tarefasColuna = tarefas.filter(
              (t) => t.coluna === coluna.token,
            )
            const count = tarefasColuna.length
            return (
              <ColunaQuadro
                key={coluna.token}
                coluna={coluna}
                count={count}
                erroMover={erroMover === coluna.token}
                aoTentarNovamente={() => setErroMover(null)}
              >
                {count === 0 ? (
                  <span className={estilos.colunaVazia}>
                    Sem tarefas aqui.
                  </span>
                ) : (
                  tarefasColuna.map((t) => {
                    const atividade = atividadeMap.get(t.id)
                    const destacado = tarefasDestacadas.has(t.id)
                    const historia = t.historia_id
                      ? codigoPorHistoria.get(t.historia_id)
                      : undefined
                    return (
                      <CartaoTarefa
                        key={t.id}
                        tarefa={t}
                        codigoHistoria={historia?.codigo}
                        tituloHistoria={historia?.titulo}
                        atividade={atividade}
                        destacado={destacado}
                        colunas={COLUNAS}
                        onEditar={(tar) => {
                          setFormHistoria(false)
                          setFormTarefa({ modo: 'editar', tarefa: tar })
                        }}
                        onMoverPara={(tar, destino) =>
                          void moverTarefa(tar, destino)
                        }
                        onApagar={(tar) => void apagarTarefa(tar)}
                      />
                    )
                  })
                )}
              </ColunaQuadro>
            )
          })}
        </div>

        <DragOverlay dropAnimation={null}>
          {tarefaArrastando ? (
            <div className={estilos.cartaoOverlay}>
              <h4 className={estilos.cartaoTitulo}>
                {tarefaArrastando.titulo}
              </h4>
              <span className={estilos.cartaoDescricao}>
                {tarefaArrastando.coluna}
              </span>
            </div>
          ) : null}
        </DragOverlay>
      </DndContext>

      <p className={estilos.statusMover} role="status" aria-live="polite">
        {statusMover}
      </p>

      <HistoriasUsuario
        projetoId={projetoId}
        historias={historias}
        tarefas={tarefas}
        formAberto={formHistoria}
        onAbrirForm={setFormHistoria}
        onSalvo={(h) => {
          setHistorias((atual) => {
            if (atual.some((x) => x.id === h.id)) {
              return atual.map((x) => (x.id === h.id ? h : x))
            }
            return [...atual, h]
          })
          if (formHistoria && formHistoria !== true) {
            setFormHistoria(h)
          }
        }}
        onApagado={(id) => {
          setHistorias((atual) => atual.filter((h) => h.id !== id))
          void refetchar()
        }}
      />
    </section>
  )
}

function ColunaQuadro({
  coluna,
  count,
  children,
  erroMover,
  aoTentarNovamente,
}: {
  coluna: { token: ColunaQuadro; label: string }
  count: number
  children: ReactNode
  erroMover: boolean
  aoTentarNovamente: () => void
}) {
  const { setNodeRef, isOver } = useDroppable({ id: coluna.token })
  return (
    <div className={estilos.coluna}>
      <div className={estilos.colunaHeader}>
        <span className={`${estilos.dot} ${DOT_CLASSE[coluna.token]}`} />
        <span className={estilos.colunaLabel}>{coluna.label}</span>
        <span className={estilos.countBadge}>{count}</span>
      </div>
      <div
        ref={setNodeRef}
        className={`${estilos.colunaCorpo} ${
          isOver ? estilos.colunaDropAlvo : ''
        }`}
      >
        {children}
        {isOver && count === 0 && (
          <span className={estilos.dropHint}>Solte aqui para mover.</span>
        )}
        {erroMover && (
          <div className={estilos.erroMover}>
            <span className={estilos.textoErro}>
              Não foi possível mover a tarefa. Tente novamente.
            </span>
            <Botao variante="secundario" onClick={aoTentarNovamente}>
              Tentar novamente
            </Botao>
          </div>
        )}
      </div>
    </div>
  )
}
