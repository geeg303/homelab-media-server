#!/usr/bin/env bash
# box-shutdown (Nov 28, user: "Shut down cleanly now"): HAOS clean shutdown first, then power off the box.
# Dec 9 fix: ha-ws needs a JSON command (the old bare "hassio.host_shutdown" arg crashed it, so HA was
# powered off hard twice). This VM ignores ACPI (virsh shutdown) and has no guest agent, so the HA API
# call is the real shutdown path; wait up to 5 min for it before falling back.
L=/var/log/media-server/box-shutdown.log; exec >>$L 2>&1
echo "$(date -Is) start"
sleep 45   # let Hermes post its Discord reply first
/usr/local/sbin/tdarr-workers set 0 0 0 2>/dev/null || true
state(){ virsh domstate haos 2>/dev/null; }
if [ "$(state)" = "running" ]; then
  # The websocket may drop as HA goes down; that's expected, so judge by the VM state, not the exit code.
  timeout 60 /usr/local/sbin/ha-ws '{"type":"call_service","domain":"hassio","service":"host_shutdown"}' \
    && echo "$(date -Is) ha-ws: host_shutdown sent" \
    || echo "$(date -Is) ha-ws: call returned non-zero (connection may have closed during shutdown)"
  for i in $(seq 1 60); do [ "$(state)" = "shut off" ] && break; sleep 5; done   # up to 5 min
  if [ "$(state)" != "shut off" ]; then
    echo "$(date -Is) haos still $(state) after 5 min; trying virsh shutdown (ACPI)"
    virsh shutdown haos
    for i in $(seq 1 12); do [ "$(state)" = "shut off" ] && break; sleep 5; done
  fi
  if [ "$(state)" != "shut off" ]; then
    echo "$(date -Is) WARN haos did not shut down cleanly; forcing off (virsh destroy)"
    virsh destroy haos
  fi
fi
echo "$(date -Is) haos: $(state)"
sync; echo "$(date -Is) poweroff"; systemctl poweroff
