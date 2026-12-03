import { useCallback, useEffect, useRef, useState } from 'react'
import { apiChamada } from '../api/cliente'
import { SpellCheck } from 'lucide-react'
import estilos from './EditorRico.module.css'

export interface LinhaCorrecao {
  palavra: string
  sugestoes: string[]
}

export interface EditorRicoProps {
  valorInicial?: string

  placeholder?: string

  ariaLabel?: string

  desabilitado?: boolean

  aoMudarConteudo?: (texto: string) => void

  painelVisivel?: boolean
}

const TOOLBAR_BOTOES: Array<{
  comando:
    | 'bold'
    | 'italic'
    | 'underline'
    | 'strikeThrough'
    | 'insertUnorderedList'
    | 'insertOrderedList'
    | 'formatBlock'
  tag: string | null
  rotulo: string
}> = [
  { comando: 'bold', tag: null, rotulo: 'Negrito' },
  { comando: 'italic', tag: null, rotulo: 'Itálico' },
  { comando: 'underline', tag: null, rotulo: 'Sublinhado' },
  { comando: 'strikeThrough', tag: null, rotulo: 'Riscado' },
  { comando: 'insertUnorderedList', tag: null, rotulo: 'Lista com marcadores' },
  { comando: 'insertOrderedList', tag: null, rotulo: 'Lista numerada' },
  { comando: 'formatBlock', tag: 'blockquote', rotulo: 'Citação' },
  { comando: 'formatBlock', tag: 'pre', rotulo: 'Código' },
]

export default function EditorRico({
  valorInicial = '',
  placeholder = 'Escreva o que aconteceu hoje no projeto...',
  ariaLabel = 'Corpo da entrada do diário',
  desabilitado = false,
  aoMudarConteudo,
  painelVisivel = true,
}: EditorRicoProps) {
  const ref = useRef<HTMLDivElement>(null)
  const valorInicialRef = useRef(valorInicial)
  const [correcoes, setCorrecoes] = useState<LinhaCorrecao[]>([])
  const [verificando, setVerificando] = useState(false)
  const [desatualizado, setDesatualizado] = useState(false)
  const [verificado, setVerificado] = useState(false)

  useEffect(() => {
    if (ref.current) {
      ref.current.innerHTML = valorInicialRef.current
    }
  }, [])

  const obterTextoPuro = useCallback((): string => {
    return ref.current?.innerText ?? ref.current?.textContent ?? ''
  }, [])

  const notificarMudanca = useCallback(() => {
    if (aoMudarConteudo) {
      aoMudarConteudo(ref.current?.innerHTML ?? '')
    }
    setDesatualizado(true)
  }, [aoMudarConteudo])

  const aplicarComando = useCallback(
    (comando: string, valor?: string) => {
      if (desabilitado) return
      ref.current?.focus()
      document.execCommand(comando, false, valor ?? undefined)
      ref.current?.focus()
      notificarMudanca()
    },
    [desabilitado, notificarMudanca],
  )

  const comandoAtivo = useCallback(
    (comando: string): boolean => {
      try {
        return document.queryCommandState(comando)
      } catch {
        return false
      }
    },
    [],
  )

  const verificarOrtografia = useCallback(async () => {
    if (desabilitado) return
    const texto = obterTextoPuro()
    if (!texto.trim()) {
      setCorrecoes([])
      setVerificado(true)
      setDesatualizado(false)
      return
    }
    setVerificando(true)
    try {
      const resposta = await apiChamada<{ erros: LinhaCorrecao[] }>(
        '/api/luna/correcao',
        { metodo: 'POST', corpo: { texto } },
      )
      setCorrecoes(resposta.erros ?? [])
      setVerificado(true)
      setDesatualizado(false)
    } catch {
      setCorrecoes([])
      setVerificado(true)
      setDesatualizado(false)
    } finally {
      setVerificando(false)
    }
  }, [desabilitado, obterTextoPuro])

  const aplicarSugestao = useCallback(
    (palavra: string, sugestao: string) => {
      if (!ref.current) return
      const corpo = ref.current
      const walker = document.createTreeWalker(
        corpo,
        NodeFilter.SHOW_TEXT,
        null,
      )
      let noTexto: Node | null = walker.currentNode
      let alvo: Node | null = null
      while (noTexto) {
        const trecho = noTexto.textContent ?? ''
        const indice = trecho.indexOf(palavra)
        if (indice !== -1) {
          alvo = noTexto
          break
        }
        noTexto = walker.nextNode()
      }
      if (!alvo || !(alvo instanceof Text)) return

      const indiceNo = alvo.textContent.indexOf(palavra)
      alvo.splitText(indiceNo)
      const nodoPalavra = alvo as Text
      const resto = nodoPalavra.splitText(palavra.length)
      const nodoSugestao = document.createTextNode(sugestao)
      nodoPalavra.parentNode?.replaceChild(nodoSugestao, nodoPalavra)
      if (resto) {
        nodoSugestao.parentNode?.insertBefore(resto, nodoSugestao.nextSibling)
      }

      corpo.focus()
      setDesatualizado(true)
      notificarMudanca()
    },
    [notificarMudanca],
  )

  const rotuloSpellCheck = verificado ? 'Reverificar' : 'Verificar ortografia'
  const ariaSpellCheck = verificado
    ? 'Reverificar ortografia do diário'
    : 'Verificar ortografia do diário'

  const linhasPainel = correcoes.map((erro) => (
    <div key={erro.palavra} className={estilos.linhaCorrecao}>
      <span className={estilos.palavra}>{erro.palavra}</span>
      <div className={estilos.chips}>
        {erro.sugestoes.map((sugestao) => (
          <button
            key={sugestao}
            type="button"
            className={estilos.chip}
            aria-label={`Substituir ${erro.palavra} por ${sugestao}`}
            onClick={() => void aplicarSugestao(erro.palavra, sugestao)}
          >
            {sugestao}
          </button>
        ))}
      </div>
    </div>
  ))

  const temPlaceholder = !valorInicial

  return (
    <div className={estilos.wrapper}>
      <div className={estilos.toolbar}>
        <div className={estilos.grupoBotoes}>
          {TOOLBAR_BOTOES.map(({ comando, tag, rotulo }) => {
            const ativo = comandoAtivo(comando)
            return (
              <button
                key={`${comando}-${tag ?? 'inline'}`}
                type="button"
                className={`${estilos.botaoToolbar} ${
                  ativo ? estilos.ativo : ''
                }}`}
                aria-label={rotulo}
                aria-pressed={ativo}
                disabled={desabilitado}
                onClick={() => {
                  if (tag) {
                    aplicarComando(comando, tag)
                  } else {
                    aplicarComando(comando)
                  }
                }}
              >
                <span aria-hidden="true">{iconeComando(comando)}</span>
                {rotulo}
              </button>
            )
          })}
        </div>

        <button
          type="button"
          className={estilos.botaoSpellCheck}
          aria-label={ariaSpellCheck}
          disabled={desabilitado || verificando}
          onClick={() => void verificarOrtografia()}
        >
          <SpellCheck size={14} aria-hidden="true" />
          {verificando ? '…' : rotuloSpellCheck}
        </button>
      </div>

      <div
        ref={ref}
        className={estilos.areaEdicao}
        contentEditable={!desabilitado}
        role="textbox"
        aria-label={ariaLabel}
        aria-multiline="true"
        onInput={notificarMudanca}
        onBlur={notificarMudanca}
        data-placeholder={temPlaceholder ? placeholder : ''}
      />

      {painelVisivel && verificado && (
        <div
          className={`${estilos.painelCorrecao} ${
            desatualizado ? estilos.desatualizado : ''
          }`}
        >
          <div className={estilos.cabecalhoPainel}>
            <span className={estilos.tituloPainel}>Correção ortográfica</span>
            {desatualizado && (
              <span className={estilos.hintDesatualizado}>
                (desatualizado — reverificar)
              </span>
            )}
          </div>
          {correcoes.length === 0 ? (
            <p className={estilos.semErros}>
              Nenhum erro de ortografia encontrado.
            </p>
          ) : (
            <>
              <p className={estilos.contagemErros}>
                {correcoes.length} palavra(s) com possível erro
              </p>
              {linhasPainel}
            </>
          )}
        </div>
      )}
    </div>
  )
}

function iconeComando(comando: string): string {
  switch (comando) {
    case 'bold': return 'B'
    case 'italic': return 'I'
    case 'underline': return 'U'
    case 'strikeThrough': return 'S'
    case 'insertUnorderedList': return '⋮•'
    case 'insertOrderedList': return '1.'
    case 'formatBlock': return '❝'
    default: return ''
  }
}
