# Atlas: planejamento

> Mapa vivo de um sistema: por onde cada coisa passa, em que branch, quanto custa e por quê.

Versão 1 do plano, 14/12/2026. Nome provisório. Nenhum código escrito.

---

## 1. Problema e objetivo

Hoje é difícil entender o caminho de uma funcionalidade antes de mexer nela, ver como ele muda entre branches e enxergar o que uma chamada de IA faz por dentro.

O Atlas responde a quatro perguntas:

1. Por onde essa funcionalidade passa?
2. O que muda nesse caminho entre uma branch e outra?
3. Eu entendi, ou só li?
4. Quanto custou (tokens, tempo) e onde falhou?

**Segundo objetivo:** ser o projeto de estudo para AI Engineer (MCP, saída estruturada, evals, rastreamento, custo).

### Princípios

- **O desenho é o centro.** Tokens, logs e explicações abrem a partir de um nó.
- **Sem prova, sem linha cheia.** Todo nó e ligação aponta para `arquivo:linha`.
- **Somente leitura no repositório.** O app nunca faz checkout, commit, merge ou apaga branch.
- **Local.** O app não envia nada para fora.
- **Aprender antes de ver.** O app cobra o seu desenho antes de mostrar o dele.

---

## 2. Decisões que assumi (pode trocar)

| Decisão | Escolha | Motivo |
|---|---|---|
| Primeira dor a resolver | Entender código que já existe | Não precisa instrumentar nada |
| "Separar branches" | Ver e isolar mapas, cards e execuções por branch, e comparar. Sem mexer no Git | Evita perder trabalho |
| Forma do app | Web local, sem Electron na v1 | Menos coisa para manter |
| Backend | Python, FastAPI, SQLite | Python é a lacuna a fechar |
| Frontend | React, TypeScript, React Flow, layout com ELK | Nós clicáveis e posições editáveis |
| Integração com Claude Code | Servidor MCP | Sem chave de API; consome a cota da assinatura |
| Modelo do mapa | Dados (nós e ligações), nunca imagem | Dá para conferir, comparar e editar |

React seria novidade em relação ao que você mais usa. Se a ideia for gastar todo o aprendizado em IA, a alternativa é Angular com uma biblioteca de grafos.

---

## 3. Como funciona

```
 Você pede no Claude Code: "crie o fluxo do módulo de autenticação"
        │
        │  o Claude lê o código e chama as ferramentas MCP
        ▼
 Servidor MCP do Atlas ──► valida ──► SQLite
                             │
                             │  confere arquivo:linha no commit (git show)
                             ▼
 API FastAPI ──► interface React: mapa, branches, cards, execuções
```

"Subir o projeto" é registrar a pasta. Nada é copiado.

### Ferramentas MCP

| Ferramenta | Faz |
|---|---|
| `listar_projetos` | Projetos registrados |
| `obter_contexto` | Branch atual, commit, há mudança sem commit, mapas existentes |
| `obter_fluxo` | Mapa salvo, para o modelo atualizar em vez de recriar |
| `salvar_fluxo` | Grava nós e ligações |
| `salvar_card` | Explicação de um nó ou de uma ligação |

### Formato do fluxo

```json
{
  "modulo": "autenticacao",
  "commit": "a1b2c3d",
  "nos": [
    { "id": "src/Auth/AuthController.cs#Login", "tipo": "endpoint",
      "titulo": "POST /login", "arquivo": "src/Auth/AuthController.cs",
      "linha": 42, "simbolo": "Login" }
  ],
  "ligacoes": [
    { "de": "src/Auth/AuthController.cs#Login",
      "para": "src/Auth/LoginUseCase.cs#Execute",
      "tipo": "chama", "evidencia": "src/Auth/AuthController.cs:47" }
  ]
}
```

O identificador `caminho#simbolo` mantém o nó estável entre branches, mesmo que a linha mude.

### Conferência

| Situação | Como aparece |
|---|---|
| Arquivo, linha e símbolo conferem, e a evidência cita o destino | Linha cheia |
| Não deu para conferir | Linha tracejada |
| Arquivo ou símbolo não existe | Rejeitado, com o erro devolvido ao modelo |
| O código mudou depois do mapa | Nó marcado como desatualizado |

A conferência é por texto. Ela reduz invenção, mas não prova que a chamada acontece em execução. Análise com Roslyn (C#) fica para depois.

---

## 4. Branches

### O que a tela mostra

- Branches locais e remotas já conhecidas pelo repositório.
- Último commit, autor e data.
- Commits à frente e atrás da branch base.
- Se já foi incorporada à base.
- Quantos mapas tem e quantos estão desatualizados.
- Agrupamento por prefixo (`feature/`, `fix/` e outros que você definir).

### Separação

Cada mapa, card e execução pertence a `projeto + branch + commit`. Trocar a branch no seletor troca tudo o que aparece.

Uma branch nova **herda** da base os nós cujos arquivos não mudaram. Só o que mudou precisa ser gerado de novo, o que economiza tokens.

### Comparação

Escolhe duas branches e vê um mapa só:

| Cor | Significado |
|---|---|
| Verde | Nó ou ligação nova |
| Vermelho | Removido |
| Âmbar | Existe nas duas, mas o trecho mudou |
| Cinza | Igual |

Ao lado, a lista de arquivos alterados, separando os que aparecem no mapa dos que não aparecem.

A comparação só vale quando os dois lados têm mapa ou herança. Arquivo novo ainda não mapeado aparece como "sem mapa", nunca como "sem mudança".

### Regras de segurança do Git

- Só comandos de leitura: `for-each-ref`, `rev-list`, `log`, `diff`, `show`, `ls-tree`.
- Sem `fetch` automático. A tela mostra o que o repositório local já tem.
- Na v1, o mapa é gerado apenas para a branch em uso. As outras podem ser vistas e comparadas.
- Mudança sem commit é gravada como tal, com aviso no mapa.

---

## 5. Telas

```
┌ Atlas ── projeto ▾ ── branch ▾ ── comparar com ▾ ───────────────┐
│ Módulos     │            Mapa                    │ Nó          │
│ Auth      ● │  [API] ──► [Filtro] ──► [Modelo]   │ Explicação  │
│ RH        ◐ │                            │       │ arquivo:42  │
│ Logs      ○ │                      [Ferramenta]  │ tokens ↑ ↓  │
├─────────────┴────────────────────────────────────┴─────────────┤
│ Execuções: passo, duração, resultado, log                      │
└────────────────────────────────────────────────────────────────┘
● atual   ◐ desatualizado   ○ sem mapa
```

| Tela | Conteúdo | Fase |
|---|---|---|
| Projetos | Registrar pasta, resumo | 1 |
| Mapa | Fluxo, painel do nó, edição de posição | 1 |
| Branches | Lista, agrupamento, comparação | 2 |
| Estudo | Cards e "desenhe antes de ver" | 3 |
| Tokens | Entrada, saída e cache, por sessão e por mapa gerado | 4 |
| Execuções | Rastro real e logs | 5 |
| Laboratório | Mesmo pedido em modelos diferentes, lado a lado | 6 |

### "Desenhe antes de ver"

1. Você escolhe um módulo.
2. O app entrega os nós embaralhados, sem ligações.
3. Você liga.
4. O app mostra o que acertou, o que faltou e o que inventou.
5. O que você errou volta para revisão depois de alguns dias.

---

## 6. Visual (tema escuro)

| Uso | Cor |
|---|---|
| Fundo | `#0E1116` |
| Painel | `#161B22` |
| Borda | `#262D37` |
| Texto | `#E6EDF3` |
| Texto secundário | `#8B949E` |
| Destaque | `#4CC2B0` |
| Novo | `#3FB950` |
| Removido | `#F85149` |
| Alterado | `#D29922` |

- Fonte de interface sem serifa; monoespaçada para código, caminhos e números.
- Grade discreta no mapa; no máximo uma cor de destaque por tela.
- Estado nunca só por cor: usar também ícone ou traço.
- Sem brilho neon e sem enfeite de "IA".

Protótipo da tela do mapa antes de programar a interface, para você aprovar.

---

## 7. Dados

| Tabela | Campos principais |
|---|---|
| `projeto` | id, nome, caminho, branch_base |
| `mapa` | id, projeto, modulo, branch, commit, sujo, criado_em |
| `no` | mapa, chave, tipo, titulo, arquivo, linha, simbolo, verificado, x, y |
| `ligacao` | mapa, de, para, tipo, evidencia, verificada |
| `card` | no ou ligacao, pergunta, resposta, commit |
| `tentativa` | card ou mapa, data, acertos, erros |
| `uso` | sessao, mapa, modelo, entrada, saida, cache, quando |
| `execucao` / `passo` | rastro, ordem, no, duracao, status, log (fases 5 e 6) |

---

## 8. Segurança

- Servidor escuta só em `127.0.0.1`.
- Ler apenas arquivos dentro dos projetos registrados, resolvendo o caminho antes (contra path traversal).
- Nunca ler `.env`, chaves, certificados nem configuração de produção.
- Rodar o Git com lista de argumentos, sem montar comando em texto.
- Sanitizar o Markdown dos cards antes de exibir.
- Mascarar senhas e tokens em logs antes de gravar.
- Conferir a origem das requisições, para uma página da internet não chamar a API local.

**Código da empresa:** o app é local, mas o Claude Code envia o código ao provedor para analisar. Use em projeto do trabalho só com autorização, e confira a cláusula de propriedade intelectual antes de levar o app para lá.

---

## 9. Fases

Estimativa minha, com cerca de 6 horas por semana. Não é compromisso.

### Fase 0: validar (uma noite)
Pedir um diagrama Mermaid de um módulo de um projeto seu e contar ligações erradas e faltantes.
**Passa se:** pelo menos 7 em cada 10 ligações estiverem certas. Abaixo disso, a conferência vira o centro do projeto antes de qualquer tela.

### Fase 1: mapa (semanas 1 a 3)
Registrar projeto, banco, servidor MCP, `salvar_fluxo` com conferência, tela do mapa com painel do nó.
**Passa se:** você pede o fluxo no Claude Code, ele aparece no app, e clicar no nó mostra o trecho certo.

### Fase 2: branches (semanas 4 e 5)
Lista, separação por branch, herança, desatualizado, comparação.
**Passa se:** comparar duas branches mostra o que mudou, e o repositório continua idêntico (`git status` e branch atual inalterados).

### Fase 3: estudo (semanas 6 e 7)
Cards e "desenhe antes de ver".
**Passa se:** você usa em três módulos e o app registra sua evolução.

### Fase 4: tokens (semana 8)
Ler os transcritos do Claude Code e ligar o consumo ao mapa gerado, reaproveitando a ideia do claude-ledger.
**Passa se:** os totais batem com o claude-ledger na mesma sessão.

### Fase 5: execução real (semanas 9 a 11)
Endpoint local para receber rastros (formato OpenTelemetry), linha do tempo, logs no nó.
O roteador de IA entra aqui como primeiro programa observado.
**Passa se:** uma chamada real acende o caminho no mapa, com tempo e tokens.

### Fase 6: laboratório (semanas 12 e 13)
Repetir um pedido em modelos diferentes e comparar resposta, tokens e tempo.
**Passa se:** dá para decidir entre dois modelos olhando números.

**Parada honesta:** ao fim da fase 2 o app já é útil. Se o fôlego acabar, pare ali, publique e escreva o README.

---

## 10. Evals: o que prova que funciona

Criar 5 mapas de referência **feitos à mão por você**, em projetos pessoais.

| Métrica | Pergunta |
|---|---|
| Precisão das ligações | Das que o modelo desenhou, quantas existem? |
| Cobertura | Das que existem, quantas ele achou? |
| Aproveitamento da conferência | Linha cheia erra menos que tracejada? |
| Custo | Quantos tokens por módulo? |
| Herança | Quantos tokens a atualização economiza contra gerar de novo? |

Rodar de novo a cada mudança no prompt ou nas ferramentas e registrar no README. Esses números são o que você mostra em entrevista.

---

## 11. Quem faz o quê

| Você escreve à mão | Pode delegar |
|---|---|
| Servidor MCP | Estrutura inicial do React |
| Conferência das ligações | Estilos |
| Comparação entre branches | Telas de cadastro |
| Os 5 mapas de referência e os evals | Ícones e ajustes visuais |

Critério: o que você precisa explicar numa entrevista, você escreve.

---

## 12. Riscos

| Risco | Resposta |
|---|---|
| Modelo inventa ligações | Fase 0 e conferência |
| Design consome o tempo | Padrão visual simples na fase 1, acabamento no fim |
| Mapa grande vira emaranhado | Um módulo por mapa, limite de cerca de 30 nós, agrupar o resto |
| Refazer o claude-ledger | Tokens só na fase 4, restritos ao mapa |
| Projeto não terminar | Cada fase entrega algo usável |
| Cota da assinatura | Herança e atualização só do que mudou |

### Fora do escopo

Editor de código, operações de escrita no Git, várias pessoas usando, hospedagem na nuvem, desenho livre no estilo Excalidraw.

---

## 13. Próximo passo

Fazer a fase 0 em um projeto pessoal pequeno e anotar: ligações certas, erradas e faltantes.
