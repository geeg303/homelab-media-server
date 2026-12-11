# Auto-update plan

Written 2026-12-10 after a read-only audit; **approved and installed 2026-12-10** (see "As built" at the end).

## Audit: what updates itself today

| Layer | Today | Gap |
|---|---|---|
| Ubuntu 26.04 security patches | unattended-upgrades, daily (~06:30) | OK |
| Ubuntu non-security fixes (`-updates`) | not automatic | 38 waiting, incl. libvirt 5.6 → 5.7 |
| Docker Engine (download.docker.com) | not automatic | 29.9.3 → 29.10.1 waiting |
| Tailscale (pkgs.tailscale.com) | not automatic | not covered by unattended-upgrades |
| Kernel | installed automatically, but only active after a reboot | no reboot policy, no Livepatch |
| QEMU / libvirt (hypervisor) | Ubuntu packages | running VMs keep the old QEMU until they restart |
| Containers (33) | DIUN + WUD notice updates; daily ntfy digest | applied only when someone runs `docker-update-all` by hand |
| `docker-update-all` stack list | ops core plex tdarr glances fgc beszel hindsight + crypto, dockge | **missing: shop-browser** |
| Home Assistant Supervisor | auto | OK |
| HA Core | manual | 2026.12.0 → 2026.12.1 waiting |
| HA OS | manual | 18.4 current |
| HACS cards (Bubble, Mushroom, Origami…) | manual | all current |
| Firmware (fwupd) | checks only | Secure Boot dbx/KEK/UEFI CA updates waiting; BIOS 1.31.0 has no update listed |
| NetScaler VPX 14.1-73.58 | manual | can't be automated (see below) |
| Hermes Agent + plugins | manual | updated today to v1.0.0 |
| UniFi gear, Windows PC | outside this box | check settings |

## Proposed design

One weekly maintenance window, **Sunday 03:30**, run as one logged `systemd-run` unit (`box-maintenance`). It always:
1. Skips and retries the next night if Plex has a stream or the box is in a copy/backup job.
2. Turns on Kuma maintenance (`kuma-maint on 90m`) so ~100 down/up alerts don't fire.
3. Takes backups first: `media-config-backup`, an HA backup (with every HA update), and the rollback record `docker-update-all` already writes.
4. Pauses Tdarr (workers 0) and restores them at the end.
5. Ends with a health check (all containers Up, HA RUNNING, mounts, Kuma all up) and **one ntfy summary** (high priority on failure).

### 1. Ubuntu OS + hypervisor
- unattended-upgrades also takes `-updates` and the **Tailscale** repo, daily as now (low risk, no restarts of the media stack).
- **Docker Engine** is held out of the daily run and upgraded in the Sunday window, because upgrading dockerd restarts every container.
- **Reboot**: in the Sunday window, only when `/var/run/reboot-required` exists (kernel, libc, QEMU). It uses the clean path: HA `host_shutdown` (5 min wait), NetScaler `virsh shutdown`, then reboot. After boot it checks the mounts (late-enclosure recipe) and alerts if anything's missing. This also moves the VMs onto the new QEMU.
- Optional: **Ubuntu Pro (free for personal use, up to 5 machines)** for Livepatch (kernel security fixes with no reboot) and ESM for universe packages. user signs up and drops the token through a hidden prompt.

### 2. Containers
- Run `docker-update-all` in the Sunday window (pull, `up -d`, prune, Kuma restarted last), plus the 2 missing stacks.
- `crypto` is a local build: rebuild on the fresh `python:3.14` base (`compose build --pull`). The bots are paper-trading simulators that keep state on disk.
- **Cooling-off**: images published in the last 48 h are skipped until next week. That protects against broken or hijacked releases (supply-chain attacks). Pinned major tags (`uptime-kuma:2`, `wud:9`, `recyclarr:8`, `dockge:1`, `glances:4.5.9`) stay pinned: they get patch updates, and major version jumps stay a manual decision.
- **Auto-rollback**: if a container isn't healthy or Up 5 min after its update, it goes back to the previous image from the rollback record and the summary flags it.

### 3. Home Assistant (Core, OS, add-ons, HACS)
- Sunday window, through `ha-ws`: `update.install` with `backup: true` for Core, then OS, then add-ons and HACS cards.
- **Cooling-off**: Core installs only once a release is ≥ 3 days old. Most Core regressions get a .1/.2 fix within days.
- After the update, `get_config` must show `RUNNING` (no safe mode), and the Bluey sensor is re-pushed (HA drops REST states on restart). On failure: restore the pre-update backup and alert.

### 4. Firmware
- Not automatic. A bad flash can leave the box unbootable, and nobody's at the console at 3 AM. fwupd keeps checking and sends ntfy when something's available.
- **Pending now, one-time with approval:** the Secure Boot dbx / KEK 2023 / UEFI CA 2023 updates (the 2011 Microsoft certificates expire in 2026). Run attended, then reboot.

### 5. NetScaler VPX lab
- Can't be auto-updated. Builds download only with user's Citrix/Cloud Software Group login, upgrades change the lab config she studies on, and Express mode needs a manual re-check after each upgrade.
- Instead: a weekly check of the NetScaler security bulletins against the running build (14.1-73.58), posted to #netscaler-study when a fix applies. The upgrade then becomes a guided study session.
- Also: confirm the VPX management IPs aren't reachable from outside the LAN (it should be lab-only).

### 6. Hermes
- Turn on `hermes plugins auto-update`.
- Run `hermes update` in the Sunday window (it backs up first). This restarts the gateway, so it goes last, after the summary is sent.

### 7. Also overlooked
- **Clean up the AI workspace eval** (814 MB): it still holds a logged-in Claude Code (user's subscription) and `~/.hermes/secrets/anthropic-eval.key`. Delete the folder and the key, then revoke the key in console.anthropic.com.
- **UniFi** gear: turn on automatic firmware updates in the UniFi console (her login).
- **Windows PC**: Windows Update active-hours and auto-install check (PowerShell given).
- **Phone and browser**: outside the box, just a reminder.

## Rollback
- Disable everything with one command: `sudo systemctl disable --now box-maintenance.timer`.
- Restore the unattended-upgrades config from its `.bak-<date>`.
- Each container has a rollback record; HA has its pre-update backups.

## As built (2026-12-10)
- `/usr/local/sbin/box-maintenance` (`run [--force]` / `post`), `box-maintenance.timer` Sun-Wed 03:30 (runs at most once per 6 days), `box-maintenance-post.service` (after a maintenance reboot only). Log: `/var/log/media-server/box-maintenance.log`; summary `/var/lib/media-server/maint-summary.txt`.
- `docker-update-all` v3: shop-browser added; `image-age-gate` (48 h cooling-off: after the pull, a too-new image gets the old image re-tagged); 3-min health check with automatic rollback before the prune. Backup: `docker-update-all.bak-20261210`.
- `ha-auto-update` (`--dry-run` available): HACS/add-ons, then Core and OS when their release is >= 3 days old (GitHub `published_at`), backup option where supported. Automatic restore isn't scripted; Supervisor rolls back a Core that won't start, and the summary flags it.
- `box-reboot`: HAOS via API (5 min), NetScaler ACPI (3 min, then forced), reboot. Both VMs autostart.
- `/etc/apt/apt.conf.d/52unattended-upgrades-local`: adds `-updates` + Tailscale to the daily run, blacklists Docker Engine packages (Sunday window only).
- Kuma push monitor "Weekly maintenance (box-maintenance)" (id 78, 8-day interval, Host health group, ntfy). The token is in `host-health-push.conf`.
- `hermes plugins auto-update on` (all 4 profiles); `hermes update --yes --backup` runs last in each window.
- NetScaler: weekly bulletin watch, cron `896565c21364`, Mon 09:00 → #netscaler-study. The lab is on libvirt NAT 198.51.100.0/24, not reachable from the LAN.
- AI workspace eval removed (Claude Code login + `anthropic-eval.key` shredded); reports kept in `~/Documents/ai-workspace-eval-reports`.
- Not automated: firmware (reported in the summary), Ubuntu Pro token, UniFi auto-update, Windows Update.
