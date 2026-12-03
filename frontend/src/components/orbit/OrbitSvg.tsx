import { useId } from 'react'
import type { ExpressaoOrbit } from './tipos'
import estilos from '../MascoteOrbit.module.css'

interface OrbitSvgProps {
  expressao: ExpressaoOrbit
  duracaoPiscar: string
  olharAtivo: boolean
}

export function OrbitSvg({ expressao, duracaoPiscar, olharAtivo }: OrbitSvgProps) {
  const baseId = useId().replace(/[^a-zA-Z0-9_-]/g, '')
  const planetaGrad = `${baseId}-planeta`
  const anelGrad = `${baseId}-anel`
  const planetaClip = `${baseId}-clip`
  const classeExpressao = {
    feliz: estilos.exFeliz,
    empolgado: estilos.exEmpolgado,
    curioso: estilos.exCurioso,
    pensativo: estilos.exPensativo,
    nerd: estilos.exNerd,
    orgulhoso: estilos.exOrgulhoso,
    brincalhao: estilos.exBrincalhao,
    sonolento: estilos.exSonolento,
    focado: estilos.exFocado,
    surpreso: estilos.exSurpreso,
    apaixonado: estilos.exApaixonado,
  }[expressao] ?? estilos.exFeliz

  return (
    <svg
      viewBox="0 0 220 220"
      aria-hidden="true"
      className={`${estilos.svg} ${classeExpressao} ${olharAtivo ? estilos.olharAtivo : ''}`}
    >
      <defs>
        <radialGradient id={planetaGrad} cx="34%" cy="28%" r="85%">
          <stop offset="0%" stopColor="#72D7F8" />
          <stop offset="52%" stopColor="#29B6F6" />
          <stop offset="100%" stopColor="#0D7FB8" />
        </radialGradient>
        <linearGradient id={anelGrad} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0%" stopColor="#39FF14" stopOpacity="0.5" />
          <stop offset="50%" stopColor="#FFE082" stopOpacity="0.9" />
          <stop offset="100%" stopColor="#39FF14" stopOpacity="0.5" />
        </linearGradient>
        <clipPath id={planetaClip}>
          <circle cx="110" cy="112" r="50" />
        </clipPath>
      </defs>
      <circle cx="110" cy="112" r="64" fill="rgba(57, 255, 20, 0.09)" />
      <path className={estilos.estrelaDecor} d="M 22 44 l 2.2 4.6 4.6 2.2 -4.6 2.2 -2.2 4.6 -2.2 -4.6 -4.6 -2.2 4.6 -2.2 Z" fill="#fff" />
      <path className={estilos.estrelaDecorLenta} d="M 192 36 l 1.8 3.8 3.8 1.8 -3.8 1.8 -1.8 3.8 -1.8 -3.8 -3.8 -1.8 3.8 -1.8 Z" fill="#fff" />
      <circle className={estilos.estrelaDecor} cx="196" cy="170" r="2" fill="#fff" opacity="0.7" />
      <circle className={estilos.estrelaDecorLenta} cx="26" cy="176" r="1.6" fill="#fff" opacity="0.6" />
      <g className={estilos.orbitaCometa}>
        <g transform="translate(110, 26)">
          <path d="M 0 -2 Q 14 -1.6 30 0 Q 14 1.6 0 2 Z" fill={`url(#${anelGrad})`} opacity="0.9" />
          <circle cx="0" cy="0" r="3" fill="#ffffff" />
        </g>
      </g>
      <g className={estilos.corpo}>
        <g transform="rotate(-16 110 112)">
          <ellipse cx="110" cy="112" rx="88" ry="24" fill="none" stroke={`url(#${anelGrad})`} strokeWidth="7" opacity="0.35" />
        </g>
        <circle cx="110" cy="112" r="50" fill={`url(#${planetaGrad})`} stroke="rgba(255,255,255,0.18)" strokeWidth="1.5" />
        <g clipPath={`url(#${planetaClip})`}>
          <ellipse cx="88" cy="92" rx="17" ry="11" fill="#45E01F" opacity="0.92" />
          <ellipse cx="126" cy="140" rx="15" ry="10" fill="#45E01F" opacity="0.85" />
          <ellipse cx="132" cy="96" rx="9" ry="6" fill="#45E01F" opacity="0.8" />
          <ellipse cx="76" cy="132" rx="10" ry="7" fill="#45E01F" opacity="0.8" />
          <path d="M 60 112 A 50 50 0 0 0 160 112 A 50 34 0 0 1 60 112" fill="#000000" opacity="0.22" />
        </g>
        <ellipse cx="86" cy="78" rx="16" ry="9" fill="rgba(255,255,255,0.32)" transform="rotate(-24 86 78)" />
        <ellipse className={estilos.blushEsq} cx="74" cy="118" rx="7" ry="4" fill="rgba(57, 255, 20, 0.30)" />
        <ellipse className={estilos.blushDir} cx="146" cy="118" rx="7" ry="4" fill="rgba(57, 255, 20, 0.30)" />
        <g transform="rotate(-16 110 112)">
          <path d="M 22 112 A 88 24 0 0 0 198 112" fill="none" stroke={`url(#${anelGrad})`} strokeWidth="7" strokeLinecap="round" opacity="0.95" />
        </g>
        <g className={estilos.olhos} style={{ animationDuration: duracaoPiscar }}>
          <circle className={estilos.olhoBrancoEsq} cx="88" cy="102" r="13" fill="#ffffff" />
          <circle className={estilos.olhoBrancoDir} cx="132" cy="102" r="13" fill="#ffffff" />
          <g className={estilos.pupilaEsq}>
            <g>
              <circle cx="88" cy="103" r="6.2" fill="#0E1B26" />
              <circle cx="90.4" cy="100.4" r="2.1" fill="#ffffff" opacity="0.95" />
            </g>
          </g>
          <g className={estilos.pupilaDir}>
            <g>
              <circle cx="132" cy="103" r="6.2" fill="#0E1B26" />
              <circle cx="134.4" cy="100.4" r="2.1" fill="#ffffff" opacity="0.95" />
            </g>
          </g>
        </g>
        <g className={estilos.sobrancelhas}>
          <path className={estilos.sobrancelhaEsq} d="M 78 84 Q 88 80 98 84" fill="none" stroke="#0E1B26" strokeWidth="3" strokeLinecap="round" />
          <path className={estilos.sobrancelhaDir} d="M 122 84 Q 132 80 142 84" fill="none" stroke="#0E1B26" strokeWidth="3" strokeLinecap="round" />
        </g>
        <g className={estilos.boca}>
          <path className={estilos.bocaFeliz} d="M 97 126 Q 110 138 123 126" fill="none" stroke="#0E1B26" strokeWidth="4" strokeLinecap="round" />
          <path className={estilos.bocaAberta} d="M 95 124 Q 110 146 125 124 Q 110 132 95 124 Z" fill="#0E1B26" />
          <ellipse className={estilos.bocaO} cx="110" cy="130" rx="5.5" ry="6.5" fill="#0E1B26" />
          <path className={estilos.bocaLinha} d="M 100 130 L 120 130" stroke="#0E1B26" strokeWidth="4" strokeLinecap="round" />
          <ellipse className={estilos.bocaSurpresa} cx="110" cy="131" rx="7" ry="9" fill="#0E1B26" />
          <path className={estilos.lingua} d="M 100 128 Q 110 144 120 128 Q 115 126 110 128 Q 105 126 100 128 Z" fill="#FF7BAC" />
        </g>
        <g className={estilos.olhosFechadosFelizes}>
          <path d="M 76 102 Q 88 90 100 102" fill="none" stroke="#0E1B26" strokeWidth="3.6" strokeLinecap="round" />
          <path d="M 120 102 Q 132 90 144 102" fill="none" stroke="#0E1B26" strokeWidth="3.6" strokeLinecap="round" />
        </g>
        <g className={estilos.olhosSonolentos}>
          <path d="M 76 100 Q 88 106 100 100" fill="none" stroke="#0E1B26" strokeWidth="3.6" strokeLinecap="round" />
          <path d="M 120 100 Q 132 106 144 100" fill="none" stroke="#0E1B26" strokeWidth="3.6" strokeLinecap="round" />
        </g>
        <path className={estilos.olhoWink} d="M 122 102 Q 132 94 142 102" fill="none" stroke="#0E1B26" strokeWidth="3.6" strokeLinecap="round" />
        <g className={estilos.oculos}>
          <rect x="72" y="90" width="32" height="24" rx="10" fill="rgba(57, 255, 20, 0.14)" stroke="#39FF14" strokeWidth="2.5" />
          <rect x="116" y="90" width="32" height="24" rx="10" fill="rgba(57, 255, 20, 0.14)" stroke="#39FF14" strokeWidth="2.5" />
          <path d="M 104 100 L 116 100" stroke="#39FF14" strokeWidth="2.5" />
          <path d="M 72 100 L 64 96" stroke="#39FF14" strokeWidth="2.5" strokeLinecap="round" />
          <path d="M 148 100 L 156 96" stroke="#39FF14" strokeWidth="2.5" strokeLinecap="round" />
        </g>
        <g className={estilos.bolhasPensamento}>
          <circle cx="158" cy="66" r="4" fill="rgba(255,255,255,0.75)" />
          <circle cx="168" cy="54" r="6" fill="rgba(255,255,255,0.75)" />
          <circle cx="182" cy="38" r="8" fill="rgba(255,255,255,0.75)" />
          <text x="182" y="43" fontSize="11" fontWeight="700" textAnchor="middle" fill="#0E1B26">?</text>
        </g>
        <g className={estilos.brilhos}>
          <path d="M 160 78 l 1.6 3.4 3.4 1.6 -3.4 1.6 -1.6 3.4 -1.6 -3.4 -3.4 -1.6 3.4 -1.6 Z" fill="#FFE082" />
          <path d="M 56 66 l 1.3 2.7 2.7 1.3 -2.7 1.3 -1.3 2.7 -1.3 -2.7 -2.7 -1.3 2.7 -1.3 Z" fill="#FFE082" />
        </g>
        <g className={estilos.zzz}>
          <text x="164" y="72" fontSize="16" fontWeight="800" fill="#ffffff" opacity="0.85">Z</text>
          <text x="178" y="56" fontSize="12" fontWeight="800" fill="#ffffff" opacity="0.6">z</text>
          <text x="190" y="44" fontSize="9" fontWeight="800" fill="#ffffff" opacity="0.4">z</text>
        </g>
        <g className={estilos.coracoes}>
          <path className={estilos.coracaoUm} d="M 162 60 c -2.6 -5 -10 -3.4 -10 1.8 0 4 5.4 7 10 10.4 4.6 -3.4 10 -6.4 10 -10.4 0 -5.2 -7.4 -6.8 -10 -1.8 Z" fill="#FF5D8F" />
          <path className={estilos.coracaoDois} d="M 52 84 c -1.8 -3.4 -6.8 -2.3 -6.8 1.2 0 2.7 3.6 4.7 6.8 7 3.2 -2.3 6.8 -4.3 6.8 -7 0 -3.5 -5 -4.6 -6.8 -1.2 Z" fill="#FF5D8F" />
        </g>
        <g className={estilos.olhosCoracao}>
          <path d="M 80 96 c -3 -6 -12 -4 -12 2.4 0 4.6 6.4 8.2 12 12 5.6 -3.8 12 -7.4 12 -12 0 -6.4 -9 -8.4 -12 -2.4 Z" fill="#FF5D8F" />
          <path d="M 120 96 c -3 -6 -12 -4 -12 2.4 0 4.6 6.4 8.2 12 12 5.6 -3.8 12 -7.4 12 -12 0 -6.4 -9 -8.4 -12 -2.4 Z" fill="#FF5D8F" />
        </g>
        <path className={estilos.sobrancelhaCuriosa} d="M 122 78 Q 132 70 142 78" fill="none" stroke="#0E1B26" strokeWidth="3" strokeLinecap="round" />
        <path className={estilos.veiaFoco} d="M 74 86 L 80 82" stroke="#0E1B26" strokeWidth="2.4" strokeLinecap="round" />
        <path className={estilos.veiaFoco} d="M 146 86 L 140 82" stroke="#0E1B26" strokeWidth="2.4" strokeLinecap="round" />
      </g>
    </svg>
  )
}
