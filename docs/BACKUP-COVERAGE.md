# Backup coverage: what is and is not backed up

Written 2026-12-26 from the homelab review (`~/Documents/reviews/2026-12-26/homelab.md`) and re-checked against the live box and the backup scripts (`/usr/local/sbin/media-config-backup`, `/usr/local/sbin/backup-to-wd`; mirrored copies in `scripts-reference/`).

**Status: documentation only.** Nothing in the backup jobs, timers, app settings or firewall was changed. Every "Recommended fix" below is **awaiting user's approval**.

## 1) The two backup jobs

| Job | When | What it does |
|---|---|---|
| `media-config-backup` | daily 04:30 | Stops the stacks in `STACKS=(core plex tdarr ops hindsight ai-lab)`, tars `/opt/media/{config,stacks,dockge}` (minus Plex Cache/Crash Reports/Logs and Recyclarr resources) to one `zstd` archive (mode 600, `zstd -t` verified), restarts the stacks. Plex and the *arrs are down for ~3–5 min (Kuma maintenance window "Nightly config backup"). |
| `backup-to-wd` | daily 05:15 | rsyncs `/data/review` → `/mnt/backup/review` (deleted files kept 30 days in `review-deleted/<date>`), and `/data/backups/config` → `/mnt/backup/config` (`--delete`). |

### Retention (from the script, not the old Phase 4 text)
- `/data/backups/config` (pool): **14 daily** + **~8 weekly** (Sunday copies; pruned at 55 days).
- `/mnt/backup/config` (WD backup drive): same set, mirrored at 05:15.
- `/scratch/backups/config`: staging only, **newest 3 daily + newest 1 weekly**, pruned only after the pool has an identical copy.
- Last verified 2026-12-26: 11 G tarball, 14 daily + 7 weekly on the pool.

## 2) What IS backed up

| Data | Where it lives | Copies |
|---|---|---|
| All app configs and databases under `/opt/media/config/*` (arrs, Plex DB/prefs, SAB, Tautulli, Seerr, Tdarr, Kuma, Homepage both views, Maintainerr, Recyclarr, Kometa, FileBrowser, crypto bots, Beszel hub, Halcyon, free-games-claimer, Hindsight, ai-lab bind mounts) | root NVMe | nightly tarball → pool + WD |
| Compose stacks + `.env` files (`/opt/media/stacks`), Dockge (`/opt/media/dockge`) | root NVMe | same tarball |
| `/data/review` (phone backups, photos, recordings, music) | pool | WD mirror nightly, deletes held 30 days |
| Box scripts, units, Homepage config, exported app settings (secrets redacted) | box | git: private repo + scrubbed public mirror (every sync) |

## 3) What is NOT backed up (or only partly)

| Gap | Detail (verified 2026-12-26) | Risk | Recommended fix (awaiting approval) |
|---|---|---|---|
| **`~/.hermes`** | 7.4 G (6.7 G without `cache/`): config, cron jobs, skills, memories, auth, gateway state. Only pre-update zips exist, on the same NVMe. | Losing the root NVMe loses Hermes' whole setup and history. | Add `~/.hermes` (exclude `cache/`, `audio_cache/`, browser caches) and `/etc/media-server` to the nightly tarball, or a separate small nightly tar with the same retention. |
| **`/etc/media-server`** | Kuma push tokens, HA token, UniFi/Beszel creds (all 600). | Re-issuing every token by hand after a disk loss. | Include in the tarball above (it is already root-only, mode 600). |
| **Home Assistant (HAOS VM)** | Disk `/var/lib/libvirt/images/haos.qcow2` (14 G) on the root LV. No HA backup files on `/scratch`, `/mnt/backup` or `/data/backups`; HOME-ASSISTANT-PLAN still lists "HAOS backups target" as a to-do. | Losing the NVMe loses HA config, integrations, dashboards and history. | Point HA's own scheduled backups at a share on `/data/backups/ha` (picked up by `backup-to-wd`), keep ~7. |
| **Langfuse / ai-lab named volumes** | `ai-lab_clickhouse_data`, `ai-lab_clickhouse_logs`, `ai-lab_minio_data`, `ai-lab_redis_data`, `ai-lab_ollama_models` live under `/var/lib/docker/volumes`, outside the tarball. (The ai-lab Postgres and Open WebUI bind mounts under `/opt/media/config/ai-lab/` and the LiteLLM config in the stack dir ARE in it.) | Langfuse traces/events lost; Ollama models re-downloadable (low value). | Switch clickhouse/minio/redis to bind mounts under `/opt/media/config/ai-lab/`, or add their volume paths to the tar. Skip `ollama_models` (re-pullable, large). |
| **Stacks tarred while running** | `crypto`, `beszel`, `halcyon` and `fgc` (free-games-claimer) are not in `STACKS=`, so their SQLite/state files under `/opt/media/config` are archived **live**. | A copy caught mid-write can be inconsistent or fail an integrity check on restore. | Add them to `STACKS=`, and put their Kuma monitors into the "Nightly config backup" window. |
| **Media library (`/data/media`, ~17 T)** | No parity yet (SnapRAID plan not started), no second copy. | A failed disk loses its share of the library (disk1: 62k h SMR, 3.7 T unique). | SnapRAID per `docs/SNAPRAID-PLAN.md` (see the timing clash below). |
| **Offsite** | Every copy is on one box, one UPS, one location. | Fire/theft/surge loses all copies. | Optional: restic of a slimmed tarball (no Plex metadata) to a free cloud tier. |
| **Restore test** | Only recorded restore test is from Phase 4 (3,313 files, 16 DBs OK); the archive has since grown to 11 G. | A silently broken archive goes unnoticed. | Monthly scripted restore drill to `/scratch` + `sqlite3 PRAGMA integrity_check`, pushed to Kuma. |

## 4) Related data-loss and exposure risks

| Risk | Detail (verified 2026-12-26) | Recommended fix (awaiting approval) |
|---|---|---|
| **No recycle bin in Sonarr/Radarr** | Both have `recycleBin: ""` (cleanup days 7 is set but unused). A delete from either app, or an upgrade that replaces a file, is permanent; there is no parity to fall back on. | Set `recycleBin` to `/data/.recycle/sonarr` and `/data/.recycle/radarr` (the existing 7-day cleanup then applies). |
| **FileBrowser can write all of `/data`** | `filebrowser` mounts `/data` **read-write** (`/scratch` is read-only) and is reachable from the whole LAN on :8099. One wrong delete or move through it hits the only copy of the media. | Mount `/data` `:ro` (or only `/data/review` rw), or bind :8099 to 127.0.0.1 + Tailscale. |
| **Plex has `/data/media` read-write** | Media deletion is off in Plex settings, but the mount allows writes. | Mount Plex's `/data/media` `:ro`. |
| **Host firewall is off** | `ufw` is inactive; ~25 TCP ports listen on all interfaces, including Dockge :5001 (docker control = root), FileBrowser :8099 (rw `/data`), LiteLLM :4000 (paid API keys behind it) and Glances :61208 (no auth). | Allow-list rules for the LAN, `100.64.0.0/10` and the Docker subnets, or bind admin UIs to 127.0.0.1 + the Tailscale IP. Docker-published ports bypass ufw unless rules go in `DOCKER-USER`. Plan and test before enabling, since it can lock out the gaming PC, WinNUT and HA. |
| **SnapRAID timing clash** | `docs/SNAPRAID-PLAN.md` schedules `snapraid-nightly` at **04:30**, exactly when `media-config-backup` stops the stacks and writes 11 G (then `backup-to-wd` at 05:15). The planned parity disk (disk2) is also the hottest drive (57 °C). | Schedule the sync at **05:45** (or `After=backup-to-wd.service`), and check enclosure A airflow before parity runs. |

## 5) What changed on 2026-12-26 (monitoring only)
- Drive temperatures now alert by ntfy (`disk-temp-alert.timer`, ≥55 °C, once per 6 h per disk) and show on both Homepage views (Drive temps tiles).
- Kuma now watches the Hermes gateway, the UPS (NUT port + on-mains push), the HAOS VM state and the previously unmonitored ai-lab / shop-browser containers. See CHANGELOG 2026-12-26.
