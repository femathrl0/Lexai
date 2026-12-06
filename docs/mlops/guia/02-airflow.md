# 2. Airflow

## O que é
O Apache Airflow (3.1.3 aqui) é um orquestrador: descreve um trabalho como um **DAG** (grafo acíclico de tarefas com dependências), executa as tarefas na ordem, tenta de novo as que falham e guarda o histórico de cada execução.

## Por que é essencial
O ciclo de vida tem passos lentos (uma avaliação no M4 leva horas), passos que dependem de gente (aprovação) e passos que só fazem sentido se o anterior passou. Sem orquestrador, isso vira cron e memória de quem roda: sem histórico, sem retentativa, sem visão do que parou onde (decisão 0014).

## Como funciona aqui
- **5 DAGs** em `orquestracao/dags/`: `lexai_corpus` (sob demanda), `lexai_motor` (por Asset), `lexai_monitoramento` (diário, 6 h de Brasília), `lexai_manutencao` (diário), `lexai_treino` (semanal).
- **O Airflow só chama comandos do projeto** (`orquestracao/etapas.py`), num venv separado na imagem (`infra/docker/airflow.Dockerfile`). A lógica de decisão fica em **funções puras** (`orquestracao/decisoes.py`: `corpus_pode_seguir`, `precisa_promover`, `resumo_para_aprovacao`), testadas no CI sem o Airflow instalado. `make checar-dags` confere o grafo de cada DAG.
- **Aprovação humana:** `ApprovalOperator` (HITL do Airflow 3.1) em `aprovacao_curadoria` e `aprovacao_felipe`, com a tabela dos números na própria tela.
- **Assets:** `promover` do corpus e `checar_prompts` emitem Assets; `lexai_motor` tem `schedule=(Asset(corpus) | Asset(prompts))`, então roda quando um deles muda, e não num horário.
- **Curto-circuito:** `@task.short_circuit` (`regressao_ok`, `precisa_promover`, `houve_alerta`) encerra o DAG sem falha quando não há o que fazer.
- **Rollback:** a tarefa `rollback` tem `trigger_rule="one_failed"` e só desfaz a versão registrada na própria execução.

## Conceitos que caem
- **Idempotência:** rodar de novo dá o mesmo estado. Aqui cada execução escreve na sua pasta (`pasta_jinja`, por `run_id`), o cache de avaliação reaproveita respostas, e promover algo já em uso não muda nada (`precisa_promover` falso).
- **Retentativas:** `retries` em monitoramento, manutenção e treino. No `lexai_motor` não há retentativa automática: uma avaliação de horas que falha deve ser olhada, não repetida às cegas, e métrica ausente vira veto.
- **Orquestrar × agendar:** agendar é "rodar às 6 h" (cron faz). Orquestrar é encadear com dependências, condições, aprovação, retentativa e histórico. O `lexai_motor` nem tem horário: é dirigido por dados.
- **CT/CD (Google MLOps):** nível 0 = tudo manual; nível 1 = pipeline automatizado com gatilho e validação de dados/modelo antes de servir; nível 2 = CI/CD do próprio pipeline. O Lexai está no **nível 1 com partes do 2**: o pipeline é disparado por dados (Assets), tem portões e o código do pipeline passa por CI (testes das decisões, `checar_dags`).

## Métricas
Execuções verdes por DAG, duração por tarefa, tarefas em retentativa, tempo parado na aprovação.

## Riscos
Memória (no M4, Airflow + MLflow + Ollama + worker não cabem: parar o worker antes); DAG "de enfeite" que nunca rodou (a Fase F roda os DAGs de verdade); estado escondido no contêiner (o `em_uso.yml` reescrito pela promoção fica no contêiner: o PR do fixado é manual).

## Em 30 s
"O Airflow encadeia o ciclo: quando o corpus muda, um Asset dispara o DAG do motor, que avalia os dois, aplica o portão, para na minha aprovação, promove, testa em produção e volta sozinho se falhar. As decisões são funções puras testadas no CI, então o Airflow só executa."

## Perguntas difíceis
- *Por que não GitHub Actions?* Não alcança o servidor nem o log de previsões, e não tem aprovação com tabela nem histórico por tarefa (0014).
- *Por que `standalone`?* Um servidor só; LocalExecutor basta. Celery/Kubernetes seriam exagero.
- *E se a aprovação nunca vier?* O DAG fica parado nessa tarefa; nada vai para o ar sem ela.
