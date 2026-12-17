#!/usr/bin/env bash
# Start/refresh the ai-lab stack and wait for health. Prints only states, never env values.
set -euo pipefail
cd /opt/media/stacks/ai-lab
docker compose up -d 2>&1 | tail -15
for i in $(seq 1 40); do
  sleep 6
  st=$(docker compose ps --format '{{.Name}} {{.State}} {{.Health}}')
  if ! echo "$st" | grep -qE 'starting|created|restarting'; then break; fi
done
echo "$st"
