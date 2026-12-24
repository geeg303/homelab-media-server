#!/bin/bash
# Rebuild homelab.drawio and export every page to diagrams/png/<n>.png (needs draw.io + xvfb on the box).
set -euo pipefail
cd "$(dirname "$0")"
python3 build_homelab_drawio.py
mkdir -p png
n=$(grep -o '<diagram ' homelab.drawio | wc -l)
for i in $(seq 1 "$n"); do
  ~/.hermes/scripts/drawio-export homelab.drawio "png/page$i.png" --page-index "$i" >/dev/null
done
ls -la png
