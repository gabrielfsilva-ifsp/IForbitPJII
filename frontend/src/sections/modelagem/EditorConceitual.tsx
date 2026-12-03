import { useEffect, useRef, useState } from 'react'
import type { KeyboardEvent, PointerEvent as PointerEventReact } from 'react'
import { Plus, Trash2, X } from 'lucide-react'
import type {
  AtributoModelo,
  ClasseAtributo,
  DocumentoConceitual,
  EntidadeModelo,
  RelacionamentoModelo,
} from '../../api/tipos'
import { Botao } from '../../components/Botao'
import estilos from './modelagem.module.css'

const LARGURA_ENTIDADE = 190
const ALTURA_CABECALHO = 34
const ALTURA_ATRIBUTO = 24
const ALTURA_BASE = 44

const ROTULO_CLASSE: Record<ClasseAtributo, string> = {
  chave: 'chave',
  chave_parcial: 'chave parcial',
  simples: 'simples',
  composto: 'composto',
  multivalorado: 'multival.',
  derivado: 'derivado',
}

const CLASSES: ClasseAtributo[] = [
  'simples',
  'chave',
  'chave_parcial',
  'composto',
  'multivalorado',
  'derivado',
]

let contadorIds = 0

function novoId(prefixo: string): string {
  contadorIds += 1
  return `${prefixo}${Date.now().toString(36)}${contadorIds}`
}

interface EditorConceitualProps {
  documento: DocumentoConceitual

  modeloId: string

  onChange: (documento: DocumentoConceitual) => void
}

function alturaEntidade(entidade: EntidadeModelo): number {
  return (
    ALTURA_BASE + ALTURA_CABECALHO + entidade.atributos.length * ALTURA_ATRIBUTO
  )
}

function centro(entidade: EntidadeModelo): { cx: number; cy: number } {
  return {
    cx: entidade.x + LARGURA_ENTIDADE / 2,
    cy: entidade.y + alturaEntidade(entidade) / 2,
  }
}

function pontoBorda(
  entidade: EntidadeModelo,
  alvoCx: number,
  alvoCy: number,
): { x: number; y: number } {
  const h = alturaEntidade(entidade)
  const cx = entidade.x + LARGURA_ENTIDADE / 2
  const cy = entidade.y + h / 2
  const dx = alvoCx - cx
  const dy = alvoCy - cy
  if (dx === 0 && dy === 0) return { x: cx, y: cy }
  const meiaL = LARGURA_ENTIDADE / 2 + 4
  const meiaA = h / 2 + 4
  const escala = Math.min(
    meiaL / Math.abs(dx || 0.0001),
    meiaA / Math.abs(dy || 0.0001),
  )
  return { x: cx + dx * escala, y: cy + dy * escala }
}

export default function EditorConceitual({
  documento,
  modeloId,
  onChange,
}: EditorConceitualProps) {
  const [selecao, setSelecao] = useState<{
    tipo: 'entidade' | 'relacionamento'
    id: string
  } | null>(null)
  const [arraste, setArraste] = useState<{
    id: string
    dx: number
    dy: number
  } | null>(null)
  const [modoConexao, setModoConexao] = useState(false)
  const [origemConexao, setOrigemConexao] = useState<string | null>(null)
  const [novoRel, setNovoRel] = useState<{
    entidade_a: string
    entidade_b: string
    nome: string
    card_a: '1' | 'N'
    card_b: '1' | 'N'
  } | null>(null)
  const referenciaCanvas = useRef<HTMLDivElement | null>(null)

  const entidades = documento.entidades
  const relacionamentos = documento.relacionamentos
  const entidadeSelecionada =
    selecao?.tipo === 'entidade'
      ? entidades.find((e) => e.id === selecao.id) ?? null
      : null
  const relSelecionado =
    selecao?.tipo === 'relacionamento'
      ? relacionamentos.find((r) => r.id === selecao.id) ?? null
      : null

  useEffect(() => {
    setSelecao(null)
    setModoConexao(false)
    setOrigemConexao(null)
    setNovoRel(null)
  }, [modeloId])

  const substituirEntidade = (nova: EntidadeModelo) => {
    onChange({
      ...documento,
      entidades: entidades.map((e) => (e.id === nova.id ? nova : e)),
    })
  }

  const criarEntidade = () => {
    const deslocamento = entidades.length * 36
    const entidade: EntidadeModelo = {
      id: novoId('e'),
      nome: `Entidade ${entidades.length + 1}`,
      tipo: 'forte',
      x: 60 + deslocamento,
      y: 50 + (deslocamento % 240),
      atributos: [],
    }
    onChange({ ...documento, entidades: [...entidades, entidade] })
    setSelecao({ tipo: 'entidade', id: entidade.id })
  }

  const apagarEntidade = (id: string) => {
    onChange({
      ...documento,
      entidades: entidades.filter((e) => e.id !== id),
      relacionamentos: relacionamentos.filter(
        (r) => r.entidade_a !== id && r.entidade_b !== id,
      ),
    })
    if (origemConexao === id) setOrigemConexao(null)
    setSelecao(null)
  }

  const apagarRelacionamento = (id: string) => {
    onChange({
      ...documento,
      relacionamentos: relacionamentos.filter((r) => r.id !== id),
    })
    setSelecao(null)
  }

  const iniciarArraste = (
    evento: PointerEventReact<HTMLDivElement>,
    entidade: EntidadeModelo,
  ) => {
    if (modoConexao) return
    evento.preventDefault()
    ;(evento.currentTarget as HTMLElement).setPointerCapture(evento.pointerId)
    const retangulo = referenciaCanvas.current?.getBoundingClientRect()
    setArraste({
      id: entidade.id,
      dx: evento.clientX - (retangulo?.left ?? 0) - entidade.x,
      dy: evento.clientY - (retangulo?.top ?? 0) - entidade.y,
    })
    setSelecao({ tipo: 'entidade', id: entidade.id })
  }

  const moverArraste = (evento: PointerEventReact<HTMLDivElement>) => {
    if (!arraste) return
    const retangulo = referenciaCanvas.current?.getBoundingClientRect()
    const x = Math.max(0, evento.clientX - (retangulo?.left ?? 0) - arraste.dx)
    const y = Math.max(0, evento.clientY - (retangulo?.top ?? 0) - arraste.dy)
    const alvo = entidades.find((e) => e.id === arraste.id)
    if (alvo) substituirEntidade({ ...alvo, x, y })
  }

  const terminarArraste = () => setArraste(null)

  const clicarEntidade = (id: string) => {
    if (!modoConexao) {
      setSelecao({ tipo: 'entidade', id })
      return
    }
    if (!origemConexao) {
      setOrigemConexao(id)
      setSelecao({ tipo: 'entidade', id })
      return
    }

    setNovoRel({
      entidade_a: origemConexao,
      entidade_b: id,
      nome: 'relaciona-se',
      card_a: 'N',
      card_b: '1',
    })
    setModoConexao(false)
    setOrigemConexao(null)
  }

  const confirmarRelacionamento = () => {
    if (!novoRel) return
    const rel: RelacionamentoModelo = {
      id: novoId('r'),
      nome: novoRel.nome.trim() || 'relaciona-se',
      entidade_a: novoRel.entidade_a,
      entidade_b: novoRel.entidade_b,
      card_a: novoRel.card_a,
      card_b: novoRel.card_b,
      atributos: [],
    }
    onChange({
      ...documento,
      relacionamentos: [...relacionamentos, rel],
    })
    setNovoRel(null)
    setSelecao({ tipo: 'relacionamento', id: rel.id })
  }

  const teclaDelete = (evento: KeyboardEvent<HTMLDivElement>) => {
    if (evento.key !== 'Delete' || !selecao || arraste) return
    evento.preventDefault()
    if (selecao.tipo === 'entidade') apagarEntidade(selecao.id)
    else apagarRelacionamento(selecao.id)
  }

  const nomeEntidade = (id: string) =>
    entidades.find((e) => e.id === id)?.nome ?? '?'

  return (
    <div className={estilos.editorGrade}>
      <div
        ref={referenciaCanvas}
        className={estilos.canvas}
        tabIndex={0}
        onKeyDown={teclaDelete}
        onPointerMove={moverArraste}
        onPointerUp={terminarArraste}
        onPointerCancel={terminarArraste}
        role="application"
        aria-label="Canvas do modelo conceitual — arraste as entidades e use o painel para editar"
      >
        <svg
          className={estilos.linhas}
          width={2200}
          height={1500}
          aria-hidden="true"
        >
          {relacionamentos.map((rel) => {
            const ea = entidades.find((e) => e.id === rel.entidade_a)
            const eb = entidades.find((e) => e.id === rel.entidade_b)
            if (!ea || !eb) return null
            const pa = pontoBorda(ea, centro(eb).cx, centro(eb).cy)
            const pb = pontoBorda(eb, centro(ea).cx, centro(ea).cy)
            const ativo = selecao?.id === rel.id
            return (
              <g
                key={rel.id}
                className={estilos.grupoLinha}
                onPointerDown={() =>
                  setSelecao({ tipo: 'relacionamento', id: rel.id })
                }
              >
                <line
                  x1={pa.x}
                  y1={pa.y}
                  x2={pb.x}
                  y2={pb.y}
                  className={
                    ativo
                      ? `${estilos.linha} ${estilos.linhaAtiva}`
                      : estilos.linha
                  }
                />
                <circle
                  cx={(pa.x + pb.x) / 2}
                  cy={(pa.y + pb.y) / 2}
                  r={3}
                  className={estilos.pontoLinha}
                />
                <text
                  x={(pa.x + pb.x) / 2 + 8}
                  y={(pa.y + pb.y) / 2 - 8}
                  className={estilos.rotuloLinha}
                >
                  {rel.nome} · {rel.card_a}:{rel.card_b}
                </text>
              </g>
            )
          })}
        </svg>

        {entidades.map((entidade) => {
          const ativa =
            selecao?.tipo === 'entidade' && selecao.id === entidade.id
          const origem = origemConexao === entidade.id
          return (
            <div
              key={entidade.id}
              className={[
                estilos.caixaEntidade,
                ativa ? estilos.caixaAtiva : '',
                origem ? estilos.caixaConectando : '',
                entidade.tipo === 'fraca' ? estilos.caixaFraca : '',
              ]
                .filter(Boolean)
                .join(' ')}
              style={{ left: entidade.x, top: entidade.y }}
              onPointerDown={(e) => iniciarArraste(e, entidade)}
              onClick={() => clicarEntidade(entidade.id)}
            >
              <div className={estilos.cabecaEntidade}>
                <span className={estilos.nomeEntidade}>{entidade.nome}</span>
                {entidade.tipo === 'fraca' && (
                  <span className={estilos.badgeFraca}>fraca</span>
                )}
              </div>
              <ul className={estilos.listaAtributos}>
                {entidade.atributos.map((attr) => (
                  <li
                    key={attr.id}
                    className={[
                      estilos.chipAtributo,
                      attr.pai ? estilos.chipSub : '',
                      attr.classe === 'chave' || attr.classe === 'chave_parcial'
                        ? estilos.chipChave
                        : '',
                      attr.classe === 'multivalorado'
                        ? estilos.chipMulti
                        : '',
                      attr.classe === 'derivado'
                        ? estilos.chipDerivado
                        : '',
                      attr.classe === 'composto'
                        ? estilos.chipComposto
                        : '',
                    ]
                      .filter(Boolean)
                      .join(' ')}
                  >
                    {attr.pai ? '↳ ' : ''}
                    {attr.nome}
                    <em className={estilos.rotuloClasse}>
                      {ROTULO_CLASSE[attr.classe]}
                    </em>
                  </li>
                ))}
              </ul>
            </div>
          )
        })}

        {entidades.length === 0 && (
          <p className={estilos.canvasVazio}>
            Canvas vazio — use “Nova entidade” para começar o modelo.
          </p>
        )}
      </div>

      <div className={estilos.painelLateral}>
        <div className={estilos.painelAcoes}>
          <Botao variante="primario" onClick={criarEntidade}>
            <Plus size={16} aria-hidden="true" /> Nova entidade
          </Botao>
          <Botao
            variante={modoConexao ? 'primario' : 'secundario'}
            disabled={entidades.length < 2}
            onClick={() => {
              setModoConexao(!modoConexao)
              setOrigemConexao(null)
            }}
          >
            {modoConexao
              ? origemConexao
                ? 'Clique na 2ª entidade…'
                : 'Clique na 1ª entidade…'
              : 'Relacionar'}
          </Botao>
          <Botao
            variante="perigo"
            disabled={!selecao}
            onClick={() => {
              if (!selecao) return
              if (selecao.tipo === 'entidade') apagarEntidade(selecao.id)
              else apagarRelacionamento(selecao.id)
            }}
          >
            <Trash2 size={16} aria-hidden="true" /> Apagar
          </Botao>
        </div>
        {modoConexao && origemConexao && (
          <p className={estilos.dicaConexao}>
            Conectando de <strong>{nomeEntidade(origemConexao)}</strong> —
            clique na outra entidade (ou nela mesma, para autorelação).
          </p>
        )}

        {!selecao && (
          <p className={estilos.painelVazio}>
            Selecione uma entidade ou linha para editar. Delete apaga o que
            está selecionado.
          </p>
        )}

        {entidadeSelecionada && (
          <EditorEntidade
            entidade={entidadeSelecionada}
            onChange={substituirEntidade}
          />
        )}

        {relSelecionado && (
          <EditorRelacionamento
            rel={relSelecionado}
            nomeA={nomeEntidade(relSelecionado.entidade_a)}
            nomeB={nomeEntidade(relSelecionado.entidade_b)}
            onChange={(novo) =>
              onChange({
                ...documento,
                relacionamentos: relacionamentos.map((r) =>
                  r.id === novo.id ? novo : r,
                ),
              })
            }
          />
        )}

        {novoRel && (
          <div className={estilos.painelEdicao}>
            <h4 className={estilos.painelTitulo}>Novo relacionamento</h4>
            <p className={estilos.painelLinha}>
              <strong>{nomeEntidade(novoRel.entidade_a)}</strong> →{' '}
              <strong>{nomeEntidade(novoRel.entidade_b)}</strong>
            </p>
            <label className={estilos.campo}>
              Nome
              <input
                className={estilos.campoTexto}
                value={novoRel.nome}
                onChange={(e) =>
                  setNovoRel({ ...novoRel, nome: e.target.value })
                }
              />
            </label>
            <div className={estilos.linhaCards}>
              <label className={estilos.campo}>
                Card. A
                <select
                  className={estilos.campoTexto}
                  value={novoRel.card_a}
                  onChange={(e) =>
                    setNovoRel({
                      ...novoRel,
                      card_a: e.target.value === 'N' ? 'N' : '1',
                    })
                  }
                >
                  <option value="1">1</option>
                  <option value="N">N</option>
                </select>
              </label>
              <label className={estilos.campo}>
                Card. B
                <select
                  className={estilos.campoTexto}
                  value={novoRel.card_b}
                  onChange={(e) =>
                    setNovoRel({
                      ...novoRel,
                      card_b: e.target.value === 'N' ? 'N' : '1',
                    })
                  }
                >
                  <option value="1">1</option>
                  <option value="N">N</option>
                </select>
              </label>
            </div>
            <div className={estilos.painelBotoes}>
              <Botao variante="primario" onClick={confirmarRelacionamento}>
                Criar
              </Botao>
              <Botao variante="secundario" onClick={() => setNovoRel(null)}>
                <X size={16} aria-hidden="true" /> Cancelar
              </Botao>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

function EditorEntidade({
  entidade,
  onChange,
}: {
  entidade: EntidadeModelo
  onChange: (entidade: EntidadeModelo) => void
}) {
  const [nomeAttr, setNomeAttr] = useState('')
  const [classeAttr, setClasseAttr] = useState<ClasseAtributo>('simples')
  const [paiAttr, setPaiAttr] = useState('')
  const compostos = entidade.atributos.filter((a) => a.classe === 'composto')

  const adicionarAtributo = () => {
    const nome = nomeAttr.trim()
    if (!nome) return
    const paiValido =
      classeAttr === 'composto'
        ? null
        : paiAttr && compostos.some((c) => c.id === paiAttr)
          ? paiAttr
          : null
    const attr: AtributoModelo = {
      id: novoId('a'),
      nome,
      classe: classeAttr,
      pai: paiValido,
    }
    onChange({ ...entidade, atributos: [...entidade.atributos, attr] })
    setNomeAttr('')
    setPaiAttr('')
  }

  return (
    <div className={estilos.painelEdicao}>
      <h4 className={estilos.painelTitulo}>Entidade</h4>
      <label className={estilos.campo}>
        Nome
        <input
          className={estilos.campoTexto}
          value={entidade.nome}
          onChange={(e) => onChange({ ...entidade, nome: e.target.value })}
        />
      </label>
      <label className={estilos.campo}>
        Tipo
        <select
          className={estilos.campoTexto}
          value={entidade.tipo}
          onChange={(e) =>
            onChange({
              ...entidade,
              tipo: e.target.value === 'fraca' ? 'fraca' : 'forte',
            })
          }
        >
          <option value="forte">forte</option>
          <option value="fraca">fraca (identificada por outra)</option>
        </select>
      </label>
      <p className={estilos.painelSubtitulo}>Atributos</p>
      <ul className={estilos.listaEdicao}>
        {entidade.atributos.map((attr) => (
          <li key={attr.id} className={estilos.itemEdicao}>
            {attr.pai ? '↳ ' : ''}
            <input
              className={estilos.itemNome}
              value={attr.nome}
              aria-label={`Nome do atributo ${attr.nome}`}
              onChange={(e) =>
                onChange({
                  ...entidade,
                  atributos: entidade.atributos.map((a) =>
                    a.id === attr.id ? { ...a, nome: e.target.value } : a,
                  ),
                })
              }
            />
            <select
              className={estilos.itemClasse}
              value={attr.classe}
              aria-label={`Classe do atributo ${attr.nome}`}
              onChange={(e) =>
                onChange({
                  ...entidade,
                  atributos: entidade.atributos.map((a) =>
                    a.id === attr.id
                      ? { ...a, classe: e.target.value as ClasseAtributo }
                      : a,
                  ),
                })
              }
            >
              {CLASSES.map((c) => (
                <option key={c} value={c}>
                  {ROTULO_CLASSE[c]}
                </option>
              ))}
            </select>
            <button
              type="button"
              className={estilos.itemApagar}
              aria-label={`Apagar atributo ${attr.nome}`}
              onClick={() =>
                onChange({
                  ...entidade,
                  atributos: entidade.atributos
                    .filter((a) => a.id !== attr.id)
                    .map((a) => (a.pai === attr.id ? { ...a, pai: null } : a)),
                })
              }
            >
              <X size={14} aria-hidden="true" />
            </button>
          </li>
        ))}
      </ul>
      <div className={estilos.linhaNovo}>
        <input
          className={estilos.campoTexto}
          placeholder="novo atributo"
          value={nomeAttr}
          onChange={(e) => setNomeAttr(e.target.value)}
          onKeyDown={(e: KeyboardEvent<HTMLInputElement>) => {
            if (e.key === 'Enter') adicionarAtributo()
          }}
        />
        <select
          className={estilos.itemClasse}
          value={classeAttr}
          aria-label="Classe do novo atributo"
          onChange={(e) => setClasseAttr(e.target.value as ClasseAtributo)}
        >
          {CLASSES.map((c) => (
            <option key={c} value={c}>
              {ROTULO_CLASSE[c]}
            </option>
          ))}
        </select>
        <Botao variante="secundario" onClick={adicionarAtributo}>
          <Plus size={14} aria-hidden="true" />
        </Botao>
      </div>
      {compostos.length > 0 && (
        <label className={estilos.campo}>
          Sub-atributo de (opcional — composto)
          <select
            className={estilos.campoTexto}
            value={paiAttr}
            onChange={(e) => setPaiAttr(e.target.value)}
          >
            <option value="">— raiz —</option>
            {compostos.map((c) => (
              <option key={c.id} value={c.id}>
                {c.nome}
              </option>
            ))}
          </select>
        </label>
      )}
    </div>
  )
}

function EditorRelacionamento({
  rel,
  nomeA,
  nomeB,
  onChange,
}: {
  rel: RelacionamentoModelo
  nomeA: string
  nomeB: string
  onChange: (rel: RelacionamentoModelo) => void
}) {
  const [nomeAttr, setNomeAttr] = useState('')

  const adicionarAtributo = () => {
    const nome = nomeAttr.trim()
    if (!nome) return
    onChange({
      ...rel,
      atributos: [
        ...rel.atributos,
        { id: novoId('a'), nome, classe: 'simples', pai: null },
      ],
    })
    setNomeAttr('')
  }

  return (
    <div className={estilos.painelEdicao}>
      <h4 className={estilos.painelTitulo}>Relacionamento</h4>
      <label className={estilos.campo}>
        Nome
        <input
          className={estilos.campoTexto}
          value={rel.nome}
          onChange={(e) => onChange({ ...rel, nome: e.target.value })}
        />
      </label>
      <div className={estilos.linhaCards}>
        <label className={estilos.campo}>
          {nomeA} (A)
          <select
            className={estilos.campoTexto}
            value={rel.card_a}
            onChange={(e) =>
              onChange({ ...rel, card_a: e.target.value === 'N' ? 'N' : '1' })
            }
          >
            <option value="1">1</option>
            <option value="N">N</option>
          </select>
        </label>
        <label className={estilos.campo}>
          {nomeB} (B)
          <select
            className={estilos.campoTexto}
            value={rel.card_b}
            onChange={(e) =>
              onChange({ ...rel, card_b: e.target.value === 'N' ? 'N' : '1' })
            }
          >
            <option value="1">1</option>
            <option value="N">N</option>
          </select>
        </label>
      </div>
      <p className={estilos.painelSubtitulo}>Atributos do relacionamento</p>
      <ul className={estilos.listaEdicao}>
        {rel.atributos.map((attr) => (
          <li key={attr.id} className={estilos.itemEdicao}>
            <input
              className={estilos.itemNome}
              value={attr.nome}
              aria-label={`Nome do atributo ${attr.nome}`}
              onChange={(e) =>
                onChange({
                  ...rel,
                  atributos: rel.atributos.map((a) =>
                    a.id === attr.id ? { ...a, nome: e.target.value } : a,
                  ),
                })
              }
            />
            <select
              className={estilos.itemClasse}
              value={attr.classe}
              aria-label={`Classe do atributo ${attr.nome}`}
              onChange={(e) =>
                onChange({
                  ...rel,
                  atributos: rel.atributos.map((a) =>
                    a.id === attr.id
                      ? { ...a, classe: e.target.value as ClasseAtributo }
                      : a,
                  ),
                })
              }
            >
              {CLASSES.map((c) => (
                <option key={c} value={c}>
                  {ROTULO_CLASSE[c]}
                </option>
              ))}
            </select>
            <button
              type="button"
              className={estilos.itemApagar}
              aria-label={`Apagar atributo ${attr.nome}`}
              onClick={() =>
                onChange({
                  ...rel,
                  atributos: rel.atributos.filter((a) => a.id !== attr.id),
                })
              }
            >
              <X size={14} aria-hidden="true" />
            </button>
          </li>
        ))}
      </ul>
      <div className={estilos.linhaNovo}>
        <input
          className={estilos.campoTexto}
          placeholder="novo atributo"
          value={nomeAttr}
          onChange={(e) => setNomeAttr(e.target.value)}
          onKeyDown={(e: KeyboardEvent<HTMLInputElement>) => {
            if (e.key === 'Enter') adicionarAtributo()
          }}
        />
        <Botao variante="secundario" onClick={adicionarAtributo}>
          <Plus size={14} aria-hidden="true" />
        </Botao>
      </div>
    </div>
  )
}
