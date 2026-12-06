#!/usr/bin/env bash
# Deploy de uma tag com smoke test e rollback automático (workflow deploy.yml, ou à mão no servidor):
#   ./infra/scripts/deploy.sh <tag>
# Roteiro: backup → pull → up -d → /ready → smoke test (uma pergunta da demo pelo caminho real do usuário).
# Se passar, a tag vira a atual (.tag_atual). Se falhar, volta para a anterior e sai com erro.
set -euo pipefail
cd "$(dirname "$0")/../.."
source infra/scripts/comum.sh

TAG="${1:?uso: deploy.sh <tag>}"
LEXAI_TAG_ANTERIOR=$(cat .tag_atual 2>/dev/null || echo latest)
export LEXAI_TAG="$TAG"
echo "deploy: $LEXAI_TAG_ANTERIOR → $LEXAI_TAG"

./infra/scripts/backup.sh
$COMPOSE pull
$COMPOSE up -d --remove-orphans

# O smoke roda na imagem do Airflow (tem treino/ e avaliacao/) e fala direto com o backend pela rede interna.
# Credenciais da conta de teste vêm do .env.prod (LEXAI_SMOKE_USUARIO/SENHA), nunca de argumentos.
if esperar_pronto && $COMPOSE run --rm --no-deps --entrypoint /opt/lexai-venv/bin/python airflow \
    -m treino.smoke --api http://backend:8000 --pergunta-demo q_test_01; then
  echo "$LEXAI_TAG" > .tag_atual
  echo "deploy: $LEXAI_TAG no ar"
else
  echo "deploy: $LEXAI_TAG reprovou (/ready ou smoke); rollback para $LEXAI_TAG_ANTERIOR" >&2
  ./infra/scripts/rollback.sh "$LEXAI_TAG_ANTERIOR"
  exit 1
fi
