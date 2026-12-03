import { useEffect, useRef, useState } from 'react'
import { BookOpen, Download, Pencil, Plus, Trash2 } from 'lucide-react'
import type {
  HistoriaQuadro,
  StatusHistoria,
  TarefaQuadro,
} from '../../api/tipos'
import { ApiErro, apiChamada, apiChamadaArquivo } from '../../api/cliente'
import { Botao } from '../../components/Botao'
import { Campo } from '../../components/Campo'
import { CampoTexto } from '../../components/CampoTexto'
import estilos from '../Tarefas.module.css'

export interface HistoriasUsuarioProps {
  projetoId: string
  historias: HistoriaQuadro[]
  tarefas: TarefaQuadro[]

  formAberto: boolean | HistoriaQuadro
  onAbrirForm: (aberto: boolean | HistoriaQuadro) => void

  onSalvo: (historia: HistoriaQuadro) => void
  onApagado: (historiaId: string) => void
}

const STATUS_ROTULOS: Record<StatusHistoria, string> = {
  pendente: 'Pendente',
  ativa: 'Ativa',
  concluida: 'Concluída',
}

export function HistoriasUsuario({
  projetoId,
  historias,
  tarefas,
  formAberto,
  onAbrirForm,
  onSalvo,
  onApagado,
}: HistoriasUsuarioProps) {
  const editando =
    formAberto && formAberto !== true ? (formAberto as HistoriaQuadro) : null
  const criando = formAberto === true

  const [titulo, setTitulo] = useState(editando?.titulo ?? '')
  const [frase, setFrase] = useState(editando?.frase ?? '')
  const [criterios, setCriterios] = useState(editando?.criterios ?? '')
  const [descricao, setDescricao] = useState(editando?.descricao ?? '')
  const [status, setStatus] = useState<StatusHistoria>(
    editando?.status ?? 'pendente',
  )
  const [salvando, setSalvando] = useState(false)
  const [erroForm, setErroForm] = useState<string | null>(null)
  const [exportandoId, setExportandoId] = useState<string | null>(null)
  const [erroExportacao, setErroExportacao] = useState<string | null>(null)

  useEffect(() => {
    if (editando) {
      setTitulo(editando.titulo)
      setFrase(editando.frase)
      setCriterios(editando.criterios)
      setDescricao(editando.descricao ?? '')
      setStatus(editando.status)
    } else if (criando) {
      setTitulo('')
      setFrase('')
      setCriterios('')
      setDescricao('')
      setStatus('pendente')
    }
    setErroForm(null)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [formAberto])

  const refTitulo = useRef<HTMLFormElement | null>(null)
  useEffect(() => {
    if (formAberto && refTitulo.current) {
      const input = refTitulo.current.querySelector('input')
      input?.focus()
    }
  }, [formAberto])

  const tarefasPorHistoria = new Map<string, number>()
  for (const t of tarefas) {
    if (t.historia_id) {
      tarefasPorHistoria.set(
        t.historia_id,
        (tarefasPorHistoria.get(t.historia_id) ?? 0) + 1,
      )
    }
  }

  async function salvar() {
    setSalvando(true)
    setErroForm(null)
    try {
      if (editando) {
        const r = await apiChamada<{
          sucesso: boolean
          historia: HistoriaQuadro
        }>(`/api/projetos/${projetoId}/historias/${editando.id}`, {
          metodo: 'PUT',
          corpo: {
            titulo: titulo.trim(),
            frase: frase.trim(),
            criterios: criterios.trim(),
            descricao: descricao.trim() || null,
            status,
            atualizado_em: editando.atualizado_em,
          },
        })
        onSalvo(r.historia)
      } else {
        const r = await apiChamada<{
          sucesso: boolean
          historia: HistoriaQuadro
        }>(`/api/projetos/${projetoId}/historias`, {
          metodo: 'POST',
          corpo: {
            titulo: titulo.trim(),
            frase: frase.trim(),
            criterios: criterios.trim(),
            descricao: descricao.trim() || null,
          },
        })
        onSalvo(r.historia)
      }
      onAbrirForm(false)
    } catch (e) {
      if (e instanceof ApiErro) {
        const corpo = e.corpo as { historia?: HistoriaQuadro } | undefined
        if (e.status === 409 && corpo?.historia) {
          setErroForm(e.erro)
          onSalvo(corpo.historia)
          return
        }
        setErroForm(e.erro)
      } else {
        setErroForm('Não foi possível salvar a história. Tente novamente.')
      }
    } finally {
      setSalvando(false)
    }
  }

  async function exportar(h: HistoriaQuadro) {
    setExportandoId(h.id)
    setErroExportacao(null)
    try {
      await apiChamadaArquivo(
        `/api/projetos/${projetoId}/historias/${h.id}/exportar-png`,
        `${h.codigo}.png`,
      )
    } catch (erro) {
      setErroExportacao(
        erro instanceof ApiErro ? erro.erro : 'Não foi possível baixar o PNG da história.',
      )
    } finally {
      setExportandoId(null)
    }
  }

  async function apagar(h: HistoriaQuadro) {
    if (
      !window.confirm(
        `Apagar a história ${h.codigo}? As tarefas ligadas a ela continuam no quadro, sem vínculo.`,
      )
    )
      return
    try {
      await apiChamada(`/api/projetos/${projetoId}/historias/${h.id}`, {
        metodo: 'DELETE',
      })
      onApagado(h.id)
    } catch (e) {
      if (e instanceof ApiErro) window.alert(e.erro)
    }
  }

  const formVisivel = formAberto !== false

  return (
    <section className={estilos.backlog} aria-label="Histórias de Usuário">
      <div className={estilos.backlogHeader}>
        <BookOpen size={16} className={estilos.backlogIcone} />
        <h3 className={estilos.backlogTitulo}>Histórias de Usuário</h3>
        <span className={estilos.backlogCount}>{historias.length}</span>
        <div className={estilos.backlogCta}>
          <Botao
            variante="primario"
            onClick={() =>
              onAbrirForm(formVisivel && criando ? false : true)
            }
          >
            <Plus size={16} /> Nova história
          </Botao>
        </div>
      </div>

      {formVisivel && (
        <form
          className={estilos.formPainel}
          ref={refTitulo}
          onSubmit={(e) => {
            e.preventDefault()
            if (!titulo.trim() || !frase.trim() || salvando) return
            void salvar()
          }}
          aria-label={editando ? 'Editar história' : 'Nova história'}
        >
          <div className={estilos.formCabecalho}>
            <h3 className={estilos.formTitulo}>
              {editando ? (
                <>
                  Editando{' '}
                  <span className={estilos.badgeHistoria}>
                    {editando.codigo}
                  </span>
                </>
              ) : (
                'Nova história'
              )}
            </h3>
            <span className={estilos.formHint}>
              Identificador US-### gerado automaticamente.
            </span>
          </div>

          <div className={estilos.formGrid}>
            <div className={estilos.formCampo}>
              <Campo
                rotulo="Título"
                value={titulo}
                maxLength={200}
                autoFocus
                onChange={(e) => setTitulo(e.target.value)}
                placeholder="Ex.: Mover cartões no quadro"
              />
            </div>

            <div className={estilos.formCampo}>
              <CampoTexto
                rotulo="Frase da história"
                value={frase}
                rows={2}
                onChange={(e) => setFrase(e.target.value)}
                placeholder="Como {papel}, quero {ação}, para {benefício}."
              />
            </div>

            <div className={estilos.formCampo}>
              <CampoTexto
                rotulo="Critérios de aceitação"
                value={criterios}
                rows={3}
                onChange={(e) => setCriterios(e.target.value)}
                placeholder="Um critério por linha."
                hint="Um critério por linha."
              />
            </div>

            <div className={estilos.formCampo}>
              <CampoTexto
                rotulo="Descrição"
                value={descricao}
                rows={2}
                onChange={(e) => setDescricao(e.target.value)}
                hint="Opcional."
              />
            </div>

            {editando && (
              <div className={estilos.formCampo}>
                <label className={estilos.formRotulo} htmlFor="hist-status">
                  Status
                </label>
                <select
                  id="hist-status"
                  className={estilos.formSelect}
                  value={status}
                  onChange={(e) => setStatus(e.target.value as StatusHistoria)}
                >
                  <option value="pendente">Pendente</option>
                  <option value="ativa">Ativa</option>
                  <option value="concluida">Concluída</option>
                </select>
              </div>
            )}
          </div>

          {erroForm && (
            <p className={estilos.formErro} role="alert">
              {erroForm}
            </p>
          )}

          <div className={estilos.formCtas}>
            <Botao
              variante="primario"
              type="submit"
              carregando={salvando}
              disabled={!titulo.trim() || !frase.trim()}
            >
              {salvando
                ? 'Salvando...'
                : editando
                  ? 'Salvar alterações'
                  : 'Criar história'}
            </Botao>
            <Botao
              variante="secundario"
              type="button"
              onClick={() => onAbrirForm(false)}
              disabled={salvando}
            >
              {editando ? 'Descartar alterações' : 'Descartar rascunho'}
            </Botao>
          </div>
        </form>
      )}

      {erroExportacao ? <p className={estilos.formErro} role="alert">{erroExportacao}</p> : null}
      {historias.length === 0 ? (
        <div className={estilos.backlogVazio}>
          <p className={estilos.textoVazio}>Nenhuma história de usuário.</p>
          <p className={estilos.corpoVazio}>
            Escreva histórias (US-###) para dar direção ao quadro — depois,
            ligue tarefas a elas.
          </p>
        </div>
      ) : (
        <ul className={estilos.backlogLista}>
          {[...historias]
            .sort((a, b) => a.codigo.localeCompare(b.codigo))
            .map((h) => (
              <li key={h.id} className={estilos.backlogRow}>
                <span className={estilos.badgeHistoria}>{h.codigo}</span>
                <span
                  className={`${estilos.chipStatus} ${
                    h.status === 'ativa'
                      ? estilos.chipAtiva
                      : h.status === 'concluida'
                        ? estilos.chipConcluida
                        : estilos.chipPendente
                  }`}
                >
                  {STATUS_ROTULOS[h.status]}
                </span>
                <div className={estilos.backlogRowCorpo}>
                  <span className={estilos.backlogRowTitulo}>{h.titulo}</span>
                  <span className={estilos.backlogRowFrase}>{h.frase}</span>
                  <span className={estilos.backlogRowMeta}>
                    {h.criterios
                      ? h.criterios.split('\n').filter(Boolean).length
                      : 0}{' '}
                    critérios ·{' '}
                    {tarefasPorHistoria.get(h.id) ?? 0} tarefas
                  </span>
                </div>
                <div className={estilos.backlogAcoes}>
                  <button
                    type="button"
                    className={estilos.botaoFantasma}
                    aria-label={`Baixar ${h.codigo} em PNG`}
                    disabled={exportandoId === h.id}
                    onClick={() => void exportar(h)}
                  >
                    <Download size={14} />
                  </button>
                  <button
                    type="button"
                    className={estilos.botaoFantasma}
                    aria-label={`Editar ${h.codigo}`}
                    onClick={() => onAbrirForm(h)}
                  >
                    <Pencil size={14} />
                  </button>
                  {h.pode_apagar && (
                    <button
                      type="button"
                      className={`${estilos.botaoFantasma} ${estilos.botaoFantasmaPerigo}`}
                      aria-label={`Apagar ${h.codigo}`}
                      onClick={() => void apagar(h)}
                    >
                      <Trash2 size={14} />
                    </button>
                  )}
                </div>
              </li>
            ))}
        </ul>
      )}
    </section>
  )
}
