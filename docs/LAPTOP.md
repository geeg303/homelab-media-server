# Laptop: cachmeoutsidehowboutdat

Discord channel: #cachmeoutsidehowboutdat (100000000000000003). Managed by Hermes since 2026-12-23.

## Hardware
- Dell Latitude 5420, i5-1145G7, Intel Iris Xe.
- RAM: 2 × 8 GB Micron DDR4-3200 SODIMM (4ATF1G64HZ-3G2F1); **both slots used**. Dell max 64 GB (2 × 32 GB).
- Storage: one M.2 2280 slot (the only SSD slot), currently a 512 GB SK hynix SC311 **SATA** M.2. The slot supports PCIe Gen 3 x4 NVMe.
- Wi-Fi: Intel AX201 (CNVi, M.2 2230). Ethernet: Intel I219-LM. WWAN M.2 3042 slot present, no card; antennas unknown (BIOS reports no WWAN radio; Dell service-tag lookup blocked by bot protection).
- Battery: health ~58%.

## OS / access
- CachyOS, kernel 7.3.9-cachyos (fully updated 2026-12-23), btrfs + snapper snapshots, zram 15 GB.
- LAN 192.0.2.7 (same on example-ssid, 5 GHz, ~200 Mbps real), Tailscale 100.64.0.12.
- From the box: `ssh laptop` (tailnet) / `ssh laptop-lan`. User `hermes`, NOPASSWD sudo (/etc/sudoers.d/90-hermes), key ~/.ssh/hermes_laptop, authorized_keys `from=` box LAN + tailnet IPs.
- sshd drop-in /etc/ssh/sshd_config.d/10-hermes.conf: keys only, no root, AllowUsers hermes. ufw: 22 only from 192.0.2.242 and on tailscale0.
- Tailscale must run with `--accept-dns=false` (the DNS takeover broke its internet).
- Revoke Hermes: `sudo userdel -r hermes && sudo rm /etc/sudoers.d/90-hermes`.

## Done 2026-12-23
Stale pacman DB + keyring fixed, full -Syu, reboot. openssh/tailscale/hermes user. Cleanup: paccache -rk2/-ruk0 (~1.7 GB), 15 orphans removed, partial downloads removed. Internet issue = Tailscale DNS; fixed. Switched to 5 GHz.

## Open / ideas (waiting on user)
- SSD upgrade: 2 TB NVMe (pick: Crucial P3 Plus 2TB ~$120–197; alt Samsung 990 EVO Plus ~$254+) + USB-to-NVMe enclosure (~$15) to clone. Hermes can clone over SSH.
- RAM: optional 2 × 16 GB DDR4-3200 SODIMM (replace both).
- Check WWAN antennas (Dell support → service tag → View product specs, or look for loose antenna leads near the WWAN slot when the case is open).
- Battery replacement optional.
- Optional: DHCP reservation for 192.0.2.7 in UniFi.
