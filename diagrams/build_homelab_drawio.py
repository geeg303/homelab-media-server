#!/usr/bin/env python3
"""Generate diagrams/homelab.drawio (multi-page) from a hand-maintained model of the homelab.
Facts come from a read-only inventory of the box on 2026-12-23 (docker ps, virsh, lsblk, systemd, tailscale,
HA device registry, hermes cron list). Rebuild + export PNGs:  bash diagrams/export.sh
Layout rule: every arrow has pinned exit/entry points and only joins neighbours, so nothing crosses a box.
"""
import html, os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "homelab.drawio")

# ---------- palette (fill, stroke) ----------
C = {
    "net":   ("#dae8fc", "#6c8ebf"), "box":  ("#e1d5e7", "#9673a6"), "pc":   ("#f8cecc", "#b85450"),
    "power": ("#fff2cc", "#d6b656"), "ha":   ("#d5e8d4", "#82b366"), "media": ("#ffe6cc", "#d79b00"),
    "ai":    ("#e6d0de", "#996185"), "mon":  ("#f5f5f5", "#666666"), "cloud": ("#ffffff", "#6c8ebf"),
    "ts":    ("#d0f0ef", "#2f9e9a"), "store": ("#fde9d9", "#c0504d"), "dev":  ("#f0f6ff", "#7ea6e0"),
    "off":   ("#ffffff", "#999999"), "crypto": ("#e8f5e9", "#43a047"), "hermes": ("#ede7f6", "#5e35b1"),
    "bus":   ("#6c8ebf", "#4a6da7"),
}


class Page:
    def __init__(self, pid, name):
        self.pid, self.name, self.cells, self.n = pid, name, [], 0
        self.geo = {}

    def _id(self, hint):
        self.n += 1
        return f"{self.pid}-{hint}-{self.n}"

    def box(self, label, x, y, w, h, kind="mon", parent="1", shape="rounded=1", extra="", fs=11, cid=None, bold=False):
        f, s = C[kind]
        cid = cid or self._id("n")
        style = (f"{shape};whiteSpace=wrap;html=1;fillColor={f};strokeColor={s};fontSize={fs};"
                 f"arcSize=8;verticalAlign=middle;align=center;spacing=4;{'fontStyle=1;' if bold else ''}{extra}")
        self.cells.append(("v", cid, label, style, parent, (x, y, w, h)))
        self.geo[cid] = (x, y, w, h)
        return cid

    def group(self, title, x, y, w, h, kind="mon", parent="1", fs=13, extra="", cid=None):
        f, s = C[kind]
        cid = cid or self._id("g")
        style = (f"swimlane;html=1;whiteSpace=wrap;startSize=26;fillColor={f};strokeColor={s};fontSize={fs};"
                 f"fontStyle=1;rounded=1;arcSize=2;swimlaneFillColor=#ffffffcc;{extra}")
        self.cells.append(("v", cid, title, style, parent, (x, y, w, h)))
        self.geo[cid] = (x, y, w, h)
        return cid

    def text(self, label, x, y, w, h, parent="1", fs=11, align="left", extra=""):
        cid = self._id("t")
        style = f"text;html=1;whiteSpace=wrap;align={align};verticalAlign=top;fontSize={fs};spacing=2;{extra}"
        self.cells.append(("v", cid, label, style, parent, (x, y, w, h)))
        return cid

    def fy(self, cid, y):
        """fraction of a top-level cell's height at absolute y (for pinning ports)."""
        _, gy, _, gh = self.geo[cid]
        return round((y - gy) / gh, 4)

    def fx(self, cid, x):
        gx, _, gw, _ = self.geo[cid]
        return round((x - gx) / gw, 4)

    def edge(self, src, dst, label="", color="#555555", dashed=False, width=1.5, arrows="end", extra="",
             ex=None, en=None, straight=False):
        cid = self._id("e")
        start = "startArrow=classic;startFill=1;" if arrows == "both" else "startArrow=none;"
        end = "endArrow=none;" if arrows == "none" else "endArrow=classic;"
        pins = ""
        if ex:
            pins += f"exitX={ex[0]};exitY={ex[1]};exitDx=0;exitDy=0;exitPerimeter=0;"
        if en:
            pins += f"entryX={en[0]};entryY={en[1]};entryDx=0;entryDy=0;entryPerimeter=0;"
        route = "edgeStyle=none;" if straight else "edgeStyle=orthogonalEdgeStyle;"
        style = (f"{route}rounded=1;html=1;strokeColor={color};strokeWidth={width};fontSize=10;"
                 f"labelBackgroundColor=#ffffff;labelBorderColor=none;{start}{end}{'dashed=1;' if dashed else ''}{pins}{extra}")
        self.cells.append(("e", cid, label, style, src, dst))
        return cid

    def xml(self):
        out = [f'<diagram id="{self.pid}" name="{html.escape(self.name)}"><mxGraphModel dx="1600" dy="1000" grid="1" '
               'gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" '
               'pageWidth="1900" pageHeight="1300" math="0" shadow="0"><root><mxCell id="0"/><mxCell id="1" parent="0"/>']
        for c in self.cells:
            if c[0] == "v":
                _, cid, label, style, parent, (x, y, w, h) = c
                out.append(f'<mxCell id="{cid}" value="{html.escape(label, quote=True)}" style="{html.escape(style, quote=True)}" '
                           f'vertex="1" parent="{parent}"><mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')
            else:
                _, cid, label, style, src, dst = c
                out.append(f'<mxCell id="{cid}" value="{html.escape(label, quote=True)}" style="{html.escape(style, quote=True)}" '
                           f'edge="1" parent="1" source="{src}" target="{dst}"><mxGeometry relative="1" as="geometry"/></mxCell>')
        out.append("</root></mxGraphModel></diagram>")
        return "".join(out)


def title(p, t, sub):
    p.text(f"<b style='font-size:22px'>{t}</b><br><span style='color:#555'>{sub}</span>", 20, 10, 1600, 60, fs=12)


def legend(p, x, y, items, cols=1):
    rows = (len(items) + cols - 1) // cols
    g = p.group("Legend", x, y, 20 + 220 * cols, 34 + 24 * rows, "mon", fs=11)
    for i, (k, lab) in enumerate(items):
        p.box(lab, 10 + (i // rows) * 220, 32 + 24 * (i % rows), 210, 20, k, parent=g, fs=10,
              extra="dashed=1;" if k == "off" else "")
    return g


def small(t):
    return f"<span style='font-size:9px'>{t}</span>"


pages = []

# =====================================================================================================
# Page 1: Overview. Router feeds a LAN "bus"; every device hangs straight down from it.
# =====================================================================================================
p = Page("ov", "1 Overview"); pages.append(p)
title(p, "user's homelab: overview",
      "Network, devices, power and remote access · inventory 2026-12-23 · solid = cable/USB · dashed = Wi-Fi or logical")

inet = p.box("<b>Internet</b><br>Google Fiber<br>" + small("~470 / 5 Mbit/s"), 790, 70, 200, 80, "cloud", shape="ellipse;shape=cloud")
uups = p.box("<b>UniFi UPS</b><br>" + small("powers router + modem<br>internet stays up in a power cut"), 470, 182, 220, 66, "power")
udr = p.box("<b>UniFi Dream Router 7</b> \"Home Gateway\"<br>" + small("192.0.2.1 · gateway, firewall, DHCP, DNS, Wi-Fi 7<br>"
            "2.4 GHz + 5 GHz Wi-Fi · ~42 Wi-Fi clients"), 740, 175, 300, 80, "net")
cloud = p.group("Cloud services (over HTTPS)", 1180, 70, 690, 150, "cloud")
for i, (t, d) in enumerate([("Discord", "Hermes chat, alerts,<br>project channels"), ("Anthropic", "Claude: Hermes brain<br>+ LiteLLM claude-*"),
                            ("GitHub", "example-owner repos,<br>CI, config sync"), ("ntfy.sh", "phone push<br>alerts"),
                            ("Notion · Google", "tracker DB,<br>Gmail, Calendar")]):
    p.box(f"<b>{t}</b><br>{small(d)}", 10 + i * 135, 40, 127, 90, "cloud", parent=cloud, fs=10)
p.edge(inet, udr, "WAN", width=2.5, ex=(0.5, 0.9), en=(0.5, 0))
p.edge(uups, udr, "power", color="#d6b656", width=2, ex=(1, 0.5), en=(0, p.fy(udr, 215)))
p.edge(inet, cloud, "HTTPS", color="#6c8ebf", dashed=True, ex=(0.95, 0.5), en=(0, p.fy(cloud, 110)))

BUS_Y = 300
bus = p.box("<b>Home LAN 192.0.2.0/24</b> · Wi-Fi + wired (UniFi)", 20, BUS_Y, 1850, 26, "bus", fs=12, extra="fontColor=#ffffff;")
p.edge(udr, bus, "", width=3, color="#4a6da7", ex=(0.5, 1), en=(p.fx(bus, 890), 0))


def drop(cid, label="Wi-Fi", dashed=True, at=0.5):
    """vertical link from a device's top straight up to the LAN bus."""
    x, y, w, h = p.geo[cid]
    cx = x + w * at
    p.edge(cid, bus, label, dashed=dashed, color="#4a6da7", width=1.5, ex=(at, 0), en=(p.fx(bus, cx), 1))


ROW = 390
pc = p.box("<b>Gaming PC</b> · Windows 11<br>" + small("AMD RX 9070 XT 16 GB<br>192.0.2.50 (DHCP reservation)<br>"
           "Ollama :11434 ← box LLM calls only<br>not on Tailscale"), 20, ROW, 220, 110, "pc")
box = p.box("<b>THE BOX</b> · Dell OptiPlex Micro Plus 7020<br>" + small(
            "i5-14500 (14C/20T) · 32 GB DDR5 · UHD 770 Quick Sync<br>Ubuntu 26.04 · <b>192.0.2.242</b> · TS 100.64.0.11<br>"
            "44 containers · 2 VMs · 66 TB pool · Hermes agent<br>LAN over Wi-Fi (Intel AX211); GbE port unused"),
            300, ROW, 340, 120, "box")
vms = p.group("VMs on the box (KVM)", 690, ROW, 270, 172, "ha", fs=11)
haos = p.box("<b>Home Assistant OS</b> · 192.0.2.150<br>" + small("2 vCPU / 4 GB · own Wi-Fi: Netgear A8000<br>(USB passthrough)"),
             10, 32, 250, 70, "ha", parent=vms, fs=10)
p.box("<b>NetScaler lab</b> (shut off)<br>" + small("NAT 198.51.100.0/24 (virbr0)"), 10, 110, 250, 52, "off", parent=vms, fs=10, extra="dashed=1;")
lap = p.box("<b>Laptop</b> \"cachmeoutsidehowboutdat\"<br>" + small("Dell Latitude 5420 · CachyOS<br>192.0.2.7 · TS 100.64.0.12<br>"
            "SSH hermes@ (keys, box only)"), 1000, ROW, 220, 96, "dev")
flex = p.box("<b>UniFi USW Flex Mini</b><br>" + small("192.0.2.95 · 1 GbE switch<br>watched by Kuma + HA"), 1260, ROW, 190, 70, "net")
phone = p.box("<b>Phones</b><br>" + small("OnePlus 15: HA app, ntfy,<br>Tailscale 100.64.0.13<br>+ family iPhones (HA app)"),
              1490, ROW, 180, 90, "dev")
other = p.box("<b>Other clients</b><br>" + small("Ring, Peloton, PlayStation,<br>iPads, Macs …"), 1700, ROW, 170, 80, "dev")
p.edge(pc, bus, "LAN", dashed=False, color="#4a6da7", ex=(0.5, 0), en=(p.fx(bus, 135), 1))
drop(box, "Wi-Fi")
drop(vms, "Wi-Fi (A8000)")
drop(lap, "Wi-Fi 5 GHz")
drop(flex, "1 GbE", dashed=False)
drop(phone)
drop(other)
p.edge(box, vms, "libvirt", color="#82b366", width=2, ex=(1, 0.5), en=(0, p.fy(vms, ROW + 60)))
p.edge(box, pc, "LLM", color="#996185", dashed=True, ex=(0, 0.8), en=(1, p.fy(pc, ROW + 96)))

# Row 2: power under PC + box, storage under the box's right side, tailnet + home devices on the right
R2 = 600
pz = p.group("Desk power: APC Back-UPS NS 1500M2 (900 W)", 20, R2, 560, 250, "power")
apc = p.box("<b>APC Back-UPS NS 1500M2</b><br>" + small("battery made 2020-08 → replace soon<br>~10 min at 24% load · ~1.5 min at 63%<br>"
            "quick self-test passed 2026-12-23"), 10, 36, 260, 90, "power", parent=pz, fs=11)
p.box("<b>NUT on the box</b> " + small("(USB 051d:0002)<br>driver → upsd :3493 (LAN read-only)<br>upsmon → <i>box-shutdown</i> at charge &lt;35% or &lt;7 min<br>"
      "stops HA first, then powers off; killpower = auto restart"), 285, 36, 265, 90, "power", parent=pz, fs=11)
p.box("<b>Alerts</b> " + small("cron <i>UPS watch</i> every 1 min → #hermes + ntfy<br>on battery · power back · low · replace battery<br>"
      "HA: NUT sensors, Origami Outage tile"), 10, 136, 260, 100, "power", parent=pz, fs=11)
p.box("<b>To do</b><br>" + small("WinNUT client on the gaming PC<br>BIOS AC Recovery = Show 53 On (box)<br>replacement battery (APCRBC124?)"),
      285, 136, 265, 100, "off", parent=pz, fs=11, extra="dashed=1;")
apc_abs = (20 + 10, R2 + 36, 260, 90)
p.edge(pz, pc, "outlet", color="#d6b656", width=2.5, ex=(p.fx(pz, 135), 0), en=(0.5, 1))
p.edge(pz, box, "outlet + USB data", color="#d6b656", width=2.5, ex=(p.fx(pz, 470), 0), en=(p.fx(box, 470), 1))

stor = p.box("<b>Storage</b> (2× JMicron JMS567 USB 3 enclosures)<br>" + small(
             "9 × 8 TB data disks → mergerfs <b>/data</b> 66 TB (17 TB used)<br>1 × 8 TB WD <b>/mnt/backup</b><br>"
             "internal: 2 × Crucial P3 500 GB NVMe ( / and /scratch )"), 620, R2 + 30, 340, 96, "store")
p.edge(box, stor, "USB 3 × 2", color="#c0504d", width=2, ex=(0.95, 1), en=(p.fx(stor, 620 + 0.05 * 340 + 0), 0))

ts = p.group("Tailscale tailnet: remote access, no open ports", 1000, R2, 400, 170, "ts", fs=12)
p.box("<b>box</b> 100.64.0.11 " + small("(subnet of services)"), 10, 34, 380, 30, "ts", parent=ts, fs=10)
p.box("<b>laptop</b> 100.64.0.12 " + small("(--accept-dns=false)"), 10, 70, 380, 30, "ts", parent=ts, fs=10)
p.box("<b>oneplus-15</b> 100.64.0.13 " + small("(phone)"), 10, 106, 380, 30, "ts", parent=ts, fs=10)
p.text(small("WireGuard overlay on top of the LAN/internet · gaming PC not joined"), 10, 140, 380, 20, parent=ts)

hd = p.group("Home devices (on Wi-Fi, controlled by Home Assistant)", 1440, R2, 430, 330, "ha", fs=12)
devs = [("Philips Hue Bridge", "19 devices: Play bars, gradient<br>strip, color + white lamps"),
        ("Sonos × 5", "Five · Beam · Ray<br>Move · Roam"),
        ("TVs / displays", "Hisense 4K × 2<br>LG 39GX90SA monitor"),
        ("Fire TV Stick 4K", "192.0.2.46 · ADB<br>Plex + Halcyon"),
        ("Google Nest Hub Max", "bathroom display"),
        ("Hue Sync Box", "TV light sync"),
        ("Elgato Ring Light", "HA elgato"),
        ("ecobee", "thermostats (HA planned)")]
for i, (t, d) in enumerate(devs):
    col, row = i % 2, i // 2
    p.box(f"<b>{t}</b><br>{small(d)}", 10 + col * 208, 34 + row * 72, 200, 64, "dev", parent=hd, fs=10)

legend(p, 20, 880, [("box", "the box (host)"), ("ha", "Home Assistant / VMs"), ("pc", "gaming PC"), ("power", "power / UPS"),
                    ("net", "network gear"), ("store", "storage"), ("ts", "Tailscale"), ("off", "off / planned / to-do")], cols=2)
p.text("<b>Pages</b><br>1 Overview · 2 The box (inside) · 3 Media pipeline<br>4 AI lab + Hermes · 5 Monitoring + power · 6 Home Assistant",
       500, 890, 480, 60, fs=12)

# =====================================================================================================
# Page 2: Inside the box (no arrows: it's an inventory)
# =====================================================================================================
p = Page("box", "2 The box"); pages.append(p)
title(p, "The box (192.0.2.242): inside", "Docker stacks under /opt/media/stacks (managed in Dockge), host services, VMs and storage · :ports are host ports")

hw = p.group("Hardware + OS", 20, 80, 330, 250, "box")
p.text("• Dell OptiPlex Micro Plus 7020, BIOS 1.31<br>• Intel i5-14500, 14 cores / 20 threads<br>• 32 GB DDR5 (2 × 16 GB, no free slot)<br>"
       "• Intel UHD 770 → Quick Sync for Tdarr + Plex<br>• Wi-Fi AX211 (in use) · I219-LM GbE (unused)<br>• Ubuntu 26.04, kernel 7.0<br>"
       "&nbsp;&nbsp;(reboot pending → 7.0.0-56, Sun 03:30)<br>• sshd keys only · Tailscale · ufw inactive<br>• NVMe0 / (295 G) · NVMe1 /scratch (458 G)",
       10, 32, 310, 210, parent=hw, fs=11)

host = p.group("Host services (systemd)", 20, 345, 330, 330, "box")
for i, (t, d) in enumerate([("hermes-gateway", "Hermes agent ↔ Discord (this bot)"), ("docker + containerd", "44 containers, 12 stacks"),
                            ("libvirtd", "VMs haos, netscaler-lab"), ("nut-driver / server / monitor", "APC UPS, :3493"),
                            ("tailscaled", "tailnet node 'box'"), ("usb-watchdog", "re-attaches USB enclosures"),
                            ("chrony", "time sync")]):
    p.box(f"<b>{t}</b> · {small(d)}", 10, 34 + i * 40, 310, 34, "box", parent=host, fs=10)

stacks = [
    ("plex", "Plex / viewing", "media", [("plex", "host net :32400 · QSV"), ("seerr", ":5055 requests"), ("tautulli", ":8181 stats"),
                                        ("maintainerr", ":6246 cleanup rules"), ("kometa", "collections / overlays")]),
    ("core", "Arr stack (network 'media')", "media", [("sonarr", ":8989 TV"), ("radarr", ":7878 movies"), ("prowlarr", ":9696 indexers"),
                                                     ("sabnzbd", ":8080 Usenet"), ("bazarr", ":6767 subtitles"), ("recyclarr", "TRaSH profiles")]),
    ("ai-lab", "AI lab (LiteLLM prep)", "ai", [("litellm", ":4000 gateway"), ("langfuse-web", ":3033 traces"), ("langfuse-worker", "trace ingest"),
                                               ("ailab-openwebui", ":8380 chat"), ("ailab-ollama", "CPU models"), ("ailab-postgres", "keys, spend"),
                                               ("ailab-redis", "cache"), ("ailab-clickhouse", "trace store"), ("ailab-minio", "S3 for Langfuse")]),
    ("ops", "Ops / dashboards", "mon", [("homepage", ":3000 retro view"), ("homepage-pro", ":3010 pro view"), ("uptime-kuma", ":3001 85 monitors"),
                                        ("wud", ":3002 image updates"), ("diun", "update notices"), ("filebrowser", ":8099 files"),
                                        ("socket-proxy", "Docker API, read-only"), ("status", "status feed")]),
    ("crypto", "Crypto bots (simulated $)", "crypto", [("crypto-futures", ":8050 dashboard"), ("crypto-trend", "BTC trend"),
                                                       ("crypto-pair", "ETH/BTC pair"), ("crypto-alt", "alt breakout")]),
    ("tdarr", "Tdarr (HEVC on QSV)", "media", [("tdarr", ":C357-010E server"), ("tdarr-node", "QSV worker")]),
    ("halcyon", "Halcyon live TV", "media", [("halcyon", "host net · Fire TV app")]),
    ("hindsight", "Hindsight memory", "ai", [("hindsight", "127.0.0.1:8888 / 9999")]),
    ("beszel", "Beszel", "mon", [("beszel", ":8090 hub"), ("beszel-agent", "host net, Intel GPU")]),
    ("glances", "Glances", "mon", [("glances", "host net :61208"), ("glances-socket-proxy", "127.0.0.1:2376")]),
    ("shop-browser", "Shop browser", "mon", [("shop-browser", "Chromium 127.0.0.1:3011"), ("shop-browser-cdp", "CDP :9222 (local)")]),
    ("fgc", "Free games", "mon", [("free-games-claimer", ":7080 noVNC")]),
    ("dockge", "Dockge", "mon", [("dockge", ":5001 stack manager")]),
]
dk = p.group("Docker: 12 compose stacks + Dockge · /opt/media/stacks", 370, 80, 1500, 470, "box")
cols, colw = 5, 290
y_by_col = [34] * cols
for name, label, kind, ctrs in stacks:
    col = y_by_col.index(min(y_by_col))
    h = 32 + 30 * len(ctrs)
    g = p.group(f"{label} <span style='font-weight:normal;font-size:10px'>[{name}]</span>", 10 + col * (colw + 6), y_by_col[col], colw, h, kind, parent=dk, fs=11)
    for i, (c, d) in enumerate(ctrs):
        p.box(f"<b>{c}</b> {small(d)}", 6, 28 + i * 30, colw - 12, 26, kind, parent=g, fs=10)
    y_by_col[col] += h + 10

vms = p.group("VMs (libvirt / KVM)", 370, 565, 560, 150, "ha")
p.box("<b>haos</b> · Home Assistant OS · running<br>" + small("2 vCPU, 4 GB · 192.0.2.150<br>USB passthrough: Netgear A8000 Wi-Fi (MT7921AU)<br>"
      "no ACPI / guest agent → clean stop via HA API"), 10, 34, 290, 106, "ha", parent=vms, fs=11)
p.box("<b>netscaler-lab</b> · shut off<br>" + small("2 vCPU, 4 GB · NetScaler VPX 14.1<br>virbr0 NAT 198.51.100.0/24 (study lab)"),
      310, 34, 240, 106, "off", parent=vms, fs=11, extra="dashed=1;")
st = p.group("Storage", 950, 565, 920, 150, "store")
p.box("<b>/data</b> · mergerfs (mfs create, 100 G min free) · 66 TB, 17 TB used<br>" + small(
      "enclosure A: 5 × Seagate (2 IronWolf CMR, 3 BarraCuda SMR) = disk1, 2, 7, 8, 9<br>enclosure B: 5 × WD80EMAZ = disk3-6 + the backup disk · all ext4 · no parity"),
      10, 34, 460, 106, "store", parent=st, fs=11)
p.box("<b>/mnt/backup</b> 8 TB WD (375 G used) · <b>/scratch</b> NVMe<br>" + small(
      "daily backup-to-wd: config backups + /data/review<br>(phone backups, photos, music) · not the media library<br>/scratch = Tdarr cache, SAB incomplete, temp files"),
      480, 34, 430, 106, "store", parent=st, fs=11)
nets = p.group("Docker networks", 20, 690, 330, 150, "mon", fs=12)
p.text("• <b>media</b>: arr stack ↔ Plex, Tdarr<br>• <b>ai-lab_default</b>, <b>hindsight_default</b><br>• <b>crypto_default</b><br>"
       "• one <i>_default</i> each: beszel, glances,<br>&nbsp;&nbsp;fgc, dockge, shop&#8209;browser<br>• <b>host</b>: plex, halcyon, glances, beszel-agent",
       10, 30, 310, 115, parent=nets, fs=11)

# =====================================================================================================
# Page 3: Media pipeline, laid out as left-to-right lanes
# =====================================================================================================
p = Page("media", "3 Media pipeline"); pages.append(p)
title(p, "Media pipeline", "Request → find → download → import → shrink → watch · everything on the box, files in /data")
users = p.box("<b>You + family / friends</b><br>" + small("ask for a show or movie"), 20, 200, 190, 60, "dev")
seerr = p.box("<b>Seerr</b> :5055<br>" + small("request page"), 260, 200, 160, 60, "media")
prow = p.box("<b>Prowlarr</b> :9696<br>" + small("manages indexers, syncs them<br>into Sonarr + Radarr"), 480, 80, 200, 60, "media")
son = p.box("<b>Sonarr</b> :8989<br>" + small("TV · no recycle bin!"), 480, 150, 200, 56, "media")
rad = p.box("<b>Radarr</b> :7878<br>" + small("movies"), 480, 254, 200, 56, "media")
rec = p.box("<b>Recyclarr</b><br>" + small("TRaSH quality profiles"), 480, 360, 200, 50, "media")
baz = p.box("<b>Bazarr</b> :6767<br>" + small("reads Sonarr/Radarr, writes<br>subtitle files next to the media"), 230, 360, 200, 64, "media")
usen = p.box("<b>Usenet indexers + providers</b><br>" + small("(internet)"), 760, 80, 230, 60, "cloud")
sab = p.box("<b>SABnzbd</b> :8080<br>" + small("Usenet downloader<br>→ /data/downloads/complete"), 760, 200, 230, 64, "media")
data = p.box("<b>/data</b> (mergerfs, 9 disks)<br>" + small("Sonarr/Radarr move finished downloads<br>into the TV / Movies library and rename"),
             1060, 196, 250, 72, "store")
tdarr = p.box("<b>Tdarr</b> server :8265 + node<br>" + small("re-encodes to HEVC on Intel QSV<br>cache /scratch · 11,943 files done<br>~11.8 TB saved"),
              1400, 186, 250, 92, "media")
plex = p.box("<b>Plex Media Server</b><br>" + small("host net :32400 · Plex Pass<br>QSV hardware transcoding"), 1060, 380, 250, 76, "media")
kom = p.box("<b>Kometa</b> " + small("collections + overlays"), 1400, 350, 250, 40, "media")
mnt = p.box("<b>Maintainerr</b> :6246 " + small("cleanup rules"), 1400, 400, 250, 40, "media")
tau = p.box("<b>Tautulli</b> :8181 " + small("stats → Plex weekly digest"), 1400, 450, 250, 40, "media")
hal = p.box("<b>Halcyon</b> (host net)<br>" + small("live TV / IPTV app on the Fire TV"), 700, 560, 220, 60, "media")
watch = p.group("Watch on", 960, 530, 700, 110, "dev")
for i, (t, d) in enumerate([("Fire TV Stick 4K", "Plex + Halcyon"), ("Hisense 4K TVs", "Plex / Cast"), ("LG monitor", "webOS Plex"),
                            ("Phones / iPads", "Plex app"), ("Friends", "Plex sharing")]):
    p.box(f"<b>{t}</b><br>{small(d)}", 10 + i * 137, 36, 130, 60, "dev", parent=watch, fs=10)

p.edge(users, seerr, "request", ex=(1, 0.5), en=(0, 0.5))
p.edge(seerr, son, "", ex=(1, 0.3), en=(0, 0.5))
p.edge(seerr, rad, "", ex=(1, 0.7), en=(0, 0.5))
p.edge(prow, son, "indexers", dashed=True, ex=(0.5, 1), en=(0.5, 0))
p.edge(prow, usen, "API", dashed=True, ex=(1, 0.5), en=(0, 0.5))
p.edge(son, sab, "NZB", ex=(1, 0.5), en=(0, 0.3))
p.edge(rad, sab, "NZB", ex=(1, 0.5), en=(0, 0.7))
p.edge(rec, rad, "profiles", dashed=True, ex=(0.5, 0), en=(0.5, 1))
p.edge(sab, usen, "download", dashed=True, ex=(0.5, 0), en=(0.5, 1))
p.edge(sab, data, "complete", ex=(1, 0.5), en=(0, 0.5), color="#c0504d")
p.edge(data, tdarr, "scan + replace", ex=(1, 0.5), en=(0, 0.5), arrows="both", color="#c0504d")
p.edge(data, plex, "library", ex=(0.5, 1), en=(0.5, 0), color="#c0504d", width=2)
for c in (kom, mnt, tau):
    y = p.geo[c][1] + 20
    p.edge(c, plex, "", dashed=True, ex=(0, 0.5), en=(1, p.fy(plex, y)))
p.edge(plex, watch, "stream", width=2.5, ex=(0.5, 1), en=(p.fx(watch, 1185), 0))
p.edge(hal, watch, "live TV", dashed=True, ex=(1, 0.5), en=(0, p.fy(watch, 590)))
p.text("<b>House rules</b><br>• Tdarr: triage from job reports first; the Plex library is read-only for Tdarr<br>"
       "• Sonarr has no recycle bin: ask before deleting or re-downloading<br>• tdarr-status / tdarr-swap timers feed Homepage + Kuma<br>"
       "• WUD + DIUN watch images; box-maintenance applies updates Sun 03:30", 20, 470, 640, 100, fs=11)

# =====================================================================================================
# Page 4: AI lab + Hermes
# =====================================================================================================
p = Page("ai", "4 AI lab + Hermes"); pages.append(p)
title(p, "AI: Hermes agent, memory and the LiteLLM lab", "Who calls which model · gaming PC = GPU when it's on · box CPU = fallback")
disc = p.box("<b>Discord</b> · user's server<br>" + small("#hermes, project channels,<br>#briefings, #ai-digest, #price-watch …"), 20, 75, 250, 66, "cloud")
herm = p.group("Hermes agent (hermes-gateway.service · ~/.hermes)", 330, 80, 560, 370, "hermes")
p.box("<b>Profiles</b> " + small("default · games (#alexa-ridge, #echoes-of-ember) · trading (#crypto-bots, #options-bot) · home (meals, workouts, coupons)"),
      10, 36, 540, 46, "hermes", parent=herm, fs=10)
p.box("<b>Skills + memory</b> " + small("skills library · MEMORY / USER notes · Hindsight long-term memory · chat history search"),
      10, 88, 540, 40, "hermes", parent=herm, fs=10)
p.box("<b>Tools</b> " + small("terminal on the box · browser · SSH to the laptop · HA REST/WebSocket · Notion, GitHub, Google Workspace · Discord admin · vault"),
      10, 134, 540, 46, "hermes", parent=herm, fs=10)
p.box("<b>Scheduled jobs (~29)</b><br>" + small(
      "<b>Agent:</b> Morning brief · Friday weekly review · Security watch · Container update review · Hermes self-check · Email chores · "
      "Plex weekly digest · Crypto daily report · AI digest · weekly crypto update · meal / workout / coupon plans<br>"
      "<b>Script:</b> UPS watch 1m · Box watchdog 15m · Bluey car watch 10m · Claude login watch 30m · Crypto bot alerts 30m · "
      "AI digest collector 2h · RAM + Jackery price watches · bug-bounty watch · Alexa Ridge + Echoes nightly checks<br>"
      "<b>Paused:</b> NetScaler + Nutanix study coaches, NetScaler bulletin watch"), 10, 186, 540, 174, "hermes", parent=herm, fs=10,
      extra="align=left;spacingLeft=8;")
anth = p.box("<b>Anthropic</b><br>" + small("Claude Opus = Hermes's brain<br>(OAuth login, watched every 30 min)"), 950, 75, 240, 66, "cloud")
p.edge(disc, herm, "chat", arrows="both", width=2, ex=(1, 0.5), en=(0, p.fy(herm, 108)))
p.edge(herm, anth, "LLM", width=2, color="#5e35b1", ex=(1, p.fy(herm, 108)), en=(0, 0.5))

hind = p.box("<b>Hindsight</b> 127.0.0.1:8888<br>" + small("fact extraction + recall<br>model: memory-llm"), 330, 500, 220, 70, "ai")
p.edge(herm, hind, "retain / recall", arrows="both", ex=(p.fx(herm, 440), 1), en=(0.5, 0))

lab = p.group("AI lab stack [ai-lab] · AI Infrastructure & Automations Engineer prep", 600, 470, 760, 330, "ai")
lite = p.box("<b>LiteLLM gateway</b> :4000<br>" + small("virtual keys per team, budgets, fallbacks<br>Postgres = keys/spend · Redis = cache"), 20, 40, 270, 80, "ai", parent=lab)
bol = p.box("<b>ailab-ollama</b> (box CPU)<br>" + small("box-qwen-4b (Qwen3.5 4B)<br>local-qwen 1.5B · local-llama 1B"), 340, 40, 240, 80, "ai", parent=lab)
owu = p.box("<b>Open WebUI</b> :8380<br>" + small("chat page that uses LiteLLM"), 20, 160, 270, 56, "ai", parent=lab)
lf = p.box("<b>Langfuse</b> :3033<br>" + small("LiteLLM sends a trace of every call<br>ClickHouse + MinIO + worker"), 20, 246, 270, 70, "ai", parent=lab)
mods = p.box("<b>Gateway models</b><br>" + small(
             "<b>memory-llm</b> → PC gemma4:12b, fallback box-qwen-4b<br>&nbsp;&nbsp;(think off, 32k context, 300 s cooldown)<br>"
             "<b>PC, manual only:</b> gaming-pc-gemma · pc-qwen-9b · pc-gpt-oss-20b · pc-qwen-27b-iq4<br>"
             "<b>Anthropic API:</b> claude-haiku-5 · claude-sonnet · claude-opus · claude-fable"),
             340, 150, 400, 166, "ai", parent=lab, fs=11, extra="align=left;spacingLeft=8;")
# absolute positions of children (lab at 600,470)
p.geo[lite] = (620, 510, 270, 80); p.geo[bol] = (940, 510, 240, 80); p.geo[owu] = (620, 630, 270, 56); p.geo[mods] = (940, 620, 400, 166)
p.edge(hind, lite, "", width=2, color="#996185", ex=(1, 0.5), en=(0, p.fy(lite, 535)))
p.edge(lite, bol, "fallback", ex=(1, 0.5), en=(0, 0.5))
p.edge(owu, lite, "", ex=(0.5, 0), en=(0.5, 1))
gpc = p.box("<b>Gaming PC</b> 192.0.2.50<br>" + small("Ollama 0.40 :11434 · RX 9070 XT<br>gemma4:12b · qwen3.5:9b-q8 · gpt-oss:20b · Qwen 27B<br>"
            "firewall: only 192.0.2.242"), 1470, 620, 300, 90, "pc")
ant2 = p.box("<b>Anthropic API</b><br>" + small("claude-* models (paid per token)"), 1470, 740, 300, 56, "cloud")
p.edge(mods, gpc, "primary (PC on)", width=2, color="#b85450", ex=(1, p.fy(mods, 665)), en=(0, 0.5))
p.edge(mods, ant2, "paid", dashed=True, ex=(1, p.fy(mods, 768)), en=(0, 0.5))
p.text("<b>Projects Hermes runs</b><br>• Crypto bots: 4 simulated bots + dashboard :8050 (Binance blocked → local simulator)<br>"
       "• Options bot: Alpaca paper trading only, parked after phase 2<br>• Games: Alexa Ridge (public repo) · Echoes of Ember (pygame, CI)<br>"
       "• litellm-lab repo: exercises 1-12, interview notes", 20, 600, 300, 170, fs=11)

# =====================================================================================================
# Page 5: Monitoring, power, maintenance
# =====================================================================================================
p = Page("mon", "5 Monitoring + power"); pages.append(p)
title(p, "Monitoring, alerts, backups and power", "What watches what, and where the alerts go")
src = p.group("Data sources on the box", 20, 80, 380, 470, "box")
for i, t in enumerate(["Docker API via socket-proxy (read-only)", "Glances (host net): CPU, RAM, temps, disks", "Beszel agent: Intel GPU, temps",
                       "SMART + drive presence (10 drives)", "systemd units + timers", "NUT upsd :3493 (UPS)", "Tdarr / Plex / arr APIs",
                       "UniFi: router, switch, clients", "Tailscale status"]):
    p.box(t, 10, 36 + i * 46, 360, 38, "box", parent=src, fs=11)
tools = [("<b>Uptime Kuma</b> :3001<br>" + small("85 monitors (HTTP, ping, push) · maintenance windows<br>sends its own down/up alerts to ntfy"), 90, 76, "mon"),
         ("<b>Homepage</b> :3000 retro · :3010 pro<br>" + small("a tile for every service, incl. the UPS"), 186, 64, "mon"),
         ("<b>Beszel</b> :8090<br>" + small("host history graphs"), 270, 56, "mon"),
         ("<b>WUD</b> :3002 + <b>DIUN</b><br>" + small("container image updates (21 pending)"), 346, 56, "mon"),
         ("<b>Home Assistant</b><br>" + small("Origami dashboard: server pop-up, UPS section,<br>red Outage tile · Kuma, Glances, NUT, UniFi"), 422, 76, "ha")]
for lab_, y, h, k in tools:
    c = p.box(lab_, 470, y, 300, h, k)
    p.edge(src, c, "", color="#9673a6", ex=(1, p.fy(src, y + h / 2)), en=(0, 0.5))
herm = p.box("<b>Hermes crons</b><br>" + small("Box watchdog 15 m · UPS watch 1 m<br>Security watch · Container update review<br>"
             "Claude login watch · read the same sources"), 860, 90, 270, 86, "hermes")
dis = p.box("<b>Discord</b><br>" + small("#hermes + project channels"), 1200, 98, 210, 56, "cloud")
ntfy = p.box("<b>ntfy</b><br>" + small("urgent: on battery, service down"), 1200, 190, 210, 56, "cloud")
phone = p.box("<b>OnePlus 15</b><br>" + small("ntfy · HA app · Tailscale"), 1480, 190, 200, 56, "dev")
p.edge(herm, dis, "reports", width=2, ex=(1, p.fy(herm, 126)), en=(0, 0.5))
p.edge(herm, ntfy, "urgent", width=2, color="#b85450", ex=(1, 0.85), en=(0, 0.5))
p.edge(ntfy, phone, "push", ex=(1, 0.5), en=(0, 0.5))

tim = p.group("Timers (systemd)", 20, 570, 380, 270, "box")
p.text("• <b>host-health-push</b> → Kuma push checks<br>• <b>mount-push</b> → disks mounted<br>• <b>dash-status / eng-status</b> → dashboard feeds<br>"
       "• <b>tdarr-status / tdarr-swap</b> → Tdarr stats, swaps<br>• <b>crypto-status</b> → bot status<br>• <b>kuma-maint-check</b> → maintenance windows<br>"
       "• <b>update-digest</b> → image update summary<br>• <b>media-config-backup</b> → app configs<br>• <b>backup-to-wd</b> → /mnt/backup<br>"
       "• <b>box-maintenance</b> Sun 03:30: updates, HA, reboot<br>• <b>xfs_scrub_all</b>", 10, 30, 360, 235, parent=tim, fs=11)

pw = p.group("Show 53 cut, step by step (APC on battery)", 470, 540, 1400, 300, "power")
steps = [("1 · Mains fails", "APC switches to battery<br>UPS watch → #hermes + ntfy (urgent)<br>HA Outage tile turns red"),
         ("2 · Gaming PC", "WinNUT sees 'on battery'<br>→ Windows shuts down<br>(only ~1.5 min at gaming load)<br><i>pending: install WinNUT</i>"),
         ("3 · Box waits", "upsmon watches charge + runtime<br>ignores APC's early low flag<br>router stays up on the UniFi UPS"),
         ("4 · Threshold", "charge &lt; 35% or &lt; 7 min left<br>→ box-shutdown: HA clean stop (≤ 5 min)<br>→ poweroff + killpower flag"),
         ("5 · Show 53 back", "UPS cycles its outlets<br>box boots (BIOS AC Recovery<br>= Show 53 On, <i>to check</i>)<br>UPS watch: \"power back, N min out\"")]
prev = None
for i, (t, d) in enumerate(steps):
    c = p.box(f"<b>{t}</b><br>{small(d)}", 14 + i * 276, 40, 236, 120, "power", parent=pw, fs=12)
    p.geo[c] = (470 + 14 + i * 276, 580, 236, 120)
    if prev:
        p.edge(prev, c, "", color="#d6b656", width=2.5, ex=(1, 0.5), en=(0, 0.5))
    prev = c
p.text("<b>Backups</b>: daily backup-to-wd copies the config backups and /data/review (phone backups, photos, recordings, music; deletions kept 30 days) to the 8 TB WD · the media library itself has no copy or parity · HA has its own backups · "
       "box config lives in git (example-owner/media-server, private) via sync-from-box.sh, with a scrubbed public mirror · every change goes in CHANGELOG.md<br><br>"
       "<b>Safety rules</b>: approval before destructive steps · secrets never in chat or command lines (0600 files, key-drop page) · "
       "never edit maintenance scripts while box-maintenance is running", 14, 176, 1370, 110, parent=pw, fs=11)

# =====================================================================================================
# Page 6: Home Assistant. Hub in show-83 column, groups in the side columns, links through the gutters.
# =====================================================================================================
p = Page("ha", "6 Home Assistant"); pages.append(p)
title(p, "Home Assistant (HAOS VM, 192.0.2.150)", "Integrations by area · dashboard: Origami theme + Bubble Card at /origami-home")
LX, LW, RX, RW = 20, 700, 1160, 710
areas_l = [
    ("Lights", [("Philips Hue", "Hue Bridge + 19 devices: Play × 4, gradient strip, color + white lamps, paper lamps · rooms Bedroom, Kitchen, Living room, Front door"),
                ("Elgato", "Ring Light"), ("Hue Sync Box", "TV light sync (seen via UniFi)")]),
    ("Audio + video", [("Sonos", "Five · Beam · Ray · Move · Roam"), ("Android TV / Fire TV", "Fire TV Stick 4K: ADB remote, app shortcuts pop-up"),
                       ("Android TV Remote + Cast", "Hisense 4K TVs · Nest Hub Max"), ("webOS + HomeKit", "LG 39GX90SA monitor"),
                       ("Radio Browser · Google Translate TTS", "announcements, radio")]),
    ("People + places", [("Mobile app × 3", "user's OnePlus + 2 iPhones"), ("Subaru", "Bluey, 2021 Forester (car watch cron)"),
                         ("Met.no + Sun", "weather, sunrise / sunset"), ("Shopping list", "")]),
]
areas_r = [
    ("Media server", [("Sonarr · Radarr · SABnzbd", "queues, upcoming, speeds"), ("Tautulli", "who's watching, per-user sensors"),
                      ("Glances · System Monitor", "box CPU / RAM / temps / disks"), ("Uptime Kuma", "85 monitors as entities")]),
    ("Network + power", [("UniFi Network", "Dream Router 7 + Flex Mini ports, ~78 tracked clients (read-only user)"),
                         ("NUT", "UPS (box + gaming PC): status, charge, runtime, load, volts"), ("Thread", "border router info")]),
    ("Dashboard + dev", [("Origami theme + Bubble Card (+ Tools)", "pop-ups per room + server, navbar, weather"),
                         ("Mushroom · Plotly · Navbar · Animated weather", "marketplace cards"), ("MCP server", "lets AI tools talk to HA"),
                         ("GitHub", "example-owner repo sensors"), ("go2rtc · template · backup", "")]),
]
core = p.box("<b>Home Assistant OS</b><br>" + small("Core + Supervisor · own backups<br>Wi-Fi via passthrough Netgear A8000<br>"
             "clean shutdown via API (box-shutdown)"), 800, 380, 280, 96, "ha")
box2 = p.box("<b>The box</b><br>" + small("runs the VM · feeds Glances / Kuma / NUT / arr APIs<br>Hermes edits dashboards via API (dashboard-origami.py)"),
             780, 540, 320, 76, "box")
p.edge(box2, core, "", arrows="both", ex=(0.5, 0), en=(0.5, 1), width=2)


def column(areas, x, w, side):
    y = 80
    for i, (name, items) in enumerate(areas):
        h = 40 + 46 * len(items)
        g = p.group(name, x, y, w, h, "ha")
        for j, (t, d) in enumerate(items):
            p.box(f"<b>{t}</b>" + (f" · {small(d)}" if d else ""), 10, 34 + j * 46, w - 20, 40, "dev", parent=g, fs=10)
        cy = 400 + i * 30          # fan out of the hub's side
        if side == "l":
            p.edge(core, g, "", color="#82b366", width=1.5, ex=(0, p.fy(core, cy)), en=(1, 0.5))
        else:
            p.edge(core, g, "", color="#82b366", width=1.5, ex=(1, p.fy(core, cy)), en=(0, 0.5))
        y += h + 20


column(areas_l, LX, LW, "l")
column(areas_r, RX, RW, "r")

with open(OUT, "w") as f:
    f.write('<mxfile host="hermes" agent="build_homelab_drawio.py" version="33.0.6">' + "".join(pg.xml() for pg in pages) + "</mxfile>")
print("wrote", OUT, "pages:", len(pages), "cells:", sum(len(pg.cells) for pg in pages))
