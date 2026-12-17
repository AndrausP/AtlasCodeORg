# Atlas

O mapa do seu sistema: o Claude Code desenha o fluxo de um módulo, o Atlas confere no código se é verdade e ajuda você a aprender o caminho.

## Ligar

Precisa de Python 3.12, Node 24 e Git.

```powershell
.\iniciar.ps1
```

Abre em http://127.0.0.1:8777. Na tela **Projetos** há um botão para criar um projeto de exemplo.

Se o PowerShell recusar o script: `powershell -ExecutionPolicy Bypass -File .\iniciar.ps1`

## Download pronto

Em **Releases** há um `.zip` para Windows: extraia e abra `Atlas\Atlas.exe`. Não precisa instalar Python nem Node.

## Aplicativo de área de trabalho

```powershell
.\empacotar.ps1
```

Gera `desktop\Atlas\Atlas.exe` (janela própria, pela WebView2 do Windows) e um atalho na área de trabalho. Precisa rodar `iniciar.ps1` uma vez antes. Feche o Atlas antes de reempacotar.

- Os dados do aplicativo ficam em `%LOCALAPPDATA%\Atlas`, separados de `dados/` usado pelo `iniciar.ps1`.
- O Claude Code usa `desktop\Atlas\atlas-mcp.exe`; o comando pronto aparece na tela **Projetos**.
- Fechar a janela encerra o servidor. Execuções só são recebidas com o aplicativo aberto.

## Conectar ao Claude Code

A tela **Projetos** mostra o comando pronto (`claude mcp add --scope user atlas -- ...`). Rode uma vez no terminal. Depois, na pasta do seu projeto:

> Use o Atlas para criar o fluxo do módulo de login e um card explicando cada nó.

## Telas

| Tela | Para quê |
|---|---|
| Projetos | Registrar pastas. O Atlas só lê |
| Mapa | Ver o fluxo, o código de cada ponto, as explicações |
| Branches | Separar branches e comparar o que muda no fluxo |
| Execuções | Passos, tempos e logs que o seu programa enviar |
| Laboratório | Mesmo pedido em vários modelos |

## Organograma

No mapa, **Personalizar** muda a direção (vertical ou horizontal), o tipo de linha (curva, degrau, reta), o espaçamento, os detalhes dos blocos, os rótulos, a grade e o minimapa. A escolha fica salva neste computador. Arraste os blocos para ajustar à mão; **Reorganizar** volta ao layout automático.

**Exportar** gera SVG, PNG, JSON ou Mermaid. **Tela cheia** abre o mapa sobre a janela inteira (Esc sai).

## O que o Atlas confere

- Todo arquivo e símbolo citado precisa existir; se um for inventado, o mapa inteiro é recusado.
- Uma ligação só aparece como conferida se a linha indicada como prova cita o destino. Sem prova, aparece tracejada.
- Se o código muda depois, o ponto fica marcado como desatualizado.

A conferência é por texto. Ela não entende o programa como um compilador: chamadas por reflexão, injeção de dependência ou nomes montados em tempo de execução podem ficar sem prova.

## Privacidade

- O servidor só escuta em `127.0.0.1`.
- Os dados ficam em `dados/atlas.db` (no aplicativo, em `%LOCALAPPDATA%\Atlas\atlas.db`).
- Arquivos como `.env` e certificados nunca são lidos.
- **O Claude Code envia ao provedor o código que ele lê.** Em projeto de trabalho, use só com autorização.
- O Laboratório com modelos Claude gasta a sua cota.

## Enviar execuções do seu programa

`POST /api/rastros` com JSON:

```json
{
  "projeto": 1,
  "modulo": "finalizar pedido",
  "nome": "teste",
  "passos": [
    { "no": "loja/api.py#criar_pedido", "titulo": "Entrada", "duracao_ms": 12, "status": "ok", "log": "ok" }
  ]
}
```

## Desenvolver

```powershell
cd backend;  .\.venv\Scripts\python.exe -m pytest -q     # testes
cd frontend; npm run dev                                 # interface com recarga
```

Plano completo e próximas fases: [PLANO.md](PLANO.md).
