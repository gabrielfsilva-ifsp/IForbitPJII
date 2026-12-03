import { memo, useCallback, useEffect, useId, useRef, useState } from 'react'
import { FRASES_CLIQUE, FRASES_PADRAO, escolherFala } from './orbit/falas'
import { OrbitSvg } from './orbit/OrbitSvg'
import { useOlharOrbit } from './orbit/useOlharOrbit'
import { useMediaPreference } from '../hooks/useMediaPreference'
import type { ExpressaoOrbit, MascoteOrbitProps } from './orbit/tipos'
import estilos from './MascoteOrbit.module.css'

export type { ExpressaoOrbit, ModoOrbit } from './orbit/tipos'

const REACOES: ExpressaoOrbit[] = ['surpreso', 'apaixonado', 'brincalhao']

type Temporizador = 'entrada' | 'saida' | 'reacao' | 'giro'

function MascoteOrbitComponent({
  expressao = 'feliz',
  frases,
  modo = 'canto',
  tamanho,
}: MascoteOrbitProps) {
  const [fala, setFala] = useState<string | null>(null)
  const [falaInterativa, setFalaInterativa] = useState(false)
  const [reacao, setReacao] = useState<ExpressaoOrbit | null>(null)
  const [girando, setGirando] = useState(false)
  const referencia = useRef<HTMLDivElement>(null)
  const repertorioInicial = useRef(frases)
  const ultimaFalaClique = useRef<string | null>(null)
  const temporizadores = useRef<Record<Temporizador, number | null>>({
    entrada: null,
    saida: null,
    reacao: null,
    giro: null,
  })
  const movimentoReduzido = useMediaPreference('(prefers-reduced-motion: reduce)')
  const olharAtivo = useOlharOrbit(referencia, movimentoReduzido)
  const instancia = useId()
  const sementePiscar = Array.from(instancia).reduce(
    (total, caractere) => (total * 31 + caractere.charCodeAt(0)) % 280,
    0,
  )
  const duracaoPiscar = `${3.6 + sementePiscar / 100}s`

  const limparTemporizador = useCallback((nome: Temporizador) => {
    const atual = temporizadores.current[nome]
    if (atual !== null) window.clearTimeout(atual)
    temporizadores.current[nome] = null
  }, [])

  useEffect(() => () => {
    for (const nome of ['entrada', 'saida', 'reacao', 'giro'] as const) {
      const atual = temporizadores.current[nome]
      if (atual !== null) window.clearTimeout(atual)
    }
  }, [])

  useEffect(() => {
    if (!movimentoReduzido) return
    for (const nome of ['entrada', 'saida', 'reacao', 'giro'] as const) {
      limparTemporizador(nome)
    }
  }, [movimentoReduzido, limparTemporizador])

  const mostrarFala = useCallback((texto: string | null, atraso: number, interativa: boolean) => {
    limparTemporizador('entrada')
    limparTemporizador('saida')
    temporizadores.current.entrada = window.setTimeout(() => {
      setFala(texto)
      setFalaInterativa(interativa)
      temporizadores.current.saida = window.setTimeout(() => {
        setFala(null)
        setFalaInterativa(false)
      }, 5000)
    }, atraso)
  }, [limparTemporizador])

  useEffect(() => {
    if (movimentoReduzido) return
    const repertorio = repertorioInicial.current?.length
      ? repertorioInicial.current
      : FRASES_PADRAO
    mostrarFala(escolherFala(repertorio), 900, false)
  }, [mostrarFala, movimentoReduzido])

  const aoClicar = useCallback(() => {
    const texto = escolherFala(FRASES_CLIQUE, ultimaFalaClique.current)
    ultimaFalaClique.current = texto
    limparTemporizador('reacao')
    limparTemporizador('giro')
    if (movimentoReduzido) {
      limparTemporizador('entrada')
      limparTemporizador('saida')
      setFala(texto)
      setFalaInterativa(true)
      return
    }
    mostrarFala(texto, 0, true)
    setReacao(escolherFala(REACOES, reacao))
    setGirando(true)
    temporizadores.current.giro = window.setTimeout(() => setGirando(false), 700)
    temporizadores.current.reacao = window.setTimeout(() => setReacao(null), 2800)
  }, [limparTemporizador, mostrarFala, movimentoReduzido, reacao])

  const classesCorpo = [
    estilos.envolto,
    modo === 'hero' ? estilos.hero : estilos.canto,
    girando && !movimentoReduzido ? estilos.girando : '',
  ].filter(Boolean).join(' ')
  const tamanhoFinal = tamanho ?? (modo === 'hero' ? 190 : 116)

  return (
    <div className={classesCorpo} ref={referencia}>
      <span className={estilos.palcoFala} aria-live={falaInterativa && fala ? 'polite' : 'off'}>
        {fala ? (
          <span className={estilos.balao}>
            {fala}
            <span className={estilos.balaoCauda} aria-hidden="true" />
          </span>
        ) : null}
      </span>
      <button
        type="button"
        className={estilos.botaoMascote}
        onClick={aoClicar}
        aria-label="Orbit AI, o mascote do IF Orbit — clique para uma fala"
        title="Orbit AI — clique para conversar"
        style={{ width: tamanhoFinal, height: tamanhoFinal }}
      >
        <OrbitSvg
          expressao={movimentoReduzido ? expressao : reacao ?? expressao}
          duracaoPiscar={duracaoPiscar}
          olharAtivo={!movimentoReduzido && olharAtivo}
        />
      </button>
    </div>
  )
}

export const MascoteOrbit = memo(
  MascoteOrbitComponent,
  (anterior, proximo) => (
    anterior.expressao === proximo.expressao
    && anterior.modo === proximo.modo
    && anterior.tamanho === proximo.tamanho
  ),
)
