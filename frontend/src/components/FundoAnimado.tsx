import { useMemo } from 'react'
import type { LucideIcon } from 'lucide-react'
import {
  Atom,
  Braces,
  Cpu,
  Orbit,
  Rocket,
  Satellite,
  Sparkles,
  Telescope,
} from 'lucide-react'
import estilos from './FundoAnimado.module.css'

interface IconeFlutuante {
  icone: LucideIcon
  topo: string
  esquerda: string
  tamanho: number
  opacidade: number
  duracao: string
  atraso: string
  inclinacao: number
}

const ICONES: IconeFlutuante[] = [
  { icone: Satellite, topo: '12%', esquerda: '6%', tamanho: 26, opacidade: 0.14, duracao: '17s', atraso: '0s', inclinacao: -12 },
  { icone: Rocket, topo: '24%', esquerda: '88%', tamanho: 30, opacidade: 0.12, duracao: '21s', atraso: '-4s', inclinacao: 14 },
  { icone: Atom, topo: '68%', esquerda: '10%', tamanho: 34, opacidade: 0.11, duracao: '24s', atraso: '-9s', inclinacao: 8 },
  { icone: Orbit, topo: '80%', esquerda: '82%', tamanho: 28, opacidade: 0.13, duracao: '15s', atraso: '-2s', inclinacao: -10 },
  { icone: Cpu, topo: '46%', esquerda: '94%', tamanho: 22, opacidade: 0.10, duracao: '19s', atraso: '-11s', inclinacao: 10 },
  { icone: Braces, topo: '55%', esquerda: '3%', tamanho: 22, opacidade: 0.12, duracao: '23s', atraso: '-6s', inclinacao: -8 },
  { icone: Sparkles, topo: '8%', esquerda: '72%', tamanho: 20, opacidade: 0.15, duracao: '14s', atraso: '-7s', inclinacao: 6 },
  { icone: Telescope, topo: '88%', esquerda: '48%', tamanho: 26, opacidade: 0.11, duracao: '26s', atraso: '-13s', inclinacao: -14 },
]

interface Estrela {
  topo: string
  esquerda: string
  tamanho: number
  duracao: string
  atraso: string
  opacidade: number
}

function sortearEstrelas(quantidade: number): Estrela[] {
  const estrelas: Estrela[] = []
  for (let i = 0; i < quantidade; i += 1) {
    estrelas.push({
      topo: `${Math.random() * 100}%`,
      esquerda: `${Math.random() * 100}%`,
      tamanho: Math.random() < 0.82 ? 2 : Math.random() < 0.6 ? 3 : 4,
      duracao: `${2.4 + Math.random() * 4.2}s`,
      atraso: `-${Math.random() * 6}s`,
      opacidade: 0.25 + Math.random() * 0.55,
    })
  }
  return estrelas
}

export function FundoAnimado() {
  const estrelas = useMemo(() => sortearEstrelas(36), [])

  return (
    <div className={estilos.fundo} aria-hidden="true">

      <span className={`${estilos.nebulosa} ${estilos.nebulosaVerde}`} />
      <span className={`${estilos.nebulosa} ${estilos.nebulosaAzul}`} />
      <span className={`${estilos.nebulosa} ${estilos.nebulosaNoite}`} />

      {estrelas.map((estrela, indice) => (
        <span
          key={`estrela-${indice}`}
          className={estilos.estrela}
          style={{
            top: estrela.topo,
            left: estrela.esquerda,
            width: estrela.tamanho,
            height: estrela.tamanho,
            opacity: estrela.opacidade,
            animationDuration: estrela.duracao,
            animationDelay: estrela.atraso,
          }}
        />
      ))}

      <span className={`${estilos.cometa} ${estilos.cometaUm}`} />
      <span className={`${estilos.cometa} ${estilos.cometaDois}`} />

      {ICONES.map((item) => {
        const Icone = item.icone
        return (
          <span
            key={item.esquerda + item.topo}
            className={estilos.iconeFlutuante}
            style={{
              top: item.topo,
              left: item.esquerda,
              animationDuration: item.duracao,
              animationDelay: item.atraso,
              opacity: item.opacidade,
            }}
          >
            <Icone
              size={item.tamanho}
              strokeWidth={1.6}
              style={{ transform: `rotate(${item.inclinacao}deg)` }}
            />
          </span>
        )
      })}
    </div>
  )
}
