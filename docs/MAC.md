# Running on a Mac

The Flask app is cross-platform. On macOS the camera comes from **OpenCV**
(your built-in FaceTime camera or a USB webcam) instead of Picamera2.

## Setup

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and
   clone the repository.
2. Install dependencies including the OpenCV group:

   ```bash
   uv sync --group opencv
   ```

3. Grant camera permission to your terminal app: **System Settings → Privacy
   & Security → Camera** → enable Terminal (or iTerm / whichever terminal you
   use).
4. In `config.yaml`, set `camera.backend: opencv` — or leave `auto`, which
   picks OpenCV when Picamera2 is absent. If you have several cameras, choose
   one with `camera.index` (default `0`).
5. Run the app:

   ```bash
   uv run python run.py
   ```

   Open <http://127.0.0.1:8080> in a browser. For a kiosk-like look, use the
   browser's fullscreen mode; no Chromium autostart is needed on a Mac.

## Troubleshooting

- **"Could not open camera 0"**: another app is using the camera (Zoom,
  FaceTime, Photo Booth) or permission was denied. Close the other apps,
  check the Privacy setting, and restart the app.
- **Placeholder image ("fake camera feed")**: OpenCV is not installed in the
  app's environment — rerun `uv sync --group opencv`. The startup log states
  which backend was selected, and `GET /api/state` reports it as
  `camera_backend`.
- **Black frames**: usually a macOS privacy permission issue. Re-check step 3
  and fully restart the terminal.
