# Deploy

Runbook do deploy num servidor só, com a LLM por API (desenho do MLOps, F6; a escolha do host vem da [`0012`](decisoes/0012-hospedagem.md) e fecha na 0019).

## Peças

| Serviço | Imagem | Observação |
|---|---|---|
| caddy | `lexai-frontend` | SPA + proxy `/api` → backend, `/mlflow` (basic_auth) e `/airflow` (login do Airflow); TLS automático (`DOMINIO`), SSE sem buffer |
| backend | `lexai-backend` | FastAPI; `/health` (vivo) e `/ready` (Redis, Postgres, nº de workers) |
| migrar | `lexai-backend` | `alembic upgrade head` a cada deploy, antes do backend |
| worker | `lexai-worker` | RQ; resolve o motor e os modelos em uso (alias `em-uso` no MLflow, `worker/modelos/em_uso.yml`, `LEXAI_MOTOR`); LLM por API (`LLM_BACKEND=api`, só texto mascarado); limite 6g |
| postgres / redis / minio | oficiais | Redis com senha e AOF; MinIO recebe a entrada do upload (o backend e o worker não dividem disco) |
| mlflow | `lexai-mlflow` | Postgres (banco `mlflow`) + MinIO (bucket `mlflow`); prefixo `/mlflow` (`MLFLOW_TRACKING_URI=http://mlflow:5000/mlflow`); também em `127.0.0.1:15000/mlflow` pelo túnel; limite 1g |
| airflow | `lexai-airflow` | `airflow standalone` (LocalExecutor) com os DAGs de `orquestracao/dags`; em `/airflow` e em `127.0.0.1:18080/airflow`; limite 2g (`AIRFLOW_MEMORIA`) |

## Primeira vez no servidor

```bash
git clone https://github.com/femathrl0/Lexai /opt/lexai && cd /opt/lexai
cp infra/.env.prod.exemplo .env.prod   # DOMINIO, URL_PUBLICA, senhas fortes, LLM_API_CHAVE, PAINEL_SENHA_HASH
docker compose -f infra/docker-compose.prod.yml --env-file .env.prod pull      # ou: build
docker compose -f infra/docker-compose.prod.yml --env-file .env.prod run --rm -e HF_HUB_OFFLINE=0 worker python -m worker.baixar_modelos
docker compose -f infra/docker-compose.prod.yml --env-file .env.prod up -d
curl -fsS https://$DOMINIO/api/ready
```

Modelos: os pesos das revisões fixadas vão para o volume `modelos` uma vez; depois o worker roda com `HF_HUB_OFFLINE=1`.
Para promover um modelo, `treino/promover.py` contra o MLflow do servidor (túnel `ssh -L 15000:127.0.0.1:15000`, `MLFLOW_TRACKING_URI=http://127.0.0.1:15000/mlflow`) e
reiniciar o worker (`docker compose … restart worker`): ele resolve o alias `em-uso` ao iniciar.

## AWS (servidor da demo de 11/12)

Instância **t4g.xlarge** (Graviton, arm64, 4 vCPU, 16 GB): os limites do Compose somam cerca de 11 GB. As imagens do
GHCR saem em arm64 (`imagens.yml`, runner ARM nativo). Custo aproximado de US$ 0,13/h, coberto pelos créditos da conta.

**No console da AWS (uma vez):**
1. EC2 → Launch instance: Ubuntu Server 24.04 LTS **64-bit (Arm)**, tipo `t4g.xlarge`, disco gp3 de **60 GB** (a imagem
   do Airflow tem cerca de 7 GB, mais worker, modelos e Postgres), um par de chaves SSH novo.
2. Security Group: 22 só do seu IP; 80 e 443 de qualquer lugar.
3. Elastic IP associado à instância, para o IP não mudar ao reiniciar.
4. Sem domínio próprio: use `<ip-com-traços>.sslip.io` (ex.: `54-210-10-20.sslip.io`), que resolve para o IP e
   aceita o certificado automático do Caddy.

**Na instância:**
```bash
ssh -i lexai.pem ubuntu@<ip>
curl -fsSL https://raw.githubusercontent.com/femathrl0/Lexai/main/infra/scripts/preparar_servidor.sh | bash -s -- <dominio>
nano /opt/lexai/.env.prod          # LLM_API_CHAVE (e LLM_API_URL / LLM_API_MODELO, se o provedor não for o OpenRouter)
exit                               # entrar de novo, para o grupo docker valer
ssh -i lexai.pem ubuntu@<ip>
cd /opt/lexai && C="docker compose -f infra/docker-compose.prod.yml --env-file .env.prod"
$C pull
$C run --rm -e HF_HUB_OFFLINE=0 worker python -m worker.baixar_modelos
$C up -d && sleep 30 && curl -fsS https://<dominio>/api/ready
```

**Corpus jurídico** (dump só da tabela, tirado do M4; a tabela já existe pela migração `0002`):
```bash
scp -i lexai.pem corpus_juridico.dump ubuntu@<ip>:/opt/lexai/      # da máquina que tem o dump
$C exec -T postgres pg_restore -U lexai -d lexai --data-only --disable-triggers < corpus_juridico.dump
$C exec -T postgres psql -U lexai -d lexai -c "select count(*) from corpus_juridico"   # 2661
```

**Conta do smoke test** (precisa existir antes do primeiro `deploy.sh`):
```bash
source <(grep -E '^LEXAI_SMOKE_(USUARIO|SENHA)=' .env.prod)
curl -fsS https://<dominio>/api/auth/registrar -H 'Content-Type: application/json' \
  -d "{\"email\":\"$LEXAI_SMOKE_USUARIO\",\"senha\":\"$LEXAI_SMOKE_SENHA\",\"termos_versao\":\"$(curl -fsS https://<dominio>/api/auth/termos | python3 -c 'import sys,json;print(json.load(sys.stdin)["versao"])')\"}"
./infra/scripts/deploy.sh latest   # backup → pull → up → /ready → smoke; grava .tag_atual
```

**No GitHub** (para o workflow Deploy): segredos `DEPLOY_HOST` (o IP), `DEPLOY_USUARIO` (`ubuntu`) e
`DEPLOY_CHAVE_SSH` (o conteúdo do `.pem`), a variável `DEPLOY_HABILITADO=true` e o environment `producao`. A
regra de entrada da porta 22 precisa aceitar os IPs dos runners do GitHub, ou o deploy roda à mão no servidor.

## Atualizar

Push na `main` gera as imagens (`imagens.yml`). Para subir: workflow **Deploy** (manual, com a tag) ou, no servidor,
`./infra/scripts/deploy.sh <tag>`: backup → pull → `up -d` → `/ready` (12 × 10 s) → smoke test (`treino.smoke`, pergunta
`q_test_01`, na imagem do Airflow, com a conta de teste `LEXAI_SMOKE_USUARIO`/`SENHA`, que precisa existir no app).
Se passar, a tag vai para `.tag_atual`; se falhar, `infra/scripts/rollback.sh <tag anterior>` sobe a anterior e o
workflow fica vermelho. Voltar versão à mão = `./infra/scripts/rollback.sh <tag>`; voltar modelo =
`python -m treino.promover <modelo> --rollback`.

## Rotina

- **Backup**: `infra/scripts/backup.sh` no cron diário (`0 3 * * *`) e antes de todo deploy; guarda 14 dias. Testar a restauração uma vez por mês (comando no próprio script).
- **Deriva**: `docker compose … exec worker python -m treino.deriva relatorio` exige o grupo de treino; no servidor, copiar o volume `previsoes` e rodar `make deriva` numa máquina de desenvolvimento (semanal), ou agendar o workflow `monitoramento.yml` apontando para o log exportado.
- **Logs**: JSON em stdout (`docker compose … logs -f backend worker`), já mascarados; nunca logar pergunta ou trecho.

## Antes de abrir para o público

Bloqueios: autenticação (#19), resultados persistidos com retomada do SSE e dono da tarefa (#26), "apagar meus dados" e guarda com opt-in (#33), limite de requisições por IP no Caddy. Sem eles, use só em demo controlada.
