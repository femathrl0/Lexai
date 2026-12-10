# Servidor MCP do Lexai

Permite que um assistente compatível com o [Model Context Protocol](https://modelcontextprotocol.io) (Claude Code,
VS Code, Claude Desktop) use o Lexai. É um cliente da API: triagem, fontes, verificação e avisos são os do app.

## Ferramentas

| Ferramenta | O que faz |
|---|---|
| `verificar_servico` | Diz se API, fila e worker estão no ar |
| `consultar_processo` | Pelo número, busca no DataJud (CNJ) classe, órgão, assuntos e movimentos; não precisa da API local |
| `perguntar` | Responde a uma pergunta trabalhista, frase a frase com fonte; aceita `documento_id` |
| `analisar_documento` | Envia um PDF ou foto desta máquina e devolve a explicação; o `tarefa_id` serve de `documento_id` |
| `acompanhar_tarefa` | Retoma uma tarefa que passou do tempo de espera |

## Como usar

1. Instale a dependência no ambiente do projeto: `uv pip install -r mcp_lexai/requirements.txt` ou `.venv/bin/pip install -r mcp_lexai/requirements.txt` (repita depois de um
   `uv sync`). Ela ainda não está no `pyproject.toml`; um `uv sync` a remove. Sem o pacote, os testes
   deste servidor são pulados, inclusive no CI.
2. Suba o projeto: `make up`, `make backend` e `make worker`, com o Ollama aberto.
3. Conecte o cliente:
   - **Claude Code:** abra esta pasta; o `.mcp.json` já declara o servidor (aprove quando perguntar e confira em `/mcp`).
   - **Outros clientes:** comando `<pasta do projeto>/.venv/bin/python`, argumentos `-m mcp_lexai`, variável
     `PYTHONPATH=<pasta do projeto>`.

| Variável | Padrão | Uso |
|---|---|---|
| `LEXAI_API_URL` | `http://127.0.0.1:8000` | endereço do backend |
| `LEXAI_MCP_ESPERA_S` | `600` | quanto cada chamada espera pela tarefa |
| `LEXAI_EMAIL` e `LEXAI_SENHA` | vazio | entra com uma conta (`/auth/login`) para perguntas e documentos |
| `LEXAI_ACEITAR_TERMOS` | vazio | `1` abre sessão de visitante, aceitando a versão vigente dos termos (`/auth/visitante`) |
| `DATAJUD_API_KEY` | vazio | chave pública do DataJud, só para `consultar_processo` |

## Consulta de processos (DataJud)

Pegue a chave pública vigente em <https://datajud-wiki.cnj.jus.br/api-publica/acesso> e defina `DATAJUD_API_KEY` no
ambiente ou no arquivo `.env` na raiz do projeto, que o git ignora. Não grave a chave em arquivo versionado.

- Só por número, só Justiça do Trabalho. Não há busca por nome ou CPF. Registro com sigilo não é exibido.
- Quem sabe o número consulta: o MCP não confere se a pessoa é parte no processo.
- **A consulta não passa pelo backend nem pede sessão:** o MCP usa a chave direto, nesta máquina.
- O número vai para o CNJ, e o resultado vai para o modelo do assistente.
- Em 08/12/2026, a consulta a um processo real do TRT13 respondeu em cerca de 10 s. A chave pública é a mesma para
  todos e o CNJ às vezes devolve 429 (excesso de requisições): o cliente espera e tenta de novo. Antes de usar, leia o
  termo de uso vigente; a versão 1.1 limita a 120 requisições por minuto.

## Privacidade e limites

- O retorno das ferramentas vai para o modelo do assistente, que pode estar na nuvem. Use documentos fictícios ou com
  consentimento da pessoa.
- O documento é enviado com `guardar=false` e nome neutro, e o trecho literal dele não é devolvido. As frases sobre o
  documento são devolvidas.
- Perguntas e documentos exigem sessão na API. O MCP abre uma com `LEXAI_EMAIL`/`LEXAI_SENHA` ou, com
  `LEXAI_ACEITAR_TERMOS=1`, como visitante; sem nenhuma das duas, a ferramenta explica o que configurar. Ligue
  `LEXAI_ACEITAR_TERMOS` só se quem usa o assistente leu os termos (`GET /auth/termos`): o MCP não aceita por ninguém
  sem essa variável. A sessão é reaproveitada entre chamadas e renovada uma vez se expirar.
  Cada tarefa pertence à sessão que a criou: reiniciado o cliente MCP, a sessão é outra e `acompanhar_tarefa` não
  retoma uma tarefa antiga. Não exponha o backend desta
  máquina na rede.
- As respostas são geradas por IA, podem conter erros e não substituem orientação jurídica.

## Agentes: consulta e explicação

| Agente | Papel | Usa LLM? |
|---|---|---|
| Consulta (`agentes/consulta.py`) | chama `consultar_processo` pelo MCP e entrega os dados, sem interpretar | não |
| Explicador (`agentes/explicador.py`) | monta o resumo e explica cada movimento em linguagem simples | opcional (`--com-ia`), só para movimento fora do glossário |

    .venv/bin/python -m mcp_lexai.agentes <número do processo>
    .venv/bin/python -m mcp_lexai.agentes --exemplo      # dados inventados, sem consultar o DataJud
    .venv/bin/python -m mcp_lexai.agentes <número> --com-ia

Por padrão só o glossário explica; movimento fora dele sai sem explicação. Com `--com-ia`, a LLM local (Ollama,
`LLM_MODELO`) recebe só o nome do movimento; no primeiro teste ela explicou errado "conversão do julgamento em
diligência". Frase com conselho, número, prazo ou promessa
é descartada. As explicações marcadas com `[IA]` não têm fonte, e o glossário ainda precisa de revisão jurídica.
