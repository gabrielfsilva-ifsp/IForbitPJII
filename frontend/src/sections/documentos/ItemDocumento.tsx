import { Download, FileText, Image as ImageIcon, Trash2 } from 'lucide-react'
import type { DocumentoProjeto } from '../../api/tipos'
import { formatarTamanho } from './documentos.utils'
import estilos from './DocumentosProjeto.module.css'

const formatarData = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short' })

interface ItemDocumentoProps {
  documento: DocumentoProjeto
  podeRemover: boolean
  removendo: boolean
  baixando: boolean
  aoBaixar: (documento: DocumentoProjeto) => void
  aoRemover: (documento: DocumentoProjeto) => void
}

export function ItemDocumento({
  documento,
  podeRemover,
  removendo,
  baixando,
  aoBaixar,
  aoRemover,
}: ItemDocumentoProps) {
  const nome = documento.resumo || 'Documento sem nome'
  const imagem = documento.tipo === 'imagem' || documento.tipo === 'diagrama'
  const data = documento.criado_em ? formatarData.format(new Date(documento.criado_em)) : '-'
  const autor = documento.autor_nome || 'Autor não informado'

  return (
    <li className={estilos.item}>
      <span className={estilos.preview} aria-hidden="true">
        {imagem ? (
          <img src={`${documento.url}?variante=webp`} alt="" loading="lazy" />
        ) : (
          <FileText size={20} />
        )}
      </span>
      <div className={estilos.informacoes}>
        <strong className={estilos.nome} title={nome}>{nome}</strong>
        <span className={estilos.meta}>
          {documento.tipo} · {formatarTamanho(documento.tamanho_bytes)} · por {autor} · {data}
        </span>
      </div>
      {imagem ? <ImageIcon className={estilos.marcaTipo} size={15} aria-label="Imagem" /> : null}
      <div className={estilos.acoes}>
        <button
          type="button"
          className={estilos.acao}
          onClick={() => aoBaixar(documento)}
          disabled={baixando || removendo}
          aria-label={`Baixar ${nome}`}
          aria-busy={baixando || undefined}
        >
          <Download size={17} aria-hidden="true" />
          <span>{baixando ? 'Baixando…' : 'Baixar'}</span>
        </button>
        {podeRemover ? (
          <button
            type="button"
            className={`${estilos.acao} ${estilos.remover}`}
            onClick={() => aoRemover(documento)}
            disabled={removendo || baixando}
            aria-label={`Remover ${nome}`}
            aria-busy={removendo || undefined}
          >
            <Trash2 size={17} aria-hidden="true" />
            <span>{removendo ? 'Removendo…' : 'Remover'}</span>
          </button>
        ) : null}
      </div>
    </li>
  )
}
