import { useCallback, useEffect, useRef, useState } from 'react'
import type { PointerEvent as PointerEventReact } from 'react'
import { useNavigate } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { Cpu, ExternalLink, Monitor, Play, Square, TerminalSquare } from 'lucide-react'
import { apiChamada, ApiErro } from '../api/cliente'
import type { RespostaMe } from '../api/tipos'
import { Botao } from '../components/Botao'
import { Navbar } from '../components/Navbar'
import { MascoteOrbit } from '../components/MascoteOrbit'
import { EditorPython } from './emulador/EditorPython'
import estilos from './Emulador.module.css'

type Chip = 's3' | 'esp32'

interface Placa {
  id: string
  nome: string
}

const PLACAS: Record<Chip, Placa[]> = {
  s3: [
    { id: 'none', nome: 'Módulo bare (S3)' },
    { id: 'waveshare-lcd4b', nome: 'Waveshare Touch-LCD-4B' },
    { id: 'waveshare-amoled18-v2', nome: 'Waveshare Touch-AMOLED-1.8' },
    { id: 'stopwatch', nome: 'M5Stack StopWatch' },
    { id: 'atech14', nome: 'Atech 14-port kit' },
    { id: 'waveshare-cam', nome: 'Waveshare ESP32-S3-CAM' },
  ],
  esp32: [
    { id: 'esp32', nome: 'Módulo bare (clássico)' },
    { id: 'ttgo-tdisplay', nome: 'LilyGO TTGO T-Display' },
    { id: 'cyd', nome: 'ESP32-2432S028 (Cheap Yellow Display)' },
    { id: 'ulanzi-tc001', nome: 'Ulanzi TC001 (pixel clock)' },
    { id: 'ai-thinker-cam', nome: 'AI-Thinker ESP32-CAM' },
  ],
}

const MEMORIA: Record<string, [number, number]> = {
  'waveshare-lcd4b': [16, 8],
  'waveshare-amoled18-v2': [16, 8],
  'waveshare-cam': [16, 8],
  stopwatch: [16, 8],
  atech14: [8, 2],
  none: [8, 2],
  esp32: [4, 0],
  'ttgo-tdisplay': [4, 0],
  cyd: [4, 0],
  'ulanzi-tc001': [4, 0],
  'ai-thinker-cam': [4, 0],
}

const ROM_PADRAO: Record<Chip, string> = {
  s3: 'esp32s3_rev0_rom.elf',
  esp32: 'esp32_rev300_rom.elf',
}

const ROTACAO_PLACA: Record<string, number> = {
  'ttgo-tdisplay': 270,
}

interface Demo {
  chave: string
  chip: Chip
  titulo: string
  nota: string
}

const DEMOS: Demo[] = [
  {
    chave: 'iforbit-s3-hello',
    chip: 's3',
    titulo: 'IDF hello_world',
    nota: 'ROM → bootloader → FreeRTOS: imprime o boot e reinicia pelo watchdog.',
  },
  {
    chave: 'iforbit-s3-painel',
    chip: 's3',
    titulo: 'Painel de energia (Touch-LCD-4B)',
    nota: 'LVGL 480x480 por RGB com toque — deslize entre as páginas.',
  },
  {
    chave: 'iforbit-s3-sintetizador',
    chip: 's3',
    titulo: 'Painel com player SID',
    nota: 'mesmo firmware do painel; um script navega e toca o sintetizador.',
  },
  {
    chave: 'iforbit-s3-atech',
    chip: 's3',
    titulo: 'Atech Pocket Synth',
    nota: 'sintetizador do kit Atech: o script aperta botões e gira o knob.',
  },
  {
    chave: 'iforbit-esp32-hello',
    chip: 'esp32',
    titulo: 'hello_world (ESP32 clássico)',
    nota: 'o boot completo do ESP32 clássico: ROM rev3.0 + bootloader + app.',
  },
  {
    chave: 'iforbit-esp32-tdisplay',
    chip: 'esp32',
    titulo: 'Schematik no T-Display',
    nota: 'sketch Arduino no TTGO: GPIO35 avança a mensagem, GPIO0 desliga.',
  },
]

const KINDS: Record<string, number> = {
  rom: 0,
  bootloader: 1,
  ptable: 2,
  app: 3,
  elf: 4,
  flash: 5,
  script: 6,
  picture: 7,
}

const MAX_LINHAS = 500

function decodificarFrame(
  buffer: ArrayBuffer,
  bruto: Uint8ClampedArray,
): { w: number; h: number } | null {
  const dv = new DataView(buffer)
  const tipo = dv.getUint8(0)
  if (tipo !== 1) return null
  const w = dv.getUint16(1, true)
  const h = dv.getUint16(3, true)
  if (!w || !h || w > 1024 || h > 1024) return null
  for (let i = 0; i < w * h; i++) {
    const p = dv.getUint16(5 + i * 2, true)
    bruto[i * 4] = ((p >> 11) * 255) / 31
    bruto[i * 4 + 1] = (((p >> 5) & 63) * 255) / 63
    bruto[i * 4 + 2] = ((p & 31) * 255) / 31
    bruto[i * 4 + 3] = 255
  }
  return { w, h }
}

function pontoPainel(
  x: number,
  y: number,
  largura: number,
  altura: number,
  rotacao: number,
): { x: number; y: number } {
  switch (rotacao) {
    case 90:
      return { x: y, y: largura - 1 - x }
    case 180:
      return { x: largura - 1 - x, y: altura - 1 - y }
    case 270:
      return { x: altura - 1 - y, y: x }
    default:
      return { x, y }
  }
}

const ESCAPE_ANSI =
  /\x1b\[[0-9;?]*[A-Za-z]|\x1b[()][A-Z0-9]|\x1b[=>]/g

function editarLinha(s: string): string {
  let out = ''
  for (let i = 0; i < s.length; i++) {
    const ch = s[i]
    if (ch === '\x08') out = out.slice(0, -1)
    else if (ch === '\r') {
      if (i === s.length - 1) return out + '\r'
      out = ''
    } else out += ch
  }
  return out
}

const lerArquivo = (f: File): Promise<ArrayBuffer> =>
  new Promise((res, rej) => {
    const r = new FileReader()
    r.onload = () => res(r.result as ArrayBuffer)
    r.onerror = rej
    r.readAsArrayBuffer(f)
  })

interface LinhaConsole {
  texto: string
}

interface ArquivosCustom {
  rom: File | null
  bootloader: File | null
  ptable: File | null
  app: File | null
  elf: File | null
  script: File | null
}

export default function Emulador() {
  const navigate = useNavigate()

  const consultaMe = useQuery({
    queryKey: ['me'],
    queryFn: () =>
      apiChamada<RespostaMe>('/api/auth/me', { semRedirect: true }),
    retry: false,
  })
  useEffect(() => {
    if (
      consultaMe.error instanceof ApiErro &&
      consultaMe.error.status === 401
    ) {
      navigate('/inicio', { replace: true })
    }
  }, [consultaMe.error, navigate])

  const [chip, setChip] = useState<Chip>('s3')
  const [placa, setPlaca] = useState('none')
  const [flash, setFlash] = useState(8)
  const [psram, setPsram] = useState(2)
  const [demo, setDemo] = useState<string>('iforbit-s3-hello')
  const [rotacao, setRotacao] = useState(0)
  const [status, setStatus] = useState('Escolha um demo ou seu firmware e inicie.')
  const [rodando, setRodando] = useState(false)
  const [boootando, setBoootando] = useState(false)
  const [pace, setPace] = useState<string>('')
  const [boardNome, setBoardNome] = useState<string | null>(null)
  const [linhas, setLinhas] = useState<LinhaConsole[]>([])
  const [linhaEntrada, setLinhaEntrada] = useState('')
  const [usarCustom, setUsarCustom] = useState(false)
  const [arquivos, setArquivos] = useState<ArquivosCustom>({
    rom: null,
    bootloader: null,
    ptable: null,
    app: null,
    elf: null,
    script: null,
  })

  const workerRef = useRef<Worker | null>(null)
  const prontoRef = useRef(false)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const brutoRef = useRef<HTMLCanvasElement | null>(null)
  const rotacaoRef = useRef(0)
  const fonteSerialRef = useRef<string>('uart0')
  const bufferLinhaRef = useRef<Record<string, string>>({})
  const pendenteRef = useRef<Array<{ msg: unknown; transfer?: Transferable[] }>>(
    [],
  )
  const esperandoRef = useRef<Map<string, (v: unknown) => void>>(new Map())

  rotacaoRef.current = rotacao

  const post = useCallback((msg: unknown, transfer?: Transferable[]) => {
    if (prontoRef.current) {
      workerRef.current?.postMessage(msg, transfer ?? [])
      return
    }
    pendenteRef.current.push({ msg, transfer })
  }, [])

  const perguntar = useCallback(
    (chave: string, msg: unknown, transfer?: Transferable[]) =>
      new Promise((res) => {
        esperandoRef.current.set(chave, res)
        post(msg, transfer)
      }),
    [post],
  )

  const tratarTexto = useCallback((texto: string) => {
    let m: Record<string, unknown> | null = null
    try {
      m = JSON.parse(texto) as Record<string, unknown>
    } catch {
      return
    }
    if (!m) return
    const t = m.t as string | undefined
    if (t === 'serial') {
      const src = (m.src as string) ?? 'uart0'
      const dados = (m.data as string) ?? ''
      if (dados) fonteSerialRef.current = src
      const acumulado =
        (bufferLinhaRef.current[src] ?? '') + dados.replace(ESCAPE_ANSI, '')
      const partes = acumulado.split('\n')
      bufferLinhaRef.current[src] = editarLinha(partes.pop() ?? '')
      if (partes.length) {
        setLinhas((atuais) => {
          const novas = [
            ...atuais,
            ...partes
              .map((p) => ({ texto: p.replace(/\r$/, '') }))
              .filter((p) => p.texto.length > 0),
          ]
          return novas.slice(-MAX_LINHAS)
        })
      }
      return
    }
    if (t === 'board') {
      const nome = (m.name as string) ?? ''
      setBoardNome(nome)
      setRotacao(ROTACAO_PLACA[nome] ?? 0)
      return
    }
    if (t === 'stat') {
      const tempo = (m.time as number) ?? 0
      const insns = (m.insns as number) ?? 0
      setPace(
        `t = ${tempo.toFixed(1)} s · ${(insns / 1e6).toFixed(1)} M instruções`,
      )
    }
  }, [])

  const tratarBinario = useCallback((buffer: ArrayBuffer) => {
    if (!brutoRef.current) brutoRef.current = document.createElement('canvas')
    const bruto = brutoRef.current
    const visivel = canvasRef.current
    if (!bruto || !visivel) return
    const bctx = bruto.getContext('2d')
    if (!bctx) return
    const imagem = bctx.createImageData(1024, 1024)
    const decod = decodificarFrame(buffer, imagem.data)
    if (!decod) return
    const { w, h } = decod
    bctx.putImageData(
      (() => {
        const recorte = bctx.createImageData(w, h)
        recorte.data.set(imagem.data.subarray(0, w * h * 4))
        return recorte
      })(),
      0,
      0,
    )
    const girada = rotacaoRef.current === 90 || rotacaoRef.current === 270
    const cw = girada ? h : w
    const ch = girada ? w : h
    if (visivel.width !== cw || visivel.height !== ch) {
      visivel.width = cw
      visivel.height = ch
    }
    const ctx = visivel.getContext('2d')
    if (!ctx) return
    ctx.imageSmoothingEnabled = false
    ctx.save()
    if (rotacaoRef.current === 90) {
      ctx.translate(cw, 0)
      ctx.rotate(Math.PI / 2)
    } else if (rotacaoRef.current === 180) {
      ctx.translate(cw, ch)
      ctx.rotate(Math.PI)
    } else if (rotacaoRef.current === 270) {
      ctx.translate(0, ch)
      ctx.rotate(-Math.PI / 2)
    }
    ctx.drawImage(bruto, 0, 0, w, h, 0, 0, w, h)
    ctx.restore()
  }, [])

  const garantirWorker = useCallback(async () => {
    if (workerRef.current) return
    const worker = new Worker('/esp32sim/worker.js', { type: 'module' })
    worker.onmessage = (ev) => {
      const m = ev.data as Record<string, unknown>
      if (m.text !== undefined) {
        tratarTexto(m.text as string)
        return
      }
      if (m.bin !== undefined) {
        tratarBinario(m.bin as ArrayBuffer)
        if (m.ack) worker.postMessage({ op: 'frame-ack' })
        return
      }
      if (m.log !== undefined) {
        setLinhas((atuais) =>
          [...atuais, { texto: `[emu] ${String(m.log)}` }].slice(-MAX_LINHAS),
        )
        return
      }
      if (m.ready) {
        prontoRef.current = true
        setStatus('Núcleo carregado — iniciando…')
        for (const pendente of pendenteRef.current) {
          worker.postMessage(pendente.msg, pendente.transfer ?? [])
        }
        pendenteRef.current = []
        return
      }
      if (m.created !== undefined) {
        esperandoRef.current.get('created')?.(m.created)
        esperandoRef.current.delete('created')
      }
      if (m.loaded !== undefined) {
        esperandoRef.current.get(`load${m.loaded}`)?.(m.ok)
        esperandoRef.current.delete(`load${m.loaded}`)
      }
      if (m.started !== undefined) {
        esperandoRef.current.get('started')?.(m)
        esperandoRef.current.delete('started')
      }
      if (m.stopped !== undefined) {
        setRodando(false)
        setStatus(`Parado: código ${String(m.stopped)}`)
      }
      if (m.pace) {
        const p = m.pace as { mips?: number; speed?: number }
        setPace(
          `${(p.mips ?? 0).toFixed(1)} Minsn/s` +
            (p.speed != null && p.speed < 0.95
              ? ` · ${Math.floor(p.speed * 100)}% do tempo real`
              : ''),
        )
      }
    }
    workerRef.current = worker
    setStatus('Carregando o núcleo WebAssembly…')
    const resposta = await fetch('/esp32sim/esp32sim.wasm')
    if (!resposta.ok) {
      setStatus('Falha ao carregar o módulo WebAssembly do emulador.')
      return
    }
    const wasm = await resposta.arrayBuffer()
    worker.postMessage({ op: 'init', wasm, frameAck: true }, [wasm])
  }, [tratarBinario, tratarTexto])

  const iniciarCom = useCallback(
    async (
      configuracao: {
        board: string
        flash_mb: number
        psram_mb: number
      },
      arquivosCarregar: Array<
        [string, ArrayBuffer] | [string, ArrayBuffer, number]
      >,
    ) => {
      setBoootando(true)
      setLinhas([])
      bufferLinhaRef.current = {}
      setPace('')
      setBoardNome(null)
      try {
        await garantirWorker()
        setStatus('Criando a máquina…')
        const criado = (await perguntar('created', {
          op: 'create',
          board: configuracao.board,
          flash_mb: configuracao.flash_mb,
          psram_mb: configuracao.psram_mb,
          jit: true,
          experiments: [],
        })) as boolean
        if (!criado) {
          setStatus(
            'Não consegui criar o emulador — confira placa e tamanhos de memória.',
          )
          return
        }
        for (const [tipo, dados, em] of arquivosCarregar) {
          const chave =
            em !== undefined
              ? `loadat${em}`
              : `load${KINDS[tipo] ?? tipo}`
          const msg =
            em !== undefined
              ? { op: 'load', at: em, data: dados }
              : { op: 'load', kind: KINDS[tipo] ?? tipo, data: dados }
          const ok = (await perguntar(chave, msg, [dados])) as boolean
          if (!ok) {
            setStatus(
              `Falha ao carregar ${em !== undefined ? `flash@0x${em.toString(16)}` : tipo}.`,
            )
            return
          }
        }
        setStatus('Iniciando o firmware…')
        const resposta = (await perguntar('started', {
          op: 'start',
          appDirect: false,
        })) as { started?: boolean; error?: string }
        if (resposta?.started) {
          setRodando(true)
          setStatus(`Rodando na placa ${configuracao.board}.`)
        } else {
          setRodando(false)
          setStatus(
            `Boot falhou: ${resposta?.error ?? 'veja o console.'}`,
          )
        }
      } finally {
        setBoootando(false)
      }
    },
    [garantirWorker, perguntar],
  )

  const iniciarDemo = useCallback(
    async (chaveDemo: string) => {
      const base = '/esp32sim/fw'
      try {
        setStatus('Buscando o firmware da demo…')
        const resposta = await fetch(`${base}/${chaveDemo}.json`)
        if (!resposta.ok) {
          setStatus('Manifest da demo não encontrado.')
          return
        }
        const manifest = (await resposta.json()) as {
          board: string
          flash_mb?: number
          psram_mb?: number
          display_rotate?: number
          files?: Record<string, string | string[]>
          flash_at?: Record<string, string>
        }
        setPlaca(manifest.board)
        setFlash(manifest.flash_mb ?? 8)
        setPsram(manifest.psram_mb ?? 2)
        setRotacao(manifest.display_rotate ?? ROTACAO_PLACA[manifest.board] ?? 0)
        const carregar: Array<
          [string, ArrayBuffer] | [string, ArrayBuffer, number]
        > = []
        for (const [tipo, caminhos] of Object.entries(manifest.files ?? {})) {
          const lista = Array.isArray(caminhos) ? caminhos : [caminhos]
          for (const caminho of lista) {
            const r = await fetch(`${base}/${caminho}`)
            if (!r.ok) {
              setStatus(`Arquivo da demo ausente: ${caminho}.`)
              return
            }
            carregar.push([tipo, await r.arrayBuffer()])
          }
        }
        for (const [offset, caminho] of Object.entries(
          manifest.flash_at ?? {},
        )) {
          const r = await fetch(`${base}/${caminho}`)
          if (!r.ok) {
            setStatus(`Arquivo da demo ausente: ${caminho}.`)
            return
          }
          carregar.push(['flash', await r.arrayBuffer(), parseInt(offset, 16)])
        }
        await iniciarCom(
          {
            board: manifest.board,
            flash_mb: manifest.flash_mb ?? 8,
            psram_mb: manifest.psram_mb ?? 2,
          },
          carregar,
        )
      } catch {
        setStatus('Falha ao carregar a demo — tente novamente.')
      }
    },
    [iniciarCom],
  )

  const iniciarCustom = useCallback(async () => {
    if (!arquivos.app) {
      setStatus('Escolha o app.bin do seu build (é o único obrigatório).')
      return
    }
    const carregar: Array<
      [string, ArrayBuffer] | [string, ArrayBuffer, number]
    > = []
    for (const tipo of ['rom', 'bootloader', 'ptable', 'app', 'elf', 'script'] as const) {
      const f = arquivos[tipo]
      if (f) carregar.push([tipo, await lerArquivo(f)])
    }
    if (!carregar.some(([tipo]) => tipo === 'rom')) {
      setStatus(`Buscando a ROM de fábrica (${ROM_PADRAO[chip]})…`)
      const r = await fetch(`/esp32sim/fw/${ROM_PADRAO[chip]}`)
      if (!r.ok) {
        setStatus('ROM de fábrica não encontrada — envie o seu *_rom.elf.')
        return
      }
      carregar.unshift(['rom', await r.arrayBuffer()])
    }
    await iniciarCom(
      { board: placa, flash_mb: flash, psram_mb: psram },
      carregar,
    )
  }, [arquivos, chip, flash, iniciarCom, placa, psram])

  const parar = useCallback(() => {
    workerRef.current?.terminate()
    workerRef.current = null
    prontoRef.current = false
    pendenteRef.current = []
    esperandoRef.current.clear()
    setRodando(false)
    setStatus('Emulador parado.')
  }, [])

  useEffect(
    () => () => {
      workerRef.current?.terminate()
      workerRef.current = null
    },
    [],
  )

  const trocarChip = (novoChip: Chip) => {
    setChip(novoChip)
    const primeira = PLACAS[novoChip][0]
    setPlaca(primeira.id)
    const memoria = MEMORIA[primeira.id] ?? [8, 2]
    setFlash(memoria[0])
    setPsram(memoria[1])
    const demoPrimeiro = DEMOS.find((d) => d.chip === novoChip)
    if (demoPrimeiro) setDemo(demoPrimeiro.chave)
  }

  const trocarPlaca = (id: string) => {
    setPlaca(id)
    const memoria = MEMORIA[id] ?? [8, 2]
    setFlash(memoria[0])
    setPsram(memoria[1])
    setRotacao(ROTACAO_PLACA[id] ?? 0)
  }

  const enviarLinha = () => {
    const texto = linhaEntrada
    if (!texto) return
    post({
      op: 'text',
      data: JSON.stringify({
        t: 'key',
        src: fonteSerialRef.current,
        data: `${texto}\r`,
      }),
    })
    setLinhaEntrada('')
    setLinhas((atuais) =>
      [...atuais, { texto: `> ${texto}` }].slice(-MAX_LINHAS),
    )
  }

  const toque = (
    evento: PointerEventReact<HTMLCanvasElement>,
    baixo: boolean,
  ) => {
    if (!rodando) return
    const canvas = evento.currentTarget
    const retangulo = canvas.getBoundingClientRect()
    const x = Math.max(
      0,
      Math.min(
        canvas.width - 1,
        Math.round(
          ((evento.clientX - retangulo.left) * canvas.width) / retangulo.width,
        ),
      ),
    )
    const y = Math.max(
      0,
      Math.min(
        canvas.height - 1,
        Math.round(
          ((evento.clientY - retangulo.top) * canvas.height) / retangulo.height,
        ),
      ),
    )
    const ponto = pontoPainel(x, y, canvas.width, canvas.height, rotacaoRef.current)
    post({
      op: 'text',
      data: JSON.stringify({ t: 'touch', x: ponto.x, y: ponto.y, down: baixo ? 1 : 0 }),
    })
  }

  const demosDoChip = DEMOS.filter((d) => d.chip === chip)

  return (
    <div className={estilos.pagina}>
      <Navbar />

      <MascoteOrbit
        expressao="nerd"
        frases={[
          'Modo nerd ativado: resistores e GPIOs na cabeça.',
          'ESP32 clássico ou S3? Eu já fiz as duas órbitas.',
          'Pisca-LED hoje, satélite amanhã.',
          'Simule antes de soldar — lema do circuito feliz.',
          'Meus óculos? Vidro de quartzo, obrigado.',
        ]}
      />
      <main className={estilos.conteudo}>
        <h1 className={estilos.titulo}>
          <Cpu size={22} className={estilos.iconeTitulo} aria-hidden="true" />
          Emulador ESP32
        </h1>
        <p className={estilos.subtitulo}>
          Rode firmware real de <strong>ESP32 clássico</strong> e{' '}
          <strong>ESP32-S3</strong> no navegador — a ROM de fábrica, o
          bootloader e o seu .bin sem modificações. Para projetos de
          eletrônica: planeje, simule e valide antes da placa chegar.
          Tudo roda nesta aba — nenhum arquivo é enviado para servidor.
        </p>

        <section className={estilos.cartao}>
          <h2 className={estilos.tituloCartao}>
            <Cpu size={16} aria-hidden="true" /> Controle
          </h2>
          <div className={estilos.linhasControle}>
            <div className={estilos.grupoCampos}>
              <label className={estilos.campo}>
                Chip
                <select
                  className={estilos.campoTexto}
                  value={chip}
                  onChange={(e) => trocarChip(e.target.value === 'esp32' ? 'esp32' : 's3')}
                >
                  <option value="s3">ESP32-S3 (2× Xtensa LX7)</option>
                  <option value="esp32">ESP32 clássico (2× Xtensa LX6)</option>
                </select>
              </label>
              <label className={estilos.campo}>
                Placa
                <select
                  className={estilos.campoTexto}
                  value={placa}
                  onChange={(e) => trocarPlaca(e.target.value)}
                >
                  {PLACAS[chip].map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.nome}
                    </option>
                  ))}
                </select>
              </label>
              <label className={estilos.campo}>
                Flash (MB)
                <input
                  className={estilos.campoTexto}
                  type="number"
                  min={1}
                  max={32}
                  value={flash}
                  onChange={(e) => setFlash(Math.max(1, Math.min(32, Number(e.target.value) || 4)))}
                />
              </label>
              <label className={estilos.campo}>
                PSRAM (MB)
                <input
                  className={estilos.campoTexto}
                  type="number"
                  min={0}
                  max={32}
                  value={psram}
                  onChange={(e) => setPsram(Math.max(0, Math.min(32, Number(e.target.value) || 0)))}
                />
              </label>
            </div>
            <div className={estilos.acoes}>
              {rodando ? (
                <Botao variante="perigo" onClick={parar}>
                  <Square size={16} aria-hidden="true" /> Parar
                </Botao>
              ) : usarCustom ? (
                <Botao
                  variante="primario"
                  carregando={boootando}
                  onClick={() => void iniciarCustom()}
                >
                  <Play size={16} aria-hidden="true" /> Boot do meu firmware
                </Botao>
              ) : (
                <Botao
                  variante="primario"
                  carregando={boootando}
                  onClick={() => void iniciarDemo(demo)}
                >
                  <Play size={16} aria-hidden="true" /> Iniciar demo
                </Botao>
              )}
            </div>
          </div>

          {!usarCustom && (
            <div className={estilos.listaDemos}>
              {demosDoChip.map((d) => (
                <button
                  key={d.chave}
                  type="button"
                  className={[
                    estilos.demo,
                    demo === d.chave ? estilos.demoAtivo : '',
                  ]
                    .filter(Boolean)
                    .join(' ')}
                  onClick={() => setDemo(d.chave)}
                  title={d.nota}
                >
                  <span className={estilos.demoTitulo}>{d.titulo}</span>
                  <span className={estilos.demoNota}>{d.nota}</span>
                </button>
              ))}
            </div>
          )}

          <div className={estilos.alternador}>
            <label className={estilos.opcaoAlternador}>
              <input
                type="radio"
                name="fonte"
                checked={!usarCustom}
                onChange={() => setUsarCustom(false)}
              />
              <span>Usar um demo</span>
            </label>
            <label className={estilos.opcaoAlternador}>
              <input
                type="radio"
                name="fonte"
                checked={usarCustom}
                onChange={() => setUsarCustom(true)}
              />
              <span>Carregar meu firmware (.bin) — build do ESP-IDF/Arduino</span>
            </label>
          </div>
          {usarCustom && (
            <div className={estilos.gradeArquivos}>
              {(
                [
                  ['app', 'app.bin (obrigatório)'],
                  ['bootloader', 'bootloader.bin'],
                  ['ptable', 'partition-table.bin'],
                  ['rom', `ROM ELF (opcional — usa a de fábrica do chip)`],
                  ['elf', 'app.elf (símbolos, opcional)'],
                  ['script', 'script de entrada (opcional)'],
                ] as Array<[keyof ArquivosCustom, string]>
              ).map(([chave, rotulo]) => (
                <label key={chave} className={estilos.campo}>
                  {rotulo}
                  <input
                    className={estilos.arquivo}
                    type="file"
                    onChange={(e) =>
                      setArquivos({
                        ...arquivos,
                        [chave]: e.target.files?.[0] ?? null,
                      })
                    }
                  />
                </label>
              ))}
            </div>
          )}
          <p className={estilos.status} role="status">
            {status} {pace && <span className={estilos.pace}>· {pace}</span>}
            {boardNome && <span> · placa: {boardNome}</span>}
          </p>
        </section>

        <section className={estilos.cartao}>
          <div className={estilos.topoCartao}>
            <h2 className={estilos.tituloCartao}>
              <Monitor size={16} aria-hidden="true" /> Display
            </h2>
            <label className={estilos.campoRotacao}>
              rotação
              <select
                className={estilos.campoTexto}
                value={rotacao}
                onChange={(e) => setRotacao(Number(e.target.value))}
              >
                <option value={0}>0°</option>
                <option value={90}>90°</option>
                <option value={180}>180°</option>
                <option value={270}>270°</option>
              </select>
            </label>
          </div>
          <div className={estilos.areaDisplay}>
            <canvas
              ref={canvasRef}
              className={estilos.display}
              onPointerDown={(e) => toque(e, true)}
              onPointerUp={(e) => toque(e, false)}
              onPointerLeave={(e) => toque(e, false)}
            />
            {!rodando && (
              <p className={estilos.displayVazio}>
                O painel da placa aparece aqui quando o firmware desenha.
              </p>
            )}
          </div>
        </section>

        <section className={estilos.cartao}>
          <h2 className={estilos.tituloCartao}>
            <TerminalSquare size={16} aria-hidden="true" /> Console serial
          </h2>
          <div className={estilos.console} tabIndex={0}>
            {linhas.map((linha, indice) => (
              <span
                key={indice}
                className={
                  linha.texto.startsWith('SIM:') || linha.texto.startsWith('> ')
                    ? estilos.linhaDestaque
                    : estilos.linhaConsole
                }
              >
                {linha.texto}
                {'\n'}
              </span>
            ))}
            {linhas.length === 0 && (
              <span className={estilos.linhaConsole}>
                A saída serial do firmware aparece aqui — clique no console e
                digite para interagir.
              </span>
            )}
          </div>
          <div className={estilos.linhaConsoleInput}>
            <input
              className={estilos.campoTexto}
              value={linhaEntrada}
              placeholder={rodando ? 'digite e Enter — vai para o UART' : 'inicie o emulador primeiro'}
              disabled={!rodando}
              aria-label="Entrada do console serial"
              onChange={(e) => setLinhaEntrada(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') enviarLinha()
              }}
            />
          </div>
        </section>

        <EditorPython />

        <section className={estilos.cartao}>
          <h2 className={estilos.tituloCartao}>Créditos e licenças</h2>
          <p className={estilos.credito}>
            O núcleo deste emulador é o projeto{' '}
            <a
              className={estilos.linkExterno}
              href="https://github.com/mikroverk/esp32sim"
              target="_blank"
              rel="noreferrer"
            >
              esp32sim <ExternalLink size={12} aria-hidden="true" />
            </a>{' '}
            de Joakim Eriksson (@joakimeriksson), Alice (@aliceisjustplaying)
            e Mattia Fiumara (@mfiumara), do projeto mikroverk — licença{' '}
            <a
              className={estilos.linkExterno}
              href="/esp32sim/LICENSE.esp32sim"
              target="_blank"
              rel="noreferrer"
            >
              MIT (texto completo)
            </a>
            . A interface desta página é original do IF Orbit; o motor
            (worker + WebAssembly) roda verbatim.
          </p>
          <p className={estilos.credito}>
            As máscaras de ROM vêm do{' '}
            <a
              className={estilos.linkExterno}
              href="https://github.com/espressif/esp-rom-elfs"
              target="_blank"
              rel="noreferrer"
            >
              esp-rom-elfs da Espressif <ExternalLink size={12} aria-hidden="true" />
            </a>{' '}
            (Apache-2.0, release 20260528 —{' '}
            <a
              className={estilos.linkExterno}
              href="/esp32sim/fw/ROMS-LICENCA.txt"
              target="_blank"
              rel="noreferrer"
            >
              nota de licença
            </a>
            ). Os firmwares de demo têm avisos de terceiros em{' '}
            <a
              className={estilos.linkExterno}
              href="/esp32sim/fw/public/classic-hello-NOTICE.txt"
              target="_blank"
              rel="noreferrer"
            >
              NOTICE.txt
            </a>{' '}
            e afins.
          </p>
        </section>
      </main>
    </div>
  )
}
