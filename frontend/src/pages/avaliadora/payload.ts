import type { NivelPensamento } from '../../api/tipos'

export function criarPayloadAvaliacao(
  projetoId: string,
  modelo: string,
  nivel?: NivelPensamento,
) {
  return {
    projeto_id: projetoId,
    modelo,
    ...(nivel ? { thinking_level: nivel } : {}),
  }
}
