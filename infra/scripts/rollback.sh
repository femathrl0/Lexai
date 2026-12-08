#!/usr/bin/env bash
# Volta as imagens para uma tag anterior e confere o /ready. Chamado pelo deploy.sh quando o smoke test reprova;
# também serve à mão:  ./infra/scripts/rollback.sh <tag>
# Só imagens: o banco não volta (as migrações do alembic são aditivas; o backup.sh roda antes de todo deploy).
# Motor e modelos em uso voltam por outro caminho: `python -m treino.promover <modelo> --rollback` (MLflow).
set -euo pipefail
cd "$(dirname "$0")/../.."
source infra/scripts/comum.sh

TAG="${1:?uso: rollback.sh <tag anterior>}"
echo "rollback: subindo a tag $TAG"
export LEXAI_TAG="$TAG"
$COMPOSE up -d --remove-orphans
esperar_pronto
echo "$TAG" > .tag_atual
echo "rollback: tag $TAG no ar"
