import type { RespostaMe, RespostaErro } from './tipos'

let csrfToken = ''

export function definirCsrfToken(token: string): void {
  csrfToken = token
}

export function obterCsrfToken(): string {
  return csrfToken
}

export class ApiErro extends Error {
  readonly status: number
  readonly erro: string
  readonly codigo: string
  readonly corpo?: unknown

  constructor(status: number, erro: string, codigo: string, corpo?: unknown) {
    super(erro)
    this.name = 'ApiErro'
    this.status = status
    this.erro = erro
    this.codigo = codigo
    this.corpo = corpo
  }
}

const MENSAGEM_400_CSRF = 'Requisição inválida.'

export interface ApiOpcoes {
  metodo?: string

  corpo?: unknown

  formulario?: FormData
  sinal?: AbortSignal

  semRedirect?: boolean
}

export async function apiChamada<T = unknown>(
  url: string,
  opcoes: ApiOpcoes = {},
): Promise<T> {
  try {
    return await _chamadaUna<T>(url, opcoes)
  } catch (erro) {
    const ehMutacao = (opcoes.metodo ?? 'GET').toUpperCase() !== 'GET'
    const csrfExpirado =
      ehMutacao &&
      erro instanceof ApiErro &&
      erro.status === 400 &&
      erro.codigo === 'VALIDACAO' &&
      erro.erro === MENSAGEM_400_CSRF
    if (!csrfExpirado) {
      throw erro
    }

    try {
      await _chamadaUna('/api/auth/me', { semRedirect: true })
    } catch (erroBootstrap) {
      if (!(erroBootstrap instanceof ApiErro && erroBootstrap.status === 401)) {
        throw erroBootstrap
      }
    }
    return await _chamadaUna<T>(url, opcoes)
  }
}

async function _chamadaUna<T = unknown>(
  url: string,
  opcoes: ApiOpcoes = {},
): Promise<T> {
  const metodo = (opcoes.metodo ?? 'GET').toUpperCase()
  const ehMutacao = metodo !== 'GET'

  const ehForm = opcoes.formulario instanceof FormData

  const headers: Record<string, string> = {}
  if (opcoes.corpo !== undefined && !ehForm) {
    headers['Content-Type'] = 'application/json'
  }
  if (ehMutacao && csrfToken) {
    headers['X-CSRFToken'] = csrfToken
  }

  const resposta = await fetch(url, {
    method: metodo,
    headers,
    body: ehForm
      ? opcoes.formulario
      : opcoes.corpo !== undefined
        ? JSON.stringify(opcoes.corpo)
        : undefined,
    credentials: 'same-origin',
    signal: opcoes.sinal,
  })

  const texto = await resposta.text()
  let dados: unknown = null
  if (texto) {
    try {
      dados = JSON.parse(texto) as unknown
    } catch {
      dados = null
    }
  }

  if (dados !== null && typeof dados === 'object' && 'csrf_token' in dados) {
    const token = (dados as RespostaMe).csrf_token
    if (typeof token === 'string' && token) {
      definirCsrfToken(token)
    }
  }

  if (!resposta.ok) {
    const corpo = (dados ?? {}) as Partial<RespostaErro>

    if (resposta.status === 401 && !opcoes.semRedirect) {
      window.location.assign('/login')
    }
    throw new ApiErro(
      resposta.status,
      corpo.erro ?? 'Erro inesperado. Tente novamente.',
      corpo.codigo ?? 'INTERNO',
      corpo,
    )
  }

  return dados as T
}

export async function apiChamadaArquivo(
  url: string,
  nomeArquivo: string,
): Promise<void> {
  const resposta = await fetch(url, {
    method: 'GET',
    credentials: 'same-origin',
  })

  if (!resposta.ok) {
    let mensagem = 'Erro ao baixar o arquivo. Tente novamente.'
    let codigo = 'INTERNO'
    try {
      const texto = await resposta.text()
      if (texto) {
        const dados = JSON.parse(texto) as Partial<RespostaErro>
        if (typeof dados.erro === 'string' && dados.erro) {
          mensagem = dados.erro
        }
        if (typeof dados.codigo === 'string' && dados.codigo) {
          codigo = dados.codigo
        }
      }
    } catch {
    }
    throw new ApiErro(resposta.status, mensagem, codigo)
  }

  const blob = await resposta.blob()
  const objetoUrl = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = objetoUrl
  link.download = nomeArquivo
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(objetoUrl)
}

export type EventoSSE = { tipo: string } & Record<string, unknown>

export interface OpcoesSSE {
  metodo?: string

  corpo?: unknown

  formulario?: FormData

  semRedirect?: boolean
}

export interface ControlesSSE<T = EventoSSE> {
  onEvento: (evento: T) => void

  sinal?: AbortSignal
}

function _frameEncerra(frame: string, onEvento: (evento: EventoSSE) => void): boolean {
  for (const linha of frame.split('\n')) {
    if (!linha.startsWith('data:')) continue
    const cru = linha.slice(5).trim()
    if (cru === '[DONE]') {
      return true
    }
    let dados: unknown = null
    try {
      dados = JSON.parse(cru) as unknown
    } catch {
      continue
    }
    if (dados === null || typeof dados !== 'object' || Array.isArray(dados)) {
      continue
    }
    const registro = dados as Record<string, unknown>
    if (typeof registro.tipo === 'string' && registro.tipo) {
      onEvento(registro as EventoSSE)
    }
  }
  return false
}

function _abortado(sinal: AbortSignal | undefined): boolean {
  return sinal?.aborted === true
}

async function _consomeStream<T>(
  resposta: Response,
  controles: ControlesSSE<T>,
): Promise<void> {
  const corpo = resposta.body
  if (!corpo) return
  const leitor = corpo.getReader()
  const decodificador = new TextDecoder()
  const entrega = (evento: EventoSSE): void => {
    controles.onEvento(evento as unknown as T)
  }
  let buffer = ''
  try {
    for (;;) {
      const pedaco = await leitor.read()
      if (pedaco.done) break
      buffer += decodificador.decode(pedaco.value, { stream: true })
      let corte = buffer.indexOf('\n\n')
      while (corte !== -1) {
        const frame = buffer.slice(0, corte)
        buffer = buffer.slice(corte + 2)
        if (_frameEncerra(frame, entrega)) return
        corte = buffer.indexOf('\n\n')
      }
    }

    const sobra = buffer + decodificador.decode()
    if (sobra.trim() !== '') {
      _frameEncerra(sobra, entrega)
    }
  } catch (erro) {
    if (_abortado(controles.sinal)) return
    throw erro
  } finally {
    try {
      await leitor.cancel()
    } catch {
    }
  }
}

export async function apiChamadaSSE<T = EventoSSE>(
  url: string,
  opcoes: OpcoesSSE = {},
  controles: ControlesSSE<T>,
): Promise<void> {
  const metodo = (opcoes.metodo ?? 'GET').toUpperCase()
  const ehMutacao = metodo !== 'GET'
  const ehForm = opcoes.formulario instanceof FormData

  const headers: Record<string, string> = {}
  if (opcoes.corpo !== undefined && !ehForm) {
    headers['Content-Type'] = 'application/json'
  }

  if (ehMutacao && csrfToken) {
    headers['X-CSRFToken'] = csrfToken
  }

  let resposta: Response
  try {
    resposta = await fetch(url, {
      method: metodo,
      headers,
      body: ehForm
        ? opcoes.formulario
        : opcoes.corpo !== undefined
          ? JSON.stringify(opcoes.corpo)
          : undefined,
      credentials: 'same-origin',
      signal: controles.sinal ?? undefined,
    })
  } catch (erro) {
    if (_abortado(controles.sinal)) return
    throw erro
  }

  if (!resposta.ok) {
    let mensagem = 'Erro inesperado. Tente novamente.'
    let codigo = 'INTERNO'
    let dados: Partial<RespostaErro> | undefined
    try {
      const texto = await resposta.text()
      if (texto) {
        dados = JSON.parse(texto) as Partial<RespostaErro>
        if (typeof dados.erro === 'string' && dados.erro) {
          mensagem = dados.erro
        }
        if (typeof dados.codigo === 'string' && dados.codigo) {
          codigo = dados.codigo
        }
      }
    } catch {
    }

    if (resposta.status === 401 && !opcoes.semRedirect) {
      window.location.assign('/login')
    }
    throw new ApiErro(resposta.status, mensagem, codigo, dados)
  }

  await _consomeStream<T>(resposta, controles)
}
