import { useEffect, useState } from 'react'

export function useDebounce(valor: string, delay: number): string {
  const [valorDebounced, setValorDebounced] = useState(valor)

  useEffect(() => {
    const timer = setTimeout(() => setValorDebounced(valor), delay)

    return () => clearTimeout(timer)
  }, [valor, delay])

  return valorDebounced
}
