import { useState } from 'react'
import type {
  ColunaQuadro,
  HistoriaQuadro,
  MembroQuadro,
  TarefaQuadro,
} from '../../api/tipos'
import { ApiErro, apiChamada } from '../../api/cliente'
import { Botao } from '../../components/Botao'
import { Campo } from '../../components/Campo'
import { CampoTexto } from '../../components/CampoTexto'
import estilos from '../Tarefas.module.css'
import { AvatarInicial } from './AvatarInicial'

export interface FormularioTarefaProps {
  projetoId: string

  tarefaEditando: TarefaQuadro | null
  historias: HistoriaQuadro[]
  membros: MembroQuadro[]
  colunas: { token: ColunaQuadro; label: string }[]
  onCancelar: () => void

  onSalvo: (tarefa: TarefaQuadro) => void

  aoDigitar?: () => void
}

export function FormularioTarefa({
  projetoId,
  tarefaEditando,
  historias,
  membros,
  colunas,
  onCancelar,
  onSalvo,
  aoDigitar,
}: FormularioTarefaProps) {
  const [titulo, setTitulo] = useState(tarefaEditando?.titulo ?? '')
  const [descricao, setDescricao] = useState(tarefaEditando?.descricao ?? '')
  const [coluna, setColuna] = useState<ColunaQuadro>(
    tarefaEditando?.coluna ?? 'to_do',
  )
  const [prioridade, setPrioridade] = useState<'baixa' | 'media' | 'alta'>(
    tarefaEditando?.prioridade ?? 'media',
  )
  const [prazo, setPrazo] = useState(tarefaEditando?.prazo ?? '')
  const [historiaId, setHistoriaId] = useState<string>(
    tarefaEditando?.historia_id ?? '',
  )
  const [responsaveis, setResponsaveis] = useState<string[]>(
    tarefaEditando?.responsaveis.map((r) => r.usuario_id) ?? [],
  )
  const [salvando, setSalvando] = useState(false)
  const [erroForm, setErroForm] = useState<string | null>(null)

  const ehEdicao = tarefaEditando !== null
  const tituloVazio = titulo.trim().length === 0

  const alternarResponsavel = (usuarioId: string) => {
    setResponsaveis((atual) =>
      atual.includes(usuarioId)
        ? atual.filter((id) => id !== usuarioId)
        : [...atual, usuarioId],
    )
    aoDigitar?.()
  }

  async function salvar() {
    setSalvando(true)
    setErroForm(null)
    try {
      if (ehEdicao && tarefaEditando) {
        const corpo: Record<string, unknown> = {
          titulo: titulo.trim(),
          descricao: descricao.trim() || null,
          coluna,
          prioridade,
          prazo: prazo || null,
          historia_id: historiaId || null,
          responsaveis,
          atualizado_em: tarefaEditando.atualizado_em,
        }
        const r = await apiChamada<{ sucesso: boolean; tarefa: TarefaQuadro }>(
          `/api/projetos/${projetoId}/tarefas/${tarefaEditando.id}`,
          { metodo: 'PUT', corpo },
        )
        onSalvo(r.tarefa)
      } else {
        const r = await apiChamada<{ sucesso: boolean; tarefa: TarefaQuadro }>(
          `/api/projetos/${projetoId}/tarefas`,
          {
            metodo: 'POST',
            corpo: {
              titulo: titulo.trim(),
              descricao: descricao.trim() || null,
              coluna,
              prioridade,
              prazo: prazo || null,
              historia_id: historiaId || null,
              responsaveis,
            },
          },
        )
        onSalvo(r.tarefa)
      }
    } catch (e) {
      if (e instanceof ApiErro) {
        const corpo = e.corpo as
          | { tarefa?: TarefaQuadro; historia?: unknown }
          | undefined
        if (e.status === 409 && corpo?.tarefa) {
          setErroForm(e.erro)
          onSalvo(corpo.tarefa)
          return
        }
        setErroForm(e.erro)
      } else {
        setErroForm('Não foi possível salvar a tarefa. Tente novamente.')
      }
    } finally {
      setSalvando(false)
    }
  }

  return (
    <form
      className={estilos.formPainel}
      onSubmit={(e) => {
        e.preventDefault()
        if (!tituloVazio && !salvando) void salvar()
      }}
      aria-label={ehEdicao ? 'Editar tarefa' : 'Nova tarefa'}
    >
      <div className={estilos.formCabecalho}>
        <h3 className={estilos.formTitulo}>
          {ehEdicao ? 'Editar tarefa' : 'Nova tarefa'}
        </h3>
      </div>

      <div className={estilos.formGrid}>
        <div className={estilos.formCampo}>
          <Campo
            rotulo="Título"
            value={titulo}
            maxLength={200}
            autoFocus
            onChange={(e) => {
              setTitulo(e.target.value)
              aoDigitar?.()
            }}
            placeholder="O que precisa ser feito?"
          />
        </div>

        <div className={estilos.formCampo}>
          <CampoTexto
            rotulo="Descrição"
            value={descricao}
            rows={3}
            onChange={(e) => {
              setDescricao(e.target.value)
              aoDigitar?.()
            }}
            placeholder="O que precisa ser feito..."
            hint="Opcional, máx. 500 caracteres."
          />
        </div>

        <div className={estilos.formCampo}>
          <label className={estilos.formRotulo} htmlFor="tarefas-historia">
            História principal
          </label>
          <select
            id="tarefas-historia"
            className={estilos.formSelect}
            value={historiaId}
            onChange={(e) => {
              setHistoriaId(e.target.value)
              aoDigitar?.()
            }}
          >
            <option value="">Nenhuma</option>
            {historias.map((h) => (
              <option key={h.id} value={h.id}>
                {h.codigo} — {h.titulo}
              </option>
            ))}
          </select>
        </div>

        <div className={estilos.formCampo}>
          <label className={estilos.formRotulo} htmlFor="tarefas-coluna">
            Coluna
          </label>
          <select
            id="tarefas-coluna"
            className={estilos.formSelect}
            value={coluna}
            onChange={(e) => {
              setColuna(e.target.value as ColunaQuadro)
              aoDigitar?.()
            }}
          >
            {colunas.map((c) => (
              <option key={c.token} value={c.token}>
                {c.label}
              </option>
            ))}
          </select>
        </div>

        <fieldset className={estilos.formFieldset}>
          <legend className={estilos.formRotulo}>Prioridade</legend>
          <div className={estilos.formRadios}>
            {(['alta', 'media', 'baixa'] as const).map((p) => (
              <label key={p} className={estilos.formRadio}>
                <input
                  type="radio"
                  name="tarefas-prioridade"
                  value={p}
                  checked={prioridade === p}
                  onChange={() => {
                    setPrioridade(p)
                    aoDigitar?.()
                  }}
                />
                {p === 'alta' ? 'Alta' : p === 'media' ? 'Média' : 'Baixa'}
              </label>
            ))}
          </div>
        </fieldset>

        <div className={estilos.formCampo}>
          <label className={estilos.formRotulo} htmlFor="tarefas-prazo">
            Prazo
          </label>
          <input
            id="tarefas-prazo"
            type="date"
            className={estilos.formInputData}
            value={prazo ?? ''}
            onChange={(e) => {
              setPrazo(e.target.value)
              aoDigitar?.()
            }}
          />
        </div>

        <fieldset className={`${estilos.formFieldset} ${estilos.formCampoLargo}`}>
          <legend className={estilos.formRotulo}>Responsáveis</legend>
          {membros.length === 0 ? (
            <p className={estilos.formHint}>
              Nenhum outro membro aceito no projeto.
            </p>
          ) : (
            <div className={estilos.formResponsaveis}>
              {membros.map((m) => (
                <label key={m.usuario_id} className={estilos.formCheckbox}>
                  <input
                    type="checkbox"
                    checked={responsaveis.includes(m.usuario_id)}
                    onChange={() => alternarResponsavel(m.usuario_id)}
                  />
                  <AvatarInicial
                    nome={m.nome}
                    fotoUrl={m.foto_perfil_url}
                    tamanho={18}
                  />
                  <span>{m.nome || 'Membro'}</span>
                </label>
              ))}
            </div>
          )}
        </fieldset>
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
          disabled={tituloVazio}
        >
          {salvando
            ? 'Salvando...'
            : ehEdicao
              ? 'Salvar alterações'
              : 'Criar tarefa'}
        </Botao>
        <Botao
          variante="secundario"
          type="button"
          onClick={onCancelar}
          disabled={salvando}
        >
          {ehEdicao ? 'Descartar alterações' : 'Descartar rascunho'}
        </Botao>
      </div>
    </form>
  )
}
