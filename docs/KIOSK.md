# Running the photo booth on the Pi

Tested target: Raspberry Pi 5 Model B, Ubuntu 26.04 aarch64, hostname `tsa`,
with an **OV5647 on CAM1** using the `rp1-cfe` driver. This is not the
IMX708/Camera Module 3 path, and `rpicam-vid`/Picamera2 must not be substituted
for the raw backend on this system.

## 1. System packages

The permanent installation is:

```bash
sudo apt update
sudo apt install -y v4l-utils python3-opencv python3-numpy python3-pil \
  chromium avahi-daemon
sudo systemctl enable --now avahi-daemon
```

On the current Pi, `media-ctl` and `v4l2-ctl` have instead been extracted under
`/tmp/v4l-utils-local/root/usr/bin`. That directory is temporary and may be
deleted by a reboot. Until the apt packages are installed, prefix commands with:

```bash
export PATH=/tmp/v4l-utils-local/root/usr/bin:$PATH
```

Do not delete those tools while another camera command is using them.

## 2. App setup

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then
create the venv from **system Python** so it can import the apt-installed
OpenCV and NumPy:

```bash
cd /home/thestoicastronaut/projects/liberty-city
uv venv --clear --python /usr/bin/python3 --system-site-packages
uv sync --python /usr/bin/python3
```

Confirm the interpreter can see the camera dependencies:

```bash
uv run --python /usr/bin/python3 python -c 'import cv2, numpy; print(cv2.__version__)'
```

## 3. Camera and network configuration

The tracked `config.yaml` selects:

- `camera.backend: ov5647` explicitly; `auto` could incorrectly choose
  Picamera2 or OpenCV on this driver stack.
- `camera.media_device: auto`, which finds the `rp1-cfe` media device containing
  the configured sensor entity at startup. This avoids relying on a `/dev/mediaX`
  number that can change after reboot. The remaining defaults are `/dev/video0`,
  sensor entity `ov5647 11-0036`, and `/dev/v4l-subdev2`. If discovery fails,
  inspect each device with `media-ctl -d /dev/mediaX -p` and set an explicit
  `camera.media_device` as a temporary workaround.
- RAW10 `SGBRG10_1X10` / packed `pGAA` and the verified
  `COLOR_BayerGBRG2BGR` demosaic, followed by horizontal flip, gamma/contrast,
  subtle BGR channel gains, and saturation. The balanced settings are gamma
  `1.95`, contrast `1.05`, saturation `1.35`, and BGR gains
  `[1.08, 1.02, 0.98]`. They lift midtones and reduce the warm indoor cast
  without returning to gamma `2.2`, which measured brighter but washed out
  saturation.
- A fixed 1920×1080 capture and 640×360 preview. Captures use the same
  orientation and colour transform as the preview.
- `host: 0.0.0.0`, port `8080`, and mDNS enabled. With
  `share.remote_share_only: true`, non-loopback guests can open only `/share/...`
  URLs; the loopback kiosk retains the full booth controls. If that restriction
  is disabled, the unauthenticated controls and photos are exposed to the LAN,
  so use it only on a trusted network.

`framerate` caps processed output; it does not negotiate sensor FPS. The raw
reader drops older frames before conversion so a slow consumer does not build
up a stale-frame backlog. CSI ribbon cables are not hot-pluggable: power off
before changing one and reboot after connecting a camera.

## 4. Run and connect from the Mac

```bash
cd /home/thestoicastronaut/projects/liberty-city
PATH=/tmp/v4l-utils-local/root/usr/bin:$PATH \
  uv run --python /usr/bin/python3 python run.py
```

Once the permanent V4L tools are installed, the `PATH=` prefix is unnecessary.
Open **<http://tsa.local:8080>** on the Mac. Avahi owns the `tsa.local` name;
the app advertises **Liberty City Photo Booth** as `_http._tcp.local.` on port
8080. The current numeric fallback is <http://192.168.178.53:8080>, but DHCP
can change it.

On the Mac, discover the service with:

```bash
dns-sd -B _http._tcp local.
dns-sd -L "Liberty City Photo Booth" _http._tcp local.
```

The local kiosk can still use `http://127.0.0.1:8080`.

## 5. Optional systemd service

Review `scripts/photobooth.service` and adjust `User`, `WorkingDirectory`, and
`ExecStart` for the installation. Its `Environment=PATH=...` includes the
current temporary V4L tool directory; remove that entry after installing
`v4l-utils` system-wide. Then:

```bash
sudo cp scripts/photobooth.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now photobooth
```

The service starts after Avahi and the network. SIGTERM unregisters mDNS and
closes the camera and its `v4l2-ctl` child.

## 6. Autostart the kiosk browser

Add `scripts/start-kiosk.sh` to the desktop session autostart, for example via
`~/.config/autostart/photobooth-kiosk.desktop`:

```ini
[Desktop Entry]
Type=Application
Name=Photo Booth Kiosk
Exec=/home/thestoicastronaut/projects/liberty-city/scripts/start-kiosk.sh http://127.0.0.1:8080
X-GNOME-Autostart-enabled=true
```

Make the script executable first: `chmod +x scripts/start-kiosk.sh`.

## Photos

All captures and generated media use `data/photos/<mode-id>/`: `gta`,
`photoboot-classic`, `frames`, `busted`, `gif-booth`, and `predictions`.
Originals sit directly in each mode folder. Generated outputs use `gta/matches/`,
`photoboot-classic/collage/`, `busted/records/`, `gif-booth/gifs/`,
`gif-booth/thumbnails/`, and `predictions/cards/` beneath the same root. GTA match
cards are 1920×1080 neon composites containing both the guest and character.
Prediction history is preserved at `data/photos/predictions/history.json`.

`data/sessions.jsonl` contains one JSON line per captured photo and generated
result, with relative paths and source photos. Media writes use a temporary
sibling followed by an atomic rename. Older flat files in `data/photos/` remain
accessible by their existing URLs, but new captures always use mode subfolders.
Frames applies its selected overlay atomically before writing metadata.

## QR sharing and guest Wi-Fi

The deployed `config.yaml` enables sharing, listens on `0.0.0.0:8080`, enables
mDNS, and keeps results visible for 60 seconds. Each result gets a persistent
random-token record under `data/shares/`; the JPEG or GIF remains in its normal
mode folder. Deleting either the media or its share record makes the link return
404.

`share.base_url: null` uses the Pi's primary LAN IPv4 address. Check it with:

```bash
hostname -I
```

If automatic detection selects the wrong interface, or you reserve a fixed DHCP
address, set an explicit URL instead:

```yaml
share:
  base_url: "http://192.168.1.50:8080"  # Example only; use the Pi's LAN address.
```

Allow the app port through the Pi firewall (restrict the source subnet when known):

```bash
sudo ufw allow 8080/tcp
```

Phones and the Pi must use the same Wi-Fi/LAN. Guest-network client/AP isolation
can prevent phone-to-Pi connections even when the firewall is correct. Do not
add router port forwarding; these links are intended for the event LAN only.

After deploying changed files, restore their ownership to the service account and
restart the app explicitly:

```bash
sudo chown -R photobooth:photobooth /home/photobooth/liberty-city
sudo systemctl restart liberty-city.service
systemctl status liberty-city.service --no-pager -l
```

The ownership command is appropriate for this dedicated deployment copy. On a
shared checkout, change only the files you deployed instead. The local kiosk
should continue using `http://127.0.0.1:8080`; phones open the `/share/<token>`
URL encoded in each QR code.

## Frame assets

The six built-in designs have transparent PNG overlays and JPEG selection
thumbnails in `photobooth/ui/static/frames/`. After changing the artwork in
`scripts/generate_frames.py`, regenerate both with:

```bash
PYTHONPATH=. .venv/bin/python scripts/generate_frames.py
```

The same PNG is used for the live countdown overlay and the saved composite.
