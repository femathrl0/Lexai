# 0018 — MLflow como centro do acompanhamento

Data: 06/12/2026 · Felipe (ML, IA e MLOps).

**Contexto.** Até 03/12 o projeto media muito, mas guardava em lugares soltos: relatórios em Markdown e JSON, o `ms` dos agentes e os tokens do Ollama eram descartados (`agentes/llm.py`), e nenhuma avaliação de RAG ou de LLM ia para o MLflow (só três rotinas de `treino/`). Para escolher o motor por uma medida (0017), observar cada resposta e mostrar o histórico, era preciso um lugar só, que coubesse na memória do servidor e no tempo da equipe (cerca de 4 h por dia até 11/12).

**Decisão.** O MLflow 3 (já no projeto, servidor no Compose) é a fonte da verdade de MLOps:

- **Execuções comparáveis:** `lexai-avaliacao-motor` (o avaliador único `avaliacao/rodar_avaliacao.py`, um motor × um conjunto por execução, e o `portao-<data>`), `lexai-meta-avaliacao` (`avaliacao/meta_avaliacao.py`), `lexai-corpus` (ingestão e promoção do corpus) e os benchmarks antigos trazidos pelo `avaliacao/backfill_mlflow.py`. Toda execução leva commit, hash dos dados, hash dos prompts e máquina (`treino/comum.py`).
- **Model Registry:** `lexai-motor` como pyfunc (`treino/motor_pyfunc.py`), com a configuração congelada e os aliases `candidato` → `aprovado` → `em-uso`, com `anterior` para o rollback.
- **Tracing:** cada resposta vira um trace em `lexai-respostas` (`worker/modelos/rastro.py`), com tempo, tokens e tentativas por agente, guardas acionadas, nº de trechos e p(sustenta). **Nenhum texto livre** (pergunta, documento, resposta, nome, CPF): os campos de `worker/modelos/monitoramento.py` (`CAMPOS_PROIBIDOS`) são recusados. Um resumo só numérico vai também para o JSONL do monitoramento, onde roda a deriva. A falha do MLflow nunca derruba a resposta (o rastro é descartado em até 3 s).

O Airflow orquestra e o Evidently cobre a deriva; os dois leem e escrevem no MLflow, não em armazenamentos próprios.

**Alternativas descartadas.** **MLflow + Prometheus/Grafana:** painel de operação e alertas melhores, mas dois serviços a mais, mais memória no servidor e mais horas, para o ganho de um slide. **MLflow + Langfuse:** a tela de LLM é melhor, mas seriam dois sistemas de registro, e o Langfuse precisa de Postgres e ClickHouse próprios, o que não cabe no servidor. A ordem de corte do desenho deixa o Tracing completo como último corte: se faltar tempo, ele cai para métricas por execução, sem trocar de ferramenta.
