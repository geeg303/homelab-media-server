#!/usr/bin/env bash
# box-reboot (Dec 10, AUTO-UPDATE-PLAN): clean reboot for planned maintenance.
# HAOS first through its API (this VM ignores ACPI; same path as box-shutdown, 5 min wait), then the NetScaler lab VM
# via ACPI (3 min), then reboot. Both VMs autostart. Logs to box-shutdown.log.
L=/var/log/media-server/box-shutdown.log; exec >>$L 2>&1
echo "$(date -Is) box-reboot start"
state(){ virsh domstate "$1" 2>/dev/null; }
if [ "$(state haos)" = "running" ]; then
  timeout 60 /usr/local/sbin/ha-ws '{"type":"call_service","domain":"hassio","service":"host_shutdown"}' \
    && echo "$(date -Is) ha-ws: host_shutdown sent" || echo "$(date -Is) ha-ws: non-zero (connection may close during shutdown)"
  for i in $(seq 1 60); do [ "$(state haos)" = "shut off" ] && break; sleep 5; done
  if [ "$(state haos)" != "shut off" ]; then virsh shutdown haos; for i in $(seq 1 12); do [ "$(state haos)" = "shut off" ] && break; sleep 5; done; fi
  [ "$(state haos)" != "shut off" ] && { echo "$(date -Is) WARN haos did not shut down cleanly; forcing off"; virsh destroy haos; }
fi
echo "$(date -Is) haos: $(state haos)"
if [ "$(state netscaler-lab)" = "running" ]; then
  virsh shutdown netscaler-lab
  for i in $(seq 1 36); do [ "$(state netscaler-lab)" = "shut off" ] && break; sleep 5; done
  [ "$(state netscaler-lab)" != "shut off" ] && { echo "$(date -Is) WARN netscaler-lab ignored ACPI; forcing off"; virsh destroy netscaler-lab; }
fi
echo "$(date -Is) netscaler-lab: $(state netscaler-lab)"
sync; echo "$(date -Is) reboot"; systemctl reboot
