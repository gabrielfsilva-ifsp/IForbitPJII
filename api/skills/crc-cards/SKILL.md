---
name: "crc-cards"
description: "Geração de Cartões CRC (Class-Responsibility-Collaborator) no formato Scrum/XP. Um cartão por História de Usuário. Use quando o usuário pedir CRC cards, cartões de responsabilidade ou modelagem ágil de um sistema."
---

## Como Usar

### Passo 1 — Obter contexto do projeto

Antes de gerar qualquer coisa, você precisa do contexto do sistema:

- **O usuário já descreveu o sistema ou colou requisitos?** → use os detalhes diretamente.
- **Nenhum detalhe fornecido?**
  - **Quando o nome do projeto for conhecido** → chame `buscar_projeto(nome='...')` para carregar apenas esse projeto, sem listar os demais.
  - **Nome desconhecido ou dúvida sobre quais existem?** → chame `obter_projetos_usuario()` para obter a listagem resumida:
    - **1 projeto** → use-o automaticamente.
    - **Mais de 1 projeto** → **PERGUNTE** qual o usuário quer usar. Liste os nomes e aguarde.
    - **Nenhum projeto** → peça que o usuário descreva o sistema manualmente.

### Passo 2 — Carregar o guia de formato

Chame `load_skill(skill_nome='crc-cards')` para acessar `crc_cards_guide.md` com o formato visual dos cartões.

### Passo 3 — Elaborar as Histórias de Usuário (você mesmo)

**Não existe ferramenta para gerar histórias** — caso o usuário não forneça as histórias de usuário, elabore-as **você mesmo no thinking**, no formato JSON abaixo. Use o resumo, metodologia e cronograma do projeto como base:

```json
[
  {
    "id": "US-001",
    "classe": "ControleVenda",
    "responsabilidades": ["Sabe calcular total", "Conhece seu cliente"],
    "colaboradores": ["Pedido", "-"]
  }
]
```

### Passo 4 — Gerar os cartões

Chame `gerar_crc_cards(historias_usuario=[...])` com a lista elaborada no passo anterior.

### Passo 5 — Apresentar e sugerir

Apresente o **Preview** de cada cartão usando markdown `![Cartão CRC](url_do_png)` para que o usuário veja os cartões imediatamente.

Abaixo da imagem, forneça o link para download usando EXATAMENTE o formato Markdown abaixo. **NÃO USE HTML.** O sistema irá estilizá-los como botões automaticamente:

[🖼️ Baixar Cartão CRC](URL_PNG)

Sugira também o próximo artefato natural (ex: Diagrama de Classe ou de Sequência).

## Regras

- ✅ Um cartão por História de Usuário — nunca agrupe histórias em um único cartão.
- ✅ Responsabilidades: O que a classe faz (ex: "Sabe calcular total").
- ✅ Colaboradores: Quais outras classes ela usa para fazer aquela responsabilidade.
- ✅ **Mapeamento 1:1 Obrigatório:** A lista de `responsabilidades` e a lista de `colaboradores` formam as linhas da tabela. O índice 0 de responsabilidade será desenhado na mesma linha do índice 0 de colaboradores. Garanta que as duas listas tenham EXATAMENTE o mesmo tamanho. Use "-" se uma responsabilidade não precisar de colaborador.
- ✅ A "historia" de usuário não é mais renderizada no cartão final, pois o novo layout foca 100% no modelo tabular puro (Nome, Responsabilidade e Colaboradores).
- ✅ SEMPRE inclua o **preview da imagem** e os **links markdown** na sua resposta final.
- ✅ Se houver mais de 1 projeto, **sempre pergunte** qual usar antes de prosseguir.
- ✅ NUNCA apenas descreva os cartões em texto — SEMPRE gere os arquivos PNG.
- ❌ Não use PlantUML para CRC — eles são gerados como imagens PNG via Pillow.
- ❌ Nunca invente responsabilidades ou colaboradores; baseie-se nos dados reais do projeto.
