#!/usr/bin/env python3
"""disk-temp-alert: drive temperature alert (Dec 26 2026, from the homelab review).

Reads every HDD (USB/SATA, smartctl -d sat) and NVMe temperature with smartctl and sends ONE ntfy alert per
disk when it is at or above LIMIT_C (55 C), at most once per DEBOUNCE_H (6 h) per disk, plus one "back to normal"
note when an alerted disk drops below CLEAR_C. Silent unless it alerts. Also writes /opt/media/status/disktemps.json
for the Homepage "Drive temps" tiles. Runs as root from disk-temp-alert.timer (every 30 min, like the SMART cache in
host-health-push, so it adds no extra spin-ups beyond what that already does).

  disk-temp-alert            normal run (timer)
  disk-temp-alert --dry-run  print every disk + what WOULD be sent; sends nothing, writes no state/JSON
The ntfy topic is read from /opt/media/stacks/ops/.env (NTFY_TOPIC) and never printed.
"""
import glob, json, os, re, subprocess, sys, time, urllib.request

LIMIT_C, CLEAR_C, DEBOUNCE_H = 55, 52, 6
STATE = "/var/lib/media-server/disk-temp-alert.json"
OUT = "/opt/media/status/disktemps.json"
ENG = "/opt/media/status/eng.json"
DRY = "--dry-run" in sys.argv[1:]


def drives():
    for p in sorted(glob.glob("/dev/disk/by-id/ata-*")):
        if "-part" not in p:
            yield p, p.rsplit("_", 1)[-1], ["-d", "sat"], "hdd"
    for p in sorted(glob.glob("/dev/disk/by-id/nvme-*")):
        n = os.path.basename(p)
        if "-part" in n or n.startswith("nvme-eui.") or re.search(r"_\d+$", n):
            continue
        yield p, n.rsplit("_", 1)[-1], [], "nvme"


def temp_of(dev, extra):
    try:
        r = subprocess.run(["smartctl", "-j", "-A", *extra, dev], capture_output=True, text=True, timeout=60)
        t = (json.loads(r.stdout or "{}").get("temperature") or {}).get("current")
        return int(t) if t is not None else None
    except Exception:
        return None


def labels():
    try:
        return {s: v.get("label") or s for s, v in json.load(open(ENG)).get("smart", {}).items()}
    except Exception:
        return {}


def ntfy(title, body, prio):
    topic = ""
    for line in open("/opt/media/stacks/ops/.env"):
        if line.startswith("NTFY_TOPIC="):
            topic = line.split("=", 1)[1].strip()
    if not topic:
        raise SystemExit("disk-temp-alert: NTFY_TOPIC missing")
    req = urllib.request.Request("https://ntfy.sh/" + topic, data=body.encode(), method="POST",
                                 headers={"Title": title.encode("utf-8").decode("latin-1", "ignore"), "Priority": prio, "Tags": "thermometer"})
    urllib.request.urlopen(req, timeout=15).read()


def main():
    now = int(time.time())
    try:
        state = json.load(open(STATE))
    except Exception:
        state = {}
    lab = labels()
    rows, alerts, clears = [], [], []
    for dev, serial, extra, kind in drives():
        t = temp_of(dev, extra)
        name = f"{lab.get(serial, serial)} · {serial}"
        rows.append({"serial": serial, "label": lab.get(serial, serial), "kind": kind, "temp_c": t})
        st = state.get(serial, {})
        if t is not None and t >= LIMIT_C:
            if now - int(st.get("last_alert", 0)) >= DEBOUNCE_H * 3600:
                alerts.append((name, t, serial))
        elif t is not None and t < CLEAR_C and st.get("alerted"):
            clears.append((name, t, serial))
    hdd = [r["temp_c"] for r in rows if r["kind"] == "hdd" and r["temp_c"] is not None]
    hot = [r for r in rows if r["temp_c"] is not None and r["temp_c"] >= LIMIT_C]
    if DRY:
        for r in rows:
            print(f"{r['label']:>8} {r['serial']:<14} {r['kind']:<4} {r['temp_c'] if r['temp_c'] is not None else '?':>3} C"
                  + ("  >= limit" if r in hot else ""))
        for n, t, _ in alerts:
            print(f"WOULD ALERT (high): {n} at {t} C (limit {LIMIT_C} C)")
        for n, t, _ in clears:
            print(f"WOULD SEND back-to-normal: {n} at {t} C")
        if not alerts and not clears:
            print(f"nothing to send (limit {LIMIT_C} C, debounce {DEBOUNCE_H} h per disk)")
        return
    for n, t, s in alerts:
        ntfy(f"box: drive hot, {n.split(' · ')[0]} at {t} C",
             f"Drive {n} is at {t} C (alert limit {LIMIT_C} C; SMART is otherwise checked separately). "
             f"Check the enclosure fan and airflow. Next reminder for this disk in {DEBOUNCE_H} h if it stays hot.", "high")
        state[s] = {"last_alert": now, "alerted": True, "temp_c": t}
        print(f"ALERT sent: {n} {t} C")
    for n, t, s in clears:
        ntfy(f"box: drive cooled, {n.split(' · ')[0]} at {t} C", f"Drive {n} is back to {t} C (below {CLEAR_C} C).", "default")
        state[s] = {"last_alert": state.get(s, {}).get("last_alert", 0), "alerted": False, "temp_c": t}
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f)
    os.replace(tmp, STATE)
    hottest = max(hdd) if hdd else None
    info = {
        "updated": time.strftime("%a %-I:%M %p"), "updated_iso": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "limit_c": LIMIT_C, "hottest_hdd_c": hottest, "hot_count": len(hot),
        "summary": (f"🔥 {len(hot)} at ≥{LIMIT_C}°C: " + ", ".join(f"{r['label']} {r['temp_c']}°C" for r in hot)) if hot
                   else f"✅ all under {LIMIT_C}°C · hottest HDD {hottest}°C",
        "temps_list": [{"name": f"{r['label']} · {r['kind']}",
                        "value": ("?" if r["temp_c"] is None else
                                  f"{'🔥' if r['temp_c'] >= LIMIT_C else '✅'} {r['temp_c']}°C")}
                       for r in sorted(rows, key=lambda r: -(r["temp_c"] or 0))],
    }
    tmp = OUT + ".tmp"
    with open(tmp, "w") as f:
        json.dump(info, f, indent=1, ensure_ascii=False)
    os.chmod(tmp, 0o644)
    os.replace(tmp, OUT)


if __name__ == "__main__":
    main()
