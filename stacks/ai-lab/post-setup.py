#!/usr/bin/env python3
"""ai-lab post-setup checks (never prints secrets).
1) creates the 'open-webui' team + virtual key in LiteLLM (once) and writes it into .env.openwebui
2) sends a test chat through LiteLLM with that key
3) checks the request reached Langfuse as a trace."""
import json, os, subprocess, sys, time, urllib.request, urllib.error

D = "/opt/media/stacks/ai-lab"
def envfile(name):
    out = {}
    for l in open(os.path.join(D, name)):
        l = l.strip()
        if l and not l.startswith("#") and "=" in l:
            k, v = l.split("=", 1); out[k] = v
    return out

L = envfile(".env.litellm"); W = envfile(".env.openwebui")
BASE = "http://127.0.0.1:4000"

def call(method, path, key, body=None, base=BASE, auth=None):
    h = {"Content-Type": "application/json"}
    if key: h["Authorization"] = "Bearer " + key
    if auth: h["Authorization"] = auth
    req = urllib.request.Request(base + path, method=method, headers=h,
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=240) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:300].decode(errors="replace")

mk = L["LITELLM_MASTER_KEY"]
if W.get("OPENAI_API_KEY", "pending") == "pending":
    s, team = call("POST", "/team/new", mk, {"team_alias": "open-webui", "max_budget": 5.0,
                                             "budget_duration": "30d", "models": ["all-proxy-models"]})
    print("team/new", s)
    if s != 200: sys.exit(1)
    s, key = call("POST", "/key/generate", mk, {"team_id": team["team_id"], "key_alias": "open-webui",
                                                "metadata": {"app": "open-webui"}})
    print("key/generate", s)
    if s != 200: sys.exit(1)
    lines = open(os.path.join(D, ".env.openwebui")).read().splitlines()
    lines = [("OPENAI_API_KEY=" + key["key"]) if l.startswith("OPENAI_API_KEY=") else l for l in lines]
    tmp = os.path.join(D, ".env.openwebui.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.write(fd, ("\n".join(lines) + "\n").encode()); os.close(fd)
    os.replace(tmp, os.path.join(D, ".env.openwebui"))
    subprocess.run(["docker", "compose", "up", "-d", "--force-recreate", "open-webui"], cwd=D,
                   check=True, capture_output=True)
    print("open-webui recreated with its own key")
    W = envfile(".env.openwebui")

wk = W["OPENAI_API_KEY"]
s, models = call("GET", "/v1/models", wk)
print("models via open-webui key:", s, [m["id"] for m in models.get("data", [])] if s == 200 else models)
t = time.time()
s, r = call("POST", "/v1/chat/completions", wk, {"model": "local-qwen", "max_tokens": 60,
            "messages": [{"role": "user", "content": "In one sentence: what is an LLM gateway? /no_think"}],
            "metadata": {"trace_user_id": "setup-check", "tags": ["setup"]}})
print("chat", s, f"{time.time()-t:.1f}s")
if s == 200:
    print("reply:", r["choices"][0]["message"]["content"].strip()[:200].replace("\n", " "))
    print("usage:", r.get("usage"))
time.sleep(20)
import base64
auth = "Basic " + base64.b64encode(f'{L["LANGFUSE_PUBLIC_KEY"]}:{L["LANGFUSE_SECRET_KEY"]}'.encode()).decode()
s, tr = call("GET", "/api/public/traces?limit=5", None, base="http://127.0.0.1:3033", auth=auth)
print("langfuse traces", s, (len(tr.get("data", [])), [x.get("name") for x in tr.get("data", [])]) if s == 200 else tr)
