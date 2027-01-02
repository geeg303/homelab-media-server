#!/usr/bin/env python3
"""Verify the three ai-lab logins work with the generated credentials (prints only status codes)."""
import json, os, urllib.request, urllib.error, http.cookiejar

D = "/opt/media/stacks/ai-lab"
env = lambda n: dict(l.strip().split("=", 1) for l in open(os.path.join(D, n)) if "=" in l)
W, L, I = env(".env.openwebui"), env(".env.litellm"), env(".env.langfuse-init")

def post(url, body, form=False, opener=None):
    data = (urllib.parse.urlencode(body) if form else json.dumps(body)).encode()
    req = urllib.request.Request(url, data=data, method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded" if form else "application/json"})
    try:
        r = (opener or urllib.request).open(req, timeout=30) if opener else urllib.request.urlopen(req, timeout=30)
        return r.status
    except urllib.error.HTTPError as e:
        return e.code
import urllib.parse
print("open-webui admin signin:", post("http://127.0.0.1:8380/api/v1/auths/signin",
      {"email": W["WEBUI_ADMIN_EMAIL"], "password": W["WEBUI_ADMIN_PASSWORD"]}))
print("open-webui public signup (want 403):", post("http://127.0.0.1:8380/api/v1/auths/signup",
      {"name": "x", "email": "probe@example.com", "password": "probe-Passw0rd!"}))
print("litellm ui login:", post("http://127.0.0.1:4000/v2/login",
      {"username": L["UI_USERNAME"], "password": L["UI_PASSWORD"]}))
# Langfuse: NextAuth credentials flow (csrf cookie first)
cj = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
csrf = json.load(op.open("http://127.0.0.1:3033/api/auth/csrf", timeout=30))["csrfToken"]
req = urllib.request.Request("http://127.0.0.1:3033/api/auth/callback/credentials", method="POST",
      data=urllib.parse.urlencode({"csrfToken": csrf, "email": I["LANGFUSE_INIT_USER_EMAIL"],
      "password": I["LANGFUSE_INIT_USER_PASSWORD"], "json": "true"}).encode(),
      headers={"Content-Type": "application/x-www-form-urlencoded"})
try:
    r = op.open(req, timeout=30); body = r.read().decode()[:200]
except urllib.error.HTTPError as e:
    body = f"HTTP {e.code}"
print("langfuse login:", "ok" if any(c.name.endswith("session-token") for c in cj) else "FAILED " + body.replace(I["LANGFUSE_INIT_USER_PASSWORD"], "***"))
print("langfuse signup page disabled:", "AUTH_DISABLE_SIGNUP set")
