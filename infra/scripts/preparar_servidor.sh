#!/usr/bin/env bash
# Prepara uma instância Ubuntu 24.04 arm64 (AWS Graviton t4g; também serve no Oracle Ampere) para o Lexai. Roda uma
# vez, como o usuário com sudo ("ubuntu" nas duas):
#
#   curl -fsSL https://raw.githubusercontent.com/femathrl0/Lexai/main/infra/scripts/preparar_servidor.sh | bash -s -- <dominio>
#
# Sem domínio próprio, use o IP com traços no sslip.io (ex.: 129-146-10-20.sslip.io): ele resolve para o IP e o
# Caddy consegue o certificado. O script não toca na chave da LLM: ela é colada à mão no .env.prod (nunca no Git).
set -euo pipefail

DOMINIO="${1:?uso: preparar_servidor.sh <dominio>   (sem domínio: <ip-com-traços>.sslip.io)}"
PASTA=/opt/lexai

echo "== 1/5 Docker"
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sudo sh
  sudo usermod -aG docker "$USER"
fi

echo "== 2/5 Portas 80 e 443"
# Na AWS quem abre as portas é o Security Group (22, 80 e 443 no console); a VM não filtra nada. As imagens Ubuntu da
# Oracle trazem um REJECT no INPUT que só deixa passar a 22: só nesse caso as regras abaixo são inseridas antes dele.
if sudo iptables -S INPUT 2>/dev/null | grep -q -- "-j REJECT"; then
  for porta in 80 443; do
    sudo iptables -C INPUT -p tcp --dport "$porta" -m state --state NEW -j ACCEPT 2>/dev/null \
      || sudo iptables -I INPUT 1 -p tcp --dport "$porta" -m state --state NEW -j ACCEPT
  done
  if command -v netfilter-persistent >/dev/null; then sudo netfilter-persistent save; fi
else
  echo "Sem REJECT no iptables: as portas dependem só do Security Group."
fi

echo "== 3/5 Código em $PASTA"
sudo mkdir -p "$PASTA" && sudo chown "$USER" "$PASTA"
[ -d "$PASTA/.git" ] || git clone https://github.com/femathrl0/Lexai "$PASTA"
cd "$PASTA"

echo "== 4/5 .env.prod"
if [ -f .env.prod ]; then
  echo ".env.prod já existe: não mexo."
else
  cp infra/.env.prod.exemplo .env.prod
  gera() { openssl rand -hex 24; }
  sed -i "s|^DOMINIO=.*|DOMINIO=$DOMINIO|; s|^DOMINIO_HOST=.*|DOMINIO_HOST=$DOMINIO|; s|^URL_PUBLICA=.*|URL_PUBLICA=https://$DOMINIO|" .env.prod
  for v in POSTGRES_PASSWORD REDIS_PASSWORD MINIO_ROOT_PASSWORD SEGREDO_SESSAO LEXAI_SMOKE_SENHA; do
    sed -i "s|^$v=.*|$v=$(gera)|" .env.prod
  done
  sed -i "s|^LEXAI_SMOKE_USUARIO=.*|LEXAI_SMOKE_USUARIO=smoke@$DOMINIO|" .env.prod
  painel=$(gera)
  hash=$(sudo docker run --rm caddy:2.8-alpine caddy hash-password --plaintext "$painel")
  sed -i "s|^PAINEL_SENHA_HASH=.*|PAINEL_SENHA_HASH='$hash'|" .env.prod
  chmod 600 .env.prod
  echo
  echo "Senha do painel /mlflow (usuário lexai): $painel"
  echo "Anote agora: no .env.prod fica só o hash."
fi

echo "== 5/5 Falta você"
grep -q '^LLM_API_CHAVE=exemplo' .env.prod && echo "- Cole a chave da LLM em LLM_API_CHAVE: nano $PASTA/.env.prod"
echo "- Saia e entre de novo no SSH (o grupo docker só vale na próxima sessão)."
echo "- Depois: o primeiro deploy, em docs/deploy.md (\"Oracle Always Free\")."
