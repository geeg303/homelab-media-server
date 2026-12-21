#!/usr/bin/env bash
# ha-wifi-heal [wait_s]  (Dec 21, user approved): bring Home Assistant's Wi-Fi back after a reboot.
# Why: HAOS reaches the LAN only through a passed-through USB Wi-Fi adapter. On Dec 20 the WPA handshake failed once
# at boot, NetworkManager decided the password was wrong ("no secrets") and stopped trying, so HA was offline 27 h.
# What: wait up to <wait_s> (default 300) for http://192.0.2.150/ to answer 200. If it doesn't and HAOS reports the
# Wi-Fi device as not connected, run `nmcli con up` on the saved profile through the VM serial console
# (no password is typed or printed; the saved network is reused). Up to 3 attempts.
# Runs at every boot (ha-wifi-heal.service) and inside box-maintenance's post phase. Log: /var/log/media-server/ha-wifi-heal.log
# Exit: 0 reachable (prints "reconnected" if it had to fix it), 1 still unreachable / VM not running.
set -uo pipefail
L=/var/log/media-server/ha-wifi-heal.log
log(){ echo "$(date -Is) $*" >> "$L"; }
exec 9>/run/ha-wifi-heal.lock; flock -w 900 9 || { log "lock busy; skipping"; exit 0; }
HA=http://192.0.2.150/; CON="Supervisor wlp0s5u1"; WAIT=${1:-300}
up(){ [ "$(curl -s -o /dev/null -w '%{http_code}' -m 8 "$HA")" = 200 ]; }
for i in $(seq 1 $(( WAIT / 10 ))); do up && { log "HA reachable (no action)"; exit 0; }; sleep 10; done
[ "$(virsh domstate haos 2>/dev/null)" = "running" ] || { log "FAIL haos VM not running"; echo "haos VM not running"; exit 1; }
pty=$(virsh dumpxml haos | sed -n "s/.*<console type='pty' tty='\([^']*\)'.*/\1/p" | head -1)
C(){ /usr/local/sbin/haos-console "$1" "$2" "${pty:-/dev/pts/0}"; }
for try in 1 2 3; do
  C root 6 >/dev/null            # log in (at a shell prompt this is just a harmless unknown command)
  st=$(C "nmcli -t -f DEVICE,STATE dev" 5 | grep -m1 '^wlp0s5u1:' | tr -d '\r')
  if [ "$st" = "wlp0s5u1:connected" ]; then
    log "HA unreachable but Wi-Fi connected (core still starting?); waiting"
  else
    log "HA unreachable, Wi-Fi '${st:-unknown}'; nmcli con up (attempt $try)"
    C "nmcli con up '$CON'" 45 | grep -E 'successfully|Error' | tr -d '\r' | while read -r l; do log "  $l"; done
  fi
  C exit 4 >/dev/null              # leave the console at the login prompt
  for i in $(seq 1 18); do up && { log "HA reachable after attempt $try"; echo "reconnected"; exit 0; }; sleep 10; done
done
log "FAIL HA still unreachable after 3 attempts"; echo "still unreachable"; exit 1
