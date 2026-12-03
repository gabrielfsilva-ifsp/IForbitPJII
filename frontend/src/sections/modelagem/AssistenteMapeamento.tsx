import { useEffect, useState } from 'react'
import { Wand2 } from 'lucide-react'
import { apiChamada, ApiErro } from '../../api/cliente'
import type {
  RespostaModelo,
  RespostaPerguntasMapeamento,
} from '../../api/tipos'
import { Botao } from '../../components/Botao'
import estilos from './modelagem.module.css'

interface AssistenteMapeamentoProps {
  projetoId: string
  modeloId: string

  onCriado: (modelo: RespostaModelo['modelo']) => void
  onCancelar: () => void
}

export default function AssistenteMapeamento({
  projetoId,
  modeloId,
  onCriado,
  onCancelar,
}: AssistenteMapeamentoProps) {
  const [perguntas, setPerguntas] = useState<
    RespostaPerguntasMapeamento['perguntas']
  >([])
  const [respostas, setRespostas] = useState<Record<string, string>>({})
  const [carregando, setCarregando] = useState(true)
  const [mapeando, setMapeando] = useState(false)
  const [erro, setErro] = useState<string | null>(null)

  useEffect(() => {
    let cancelado = false
    const carregar = async () => {
      setCarregando(true)
      setErro(null)
      try {
        const resposta = await apiChamada<RespostaPerguntasMapeamento>(
          `/api/projetos/${projetoId}/modelagem/${modeloId}/mapear`,
          { semRedirect: true },
        )
        if (cancelado) return
        setPerguntas(resposta.perguntas ?? [])

        const iniciais: Record<string, string> = {}
        for (const p of resposta.perguntas ?? []) {
          iniciais[p.chave] = p.default ?? (p.tipo === 'texto' ? '' : '')
        }
        setRespostas(iniciais)
      } catch (e) {
        if (!cancelado) {
          setErro(
            e instanceof ApiErro
              ? e.erro
              : 'Falha ao carregar as perguntas. Tente novamente.',
          )
        }
      } finally {
        if (!cancelado) setCarregando(false)
      }
    }
    void carregar()
    return () => {
      cancelado = true
    }
  }, [projetoId, modeloId])

  const mapear = async () => {
    setMapeando(true)
    setErro(null)
    try {
      const resposta = await apiChamada<RespostaModelo>(
        `/api/projetos/${projetoId}/modelagem/${modeloId}/mapear`,
        { metodo: 'POST', corpo: { escolhas: respostas }, semRedirect: true },
      )
      onCriado(resposta.modelo)
    } catch (e) {
      setErro(
        e instanceof ApiErro
          ? e.erro
          : 'Falha no mapeamento. Tente novamente.',
      )
    } finally {
      setMapeando(false)
    }
  }

  if (carregando) {
    return (
      <div className={estilos.assistente}>
        <p className={estilos.painelVazio}>Calculando as decisões…</p>
      </div>
    )
  }

  return (
    <div className={estilos.assistente}>
      <div className={estilos.assistenteCabeca}>
        <Wand2 size={18} className={estilos.iconeTitulo} aria-hidden="true" />
        <h4 className={estilos.painelTitulo}>
          Mapeamento conceitual → lógico
        </h4>
      </div>
      {perguntas.length === 0 && (
        <p className={estilos.painelVazio}>
          Nenhuma decisão pendente — o mapeamento é direto (sem N:N, 1:1
          ambíguos nem multivalorados). Confirme para gerar o modelo lógico.
        </p>
      )}
      {perguntas.map((pergunta) => (
        <div key={pergunta.chave} className={estilos.pergunta}>
          <p className={estilos.perguntaTexto}>{pergunta.pergunta}</p>
          {pergunta.tipo === 'escolha' && pergunta.opcoes && (
            <div className={estilos.opcoes}>
              {pergunta.opcoes.map((opcao) => (
                <label
                  key={opcao.id}
                  className={estilos.opcao}
                  aria-label={opcao.rotulo}
                >
                  <input
                    type="radio"
                    name={pergunta.chave}
                    checked={respostas[pergunta.chave] === opcao.id}
                    onChange={() =>
                      setRespostas({ ...respostas, [pergunta.chave]: opcao.id })
                    }
                  />
                  <span>{opcao.rotulo}</span>
                </label>
              ))}
            </div>
          )}
          {pergunta.tipo === 'texto' && (
            <input
              className={estilos.campoTexto}
              value={respostas[pergunta.chave] ?? ''}
              aria-label={pergunta.pergunta}
              onChange={(e) =>
                setRespostas({ ...respostas, [pergunta.chave]: e.target.value })
              }
            />
          )}
        </div>
      ))}
      {erro && (
        <p className={estilos.erro} role="alert">
          {erro}
        </p>
      )}
      <div className={estilos.painelBotoes}>
        <Botao
          variante="primario"
          carregando={mapeando}
          onClick={() => void mapear()}
        >
          Gerar modelo lógico
        </Botao>
        <Botao variante="secundario" onClick={onCancelar}>
          Cancelar
        </Botao>
      </div>
    </div>
  )
}
