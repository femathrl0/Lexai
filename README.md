# Lexai

Aplicação que ajuda trabalhadores a **compreender seus processos trabalhistas**: identifica o tipo de documento e a fase, explica a decisão em linguagem simples, mostra os possíveis próximos passos e fundamenta cada frase em um trecho do documento, da lei ou da jurisprudência — **sem substituir a orientação jurídica profissional**.

Toda decisão de arquitetura e processo está no [Manual de MLOps e arquitetura](docs/manual.md). Mudou a decisão? Muda o manual primeiro, depois o código.

## Princípios

1. **Explica, não aconselha.** Nunca diz o que a pessoa deve fazer.
2. **Toda frase tem origem** (RNF03).
3. **O que tem resposta certa é medido, não gerado.** A LLM só escreve a explicação.
4. **Nada vai ao usuário sem passar por um portão de qualidade.** O verificador é o último portão.
5. **Dado pessoal só fica com consentimento** (RNF01).

## Sistema multiagente (entrega 20/11)

Triagem → Pesquisa → Análise → Comunicação → Validação, coordenados por um Orquestrador. Documentação, diagramas e demo em [`docs/agentes/arquitetura.md`](docs/agentes/arquitetura.md).

```bash
uv run --group worker python -m worker.evidencia.agentes.demo "Quais verbas recebo na demissão sem justa causa?"
```

## Arquitetura em uma linha

`frontend (React)` → `backend (FastAPI)` → `Redis (filas perguntas > documentos > ingestao_juridica)` → `worker (único que carrega modelos)` → `PostgreSQL + pgvector (corpus_juridico, trechos_usuario)`; apoio: `MinIO` (originais com opt-in) e `MLflow` (registro de modelos).

## Cargos

Desde 03/12, com a Mayara e o João ausentes, a equipe ativa tem três pessoas ([decisão 0015](docs/decisoes/0015-equipe-de-tres.md)). Guia da reta final: [`docs/plano-final.md`](docs/plano-final.md).

| Pessoa | Cargos | Revisa | Issues |
|---|---|---|---|
| Felipe ([@femathrl0](https://github.com/femathrl0)) | Eng. de ML e MLOps, Eng. de IA (LLM e RAG), portões | PRs do Davi | [atribuídas](../../issues?q=is%3Aopen+assignee%3Afemathrl0) |
| Davi ([@Withy-S](https://github.com/Withy-S)) | Eng. de software, Eng. de dados | PRs do Felipe | [atribuídas](../../issues?q=is%3Aopen+assignee%3AWithy-S) |
| Laisa ([@paiva-l](https://github.com/paiva-l)) | Cientista de dados, Curadoria jurídica | aprova o conteúdo jurídico | [atribuídas](../../issues?q=is%3Aopen+assignee%3Apaiva-l) |

Ausentes: Mayara ([@MayaraVieiraa](https://github.com/MayaraVieiraa), Eng. de IA) e João ([@joaomarcosmelo2023](https://github.com/joaomarcosmelo2023), Eng. de software).

## Primeiro dia

Guia testado do zero numa máquina limpa, com a saída esperada, o tempo e os erros comuns de cada passo: [`docs/como-rodar.md`](docs/como-rodar.md). Os passos 3 e 4 abaixo só são necessários para rodar com a LLM.

```bash
# 1. ferramentas: uv, Docker, Ollama, Node 22
curl -LsSf https://astral.sh/uv/install.sh | sh
# 2. ambiente
cp .env.example .env            # troque as senhas
make setup                      # uv sync (backend + dev)
make up                         # Postgres+pgvector, Redis, MLflow, MinIO
make migrar                     # alembic upgrade head
make test                       # tudo verde = ambiente certo
# 3. modelos (LLM quantizada, embeddings, cross-encoders) e memória livre
make preparar-modelos
# 4. dados versionados (pasta compartilhada do DVC; ajuste a url em .dvc/config se preciso)
uv run --group treino dvc pull
# 5. rodar
make backend   # http://127.0.0.1:8000/docs
make worker    # nativo no macOS, fora do Docker (GPU do M4)
make frontend  # http://localhost:5173
```

Depois: ler o [guia de anotação](avaliacao/README.md) e anotar dez documentos; combinar com o par um horário fixo de revisão.

### Atualização de autenticação e privacidade (#92 e #93)

Aplique `uv run alembic upgrade head` (migração `0004`) antes de atualizar backend e worker juntos. Sessões antigas sem a versão do aviso exigem novo login. Sirva frontend e API pela mesma origem; em produção, use HTTPS e `LEXAI_AMBIENTE=producao` para o cookie Secure. A guarda exige MinIO disponível e chave de cifra configurada. A migração expira as sessões antigas de visitante porque jobs anteriores podiam conter o token. A pessoa pode iniciar uma nova sessão de visitante.

A exclusão grava as referências necessárias em `limpezas_pendentes` na mesma transação que remove os dados do PostgreSQL. Após o commit, o backend limpa a fila, o cache e os arquivos. O expurgo repete operações pendentes a cada 30 segundos. HTTP 202 ao excluir a conta indica que ainda há limpeza externa pendente. Antes de reverter a migração, confira se a tabela está vazia.

Os testes comuns incluem as políticas de aceite, limites e isolamento. Para testar também cadastro, exclusão, expiração, consentimento e replay SSE com banco real, aponte `LEXAI_TEST_DATABASE_URL` para um PostgreSQL de testes e rode `uv run pytest tests/backend/test_privacidade_postgres.py -m integracao -q`. Cada teste usa um schema próprio, removido ao terminar; esse conjunto não exige pgvector. O CI executa esses testes com PostgreSQL 17. A [decisão 0017](docs/decisoes/0017-sessoes-e-privacidade.md) registra o comportamento e os limites.

## Demo: interface, reconexão e coleta de fotos (#86, #87, #88)

O resumo mantém cada explicação ao lado do trecho literal e da fonte; no celular, o trecho aparece logo abaixo. As seis etapas vêm dos eventos `status`; recusa, nova foto, ausência de fonte e encaminhamento aparecem como avisos. O aviso de limites do Lexai permanece visível em todas as telas.

O SSE aceita `?desde=N`, o alias anterior `?ultimo_ordem=N` e o cabeçalho `Last-Event-ID`; usa o maior cursor informado. A inscrição no canal acontece antes do snapshot do banco, para cobrir a corrida entre replay e eventos novos. As mensagens levam `id: <seq>` e duplicatas são descartadas. `npm test`, em `frontend/`, verifica reconexão, UTF-8 dividido entre chunks, duplicatas e esgotamento de tentativas.

Para a coleta #88, rode `uv run python -m avaliacao.multimodal.fotos_grupo preparar`: gera quatro PDFs para imprimir e `dados/raw/fotos_grupo/COLETA.md`, com um roteiro de 20 capturas e o `gabarito.json`. O comando preserva uma coleta já existente. Fotografe somente as folhas fictícias indicadas; copie cada imagem para o nome previsto e marque `capturada: true`. `uv run python -m avaliacao.multimodal.fotos_grupo validar` verifica se a coleta está pronta. PDFs e fotos ficam fora do Git.

Depois da coleta, instale os motores de ambos os leitores e rode `uv run --group avaliacao-ocr --group ocr python -m avaliacao.multimodal.avaliar_leitura --fotos-reais dados/raw/fotos_grupo`. A comparação usa as mesmas páginas como referência e gera JSON/Markdown em `avaliacao/multimodal/resultados/`, com CER/WER das fotos aceitas, recusas, versões dos pacotes e hashes das imagens e PDFs. Motor indisponível interrompe a avaliação. Sem fotos reais, não há métricas nem aprovação do portão #35; a escolha das três fotos da demo continua pendente.

## Catálogo e origem das respostas (#127 e #128)

Backend e worker usam os catálogos com fontes de `corpus/catalogo/`, pelo carregador comum em `comum/catalogo.py`; a tela conserva os textos, fases, referências e o estado de revisão jurídica do worker. Os detalhes estão em [`corpus/README.md`](corpus/README.md).

Ao receber `concluido`, o chat e o resumo do documento guardam `versoes` e mostram o bloco fechado “De onde veio esta resposta”. Ele exibe somente os metadados informados: motor, corpus/índices, identificador do prompt, hash e modelos. Os campos `motor` e `prompt_sha256` são opcionais no contrato; o frontend não tenta adivinhá-los quando o produtor não os envia. Pergunta, documento, e-mail e campos desconhecidos não entram nesse bloco. `npm test` cobre essa separação e as respostas antigas sem os campos novos.

## Como o trabalho anda

O [datasheet do acervo](docs/datasheet.md) (#36) e o [relatório de dados](docs/relatorio_dados.md) (#43) documentam os dados disponíveis, a proveniência e as limitações de anonimização, anotação e coleta. A evidência agregada fica em `docs/evidencias/acervo.json`. Rode `uv run python -m avaliacao.auditar_acervo --conferir` para conferir os dados versionados sem regravar a evidência; essa checagem também faz parte do CI. Contagens e hashes não representam aprovação da Curadoria ou comprovação de anonimização completa.

- Toda tarefa nasce de um entregável da semana e vira issue (milestone `Semana N`, label do cargo e do requisito).
- **PR pequeno**, uma branch por tarefa; o par revisa em até um dia útil; CI verde + aprovação = entra.
- **Contrato muda em PR próprio**, aprovado por quem produz e por quem consome.
- **Modelo, prompt e índice mudam pelo ciclo de MLOps**: versão candidata → portões no CI → Curadoria. Ninguém troca à mão o que está "em uso".
- **Revisão jurídica** tem fila própria: label `revisao-juridica`, com rascunho e fonte.
- **Decisão nova** vai para [`docs/decisoes/`](docs/decisoes/) antes do código.

## Onde fica cada coisa

| Pasta | O que guarda | Dono |
|---|---|---|
| `frontend/` | App React + TypeScript (Vite) | Eng. de software |
| `backend/` | API FastAPI, autenticação, consentimento, SSE — **sem bibliotecas de ML** | Eng. de software |
| `contratos/` | Contratos Pydantic entre módulos e eventos SSE | Eng. de software, com aprovação dos dois lados |
| `worker/leitura/` | Leitor e segmentador por regras | Eng. de dados |
| `worker/modelos/` | Carregamento e inferência dos classificadores, reranker e verificador | Eng. de ML |
| `worker/evidencia/` | Recuperador, explicador, guardas, encadeamento | Eng. de IA |
| `worker/ingestao/` | Ingestão jurídica (divisão estrutural, embeddings, publicação) | Eng. de dados + Eng. de IA |
| `treino/` | Scripts de treino, sempre rastreados no MLflow | Eng. de ML |
| `avaliacao/` | Suíte de avaliação, casos armadilha, pares-ouro, regressão jurídica, notebooks | Cientista de dados |
| `dados/` | Ponteiros do DVC; nunca dados crus no Git | Eng. de dados |
| `corpus/` | Manifesto das fontes jurídicas versionadas | Eng. de IA + Curadoria |
| `prompts/` | Prompts versionados | Eng. de IA |
| `infra/` | Docker Compose e migrações do banco | Eng. de software |
| `docs/` | Manual, decisões, model cards, datasheet, documentos herdados | Todos |

## Origem

Este repositório reorganiza, no layout do manual, todo o trabalho desenvolvido em [`paiva-l/lex_clt.ai`](https://github.com/paiva-l/lex_clt.ai) até a tag `v3.6` (commit `ca77933`, 2026-12-03): RAG de legislação (26 normas com EC 141/2026 e nota do divisor LC 150, `ec141_2026_notas_divisor`, Recall@3 = 1,00 no dev), base reduzida e indexada de jurisprudência (20.000 docs / 303.257 chunks), base de precedentes do TST (`lex_precedentes`: 1.493 registros / 1.268 chunks), geração em duas etapas com tool calling (`v3.6`), guardas v3, juiz Gemma 3 27B/12B, serviço streaming standalone (`scripts/servir_lexia.py`) e protótipo multiagentes LangGraph (`worker/evidencia/multiagentes/`). Como o motor v3.6 funciona e como evoluiu: [`docs/motor-v36.md`](docs/motor-v36.md). Os documentos originais estão em [`docs/legado/`](docs/legado/); o mapa de migração está em [`docs/legado/MIGRACAO.md`](docs/legado/MIGRACAO.md).

> O app explica o que o documento diz; não substitui advogado, Defensoria Pública ou o setor de atermação.

## MLOps e deploy

- **Pipeline de ML:** `make pipeline` (DVC: só refaz o que mudou), `make portao-regressao`, `make esquemas`; parâmetros em `params.yaml`; relatórios em `treino/relatorios/`; consolidado em `treino/relatorios/final.md`.
- **Modelos em uso:** `worker/modelos/em_uso.yml` (ou o alias `em-uso` no MLflow); promoção e rollback com `treino/promover.py`; cards em `docs/model-cards/`.
- **Relatório de MLOps:** [`docs/relatorio_mlops.md`](docs/relatorio_mlops.md) · ML Test Score: [`treino/ml_test_score.md`](treino/ml_test_score.md).
- **Reta final:** [`docs/plano-final.md`](docs/plano-final.md) (análise, divisão, cronograma e todas as issues).
- **Deploy:** [`docs/deploy.md`](docs/deploy.md) (`infra/docker-compose.prod.yml`, imagens no GHCR); hospedagem em aberto na [decisão 0012](docs/decisoes/0012-hospedagem.md).
