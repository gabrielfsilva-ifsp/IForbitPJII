import { useEffect, useState } from 'react'

export function useMediaPreference(query: string): boolean {
  const [ativo, setAtivo] = useState(() => window.matchMedia(query).matches)

  useEffect(() => {
    const media = window.matchMedia(query)
    const aoMudar = (evento: MediaQueryListEvent) => setAtivo(evento.matches)
    media.addEventListener('change', aoMudar)
    return () => media.removeEventListener('change', aoMudar)
  }, [query])

  return ativo
}
