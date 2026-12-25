# Liberty City Photo Booth

A Python-based, mode-extensible photo booth for NYE, running on a Raspberry Pi 5
with a Pi Camera Module and a touchscreen in Chromium kiosk mode.

First mode: **"Which GTA character are you?"** — snap a photo, get a random
GTA character with a themed result card. More modes plug in without touching
the core app.

## Stack

- **Backend:** Flask (REST API + MJPEG camera preview)
- **Camera:** Picamera2 on the Pi, OpenCV webcams on macOS/Linux, fake camera fallback
- **Frontend:** HTML/CSS/JS served by Flask, Chromium in kiosk mode on boot
- **Hardware:** Raspberry Pi 5, Pi Camera Module (Camera Module 3 / HQ camera), touchscreen

## Status

Vertical slice working: GTA mode end-to-end (preview → countdown → capture →
random character result card). See [docs/PLAN.md](docs/PLAN.md) for the spec
and [docs/KIOSK.md](docs/KIOSK.md) for running the kiosk on the Pi.

## Development

Requires [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
uv sync                  # install locked dependencies (incl. dev group) into .venv
uv run python run.py     # http://127.0.0.1:8080
uv run pytest            # run tests
```

### macOS

```bash
uv sync --group opencv   # adds OpenCV for webcam support
uv run python run.py     # http://127.0.0.1:8080
```

Grant camera access to your terminal (System Settings → Privacy & Security →
Camera) and set `camera.backend: opencv` in `config.yaml` (or leave `auto`).
See [docs/MAC.md](docs/MAC.md) for details and troubleshooting.

The camera backend is selected in `config.yaml`: `auto` picks Picamera2 on
the Pi, OpenCV when `cv2` is installed (Mac), and falls back to a fake camera
otherwise. The choice is logged at startup and reported as `camera_backend`
in `GET /api/state`. See [docs/KIOSK.md](docs/KIOSK.md) for the full Pi setup
and [docs/MAC.md](docs/MAC.md) for macOS.
