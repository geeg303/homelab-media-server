#!/usr/bin/env bash
# redownload-verify (Nov 28): check the 5 re-downloaded episodes are clean; delete the held damaged copies only then.
set -uo pipefail
H=/scratch/redownload-hold-20261128; L=/var/log/media-server/redownload-verify.log; exec >>$L 2>&1
IMG=$(docker inspect tdarr-node --format '{{.Config.Image}}')
NT=$(grep -m1 '^NTFY_TOPIC=' /opt/media/stacks/ops/.env | cut -d= -f2)
say(){ echo "$(date -Is) $1"; curl -fsS -m 10 -H "Title: box: re-downloads" -d "$1" "https://ntfy.sh/$NT" >/dev/null || true; }
ok=0; bad=""; miss=""
T="/data/media/tv"; SUN="$T/Show 30/Season 9"
for spec in "$T/Show 38/Season 8|S08E26" "$SUN|S09E01" "$SUN|S09E05" "$SUN|S09E08" "$SUN|S09E10"; do
  dir=${spec%|*}; ep=${spec#*|}
  f=$(find "$dir" -maxdepth 1 -type f -iname "*$ep*" | head -1)
  [ -n "$f" ] || { miss="$miss $ep"; continue; }
  rel=${f#/data/media/}
  errs=$(docker run --rm -v /data/media:/m:ro --entrypoint /usr/local/bin/ffprobe "$IMG" -v error -select_streams v:0 -count_packets \
         -show_entries stream=nb_read_packets -of csv=p=0 "/m/$rel" 2>&1 >/dev/null | wc -l)
  echo "$rel errors=$errs"
  if [ "$errs" -le 5 ]; then ok=$((ok+1)); else bad="$bad ${f##*/}($errs errors)"; fi
done
if [ $ok = 5 ]; then rm -rf "$H"; say "All 5 re-downloaded episodes are clean (Show 38 S08E26, Always Sunny S09E01/05/08/10). Held damaged copies deleted (13 GB)."
else say "Re-downloads: $ok/5 clean. Missing:${miss:- none}. Still damaged:${bad:- none}. Damaged originals kept in $H."; fi
