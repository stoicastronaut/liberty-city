# Liberty City Photo Booth

A Python-based, mode-extensible photo booth for NYE, running on a Raspberry Pi 5
with a Pi Camera Module and a touchscreen in Chromium kiosk mode.

Built-in modes:

- **Which GTA character are you?** — see your photo alongside a random GTA VI
  character. The booth also creates a 1920×1080 neon match card with both images,
  the character's name and quote, saved under `data/photos/gta/matches/`; the
  original capture remains in `data/photos/gta/`. For a single face, the booth uses
  a local appearance-based gender estimate to choose a character pool. Missing
  faces, group photos, low confidence (below 75%) or unavailable models trigger a
  draw from the full cast.
- **Classic Photo Booth** — take three photos, each with its own three-second
  countdown, then see a vertical collage and save it under
  `data/photos/photoboot-classic/collage/`.
- **Frames** — choose from 2027, Midnight, Fireworks, Vice Neon, Gold Confetti,
  or Wildflower. The optional Virtual background switch adds a matching scene
  behind guests using local OpenCV segmentation. The selected frame appears over the live countdown preview
  and is composited into the saved JPEG.
- **Busted!** — hold a stable random pose for one mugshot, then receive a
  randomized party-crime record. The untouched original is saved under
  `data/photos/busted/`; the complete Pillow JPEG is atomically saved under
  `data/photos/busted/records/` and served from `/api/busted/records/<filename>`.
- **GIF Booth** — choose Boomerang, Classic GIF or Fast Forward, optionally add
  an NYE 2027 stamp, and move for three seconds after the countdown. The booth
  samples 36 preview frames and saves a looping 640 × 360 GIF in
  `data/photos/gif-booth/gifs/` and a JPEG in
  `data/photos/gif-booth/thumbnails/`.
  **Record again** keeps the previous take and starts a fresh challenge.
- **2027 Predictions** — a mystical introduction, one countdown capture, and a
  theatrical local fortune reading. The original remains in
  `data/photos/predictions/`; the finished tarot-style JPEG is saved in
  `data/photos/predictions/cards/`.

More modes can plug in without changing the core app.

## Storage layout

Every mode stores new media beneath `data/photos/<mode-id>/`. Originals sit
directly in that directory; generated outputs use `collage/`, `records/`,
`matches/`, `gifs/`, `thumbnails/`, or `cards/` subdirectories as appropriate. Prediction
history lives at `data/photos/predictions/history.json`. Global session metadata
and logs remain at `data/sessions.jsonl` and `data/booth-debug.log`. QR sharing
stores one random-token record per final photo or GIF under `data/shares/`.

## Stack

- **Backend:** Flask (REST API + MJPEG camera preview)
- **Camera:** raw OV5647/V4L2 on this Pi, Picamera2 on supported Pi systems,
  OpenCV webcams on macOS/Linux, and a fake camera fallback
- **Frontend:** HTML/CSS/JS served by Flask, Chromium in kiosk mode on boot
- **Discovery:** Bonjour/mDNS (`_http._tcp`) alongside Avahi on the Pi
- **Hardware:** Raspberry Pi 5, OV5647 on CAM1 (`rp1-cfe`), touchscreen

## Status

The built-in flows are working: GTA captures one photo and returns a random
character; Classic captures three photos with a fresh countdown before each,
then displays and saves a vertical collage; Frames composites a selectable design
into one saved JPEG; Busted generates a criminal record; GIF Booth records a
looping animation; Predictions generates a local fortune and celestial card.
Real Pi tests verified 1920×1080 JPEGs in the original per-mode folders and full
three-second classic countdown intervals. See
[docs/PLAN.md](docs/PLAN.md) for the spec and [docs/KIOSK.md](docs/KIOSK.md)
for the Pi setup.

## Run on the Pi and open on a Mac

The tracked `config.yaml` targets the OV5647 Pi and listens on `0.0.0.0:8080`.
Follow [docs/KIOSK.md](docs/KIOSK.md) for system Python, camera tools, and the
temporary V4L utility path. The local kiosk uses **<http://127.0.0.1:8080>**.
The app also advertises **Liberty City Photo Booth** as an `_http._tcp` Bonjour
service. See [docs/MAC.md](docs/MAC.md) for discovery commands and troubleshooting.

## QR photo sharing

With `share.enabled: true`, every result screen shows a locally generated QR code.
It opens a mobile page containing the guest's final media and a download button:
the GTA match card, framed JPEG, classic collage, Busted record, GIF, or prediction
card as appropriate. Links use random 192-bit tokens and persist in `data/shares/`; polling
the same result again does not create duplicates.

`share.base_url: null` auto-detects the Pi's primary LAN IPv4 address and uses the
configured port. Set an explicit absolute HTTP(S) URL if phones need a fixed
address or hostname. The kiosk must not use `localhost` in the QR payload because
that would point each phone back to itself.

With `share.remote_share_only: true`, non-loopback clients can open only
`/share/...` URLs. The loopback kiosk retains the full booth controls. This
assumes direct client connections; adapt the remote-address check if adding a
reverse proxy. Guests and the Pi must be on the same Wi-Fi/LAN, TCP port `8080`
must be allowed through the Pi firewall, and guest-network client isolation must
be disabled. **No router port forwarding is needed or recommended.** Share links
work only while the Pi and app are reachable on that network.

See [docs/KIOSK.md](docs/KIOSK.md) for firewall and service-restart commands.

## Development

Requires [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
uv sync
uv run pytest
# Optional UI regression test, when Node.js is installed:
node --test tests/test_ui.js
```

For hardware-free UI development, set `camera.backend: fake`,
`host: 127.0.0.1`, and `mdns.enabled: false` in `config.yaml`, then run:

```bash
uv run python run.py     # http://127.0.0.1:8080
```

GTA matching uses the Pi's system OpenCV, or `uv sync --group opencv` for a
standalone environment. The booth runs both models offline and discards face
crops and predictions after drawing a character. The photo and character result
are saved as usual. See [model sources and licenses](photobooth/models/README.md).

### 2027 Predictions storage and content

Predictions uses only `photobooth/modes/predictions_data.json` (108 predictions,
30 personality titles, and attribute pools); it never calls an external AI or
fortune service. Score-band metadata loosely correlates readings with the four
random scores. A bounded `data/photos/predictions/history.json` avoids recent repeats
across restarts and gracefully relaxes when a small pool is exhausted. Cards
and history are written atomically, and all runtime content remains under the
Git-ignored `data/` directory. The 2.5-second reveal is client-side only, so the
existing backend result timeout and automatic reset remain authoritative.

### Debug GTA matches

Append `--debug` to the usual launch command, e.g. `uv run python run.py --debug`.
The terminal shows the photo filename, face count, detection score, crop size,
female and male model scores, and the final character draw. The scores are
logged only in debug mode and stay out of the session records.

Look for `pool=men` or `pool=women` to see which group the model selected.
With `pool=all`, the preceding `reason=` explains the fallback. For example,
`low_confidence` means both scores were below 75% and any character could win.

### Optional Mac-local camera

To run the app and use a webcam on the Mac itself, use
`camera.backend: opencv`, loopback networking, and `uv sync --group opencv`.
Grant camera access to the terminal under **System Settings → Privacy &
Security → Camera**. This is separate from accessing the Pi-hosted app, which
does not use the Mac's camera. See [docs/MAC.md](docs/MAC.md).

The selected backend is logged at startup and reported as `camera_backend` in
`GET /api/state`. `auto` retains the original Picamera2 → OpenCV → fake
behavior; the OV5647 Pi therefore selects `ov5647` explicitly.
