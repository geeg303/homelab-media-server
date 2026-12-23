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
- Does the box have a UPS? If yes, also alert on "on battery" from the UPS. If no, consider one (the phone can only report the outage, not keep the box up).
