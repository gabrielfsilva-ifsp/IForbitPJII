import { Download } from 'lucide-react'
import type { ModeloDados } from '../../api/tipos'
import type { DocumentoLogico } from '../../api/tipos'
import { apiChamadaArquivo } from '../../api/cliente'
import { Botao } from '../../components/Botao'
import estilos from './modelagem.module.css'

interface VisaoLogicaProps {
  projetoId: string
  modelo: ModeloDados
}

export default function VisaoLogica({ projetoId, modelo }: VisaoLogicaProps) {
  const documento = modelo.conteudo as DocumentoLogico
  const tabelas = documento.tabelas ?? []
  const notas = documento.notas ?? []

  const baixar = async (dialeto: 'mysql' | 'postgres') => {
    const nome = (modelo.nome || 'modelo')
      .trim()
      .replaceAll(' ', '_')
      .replace(/[^A-Za-z0-9_-]/g, '')
      .slice(0, 50) || 'modelo'
    await apiChamadaArquivo(
      `/api/projetos/${projetoId}/modelagem/logicos/${modelo.id}/ddl?dialeto=${dialeto}`,
      `${nome}_${dialeto}.sql`,
    )
  }

  return (
    <div className={estilos.logico}>
      <div className={estilos.logicoTopo}>
        <p className={estilos.logicoResumo}>
          {tabelas.length} tabelas · gerado do conceitual — baixe o script
          SQL/DDL:
        </p>
        <div className={estilos.ctaCluster}>
          <Botao
            variante="primario"
            onClick={() => void baixar('mysql')}
            aria-label="Baixar script SQL (MySQL)"
          >
            <Download size={16} aria-hidden="true" /> .sql (MySQL)
          </Botao>
          <Botao
            variante="secundario"
            onClick={() => void baixar('postgres')}
            aria-label="Baixar script SQL (Postgres)"
          >
            <Download size={16} aria-hidden="true" /> .sql (Postgres)
          </Botao>
        </div>
      </div>

      <div className={estilos.gradeTabelas}>
        {tabelas.map((tabela) => (
          <section key={tabela.id} className={estilos.cartaoTabela}>
            <h4 className={estilos.nomeTabela}>{tabela.nome}</h4>
            <ul className={estilos.listaColunas}>
              {tabela.colunas.map((coluna) => (
                <li key={coluna.id} className={estilos.coluna}>
                  <span className={estilos.nomeColuna}>
                    {coluna.nome}
                    {coluna.auto_increment && (
                      <em className={estilos.tagAuto}>auto</em>
                    )}
                  </span>
                  <span className={estilos.tipoColuna}>{coluna.tipo}</span>
                  <span className={estilos.tagsColuna}>
                    {coluna.pk && <em className={estilos.tagPk}>PK</em>}
                    {coluna.fk_tabela && (
                      <em
                        className={estilos.tagFk}
                        title={`Referencia ${coluna.fk_tabela}.${coluna.fk_coluna}`}
                      >
                        FK→{coluna.fk_tabela}
                      </em>
                    )}
                    {coluna.unico && !coluna.pk && (
                      <em className={estilos.tagUnico}>único</em>
                    )}
                    {coluna.nulo && !coluna.pk && (
                      <em className={estilos.tagNulo}>nulo</em>
                    )}
                  </span>
                </li>
              ))}
            </ul>
          </section>
        ))}
        {tabelas.length === 0 && (
          <p className={estilos.painelVazio}>Sem tabelas no modelo lógico.</p>
        )}
      </div>

      {notas.length > 0 && (
        <details className={estilos.notas}>
          <summary className={estilos.notasTitulo}>
            Decisões de mapeamento ({notas.length})
          </summary>
          <ul className={estilos.listaNotas}>
            {notas.map((nota, indice) => (
              <li key={indice}>{nota}</li>
            ))}
          </ul>
        </details>
      )}
    </div>
  )
}
