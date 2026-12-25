# Running the kiosk on the Pi

Tested target: Raspberry Pi 5, Raspberry Pi OS Bookworm, Pi Camera Module
(Camera Module 3 or HQ camera), USB or DSI touchscreen.

## 1. System packages

```bash
sudo apt update
sudo apt install -y python3-picamera2 python3-pil chromium
```

## 2. App setup

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then
create the venv with access to system packages and sync the locked
dependencies:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
cd ~/liberty-city
uv venv --system-site-packages
uv sync
```

`--system-site-packages` lets the venv see the apt-installed Picamera2;
`uv sync` installs the versions pinned in `uv.lock` into `.venv`.

## 3. Configuration

Edit `config.yaml`:

- `camera.backend: auto` uses the real Pi camera; set `fake` to rehearse
  without hardware, or `picamera2` to fail loudly if the camera is missing.
- `modes:` lists enabled modes; add new mode ids here as they are built.
- `countdown_seconds`, `idle_timeout_seconds`, `result_timeout_seconds` tune
  the booth flow.

## 4. Run the backend as a service

```bash
sudo cp scripts/photobooth.service /etc/systemd/system/
# adjust User/WorkingDirectory/ExecStart in the unit for your setup
sudo systemctl daemon-reload
sudo systemctl enable --now photobooth
```

The app binds to `127.0.0.1:8080` by default; the kiosk browser runs on the
same Pi, so no external port is needed.

## 5. Autostart the kiosk browser

Add `scripts/start-kiosk.sh` to the desktop session autostart, e.g. via
`~/.config/autostart/photobooth-kiosk.desktop`:

```ini
[Desktop Entry]
Type=Application
Name=Photo Booth Kiosk
Exec=/home/pi/liberty-city/scripts/start-kiosk.sh http://127.0.0.1:8080
X-GNOME-Autostart-enabled=true
```

Make the script executable first: `chmod +x scripts/start-kiosk.sh`.

## Photos

Captures land in `data/photos/` with one JSON line per session in
`data/sessions.jsonl` (timestamp, mode, character, photo filename).
