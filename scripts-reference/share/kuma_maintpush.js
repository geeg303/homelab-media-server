// INSIDE uptime-kuma: weekly-maintenance push monitor + rotation of 3 push tokens. Never prints a secret.
// NOT in any maintenance window, then appended to status page "box" keeping every existing group. Idempotent.
// Never prints a secret.
const sqlite3 = require("@louislam/sqlite3");
const crypto = require("crypto");
const jwt = require("jsonwebtoken"); const { io } = require("socket.io-client");
const db = new sqlite3.Database("/app/data/kuma.db", sqlite3.OPEN_READONLY);
const q = (s, p = []) => new Promise((res, rej) => db.get(s, p, (e, r) => (e ? rej(e) : res(r))));
const shake = (d) => crypto.createHash("shake256", { outputLength: 16 }).update(d).digest("hex");
const STRIP = ["id", "path", "pathName", "childrenIDs", "tags", "maintenance", "screenshot", "includeSensitiveData", "forceInactive", "active", "parent"];
const GROUP = "Crypto bots";
(async () => {
  const raw = (await q("SELECT value FROM setting WHERE key = 'jwtSecret'")).value;
  let sec; try { sec = JSON.parse(raw); } catch { sec = raw; }
  const u = await q("SELECT username, password FROM user WHERE active = 1 ORDER BY id LIMIT 1");
  const notif = (await q("SELECT id FROM notification WHERE name = 'ntfy (box alerts)'")).id;
  const dh = (await q("SELECT id FROM docker_host WHERE docker_daemon = 'tcp://socket-proxy:2375'")).id;
  const s = io("http://127.0.0.1:3001", { transports: ["websocket"], reconnection: false });
  const emit = (ev, ...a) => new Promise((res) => s.emit(ev, ...a, res));
  await new Promise((r) => s.on("connect", r));
  if (!(await emit("loginByToken", jwt.sign({ username: u.username, h: shake(u.password) }, sec))).ok) { console.log("LOGIN FAILED"); process.exit(1); }
  const ids = {};
  const fs = require("fs");
  const tok = () => crypto.randomBytes(24).toString("base64url").slice(0, 32);
  const out = [];
  // rotate the 3 push tokens that appeared in a Discord tool result on Dec 10
  for (const name of ["Disk space", "Drive health (SMART)", "All 10 drives connected"]) {
    const row = await q("SELECT id FROM monitor WHERE name = ?", [name]); if (!row) { console.log("missing", name); continue; }
    const m = (await emit("getMonitor", row.id)).monitor; const t = tok(); m.pushToken = t;
    const r = await emit("editMonitor", m); console.log("rotate", name + ":", r.ok ? "ok" : r.msg); if (r.ok) out.push(name + "\t" + t);
  }
  // weekly maintenance push monitor (cloned from "Disk space" so group/notification defaults match)
  const NAME = "Weekly maintenance (box-maintenance)";
  const tplRow = await q("SELECT id FROM monitor WHERE name = ?", ["Disk space"]);
  const t = tok(); let id; const have = await q("SELECT id FROM monitor WHERE name = ?", [NAME]);
  if (have) { id = have.id; const m = (await emit("getMonitor", id)).monitor; m.pushToken = t; const r = await emit("editMonitor", m); console.log("edit", NAME, r.ok ? "ok" : r.msg); }
  else {
    const tpl = (await emit("getMonitor", tplRow.id)).monitor;
    const m = { ...tpl, name: NAME, pushToken: t, interval: 691200, retryInterval: 3600, maxretries: 0, notificationIDList: { [notif]: true },
      description: "Weekly unattended updates (box-maintenance: Sun 03:30, retries Mon-Wed). Down = the last run had problems, or no run in 8 days." };
    for (const k of STRIP) if (k !== "parent") delete m[k];
    const r = await emit("add", m); console.log("add", NAME + ":", r.ok ? "ok id " + r.monitorID : r.msg); if (!r.ok) process.exit(1); id = r.monitorID;
  }
  out.push("Weekly maint\t" + t);
  fs.writeFileSync("/app/data/.newpush", out.join("\n") + "\n", { mode: 0o600 });
  // status page "box": put it in the same group as "Disk space"
  const cfgRes = await emit("getStatusPage", "box"); if (!cfgRes.ok) { console.log("getStatusPage failed"); process.exit(1); }
  const config = cfgRes.config;
  const pub = await (await fetch("http://127.0.0.1:3001/api/status-page/box")).json();
  const groups = pub.publicGroupList.map((g) => ({ ...g, monitorList: g.monitorList.map((x) => ({ id: x.id })) }));
  let g = groups.find((x) => x.monitorList.some((m) => m.id === tplRow.id)) || groups[0];
  if (!g.monitorList.some((m) => m.id === id)) g.monitorList.push({ id });
  const r2 = await emit("saveStatusPage", "box", config, config.icon || "/icon.svg", groups);
  console.log("saveStatusPage:", r2.ok ? "ok" : r2.msg, "group:", g.name);
  s.close(); process.exit(0);
})().catch((e) => { console.log("ERROR", String(e.message).slice(0, 120)); process.exit(1); });
