#!/usr/bin/env python3
"""Send ONE line to the HAOS VM serial console and print what comes back.

Usage (as root): haos-console.py "<line>" [wait_seconds] [pty]
  - At "homeassistant login:" send "root" (HAOS local console, no password).
  - Then shell lines, e.g. "ha core info --no-progress"; finish with "exit".
Find the pty with: virsh dumpxml haos | grep -A3 '<console'   (default /dev/pts/0)
"""
import os, re, select, sys, time

line = sys.argv[1]
wait = float(sys.argv[2]) if len(sys.argv) > 2 else 8
pty = sys.argv[3] if len(sys.argv) > 3 else "/dev/pts/0"
fd = os.open(pty, os.O_RDWR | os.O_NOCTTY)

def drain(t):
    out, end = b"", time.time() + t
    while time.time() < end:
        r, _, _ = select.select([fd], [], [], 0.3)
        if r:
            out += os.read(fd, 65536)
    return out

drain(0.5)  # discard stale output; do NOT send a bare Enter (it becomes the login name)
os.write(fd, line.encode() + b"\r")
out = drain(wait).decode(errors="replace")
print(re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", out)[-4000:])
