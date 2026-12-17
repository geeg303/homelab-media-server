#!/usr/bin/env bash
# docker-update-all -- update every Docker stack: rollback record, config backup, pull + recreate per stack, report.
# v2 (Nov 21): migration gates removed; Tdarr worker count is restored by the caller, not forced to 0 here.
# v3 (Dec 10, AUTO-UPDATE-PLAN): shop-browser stack added; 48 h cooling-off (image-age-gate) after each pull;
#    health check + automatic rollback to the previous image BEFORE pruning; KUMA_DUR env (box-maintenance passes it).
set -uo pipefail
TS=$(date +%Y%m%d-%H%M); RB=/var/lib/media-server/image-rollback-$TS.txt; LOG=/var/log/media-server/docker-update-$TS.log
exec > >(tee -a "$LOG") 2>&1
echo "=== $(date -Is) docker update"
w=$(curl -s -m 5 "http://127.0.0.1:8181/api/v2?apikey=$(sed -n 's/^api_key *= *//p' /opt/media/config/tautulli/config.ini | head -1)&cmd=get_activity" | python3 -c "import json,sys; print(json.load(sys.stdin)['response']['data'].get('stream_count','?'))" 2>/dev/null || echo "?")
echo "Plex streams now: $w"
/usr/local/sbin/kuma-maint on "${KUMA_DUR:-45m}" >/dev/null || echo "WARN: kuma-maint on failed"
# 1. rollback record: container -> image ref + image id + repo digest
for c in $(docker ps --format '{{.Names}}'); do
  img=$(docker inspect -f '{{.Config.Image}}' "$c"); id=$(docker inspect -f '{{.Image}}' "$c")
  dg=$(docker image inspect -f '{{join .RepoDigests ","}}' "$id" 2>/dev/null)
  echo "$c $img $id $dg"
done > "$RB"
echo "rollback record: $RB ($(wc -l < "$RB") containers)"
# 2. fresh config backup (stops/starts the stacks itself)
/usr/local/sbin/media-config-backup || { echo "ABORT: config backup failed"; exit 1; }
# 3. pull + cooling-off gate + recreate, one stack at a time (each dir's .env COMPOSE_FILE picks the active override files)
upd(){ local dir=$1; echo "--- $(basename "$dir")"
  ( cd "$dir" && docker compose pull -q && /usr/local/sbin/image-age-gate "$dir" "$RB" && docker compose up -d --remove-orphans 2>&1 | grep -vE "^\s*$" ) || echo "WARN: $(basename "$dir") update failed"
  sleep 5; }
for st in ops core plex tdarr glances fgc beszel hindsight shop-browser halcyon ai-lab; do upd /opt/media/stacks/$st; done
echo "--- crypto (locally built: refresh the python base image, rebuild, recreate)"
( cd /opt/media/stacks/crypto && docker compose build --pull -q && docker compose up -d 2>&1 | grep -vE "^\s*$" ) || echo "WARN: crypto update failed"
upd /opt/media/dockge
# Kuma caches container DNS: after the others got new IPs its checks hit the old ones (ECONNREFUSED). Restart it last.
sleep 10; docker restart uptime-kuma >/dev/null && echo "uptime-kuma restarted (DNS cache)"
# 4. health check: any updated container that isn't running/healthy after 3 min goes back to its previous image
echo "--- health check (3 min)"; sleep 180
while read -r c img oldid _; do
  new=$(docker inspect -f '{{.Image}}' "$c" 2>/dev/null) || continue
  [ "$new" = "$oldid" ] && continue
  st=$(docker inspect -f '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{else}}-{{end}} {{.RestartCount}}' "$c")
  set -- $st; bad=0
  case "$1" in running) [ "$2" = "unhealthy" ] && bad=1; [ "$3" -ge 2 ] && bad=1;; *) bad=1;; esac
  if [ $bad = 1 ]; then
    dir=$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' "$c")
    svc=$(docker inspect -f '{{index .Config.Labels "com.docker.compose.service"}}' "$c")
    if docker tag "$oldid" "$img" && ( cd "$dir" && docker compose up -d "$svc" >/dev/null 2>&1 </dev/null ); then
      echo "ROLLBACK $c ($img): new image was '$st'; back on the previous image"
    else echo "WARN: rollback of $c failed (state '$st')"; fi
  fi
done < "$RB"
# 5. what changed
echo "--- changed images"
while read -r c img oldid _; do
  new=$(docker inspect -f '{{.Image}}' "$c" 2>/dev/null || echo missing)
  [ "$new" != "$oldid" ] && echo "UPDATED $c ($img)"
done < "$RB"
echo "--- status"
docker ps -a --format '{{.Names}}|{{.Status}}' | sort
docker image prune -f >/dev/null && echo "old images pruned"
echo "=== done $(date -Is)"
