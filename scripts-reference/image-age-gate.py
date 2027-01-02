#!/usr/bin/python3
# image-age-gate <stack dir> <rollback record>   (Dec 10, docs/AUTO-UPDATE-PLAN.md "cooling-off")
# Run right after `docker compose pull` in docker-update-all. Any image whose new build is < 48 h old gets the
# previous image re-tagged, so `up -d` keeps the old container. Protects against broken or hijacked releases;
# the image is picked up the following week. Uses only local data (no extra registry calls).
# Prints: NEW <svc> <ref> <age h> | HELD <svc> <ref> <age h>
import datetime, json, re, subprocess, sys

HOURS = 48
d, rb = sys.argv[1], sys.argv[2]
old = {}
for line in open(rb):
    p = line.split()
    if len(p) >= 3:
        old.setdefault(p[1], p[2])
cfg = json.loads(subprocess.run(["docker", "compose", "config", "--format", "json"], cwd=d,
                                capture_output=True, text=True, check=True).stdout)
now = datetime.datetime.now(datetime.timezone.utc)
for svc, s in cfg.get("services", {}).items():
    ref = s.get("image")
    if not ref or ref not in old or s.get("build"):
        continue
    r = subprocess.run(["docker", "image", "inspect", "-f", "{{.Id}} {{.Created}}", ref], capture_output=True, text=True)
    if r.returncode:
        continue
    nid, created = r.stdout.split()[:2]
    if nid == old[ref]:
        continue
    try:
        c = datetime.datetime.fromisoformat(re.sub(r"\.\d+", "", created).replace("Z", "+00:00"))
        age = (now - c).total_seconds() / 3600
    except ValueError:
        age = 9999
    if 0 <= age < HOURS:
        subprocess.run(["docker", "tag", old[ref], ref], check=True)
        print(f"HELD {svc} {ref} {age:.0f}h")
    else:
        print(f"NEW {svc} {ref} {age:.0f}h")
