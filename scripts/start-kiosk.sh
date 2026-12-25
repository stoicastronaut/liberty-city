#!/usr/bin/env bash
set -euo pipefail

URL="${1:-http://127.0.0.1:8080}"
BROWSER="$(command -v chromium || command -v chromium-browser || command -v google-chrome)"

exec "$BROWSER" \
  --kiosk \
  --noerrdialogs \
  --disable-infobars \
  --no-first-run \
  --disable-pinch \
  --check-for-update-interval=31536000 \
  "$URL"
