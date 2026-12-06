# 3. Registro e deploy

## O que é
O **registro de modelos** guarda versões imutáveis de um modelo com metadados e ponteiros nomeados (aliases). O **deploy** coloca uma versão do sistema no ar de um jeito repetível, com conferência e caminho de volta.

## Por que é essencial
Saber, a qualquer momento, *qual* motor responde, *desde quando* e *com que evidência*, e conseguir voltar em minutos sem adivinhar qual era o anterior.

## Como funciona aqui
- **`lexai-motor`** no MLflow Model Registry, como pyfunc (`treino/motor_pyfunc.py`) com a configuração congelada (motor, prompts com hash, modelos). Aliases: `candidato` (registrado pelo DAG), `aprovado`, `em-uso`, `anterior`.
- **Promover** (`treino/promover.py`): exige execução de portão aprovada (`verificar_portao`), move `em-uso`, guarda o anterior, atualiza `worker/modelos/em_uso.yml` e escreve em `docs/changelog_modelos.md`.
- **Resolver no worker** (`worker/motores.py`): alias `em-uso` → fixado (`em_uso.yml`) → `LEXAI_MOTOR` → `agentes`. Tag `motor` desconhecida ou MLflow fora do ar caem no próximo, sem quebrar.
- **Smoke test** (`treino/smoke.py`): a pergunta `q_test_01` pelo caminho real (API → fila → worker → SSE); passa com `concluido` e pelo menos uma frase com fonte. Prazo de 360 s (1ª pergunta depois de reiniciar o worker levou 170 s no M4).
- **Rollback do modelo:** volta ao `anterior`; na primeira promoção, remove `em-uso` e o worker cai no fixado.
- **Deploy do sistema:** `infra/docker-compose.prod.yml` (Caddy, backend, worker, Postgres, Redis, SeaweedFS, MLflow em `/mlflow`, Airflow em `/airflow`, LLM por API). `infra/scripts/deploy.sh <tag>`: backup → pull → up → `/ready` → smoke; reprovou, `infra/scripts/rollback.sh` sobe a tag de `.tag_atual`. O workflow `deploy.yml` só chama o script por SSH. Imagens no GHCR (`imagens.yml`).

## Métricas
Tempo de deploy, tempo até `/ready`, resultado do smoke, nº de rollbacks, idade da versão em uso (guia 6).

## Riscos
Promover sem evidência (bloqueado pelo `promover`); rollback que desfaz a versão errada (só desfaz a da própria execução); segredos no Git (só `infra/.env.prod.exemplo` com nomes); banco que não volta com a imagem (migrações aditivas + backup antes de cada deploy).

## Em 30 s
"Cada motor aprovado vira uma versão do `lexai-motor` no MLflow; o alias `em-uso` é o que o worker lê. Promover exige um portão aprovado, e depois um smoke test pergunta de verdade em produção. Se falhar, o alias volta para o anterior. O deploy das imagens segue a mesma ideia: sobe, confere e volta para a tag anterior se não responder."

## Perguntas difíceis
- *Por que pyfunc se o worker não chama `predict`?* O pyfunc congela a configuração num artefato versionado e comparável; o worker lê a tag `motor` da versão.
- *Canário ou blue-green?* Não: um servidor só. O smoke com rollback automático é a versão possível do canário (ML Test Score I6).
- *Como voltar se o MLflow cair?* O fixado em `em_uso.yml` no Git é a reserva.
