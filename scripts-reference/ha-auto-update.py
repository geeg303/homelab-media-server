#!/usr/bin/python3
# ha-auto-update (Dec 10, docs/AUTO-UPDATE-PLAN.md): weekly Home Assistant updates, run by box-maintenance.
# Order: add-ons + HACS cards, then Core (release >= 3 days old), then OS (>= 3 days old). The update entity's
# backup option is used wherever it's supported. If a new Core won't start, Supervisor rolls it back itself; this
# script then reports FAIL. Skipped: Supervisor (auto already), device firmware (UniFi etc.), the Uptime Kuma entity.
# Output: one "HA: ..." / "FAIL HA: ..." line per item (box-maintenance puts them in the ntfy summary).
import datetime, json, subprocess, sys, time, urllib.request

HAWS = "/usr/local/sbin/ha-ws"
CORE, OS_ = "update.home_assistant_core_update", "update.home_assistant_operating_system_update"
REPO = {CORE: "home-assistant/core", OS_: "home-assistant/operating-system"}
MIN_DAYS = 3
DRY = len(sys.argv) > 1 and sys.argv[1] == "--dry-run"
fail = False


def ws(cmd, t=90):
    r = subprocess.run([HAWS, json.dumps(cmd)], capture_output=True, text=True, timeout=t)
    if r.returncode:
        raise RuntimeError((r.stderr or "ha-ws error").strip().splitlines()[-1][:160])
    out = json.loads(r.stdout) if r.stdout.strip() else None
    if isinstance(out, dict) and "ERROR" in out:
        raise RuntimeError(str(out["ERROR"])[:160])
    return out


def up():
    try:
        c = ws({"type": "get_config"}, 40)
        return c.get("state") == "RUNNING" and not c.get("safe_mode") and not c.get("recovery_mode")
    except Exception:
        return False


def wait_up(minutes):
    time.sleep(45)
    end = time.time() + minutes * 60
    while time.time() < end:
        if up():
            return True
        time.sleep(20)
    return False


def updates():
    return {s["entity_id"]: s for s in ws({"type": "get_states"}) if s["entity_id"].startswith("update.")}


def age_days(eid, ver):
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{REPO[eid]}/releases/tags/{ver}",
                                     headers={"Accept": "application/vnd.github+json", "User-Agent": "box-maintenance"})
        pub = json.load(urllib.request.urlopen(req, timeout=20))["published_at"]
        return (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(pub.replace("Z", "+00:00"))).days
    except Exception:
        return None


def install(eid, s, minutes):
    global fail
    a = s["attributes"]
    old, new = a.get("installed_version"), a.get("latest_version")
    data = {"backup": True} if (a.get("supported_features", 0) & 8) else {}
    if DRY:
        print(f"DRY would install {eid} {old} -> {new} backup={bool(data)}")
        return
    try:
        ws({"type": "call_service", "domain": "update", "service": "install",
            "target": {"entity_id": eid}, "service_data": data}, 1800)
    except Exception:
        pass  # the websocket drops while Core/OS restarts; judge by the state below
    if not wait_up(minutes):
        fail = True
        print(f"FAIL HA: {a.get('friendly_name', eid)} {old} -> {new}: HA not RUNNING after {minutes} min")
        return
    now = updates().get(eid, {}).get("attributes", {}).get("installed_version")
    if now == new:
        print(f"HA: {a.get('friendly_name', eid)} {old} -> {new}" + (" (backup taken)" if data else ""))
    else:
        fail = True
        print(f"FAIL HA: {a.get('friendly_name', eid)} still {now} (wanted {new}; Supervisor may have rolled it back)")


if not up():
    print("FAIL HA: not RUNNING before updates; nothing changed")
    sys.exit(1)
u = updates()
todo = [e for e, s in u.items() if s["state"] == "on"]
skip = lambda e: ("firmware" in e or "supervisor" in e or "uptime_kuma" in e)
for e in sorted(todo):
    if e not in (CORE, OS_) and not skip(e):
        install(e, u[e], 10)
for e in (CORE, OS_):
    if e in todo:
        s = updates()[e]
        new = s["attributes"].get("latest_version")
        d = age_days(e, new)
        if d is None or d >= MIN_DAYS:
            install(e, s, 25)
        else:
            print(f"HA: {s['attributes'].get('friendly_name', e)} {new} is {d} day(s) old; waiting until {MIN_DAYS}")
if not any(e for e in todo if not skip(e)):
    print("HA: everything already up to date")
sys.exit(1 if fail else 0)
