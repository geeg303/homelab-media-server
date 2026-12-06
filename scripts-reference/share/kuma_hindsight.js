// INSIDE uptime-kuma: docker check "Hindsight (Hermes memory)" for container hindsight, under the
// "Background containers" group, ntfy attached, and added to the SAME maintenance window(s) as Recyclarr
// (the nightly config backup stops the hindsight stack, like core). Appended to status page "box". Idempotent.
const sqlite3 = require("@louislam/sqlite3");
const crypto = require("crypto");
const jwt = require("jsonwebtoken"); const { io } = require("socket.io-client");
const db = new sqlite3.Database("/app/data/kuma.db", sqlite3.OPEN_READONLY);
const q = (s, p = []) => new Promise((res, rej) => db.get(s, p, (e, r) => (e ? rej(e) : res(r))));
const qa = (s, p = []) => new Promise((res, rej) => db.all(s, p, (e, r) => (e ? rej(e) : res(r))));
const shake = (d) => crypto.createHash("shake256", { outputLength: 16 }).update(d).digest("hex");
const STRIP = ["id", "path", "pathName", "childrenIDs", "tags", "maintenance", "screenshot", "includeSensitiveData", "forceInactive", "active"];
const NAME = "Hindsight (Hermes memory)";
(async () => {
  const raw = (await q("SELECT value FROM setting WHERE key = 'jwtSecret'")).value;
  let sec; try { sec = JSON.parse(raw); } catch { sec = raw; }
  const u = await q("SELECT username, password FROM user WHERE active = 1 ORDER BY id LIMIT 1");
  const notif = (await q("SELECT id FROM notification WHERE name = 'ntfy (box alerts)'")).id;
  const dh = (await q("SELECT id FROM docker_host WHERE docker_daemon = 'tcp://socket-proxy:2375'")).id;
  const tplRow = await q("SELECT id, parent FROM monitor WHERE name = 'Recyclarr'");
  const s = io("http://127.0.0.1:3001", { transports: ["websocket"], reconnection: false });
  const emit = (ev, ...a) => new Promise((res) => s.emit(ev, ...a, res));
  await new Promise((r) => s.on("connect", r));
  if (!(await emit("loginByToken", jwt.sign({ username: u.username, h: shake(u.password) }, sec))).ok) { console.log("LOGIN FAILED"); process.exit(1); }
  let id = (await q("SELECT id FROM monitor WHERE name = ?", [NAME]) || {}).id;
  if (!id) {
    const tpl = (await emit("getMonitor", tplRow.id)).monitor;
    const m = { ...tpl, name: NAME, docker_container: "hindsight", docker_host: dh, parent: tplRow.parent,
      description: "Container hindsight: self-hosted long-term memory for Hermes (API 127.0.0.1:8888). Stopped during the nightly config backup.",
      notificationIDList: { [notif]: true } };
    for (const k of STRIP) delete m[k];
    const r = await emit("add", m);
    console.log("add:", r.ok ? "ok id " + r.monitorID : r.msg); if (!r.ok) process.exit(1);
    id = r.monitorID;
  } else console.log("exists", id);
  // same maintenance windows as Recyclarr
  const mws = await qa("SELECT maintenance_id FROM monitor_maintenance WHERE monitor_id = ?", [tplRow.id]);
  for (const { maintenance_id: mid } of mws) {
    const cur = await emit("getMonitorMaintenance", mid);
    const list = (cur.monitors || []).map((x) => ({ id: x.id }));
    if (!list.some((x) => x.id === id)) list.push({ id });
    const r = await emit("addMonitorMaintenance", mid, list);
    console.log("maintenance", mid, r.ok ? "ok (" + list.length + " monitors)" : r.msg);
  }
  // status page: put it next to Recyclarr's group
  const cur = await (await fetch("http://127.0.0.1:3001/api/status-page/box")).json();
  const cfgRes = await emit("getStatusPage", "box"); if (!cfgRes.ok) { console.log("getStatusPage failed"); process.exit(1); }
  const groups = cur.publicGroupList.map((g) => ({ id: g.id, name: g.name, monitorList: g.monitorList.map((m) => ({ id: m.id })) }));
  const g = groups.find((x) => x.monitorList.some((m) => m.id === tplRow.id)) || groups[groups.length - 1];
  if (!g.monitorList.some((m) => m.id === id)) g.monitorList.push({ id });
  const before = cur.publicGroupList.reduce((a, x) => a + x.monitorList.length, 0);
  const r2 = await emit("saveStatusPage", "box", cfgRes.config, cfgRes.config.icon || "/icon.svg", groups);
  console.log("saveStatusPage:", r2.ok ? "ok" : r2.msg, "| group", g.name, "| before", before, "after", groups.reduce((a, x) => a + x.monitorList.length, 0));
  s.close(); process.exit(0);
})().catch((e) => { console.log("ERROR", String(e.message).slice(0, 160)); process.exit(1); });
