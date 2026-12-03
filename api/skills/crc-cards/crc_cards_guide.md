# CRC Cards — Guia de Geração (Formato Scrum/XP)

## O que são Cartões CRC

CRC (Class-Responsibility-Collaborator) são cartões usados em Scrum/XP para modelar o design de um sistema de forma colaborativa. Cada cartão representa **uma classe ou componente** derivado de uma História de Usuário.

---

## Formato do Cartão

```
┌─────────────────────────────────────────────────────┐
│  📋 US-001 · NomeDaClasse                           │
│  "Como [ator], quero [ação], para [valor]"           │
├──────────────────────────┬──────────────────────────┤
│    Responsabilidades     │      Colaboradores        │
│                          │                           │
│  • Responsabilidade 1    │  • ClasseA                │
│  • Responsabilidade 2    │  • ClasseB                │
│  • Responsabilidade 3    │  • ClasseC                │
└──────────────────────────┴──────────────────────────┘
```

**Um cartão por História de Usuário.**

---

## Protocolo de Extração

Para cada história de usuário, siga estes passos:

### 1. Identificar a Classe Principal
- O **substantivo principal** da ação da história vira o nome da classe.
- Exemplo: "Como aluno, quero **cadastrar um projeto**" → `ProjetoService` ou `Projeto`
- Use o sufixo `Service` para lógica de negócio, sem sufixo para entidades de dados.

### 2. Listar Responsabilidades
- Converta os **critérios de aceitação** em responsabilidades.
- Use **verbos no infinitivo**: "Validar X", "Persistir Y", "Notificar Z".
- Máximo de 5 responsabilidades por cartão.

### 3. Identificar Colaboradores
- Quais outras classes/serviços são necessários para cumprir as responsabilidades?
- Pense em: DAO/Repository, Services externos, Entidades relacionadas, APIs.
- Máximo de 5 colaboradores por cartão.

---

## Exemplo Completo

**História de Usuário:**
```
US-003
Como aluno, quero submeter meu projeto para a BraganTec,
para participar da feira científica.

Critérios de Aceitação:
- O projeto deve estar completo (todos os campos preenchidos)
- O aluno deve ser o líder do projeto
- A data de submissão deve estar dentro do prazo
- Um email de confirmação deve ser enviado
```

**JSON para `gerar_crc_cards`:**
```json
{
  "id": "US-003",
  "classe": "SubmissaoService",
  "historia": "Como aluno, quero submeter meu projeto para a BraganTec",
  "responsabilidades": [
    "Validar completude do projeto",
    "Verificar liderança do solicitante",
    "Conferir prazo de submissão",
    "Registrar submissão no banco",
    "Disparar email de confirmação"
  ],
  "colaboradores": [
    "ProjetoDAO",
    "UsuarioDAO",
    "EmailService",
    "BragantecConfigService"
  ]
}
```

---

## Estrutura de Dados Esperada

```json
[
  {
    "id": "US-001",
    "classe": "NomeDaClasse",
    "historia": "Como [ator], quero [ação], para [valor]",
    "responsabilidades": ["Ação 1", "Ação 2", "Ação 3"],
    "colaboradores": ["ClasseA", "ClasseB"]
  }
]
```

---

## Relação com Outros Diagramas

Após gerar os CRC Cards, o próximo passo natural é:

| Próximo Artefato | Por quê |
|---|---|
| **Diagrama de Classe** | As classes dos cartões viram o diagrama estrutural |
| **Diagrama de Sequência** | As colaborações entre cartões viram sequências de interação |
| **Diagrama de Casos de Uso** | As histórias de usuário alimentam diretamente os use cases |

Sempre sugira esta progressão ao usuário!
