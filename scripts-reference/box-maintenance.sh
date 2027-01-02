#!/usr/bin/env bash
# box-maintenance (Dec 10, user approved docs/AUTO-UPDATE-PLAN.md): weekly unattended updates.
# box-maintenance.timer fires Sun-Wed 03:30; a run happens at most once per 6 days (stamp file). A night is skipped
# (and retried the next night) when Plex is streaming or a backup job is running.
#   run  : Kuma maintenance on, Tdarr paused, apt (incl. Docker Engine), containers (docker-update-all v3: backup,
#          48 h cooling-off, auto-rollback), Home Assistant (ha-auto-update), firmware check, reboot if required
#   post : (inline, or after the reboot via box-maintenance-post.service) drives mounted, Tdarr restored, Kuma off,
#          health check, ONE ntfy summary, then `hermes update` last (it restarts the Hermes gateway).
# Manual: sudo box-maintenance run --force    Disable: sudo systemctl disable --now box-maintenance.timer
set -uo pipefail
V=/var/lib/media-server; S=$V/maint-summary.txt; STAMP=$V/maint-last-ok; PEND=$V/maint-reboot-pending
TW=$V/maint-tdarr-workers; L=/var/log/media-server/box-maintenance.log
exec >>"$L" 2>&1
log(){ echo "$(date -Is) $*"; }
sum(){ echo "$*" >> "$S"; log "SUM $*"; }
streams(){ curl -s -m 5 "http://127.0.0.1:8181/api/v2?apikey=$(sed -n 's/^api_key *= *//p' /opt/media/config/tautulli/config.ini | head -1)&cmd=get_activity" \
  | python3 -c "import json,sys; print(json.load(sys.stdin)['response']['data'].get('stream_count','?'))" 2>/dev/null || echo "?"; }
ntfy(){ local T; T=$(grep -m1 '^NTFY_TOPIC=' /opt/media/stacks/ops/.env | cut -d= -f2)
  for i in $(seq 1 18); do curl -fsS -m 10 -H "Title: $1" -H "Priority: $2" -H "Tags: $3" --data-binary @"$S" "https://ntfy.sh/$T" >/dev/null && return 0; sleep 10; done
  log "WARN ntfy failed"; }
push(){ local t; t=$(awk -F'\t' '$1=="Weekly maint"{print $2}' /etc/media-server/host-health-push.conf 2>/dev/null); [ -n "$t" ] || return 0
  for i in $(seq 1 18); do curl -fsS -m 10 -G "http://127.0.0.1:3001/api/push/$t" --data-urlencode "status=$1" --data-urlencode "msg=$2" >/dev/null && return 0; sleep 10; done; }

phase_run(){
  if [ "${1:-}" != "--force" ] && [ -f $STAMP ] && [ $(( $(date +%s) - $(stat -c %Y $STAMP) )) -lt 518400 ]; then
    log "last run < 6 days ago; nothing to do"; exit 0; fi
  local w; w=$(streams)
  if [ "$w" != "0" ] && [ "$w" != "?" ]; then log "SKIP: $w Plex stream(s); retry next night"; exit 0; fi
  for u in media-config-backup backup-to-wd; do systemctl is-active --quiet $u && { log "SKIP: $u running; retry next night"; exit 0; }; done
  : > "$S"; log "=== run start"; sum "Weekly maintenance, $(date '+%a %b %-d %H:%M')"
  /usr/local/sbin/kuma-maint on 150m >/dev/null || sum "WARN: Kuma maintenance could not be turned on"
  # Tdarr: remember the worker count, pause, give running encodes up to 30 min
  /usr/local/sbin/tdarr-workers status | python3 -c 'import json,sys; l=json.load(sys.stdin)["limits"][0]; print(l["transcodegpu"], l["transcodecpu"])' > $TW 2>/dev/null || echo "2 0" > $TW
  /usr/local/sbin/tdarr-workers set 0 0 >/dev/null
  for i in $(seq 1 90); do pgrep -f tdarr-ffmpeg >/dev/null || break; sleep 20; done
  pgrep -f tdarr-ffmpeg >/dev/null && sum "Tdarr: an encode was still running after 30 min; Tdarr requeues it"
  # OS packages, including Docker Engine (held out of the daily unattended-upgrades because it restarts every container)
  local dv0 dv1 n; dv0=$(docker version --format '{{.Server.Version}}' 2>/dev/null)
  export DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a
  if apt-get update -q > $V/maint-apt.log 2>&1 && apt-get -y -q -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold upgrade --with-new-pkgs >> $V/maint-apt.log 2>&1; then
    n=$(grep -c '^Setting up' $V/maint-apt.log); sum "OS: $n package(s) upgraded"
  else sum "FAIL OS: apt upgrade failed (see $V/maint-apt.log)"; fi
  for i in $(seq 1 30); do docker info >/dev/null 2>&1 && break; sleep 5; done
  dv1=$(docker version --format '{{.Server.Version}}' 2>/dev/null)
  [ "$dv0" != "$dv1" ] && sum "Docker Engine: $dv0 -> $dv1"
  # Containers
  KUMA_DUR=150m /usr/local/sbin/docker-update-all > /dev/null 2>&1
  local dl; dl=$(ls -t /var/log/media-server/docker-update-*.log | head -1)
  if grep -q '^ABORT' "$dl"; then sum "FAIL containers: $(grep -m1 '^ABORT' "$dl")"; else
    sum "Containers: $(grep -c '^UPDATED' "$dl") updated$(grep '^UPDATED' "$dl" | awk '{printf (NR==1?": ":", ") $2}')"
    grep -q '^HELD' "$dl" && sum "Held for cooling-off (< 48 h old): $(grep '^HELD' "$dl" | awk '{printf (NR==1?"":", ") $2}')"
    grep '^ROLLBACK' "$dl" | sed 's/^/FAIL /' >> "$S"
    grep '^WARN' "$dl" | sed 's/^/FAIL containers: /' >> "$S"
  fi
  # Home Assistant
  /usr/local/sbin/ha-auto-update >> "$S" 2>>"$L" || log "ha-auto-update reported a failure"
  # Firmware: report only
  local fw; fw=$(fwupdmgr get-updates --json 2>/dev/null | python3 -c 'import json,sys; print(", ".join(d.get("Name","?") for d in json.load(sys.stdin).get("Devices",[])))' 2>/dev/null)
  [ -n "$fw" ] && sum "Firmware available (not auto-installed; ask Hermes): $fw"
  if [ -f /var/run/reboot-required ]; then
    sum "Reboot: needed for $(tr '\n' ' ' < /var/run/reboot-required.pkgs 2>/dev/null | cut -c1-120)"
    touch $PEND; log "rebooting"; exec /usr/local/sbin/box-reboot
  fi
  phase_post
}

phase_post(){
  rm -f $PEND; log "=== post start"
  local mps miss="" n=0 bad haok kuma
  mps=$(awk '$1!~/^#/ && ($2 ~ /^\/mnt\/(disk[0-9]+|backup)$/ || $2=="/data"){print $2}' /etc/fstab)
  for i in $(seq 1 120); do miss=""; for m in $mps; do mountpoint -q "$m" || miss="$miss $m"; done; [ -z "$miss" ] && break; sleep 30; done
  if [ -n "$miss" ]; then sum "FAIL drives not mounted after 60 min:$miss (Tdarr left paused; containers may be on an empty /data)"
  else sum "Drives: all $(echo $mps | wc -w) mounted"
    read -r g c < $TW 2>/dev/null || { g=2; c=0; }
    # Dec 21: retry for up to 10 min. Right after the reboot Tdarr's API resets connections or has no node
    # registered yet (set then exits 0 with no limits), which left Tdarr paused for 27 h after the Dec 20 run.
    local tok=""
    for i in $(seq 1 20); do
      /usr/local/sbin/tdarr-workers set "${g:-2}" "${c:-0}" 2>/dev/null | python3 -c 'import json,sys
l=json.load(sys.stdin)["limits"]; g,c=int(sys.argv[1]),int(sys.argv[2])
sys.exit(0 if l and all(int(x.get("transcodegpu",0) or 0)==g and int(x.get("transcodecpu",0) or 0)==c for x in l) else 1)' "${g:-2}" "${c:-0}" 2>/dev/null && { tok=1; break; }
      sleep 30; done
    [ -n "$tok" ] && sum "Tdarr: workers back to ${g:-2} GPU / ${c:-0} CPU" \
      || sum "FAIL Tdarr: workers not restored after 10 min (fix: sudo tdarr-workers set ${g:-2} ${c:-0})"; fi
  sleep 60
  bad=$(docker ps -a --format '{{.Names}} {{.Status}}' | grep -vE ' Up ' | awk '{print $1}' | tr '\n' ' ')
  [ -n "$bad" ] && sum "FAIL containers not running: $bad" || sum "Containers: all $(docker ps -q | wc -l) up"
  # Dec 21: wait up to 5 min for HA and reconnect its Wi-Fi if needed (it stayed offline 27 h after the Dec 20 reboot)
  local heal; heal=$(/usr/local/sbin/ha-wifi-heal 300 2>/dev/null)
  [ "$heal" = "reconnected" ] && sum "Home Assistant: Wi-Fi had dropped after the reboot; reconnected automatically"
  haok=$(/usr/local/sbin/ha-ws '{"type":"get_config"}' 2>/dev/null | python3 -c 'import json,sys; c=json.load(sys.stdin); print(c["version"] if c.get("state")=="RUNNING" and not c.get("safe_mode") else "")' 2>/dev/null)
  [ -n "$haok" ] && sum "Home Assistant: running $haok" || sum "FAIL Home Assistant not RUNNING"
  /usr/local/sbin/kuma-maint off >/dev/null || sum "FAIL Kuma maintenance did not turn off"
  sleep 150
  kuma=$(docker exec uptime-kuma sqlite3 /app/data/kuma.db "select m.name from monitor m join heartbeat h on h.id=(select max(id) from heartbeat where monitor_id=m.id) where m.active=1 and h.status not in (1);" 2>/dev/null | tr '\n' ',' | sed 's/,$//')
  [ -n "$kuma" ] && sum "Kuma not up yet: $kuma" || sum "Kuma: all monitors up"
  sum "Hermes: update check runs after this message ($(runuser -u user -- /home/user/.local/bin/hermes --version 2>/dev/null | head -1 | cut -d'(' -f1))"
  if grep -q '^FAIL' "$S"; then ntfy "box maintenance: problems" urgent warning; push down "maintenance problems"
  else ntfy "box maintenance: done" high white_check_mark; push up "OK"; fi
  touch $STAMP
  log "hermes update"
  runuser -u user -- env HOME=/home/user PATH=/home/user/.local/bin:/usr/local/bin:/usr/bin:/bin hermes update --yes --backup >> $V/maint-hermes.log 2>&1
  log "hermes update rc=$? ; === done"
}

case "${1:-run}" in
  run) phase_run "${2:-}";;
  post) phase_post;;
  *) echo "usage: box-maintenance run [--force] | post"; exit 2;;
esac
