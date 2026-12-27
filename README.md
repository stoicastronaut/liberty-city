# Liberty City Photo Booth

A Python-based, mode-extensible photo booth for NYE, running on a Raspberry Pi 5
with a Pi Camera Module and a touchscreen in Chromium kiosk mode.

First mode: **"Which GTA character are you?"** — snap a photo, get a random
GTA character with a themed result card. More modes plug in without touching
the core app.

## Stack

- **Backend:** Flask (REST API + MJPEG camera preview)
- **Camera:** raw OV5647/V4L2 on this Pi, Picamera2 on supported Pi systems,
  OpenCV webcams on macOS/Linux, and a fake camera fallback
- **Frontend:** HTML/CSS/JS served by Flask, Chromium in kiosk mode on boot
- **Discovery:** Bonjour/mDNS (`_http._tcp`) alongside Avahi on the Pi
- **Hardware:** Raspberry Pi 5, OV5647 on CAM1 (`rp1-cfe`), touchscreen

## Status

Vertical slice working: GTA mode end-to-end (preview → countdown → capture →
random character result card). The OV5647 backend is hardware-checked at
1920×1080 with the owner's verified GBRG demosaic, horizontal flip, and gamma
correction. See [docs/PLAN.md](docs/PLAN.md) for the spec and
[docs/KIOSK.md](docs/KIOSK.md) for the Pi setup.

## Run on the Pi and open on a Mac

The tracked `config.yaml` targets the OV5647 Pi and listens on `0.0.0.0:8080`.
Follow [docs/KIOSK.md](docs/KIOSK.md) for system Python, camera tools, and the
temporary V4L utility path. Once the app is running, open:

**<http://tsa.local:8080>**

The app also advertises **Liberty City Photo Booth** as an `_http._tcp` Bonjour
service. If the Pi's DHCP address changes, the `.local` name still applies;
`http://192.168.178.53:8080` is only the current-address fallback. See
[docs/MAC.md](docs/MAC.md) for discovery commands and troubleshooting.

## Development

Requires [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
uv sync
uv run pytest
```

For hardware-free UI development, set `camera.backend: fake`,
`host: 127.0.0.1`, and `mdns.enabled: false` in `config.yaml`, then run:

```bash
uv run python run.py     # http://127.0.0.1:8080
```

### Optional Mac-local camera

To run the app and use a webcam on the Mac itself, use
`camera.backend: opencv`, loopback networking, and `uv sync --group opencv`.
Grant camera access to the terminal under **System Settings → Privacy &
Security → Camera**. This is separate from accessing the Pi-hosted app, which
does not use the Mac's camera. See [docs/MAC.md](docs/MAC.md).

The selected backend is logged at startup and reported as `camera_backend` in
`GET /api/state`. `auto` retains the original Picamera2 → OpenCV → fake
behavior; the OV5647 Pi therefore selects `ov5647` explicitly.
