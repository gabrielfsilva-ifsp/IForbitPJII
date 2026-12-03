const ROTULO_ESTADO: Record<string, string> = {
  pendente: 'Na fila',
  planejando: 'Planejando a abordagem',
  pesquisando: 'Coletando e filtrando fontes',
  redigindo: 'Redigindo com referências',
  concluida: 'Pesquisa concluída',
  falha: 'Pesquisa interrompida',
  abortada: 'Pesquisa abortada',
}

export function rotuloProgressoPesquisa(estado: string): string {
  return ROTULO_ESTADO[estado] ?? estado
}
