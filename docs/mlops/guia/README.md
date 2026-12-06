# Guia de estudo do MLOps do Lexai

Um arquivo por parte do ciclo. Cada um responde às mesmas sete perguntas (desenho, F7): **o que é**, **por que é essencial**, **como funciona aqui** (com os arquivos), **que métricas olhar**, **riscos**, **explicação em 30 s** e **perguntas difíceis prováveis**.

1. [Ciclo de vida](01-ciclo-de-vida.md): a volta inteira, do corpus à resposta em produção e de volta.
2. [Airflow](02-airflow.md): DAG, idempotência, retentativas, Assets, orquestrar × agendar, CT/CD.
3. [Registro e deploy](03-registro-e-deploy.md): `lexai-motor`, aliases, promoção, smoke test, rollback, Compose de produção.
4. [Avaliação e portões](04-avaliacao-e-portoes.md): conjuntos, avaliador único, portão entre motores, portão de fidelidade.
5. [Observabilidade](05-observabilidade.md): rastro numérico por resposta, MLflow Tracing, sem texto livre.
6. [Monitoramento e deriva](06-monitoramento-e-deriva.md): Evidently, idade dos modelos, aprendizado ativo.
7. [Decisões e riscos](07-decisoes-e-riscos.md): as decisões 0017–0021 e o que ainda pode dar errado.

Leitura de apoio: o desenho (`docs/superpowers/specs/2026-12-03-mlops-design.md`), o plano (`docs/superpowers/plans/2026-12-04-mlops.md`) e o estado atual (`docs/mlops/CONTEXTO.md`).
