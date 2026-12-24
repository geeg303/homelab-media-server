# Laptop upgrade parts list (Latitude 5420, cachmeoutsidehowboutdat)

Compiled 2026-12-23 from the #cachmeoutsidehowboutdat discussion. Prices as seen that day.
Service tag lookup (Dell parts that fit): https://www.dell.com/support/home/en-us/product-support/servicetag/7PM8CK3/overview

Goal: daily-driver/productivity laptop (LLMs run on the gaming PC); cellular-only, never on public Wi-Fi, all traffic via Tailscale -> box (later UniFi VPN), kill switch, DNS via VPN.

## Core upgrades
| Part | Pick | Price | Notes |
|---|---|---|---|
| RAM | 2x16 GB DDR4-3200 SODIMM: PNY Performance (Amazon B09Q7QVDGC) or Crucial CT2K16G4SFRA32A (Amazon B08C4X9VR5) | $189.99 / $210.00 | Replaces 2x8 GB. Max 64 GB. |
| Battery | Dell M033W 4-cell 63 Wh (genuine) or third-party RJ40G (Amazon B0FVSWW7QR) | $99.99 / $39.99 | 63 Wh is the largest that fits; current one at 58% health. |
| Display | Dell 2V4GJ 14" FHD 400-nit non-touch, with bracket | $206.99 | Listed by Dell for Latitude 5420. Replaces base 250-nit LG 0HXCK. |

## Cellular (WWAN)
| Part | Pick | Price | Notes |
|---|---|---|---|
| Lid with WWAN antennas | Dell WJ5WY (ASSY,CVR,ANT WAN,400N,IR,542X) | ~EUR 45 (Dell DE/FR), ~GBP 19-90 elsewhere | 400N lid required for the 400-nit panel; only 400N WWAN lid found has IR camera window. Not found on Dell US. |
| Camera | Dell HD+IR camera module 0XMGG or XH90J | ~$30-35 | Needed for the IR lid. Check display cable has the IR camera lead before buying. |
| Modem | Dell DW5821e-eSIM (Snapdragon X20; Dell PN 8HC15/PJ8F9/8N0CN/33P02; USB 413c:81e0) | ~$20-50 used | No usable SIM tray (filler, no pinhole) -> eSIM version. Not sold by Dell US anymore. |
| Data plan | Carrier eSIM data-only plan (QR code) | varies | Confirm the carrier issues eSIM for a laptop/modem before buying. |

Fallback if panel/lid fit fails: keep current panel + Dell DW5G2 lid (WWAN, normal panel, HD RGB cam), $69.99 Dell US.
Physical-SIM alternative (only if a SIM socket JSIM1 is present): SIM tray C2M1W (~$15) + plain DW5821e.

## Optional
| Part | Pick | Price | Notes |
|---|---|---|---|
| SSD | Inland TN320 1TB NVMe Gen3 TLC (Micro Center, in-store) | $149.99 | On hold. Current: 512 GB SATA SK hynix SC311. |
| NVMe enclosure | Any USB NVMe enclosure | ~$15 | To clone SATA -> NVMe. |
| Show 53 bank | USB-C PD 100 W, ~25,000 mAh (~90 Wh) | varies | Only way past 63 Wh. |

## After install (Hermes)
Verify RAM/battery/panel/camera/modem detection; eSIM profile via lpac; cellular bring-up; lockdown (Wi-Fi blocked, Tailscale exit via box, kill switch, DNS via VPN); power tuning.
Open decision: allow home Wi-Fi (through VPN) or cellular-only everywhere.
