# 0019 — Hospedagem num servidor só, com a LLM por API (fecha a 0012)

Data: 06/12/2026 · Felipe (ML, IA e MLOps). **Status: decidida em código (Compose e deploy prontos); o servidor e os números do ar ficam para 09/12.**

**Contexto.** A 0012 deixou o host aberto, com a LLM local como premissa: o `qwen3:8b` Q4 ocupa ~7,3 GB e precisa de GPU ou de Apple Silicon, e a opção D (LLM por API) estava descartada por dado pessoal. O desenho de 03/12 mudou duas restrições: a hospedagem tem de ser **sem custo** (GitHub Student Pack ou Oracle Always Free, ARM, 24 GB) e a demo de 11/12 é na versão hospedada, com o M4 de reserva. Nenhum servidor gratuito tem GPU, então a LLM local fica só no M4.

**Decisão.** Tudo num servidor, em `infra/docker-compose.prod.yml`: Caddy (TLS), backend, worker, Postgres + pgvector, Redis, SeaweedFS, MLflow e Airflow. A LLM vai **por API compatível com OpenAI com o mesmo modelo** (`qwen/qwen3-8b`, `LLM_BACKEND=api`, `worker/evidencia/agentes/llm.py`), e o worker fica só com os encoders em CPU (limite de 6g; Airflow 2g; MLflow 1g). A 0012 deixava a API de fora por dado pessoal; esta decisão a aceita com uma condição verificável: **para a API só vai texto já mascarado pela Triagem** (`DecisaoTriagem.pergunta_sanitizada`; teste `test_api_recebe_so_texto_mascarado`). Documento enviado, nome e CPF não saem do servidor. Segurança mínima: MLflow em `/mlflow` com `basic_auth` no Caddy; Airflow em `/airflow` com o login do próprio Airflow (o `basic_auth` brigaria com o `Authorization: Bearer` da UI do Airflow 3); firewall só com 22/80/443; backup do Postgres antes de cada deploy. O deploy (`infra/scripts/deploy.sh`) faz o smoke test com uma pergunta da demo e volta sozinho para a tag anterior se ela reprovar.

### Números do ar (preencher em 09/12)

- Servidor: _pendente_ (Student Pack ou Oracle Always Free) · custo mensal: _pendente_ (meta: zero).
- API da LLM: _provedor e limite do plano gratuito, pendentes_ · tempo da pergunta `q_test_01` na URL: _pendente_.
- Deploy verde e rollback forçado: _links dos workflows, pendentes_.
- **Se o servidor não estiver no ar até as 18 h de 09/12:** o M4 vira a "produção" da demo (opção C da 0012), e o desvio é registrado aqui.

**Alternativas descartadas.** **A (VPS sem GPU + LLM num host com GPU, da 0012):** custo mensal e um túnel até a GPU, que é mais uma peça para cair na demo. **LLM local em CPU no servidor:** uma pergunta levaria minutos (a Validação já fica ~7× mais lenta em CPU, 0012). **Outro modelo na API:** trocaria o modelo medido em todas as decisões anteriores (0016); a API usa o mesmo `qwen3-8b` para os números continuarem valendo.
