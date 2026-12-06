#!/usr/bin/env bash
# Funções do deploy e do rollback (infra/scripts/deploy.sh, infra/scripts/rollback.sh). Use com `source`.
COMPOSE="docker compose -f infra/docker-compose.prod.yml --env-file ${ENV_FILE:-.env.prod}"

# /ready do backend pela rede do próprio contêiner: não depende do DOMINIO nem do certificado do Caddy.
# Até 12 tentativas com 10 s de intervalo (2 min), como no plano (Tarefa 28).
esperar_pronto() {
  for i in $(seq 1 12); do
    if $COMPOSE exec -T backend python -c \
        "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=5).status == 200 else 1)" \
        >/dev/null 2>&1; then
      echo "pronto: /ready respondeu na tentativa $i"
      return 0
    fi
    sleep 10
  done
  echo "pronto: /ready não respondeu em 12 tentativas" >&2
  return 1
}
