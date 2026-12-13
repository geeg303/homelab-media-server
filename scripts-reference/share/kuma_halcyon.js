// INSIDE uptime-kuma: "Halcyon Video" http monitor (clone of Seerr) + status page. Idempotent. Never prints a secret.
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
  const NAME = "Halcyon Video";
  const have = await q("SELECT id FROM monitor WHERE name = ?", [NAME]);
  let id;
  if (have) { id = have.id; console.log("exists", id); }
  else {
    const tpl = (await emit("getMonitor", 9)).monitor;   // Seerr (http, Media apps group)
    const m = { ...tpl, name: NAME, url: "http://192.0.2.242:1420/", parent: tpl.parent, notificationIDList: { [notif]: true },
      description: "Halcyon Video: 3D 90s video-store front end for Plex (stack halcyon, host network, Remote Play for the Fire TV app)" };
    for (const k of STRIP) if (k !== "parent") delete m[k];
    const r = await emit("add", m); console.log("add", NAME + ":", r.ok ? "ok id " + r.monitorID : r.msg); if (!r.ok) process.exit(1); id = r.monitorID;
  }
  const cfgRes = await emit("getStatusPage", "box"); if (!cfgRes.ok) { console.log("getStatusPage failed"); process.exit(1); }
  const config = cfgRes.config;
  const pub = await (await fetch("http://127.0.0.1:3001/api/status-page/box")).json();
  const groups = pub.publicGroupList.map((g) => ({ ...g, monitorList: g.monitorList.map((x) => ({ id: x.id })) }));
  const g = groups.find((x) => x.monitorList.some((m) => m.id === 9)) || groups[0];
  if (!g.monitorList.some((m) => m.id === id)) g.monitorList.push({ id });
  const r2 = await emit("saveStatusPage", "box", config, config.icon || "/icon.svg", groups);
  console.log("saveStatusPage:", r2.ok ? "ok" : r2.msg, "group:", g.name);
  s.close(); process.exit(0);
})().catch((e) => { console.log("ERROR", String(e.message).slice(0, 120)); process.exit(1); });
