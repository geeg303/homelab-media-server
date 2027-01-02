#!/usr/bin/env bash
# Generates every secret for the ai-lab stack on the box. Never prints a value.
# Re-running refuses to overwrite existing files (delete them deliberately first).
set -euo pipefail
cd "$(dirname "$0")"
umask 077
for f in .env .env.litellm .env.openwebui .env.langfuse-init; do
  if [ -e "$f" ]; then echo "exists: $f (not touching)"; exit 1; fi
done
hex() { openssl rand -hex "$1"; }
PG=$(hex 24)
cat > .env <<EOF
POSTGRES_PASSWORD=$PG
LANGFUSE_SALT=$(hex 24)
LANGFUSE_ENCRYPTION_KEY=$(hex 32)
LANGFUSE_NEXTAUTH_SECRET=$(hex 32)
CLICKHOUSE_PASSWORD=$(hex 24)
MINIO_ROOT_PASSWORD=$(hex 24)
REDIS_AUTH=$(hex 24)
EOF
LF_PK="pk-lf-$(hex 16)"; LF_SK="sk-lf-$(hex 24)"
cat > .env.litellm <<EOF
LITELLM_MASTER_KEY=sk-$(hex 24)
LITELLM_SALT_KEY=sk-$(hex 24)
UI_USERNAME=user
UI_PASSWORD=$(hex 12)
LANGFUSE_PUBLIC_KEY=$LF_PK
LANGFUSE_SECRET_KEY=$LF_SK
EOF
cat > .env.langfuse-init <<EOF
LANGFUSE_INIT_ORG_ID=home-lab
LANGFUSE_INIT_ORG_NAME=Home Lab
LANGFUSE_INIT_PROJECT_ID=litellm-lab
LANGFUSE_INIT_PROJECT_NAME=litellm-lab
LANGFUSE_INIT_PROJECT_PUBLIC_KEY=$LF_PK
LANGFUSE_INIT_PROJECT_SECRET_KEY=$LF_SK
LANGFUSE_INIT_USER_EMAIL=user@ailab.home
LANGFUSE_INIT_USER_NAME=user
LANGFUSE_INIT_USER_PASSWORD=$(hex 12)
EOF
# OPENAI_API_KEY is filled with a LiteLLM virtual key by setup-openwebui-key.sh after LiteLLM is up.
cat > .env.openwebui <<EOF
WEBUI_SECRET_KEY=$(hex 32)
WEBUI_ADMIN_EMAIL=user@ailab.home
WEBUI_ADMIN_NAME=user
WEBUI_ADMIN_PASSWORD=$(hex 12)
OPENAI_API_KEY=pending
EOF
chmod 600 .env .env.litellm .env.openwebui .env.langfuse-init
echo "generated 4 env files (600)"
