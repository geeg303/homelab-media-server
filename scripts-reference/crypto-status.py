#!/usr/bin/env python3
# crypto-status: writes /opt/media/status/crypto.json for the Homepage crypto-bot tiles + ticker bars.
# Read-only: GET http://127.0.0.1:8050/api/snapshot (the bots' own dashboard) and one cached Coinbase
# public daily candle per bot start date (BTC buy-and-hold benchmark). Never touches bot state or orders.
import json, os, time, urllib.request
from datetime import datetime, timezone

OUT = "/opt/media/status/crypto.json"
CACHE = "/var/lib/media-server/crypto-btc-start.json"
LOGS = "/opt/media/config/crypto-bots/logs"
CSV = {"futures": "futures_equity.csv", "alts": "alt_equity.csv", "trend": "trend_equity.csv", "pair": "pair_equity.csv"}
SHORT = {"futures": "Futures L/S", "alts": "Alt breakout", "trend": "BTC trend", "pair": "ETH/BTC pair"}

def get(url, t=20):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "box-crypto-status"}), timeout=t) as r:
        return json.load(r)

def usd(x): return f"${x:,.0f}"
def sgn(x, d=1): return f"{x:+.{d}f}%"

def first_ts(key):
    with open(os.path.join(LOGS, CSV[key]), errors="replace") as f:
        for line in f:
            try: return int(line.split(",")[0]) / 1000
            except ValueError: continue

def btc_close_on(ts, cache):
    day = datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")
    if day not in cache:
        s = int(datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())
        c = get(f"https://api.coinbase.com/api/v3/brokerage/market/products/BTC-USD/candles?start={s}&end={s + 86400}&granularity=ONE_DAY")
        cache[day] = float(c["candles"][0]["open"])
    return cache[day], day

now = datetime.now()
data = {"updated": now.strftime("%a %-I:%M:%S %p")}
try:
    snap = get("http://127.0.0.1:8050/api/snapshot")
    p, btc = snap["portfolio"], float(snap["market"]["mid"])
    try: cache = json.load(open(CACHE))
    except (OSError, ValueError): cache = {}
    bots, hold_val, start_tot, first_day = [], 0.0, 0.0, None
    for b in p["bots"]:
        k = b["key"]; ok = b.get("running") and not b.get("halted") and (b.get("hb_age") or 999) < 300
        hp = None
        try:
            px, day = btc_close_on(first_ts(k), cache)
            hp = btc / px - 1; hold_val += b["start"] * (1 + hp); start_tot += b["start"]
            first_day = min(first_day or day, day)
        except Exception:
            pass
        bots.append((k, b, ok, hp))
        data[k] = (f"{usd(b['equity'])} · {sgn(b['ret'] * 100)} in {b['days']:.0f}d · {b["round_trips"]} closed trades"
                   + (f" · BTC hold {sgn(hp * 100)}" if hp is not None else "") + ("" if ok else " · STOPPED"))
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    json.dump(cache, open(CACHE, "w"))
    c = p["combined"]; n_ok = sum(1 for x in bots if x[2])
    data["bots_running"] = f"{n_ok}/{len(bots)} running" + ("" if n_ok == len(bots) else " · " + ", ".join(SHORT[k] + " stopped" for k, _, ok, _ in bots if not ok))
    data["total"] = f"{usd(c['equity'])} · {'+' if c['pnl'] >= 0 else '-'}{usd(abs(c['pnl']))} ({sgn(c['ret'] * 100)}) on {usd(c['start'])} fake money"
    if start_tot:
        hr = hold_val / start_tot - 1
        data["vs_btc"] = f"bots {sgn(c['ret'] * 100)} vs BTC buy-and-hold {sgn(hr * 100)} (same $ & start dates) · BTC {usd(btc)}"
        data["hold_ret_pct"] = round(hr * 100, 2)
    best = max(bots, key=lambda x: x[1]["ret"])
    data["best"] = f"{SHORT[best[0]]} {sgn(best[1]['ret'] * 100)}"
    data["ret_pct"] = round(c["ret"] * 100, 2); data["running_n"] = n_ok; data["bots_n"] = len(bots)
    data["warnings"] = "; ".join(map(str, p.get("warnings") or [])) or "none"
    data["mode"] = "PAPER / simulated · no real money"
except Exception as e:
    data["bots_running"] = f"dashboard unreachable ({type(e).__name__})"; data["running_n"] = 0

tmp = OUT + ".tmp"
with open(tmp, "w") as f: json.dump(data, f, ensure_ascii=False, indent=1)
os.chmod(tmp, 0o644); os.replace(tmp, OUT)
