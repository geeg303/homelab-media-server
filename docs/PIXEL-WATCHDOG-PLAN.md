# Future project: spare Pixel 11 as out-of-band watchdog + on-device AI

Status: **planned (not started)**. Approved scope: user picked options 2 and 3 on 2026-12-23; the wall-dashboard option was not chosen.
Device: spare Pixel 11 on Google Fi ($35/mo line, currently unused).

## Why
Everything that watches the house today (Uptime Kuma, box_watch, ntfy pushes) runs **on the box**. If the box, the home internet or the power dies, nothing can report it. The storm shutdowns on Dec 9 are the example. The Pixel has its own battery and cellular data, so it can raise the alarm when the house can't.

## Part A: out-of-band alarm (option 2)
Phone stays plugged in on home Wi-Fi, with cellular data as the path out.

| Check | How | Alert |
|---|---|---|
| Show 53 outage | Charging stops for longer than 2 min (ignores brief blips) | "Show 53 out at home" plus battery %; "Show 53 back" on restore |
| Box down | Every 5 min, HTTP GET to the box over the LAN (a small health endpoint, e.g. Homepage or a dedicated `/health`) | After 3 misses in a row: "Box not answering" |
| Internet down | Phone on Wi-Fi but no route out (fails a check to a public URL while the LAN check still passes) | "Home internet down", sent over cellular |
| Phone itself | Box-side Kuma push monitor the phone hits every 15 min | Kuma alerts if the watchdog phone goes silent |

Delivery: ntfy over cellular (same topic as today), plus SMS to user's main phone as a backup channel. Recoveries are announced too. Repeats are de-duplicated with a cooldown, same pattern as `claude_login_watch.py`.

Build: MacroDroid (or Tasker) macros on the phone; Kuma push monitor + optional HA sensors on the box side. Tailscale on the phone for remote checks.

## Part B: on-device AI (option 3, study tie-in)
- Run small on-device models (Gemini Nano via Android AICore, or Google AI Edge Gallery / LiteRT models) with no network.
- Lab: compare the same small task (summarize an alert, classify a log line) across the **phone**, the **gaming PC** (Gemma 4 12B) and **cloud** (Claude Haiku via LiteLLM): latency, quality, cost, privacy. Results go to `litellm-lab` as a note and an INTERVIEW.md story ("three tiers: device, local GPU, cloud").
- Stretch: the phone writes a plain-English summary of the alert it sends (on-device, so it works offline).

## user's part (when we start)
1. Charge the phone, update Android, sign in with her own Google account. Install Tailscale, MacroDroid and ntfy, and sign in to each herself.
2. Developer options: "Stay awake while charging"; exempt MacroDroid/ntfy from battery optimization.
3. Decide on the Fi line: keep it, or move to a cheaper data-only / prepaid option. The alarm needs very little data, but it needs *some* cellular service. Without it, Part A can't report outages.

## Hermes' part
Kuma push monitor + Homepage tile, a box health endpoint for the phone to poll, the MacroDroid macro recipes, end-to-end tests (unplug the phone; block the box; drop the WAN on the phone), changelog + repo sync. Part B: the comparison script and the lab note.

## Open questions
- Where to mount/park it: near the router/UPS, on a charger, with Wi-Fi signal.
- Router/modem: on a **UniFi UPS** (answered 2026-12-23), so during a power cut the internet stays up for a while and the box can send its own alerts. The phone remains the backup path for an ISP outage or once the UniFi UPS runs flat. The UniFi UPS also reports to the UniFi controller/app (its power-loss notifications, and possibly its status via the UniFi API, are a second source to check when we build this).

## UPS (answered 2026-12-23)
The box and the gaming PC are each on an **APC Back-UPS 1500**. On Dec 23 the box saw no UPS on USB (`lsusb` shows no APC device; no NUT/apcupsd installed), so the UPS can't tell the box anything yet.
Planned add-on (can be done before the phone project):
1. user plugs the UPS's USB data cable into the box.
2. Install NUT on the box (`usbhid-ups` driver): battery %, runtime, on-battery/low-battery status.
3. Alerts: ntfy on "on battery" / "power back" / "low battery" (fast path while the router is still up).
4. Graceful shutdown on low battery through the existing `box-shutdown` (stops HA VM cleanly, pauses Tdarr) instead of a hard power cut like Dec 9.
5. HA NUT integration, Homepage tile, Kuma monitor.
6. Gaming PC: APC's USB + Windows battery settings (sleep/hibernate on low battery); optional.
The phone (Part A) stays useful as the independent path when the internet itself is out.
