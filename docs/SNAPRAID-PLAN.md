# SnapRAID parity: plan (2026-12-23, awaiting user's go-ahead)

Goal: survive any **one** data-disk failure in the `/data` pool. Today the 9 pool disks have no parity: a dead disk = its media has to be re-downloaded
(`/data/review` is also copied daily to `/mnt/backup`, so that part is safe already). Background: [SNAPRAID-PRIMER.md](SNAPRAID-PRIMER.md)
(written for the old 4-disk layout; the concepts are the same).

## Decisions

| Item | Choice | Why |
|---|---|---|
| Parity disk | **disk2** = Seagate IronWolf ST8000VN004 SERIAL-DISK2 (CMR, 17,127 h, 0 reallocated/pending) | CMR handles parity's big sequential writes far better than the SMR BarraCudas; it's the youngest IronWolf (disk8 SERIAL-SDB has 29,262 h, the original primer pick). Only 172 G used, so it's quick to empty. |
| Data disks | disk1, 3, 4, 5, 6, 7, 8, 9 (8 × 8 TB) | pool goes 66 TB → ~58 TB; 17 TB used, so ~41 TB stays free |
| Parity filesystem | ext4, `-m 0 -T largefile4`, mounted `/mnt/parity1`, **not** in mergerfs | a parity file must be ≥ the fullest data disk; same-size disk + no reserved blocks + few inodes gives the headroom. Data disks already have 0 reserved blocks. |
| Content files | on 3 places: `/var/snapraid/snapraid.content`, `/mnt/disk1/.snapraid.content`, `/mnt/disk5/.snapraid.content` (one per enclosure + NVMe) | the content file is SnapRAID's index; losing every copy means losing the ability to rebuild |
| Excluded | `/usenet/` (downloads in flight), `*.partial`, `*.!qB`, `.Trash*/`, `lost+found/`, `.snapraid.content*` | constantly changing and re-downloadable |
| Version | `snapraid` 13.0 from Ubuntu's repo (apt candidate 13.0-1) | packaged, gets security updates with the OS |

## Steps (each ⚠️ step needs your OK at the time)

1. **Read-only prep:** SMART long test on disk2 (~12-14 h, run overnight); list what's on it (now: media 109 G, backups 53 G, review 5.1 G, usenet 4.7 G).
2. **Empty disk2** (no deletions yet): stop Tdarr + SAB/Sonarr/Radarr imports; set disk2 to no-create in mergerfs (`/mnt/disk2=NC`) so nothing new lands there;
   `rsync -a` its ~172 G onto the other pool disks (same paths, so `/data` looks identical), then `rsync -rc` checksum-verify every file. Same method as the NTFS migration.
3. ⚠️ **Take disk2 out of the pool:** edit the mergerfs line in `/etc/fstab` (backup first), remount `/data`, check every app still sees its library; update `mount-push`, Kuma "All 10 drives connected" (still 10 drives), Homepage storage tiles, and `usb-watchdog`'s disk list.
4. ⚠️ **Format disk2 as parity** (destroys disk2's old copies, only after step 2's verification is clean): `mkfs.ext4 -m 0 -T largefile4 -L parity1`, fstab entry by UUID with `nofail`, mount `/mnt/parity1`.
5. **Install + configure:** `apt install snapraid`; write `/etc/snapraid.conf` (parity, 3 content files, data d1…d9 minus d2, excludes, `autosave 500`).
6. **First sync** (~16-24 h; the fullest disk has 4.6 TB to read, two USB bridges): Tdarr paused and no big imports until it finishes. **No protection until it completes.** Then `snapraid check -a` spot test.
7. **Nightly job** `snapraid-nightly` (systemd timer, 04:30, after Tdarr's quiet hours and outside Sunday's 03:30 maintenance window):
   `diff` first; **hold the sync and send an urgent ntfy if > 100 files were removed or any disk is missing** (a USB dropout looks like mass deletion, and syncing then would destroy the recovery data); otherwise `sync`; Sundays also `scrub -p 8 -o 10`; `smart` summary.
   Status file for Homepage (last sync, unsynced changes, scrub age, errors) + a Kuma push monitor (goes red if no good sync for 36 h). Script output to #hermes only on hold/errors.
8. **Restore drill:** copy a test file to the pool, sync, delete it, `snapraid fix -f <path>`, confirm checksum. Proves recovery works before we rely on it.
9. Docs: update the primer's layout table, README storage row, diagram pages 1, 2 and 5, CHANGELOG; sync the repo.

## Risks and limits

- Protects against **one** failed disk and accidental deletes since the last sync. Two disks failing together loses both disks' data (only those two).
- Changes since the last sync aren't protected. Tdarr replacements are "updated", not "removed", so they don't trip the hold. A container change (`.avi` → `.mkv`) counts as removed + added.
- Not a backup: a house fire or ransomware takes parity too. `/data/review` + config backups keep their separate WD copy.
- Steps 2 + 6 keep Tdarr and imports paused, ~1.5 days in total. Plex keeps working throughout.
- USB enclosures: a dropout during sync just stops the sync (resumable); the hold rule covers dropouts between syncs.
