import { useState } from 'react'
import type { ComponentProps, ReactNode } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { classificarLink } from './mensagemLinks'
import estilos from './MensagemMarkdown.module.css'

type PropsLink = ComponentProps<'a'> & { node?: unknown }

function link({ href, children }: PropsLink): ReactNode {
  const alvo = href ?? ''
  const tipo = classificarLink(alvo, window.location.origin)
  if (tipo === 'download') {
    return <a href={alvo} className={estilos.pillDownload} download>{children}</a>
  }
  if (tipo === 'externo') {
    return <a href={alvo} className={estilos.linkExterno} target="_blank" rel="noopener noreferrer">{children}</a>
  }
  return <a href={alvo} className={estilos.linkInterno}>{children}</a>
}

type PropsImagem = ComponentProps<'img'> & { node?: unknown }

function Imagem({ src, alt, title }: PropsImagem): ReactNode {
  const [falhou, setFalhou] = useState(false)
  const texto = alt || 'Imagem'
  if (!src || falhou) {
    return (
      <span className={estilos.imagemFallback} role="img" aria-label={texto}>
        Imagem indisponível
      </span>
    )
  }
  return (
    <img
      src={src}
      alt={texto}
      title={title}
      loading="lazy"
      onError={() => setFalhou(true)}
    />
  )
}

function pre({ children }: ComponentProps<'pre'>): ReactNode {
  return <pre className={estilos.pre}>{children}</pre>
}

function code({ children, className }: ComponentProps<'code'>): ReactNode {
  const bloco = (className ?? '').includes('language-')
  return <code className={bloco ? estilos.codeBloco : estilos.codeInline}>{children}</code>
}

export interface MensagemMarkdownProps {
  conteudo: string
  className?: string
  variante?: 'chat' | 'artigo'
}

export function MensagemMarkdown({ conteudo, className, variante = 'chat' }: MensagemMarkdownProps) {
  const classes = [
    estilos.bloco,
    variante === 'artigo' ? estilos.artigo : '',
    className ?? '',
  ].filter(Boolean).join(' ')

  return (
    <div className={classes}>
      <Markdown remarkPlugins={[remarkGfm]} components={{ a: link, img: Imagem, pre, code }}>
        {conteudo}
      </Markdown>
    </div>
  )
}
