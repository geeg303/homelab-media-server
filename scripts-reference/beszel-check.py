#!/usr/bin/env python3
# beszel-check: summarize what the hub has collected for "box" (no secrets printed)
import json, urllib.request
c = dict(l.strip().split("=", 1) for l in open("/etc/media-server/beszel") if "=" in l)
B = "http://127.0.0.1:8090/api"
def req(p, tok=None, body=None):
    r = urllib.request.Request(B + p, data=json.dumps(body).encode() if body else None, headers={"Content-Type": "application/json", **({"Authorization": tok} if tok else {})})
    with urllib.request.urlopen(r, timeout=30) as x: return json.load(x)
tok = req("/collections/_superusers/auth-with-password", body={"identity": c["user"], "password": c["pass"]})["token"]
s = req("/collections/systems/records?filter=(name='box')", tok)["items"][0]
print("status", s["status"], "| info keys", sorted(s["info"].keys()))
print({k: s["info"][k] for k in s["info"] if k in ("h", "k", "c", "t", "m", "u", "v", "cpu", "mp", "dp", "b", "dt", "g")})
st = req(f"/collections/system_stats/records?filter=(system='{s['id']}')&sort=-created&perPage=1", tok)["items"]
if st:
    d = st[0]["stats"]; print("stats keys", sorted(d.keys()))
    print("temps", {k: v for k, v in list((d.get("t") or {}).items())[:12]})
    print("gpu", d.get("g")); print("extra fs", {k: (round(v.get("d", 0)), round(v.get("du", 0))) for k, v in (d.get("efs") or {}).items()})
for col in ("containers", "smart_devices", "systemd_services"):
    try:
        r = req(f"/collections/{col}/records?filter=(system='{s['id']}')&perPage=200", tok)
        it = r["items"]; print(col, r["totalItems"], [ (i.get("name") or i.get("model") or "")[:22] + ":" + str(i.get("state") or i.get("status") or "") for i in it[:14]])
    except Exception as e: print(col, "n/a", e)
