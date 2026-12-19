#!/usr/bin/env bash
# secureboot-cert-update (one-shot, approved by user Dec 18 2026): install the Microsoft 2023 Secure Boot
# certificates (KEK CA, UEFI CA/db) and the latest revocation list (dbx) via fwupd, then flag a reboot so the
# box-maintenance window at 03:30 reboots once. Secure Boot is DISABLED on this box, so this cannot block booting.
# Runs from secureboot-cert-update.timer (Sun 2026-12-20 03:10). Log: /var/log/media-server/secureboot-cert-update.log
set -euo pipefail
LOG=/var/log/media-server/secureboot-cert-update.log
exec >>"$LOG" 2>&1
echo "=== $(date -Is) start; $(mokutil --sb-state 2>&1)"
if systemctl is-active -q box-maintenance; then echo "box-maintenance already running; skipping"; exit 0; fi
mkdir -p /var/lib/media-server/efivars-backup
for v in KEK-ccd04ea7-283f-4728-8e86-5bf66557dfc5 db-f66e9717-bd75-4085-89e7-5baf78ebefa3 dbx-f66e9717-bd75-4085-89e7-5baf78ebefa3; do
  cp -p "/sys/firmware/efi/efivars/$v" "/var/lib/media-server/efivars-backup/$v.$(date +%Y%m%d)" || true
done
fwupdmgr refresh --force -y || true
ok=0
ids=$(fwupdmgr get-devices --json 2>/dev/null | python3 -c 'import json,sys; print(" ".join(d["DeviceId"] for d in json.load(sys.stdin).get("Devices",[]) if d.get("Name") in ("KEK CA","UEFI CA","UEFI dbx")))')
echo "devices: $(echo $ids | wc -w) (KEK CA, UEFI CA, UEFI dbx)"
for id in $ids; do
  echo "--- update $id"
  if fwupdmgr update "$id" --assume-yes --no-reboot-check; then ok=$((ok+1)); else echo "FAILED $id (continuing)"; fi
done
fwupdmgr get-devices 2>/dev/null | grep -A3 -E 'KEK CA|UEFI CA|UEFI dbx' | grep -E 'CA:|dbx:|Current version' || true
if [ "$ok" -gt 0 ]; then
  echo "firmware: Secure Boot certs ($ok/3 updated)" >> /var/run/reboot-required.pkgs
  touch /var/run/reboot-required
fi
echo "=== $(date -Is) done, $ok/3 ok"
systemctl disable secureboot-cert-update.timer || true
