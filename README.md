# Liberty City Photo Booth

A Python-based, mode-extensible photo booth for NYE, running on a Raspberry Pi 5
with a Pi Camera Module and a touchscreen in Chromium kiosk mode.

First mode: **"Which GTA character are you?"** — snap a photo, get a random
GTA character with a themed result card. More modes plug in without touching
the core app.

## Stack

- **Backend:** Flask (REST API + MJPEG camera preview), Picamera2/libcamera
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
uv run python run.py     # http://127.0.0.1:8080 (fake camera off-Pi)
uv run pytest            # run tests
```

On the Pi, Picamera2 is installed via `apt install python3-picamera2`; the
camera backend is selected in `config.yaml` (`auto` uses the real camera on
the Pi and falls back to a fake camera elsewhere). See
[docs/KIOSK.md](docs/KIOSK.md) for the full Pi setup.
