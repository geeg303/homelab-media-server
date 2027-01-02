#!/usr/bin/env bash
# Runs ON the box as root (piped over ssh by tools/sync-from-box.sh).
# Copies a WHITELIST of config/scripts into a staging dir, redacts secrets, then checks that no known
# secret VALUE appears anywhere in the staged files. Prints only file names / counts, never values.
# On success writes the tarball to stdout's sibling file /root/reposync.tgz (mode 600).
set -euo pipefail
S=$(mktemp -d /root/reposync.XXXX); trap 'rm -rf "$S" /root/reposync.secrets /home/user/box-export.py' EXIT
umask 077
cp_if(){ [ -e "$1" ] && { mkdir -p "$S/$(dirname "$2")"; cp -a "$1" "$S/$2"; } || true; }

# --- compose stacks (+ env as key-only examples) ---
for st in core plex tdarr ops glances crypto beszel fgc hindsight shop-browser halcyon ai-lab kokoro; do
  for f in compose.yaml compose.nodata.yaml Dockerfile; do cp_if /opt/media/stacks/$st/$f stacks/$st/$f; done
  for envf in /opt/media/stacks/$st/.env /opt/media/stacks/$st/*.env /opt/media/stacks/$st/.env.*; do
    [ -f "$envf" ] || continue
    out="stacks/$st/$(basename "$envf" | sed 's/^\.env$/env/').example"; mkdir -p "$S/stacks/$st"
    awk -F= '/^[[:space:]]*#/||NF<2{print;next} $1~/^(PUID|PGID|TZ|RENDER_GID|COMPOSE_FILE|UMASK)$/{print;next} {print $1"=<secret: set on the box>"}' "$envf" > "$S/$out"
  done
done
cp_if /opt/media/dockge/compose.yaml dockge/compose.yaml
# ai-lab (LiteLLM practice lab): config + helper scripts (env files above are key-only examples)
for f in litellm-config.yaml setup-env.sh up.sh post-setup.py ailab-check.py login-check.py initdb/10-langfuse.sql; do
  cp_if /opt/media/stacks/ai-lab/$f stacks/ai-lab/$f
done
for f in set-ailab-key ailab-logins; do cp_if /home/user/.local/bin/$f scripts-reference/user-bin/$f; done

# --- host scripts (text only) ---
for f in media-config-backup migrate-round1-guard migrate-round1-v2 migrate-round2 migration-status tdarr-status tdarr-pilot-copy tdarr-pilot-report tdarr-swap selftest-status host-health-push mount-push safekeep-copy spin-test usb-watchdog snapraid-nightly ha-ws wd-format-batch wd-format-when-passed kuma-mounts migrate-round3 round3-start tdarr-workers docker-update-all dash-status eng-status reboot-after-round3 migrate-round4 round4-start backup-to-wd migrate-round5 round5-start kuma-maint update-digest ntfs-format-batch tdarr-pool-switch cpu-power-cap pcbackup-scratch-delete redownload-verify crypto-status beszel-check box-shutdown box-reboot box-maintenance image-age-gate ha-auto-update secureboot-cert-update ha-wifi-heal haos-console disk-temp-alert; do
  [ -f /usr/local/sbin/$f ] || continue
  ext=.sh; head -1 /usr/local/sbin/$f | grep -q python && ext=.py
  cp_if /usr/local/sbin/$f scripts-reference/$f$ext
done

# --- systemd units ---
for u in media-config-backup.service media-config-backup.timer migration-status.service migration-status.timer \
         tdarr-status.service tdarr-status.timer tdarr-swap.service tdarr-swap.timer selftest-status.service selftest-status.timer host-health-push.service host-health-push.timer disk-temp-alert.service disk-temp-alert.timer \
         mount-push.service mount-push.timer usb-watchdog.service wifi-powersave-off.service \
         snapraid-nightly.service snapraid-nightly.timer wd-format-when-passed.service wd-format-when-passed.timer \n         dash-status.service dash-status.timer eng-status.service eng-status.timer round4-after-reboot.service backup-to-wd.service backup-to-wd.timer kuma-maint-check.service kuma-maint-check.timer update-digest.service update-digest.timer tdarr-pool-switch.service tdarr-pool-switch.timer cpu-power-cap.service crypto-status.service crypto-status.timer options-snapshot.service options-snapshot.timer options-dashboard.service options-dashboard.timer box-maintenance.service box-maintenance.timer box-maintenance-post.service secureboot-cert-update.service secureboot-cert-update.timer ha-wifi-heal.service; do cp_if /etc/systemd/system/$u systemd/$u; done
for f in /usr/local/share/media-server/*.js; do cp_if "$f" "scripts-reference/share/$(basename "$f")"; done
cp_if /opt/media/config/diun/record-update.sh scripts-reference/diun-record-update.sh
for f in /etc/systemd/system/docker.service.d/*.conf; do cp_if "$f" "systemd/docker.service.d/$(basename "$f")"; done
for f in /etc/systemd/system/systemd-networkd-wait-online.service.d/*.conf; do cp_if "$f" "systemd/systemd-networkd-wait-online.service.d/$(basename "$f")"; done

# --- host config ---
cp_if /etc/fstab host/fstab
cp_if /etc/apt/apt.conf.d/52unattended-upgrades-local host/apt/52unattended-upgrades-local
cp_if /etc/snapraid.conf host/snapraid.conf
# baseline byte counts are volatile and can collide with numeric values on the secret-scan list: drop them
python3 -c 'import json,sys; c=json.load(open(sys.argv[1])); [r.pop("baseline",None) for r in c.values() if isinstance(r,dict)]; print(json.dumps(c,ensure_ascii=False,indent=1))' /etc/media-server/migration-rounds.json > "$S/host/migration-rounds.json" 2>/dev/null || true
cp_if /etc/mdadm/mdadm.conf host/mdadm.conf
cp_if /etc/docker/daemon.json host/docker-daemon.json
for f in /etc/sysctl.d/99-*.conf; do cp_if "$f" "host/sysctl.d/$(basename "$f")"; done
if command -v virsh >/dev/null && virsh -c qemu:///system dominfo haos >/dev/null 2>&1; then mkdir -p "$S/host/libvirt"; virsh -c qemu:///system dumpxml --inactive --security-info haos | sed -E "/<uuid>|<nvram|<source file=.*nvram/d" > "$S/host/libvirt/haos.xml"; fi
if command -v tailscale >/dev/null; then mkdir -p "$S/host"; tailscale debug prefs 2>/dev/null | python3 -c 'import json,sys; p=json.load(sys.stdin); print(json.dumps({k: p.get(k) for k in ("AdvertiseRoutes","RouteAll","ExitNodeID","AdvertiseTags","RunSSH","ShieldsUp","Hostname","CorpDNS")}, indent=1, sort_keys=True))' > "$S/host/tailscale-prefs.json" || true; fi
if [ -f /etc/netplan/01-media-server.yaml ]; then
  mkdir -p "$S/host"; sed -E 's/^([[:space:]]*password:).*/\1 <REDACTED>/' /etc/netplan/01-media-server.yaml > "$S/host/netplan-01-media-server.yaml"
fi

# --- app config files that are plain text and secret-free (or redacted) ---
for f in services.yaml settings.yaml widgets.yaml docker.yaml bookmarks.yaml custom.css custom.js; do cp_if /opt/media/config/homepage/$f config/homepage/$f; done
# Homepage Pro (engineering) view on :3010, same files (no logs)
for f in services.yaml settings.yaml widgets.yaml docker.yaml bookmarks.yaml custom.css custom.js; do cp_if /opt/media/config/homepage-pro/$f config/homepage-pro/$f; done
# Homepage 90s theme images (small GIFs from GifCities): listed with size + sha256, not copied (binary)
if [ -d /opt/media/config/homepage/images ]; then mkdir -p "$S/config/homepage"; ( cd /opt/media/config/homepage/images && for g in *; do [ -f "$g" ] && printf '%s  %s bytes  sha256 %s
' "$g" "$(stat -c %s "$g")" "$(sha256sum "$g" | cut -c1-16)"; done ) > "$S/config/homepage/images.txt"; fi
cp_if /opt/media/config/filebrowser/config.yaml config/filebrowser/config.yaml
for f in /opt/media/config/recyclarr/configs/*.yml; do cp_if "$f" "config/recyclarr/configs/$(basename "$f")"; done
cp_if /opt/media/config/recyclarr/settings.yml config/recyclarr/settings.yml
for k in config.yml config.yml.pending; do
  [ -f /opt/media/config/kometa/$k ] || continue
  mkdir -p "$S/config/kometa"
  sed -E 's/^([[:space:]]*(token|apikey|api_key|client_secret|password):).*/\1 <REDACTED>/' /opt/media/config/kometa/$k > "$S/config/kometa/$k"
done

# --- generated inventory (stable fields only, so it doesn't churn every sync) ---
{
  echo "# Live inventory (generated by tools/sync-from-box.sh; do not edit)"
  echo; echo "## Containers"; echo; echo '```'
  docker ps -a --format '{{.Names}}\t{{.Image}}\t{{.State}}' | sort | column -t -s $'\t'
  echo '```'; echo; echo "## Timers"; echo; echo '```'
  systemctl list-unit-files --type=timer --state=enabled --no-legend | awk '{print $1}' | grep -E 'media|migration|mount-push|snapraid' | sort
  echo '```'; echo; echo "## Mounts (fstab-managed media/scratch)"; echo; echo '```'
  findmnt -rno TARGET,FSTYPE,OPTIONS | awk '$1 ~ /^\/(data|scratch|mnt\/(disk|parity|mig))/ {print $1, $2, ($3 ~ /(^|,)ro(,|$)/ ? "ro" : "rw")}' | sort
  echo '```'; echo; echo "## Host packages"; echo; echo '```'
  for p in docker-ce docker-compose-plugin tailscale mergerfs snapraid smartmontools; do
    v=$(dpkg-query -W -f='${Version}' $p 2>/dev/null || true); echo "$p ${v:-not installed}"
  done
  echo '```'
} > "$S/INVENTORY.md"

# --- secret VALUE scan ---
: > /root/reposync.secrets
for envf in /opt/media/stacks/*/.env /opt/media/stacks/*/*.env /opt/media/dockge/.env; do
  [ -f "$envf" ] && awk -F= '!/^#/ && NF>1 && $1!~/^(PUID|PGID|TZ|RENDER_GID|COMPOSE_FILE|UMASK|WUD_AUTH_ADMIN_USER|HOMEPAGE_VAR_WUD_USER)$/ {sub(/^[^=]*=/,""); print}' "$envf" >> /root/reposync.secrets
done
find /etc/media-server -maxdepth 1 -type f ! -name '*.json' ! -name unifi-creds -exec cat {} + 2>/dev/null | grep -oE '[A-Za-z0-9_-]{12,}' >> /root/reposync.secrets || true   # *.json = plain config (migration rounds), not secrets
sed -n '2,3p' /etc/media-server/unifi-creds 2>/dev/null >> /root/reposync.secrets || true   # UniFi password + Network API key, whole lines (short passwords too)
# (unifi-creds is skipped by the word scan above: its line 1 is the local username 'homeassistant', which is also a Homepage widget type)
for x in sonarr radarr prowlarr; do grep -oP '(?<=<ApiKey>)[^<]+' /opt/media/config/$x/config.xml 2>/dev/null >> /root/reposync.secrets || true; done
grep -E '^(api_key|nzb_key) *=' /opt/media/config/sabnzbd/sabnzbd.ini 2>/dev/null | sed -E 's/^[^=]*= *//' >> /root/reposync.secrets || true
grep -oE '(token|apikey|api_key): *[^ ]+' /opt/media/config/kometa/config.yml* 2>/dev/null | sed -E 's/^[^:]*:[^:]*: *//' >> /root/reposync.secrets || true
grep -E '^[[:space:]]*[a-z_]+: ' /opt/media/config/recyclarr/secrets.yml 2>/dev/null | sed -E 's/^[^:]*: *//' >> /root/reposync.secrets || true
cat /opt/media/config/kometa/.tmdb_key 2>/dev/null >> /root/reposync.secrets || true
grep -E '^[[:space:]]*password:' /etc/netplan/*.yaml 2>/dev/null | sed -E 's/^[^:]*:[^:]*: *//; s/^"//; s/"$//' >> /root/reposync.secrets || true
# DB/API-held settings (Kuma, Tdarr, *arr, Plex, ...): exported redacted; redacted values join the scan list
if [ -f /home/user/box-export.py ]; then
  python3 /home/user/box-export.py "$S/exports" /root/reposync.secrets
  rm -f /home/user/box-export.py
fi
sed -i -E 's/^"//; s/"$//; /^.{0,7}$/d; /^<.*>$/d' /root/reposync.secrets
sort -u -o /root/reposync.secrets /root/reposync.secrets
echo "secret values checked: $(wc -l < /root/reposync.secrets)"
hits=$(grep -rlF -f /root/reposync.secrets "$S" || true)
if [ -n "$hits" ]; then echo "ABORT: secret value found in: ${hits//$S\//}"; exit 1; fi
echo "secret scan: clean"
tar -C "$S" -czf /root/reposync.tgz . && chown user:user /root/reposync.tgz 2>/dev/null; mv /root/reposync.tgz /home/user/reposync.tgz
chmod 600 /home/user/reposync.tgz; chown user:user /home/user/reposync.tgz
echo "files staged: $(find "$S" -type f | wc -l)"
