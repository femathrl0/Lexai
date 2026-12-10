# Como rodar o Lexai do zero e como contribuir

Testado em 09/12/2026 numa máquina Linux limpa (contêineres `ubuntu:24.04` e `node:22-bookworm`, sem nada instalado
antes), clonando do GitHub e usando só os comandos abaixo. Os tempos são os medidos nesse teste, com internet
doméstica; a primeira vez de cada passo é a mais lenta, porque baixa pacotes.

São três caminhos, do mais leve ao mais pesado:

1. [Só testes](#caminho-1-só-testes-sem-serviços): não precisa de Docker nem de modelo. É o que o CI roda.
2. [App local sem LLM](#caminho-2-app-local-sem-llm): sobe banco, fila, backend, worker e frontend e analisa um PDF
   fictício de ponta a ponta. A explicação da LLM fica de fora.
3. [Com LLM](#caminho-3-com-llm-mac-m4): o que muda no Mac M4 da demo.

Sem `make` (por exemplo, no Windows): cada alvo do `Makefile` é um comando só; o comando equivalente aparece ao lado.

## Caminho 1: só testes (sem serviços)

Precisa de: `git`, `curl` e `make`. O `uv` instala o Python certo sozinho.

| # | Comando | Saída esperada | Tempo |
|---|---|---|---|
| 1 | `curl -LsSf https://astral.sh/uv/install.sh \| sh` e depois `source $HOME/.local/bin/env` | `everything's installed!` | 2 s |
| 2 | `git clone https://github.com/femathrl0/Lexai.git && cd Lexai` | | 3 s |
| 3 | `make setup` (`uv sync --group dev --group backend --group legado --group avaliacao-ocr`) | termina sem `error:`; cria `.venv` com Python 3.12 | 30 a 50 s |
| 4 | `make test` (`uv run pytest -q -m "not integracao"`) | `1006 passed, 2 skipped, 33 deselected` | 1 min 15 s |
| 5 | `make lint` (`uv run ruff check .`) | `All checks passed!` | 1 s |

Os 33 "deselected" são os testes de integração, que precisam do PostgreSQL (caminho 2 ou
`LEXAI_TEST_DATABASE_URL`; ver o `README.md`).

### Erros encontrados no teste e a solução

| Erro | Causa | Solução (já no repositório) |
|---|---|---|
| `onnxruntime==1.32.0 ... doesn't have a source distribution or wheel for the current platform` / `You're using CPython 3.15` | O projeto aceita Python 3.12 ou mais novo, e o `uv` pegava o mais novo (3.15), para o qual o onnxruntime ainda não tem pacote. O CI não via porque instala o 3.12. | `.python-version` com `3.12`: o `uv` passa a usar essa versão sozinho. |
| `11 errors during collection` com `No module named 'tiktoken'` e `No module named 'pandas'` | O `make setup` instalava só os grupos padrão (`dev` e `backend`), e esses testes usam o grupo `legado`. | `make setup` instala os mesmos grupos do CI. |

## Caminho 2: app local sem LLM

Precisa de: o caminho 1 e mais **Docker** (com `docker compose`), **Node 20 ou mais novo** (testado com o 22) e `jq`
(só para o teste pela linha de comando do passo 9).

| # | Comando | Saída esperada | Tempo |
|---|---|---|---|
| 1 | `cp .env.example .env` | | |
| 2 | `make up` (`docker compose -f infra/docker-compose.yml --env-file .env up -d`) | 4 contêineres `Started`: postgres, redis, mlflow, minio | 40 s (mais o download das imagens na primeira vez) |
| 3 | `uv sync --group dev --group backend --group legado --group avaliacao-ocr --group worker` | sem `error:` | 1 s depois do `make setup` |
| 4 | `make migrar` (`uv run --env-file .env alembic upgrade head`) | sem erro | 1 s |
| 5 | num terminal: `make backend` (`uv run --env-file .env uvicorn backend.main:app --reload`) | `"msg": "backend no ar"` e `Uvicorn running on http://127.0.0.1:8000` | 5 s |
| 6 | noutro terminal: `LEXAI_SEM_LLM=1 make worker` | `*** Listening on perguntas, documentos, ingestao_juridica...` | 5 s |
| 7 | `uv run --group worker python scripts/gerar_pdfs_demo.py` | 4 PDFs fictícios em `dados/output/demo/` | 1 s |
| 8 | noutro terminal: `make frontend` (`cd frontend && npm install && npm run dev`) e abrir **http://localhost:5173** | a página inicial; entrar como visitante e enviar um dos PDFs | 5 s |
| 9 | (opcional, sem navegador) o roteiro abaixo | eventos `status`, `frase`, `aviso` e `concluido` | 4 s por PDF |

```bash
V=$(curl -s http://127.0.0.1:8000/auth/termos | jq -r .versao)
curl -s -c /tmp/c -b /tmp/c -X POST http://127.0.0.1:8000/auth/visitante -H 'Content-Type: application/json' \
  -d "{\"termos_versao\":\"$V\"}"
ID=$(curl -s -c /tmp/c -b /tmp/c -X POST http://127.0.0.1:8000/tarefas/documentos \
  -F "arquivo=@dados/output/demo/acordao_gestante.pdf;type=application/pdf" -F guardar=false | jq -r .tarefa_id)
curl -sN -b /tmp/c "http://127.0.0.1:8000/tarefas/$ID/eventos?desde=-1"   # Ctrl+C depois do "concluido"
```

No teste, o `acordao_gestante.pdf` gerou 2 `status`, 6 `frase`, 1 `aviso` e o `concluido`, em 4 segundos. Sem
`LEXAI_SEM_LLM=1`, o worker tenta chamar a LLM para a explicação: veja o caminho 3.

Para desligar: `Ctrl+C` no backend, no worker e no frontend, e `make down`.

O caminho 2 não precisa do `dvc pull` nem do `make preparar-modelos`: o documento é analisado por regras, e os modelos
que vêm do Hugging Face só são carregados quando a pergunta vai para a busca e a LLM.

### Erros encontrados no teste e a solução

| Erro | Causa | Solução |
|---|---|---|
| Todo documento termina em `"tipo":"erro"`, "Não consegui terminar a análise do documento", e o log do worker mostra `No such file or directory: '.../prompts/.md'` | O `.env.example` traz `LEXAI_PROMPT_ANALISE=` vazio, e o código usava o valor vazio no lugar do padrão. | Corrigido no código: variável vazia no `.env` agora cai no padrão (também para `LEXAI_PROMPT_COMUNICACAO` e `LEXAI_PREVISOES_DIR`). |
| `make up` falha com a porta 15432 em uso | Outro PostgreSQL já usa a porta (no teste, o banco pgvector do `lex_clt.ai`). | No `.env`, troque `POSTGRES_PORT` e a porta dentro de `DATABASE_URL` (por exemplo, 25432). Não precisa parar o outro banco. |
| `npm run dev` falha com `Cannot find native binding` (`@tailwindcss/oxide`) | Node 18, que é o que o `apt` do Ubuntu 24.04 instala. O Tailwind 4 exige Node 20 ou mais novo. | Instale o Node 22 (por exemplo, com o [nvm](https://github.com/nvm-sh/nvm): `nvm install 22`). |
| A página não abre em `http://127.0.0.1:5173` | No Node 22, o Vite escuta em `localhost`, que pode ser só IPv6. | Abra **http://localhost:5173**. |
| `dvc pull` falha | O remoto do DVC (`.dvc/config`) é a pasta `../../lexai-dvc-remote`, que só existe na máquina de quem a criou. | Não é preciso para os caminhos 1 e 2. Para os dados versionados, peça a pasta ao Felipe e ajuste a `url` em `.dvc/config`. |

## Caminho 3: com LLM (Mac M4)

Só descrito, porque precisa do Mac M4 da demo (o contêiner não acessa a GPU do M4).

- **Ollama** com o `qwen3:8b` (Q4): `ollama serve` e `ollama run qwen3:8b "ok"` para aquecer. A versão q8_0 não cabe
  no orçamento de 16 GB (`treino/relatorios/memoria_latencia_m4.md`).
- `make preparar-modelos`: baixa a LLM e os modelos em uso do Hugging Face (embeddings, reranker e verificador NLI).
- O worker roda **nativo no macOS**, fora do Docker, sem o `LEXAI_SEM_LLM=1`: `make worker`.
- Ollama e uma rodada de avaliação não rodam juntos no M4.

O passo a passo do dia da apresentação, com o que fazer se algo der errado, está no
[roteiro da demo](roteiro-demo.md).

## Como contribuir

1. **Uma issue, uma branch, um PR.** Branch com o nome da tarefa (`contrib/<sigla>-<assunto>`, por exemplo
   `contrib/j2-como-rodar`), a partir da `main`.
2. **PR pequeno**, que fecha a issue (`Fecha #N`) e segue o modelo `.github/pull_request_template.md`.
3. **Revisor:** o par do cargo (tabela em `README.md` e em `docs/contribuicoes-11-12.md`). Conteúdo jurídico passa pela
   Curadoria (etiqueta `revisao-juridica`).
4. **CI verde é condição para o merge.** Antes de abrir o PR: `make test`, `make lint` e, se mexeu no frontend,
   `cd frontend && npm test`.
5. **Contrato, modelo, prompt e índice** têm regras próprias: contrato muda em PR só para isso; modelo, prompt e
   índice passam pelo ciclo de MLOps (ver `README.md`, "Como o trabalho anda").
6. **Dado pessoal (RNF01):** nada de dado pessoal em exemplo, teste, log, captura de tela ou arquivo versionado. Use os
   documentos fictícios (`scripts/gerar_pdfs_demo.py`, `avaliacao/multimodal/documentos/`). Nunca suba documento real
   de alguém, nem o `.env`.
