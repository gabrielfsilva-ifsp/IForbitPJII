import { useState } from 'react'
import { Download } from 'lucide-react'
import { apiChamadaArquivo, ApiErro } from '../../api/cliente'
import estilos from '../Pesquisa.module.css'

type Formato = 'docx' | 'pdf'

export function AcoesDownloadPesquisa({ pesquisaId }: { pesquisaId: string }) {
  const [baixando, setBaixando] = useState<Formato | null>(null)
  const [erro, setErro] = useState('')

  async function baixar(formato: Formato) {
    setErro('')
    setBaixando(formato)
    try {
      await apiChamadaArquivo(
        `/api/pesquisas/${pesquisaId}/artigo.${formato}`,
        `pesquisa.${formato}`,
      )
    } catch (excecao) {
      setErro(excecao instanceof ApiErro ? excecao.erro : 'Não foi possível baixar o arquivo. Tente novamente.')
    } finally {
      setBaixando(null)
    }
  }

  return (
    <div className={estilos.downloadArea}>
      <div className={estilos.botoesDownload} aria-label="Downloads do artigo">
        {(['docx', 'pdf'] as const).map((formato) => (
          <button
            key={formato}
            type="button"
            className={estilos.download}
            disabled={baixando !== null}
            aria-busy={baixando === formato || undefined}
            onClick={() => void baixar(formato)}
          >
            <Download size={15} aria-hidden="true" />
            {baixando === formato ? `Baixando .${formato}…` : `Baixar .${formato}`}
          </button>
        ))}
      </div>
      {erro ? <p className={estilos.erroForm} role="alert">{erro}</p> : null}
    </div>
  )
}
