export const FRASES_PADRAO = [
  'Órbita estabilizada! Vamos ao trabalho?',
  'Eu vigio seu projeto daqui de cima.',
  'Se travar, é só me clicar. Eu apareço sempre.',
  'Gravidade zero, produtividade máxima.',
  'A comunidade onde um ajuda o Outro — eu assino embaixo.',
]

export const FRASES_CLIQUE = [
  'Ih, foi cócegas! Girei todo.',
  'Segredo de planeta: eu uso o mesmo anel desde a Fase 4.',
  'A Lua tá com ciúmes porque eu ganhei um mascote.',
  'Já contei as estrelas do fundo? 36. Não fale pra elas.',
  'Se me clicar 100 vezes, nada acontece. Mas eu gosto da atenção.',
  'Plutão mandou lembranças. Ele ainda reclama do rebaixamento.',
  'Meu anel é neon porque combinar com o tema é prioridade zero.',
  'Buraco negro? Só o que acontece com tarefas sem responsável.',
  'Eu NÃO sou a Luna. Ela é a IA. Eu só sou carismático.',
  'Cometa companheiro, relatório diário: tudo em ordem!',
  'Recebi um sinal da BraganTec: seu próximo avanço está perto.',
  'Modo curiosidade ativado. O que vamos descobrir agora?',
]

export function escolherFala<T>(
  repertorio: readonly T[],
  anterior: T | null = null,
  aleatorio: () => number = Math.random,
): T | null {
  if (repertorio.length === 0) return null
  const indice = Math.min(Math.floor(aleatorio() * repertorio.length), repertorio.length - 1)
  const escolhida = repertorio[indice]
  if (repertorio.length > 1 && escolhida === anterior) {
    return repertorio[(indice + 1) % repertorio.length]
  }
  return escolhida
}
