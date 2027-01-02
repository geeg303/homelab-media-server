// INSIDE uptime-kuma: monitors for the ai-lab stack (LiteLLM lab, added Dec 17 2026).
// Docker checks for litellm, langfuse-web, ailab-openwebui, ailab-postgres (clones of Recyclarr: "Background containers",
// ntfy attached) + an HTTP check of LiteLLM's /health/liveliness (clone of Seerr). All join Recyclarr's maintenance
// window(s) because the nightly config backup stops the ai-lab stack. Appended to status page "box". Idempotent.
const sqlite3 = require("@louislam/sqlite3");
const crypto = require("crypto");
const jwt = require("jsonwebtoken"); const { io } = require("socket.io-client");
const db = new sqlite3.Database("/app/data/kuma.db", sqlite3.OPEN_READONLY);
const q = (s, p = []) => new Promise((res, rej) => db.get(s, p, (e, r) => (e ? rej(e) : res(r))));
const qa = (s, p = []) => new Promise((res, rej) => db.all(s, p, (e, r) => (e ? rej(e) : res(r))));
const shake = (d) => crypto.createHash("shake256", { outputLength: 16 }).update(d).digest("hex");
const STRIP = ["id", "path", "pathName", "childrenIDs", "tags", "maintenance", "screenshot", "includeSensitiveData", "forceInactive", "active"];
const DOCKER = [
  ["AI lab: LiteLLM", "litellm", "LiteLLM proxy (ai-lab stack, :4000): gateway practice lab. Stopped during the nightly config backup."],
  ["AI lab: Langfuse", "langfuse-web", "Langfuse web (ai-lab stack, :3033): LLM tracing. Stopped during the nightly config backup."],
  ["AI lab: Open WebUI", "ailab-openwebui", "Open WebUI (ai-lab stack, :8380): chat front end on its own LiteLLM key."],
  ["AI lab: Postgres", "ailab-postgres", "Postgres for LiteLLM keys/spend + Langfuse metadata (ai-lab stack)."],
];
const HTTP = ["AI lab: LiteLLM API health", "http://192.0.2.242:4000/health/liveliness", "LiteLLM liveliness endpoint (ai-lab stack)."];
(async () => {
  const raw = (await q("SELECT value FROM setting WHERE key = 'jwtSecret'")).value;
  let sec; try { sec = JSON.parse(raw); } catch { sec = raw; }
  const u = await q("SELECT username, password FROM user WHERE active = 1 ORDER BY id LIMIT 1");
  const notif = (await q("SELECT id FROM notification WHERE name = 'ntfy (box alerts)'")).id;
  const dh = (await q("SELECT id FROM docker_host WHERE docker_daemon = 'tcp://socket-proxy:2375'")).id;
  const rec = await q("SELECT id, parent FROM monitor WHERE name = 'Recyclarr'");
  const seerr = await q("SELECT id FROM monitor WHERE name = 'Seerr'");
  const s = io("http://127.0.0.1:3001", { transports: ["websocket"], reconnection: false });
  const emit = (ev, ...a) => new Promise((res) => s.emit(ev, ...a, res));
  await new Promise((r) => s.on("connect", r));
  if (!(await emit("loginByToken", jwt.sign({ username: u.username, h: shake(u.password) }, sec))).ok) { console.log("LOGIN FAILED"); process.exit(1); }
  const ids = [];
  const addOne = async (name, build) => {
    let id = (await q("SELECT id FROM monitor WHERE name = ?", [name]) || {}).id;
    if (id) { console.log("exists", name, id); ids.push(id); return; }
    const m = await build();
    for (const k of STRIP) delete m[k];
    const r = await emit("add", m);
    console.log("add", name + ":", r.ok ? "ok id " + r.monitorID : r.msg); if (!r.ok) process.exit(1);
    ids.push(r.monitorID);
  };
  const recTpl = (await emit("getMonitor", rec.id)).monitor;
  for (const [name, ctr, desc] of DOCKER)
    await addOne(name, async () => ({ ...recTpl, name, docker_container: ctr, docker_host: dh, parent: rec.parent, description: desc, notificationIDList: { [notif]: true } }));
  const seTpl = (await emit("getMonitor", seerr.id)).monitor;
  await addOne(HTTP[0], async () => ({ ...seTpl, name: HTTP[0], url: HTTP[1], parent: rec.parent, description: HTTP[2], notificationIDList: { [notif]: true } }));
  const mws = await qa("SELECT maintenance_id FROM monitor_maintenance WHERE monitor_id = ?", [rec.id]);
  for (const { maintenance_id: mid } of mws) {
    const cur = await emit("getMonitorMaintenance", mid);
    const list = (cur.monitors || []).map((x) => ({ id: x.id }));
    for (const id of ids) if (!list.some((x) => x.id === id)) list.push({ id });
    const r = await emit("addMonitorMaintenance", mid, list);
    console.log("maintenance", mid, r.ok ? "ok (" + list.length + " monitors)" : r.msg);
  }
  const cur = await (await fetch("http://127.0.0.1:3001/api/status-page/box")).json();
  const cfgRes = await emit("getStatusPage", "box"); if (!cfgRes.ok) { console.log("getStatusPage failed"); process.exit(1); }
  const groups = cur.publicGroupList.map((g) => ({ id: g.id, name: g.name, monitorList: g.monitorList.map((m) => ({ id: m.id })) }));
  const g = groups.find((x) => x.monitorList.some((m) => m.id === rec.id)) || groups[groups.length - 1];
  for (const id of ids) if (!g.monitorList.some((m) => m.id === id)) g.monitorList.push({ id });
  const before = cur.publicGroupList.reduce((a, x) => a + x.monitorList.length, 0);
  const r2 = await emit("saveStatusPage", "box", cfgRes.config, cfgRes.config.icon || "/icon.svg", groups);
  console.log("saveStatusPage:", r2.ok ? "ok" : r2.msg, "| group", g.name, "| before", before, "after", groups.reduce((a, x) => a + x.monitorList.length, 0));
  s.close(); process.exit(0);
})().catch((e) => { console.log("ERROR", String(e.message).slice(0, 160)); process.exit(1); });
