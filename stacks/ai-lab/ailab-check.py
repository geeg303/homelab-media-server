#!/usr/bin/env python3
"""ai-lab smoke test (never prints secrets): chat through LiteLLM with the Open WebUI key,
then look for the trace in Langfuse. Usage: ailab-check.py [model]"""
import base64, json, os, sys, time, urllib.request, urllib.error

D = "/opt/media/stacks/ai-lab"
def envfile(name):
    return dict(l.strip().split("=", 1) for l in open(os.path.join(D, name)) if "=" in l and not l.startswith("#"))
L = envfile(".env.litellm"); W = envfile(".env.openwebui")

def call(method, url, auth, body=None):
    req = urllib.request.Request(url, method=method, headers={"Content-Type": "application/json", "Authorization": auth},
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=240) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:200].decode(errors="replace")

mk = "Bearer " + L["LITELLM_MASTER_KEY"]; wk = "Bearer " + W["OPENAI_API_KEY"]
if "--fix-team" in sys.argv:
    s, info = call("GET", "http://127.0.0.1:4000/key/info", wk)
    tid = info["info"]["team_id"]
    print("team/update", call("POST", "http://127.0.0.1:4000/team/update", mk, {"team_id": tid, "models": []})[0])
s, m = call("GET", "http://127.0.0.1:4000/v1/models", wk)
print("models:", [x["id"] for x in m["data"]] if s == 200 else (s, m))
model = next((a for a in sys.argv[1:] if not a.startswith("--")), "local-qwen")
tag = f"check-{int(time.time())}"
t = time.time()
s, r = call("POST", "http://127.0.0.1:4000/v1/chat/completions", wk, {"model": model, "max_tokens": 80,
            "messages": [{"role": "user", "content": "In one sentence: what is an LLM gateway?"}],
            "metadata": {"trace_user_id": "setup-check", "session_id": tag, "tags": ["setup"]}})
print("chat", model, s, f"{time.time()-t:.1f}s")
if s == 200:
    print("reply:", (r["choices"][0]["message"]["content"] or "").strip()[:200].replace("\n", " "))
    print("usage:", r.get("usage"))
else:
    print(r)
lf = "Basic " + base64.b64encode(f'{L["LANGFUSE_PUBLIC_KEY"]}:{L["LANGFUSE_SECRET_KEY"]}'.encode()).decode()
for _ in range(9):
    time.sleep(10)
    for path in ("/api/public/v2/observations?limit=5", "/api/public/observations?limit=5", "/api/public/sessions?limit=5"):
        s, o = call("GET", "http://127.0.0.1:3033" + path, lf)
        if s == 200 and o.get("data"):
            print("langfuse", path, s, "items:", len(o["data"]), "first:", {k: o["data"][0].get(k) for k in ("name", "type", "model", "providedModelName", "sessionId", "id") if k in o["data"][0]})
            sys.exit(0)
print("langfuse: nothing found yet;", path, s, str(o)[:150])
