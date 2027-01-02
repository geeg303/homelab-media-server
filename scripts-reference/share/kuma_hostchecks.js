// INSIDE uptime-kuma: Dec 26 2026 coverage gaps from the homelab review. Idempotent. Never prints a secret.
// 1) Docker checks (clones of Recyclarr, "Background containers", ntfy attached) for the unmonitored containers:
//    ai-lab clickhouse/minio/redis/ollama/langfuse-worker (join Recyclarr's windows: the nightly backup stops ai-lab)
//    and shop-browser + shop-browser-cdp (planned-work window only; the backup does not stop that stack).
// 2) TCP port check of NUT upsd 192.0.2.242:3493 (clone of "Box SSH (port 22)", planned-work window).
// 3) Push checks fed by /usr/local/sbin/host-health-push (clones of "Disk space", planned-work window):
//    Hermes gateway (systemd), UPS on mains (NUT), Home Assistant VM (haos).
//    New tokens go to /app/data/.newpush (600) as "<short label>\t<token>"; the caller appends them to
//    /etc/media-server/host-health-push.conf and deletes the file. Labels are short words on purpose (repo secret scan).
// Every new monitor is appended to status page "box" in the group that holds its template.
const sqlite3 = require("@louislam/sqlite3");
const crypto = require("crypto");
const fs = require("fs");
const jwt = require("jsonwebtoken"); const { io } = require("socket.io-client");
const db = new sqlite3.Database("/app/data/kuma.db", sqlite3.OPEN_READONLY);
const q = (s, p = []) => new Promise((res, rej) => db.get(s, p, (e, r) => (e ? rej(e) : res(r))));
const qa = (s, p = []) => new Promise((res, rej) => db.all(s, p, (e, r) => (e ? rej(e) : res(r))));
const shake = (d) => crypto.createHash("shake256", { outputLength: 16 }).update(d).digest("hex");
const STRIP = ["id", "path", "pathName", "childrenIDs", "tags", "maintenance", "screenshot", "includeSensitiveData", "forceInactive", "active"];
const AILAB = "Stopped during the nightly config backup (ai-lab stack).";
const DOCKER = [
  ["AI lab: ClickHouse", "ailab-clickhouse", "ClickHouse for Langfuse traces (ai-lab). " + AILAB, true],
  ["AI lab: MinIO", "ailab-minio", "MinIO object store for Langfuse events/media (ai-lab). " + AILAB, true],
  ["AI lab: Redis", "ailab-redis", "Redis queue/cache for Langfuse (ai-lab). " + AILAB, true],
  ["AI lab: Ollama", "ailab-ollama", "Ollama box-CPU fallback models for LiteLLM (ai-lab). " + AILAB, true],
  ["AI lab: Langfuse worker", "langfuse-worker", "Langfuse background worker (ai-lab). " + AILAB, true],
  ["Shop browser", "shop-browser", "Chromium for the weekly coupon clipper (shop-browser stack, 127.0.0.1:3011).", false],
  ["Shop browser CDP relay", "shop-browser-cdp", "CDP relay sidecar the clipper attaches to (127.0.0.1:9222).", false],
];
const PORT = ["UPS NUT server (port 3493)", 3493, "NUT upsd TCP port on the box (upsc / WinNUT / HA NUT read the APC UPS through it)."];
const PUSH = [
  ["Hermes gateway (systemd)", "Hermes gw", "hermes-gateway.service is active (how user talks to the box). Pushed by host-health-push every 5 min."],
  ["UPS on mains (NUT)", "UPS mains", "upsc apc: down = on battery, replace-battery flag, or NUT unreachable. LB while on mains is shown in the message (weak battery), not as down. Pushed by host-health-push."],
  ["Home Assistant VM (haos)", "HA VM", "virsh domstate haos = running, plus whether the HA web UI on :80 answers. Pushed by host-health-push."],
];
(async () => {
  const raw = (await q("SELECT value FROM setting WHERE key = 'jwtSecret'")).value;
  let sec; try { sec = JSON.parse(raw); } catch { sec = raw; }
  const u = await q("SELECT username, password FROM user WHERE active = 1 ORDER BY id LIMIT 1");
  const notif = (await q("SELECT id FROM notification WHERE name = 'ntfy (box alerts)'")).id;
  const dh = (await q("SELECT id FROM docker_host WHERE docker_daemon = 'tcp://socket-proxy:2375'")).id;
  const idOf = async (n) => ((await q("SELECT id FROM monitor WHERE name = ?", [n])) || {}).id;
  const rec = await q("SELECT id, parent FROM monitor WHERE name = 'Recyclarr'");
  const ssh = await q("SELECT id, parent FROM monitor WHERE name = 'Box SSH (port 22)'");
  const disk = await q("SELECT id, parent FROM monitor WHERE name = 'Disk space'");
  const planned = (await q("SELECT id FROM maintenance WHERE title = 'Planned work (updates / reboot)'")).id;
  const recMw = (await qa("SELECT maintenance_id AS m FROM monitor_maintenance WHERE monitor_id = ?", [rec.id])).map((r) => r.m);
  const s = io("http://127.0.0.1:3001", { transports: ["websocket"], reconnection: false });
  const emit = (ev, ...a) => new Promise((res) => s.emit(ev, ...a, res));
  await new Promise((r) => s.on("connect", r));
  if (!(await emit("loginByToken", jwt.sign({ username: u.username, h: shake(u.password) }, sec))).ok) { console.log("LOGIN FAILED"); process.exit(1); }
  const placed = []; // [id, templateId, [maintenance ids]]
  const add = async (name, m, tplId, mws) => {
    const have = await idOf(name);
    if (have) { console.log("exists", name, have); placed.push([have, tplId, mws]); return null; }
    for (const k of STRIP) delete m[k];
    const r = await emit("add", m);
    console.log("add", name + ":", r.ok ? "ok id " + r.monitorID : r.msg); if (!r.ok) process.exit(1);
    placed.push([r.monitorID, tplId, mws]); return r.monitorID;
  };
  const recTpl = (await emit("getMonitor", rec.id)).monitor;
  for (const [name, ctr, desc, ai] of DOCKER)
    await add(name, { ...recTpl, name, docker_container: ctr, docker_host: dh, parent: rec.parent, description: desc,
      notificationIDList: { [notif]: true } }, rec.id, ai ? recMw : [planned]);
  const sshTpl = (await emit("getMonitor", ssh.id)).monitor;
  await add(PORT[0], { ...sshTpl, name: PORT[0], hostname: "192.0.2.242", port: PORT[1], parent: ssh.parent, description: PORT[2],
    notificationIDList: { [notif]: true } }, ssh.id, [planned]);
  const diskTpl = (await emit("getMonitor", disk.id)).monitor;
  const out = [];
  for (const [name, label, desc] of PUSH) {
    const t = crypto.randomBytes(24).toString("base64url").slice(0, 32);
    const id = await add(name, { ...diskTpl, name, pushToken: t, parent: disk.parent, description: desc,
      notificationIDList: { [notif]: true } }, disk.id, [planned]);
    if (id) out.push(label + "\t" + t);
  }
  if (out.length) fs.writeFileSync("/app/data/.newpush", out.join("\n") + "\n", { mode: 0o600 });
  console.log("new push labels:", out.map((l) => l.split("\t")[0]).join(", ") || "none");
  // maintenance windows
  const byMw = {};
  for (const [id, , mws] of placed) for (const mw of mws) (byMw[mw] = byMw[mw] || []).push(id);
  for (const [mw, ids] of Object.entries(byMw)) {
    const cur = await emit("getMonitorMaintenance", Number(mw));
    const list = (cur.monitors || []).map((x) => ({ id: x.id }));
    for (const id of ids) if (!list.some((x) => x.id === id)) list.push({ id });
    const r = await emit("addMonitorMaintenance", Number(mw), list);
    console.log("maintenance", mw, r.ok ? "ok (" + list.length + " monitors)" : r.msg);
  }
  // status page "box"
  const cur = await (await fetch("http://127.0.0.1:3001/api/status-page/box")).json();
  const cfgRes = await emit("getStatusPage", "box"); if (!cfgRes.ok) { console.log("getStatusPage failed"); process.exit(1); }
  const groups = cur.publicGroupList.map((g) => ({ id: g.id, name: g.name, monitorList: g.monitorList.map((m) => ({ id: m.id })) }));
  const before = groups.reduce((a, x) => a + x.monitorList.length, 0);
  for (const [id, tplId] of placed) {
    const g = groups.find((x) => x.monitorList.some((m) => m.id === tplId)) || groups[groups.length - 1];
    if (!g.monitorList.some((m) => m.id === id)) g.monitorList.push({ id });
  }
  const r2 = await emit("saveStatusPage", "box", cfgRes.config, cfgRes.config.icon || "/icon.svg", groups);
  console.log("saveStatusPage:", r2.ok ? "ok" : r2.msg, "| before", before, "after", groups.reduce((a, x) => a + x.monitorList.length, 0));
  s.close(); process.exit(0);
})().catch((e) => { console.log("ERROR", String(e.message).slice(0, 160)); process.exit(1); });
